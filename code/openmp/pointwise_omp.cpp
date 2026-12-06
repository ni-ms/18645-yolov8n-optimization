#include "pointwise_omp.h"
// Same include order as code/optimized/candidate.cpp.
#include "../optimized/tuned_tiles.h"
#include "../optimized/fixed_tiles.h"
#include "../optimized/tail_tiles.h"
#include "../optimized/pack_tiles.h"
#include <algorithm>
#include <cstdint>
#include <stdexcept>
#include <omp.h>

namespace pointwise {
namespace {
constexpr int pack_stride = 80;  // sequential row pitch of the non-primary panel scratch

struct Weights {
    const float *w, *b, *wp5, *wp6, *wp8;
};

template<int M, int V>
inline void apply_fresh(const float* x, const float* w, const float* b, float* y,
                        int C, int XS, int YS, int kb, int ke, bool first) {
    if (first) fresh_tile<M, V, false, true>(x, w, b, y, C, XS, YS, kb, ke);
    else fresh_tile<M, V, false, false>(x, w, b, y, C, XS, YS, kb, ke);
}

// Primary C256/S400/O256: mirrors primary_layout<Compact=true,Stream> in candidate.cpp.
template<bool Stream>
void primary_item(const Weights& a, const float* x, float* y, float* packed, int p0, int block,
                  int g0, int g1, bool last_chunk, bool pack) {
    constexpr int C = 256, S = 400, XS = 16;
    const int width = std::min(block, S - p0);
    if (pack) {
        if (width == 64) pack_block_major<64>(x + p0, packed);
        else pack_block_major<16>(x + p0, packed);
    }
    for (int s = 0; s < width; s += 16) {
        const float* in = packed + (size_t)(s / 16) * C * 16;
        for (int o = g0 * 6; o < g1 * 6; o += 6)
            fixed_tile<6, true, 4, C, XS, S, false, true, Stream>(
                in, a.wp6 + (size_t)(o / 6) * C * 6, a.b + o, y + (size_t)o * S + p0 + s, 0, C);
        if (last_chunk)
            apply_fresh<4, 2>(in, a.w + (size_t)252 * C, a.b + 252,
                              y + (size_t)252 * S + p0 + s, C, XS, S, 0, C, true);
    }
}

// Other workloads: mirrors chunk_driver<C,S,O,M,U,0,false,Tail6,64,80,false,false,TailVec,false>.
template<int C, int S, int O, int M, int U, bool Tail6, bool TailVec>
void chunk_item(const Weights& a, const float* x, float* y, float* packed, int p0, int block,
                int g0, int g1, bool last_chunk, bool pack) {
    constexpr int XS = pack_stride;
    constexpr int KC = C == 384 ? 384 : 256;
    constexpr int Full = Tail6 && O % 5 == 1 ? O - 6 : (O / M) * M;
    static_assert(TailVec || S % 16 == 0, "masked spatial tails are not used by these workloads");
    const int width = std::min(block, S - p0);
    if (pack) {
        for (int k = 0; k < C; ++k) {
            int s = 0;
            for (; s <= width - 8; s += 8)
                _mm256_store_ps(packed + (size_t)k * XS + s, _mm256_loadu_ps(x + (size_t)k * S + p0 + s));
            for (; s < width; ++s) packed[(size_t)k * XS + s] = x[(size_t)k * S + p0 + s];
        }
    }
    const float* wp = M == 5 ? a.wp5 : a.wp6;
    for (int kb = 0; kb < C; kb += KC) {
        const int len = std::min(KC, C - kb);
        const bool first = kb == 0;
        const float* in = packed + (size_t)kb * XS;
        int s = 0;
        for (; s <= width - 16; s += 16) {
            for (int o = g0 * M; o < g1 * M; o += M) {
                const float* w = wp + (size_t)(o / M) * C * M + (size_t)kb * M;
                float* out = y + (size_t)o * S + p0 + s;
                if (first) fixed_tile<M, true, U, C, XS, S, false, true, false>(in + s, w, a.b + o, out, 0, len);
                else fixed_tile<M, true, U, C, XS, S, false, false, false>(in + s, w, a.b + o, out, 0, len);
            }
            if (!last_chunk) continue;
            if constexpr (Tail6 && O % 5 == 1)
                apply_fresh<6, 2>(in + s, a.w + (size_t)Full * C + kb, a.b + Full,
                                  y + (size_t)Full * S + p0 + s, C, XS, S, 0, len, first);
            else if constexpr (O % M > 0)
                apply_fresh<O % M, 2>(in + s, a.w + (size_t)Full * C + kb, a.b + Full,
                                      y + (size_t)Full * S + p0 + s, C, XS, S, 0, len, first);
        }
        if constexpr (TailVec) {
            // C384/S100/O256: four final positions, every output, owned by the last chunk.
            if (s < width && last_chunk && first) {
                int o = 0;
                for (; o <= O - 24; o += 24)
                    tail_tile<3, false, C, XS, S>(in + s, a.wp8 + (size_t)(o / 8) * C * 8, a.b + o,
                                                  y + (size_t)o * S + p0 + s);
                if constexpr (O % 24 == 16)
                    tail_tile<2, false, C, XS, S>(in + s, a.wp8 + (size_t)(o / 8) * C * 8, a.b + o,
                                                  y + (size_t)o * S + p0 + s);
            }
        }
    }
}

enum Shape { primary, c192, c512, c80, c384, unsupported };

Shape shape_of(int C, int S, int O) {
    if (C == 256 && S == 400 && O == 256) return primary;
    if (C == 192 && S == 1600 && O == 64) return c192;
    if (C == 512 && S == 400 && O == 256) return c512;
    if (C == 80 && S == 400 && O == 80) return c80;
    if (C == 384 && S == 100 && O == 256) return c384;
    return unsupported;
}

int group_size(Shape s) { return s == c80 || s == c384 ? 5 : 6; }
int full_outputs(Shape s, int O) { return s == c384 ? O - 6 : O / group_size(s) * group_size(s); }

bool overlap(const float* x, size_t nx, const float* y, size_t ny) {
    const auto a = reinterpret_cast<std::uintptr_t>(x), b = reinterpret_cast<std::uintptr_t>(y);
    return a < b + ny * sizeof(float) && b < a + nx * sizeof(float);
}
}  // namespace


bool ParallelConv::supported(int C, int S, int O) { return shape_of(C, S, O) != unsupported; }

ParallelConv::ParallelConv(int C, int S, int O, const float* weights, const float* bias, int max_threads)
    : C_(C), S_(S), O_(O), max_threads_(max_threads) {
    const Shape shape = shape_of(C, S, O);
    if (shape == unsupported) throw std::invalid_argument("unsupported 1x1 workload");
    if (!weights || max_threads < 1 || max_threads > max_supported_threads)
        throw std::invalid_argument("missing weights or thread count out of range");
    M_ = group_size(shape);
    groups_ = full_outputs(shape, O) / M_;
    w_.assign(weights, weights + (size_t)O * C);
    b_.assign(O, 0.f);
    if (bias) std::copy_n(bias, O, b_.begin());
    // Same packed layouts as P5Context: complete groups only, tails use w_.
    auto pack = [&](std::vector<float>& dst, int m) {
        dst.assign((size_t)(O / m) * C * m, 0.f);
        for (int g = 0; g < O / m; ++g)
            for (int k = 0; k < C; ++k)
                for (int j = 0; j < m; ++j)
                    dst[((size_t)g * C + k) * m + j] = w_[(size_t)(g * m + j) * C + k];
    };
    if (M_ == 5) pack(wp5_, 5);
    else pack(wp6_, 6);
    if (shape == c384) pack(wp8_, 8);
    scratch_stride_ = ((size_t)C * pack_stride + 15) / 16 * 16 + 16;
    scratch_.assign(scratch_stride_ * max_threads, 0.f);
    auto_plans_.resize(max_threads + 1);
    for (int t = 1; t <= max_threads; ++t) auto_plans_[t] = make_plan(t, 0, 0);
}

float* ParallelConv::scratch(int thread) const {
    auto p = reinterpret_cast<std::uintptr_t>(scratch_.data() + scratch_stride_ * thread);
    return reinterpret_cast<float*>((p + 63) & ~std::uintptr_t(63));
}

namespace {
// Cost model in FLOP-equivalents. Packing measured ~0.75 cycles/element against
// ~29 useful FLOP/cycle in the sequential kernel => ~22 FLOP per packed element.
constexpr double pack_cost_per_element = 22.0;
constexpr double item_overhead = 2000.0;
inline int chunk_lo(int k, int K, int G) { return (int)((long)k * G / K); }
}

ParallelConv::Plan ParallelConv::make_plan(int threads, int osplit, int block) const {
    Plan best;
    best.makespan = -1;
    const int tail = O_ - groups_ * M_;
    for (int W : {64, 16}) {
        if (block && W != block) continue;
        const int P = (S_ + W - 1) / W;
        for (int K = 1; K <= groups_; ++K) {
            if (osplit && K != std::min(osplit, groups_)) continue;
            const int n = P * K, T = std::min(threads, n);
            auto width = [&](int i) { return std::min(W, S_ - (i / K) * W); };
            // Known approximation: the C384 4-position tail (W=16 last block, or the last 4 of
            // a 36-wide W=64 block) is modelled as split across all K chunks, but run() gives it
            // to the last chunk. A corrected model changed C384 plans only at 7 and 20 threads and
            // measured mixed on ECE006 (-3% and +6.6%, ece_results/p4ab-20261206T220755Z), so the
            // measured planner is kept.
            auto compute = [&](int i) {
                const int k = i % K;
                const int outs = (chunk_lo(k + 1, K, groups_) - chunk_lo(k, K, groups_)) * M_ + (k == K - 1 ? tail : 0);
                return 2.0 * C_ * width(i) * outs + item_overhead;
            };
            auto pack = [&](int i) { return pack_cost_per_element * C_ * width(i); };
            double total = 0;
            for (int i = 0; i < n; ++i) total += compute(i) + pack(i) / K;
            Plan p;
            p.block = W;
            p.osplit = K;
            p.items = n;
            p.team = T;
            // Contiguous cost-balanced ranges: item i goes to the thread whose
            // share contains the midpoint of its amortized cost.
            p.start[0] = 0;
            int t = 1;
            double prefix = 0;
            for (int i = 0; i < n; ++i) {
                const double c = compute(i) + pack(i) / K;
                while (t < T && prefix + c / 2 >= total * t / T) p.start[t++] = i;
                prefix += c;
            }
            while (t <= T) p.start[t++] = n;
            // Exact modelled makespan: pack once per distinct block per thread.
            double worst = 0;
            for (int u = 0; u < T; ++u) {
                double cost = 0;
                int last = -1;
                for (int i = p.start[u]; i < p.start[u + 1]; ++i) {
                    cost += compute(i);
                    if (i / K != last) cost += pack(i), last = i / K;
                }
                worst = std::max(worst, cost);
            }
            p.makespan = worst;
            if (best.makespan < 0 || worst < best.makespan * 0.999 ||
                (worst <= best.makespan * 1.001 && n < best.items))
                best = p;
        }
    }
    return best;
}

ParallelConv::Plan ParallelConv::plan(int threads, int osplit, int block) const {
    if (threads < 1 || threads > max_threads_ || osplit < 0) return Plan{};
    if (block != 0 && block != 16 && block != 64) return Plan{};
    if (!osplit && !block) return auto_plans_[threads];
    return make_plan(threads, osplit, block);
}

int ParallelConv::run(const float* x, float* y, int threads, int osplit, int block) const {
    if (threads < 1 || threads > max_threads_ || osplit < 0) return 0;
    if (block != 0 && block != 16 && block != 64) return 0;
    if (!osplit && !block) return run(x, y, auto_plans_[threads]);
    return run(x, y, make_plan(threads, osplit, block));
}

int ParallelConv::run(const float* x, float* y, const Plan& p) const {
    if (!x || !y || p.team < 1 || p.team > max_threads_) return 0;
    if (overlap(x, (size_t)C_ * S_, y, (size_t)O_ * S_)) return 0;
    const Shape shape = shape_of(C_, S_, O_);
    const bool stream = shape == primary && (reinterpret_cast<std::uintptr_t>(y) & 63) == 0;
    const Weights a{w_.data(), b_.data(), wp5_.data(), wp6_.data(), wp8_.data()};
    const int G = groups_, K = p.osplit, W = p.block;
    int actual = 0;
    #pragma omp parallel num_threads(p.team)
    {
        const int t = omp_get_thread_num(), n = omp_get_num_threads();
        float* packed = scratch(t);
        int last_block = -1;
        #pragma omp master
        actual = n;
        // OpenMP may grant fewer than p.team threads (nested region, OMP_THREAD_LIMIT,
        // dynamic adjustment). Thread t then also runs ranges t+n, t+2n, ... so every
        // planned range is computed exactly once. With the full team this is one range,
        // as planned. last_block stays valid across ranges: the scratch still holds the
        // block this thread packed last, and per-output arithmetic is unchanged.
        for (int r = t; r < p.team; r += n)
        for (int i = p.start[r]; i < p.start[r + 1]; ++i) {
            const int q = i / K, k = i % K;
            const int p0 = q * W;
            const bool last = k == K - 1;
            if (std::min(W, S_ - p0) < 16 && !last) continue;
            const int g0 = chunk_lo(k, K, G), g1 = chunk_lo(k + 1, K, G);
            const bool pack = q != last_block;
            last_block = q;
            switch (shape) {
            case primary:
                if (stream) primary_item<true>(a, x, y, packed, p0, W, g0, g1, last, pack);
                else primary_item<false>(a, x, y, packed, p0, W, g0, g1, last, pack);
                break;
            case c192: chunk_item<192, 1600, 64, 6, 2, false, false>(a, x, y, packed, p0, W, g0, g1, last, pack); break;
            case c512: chunk_item<512, 400, 256, 6, 2, false, false>(a, x, y, packed, p0, W, g0, g1, last, pack); break;
            case c80: chunk_item<80, 400, 80, 5, 2, false, false>(a, x, y, packed, p0, W, g0, g1, last, pack); break;
            case c384: chunk_item<384, 100, 256, 5, 1, true, true>(a, x, y, packed, p0, W, g0, g1, last, pack); break;
            default: break;
            }
        }
        // Each issuing thread orders its own streaming stores before the join.
        if (stream) _mm_sfence();
    }
    return actual;
}
}  // namespace pointwise
