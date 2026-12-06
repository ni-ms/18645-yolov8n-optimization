// test_kernels.cpp - correctness tests for the team-design kernels.
//
//   1. convolution pass (3x3 s1, 3x3 s2, RGB, 1x1, shortcut, no-SiLU)
//      against a float64 reference, and every variant (tile width, prefetch,
//      chunk size, loop order, thread split) bit-identical to the first;
//   2. SiLU kernel against float64;
//   3. fused upsample + 1x1 with shared sums bit-identical to the unfused
//      upsample -> concatenation -> 1x1 pass;
//   4. fused SPPF pools equal three separate pools and a scalar reference.
//
// Build/run on ece006:  make test     (--full adds the YOLOv8n layer sizes)
// A non-x86 build uses the scalar emulation in vec8.h: a logic check only.
#include <cstdio>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <random>
#include <thread>
#include <vector>
#include <functional>
#include "conv.h"
#include "pool.h"

static int g_fail = 0;
// generated assembly variants: gen = 0 (intrinsics) and 1..gen_count(nw)
static const int kGen[] = {0, 1, 2, 3, 4, 5, 6};
static std::mt19937 g_rng(12345);

#define CHECK(cond, ...) do { if (!(cond)) { std::printf("  FAIL: " __VA_ARGS__); std::printf("\n"); ++g_fail; } } while (0)

static std::vector<float> randv(size_t n, float lo, float hi) {
    std::uniform_real_distribution<float> d(lo, hi);
    std::vector<float> v(n);
    for (auto& x : v) x = d(g_rng);
    return v;
}

static double silu64(double x) { return x / (1.0 + std::exp(-x)); }

// float64 direct convolution, NCHW, zero padding R/2
static std::vector<double> conv_ref(const std::vector<float>& in, int C, int H, int W,
                                    const std::vector<float>& w, const std::vector<float>& b,
                                    int K, int R, int stride, bool silu, const std::vector<float>* sc) {
    const int pad = R / 2, Ho = H / stride, Wo = W / stride;
    std::vector<double> out((size_t)K * Ho * Wo);
    for (int k = 0; k < K; ++k)
        for (int y = 0; y < Ho; ++y)
            for (int x = 0; x < Wo; ++x) {
                double s = b[k];
                for (int c = 0; c < C; ++c)
                    for (int r = 0; r < R; ++r)
                        for (int q = 0; q < R; ++q) {
                            int iy = y * stride + r - pad, ix = x * stride + q - pad;
                            if (iy < 0 || iy >= H || ix < 0 || ix >= W) continue;
                            s += (double)w[(((size_t)k * C + c) * R + r) * R + q] *
                                 in[((size_t)c * H + iy) * W + ix];
                        }
                if (silu) s = silu64(s);
                if (sc) s += (*sc)[((size_t)k * Ho + y) * Wo + x];
                out[((size_t)k * Ho + y) * Wo + x] = s;
            }
    return out;
}

static bool same_bits(const Tensor& a, const Tensor& b) {
    // whole padded planes, so the ring is compared too
    return std::memcmp(a.d, b.d, sizeof(float) * (size_t)a.nblk() * a.bs) == 0;
}

// Run a split layer: tids one after another (partition check) or as real threads.
static void run_split(int p, bool threads, const std::function<void(int, int)>& f) {
    if (!threads || p == 1) { for (int t = 0; t < p; ++t) f(t, p); return; }
    std::vector<std::thread> th;
    for (int t = 0; t < p; ++t) th.emplace_back(f, t, p);
    for (auto& x : th) x.join();
}

