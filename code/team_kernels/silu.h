// silu.h - the SiLU kernel y = x / (1 + e^-x)  (report Sec. III-B, Listing 3).
//
//   t   = x * (-log2 e) + M        M = 1.5*2^23 + 127: one FMA, already an integer
//   n   = t - M
//   r   = -x - n ln2
//   e^r = 1 + r p(r)               p of degree 4 (Horner, P5..P1)
//   2^n = bits of t, integer clamp, shift left 23
//   d   = 1 + 2^n e^r
//   u   = rcp(d), one Newton step: u (2 - d u)
//   y   = x * u * (2 - d u)        (+ shortcut: the last multiply is an FMA)
//
// No divide and no float-to-int conversion. 22 instructions per vector.
//
// Order (round r1). G vectors run "in step": every step of the chain is
// written G times in a row, as in the team's design-report kernel. Only two
// values per vector stay live (r and a, as in Listing 3); x is read again
// from memory for the final multiply. GCC does no pre-allocation scheduling
// on x86, so it keeps this source order. The team's final kernel staggers the
// G vectors in eight phases; that needs a generator and is not done here.
// r0 had a load-all / compute / store-all loop: 21 spill stores and 12
// reloads per 8 vectors and 21.2 cycles per vector on ece006.
//
// Every order and every G executes the same instructions on each vector, so
// the bits are identical (checked in test_kernels).
#pragma once
#include "vec8.h"

namespace tk_silu {
static const float M    = 12583039.0f;           // 1.5 * 2^23 + 127
static const float NL2E = -1.44269504088896341f; // -log2(e)
static const float LN2  = 0.693147180559945309f;
// Minimax for e^r = 1 + r p(r) on [-ln2/2, ln2/2], relative error 4.3e-7
// (Remez fit; see README). The team's coefficients are not in the report.
static const float P1 = 0.9999937415122986f;
static const float P2 = 0.4999937415122986f;
static const float P3 = 0.16687655448913574f;
static const float P4 = 0.04187527298927307f;
static const float P5 = 0.006953325122594833f;
static const float ONE = 1.0f, TWO = 2.0f;
static const int32_t TBITS = 0x4B400000;          // bits of 1.5 * 2^23
static const int32_t KMIN = TBITS + 0;            // k = n+127 >= 0 (k = 0 -> 2^n = 0.0)
static const int32_t KMAX = TBITS + 254;          // 2^n <= 2^127
}  // namespace tk_silu

// Default group size; bench_kernels times G = 1, 4 and 8.
#ifndef TK_SILU_G
#define TK_SILU_G 8
#endif

// Hide that p still points at the same data, so the compiler re-reads it
// (prevents merging the final re-read of x with the first load).
template <class T>
static inline T* tk_opaque(T* p) { __asm__("" : "+r"(p)); return p; }

// G vectors in step: src/dst/sc point at the first of G consecutive vectors.
template <bool SC, int G>
static inline void silu_group(float* dst, const float* src, const float* sc) {
    using namespace tk_silu;
    v8 r[G], a[G];
    v8i tb[G];
#pragma GCC unroll 8
    for (int j = 0; j < G; ++j) a[j] = vfmadd(vload(src + 8 * j), vset1(NL2E), vset1(M));  // t
#pragma GCC unroll 8
    for (int j = 0; j < G; ++j) tb[j] = vasint(a[j]);                                      // bits of t
#pragma GCC unroll 8
    for (int j = 0; j < G; ++j) a[j] = vsub(a[j], vset1(M));                                // n
#pragma GCC unroll 8
    for (int j = 0; j < G; ++j) r[j] = vfnmsub(a[j], vset1(LN2), vload(src + 8 * j));       // r = -(n ln2) - x
#pragma GCC unroll 8
    for (int j = 0; j < G; ++j) a[j] = vfmadd(vset1(P5), r[j], vset1(P4));
#pragma GCC unroll 8
    for (int j = 0; j < G; ++j) a[j] = vfmadd(a[j], r[j], vset1(P3));
#pragma GCC unroll 8
    for (int j = 0; j < G; ++j) a[j] = vfmadd(a[j], r[j], vset1(P2));
#pragma GCC unroll 8
    for (int j = 0; j < G; ++j) a[j] = vfmadd(a[j], r[j], vset1(P1));
#pragma GCC unroll 8
    for (int j = 0; j < G; ++j) a[j] = vfmadd(a[j], r[j], vset1(ONE));                      // e^r
#pragma GCC unroll 8
    for (int j = 0; j < G; ++j)                                                             // 2^n
        r[j] = vasflt(vshl23(vmini(vmaxi(tb[j], vseti(KMIN)), vseti(KMAX))));
#pragma GCC unroll 8
    for (int j = 0; j < G; ++j) a[j] = vfmadd(a[j], r[j], vset1(ONE));                      // d
#pragma GCC unroll 8
    for (int j = 0; j < G; ++j) r[j] = vrcp(a[j]);                                          // u
#pragma GCC unroll 8
    for (int j = 0; j < G; ++j) a[j] = vfnmadd(a[j], r[j], vset1(TWO));                     // 2 - d u
    const float* x2 = tk_opaque(src);
#pragma GCC unroll 8
    for (int j = 0; j < G; ++j) r[j] = vmul(vload(x2 + 8 * j), r[j]);                      // x u
#pragma GCC unroll 8
    for (int j = 0; j < G; ++j) {
        if (SC) vstore(dst + 8 * j, vfmadd(r[j], a[j], vload(sc + 8 * j)));                 // + shortcut
        else    vstore(dst + 8 * j, vmul(r[j], a[j]));                                      // x / d
    }
}

// n vectors of 8 values: dst[i] = silu(src[i]) (+ sc[i]). dst may equal src.
template <bool SC, int G>
static inline void silu_vecs(float* dst, const float* src, const float* sc, int n) {
    int i = 0;
    for (; i + G <= n; i += G)
        silu_group<SC, G>(dst + (ptrdiff_t)i * 8, src + (ptrdiff_t)i * 8, SC ? sc + (ptrdiff_t)i * 8 : nullptr);
    for (; i < n; ++i)
        silu_group<SC, 1>(dst + (ptrdiff_t)i * 8, src + (ptrdiff_t)i * 8, SC ? sc + (ptrdiff_t)i * 8 : nullptr);
}

static inline void silu_rows(float* dst, const float* src, const float* sc, int n) {
    if (sc) silu_vecs<true, TK_SILU_G>(dst, src, sc, n);
    else    silu_vecs<false, TK_SILU_G>(dst, src, nullptr, n);
}
