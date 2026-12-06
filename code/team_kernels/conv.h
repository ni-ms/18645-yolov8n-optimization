// conv.h - the convolution pass: convolution + bias + SiLU + shortcut in one
// pass over the output (report Sec. IV-A, Listing 2), and the fused
// upsample + 1x1 convolution with sums shared per 2x2 block (Listing 5).
//
// Work split (report Sec. V-B): the output is cut into units of one output
// row of one group of 16 output channels; the units are put in the layer's
// loop order (groups outermost or rows outermost) and thread t of p takes
// units [n t / p, n (t+1) / p). Every output has one writer; no locks.
#pragma once
#include "rowk.h"
#include "silu.h"

// The per-layer candidate (report Sec. IV-B, "Chosen by experiment").
struct ConvVariant {
    int nw = 5;              // tile width: 5 or 6 pixels
    bool pf = false;         // prefetch variant
    int chunk_blocks = 0;    // input channels per chunk in 8-channel blocks; 0 = all
    bool rows_outer = false; // loop order: rows outside groups (else groups outside rows)
    int gen = 0;             // 1x1: 0 = intrinsics; k >= 1 = generated assembly variant k-1 (needs -DTK_GEN)
};

#ifdef TK_GEN
#include "gen_rowk.h"
#endif

// The row kernel of a variant: the generated 1x1 kernel where it applies,
// else the intrinsics kernel. Both give the same bits.
static inline int gen_count(int nw) {
#ifdef TK_GEN
    return (int)(nw == 6 ? tk_gen_nvar_6 : tk_gen_nvar_5);
#else
    (void)nw;
    return 0;
#endif
}
static inline const char* gen_desc(int nw, int gen) {
#ifdef TK_GEN
    if (gen >= 1 && gen <= gen_count(nw)) return (nw == 6 ? tk_gen_desc_6 : tk_gen_desc_5)[gen - 1];
#else
    (void)nw; (void)gen;
#endif
    return "intrinsics";
}

static inline void rowk_v(const RowCall& a, RowInit init, const ConvVariant& v) {
#ifdef TK_GEN
    if (v.gen >= 1 && v.gen <= gen_count(v.nw) && a.R == 1 && a.S == 1 && a.px_step == 8 &&
        a.ncc_last == 8 && init != INIT_HALF && a.W >= v.nw) {
        GenRowArgs g{a.in, a.w, a.out0, a.out1, a.init0, a.init1, a.nb, (long)(a.in_bs * 4), a.W / v.nw};
        GenRowFn fn = v.nw == 6 ? (init == INIT_BIAS ? tk_gen_rowk1_6_bias : tk_gen_rowk1_6_acc)[v.gen - 1]
                                : (init == INIT_BIAS ? tk_gen_rowk1_5_bias : tk_gen_rowk1_5_acc)[v.gen - 1];
        fn(&g);
        const int x0 = (int)(a.W / v.nw) * v.nw;
        if (x0 < a.W) {  // the end of the row: the intrinsics tail tile
            RowCall t = a;
            t.in = a.in + (ptrdiff_t)x0 * 8;
            t.out0 = a.out0 + (ptrdiff_t)x0 * 8;
            t.out1 = a.out1 + (ptrdiff_t)x0 * 8;
            t.W = a.W - x0;
            rowk(t, init, v.nw, false);
        }
        return;
    }
#endif
    rowk(a, init, v.nw, v.pf);
}

struct ConvLayer {
    Tensor in;               // C channels, H x W
    Tensor out;              // K channels, Ho x Wo
    Tensor sc;               // shortcut added after SiLU (sc.d == nullptr: none); K channels, Ho x Wo
    ConvW w;
    int stride = 1;
    bool silu = true;
};

static inline int conv_units(const ConvLayer& L) { return (L.w.K / 16) * L.out.H; }

namespace tk_detail {

static inline RowCall conv_rowcall(const ConvLayer& L, int g, int y, int b0, int nbq) {
    const int pad = L.w.R / 2;
    RowCall a;
    a.in = L.in.px(b0, y * L.stride - pad, -pad);
    a.in_bs = L.in.bs;
    a.in_rs = L.in.rs;
    a.px_step = L.stride * 8;
    a.nb = nbq;
    a.ncc_last = (b0 + nbq == L.w.nb) ? L.w.C - 8 * (L.w.nb - 1) : 8;
    a.R = L.w.R;
    a.S = L.w.S;
    a.w = L.w.w + g * L.w.group_stride() + b0 * L.w.block_stride();
    a.out0 = L.out.px(2 * g, y, 0);
    a.out1 = L.out.px(2 * g + 1, y, 0);
    a.init0 = L.w.bias + 16 * g;
    a.init1 = L.w.bias + 16 * g + 8;
    a.W = L.out.W;
    return a;
}

// After the last chunk: SiLU (and shortcut) on the finished row while it is in L1.
static inline void conv_finish_row(const ConvLayer& L, int g, int y) {
    if (!L.silu) return;
    for (int h = 0; h < 2; ++h) {
        float* o = L.out.px(2 * g + h, y, 0);
        const float* s = L.sc.d ? L.sc.px(2 * g + h, y, 0) : nullptr;
        silu_rows(o, o, s, L.out.W);
    }
}

}  // namespace tk_detail

