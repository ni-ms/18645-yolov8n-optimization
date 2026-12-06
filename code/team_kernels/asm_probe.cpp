// asm_probe.cpp - one out-of-line function per kernel, so that the compiled
// code of each kernel can be found by name in `g++ -S` output or objdump.
// Inspect on ece006 only (see README, "Inspect the generated assembly").
#include "conv.h"
#include "pool.h"

#define PROBE extern "C" __attribute__((noinline))

// row kernel: template <tile width, init, prefetch, PX = stride*8, one tap>
PROBE void probe_rowk_1x1_5w_bias(const RowCall& a) { tk_detail::row<5, INIT_BIAS, false, 8, true>(a); }
PROBE void probe_rowk_1x1_6w_bias(const RowCall& a) { tk_detail::row<6, INIT_BIAS, false, 8, true>(a); }
PROBE void probe_rowk_1x1_5w_half(const RowCall& a) { tk_detail::row<5, INIT_HALF, false, 8, true>(a); }  // rowk1h
PROBE void probe_rowk_3x3_5w_bias(const RowCall& a) { tk_detail::row<5, INIT_BIAS, false, 8, false>(a); }
PROBE void probe_rowk_3x3_6w_bias(const RowCall& a) { tk_detail::row<6, INIT_BIAS, false, 8, false>(a); }
PROBE void probe_rowk_3x3s2_5w_bias(const RowCall& a) { tk_detail::row<5, INIT_BIAS, false, 16, false>(a); }
PROBE void probe_rowk_3x3_5w_acc_pf(const RowCall& a) { tk_detail::row<5, INIT_ACC, true, 8, false>(a); }

// SiLU
PROBE void probe_silu_g8(float* d, const float* s, int n) { silu_vecs<false, 8>(d, s, nullptr, n); }
PROBE void probe_silu_g4(float* d, const float* s, int n) { silu_vecs<false, 4>(d, s, nullptr, n); }
PROBE void probe_silu_g1(float* d, const float* s, int n) { silu_vecs<false, 1>(d, s, nullptr, n); }
PROBE void probe_silu_shortcut_g8(float* d, const float* s, const float* sc, int n) { silu_vecs<true, 8>(d, s, sc, n); }

// max-pool row kernel
PROBE void probe_pool_row(PoolState& s, const float* in, float* out, float* nxt) { pool_row(s, in, out, nxt, true); }

// fused passes (drivers; the kernels above are inlined into them)
PROBE void probe_conv_layer(const ConvLayer& L, const ConvVariant& v, int t, int p) { conv_layer(L, v, t, p); }
PROBE void probe_upconv_layer(const UpConvLayer& L, const ConvVariant& v, float* s, int t, int p) {
    upconv_layer(L, v, s, t, p);
}
PROBE void probe_sppf(const SppfLayer& L, float* s, int t, int p) { sppf_fused(L, s, true, t, p); }
