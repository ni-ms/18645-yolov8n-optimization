// vec8.h - the 8-lane float operations used by the team-design kernels.
//
// On x86 with AVX2+FMA (ece006: build with -mavx2 -mfma -mprfchw) every
// operation is one AVX2 instruction. On any other target a scalar emulation
// is used. The emulation exists ONLY so the loop/indexing logic can be checked
// on a non-x86 machine; it is not the target kernel and its timings or bits
// are not evidence for ece006.
#pragma once
#include <cstdint>
#include <cstring>
#include <cmath>

#if defined(__AVX2__) && defined(__FMA__)
#include <immintrin.h>
#define TK_NATIVE 1

typedef __m256 v8;
typedef __m256i v8i;

static inline v8 vload(const float* p) { return _mm256_load_ps(p); }
static inline void vstore(float* p, v8 a) { _mm256_store_ps(p, a); }
static inline v8 vbcast(const float* p) { return _mm256_broadcast_ss(p); }
static inline v8 vset1(float a) { return _mm256_set1_ps(a); }
// a*b + c
static inline v8 vfmadd(v8 a, v8 b, v8 c) { return _mm256_fmadd_ps(a, b, c); }
// -(a*b) + c
static inline v8 vfnmadd(v8 a, v8 b, v8 c) { return _mm256_fnmadd_ps(a, b, c); }
// -(a*b) - c
static inline v8 vfnmsub(v8 a, v8 b, v8 c) { return _mm256_fnmsub_ps(a, b, c); }
static inline v8 vsub(v8 a, v8 b) { return _mm256_sub_ps(a, b); }
static inline v8 vmul(v8 a, v8 b) { return _mm256_mul_ps(a, b); }
static inline v8 vmax(v8 a, v8 b) { return _mm256_max_ps(a, b); }
static inline v8 vrcp(v8 a) { return _mm256_rcp_ps(a); }
static inline v8i vasint(v8 a) { return _mm256_castps_si256(a); }
static inline v8 vasflt(v8i a) { return _mm256_castsi256_ps(a); }
static inline v8i vseti(int32_t a) { return _mm256_set1_epi32(a); }
static inline v8i vmaxi(v8i a, v8i b) { return _mm256_max_epi32(a, b); }
static inline v8i vmini(v8i a, v8i b) { return _mm256_min_epi32(a, b); }
static inline v8i vshl23(v8i a) { return _mm256_slli_epi32(a, 23); }
// Request a line for writing (prefetchw with -mprfchw, else prefetcht0).
static inline void vprefetchw(const void* p) { __builtin_prefetch(p, 1, 3); }
static inline void vprefetch(const void* p) { __builtin_prefetch(p, 0, 3); }

#else  // ---------------- scalar emulation (logic checks only) ----------------
#define TK_NATIVE 0

struct v8 { float f[8]; };
struct v8i { int32_t i[8]; };

#define TK_MAP(expr) do { for (int l = 0; l < 8; ++l) { expr; } } while (0)
static inline v8 vload(const float* p) { v8 r; std::memcpy(r.f, p, 32); return r; }
static inline void vstore(float* p, v8 a) { std::memcpy(p, a.f, 32); }
static inline v8 vbcast(const float* p) { v8 r; TK_MAP(r.f[l] = *p); return r; }
static inline v8 vset1(float a) { v8 r; TK_MAP(r.f[l] = a); return r; }
static inline v8 vfmadd(v8 a, v8 b, v8 c) { v8 r; TK_MAP(r.f[l] = std::fma(a.f[l], b.f[l], c.f[l])); return r; }
static inline v8 vfnmadd(v8 a, v8 b, v8 c) { v8 r; TK_MAP(r.f[l] = std::fma(-a.f[l], b.f[l], c.f[l])); return r; }
static inline v8 vfnmsub(v8 a, v8 b, v8 c) { v8 r; TK_MAP(r.f[l] = std::fma(-a.f[l], b.f[l], -c.f[l])); return r; }
static inline v8 vsub(v8 a, v8 b) { v8 r; TK_MAP(r.f[l] = a.f[l] - b.f[l]); return r; }
static inline v8 vmul(v8 a, v8 b) { v8 r; TK_MAP(r.f[l] = a.f[l] * b.f[l]); return r; }
// vmaxps semantics: returns the second operand if either is NaN.
static inline v8 vmax(v8 a, v8 b) { v8 r; TK_MAP(r.f[l] = a.f[l] > b.f[l] ? a.f[l] : b.f[l]); return r; }
// vrcpps is a 12-bit approximation; emulate by truncating 1/x to 12 mantissa bits.
static inline v8 vrcp(v8 a) {
    v8 r;
    for (int l = 0; l < 8; ++l) {
        float q = 1.0f / a.f[l];
        uint32_t u; std::memcpy(&u, &q, 4);
        if (std::isfinite(q)) u &= ~((1u << 11) - 1u);
        if ((u & 0x7f800000u) == 0) u &= 0x80000000u;  // flush denormals like vrcpps
        std::memcpy(&r.f[l], &u, 4);
    }
    return r;
}
static inline v8i vasint(v8 a) { v8i r; std::memcpy(r.i, a.f, 32); return r; }
static inline v8 vasflt(v8i a) { v8 r; std::memcpy(r.f, a.i, 32); return r; }
static inline v8i vseti(int32_t a) { v8i r; TK_MAP(r.i[l] = a); return r; }
static inline v8i vmaxi(v8i a, v8i b) { v8i r; TK_MAP(r.i[l] = a.i[l] > b.i[l] ? a.i[l] : b.i[l]); return r; }
static inline v8i vmini(v8i a, v8i b) { v8i r; TK_MAP(r.i[l] = a.i[l] < b.i[l] ? a.i[l] : b.i[l]); return r; }
static inline v8i vshl23(v8i a) { v8i r; TK_MAP(r.i[l] = (int32_t)((uint32_t)a.i[l] << 23)); return r; }
static inline void vprefetchw(const void*) {}
static inline void vprefetch(const void*) {}
#undef TK_MAP
#endif
