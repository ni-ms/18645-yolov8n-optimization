// bench_slides.cpp - measurements for the 1x1 slides (5 and 7), ece006 only.
//
// Slide 5, "1x1: two designs", on the 22 YOLOv8n 1x1 layers that do not read
// an upsample, one core, convolution + bias (no SiLU, which the tile lacks):
//   row   - the 1x1 row kernel on the network layout [C/8][H+2][W+2][8];
//           fastest of its candidates (tile width 5/6, chunk all/256 channels,
//           groups/rows outer), as the per-layer choice does; and the fixed
//           default (5-wide, all channels, groups outer).
//   tile  - Nikhil's 6x16 tile (code/optimized/candidate.cpp, p5_run variant 1,
//           unchanged) on dense NCHW, which includes its own input packing;
//   tile+layout - the same, plus converting the network layout to NCHW and
//           the result back (8x8 AVX transposes), i.e. the cost of using the
//           tile inside a network that stores the row kernel's layout.
// Slide 7, "the upsample disappears into the 1x1", on the two upsample-fed
// layers, conv + bias + SiLU, three versions with identical output bits:
//   separate - write the 2x upsample into the concatenation buffer, then 1x1;
//   direct   - the 1x1 reads the small tensor at (y/2, x/2);
//   shared   - sums of the up channels computed once per 2x2 block.
// Data are warm (repeated calls on the same tensors). Cycles: perf core
// cycles, median of 11 batches. Run pinned: taskset -c <cpu> ./bench_slides out.csv
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <cmath>
#include <algorithm>
#include <chrono>
#include <random>
#include <string>
#include <vector>
#include <functional>
#include "conv.h"
#include "layers.h"
#include "../optimized/candidate.h"

#if defined(__linux__)
#include <linux/perf_event.h>
#include <sys/ioctl.h>
#include <sys/syscall.h>
#include <unistd.h>
static int g_fd = -1;
static void counter_open() {
    perf_event_attr a;
    std::memset(&a, 0, sizeof a);
    a.type = PERF_TYPE_HARDWARE; a.size = sizeof a; a.config = PERF_COUNT_HW_CPU_CYCLES;
    a.exclude_kernel = 1; a.exclude_hv = 1;
    g_fd = (int)syscall(__NR_perf_event_open, &a, 0, -1, -1, 0);
}
static uint64_t counter_read() {
    uint64_t v = 0;
    if (g_fd >= 0 && read(g_fd, &v, sizeof v) == sizeof v) return v;
    return (uint64_t)std::chrono::duration_cast<std::chrono::nanoseconds>(
               std::chrono::steady_clock::now().time_since_epoch()).count();
}
#else
static int g_fd = -1;
static void counter_open() {}
static uint64_t counter_read() {
    return (uint64_t)std::chrono::duration_cast<std::chrono::nanoseconds>(
               std::chrono::steady_clock::now().time_since_epoch()).count();
}
#endif

// median over 11 batches of cycles per call; a batch is at least ~4 M cycles
template <class F>
static double measure(F&& f) {
    f(); f();
    uint64_t t0 = counter_read(); f(); uint64_t one = counter_read() - t0;
    const int reps = std::max<int>(1, (int)(4e6 / std::max<uint64_t>(one, 1)));
    std::vector<double> v;
    for (int k = 0; k < 11; ++k) {
        uint64_t a = counter_read();
        for (int i = 0; i < reps; ++i) f();
        v.push_back((double)(counter_read() - a) / reps);
    }
    std::sort(v.begin(), v.end());
    return v[5];
}

static std::mt19937 rng(42);
static std::vector<float> randv(size_t n, float lo, float hi) {
    std::uniform_real_distribution<float> d(lo, hi);
    std::vector<float> v(n);
    for (auto& x : v) x = d(rng);
    return v;
}