// Thread tid of p computes its share of the layer. p = 1: the whole layer.
static inline void conv_layer(const ConvLayer& L, const ConvVariant& v, int tid = 0, int p = 1) {
    using namespace tk_detail;
    assert(L.w.K == L.out.C && L.w.C == L.in.C);
    assert(L.in.H == L.out.H * L.stride && L.in.W == L.out.W * L.stride);
    assert(L.w.R == L.w.S && (L.w.R == 1 || L.w.R == 3));
    const int G = L.w.K / 16, Ho = L.out.H, n = G * Ho;
    const int cq = v.chunk_blocks > 0 && v.chunk_blocks < L.w.nb ? v.chunk_blocks : L.w.nb;
    const int u0 = (int)((long long)n * tid / p), u1 = (int)((long long)n * (tid + 1) / p);
    if (u0 >= u1) return;

    if (v.rows_outer) {
        // unit u = y*G + g: every unit does all chunks of its row.
        for (int u = u0; u < u1; ++u) {
            const int y = u / G, g = u % G;
            for (int b0 = 0; b0 < L.w.nb; b0 += cq) {
                const int nbq = b0 + cq <= L.w.nb ? cq : L.w.nb - b0;
                rowk_v(conv_rowcall(L, g, y, b0, nbq), b0 == 0 ? INIT_BIAS : INIT_ACC, v);
            }
            conv_finish_row(L, g, y);
        }
        return;
    }
    // unit u = g*Ho + y: for each group, the chunk loop is outside the row loop
    // so the weights of one chunk stay in L1 across the rows (Listing 2).
    for (int u = u0; u < u1;) {
        const int g = u / Ho, ys = u % Ho;
        const int ye = (g + 1) * Ho <= u1 ? Ho : u1 - g * Ho;
        for (int b0 = 0; b0 < L.w.nb; b0 += cq) {
            const int nbq = b0 + cq <= L.w.nb ? cq : L.w.nb - b0;
            const bool last = b0 + nbq == L.w.nb;
            for (int y = ys; y < ye; ++y) {
                rowk_v(conv_rowcall(L, g, y, b0, nbq), b0 == 0 ? INIT_BIAS : INIT_ACC, v);
                if (last) conv_finish_row(L, g, y);
            }
        }
        u = g * Ho + ye;
    }
}

// --------------------------------------------- fused upsample + 1x1 conv --
// out = conv1x1(concat(upsample2x(up), in)), with the upsampled channels first
// (as in the YOLOv8n head). Output pixel (y, x) reads up pixel (y/2, x/2), so
// the up-channel part of the sums is the same for the four outputs of a 2x2
// block: it is computed once per block at half resolution into t and every
// full-resolution pixel starts from t[x/2]. The products and their order per
// output are those of the unfused layer, so the outputs are the same bits.
// The upsampled tensor is never written.
struct UpConvLayer {
    Tensor up;     // Cu channels (multiple of 8), H/2 x W/2
    Tensor in;     // Ci channels, H x W
    Tensor out;    // K channels, H x W
    Tensor sc;     // optional shortcut (unused in YOLOv8n)
    ConvW w;       // 1x1, C = Cu + Ci, channel order [up | in]
    bool silu = true;
};

// floats of per-thread scratch: one half-resolution row of 16 output channels
static inline size_t upconv_scratch_floats(const UpConvLayer& L) { return (size_t)(L.out.W / 2) * 16; }
static inline int upconv_units(const UpConvLayer& L) { return (L.w.K / 16) * (L.out.H / 2); }