// ------------------------------------------------------------ 1. conv pass --
static void test_conv(const char* name, int C, int K, int H, int W, int R, int stride, bool silu, bool shortcut) {
    std::printf("conv %-28s C=%3d K=%3d %3dx%-3d %dx%d s%d%s%s\n", name, C, K, H, W, R, R, stride,
                silu ? " +SiLU" : "", shortcut ? " +shortcut" : "");
    const int Ho = H / stride, Wo = W / stride;
    auto xin = randv((size_t)C * H * W, -1.f, 1.f);
    const float ws = 1.0f / std::sqrt((float)(C * R * R));
    auto wv = randv((size_t)K * C * R * R, -ws, ws);
    auto bv = randv(K, -0.5f, 0.5f);
    auto scv = randv((size_t)K * Ho * Wo, -1.f, 1.f);

    ConvLayer L;
    L.in = tensor_alloc(C, H, W);
    tensor_from_nchw(L.in, xin.data());
    L.w = pack_conv(wv.data(), bv.data(), K, C, R, R);
    L.stride = stride;
    L.silu = silu;
    if (shortcut) { L.sc = tensor_alloc(K, Ho, Wo); tensor_from_nchw(L.sc, scv.data()); }

    // reference variant
    Tensor base = tensor_alloc(K, Ho, Wo);
    L.out = base;
    conv_layer(L, ConvVariant{});
    auto ref = conv_ref(xin, C, H, W, wv, bv, K, R, stride, silu, shortcut ? &scv : nullptr);
    std::vector<float> got((size_t)K * Ho * Wo);
    tensor_to_nchw(base, got.data());
    double maxd = 0, maxr = 0;
    for (size_t i = 0; i < got.size(); ++i) {
        maxd = std::fmax(maxd, std::fabs(got[i] - ref[i]));
        maxr = std::fmax(maxr, std::fabs(ref[i]));
    }
    std::printf("  max|diff| / max|ref| = %.3g\n", maxd / maxr);
    CHECK(maxd / maxr <= 1e-5, "%s: error %.3g against float64", name, maxd / maxr);

    // every variant, every split: same bits
    int nvar = 0, nbad = 0;
    const int chunks[] = {0, 1, 2};
    const int threads[] = {1, 3, 7};
    for (int nw : {5, 6})
        for (bool pf : {false, true})
            for (int cq : chunks)
                for (bool ro : {false, true})
                    for (int gen : kGen)
                    for (int p : threads) {
                        if (gen > gen_count(nw) || (gen && (pf || cq == 2))) continue;
                        ConvVariant v{nw, pf, cq, ro, gen};
                        Tensor o = tensor_alloc(K, Ho, Wo);
                        L.out = o;
                        run_split(p, p == 7, [&](int t, int pp) { conv_layer(L, v, t, pp); });
                        ++nvar;
                        if (!same_bits(o, base)) {
                            ++nbad;
                            if (nbad <= 3)
                                std::printf("  FAIL: variant nw=%d pf=%d chunk=%d rows_outer=%d p=%d differs\n",
                                            nw, pf, cq, ro, p);
                        }
                        tensor_free(o);
                    }
    std::printf("  %d variants x splits bit-identical: %s\n", nvar, nbad ? "NO" : "yes");
    g_fail += nbad;
    tensor_free(base); tensor_free(L.in); conv_free(L.w);
    if (shortcut) tensor_free(L.sc);
}

