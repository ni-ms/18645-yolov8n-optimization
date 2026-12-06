#pragma once
#include <immintrin.h>
#include <cstddef>
// Finite FP32 SiLU. Exp(-abs(x)) range reduction and degree-six polynomial;
// one Newton refinement of reciprocal. Same function in fused/separate paths.
static __attribute__((always_inline)) inline __m256 silu8(__m256 x){
 const __m256 one=_mm256_set1_ps(1.f),zero=_mm256_setzero_ps();
 __m256 a=_mm256_andnot_ps(_mm256_set1_ps(-0.f),x);
 __m256 z=_mm256_max_ps(_mm256_sub_ps(zero,a),_mm256_set1_ps(-87.33654475f));
 __m256 n=_mm256_floor_ps(_mm256_fmadd_ps(z,_mm256_set1_ps(1.44269504088896341f),_mm256_set1_ps(.5f)));
 __m256 q=_mm256_fmadd_ps(n,_mm256_set1_ps(-.693359375f),z);
 q=_mm256_fmadd_ps(n,_mm256_set1_ps(2.12194440e-4f),q);
 __m256 p=_mm256_set1_ps(1.9875691500e-4f);
 p=_mm256_fmadd_ps(p,q,_mm256_set1_ps(1.3981999507e-3f));
 p=_mm256_fmadd_ps(p,q,_mm256_set1_ps(8.3334519073e-3f));
 p=_mm256_fmadd_ps(p,q,_mm256_set1_ps(4.1665795894e-2f));
 p=_mm256_fmadd_ps(p,q,_mm256_set1_ps(1.6666665459e-1f));
 p=_mm256_fmadd_ps(p,q,_mm256_set1_ps(5.0000001201e-1f));
 p=_mm256_fmadd_ps(p,_mm256_mul_ps(q,q),q);p=_mm256_add_ps(p,one);
 __m256i e=_mm256_slli_epi32(_mm256_add_epi32(_mm256_cvttps_epi32(n),_mm256_set1_epi32(127)),23);
 __m256 t=_mm256_mul_ps(p,_mm256_castsi256_ps(e));
 t=_mm256_blendv_ps(t,zero,_mm256_cmp_ps(a,_mm256_set1_ps(87.33654475f),_CMP_GT_OQ));
 __m256 den=_mm256_add_ps(one,t),rec=_mm256_rcp_ps(den);
 rec=_mm256_mul_ps(rec,_mm256_fnmadd_ps(den,rec,_mm256_set1_ps(2.f)));
 __m256 pos=_mm256_mul_ps(x,rec),neg=_mm256_mul_ps(_mm256_mul_ps(x,t),rec);
 return _mm256_blendv_ps(pos,neg,_mm256_cmp_ps(x,zero,_CMP_LT_OQ));
}
static inline void silu_pass(const float*x,float*y,size_t n){
 size_t i=0;for(;i+8<=n;i+=8)_mm256_storeu_ps(y+i,silu8(_mm256_loadu_ps(x+i)));
 for(;i<n;++i)y[i]=_mm_cvtss_f32(_mm256_castps256_ps128(silu8(_mm256_set1_ps(x[i]))));
}
