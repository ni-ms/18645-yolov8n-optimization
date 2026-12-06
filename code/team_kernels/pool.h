// pool.h - the 5x5 max-pool row kernel (stride 1, padding 2) and the SPPF
// pass that runs the three pools one after another in one pass
// (report Sec. III-C, Listing 4, and Sec. IV-A "The three pools are one pass").
//
// Along a row, with p[n] = max(x[n], x[n+1]) and q[n] = max(p[n], p[n+2]),
// h[c] = max(q[c-2], x[c+2]) is the maximum over 5 pixels for 3 vmaxps per
// pixel. Over the rows, three line buffers keep the running maxima:
//   P = max(h, h of the row above)                 (buffer hb)
//   Q = max(P, P of two rows ago)                  (buffers pb[0], pb[1])
//   out[r-2] = max(h, Q of the last row)           (buffer qb)
// giving 6 vmaxps per output vector. Padding is -inf, so the values are those
// of a padded max-pool. In the fused pass, the row that pool 1 completes goes
// through pool 2 at once (while it is in L1) and that result through pool 3;
// each result is written once into its channel range of the concatenation
// buffer. When a pool starts an input row it requests the output row that its
// next call will write (prefetchw).
#pragma once
#include <limits>
#include "vec8.h"
#include "layout.h"

#define TK_POOL_AI inline __attribute__((always_inline))

struct PoolState {
    float* hb = nullptr;      // W*8: h of the previous row
    float* pb[2] = {nullptr, nullptr};  // W*8 each: P of rows r-2 / r-1 (alternating)
    float* qb = nullptr;      // W*8: Q of the previous row
    int W = 0;
    int r = 0;                // input rows consumed (including -inf flush rows)
};

static inline size_t pool_state_floats(int W) { return (size_t)4 * W * 8; }

static inline void pool_state_init(PoolState& s, float* buf, int W) {
    s.W = W; s.r = 0;
    s.hb = buf; s.pb[0] = buf + W * 8; s.pb[1] = buf + 2 * W * 8; s.qb = buf + 3 * W * 8;
    const float ninf = -std::numeric_limits<float>::infinity();
    for (size_t i = 0; i < pool_state_floats(W); ++i) buf[i] = ninf;
}

namespace tk_pool {

// The row-to-row part for one pixel: 3 vmaxps, 3 loads, 3-4 stores.
template <bool EMIT>
static TK_POOL_AI void vert(const PoolState& s, float* pbr, float* out, ptrdiff_t c, v8 h) {
    const v8 P = vmax(vload(s.hb + c), h);   // P = max(h, h of the row above)
    vstore(s.hb + c, h);
    const v8 Q = vmax(vload(pbr + c), P);    // Q = max(P, P of two rows ago)
    vstore(pbr + c, P);
    if (EMIT) vstore(out + c, vmax(vload(s.qb + c), h));  // out = max(h, Q of the last row)
    vstore(s.qb + c, Q);
}

// Round r1: r0's counts showed 3 branches per pixel step (edge checks inside
// the loop). Now: prologue n = 0, 1; branch-free main loop n = 2..W-1 (two
// pixels per iteration); epilogue n = W, W+1 with -inf.
template <bool EMIT>
static void row(PoolState& s, const float* in, float* out) {
    const int W = s.W;
    const v8 ninf = vset1(-std::numeric_limits<float>::infinity());
    float* pbr = s.pb[s.r & 1];
    if (!in) {  // a row past the bottom edge: h = -inf everywhere
        for (int c = 0; c < W; ++c) vert<EMIT>(s, pbr, out, (ptrdiff_t)c * 8, ninf);
        return;
    }
    // after n = 0, 1 (see the recurrences above): x[n-1], p[n-3], p[n-2], q[n-4]
    const v8 x0 = vload(in), x1 = vload(in + 8);
    v8 xm1 = x1, pm3 = x0, pm2 = vmax(x0, x1), qm4 = pm2;
    int n = 2;
#define TK_POOL_STEP(XN)                                                    \
    {                                                                       \
        const v8 xn = (XN);                                                 \
        const v8 h = vmax(qm4, xn);      /* h[n-2] = max(q[n-4], x[n]) */   \
        const v8 pm1 = vmax(xm1, xn);    /* p[n-1] = max(x[n-1], x[n]) */   \
        qm4 = vmax(pm3, pm1);            /* q[n-3] = max(p[n-3], p[n-1]) */ \
        xm1 = xn; pm3 = pm2; pm2 = pm1;                                     \
        vert<EMIT>(s, pbr, out, (ptrdiff_t)(n - 2) * 8, h);                 \
        ++n;                                                                \
    }
    for (; n + 1 < W; ) {   // two pixels per iteration
        TK_POOL_STEP(vload(in + (ptrdiff_t)n * 8));
        TK_POOL_STEP(vload(in + (ptrdiff_t)n * 8));
    }
    if (n < W) TK_POOL_STEP(vload(in + (ptrdiff_t)n * 8));
    TK_POOL_STEP(ninf);   // n = W
    TK_POOL_STEP(ninf);   // n = W + 1
#undef TK_POOL_STEP
}

}  // namespace tk_pool