// --------------------------------------------------------------- 2. SiLU ----
static void test_silu() {
    std::printf("silu kernel\n");
    std::vector<float> xs;
    for (double x = -87.0; x <= 87.0; x += 1.0 / 512) xs.push_back((float)x);
    auto r = randv(1 << 16, -8.f, 8.f);
    xs.insert(xs.end(), r.begin(), r.end());
    xs.push_back(0.0f); xs.push_back(-0.0f); xs.push_back(1e-30f); xs.push_back(-1e-30f);
    while (xs.size() % 64) xs.push_back(1.0f);
    const size_t n = xs.size();
    float* src = (float*)tk_aligned_alloc(n * 4);
    float* dst = (float*)tk_aligned_alloc(n * 4);
    float* sc = (float*)tk_aligned_alloc(n * 4);
    std::memcpy(src, xs.data(), n * 4);
    auto scv = randv(n, -1.f, 1.f);
    std::memcpy(sc, scv.data(), n * 4);

    silu_rows(dst, src, nullptr, (int)(n / 8));
    double maxrel = 0, maxabs = 0;
    for (size_t i = 0; i < n; ++i) {
        const double ref = silu64(xs[i]);
        if (!std::isfinite(dst[i])) { CHECK(false, "silu(%g) = %g", xs[i], dst[i]); continue; }
        const double ad = std::fabs(dst[i] - ref);
        maxabs = std::fmax(maxabs, ad);
        if (std::fabs(ref) > 1e-30) maxrel = std::fmax(maxrel, ad / std::fabs(ref));
    }
    std::printf("  max relative error %.3g, max absolute %.3g (x in [-87, 87])\n", maxrel, maxabs);
    CHECK(maxrel <= 1e-6, "silu relative error %.3g", maxrel);

    // shortcut form: silu(x) + s, with the last multiply as an FMA
    silu_rows(dst, src, sc, (int)(n / 8));
    double maxd = 0;
    for (size_t i = 0; i < n; ++i) maxd = std::fmax(maxd, std::fabs(dst[i] - (silu64(xs[i]) + scv[i])));
    std::printf("  shortcut form: max absolute error %.3g\n", maxd);
    CHECK(maxd <= 1e-4 * 87, "silu+shortcut error %.3g", maxd);

    // every group size (1, 4, 8 vectors in step) gives the same bits
    {
        std::vector<float> g1(n), g4(n), g8(n);
        const int nv = (int)(n / 8);
        silu_vecs<false, 1>(dst, src, nullptr, nv); std::memcpy(g1.data(), dst, n * 4);
        silu_vecs<false, 4>(dst, src, nullptr, nv); std::memcpy(g4.data(), dst, n * 4);
        silu_vecs<false, 8>(dst, src, nullptr, nv); std::memcpy(g8.data(), dst, n * 4);
        CHECK(g1 == g4 && g1 == g8, "silu group sizes 1/4/8 differ");
        silu_vecs<true, 1>(dst, src, sc, nv - 3); std::memcpy(g1.data(), dst, n * 4);   // odd count: tail path
        silu_vecs<true, 8>(dst, src, sc, nv - 3); std::memcpy(g8.data(), dst, n * 4);
        CHECK(g1 == g8, "silu+shortcut group sizes 1/8 differ");
        std::printf("  group sizes 1/4/8 bit-identical: %s\n", (g1 == g8) ? "yes" : "NO");
    }

    // in place equals out of place
    std::vector<float> a(n);
    silu_rows(dst, src, nullptr, (int)(n / 8));
    std::memcpy(a.data(), dst, n * 4);
    silu_rows(src, src, nullptr, (int)(n / 8));
    CHECK(std::memcmp(a.data(), src, n * 4) == 0, "silu in place differs");
    std::free(src); std::free(dst); std::free(sc);
}