// ------------------------------------------------ layout conversions -------
#if TK_NATIVE
static inline void transpose8(v8 r[8]) {
    v8 t[8], u[8];
    for (int i = 0; i < 4; ++i) {
        t[2 * i] = _mm256_unpacklo_ps(r[2 * i], r[2 * i + 1]);
        t[2 * i + 1] = _mm256_unpackhi_ps(r[2 * i], r[2 * i + 1]);
    }
    for (int h = 0; h < 2; ++h) {
        u[4 * h + 0] = _mm256_shuffle_ps(t[4 * h + 0], t[4 * h + 2], _MM_SHUFFLE(1, 0, 1, 0));
        u[4 * h + 1] = _mm256_shuffle_ps(t[4 * h + 0], t[4 * h + 2], _MM_SHUFFLE(3, 2, 3, 2));
        u[4 * h + 2] = _mm256_shuffle_ps(t[4 * h + 1], t[4 * h + 3], _MM_SHUFFLE(1, 0, 1, 0));
        u[4 * h + 3] = _mm256_shuffle_ps(t[4 * h + 1], t[4 * h + 3], _MM_SHUFFLE(3, 2, 3, 2));
    }
    for (int i = 0; i < 4; ++i) {
        r[i] = _mm256_permute2f128_ps(u[i], u[4 + i], 0x20);
        r[4 + i] = _mm256_permute2f128_ps(u[i], u[4 + i], 0x31);
    }
}
#endif

// network layout -> dense NCHW (C % 8 == 0)
static void to_nchw(const Tensor& t, float* d) {
    const size_t HW = (size_t)t.H * t.W;
    for (int b = 0; b < t.nblk(); ++b)
        for (int y = 0; y < t.H; ++y) {
            const float* s = t.px(b, y, 0);
            float* o = d + (size_t)b * 8 * HW + (size_t)y * t.W;
            int x = 0;
#if TK_NATIVE
            for (; x + 8 <= t.W; x += 8) {
                v8 r[8];
                for (int i = 0; i < 8; ++i) r[i] = vload(s + (x + i) * 8);
                transpose8(r);
                for (int c = 0; c < 8; ++c) _mm256_storeu_ps(o + c * HW + x, r[c]);
            }
#endif
            for (; x < t.W; ++x)
                for (int c = 0; c < 8; ++c) o[c * HW + x] = s[x * 8 + c];
        }
}
// dense NCHW -> network layout
static void from_nchw(const float* d, Tensor& t) {
    const size_t HW = (size_t)t.H * t.W;
    for (int b = 0; b < t.nblk(); ++b)
        for (int y = 0; y < t.H; ++y) {
            float* s = t.px(b, y, 0);
            const float* o = d + (size_t)b * 8 * HW + (size_t)y * t.W;
            int x = 0;
#if TK_NATIVE
            for (; x + 8 <= t.W; x += 8) {
                v8 r[8];
                for (int c = 0; c < 8; ++c) r[c] = _mm256_loadu_ps(o + c * HW + x);
                transpose8(r);
                for (int i = 0; i < 8; ++i) vstore(s + (x + i) * 8, r[i]);
            }
#endif
            for (; x < t.W; ++x)
                for (int c = 0; c < 8; ++c) s[x * 8 + c] = o[c * HW + x];
        }
}

static double max_rel_diff(const std::vector<float>& a, const std::vector<float>& b) {
    double md = 0, mr = 0;
    for (size_t i = 0; i < a.size(); ++i) {
        md = std::max(md, (double)std::fabs(a[i] - b[i]));
        mr = std::max(mr, (double)std::fabs(b[i]));
    }
    return mr > 0 ? md / mr : md;
}