// Consume input row s.r (in: W >= 2 pixels of 8 channels, or nullptr for a
// -inf row past the bottom edge). If s.r >= 2, write output row s.r-2 to out.
// next_out: the row the next call will write (prefetched for writing), or nullptr.
static inline void pool_row(PoolState& s, const float* in, float* out, float* next_out, bool prefetch) {
    assert(s.W >= 2);
    if (prefetch && next_out)
        for (int i = 0; i < s.W * 8; i += 16) vprefetchw(next_out + i);
    if (s.r >= 2) tk_pool::row<true>(s, in, out);
    else          tk_pool::row<false>(s, in, out);
    s.r++;
}

// --------------------------------------------------------------- SPPF pass --
// x, p1, p2, p3: four views (C channels each, H x W) of the concatenation
// buffer [x | p1 | p2 | p3]; p_{k+1} = maxpool5(p_k), p_0 = x.
struct SppfLayer {
    Tensor x, p1, p2, p3;
};

static inline size_t sppf_scratch_floats(const SppfLayer& L) { return 3 * pool_state_floats(L.x.W); }

// Split by blocks of 8 channels: thread tid of p takes blocks [nb t/p, nb (t+1)/p).
static inline void sppf_fused(const SppfLayer& L, float* scratch, bool prefetch, int tid = 0, int p = 1) {
    const int nb = L.x.nblk(), H = L.x.H, W = L.x.W;
    const int b0 = (int)((long long)nb * tid / p), b1 = (int)((long long)nb * (tid + 1) / p);
    const Tensor* dst[3] = {&L.p1, &L.p2, &L.p3};
    for (int b = b0; b < b1; ++b) {
        PoolState st[3];
        for (int k = 0; k < 3; ++k) pool_state_init(st[k], scratch + k * pool_state_floats(W), W);

        // Feed one input row (or a -inf row) to pool k; pass its output row on.
        auto feed = [&](auto&& self, int k, const float* in) -> void {
            const int o = st[k].r - 2;
            float* out = o >= 0 ? dst[k]->px(b, o, 0) : nullptr;
            float* nxt = (o + 1 >= 0 && o + 1 < H) ? dst[k]->px(b, o + 1, 0) : nullptr;
            pool_row(st[k], in, out, nxt, prefetch);
            if (o >= 0 && k < 2) self(self, k + 1, out);
        };
        for (int r = 0; r < H; ++r) feed(feed, 0, L.x.px(b, r, 0));
        for (int k = 0; k < 3; ++k)           // flush: two -inf rows per pool,
            for (int f = 0; f < 2; ++f)       // in order, so pool k+1 sees all rows
                feed(feed, k, nullptr);
    }
}

// The three pools as three separate passes (the unfused version, for tests).
static inline void maxpool5_rows(const Tensor& in, const Tensor& out, float* scratch, int b) {
    PoolState st;
    pool_state_init(st, scratch, in.W);
    for (int r = 0; r < in.H + 2; ++r) {
        const int o = r - 2;
        pool_row(st, r < in.H ? in.px(b, r, 0) : nullptr, o >= 0 ? out.px(b, o, 0) : nullptr, nullptr, false);
    }
}