// ------------------------------------------- 3. fused upsample + 1x1 conv ----
static void test_upconv(int Cu, int Ci, int K, int H, int W) {
    std::printf("upsample+1x1 Cu=%d Ci=%d K=%d %dx%d (up %dx%d)\n", Cu, Ci, K, H, W, H / 2, W / 2);
    const int C = Cu + Ci;
    auto upv = randv((size_t)Cu * (H / 2) * (W / 2), -1.f, 1.f);
    auto inv = randv((size_t)Ci * H * W, -1.f, 1.f);
    const float ws = 1.0f / std::sqrt((float)C);
    auto wv = randv((size_t)K * C, -ws, ws);
    auto bv = randv(K, -0.5f, 0.5f);
    ConvW w = pack_conv(wv.data(), bv.data(), K, C, 1, 1);

    // unfused: upsample written into the concatenation buffer, then the 1x1 pass
    Tensor up = tensor_alloc(Cu, H / 2, W / 2), in = tensor_alloc(Ci, H, W);
    tensor_from_nchw(up, upv.data());
    tensor_from_nchw(in, inv.data());
    Tensor cat = tensor_alloc(C, H, W);
    Tensor cu = tensor_view(cat, 0, Cu), ci = tensor_view(cat, Cu, Ci);
    for (int b = 0; b < up.nblk(); ++b)
        for (int y = 0; y < H; ++y)
            for (int x = 0; x < W; ++x) std::memcpy(cu.px(b, y, x), up.px(b, y / 2, x / 2), 32);
    for (int b = 0; b < in.nblk(); ++b)
        for (int y = 0; y < H; ++y) std::memcpy(ci.px(b, y, 0), in.px(b, y, 0), 32 * (size_t)W);

    ConvLayer L;
    L.in = cat; L.w = w; L.stride = 1; L.silu = true;
    Tensor base = tensor_alloc(K, H, W);
    L.out = base;
    conv_layer(L, ConvVariant{});

    // float64 check of the unfused result
    std::vector<float> catv((size_t)C * H * W);
    tensor_to_nchw(cat, catv.data());
    auto ref = conv_ref(catv, C, H, W, wv, bv, K, 1, 1, true, nullptr);
    std::vector<float> got((size_t)K * H * W);
    tensor_to_nchw(base, got.data());
    double maxd = 0, maxr = 0;
    for (size_t i = 0; i < got.size(); ++i) {
        maxd = std::fmax(maxd, std::fabs(got[i] - ref[i]));
        maxr = std::fmax(maxr, std::fabs(ref[i]));
    }
    std::printf("  unfused vs float64: %.3g\n", maxd / maxr);
    CHECK(maxd / maxr <= 1e-5, "upconv unfused error %.3g", maxd / maxr);

    UpConvLayer U;
    U.up = up; U.in = in; U.w = w; U.silu = true;
    int nvar = 0, nbad = 0;
    for (int nw : {5, 6})
        for (bool pf : {false, true})
            for (int cq : {0, 1, 3})
                for (bool ro : {false, true})
                    for (int gen : kGen)
                    for (int p : {1, 4, 7}) {
                        if (gen > gen_count(nw) || (gen && (pf || cq == 3))) continue;
                        ConvVariant v{nw, pf, cq, ro, gen};
                        Tensor o = tensor_alloc(K, H, W);
                        U.out = o;
                        std::vector<float*> scr(p);
                        for (auto& s : scr) s = (float*)tk_aligned_alloc(sizeof(float) * upconv_scratch_floats(U));
                        run_split(p, p == 7, [&](int t, int pp) { upconv_layer(U, v, scr[t], t, pp); });
                        for (auto s : scr) std::free(s);
                        ++nvar;
                        if (!same_bits(o, base)) {
                            ++nbad;
                            if (nbad <= 3)
                                std::printf("  FAIL: fused nw=%d pf=%d chunk=%d rows_outer=%d p=%d differs from unfused\n",
                                            nw, pf, cq, ro, p);
                        }
                        tensor_free(o);
                    }
    std::printf("  fused == unfused, bit for bit, in %d variants x splits: %s\n", nvar, nbad ? "NO" : "yes");
    g_fail += nbad;
    nvar = 0; nbad = 0;
    for (int nw : {5, 6})
        for (int cq : {0, 1, 3})
            for (bool ro : {false, true})
                for (int p : {1, 4, 7}) {
                    ConvVariant v{nw, false, cq, ro};
                    Tensor o = tensor_alloc(K, H, W);
                    U.out = o;
                    run_split(p, p == 7, [&](int t, int pp) { upconv_direct_layer(U, v, t, pp); });
                    ++nvar;
                    if (!same_bits(o, base)) {
                        ++nbad;
                        if (nbad <= 3) std::printf("  FAIL: direct nw=%d chunk=%d rows_outer=%d p=%d differs\n", nw, cq, ro, p);
                    }
                    tensor_free(o);
                }
    std::printf("  direct read (no shared sums) == unfused, bit for bit, in %d variants x splits: %s\n", nvar,
                nbad ? "NO" : "yes");
    g_fail += nbad;
    tensor_free(base); tensor_free(cat); tensor_free(up); tensor_free(in); conv_free(w);
}

// ------------------------------------------------------------ 4. SPPF -------
static void pool_ref(const std::vector<float>& in, std::vector<float>& out, int C, int H, int W) {
    for (int c = 0; c < C; ++c)
        for (int y = 0; y < H; ++y)
            for (int x = 0; x < W; ++x) {
                float m = -INFINITY;
                for (int dy = -2; dy <= 2; ++dy)
                    for (int dx = -2; dx <= 2; ++dx) {
                        int iy = y + dy, ix = x + dx;
                        if (iy >= 0 && iy < H && ix >= 0 && ix < W)
                            m = std::fmax(m, in[((size_t)c * H + iy) * W + ix]);
                    }
                out[((size_t)c * H + y) * W + x] = m;
            }
}

