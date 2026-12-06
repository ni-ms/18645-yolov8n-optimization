// rowk.h - the convolution row kernel (report Sec. III-A, Listing 1).
//
// One tile = NW output pixels (5 or 6) x 16 output channels = 2*NW vector
// sums (10 or 12, "latency x throughput" of the FMA ports). Per input channel
// of one tap the tile loads the 16 weights of that channel (two vectors, one
// 64-byte line) and broadcasts one input value per pixel; every weight vector
// feeds NW FMAs and every broadcast feeds 2.
//
// The loop over the tiles of an output row is inside the kernel. The sums
// start from the bias, from stored partial sums (a later chunk of input
// channels), or - for the fused upsample - from a half-resolution row t[x/2].
// The same kernel covers 3x3 stride 1, 3x3 stride 2, the 3-channel RGB layer
// (a short last channel block) and 1x1 (one tap).
//
// Summation order of every output (identical for every tile width, prefetch
// setting, loop order, chunk size that is a whole number of 8-channel blocks,
// and thread split):  bias, then for each 8-channel block b, for each tap
// (r, s), for each channel of b in order.
//
// The team's kernels are assembly emitted by generator scripts; this is a C++
// intrinsics reconstruction of the same tile, register plan and loop nest, so
// the instruction order is the compiler's.
#pragma once
#include "vec8.h"
#include "layout.h"

// ---------------------------------------------------------------- weights --
// Packed in the order the kernel reads them: [K/16][nb][R*S][8][16].
// The 16 weights of one (block, tap, channel) step are one 64-byte line.
struct ConvW {
    float* w = nullptr;
    float* bias = nullptr;   // K floats, 32-byte aligned
    int K = 0, C = 0, R = 0, S = 0, nb = 0;
    ptrdiff_t group_stride() const { return (ptrdiff_t)nb * R * S * 128; }  // floats per 16 outputs
    ptrdiff_t block_stride() const { return (ptrdiff_t)R * S * 128; }       // floats per 8 inputs
};

// w_kcrs: dense [K][C][R][S]; bias: [K]. K must be a multiple of 16.
static inline ConvW pack_conv(const float* w_kcrs, const float* bias, int K, int C, int R, int S) {
    assert(K % 16 == 0);
    ConvW cw;
    cw.K = K; cw.C = C; cw.R = R; cw.S = S; cw.nb = (C + 7) / 8;
    cw.w = (float*)tk_aligned_alloc(sizeof(float) * (size_t)(K / 16) * cw.group_stride());
    cw.bias = (float*)tk_aligned_alloc(sizeof(float) * (size_t)K);
    for (int k = 0; k < K; ++k) cw.bias[k] = bias ? bias[k] : 0.0f;
    for (int g = 0; g < K / 16; ++g)
        for (int b = 0; b < cw.nb; ++b)
            for (int r = 0; r < R; ++r)
                for (int s = 0; s < S; ++s)
                    for (int cc = 0; cc < 8; ++cc)
                        for (int j = 0; j < 16; ++j) {
                            int k = g * 16 + j, c = b * 8 + cc;
                            float v = c < C ? w_kcrs[(((size_t)k * C + c) * R + r) * S + s] : 0.0f;
                            cw.w[g * cw.group_stride() + b * cw.block_stride() +
                                 (r * S + s) * 128 + cc * 16 + j] = v;
                        }
    return cw;
}
static inline void conv_free(ConvW& cw) { std::free(cw.w); std::free(cw.bias); cw.w = cw.bias = nullptr; }

// ------------------------------------------------------------- row kernel --
enum RowInit { INIT_BIAS = 0, INIT_ACC = 1, INIT_HALF = 2 };

struct RowCall {
    const float* in;     // input of channel block 0 of the chunk, tap (0,0), output pixel 0
    ptrdiff_t in_bs;     // input block stride (floats)
    ptrdiff_t in_rs;     // input row stride (floats)
    int px_step;         // floats between the inputs of adjacent output pixels (stride*8)
    int nb;              // channel blocks in this chunk
    int ncc_last;        // channels in the last block of the chunk (1..8; 3 for RGB)
    int R, S;            // taps
    const float* w;      // packed weights of this group and chunk: [nb][R*S][8][16]
    float* out0;         // output pixel 0 of channels 0-7 of the group
    float* out1;         // output pixel 0 of channels 8-15
    const float* init0;  // BIAS: 8 bias values; HALF: t row (8 floats per half pixel)
    const float* init1;
    int W;               // output pixels in the row
};

// Round r1: r0's ECE assembly counts showed tile() compiled as a separate function,
// called once per tile. That is the per-tile call the team's row kernel removed
// (39 cycles per call in their report). Force it inline into the row loop.
#define TK_AI inline __attribute__((always_inline))

