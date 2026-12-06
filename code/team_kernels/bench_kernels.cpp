// bench_kernels.cpp - each kernel alone with its data in L1, as in the
// report's Table II (convolution, flops per cycle), Table III (SiLU, cycles
// per output vector) and Fig. 1 (max-pool, vmaxps per cycle).
//
// ece006 only: pin to one core, e.g.  taskset -c 2 ./bench_kernels
// Cycles are core cycles from perf_event_open (PERF_COUNT_HW_CPU_CYCLES, user
// mode); the median of 11 repetitions is printed. Without perf access the
// program reports nanoseconds instead.
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <algorithm>
#include <chrono>
#include <random>
#include <vector>
#include "conv.h"
#include "pool.h"

#if defined(__linux__)
#include <linux/perf_event.h>
#include <sys/ioctl.h>
#include <sys/syscall.h>
#include <unistd.h>
static int g_fd = -1;
static void counter_open() {
    perf_event_attr a;
    std::memset(&a, 0, sizeof a);
    a.type = PERF_TYPE_HARDWARE;
    a.size = sizeof a;
    a.config = PERF_COUNT_HW_CPU_CYCLES;
    a.exclude_kernel = 1;
    a.exclude_hv = 1;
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

template <class F>
static double median_per_rep(F&& f, int reps) {
    std::vector<double> v;
    for (int i = 0; i < 3; ++i) f();  // warm the caches
    for (int k = 0; k < 11; ++k) {
        uint64_t t0 = counter_read();
        for (int i = 0; i < reps; ++i) f();
        uint64_t t1 = counter_read();
        v.push_back((double)(t1 - t0) / reps);
    }
    std::sort(v.begin(), v.end());
    return v[v.size() / 2];
}

static std::mt19937 rng(7);
static void fill(float* p, size_t n) {
    std::uniform_real_distribution<float> d(-1, 1);
    for (size_t i = 0; i < n; ++i) p[i] = d(rng);
}

// One output row of 16 output channels, all chunks, data in L1.
static void bench_conv(int C, int R, int W, int nw, bool pf, int gen = 0) {
    Tensor in = tensor_alloc(C, R == 3 ? 3 : 1, W);
    for (int b = 0; b < in.nblk(); ++b)
        for (int y = 0; y < in.H; ++y) fill(in.px(b, y, 0), (size_t)W * 8);
    std::vector<float> w((size_t)16 * C * R * R), bias(16);
    fill(w.data(), w.size());
    ConvW cw = pack_conv(w.data(), bias.data(), 16, C, R, R);
    Tensor out = tensor_alloc(16, 1, W);
    ConvLayer L;
    L.in = in; L.out = out; L.w = cw; L.stride = 1; L.silu = false;
    // R=3: use the middle input row so all three input rows are real data
    RowCall a = tk_detail::conv_rowcall(L, 0, 0, 0, cw.nb);
    if (R == 3) a.in = in.px(0, 0, -1);
    const ConvVariant v{nw, pf, 0, false, gen};
    const double cyc = median_per_rep([&] { rowk_v(a, INIT_BIAS, v); }, 2000);
    const double flops = 2.0 * 16 * C * R * R * W;
    std::printf("  %dx%d C=%-4d W=%-3d %d-wide%s %-22s %8.1f %s/row  %5.2f flops/%s\n", R, R, C, W, nw,
                pf ? " pf" : "   ", gen_desc(nw, gen), cyc, g_fd >= 0 ? "cyc" : "ns", flops / cyc, g_fd >= 0 ? "cycle" : "ns");
    tensor_free(in); tensor_free(out); conv_free(cw);
}

template <int G>
static void bench_silu(int nvec) {
    float* x = (float*)tk_aligned_alloc((size_t)nvec * 32);
    float* y = (float*)tk_aligned_alloc((size_t)nvec * 32);
    fill(x, (size_t)nvec * 8);
    const double cyc = median_per_rep([&] { silu_vecs<false, G>(y, x, nullptr, nvec); }, 2000);
    std::printf("  silu %d vectors, %d in step: %.2f %s per output vector (team: 11.66 in step, 10.24 final)\n",
                nvec, G, cyc / nvec, g_fd >= 0 ? "cycles" : "ns");
    std::free(x); std::free(y);
}

// FMA throughput with K independent chains (the report's 1-12 chain test):
// cycles per FMA = max(latency / K, 1/2). Also shows whether this core is
// getting its full peak now (e.g. a busy hyper-thread sibling halves it).
// Round r2 fix: r1 kept the accumulators in memory (captured by reference),
// so it measured a store/load round trip (12 cycles) and the store port
// (1 per cycle), not the FMA. Now they are locals of a non-inlined function.
static volatile float g_sink;
template <int K>
__attribute__((noinline)) static v8 chains_run(int n, v8 m, v8 c) {
    v8 acc[K];
#pragma GCC unroll 16
    for (int j = 0; j < K; ++j) acc[j] = vset1(1.0f + j * 1e-3f);
    for (int i = 0; i < n; ++i) {
#pragma GCC unroll 16
        for (int j = 0; j < K; ++j) {
            acc[j] = vfmadd(acc[j], m, c);
            __asm__ volatile("" : "+x"(acc[j]));  // r3: keep every FMA; r2's call was folded away
        }
    }
    v8 s = acc[0];
#pragma GCC unroll 16
    for (int j = 1; j < K; ++j) s = vmax(s, acc[j]);
    return s;
}

template <int K>
static void bench_chains() {
    const int N = 4096;
    const v8 m = vset1(0.999999f), c = vset1(1e-7f);
    const double cyc = median_per_rep([&] {
        alignas(32) float out[8];
        vstore(out, chains_run<K>(N, m, c));
        g_sink = out[0];
    }, 20);
    const double per_fma = cyc / ((double)N * K);
    std::printf("  %2d chains: %.3f %s per FMA  -> %5.2f flops/%s (peak 32)\n", K, per_fma,
                g_fd >= 0 ? "cycles" : "ns", 16.0 / per_fma, g_fd >= 0 ? "cycle" : "ns");
}

static void bench_pool(int W) {
    float* buf = (float*)tk_aligned_alloc(sizeof(float) * pool_state_floats(W));
    float* in = (float*)tk_aligned_alloc((size_t)W * 32);
    float* out = (float*)tk_aligned_alloc((size_t)W * 32);
    fill(in, (size_t)W * 8);
    PoolState s;
    pool_state_init(s, buf, W);
    const double cyc = median_per_rep([&] { s.r = 2; pool_row(s, in, out, nullptr, false); }, 4000);
    std::printf("  pool row W=%d: %.2f vmaxps per %s (6 per output vector; port-1 peak 1.00)\n", W,
                6.0 * W / cyc, g_fd >= 0 ? "cycle" : "ns");
    std::free(buf); std::free(in); std::free(out);
}

int main() {
    counter_open();
    std::printf("team kernels alone, data in L1 (%s, %s)\n", TK_NATIVE ? "AVX2/FMA" : "SCALAR EMULATION - not meaningful",
                g_fd >= 0 ? "core cycles from perf" : "nanoseconds: perf_event_open unavailable");
    std::printf("FMA chains on this core now (latency 5, 2 per cycle expected -> 10+ chains reach 32)\n");
    bench_chains<1>(); bench_chains<2>(); bench_chains<4>(); bench_chains<6>(); bench_chains<8>();
    bench_chains<10>(); bench_chains<12>();
    std::printf("convolution row kernel (Table II: peak 32 flops/cycle)\n");
    for (int nw : {5, 6})
        for (int C : {8, 16, 32}) bench_conv(C, 3, 20, nw, false);
    for (int C : {8, 16, 32}) bench_conv(C, 3, 20, 5, true);
    for (int nw : {5, 6})
        for (int C : {32, 64, 128}) bench_conv(C, 1, 20, nw, false);
    std::printf("generated 1x1 row kernel, every schedule variant (Table II, team: 28.8 / 30.2 / 30.9 at C = 32/64/128, 5 wide; C = 256/512: input+weights exceed L1)\n");
    for (int nw : {5, 6})
        for (int g = 1; g <= gen_count(nw); ++g)
            for (int C : {32, 64, 128, 256, 512}) bench_conv(C, 1, 20, nw, false, g);  // C >= 256: data exceed L1
    std::printf("SiLU kernel (Table III)\n");
    bench_silu<1>(160);
    bench_silu<4>(160);
    bench_silu<8>(160);
    std::printf("max-pool row kernel (Fig. 1)\n");
    bench_pool(20);
    bench_pool(80);
    return 0;
}