static void test_sppf(int C, int H, int W) {
    std::printf("SPPF fused pools C=%d %dx%d\n", C, H, W);
    auto xv = randv((size_t)C * H * W, -0.3f, 3.f);
    Tensor cat = tensor_alloc(4 * C, H, W);
    SppfLayer L{tensor_view(cat, 0, C), tensor_view(cat, C, C), tensor_view(cat, 2 * C, C), tensor_view(cat, 3 * C, C)};
    tensor_from_nchw(L.x, xv.data());

    // scalar reference
    std::vector<float> r1(xv.size()), r2(xv.size()), r3(xv.size());
    pool_ref(xv, r1, C, H, W); pool_ref(r1, r2, C, H, W); pool_ref(r2, r3, C, H, W);
    std::vector<float> want;
    want.insert(want.end(), xv.begin(), xv.end());
    want.insert(want.end(), r1.begin(), r1.end());
    want.insert(want.end(), r2.begin(), r2.end());
    want.insert(want.end(), r3.begin(), r3.end());

    // three separate passes with the row kernel
    Tensor sep = tensor_alloc(4 * C, H, W);
    std::vector<float> tmp((size_t)C * H * W);
    tensor_to_nchw(L.x, tmp.data());
    Tensor sx = tensor_view(sep, 0, C);
    tensor_from_nchw(sx, tmp.data());
    float* scr = (float*)tk_aligned_alloc(sizeof(float) * pool_state_floats(W));
    for (int k = 0; k < 3; ++k)
        for (int b = 0; b < C / 8; ++b)
            maxpool5_rows(tensor_view(sep, k * C, C), tensor_view(sep, (k + 1) * C, C), scr, b);
    std::free(scr);
    std::vector<float> got((size_t)4 * C * H * W);
    tensor_to_nchw(sep, got.data());
    CHECK(got == want, "separate pools differ from the scalar reference");

    int nbad = 0, nvar = 0;
    for (bool pf : {false, true})
        for (int p : {1, 3, 7}) {
            Tensor o = tensor_alloc(4 * C, H, W);
            SppfLayer F{tensor_view(o, 0, C), tensor_view(o, C, C), tensor_view(o, 2 * C, C), tensor_view(o, 3 * C, C)};
            tensor_from_nchw(F.x, xv.data());
            std::vector<float*> s(p);
            for (auto& q : s) q = (float*)tk_aligned_alloc(sizeof(float) * sppf_scratch_floats(F));
            run_split(p, p == 7, [&](int t, int pp) { sppf_fused(F, s[t], pf, t, pp); });
            for (auto q : s) std::free(q);
            ++nvar;
            if (!same_bits(o, sep)) { ++nbad; std::printf("  FAIL: fused pools pf=%d p=%d differ\n", pf, p); }
            tensor_free(o);
        }
    std::printf("  separate == reference: %s; fused == separate in %d variants: %s\n",
                got == want ? "yes" : "NO", nvar, nbad ? "NO" : "yes");
    g_fail += nbad;
    tensor_free(sep); tensor_free(cat);
}

int main(int argc, char** argv) {
    const bool full = argc > 1 && std::strcmp(argv[1], "--full") == 0;
    std::printf("team kernels: %s build%s\n\n", TK_NATIVE ? "AVX2/FMA (native)" : "SCALAR EMULATION (logic check only)",
#ifdef TK_GEN
                " + generated 1x1 assembly kernel");
#else
                "");
#endif

    test_silu();
    test_conv("1x1", 32, 32, 20, 20, 1, 1, true, false);
    test_conv("1x1 odd width", 24, 48, 6, 14, 1, 1, true, false);
    test_conv("1x1 head, no SiLU", 80, 80, 8, 8, 1, 1, false, false);
    test_conv("1x1 partial last block", 20, 32, 6, 14, 1, 1, true, false);  // C % 8 != 0: one-tap tail path
    test_conv("3x3 s1", 16, 16, 20, 20, 3, 1, true, false);
    test_conv("3x3 s1 bottleneck+shortcut", 16, 16, 12, 18, 3, 1, true, true);
    test_conv("3x3 s2", 16, 32, 20, 20, 3, 2, true, false);
    test_conv("3x3 s2 RGB", 3, 16, 32, 32, 3, 2, true, false);
    test_upconv(32, 16, 32, 12, 20);
    test_sppf(16, 20, 20);
    test_sppf(8, 7, 9);
    if (full) {  // the YOLOv8n (n-scale) layers of these kinds, 640x640 input
        test_conv("C2f.cv1 1x1 80x80", 64, 64, 80, 80, 1, 1, true, false);
        test_conv("SPPF.cv2 1x1 20x20", 512, 256, 20, 20, 1, 1, true, false);
        test_conv("3x3 s1 bottleneck 40x40", 64, 64, 40, 40, 3, 1, true, true);
        test_conv("RGB 3x3 s2 640->320", 3, 16, 160, 160, 3, 2, true, false);
        test_upconv(256, 128, 128, 40, 40);  // head: up(P5) + P4 -> C2f.cv1
        test_upconv(128, 64, 64, 80, 80);    // head: up(P4) + P3 -> C2f.cv1
        test_sppf(128, 20, 20);
    }
    std::printf("\n%s (%d failures)\n", g_fail ? "FAIL" : "PASS", g_fail);
    return g_fail ? 1 : 0;
}