namespace tk_detail {

template <int NW, int IM>
static TK_AI void tile_init(const RowCall& a, int x0, v8 (&acc)[NW][2]) {
#pragma GCC unroll 8
    for (int i = 0; i < NW; ++i) {
        if (IM == INIT_BIAS) {
            acc[i][0] = vload(a.init0);
            acc[i][1] = vload(a.init1);
        } else if (IM == INIT_ACC) {
            acc[i][0] = vload(a.out0 + (ptrdiff_t)(x0 + i) * 8);
            acc[i][1] = vload(a.out1 + (ptrdiff_t)(x0 + i) * 8);
        } else {  // INIT_HALF: pixel x starts from t[x/2]
            acc[i][0] = vload(a.init0 + (ptrdiff_t)((x0 + i) >> 1) * 8);
            acc[i][1] = vload(a.init1 + (ptrdiff_t)((x0 + i) >> 1) * 8);
        }
    }
}

// One input channel of one tap: Listing 1.
// Round r2: PX (floats between the inputs of adjacent output pixels, stride*8)
// is a compile-time constant, so every broadcast address is base + constant.
template <int NW, int PX>
static TK_AI void tile_step(const float* wp, const float* ip, v8 (&acc)[NW][2]) {
    const v8 w0 = vload(wp);       // weights k0-7  | one 64-byte
    const v8 w1 = vload(wp + 8);   // weights k8-15 | cache line
#pragma GCC unroll 8
    for (int i = 0; i < NW; ++i) {
        const v8 x = vbcast(ip + i * PX);  // pixel i, channel c
        acc[i][0] = vfmadd(w0, x, acc[i][0]);
        acc[i][1] = vfmadd(w1, x, acc[i][1]);
    }
}

// T1: one tap (1x1). r1 counts/timing: a 1x1 block cost about 66 cycles per
// 80 FMAs against about 50 for 3x3, from leaving and re-entering the r and s
// loops once per block. The one-tap path is a single loop over the blocks
// with pointer increments (the generator's "one tap" variant).
template <int NW, int IM, bool PF, int PX, bool T1>
static TK_AI void tile(const RowCall& a, int x0) {
    v8 acc[NW][2];
    tile_init<NW, IM>(a, x0, acc);
    const float* wp = a.w;
    const float* ib = a.in + (ptrdiff_t)x0 * PX;
    if (T1) {
        const int nfull = a.ncc_last == 8 ? a.nb : a.nb - 1;
        const float* ip = ib;
        for (int b = 0; b < nfull; ++b) {
            if (PF) {
                vprefetch(ip + NW * PX);
                vprefetch(ip + NW * PX + 16);
            }
#pragma GCC unroll 8
            for (int cc = 0; cc < 8; ++cc) tile_step<NW, PX>(wp + cc * 16, ip + cc, acc);
            wp += 128;
            ip += a.in_bs;
        }
        if (nfull < a.nb)
            for (int cc = 0; cc < a.ncc_last; ++cc) tile_step<NW, PX>(wp + cc * 16, ip + cc, acc);
    } else {
        for (int b = 0; b < a.nb; ++b) {
            const int ncc = (b == a.nb - 1) ? a.ncc_last : 8;
            const float* bb = ib + b * a.in_bs;
            for (int r = 0; r < a.R; ++r) {
                const float* rb = bb + r * a.in_rs;
                if (PF) {
                    // Request the input lines that the next tile reads in this row.
                    vprefetch(rb + NW * PX);
                    vprefetch(rb + NW * PX + 16);
                }
                for (int s = 0; s < a.S; ++s) {
                    const float* ip = rb + s * 8;
                    if (ncc == 8) {
#pragma GCC unroll 8
                        for (int cc = 0; cc < 8; ++cc) tile_step<NW, PX>(wp + cc * 16, ip + cc, acc);
                    } else {
                        for (int cc = 0; cc < ncc; ++cc) tile_step<NW, PX>(wp + cc * 16, ip + cc, acc);
                    }
                    wp += 128;
                }
            }
        }
    }
#pragma GCC unroll 8
    for (int i = 0; i < NW; ++i) {
        vstore(a.out0 + (ptrdiff_t)(x0 + i) * 8, acc[i][0]);
        vstore(a.out1 + (ptrdiff_t)(x0 + i) * 8, acc[i][1]);
    }
}

template <int NW, int IM, bool PF, int PX, bool T1>
static void row(const RowCall& a) {
    int x0 = 0;
    for (; x0 + NW <= a.W; x0 += NW) tile<NW, IM, PF, PX, T1>(a, x0);
    switch (a.W - x0) {  // the end of the row: a narrower tile
        case 0: break;
        case 1: tile<1, IM, false, PX, T1>(a, x0); break;
        case 2: tile<2, IM, false, PX, T1>(a, x0); break;
        case 3: tile<3, IM, false, PX, T1>(a, x0); break;
        case 4: tile<4, IM, false, PX, T1>(a, x0); break;
        case 5: tile<5, IM, false, PX, T1>(a, x0); break;
        default: assert(!"row tail wider than 5"); break;
    }
}

template <int IM, int PX, bool T1>
static void row_nw(const RowCall& a, int nw, bool pf) {
    if (nw == 6) { if (pf) row<6, IM, true, PX, T1>(a); else row<6, IM, false, PX, T1>(a); }
    else         { if (pf) row<5, IM, true, PX, T1>(a); else row<5, IM, false, PX, T1>(a); }
}

template <int IM>
static void row_dispatch(const RowCall& a, int nw, bool pf) {
    const bool t1 = a.R == 1 && a.S == 1;
    assert(a.px_step == 8 || a.px_step == 16);  // stride 1 or 2
    if (a.px_step == 8) { if (t1) row_nw<IM, 8, true>(a, nw, pf);  else row_nw<IM, 8, false>(a, nw, pf); }
    else                { if (t1) row_nw<IM, 16, true>(a, nw, pf); else row_nw<IM, 16, false>(a, nw, pf); }
}

// ---- 1x1 reading a half-resolution input directly (the unshared upsample
// fusion, report Sec. IV-A "12.3 M"): output pixel x reads input pixel x/2.
// PAR = x0 & 1, so every broadcast offset is a compile-time constant.
template <int NW, int PAR>
static TK_AI void tile_step_half(const float* wp, const float* ip, v8 (&acc)[NW][2]) {
    const v8 w0 = vload(wp);
    const v8 w1 = vload(wp + 8);
#pragma GCC unroll 8
    for (int i = 0; i < NW; ++i) {
        const v8 x = vbcast(ip + ((PAR + i) >> 1) * 8);
        acc[i][0] = vfmadd(w0, x, acc[i][0]);
        acc[i][1] = vfmadd(w1, x, acc[i][1]);
    }
}

template <int NW, int IM, int PAR>
static TK_AI void tile_half(const RowCall& a, int x0) {
    v8 acc[NW][2];
    tile_init<NW, IM>(a, x0, acc);
    const float* wp = a.w;
    const float* ip = a.in + (ptrdiff_t)(x0 >> 1) * 8;
    for (int b = 0; b < a.nb; ++b) {  // up-channel blocks are full (Cu % 8 == 0)
#pragma GCC unroll 8
        for (int cc = 0; cc < 8; ++cc) tile_step_half<NW, PAR>(wp + cc * 16, ip + cc, acc);
        wp += 128;
        ip += a.in_bs;
    }
#pragma GCC unroll 8
    for (int i = 0; i < NW; ++i) {
        vstore(a.out0 + (ptrdiff_t)(x0 + i) * 8, acc[i][0]);
        vstore(a.out1 + (ptrdiff_t)(x0 + i) * 8, acc[i][1]);
    }
}

template <int NW, int IM>
static void row_half(const RowCall& a) {
    int x0 = 0;
    for (; x0 + NW <= a.W; x0 += NW) {
        if (x0 & 1) tile_half<NW, IM, 1>(a, x0); else tile_half<NW, IM, 0>(a, x0);
    }
    const int rem = a.W - x0, par = x0 & 1;
#define TK_HALF_TAIL(N) case N: if (par) tile_half<N, IM, 1>(a, x0); else tile_half<N, IM, 0>(a, x0); break;
    switch (rem) { case 0: break; TK_HALF_TAIL(1) TK_HALF_TAIL(2) TK_HALF_TAIL(3) TK_HALF_TAIL(4) TK_HALF_TAIL(5)
        default: assert(!"row tail wider than 5"); }
#undef TK_HALF_TAIL
}

}  // namespace tk_detail

// One output row of one group of 16 output channels over one chunk of input
// channels. nw: tile width (5 or 6); pf: prefetch variant.
static inline void rowk(const RowCall& a, RowInit init, int nw, bool pf) {
    switch (init) {
        case INIT_BIAS: tk_detail::row_dispatch<INIT_BIAS>(a, nw, pf); break;
        case INIT_ACC:  tk_detail::row_dispatch<INIT_ACC>(a, nw, pf); break;
        case INIT_HALF: tk_detail::row_dispatch<INIT_HALF>(a, nw, pf); break;
    }
}

// One output row of 16 channels from a half-resolution input (1x1, x reads x/2).
static inline void rowk_half(const RowCall& a, RowInit init, int nw) {
    assert(a.R == 1 && a.S == 1 && a.ncc_last == 8 && init != INIT_HALF);
    if (nw == 6) { if (init == INIT_BIAS) tk_detail::row_half<6, INIT_BIAS>(a); else tk_detail::row_half<6, INIT_ACC>(a); }
    else         { if (init == INIT_BIAS) tk_detail::row_half<5, INIT_BIAS>(a); else tk_detail::row_half<5, INIT_ACC>(a); }
}