// ------------------------------------------------ slide 5, network order ----
// Closer to the team's measurement: all 22 layers with SiLU where the network
// has it; per-layer choice timed at start-up (every candidate three times,
// the fastest counts, kept only if > 1% faster than the default); then 9
// passes of the 22 layers in network order, each layer timed in place, so
// the other layers' data pass through the caches in between. Median per layer.
// The tile path: layout -> NCHW, p5_run variant 1, SiLU, NCHW -> layout.
// Remaining differences: our own row kernel and conversion; random inputs;
// each layer's input was last touched one pass earlier (in the network it was
// just written by the layer before, so ours is colder).
static uint64_t one_call(const std::function<void()>& fn) {
    uint64_t a = counter_read(); fn(); return counter_read() - a;
}
static double fastest_of_3(const std::function<void()>& fn) {
    uint64_t m = UINT64_MAX;
    for (int i = 0; i < 3; ++i) m = std::min(m, one_call(fn));
    return (double)m;
}
static int slide5_network(FILE* f, const char* unit) {
    struct Item {
        const Layer1x1* Ly; ConvLayer L; ConvVariant best; void* ctx;
        std::vector<float> xn; float* yn; Tensor out2; int ncand;
    };
    std::vector<Item> it;
    for (int li = 0; li < kYolo1x1Count; ++li) {
        const Layer1x1& Ly = kYolo1x1[li];
        if (Ly.Cu) continue;
        const int C = Ly.C, K = Ly.K, H = Ly.H, S = H * H;
        auto xv = randv((size_t)C * S, -1.f, 1.f);
        auto wv = randv((size_t)K * C, -1.f / std::sqrt((float)C), 1.f / std::sqrt((float)C));
        auto bv = randv(K, -0.5f, 0.5f);
        Item m;
        m.Ly = &Ly;
        m.L.in = tensor_alloc(C, H, H); tensor_from_nchw(m.L.in, xv.data());
        m.L.out = tensor_alloc(K, H, H);
        m.L.w = pack_conv(wv.data(), bv.data(), K, C, 1, 1);
        m.L.stride = 1; m.L.silu = Ly.silu;
        m.ctx = p5_create(C, S, K, wv.data(), bv.data());
        if (!m.ctx) { std::printf("  p5_create failed\n"); return 1; }
        m.xn.resize((size_t)C * S);
        m.yn = (float*)tk_aligned_alloc(sizeof(float) * (size_t)K * S);
        m.out2 = tensor_alloc(K, H, H);
        it.push_back(m);
    }
    // start-up choice per layer
    for (auto& m : it) {
        const ConvVariant dflt{5, false, 0, false, 0};
        double best = fastest_of_3([&] { conv_layer(m.L, dflt); });
        m.best = dflt; m.ncand = 1;
        for (int nw : {5, 6}) for (int cq : {0, 8, 16, 32}) for (bool ro : {false, true})
            for (bool pf : {false, true}) for (int gen = 0; gen <= gen_count(nw); ++gen) {
                if (cq != 0 && cq >= m.L.w.nb) continue;
                if (gen && pf) continue;  // the generated kernels have no prefetch
                ConvVariant v{nw, pf, cq, ro, gen};
                ++m.ncand;
                const double c = fastest_of_3([&] { conv_layer(m.L, v); });
                if (c < best * 0.99) { best = c; m.best = v; }
            }
    }
    auto run_tile = [&](Item& m) {
        const int S = m.Ly->H * m.Ly->H;
        to_nchw(m.L.in, m.xn.data());
        p5_run(m.ctx, m.xn.data(), m.yn, 1);
        if (m.Ly->silu) silu_rows(m.yn, m.yn, nullptr, m.Ly->K * S / 8);
        from_nchw(m.yn, m.out2);
    };
    // "producer": before timing a layer, rewrite its input (untimed), as the
    // layer that produces it in the network would just have done. Without
    // it the input was last touched one pass earlier (colder).
    auto produce = [](Tensor& t) {
        for (int b = 0; b < t.nblk(); ++b)
            for (int y = 0; y < t.H; ++y) {
                float* r = t.px(b, y, 0);
                for (int x = 0; x < t.W; ++x) vstore(r + x * 8, vload(r + x * 8));
            }
    };
    const int P = 9, n = (int)it.size();
    int bad = 0;
    for (int mode = 0; mode < 2; ++mode) {
    const bool prod = mode == 1;
    std::vector<std::vector<double>> tr(n), tt(n);
    for (int p = 0; p < P + 1; ++p)       // pass 0 warms up, not counted
        for (int i = 0; i < n; ++i) {
            if (prod) produce(it[i].L.in);
            double c = (double)one_call([&] { conv_layer(it[i].L, it[i].best); });
            if (p) tr[i].push_back(c);
        }
    for (int p = 0; p < P + 1; ++p)
        for (int i = 0; i < n; ++i) {
            if (prod) produce(it[i].L.in);
            double c = (double)one_call([&] { run_tile(it[i]); });
            if (p) tt[i].push_back(c);
        }
    const char* tag = prod ? "5net_producer" : "5net";
    double sr = 0, st = 0, sr_min = 0, st_min = 0;
    std::printf("slide 5, network order, %s: 22 layers with SiLU, M%s (median of %d passes)\n",
                prod ? "input just written by its producer" : "input last touched one pass earlier", unit, P);
    std::printf("  %-12s | %9s %9s | %s\n", "layer", "row", "tile+lay", "row choice (of N candidates)");
    for (int i = 0; i < n; ++i) {
        auto med = [](std::vector<double> v) { std::sort(v.begin(), v.end()); return v[v.size() / 2]; };
        const double r = med(tr[i]), t = med(tt[i]);
        const double rmin = *std::min_element(tr[i].begin(), tr[i].end());
        const double tmin = *std::min_element(tt[i].begin(), tt[i].end());
        sr += r; st += t; sr_min += rmin; st_min += tmin;
        const auto& Ly = *it[i].Ly;
        const size_t N = (size_t)Ly.K * Ly.H * Ly.H;
        std::vector<float> a(N), b(N);
        tensor_to_nchw(it[i].L.out, a.data());
        tensor_to_nchw(it[i].out2, b.data());
        const double d = max_rel_diff(b, a);
        if (d > 1e-5) { std::printf("  FAIL: %s row vs tile differ by %.3g\n", Ly.name, d); ++bad; }
        const auto& v = it[i].best;
        std::printf("  %-12s | %9.3f %9.3f | nw=%d chunk=%d rows_outer=%d pf=%d %s (%d)  diff %.2g\n", Ly.name, r / 1e6,
                    t / 1e6, v.nw, v.chunk_blocks, v.rows_outer, v.pf, gen_desc(v.nw, v.gen), it[i].ncand, d);
        const double mf = 2.0 * Ly.C * Ly.K * Ly.H * Ly.H / 1e6;
        std::fprintf(f, "%s,%s,%d,%d,%d,%.3f,row_best,%.0f,%.3f,nw=%d chunk=%d rows_outer=%d pf=%d %s of %d; min %.0f\n",
                     tag, Ly.name, Ly.C, Ly.K, Ly.H, mf, r, mf * 1e6 / r, v.nw, v.chunk_blocks, v.rows_outer, v.pf, gen_desc(v.nw, v.gen),
                     it[i].ncand, rmin);
        std::fprintf(f, "%s,%s,%d,%d,%d,%.3f,tile_plus_layout_silu,%.0f,%.3f,min %.0f; max_rel_diff=%.3g\n",
                     tag, Ly.name, Ly.C, Ly.K, Ly.H, mf, t, mf * 1e6 / t, tmin, d);
    }
    std::printf("  %-12s | %9.2f %9.2f |  sum of medians (team report: row 54.2, tile 62.7)\n", "total", sr / 1e6, st / 1e6);
    std::printf("  %-12s | %9.2f %9.2f |  sum of fastest passes\n", "", sr_min / 1e6, st_min / 1e6);
    std::fprintf(f, "%s,TOTAL22,,,,,row_best,%.0f,,fastest-pass sum %.0f\n%s,TOTAL22,,,,,tile_plus_layout_silu,%.0f,,fastest-pass sum %.0f\n",
                 tag, sr, sr_min, tag, st, st_min);
    }
    for (auto& m : it) {
        p5_destroy(m.ctx); std::free(m.yn);
        tensor_free(m.L.in); tensor_free(m.L.out); tensor_free(m.out2); conv_free(m.L.w);
    }
    return bad;
}