// Units: one pair of output rows of one group of 16 output channels.
static inline void upconv_layer(const UpConvLayer& L, const ConvVariant& v, float* scratch,
                                int tid = 0, int p = 1) {
    assert(L.w.R == 1 && L.w.S == 1 && L.up.C % 8 == 0);
    assert(L.w.C == L.up.C + L.in.C && L.out.H % 2 == 0 && L.out.W % 2 == 0);
    assert(L.up.H * 2 == L.out.H && L.up.W * 2 == L.out.W);
    const int G = L.w.K / 16, Hh = L.out.H / 2, Wh = L.out.W / 2, n = G * Hh;
    const int bu = L.up.C / 8, bi = L.w.nb - bu;   // blocks of the two parts
    assert(bu > 0 && bi > 0);
    const int cq = v.chunk_blocks > 0 ? v.chunk_blocks : L.w.nb;
    const int u0 = (int)((long long)n * tid / p), u1 = (int)((long long)n * (tid + 1) / p);
    float* t0 = scratch;
    float* t1 = scratch + (ptrdiff_t)Wh * 8;

    for (int u = u0; u < u1; ++u) {
        const int g = v.rows_outer ? u % G : u / Hh;
        const int yh = v.rows_outer ? u / G : u % Hh;
        const float* wg = L.w.w + g * L.w.group_stride();

        // t = bias + up-channel sums, at half resolution (rowk1 in Listing 5)
        for (int b0 = 0; b0 < bu; b0 += cq) {
            const int nbq = b0 + cq <= bu ? cq : bu - b0;
            RowCall a;
            a.in = L.up.px(b0, yh, 0);
            a.in_bs = L.up.bs; a.in_rs = L.up.rs; a.px_step = 8;
            a.nb = nbq; a.ncc_last = 8; a.R = 1; a.S = 1;
            a.w = wg + b0 * L.w.block_stride();
            a.out0 = t0; a.out1 = t1;
            a.init0 = L.w.bias + 16 * g; a.init1 = L.w.bias + 16 * g + 8;
            a.W = Wh;
            rowk_v(a, b0 == 0 ? INIT_BIAS : INIT_ACC, v);
        }
        // two full-resolution rows: pixel x starts from t[x/2], adds the other channels (rowk1h)
        for (int y = 2 * yh; y < 2 * yh + 2; ++y) {
            for (int c0 = 0; c0 < bi; c0 += cq) {
                const int nbq = c0 + cq <= bi ? cq : bi - c0;
                RowCall a;
                a.in = L.in.px(c0, y, 0);
                a.in_bs = L.in.bs; a.in_rs = L.in.rs; a.px_step = 8;
                a.nb = nbq;
                a.ncc_last = (c0 + nbq == bi) ? L.in.C - 8 * (bi - 1) : 8;
                a.R = 1; a.S = 1;
                a.w = wg + (bu + c0) * L.w.block_stride();
                a.out0 = L.out.px(2 * g, y, 0);
                a.out1 = L.out.px(2 * g + 1, y, 0);
                a.init0 = t0; a.init1 = t1;
                a.W = L.out.W;
                rowk_v(a, c0 == 0 ? INIT_HALF : INIT_ACC, v);
            }
            if (L.silu)
                for (int h = 0; h < 2; ++h) {
                    float* o = L.out.px(2 * g + h, y, 0);
                    const float* s = L.sc.d ? L.sc.px(2 * g + h, y, 0) : nullptr;
                    silu_rows(o, o, s, L.out.W);
                }
        }
    }
}

// Upsample fused without shared sums: every full-resolution output row reads
// its up channels from up row y/2 at x/2 (rowk_half), then adds the other
// channels. Same products and order as the unfused layer: same bits.
// Units: one output row of one group of 16 output channels.
static inline void upconv_direct_layer(const UpConvLayer& L, const ConvVariant& v, int tid = 0, int p = 1) {
    assert(L.w.R == 1 && L.w.S == 1 && L.up.C % 8 == 0 && L.w.C == L.up.C + L.in.C);
    const int G = L.w.K / 16, H = L.out.H, n = G * H;
    const int bu = L.up.C / 8, bi = L.w.nb - bu;
    assert(bu > 0 && bi > 0);
    const int cq = v.chunk_blocks > 0 ? v.chunk_blocks : L.w.nb;
    const int u0 = (int)((long long)n * tid / p), u1 = (int)((long long)n * (tid + 1) / p);
    for (int u = u0; u < u1; ++u) {
        const int g = v.rows_outer ? u % G : u / H;
        const int y = v.rows_outer ? u / G : u % H;
        const float* wg = L.w.w + g * L.w.group_stride();
        RowCall a;
        a.in_rs = 0; a.px_step = 8; a.R = 1; a.S = 1;
        a.out0 = L.out.px(2 * g, y, 0);
        a.out1 = L.out.px(2 * g + 1, y, 0);
        a.init0 = L.w.bias + 16 * g; a.init1 = L.w.bias + 16 * g + 8;
        a.W = L.out.W;
        for (int b0 = 0; b0 < bu; b0 += cq) {
            const int nbq = b0 + cq <= bu ? cq : bu - b0;
            a.in = L.up.px(b0, y / 2, 0); a.in_bs = L.up.bs;
            a.nb = nbq; a.ncc_last = 8;
            a.w = wg + b0 * L.w.block_stride();
            rowk_half(a, b0 == 0 ? INIT_BIAS : INIT_ACC, v.nw);
        }
        for (int c0 = 0; c0 < bi; c0 += cq) {
            const int nbq = c0 + cq <= bi ? cq : bi - c0;
            a.in = L.in.px(c0, y, 0); a.in_bs = L.in.bs;
            a.nb = nbq;
            a.ncc_last = (c0 + nbq == bi) ? L.in.C - 8 * (bi - 1) : 8;
            a.w = wg + (bu + c0) * L.w.block_stride();
            rowk_v(a, INIT_ACC, v);
        }
        if (L.silu)
            for (int h = 0; h < 2; ++h) {
                float* o = L.out.px(2 * g + h, y, 0);
                const float* s = L.sc.d ? L.sc.px(2 * g + h, y, 0) : nullptr;
                silu_rows(o, o, s, L.out.W);
            }
    }
}