int main(int argc, char** argv) {
    std::setvbuf(stdout, nullptr, _IONBF, 0);  // keep partial output if it crashes
    counter_open();
    const char* csv = argc > 1 ? argv[1] : "bench_slides.csv";
    FILE* f = std::fopen(csv, "w");
    if (!f) { std::perror(csv); return 1; }
    const char* unit = g_fd >= 0 ? "cycles" : "ns";
    std::printf("slides 5 and 7, one core, %s (%s)\n", unit, TK_NATIVE ? "AVX2/FMA" : "SCALAR EMULATION - not meaningful");
    std::fprintf(f, "slide,layer,C,K,H,mflop,version,%s,flops_per_%s,detail\n", unit, g_fd >= 0 ? "cycle" : "ns");
    int bad = 0;

    // ------------------------------------------------------------ slide 5 --
    double tot_row = 0, tot_def = 0, tot_tile = 0, tot_tl = 0, tot_conv = 0;
    std::printf("slide 5: 22 layers, conv+bias, M%s per layer\n", unit);
    std::printf("  %-12s %4s %4s %4s | %9s %9s | %9s %9s %9s | %s\n", "layer", "C", "K", "H", "row best", "row dflt",
                "tile", "+layout", "layout", "max rel diff");
    for (int li = 0; li < kYolo1x1Count; ++li) {
        const Layer1x1& Ly = kYolo1x1[li];
        if (Ly.Cu) continue;
        const int C = Ly.C, K = Ly.K, H = Ly.H, S = H * H;
        const double mflop = 2.0 * C * K * S / 1e6;
        auto xv = randv((size_t)C * S, -1.f, 1.f);
        auto wv = randv((size_t)K * C, -1.f / std::sqrt((float)C), 1.f / std::sqrt((float)C));
        auto bv = randv(K, -0.5f, 0.5f);

        ConvLayer L;
        L.in = tensor_alloc(C, H, H); tensor_from_nchw(L.in, xv.data());
        L.out = tensor_alloc(K, H, H);
        L.w = pack_conv(wv.data(), bv.data(), K, C, 1, 1);
        L.stride = 1; L.silu = false;

        // row kernel: candidates, keep the fastest (more than 1% faster than the default)
        const ConvVariant dflt{5, false, 0, false};
        const double c_def = measure([&] { conv_layer(L, dflt); });
        double c_best = c_def;
        ConvVariant best = dflt;
        for (int nw : {5, 6})
            for (int cq : {0, 32})
                for (bool ro : {false, true}) {
                    ConvVariant v{nw, false, cq, ro};
                    if (cq >= L.w.nb) { if (cq != 0) continue; }
                    const double c = measure([&] { conv_layer(L, v); });
                    if (c < c_best * 0.99) { c_best = c; best = v; }
                }
        conv_layer(L, best);
        std::vector<float> yrow((size_t)K * S);
        tensor_to_nchw(L.out, yrow.data());

        // tile: dense NCHW, variant 1 (the retained one)
        void* ctx = p5_create(C, S, K, wv.data(), bv.data());
        if (!ctx) { std::printf("  p5_create failed for %s\n", Ly.name); ++bad; continue; }
        std::vector<float> xn((size_t)C * S), yn((size_t)K * S);
        to_nchw(L.in, xn.data());
        if (xn != xv) { std::printf("  FAIL: layout conversion %s\n", Ly.name); ++bad; }
        const double c_tile = measure([&] { p5_run(ctx, xn.data(), yn.data(), 1); });
        Tensor out2 = tensor_alloc(K, H, H);
        const double c_tl = measure([&] {
            to_nchw(L.in, xn.data());
            p5_run(ctx, xn.data(), yn.data(), 1);
            from_nchw(yn.data(), out2);
        });
        const double c_conv = measure([&] { to_nchw(L.in, xn.data()); from_nchw(yn.data(), out2); });
        std::vector<float> ytile((size_t)K * S);
        tensor_to_nchw(out2, ytile.data());
        const double diff = max_rel_diff(ytile, yrow);
        if (diff > 1e-5) { std::printf("  FAIL: tile and row kernel differ by %.3g on %s\n", diff, Ly.name); ++bad; }

        std::printf("  %-12s %4d %4d %4d | %9.3f %9.3f | %9.3f %9.3f %9.3f | %.2g\n", Ly.name, C, K, H, c_best / 1e6,
                    c_def / 1e6, c_tile / 1e6, c_tl / 1e6, c_conv / 1e6, diff);
        char det[96];
        std::snprintf(det, sizeof det, "nw=%d chunk_blocks=%d rows_outer=%d", best.nw, best.chunk_blocks, best.rows_outer);
        std::fprintf(f, "5,%s,%d,%d,%d,%.3f,row_best,%.0f,%.3f,%s\n", Ly.name, C, K, H, mflop, c_best, mflop * 1e6 / c_best, det);
        std::fprintf(f, "5,%s,%d,%d,%d,%.3f,row_default,%.0f,%.3f,nw=5 all-channels groups-outer\n", Ly.name, C, K, H, mflop, c_def, mflop * 1e6 / c_def);
        std::fprintf(f, "5,%s,%d,%d,%d,%.3f,tile,%.0f,%.3f,p5_run variant 1 on NCHW incl. its packing\n", Ly.name, C, K, H, mflop, c_tile, mflop * 1e6 / c_tile);
        std::fprintf(f, "5,%s,%d,%d,%d,%.3f,tile_plus_layout,%.0f,%.3f,layout->NCHW + p5_run + NCHW->layout\n", Ly.name, C, K, H, mflop, c_tl, mflop * 1e6 / c_tl);
        std::fprintf(f, "5,%s,%d,%d,%d,%.3f,layout_only,%.0f,,both conversions; max_rel_diff_tile_vs_row=%.3g\n", Ly.name, C, K, H, mflop, c_conv, diff);
        tot_row += c_best; tot_def += c_def; tot_tile += c_tile; tot_tl += c_tl; tot_conv += c_conv;
        p5_destroy(ctx);
        tensor_free(L.in); tensor_free(L.out); tensor_free(out2); conv_free(L.w);
    }
    std::printf("  %-27s | %9.2f %9.2f | %9.2f %9.2f %9.2f |  (team report: tile 62.7, row 54.2 M cycles)\n",
                "total, 22 layers", tot_row / 1e6, tot_def / 1e6, tot_tile / 1e6, tot_tl / 1e6, tot_conv / 1e6);
    std::fprintf(f, "5,TOTAL22,,,,,row_best,%.0f,,\n5,TOTAL22,,,,,row_default,%.0f,,\n5,TOTAL22,,,,,tile,%.0f,,\n"
                    "5,TOTAL22,,,,,tile_plus_layout,%.0f,,\n5,TOTAL22,,,,,layout_only,%.0f,,\n",
                 tot_row, tot_def, tot_tile, tot_tl, tot_conv);

    // ------------------------------------------------------------ slide 7 --
    double t_sep = 0, t_dir = 0, t_sh = 0;
    std::printf("slide 7: the two upsample-fed layers, conv+bias+SiLU, M%s\n", unit);
    for (int li = 0; li < kYolo1x1Count; ++li) {
        const Layer1x1& Ly = kYolo1x1[li];
        if (!Ly.Cu) continue;
        const int Cu = Ly.Cu, Ci = Ly.C - Ly.Cu, K = Ly.K, H = Ly.H, C = Ly.C;
        auto upv = randv((size_t)Cu * (H / 2) * (H / 2), -1.f, 1.f);
        auto inv = randv((size_t)Ci * H * H, -1.f, 1.f);
        auto wv = randv((size_t)K * C, -1.f / std::sqrt((float)C), 1.f / std::sqrt((float)C));
        auto bv = randv(K, -0.5f, 0.5f);
        ConvW w = pack_conv(wv.data(), bv.data(), K, C, 1, 1);
        // the concatenation buffer [up(Cu) | in(Ci)]: the producer of `in` writes into its view
        Tensor cat = tensor_alloc(C, H, H);
        Tensor up = tensor_alloc(Cu, H / 2, H / 2);
        tensor_from_nchw(up, upv.data());
        Tensor cu = tensor_view(cat, 0, Cu), ci = tensor_view(cat, Cu, Ci);
        tensor_from_nchw(ci, inv.data());

        ConvLayer L; L.in = cat; L.w = w; L.stride = 1; L.silu = true;
        Tensor o1 = tensor_alloc(K, H, H), o2 = tensor_alloc(K, H, H), o3 = tensor_alloc(K, H, H);
        L.out = o1;
        auto upsample = [&] {
            for (int b = 0; b < up.nblk(); ++b)
                for (int y = 0; y < H; ++y) {
                    const float* s = up.px(b, y / 2, 0);
                    float* d = cu.px(b, y, 0);
                    for (int x = 0; x < H; ++x) vstore(d + x * 8, vload(s + (x / 2) * 8));
                }
        };
        UpConvLayer U; U.up = up; U.in = ci; U.w = w; U.silu = true;
        U.out = o3;  // r3 bug: scratch was sized before U.out was set (16 floats; heap overflow)
        std::vector<float> scratch(upconv_scratch_floats(U) + 16);
        if (upconv_scratch_floats(U) != (size_t)(H / 2) * 16) { std::printf("  FAIL: scratch size\n"); return 1; }
        float* scr = (float*)(((uintptr_t)scratch.data() + 63) & ~(uintptr_t)63);
        const ConvVariant v{5, false, 0, false};
        const double c_up = measure(upsample);
        const double c_sep = measure([&] { upsample(); conv_layer(L, v); });
        U.out = o2;
        const double c_dir = measure([&] { upconv_direct_layer(U, v); });
        U.out = o3;
        const double c_sh = measure([&] { upconv_layer(U, v, scr); });
        const bool same = std::memcmp(o1.d, o2.d, sizeof(float) * (size_t)o1.nblk() * o1.bs) == 0 &&
                          std::memcmp(o1.d, o3.d, sizeof(float) * (size_t)o1.nblk() * o1.bs) == 0;
        if (!same) { std::printf("  FAIL: upsample versions differ on %s\n", Ly.name); ++bad; }
        const double mf_full = 2.0 * C * K * H * H / 1e6;
        const double mf_sh = mf_full - 2.0 * Cu * K * H * H / 1e6 * 0.75;
        std::printf("  %-12s Cu=%d Ci=%d K=%d %dx%d: separate %.3f (upsample %.3f), direct %.3f, shared %.3f; same bits: %s\n",
                    Ly.name, Cu, Ci, K, H, H, c_sep / 1e6, c_up / 1e6, c_dir / 1e6, c_sh / 1e6, same ? "yes" : "NO");
        std::fprintf(f, "7,%s,%d,%d,%d,%.3f,separate,%.0f,%.3f,upsample copy %.0f + conv\n", Ly.name, C, K, H, mf_full, c_sep, mf_full * 1e6 / c_sep, c_up);
        std::fprintf(f, "7,%s,%d,%d,%d,%.3f,direct,%.0f,%.3f,reads up at (y/2 x/2)\n", Ly.name, C, K, H, mf_full, c_dir, mf_full * 1e6 / c_dir);
        std::fprintf(f, "7,%s,%d,%d,%d,%.3f,shared,%.0f,%.3f,flops executed\n", Ly.name, C, K, H, mf_sh, c_sh, mf_sh * 1e6 / c_sh);
        t_sep += c_sep; t_dir += c_dir; t_sh += c_sh;
        tensor_free(cat); tensor_free(up); tensor_free(o1); tensor_free(o2); tensor_free(o3); conv_free(w);
    }
    std::printf("  total, both layers: separate %.2f, direct %.2f, shared %.2f M%s (team report: 17.1, 12.3, 6.9 M cycles)\n",
                t_sep / 1e6, t_dir / 1e6, t_sh / 1e6, unit);
    std::fprintf(f, "7,TOTAL2,,,,,separate,%.0f,,\n7,TOTAL2,,,,,direct,%.0f,,\n7,TOTAL2,,,,,shared,%.0f,,\n", t_sep, t_dir, t_sh);
    bad += slide5_network(f, unit);
    std::fclose(f);
    std::printf("%s (%d failures); CSV: %s\n", bad ? "FAIL" : "PASS", bad, csv);
    return bad ? 1 : 0;
}
