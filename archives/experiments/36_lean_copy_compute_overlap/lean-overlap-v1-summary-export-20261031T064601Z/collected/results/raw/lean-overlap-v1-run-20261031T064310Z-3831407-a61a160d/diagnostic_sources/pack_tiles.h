#pragma once
#include <immintrin.h>
template<int Width> static __attribute__((noinline)) void pack_four_rows(const float* __restrict__ src,float* __restrict__ dst){
 static_assert(Width==16||Width==64,"valid primary panel widths");
 for(int k=0;k<256;k+=4)for(int s=0;s<Width;s+=16){
  __m256 x0_0=_mm256_loadu_ps(src+(k+0)*400+s+0);
  __m256 x0_1=_mm256_loadu_ps(src+(k+0)*400+s+8);
  __m256 x1_0=_mm256_loadu_ps(src+(k+1)*400+s+0);
  __m256 x1_1=_mm256_loadu_ps(src+(k+1)*400+s+8);
  __m256 x2_0=_mm256_loadu_ps(src+(k+2)*400+s+0);
  __m256 x2_1=_mm256_loadu_ps(src+(k+2)*400+s+8);
  __m256 x3_0=_mm256_loadu_ps(src+(k+3)*400+s+0);
  __m256 x3_1=_mm256_loadu_ps(src+(k+3)*400+s+8);
  asm volatile("" : "+x"(x0_0),"+x"(x0_1),"+x"(x1_0),"+x"(x1_1),"+x"(x2_0),"+x"(x2_1),"+x"(x3_0),"+x"(x3_1));
  _mm256_store_ps(dst+(k+0)*80+s+0,x0_0);
  _mm256_store_ps(dst+(k+0)*80+s+8,x0_1);
  _mm256_store_ps(dst+(k+1)*80+s+0,x1_0);
  _mm256_store_ps(dst+(k+1)*80+s+8,x1_1);
  _mm256_store_ps(dst+(k+2)*80+s+0,x2_0);
  _mm256_store_ps(dst+(k+2)*80+s+8,x2_1);
  _mm256_store_ps(dst+(k+3)*80+s+0,x3_0);
  _mm256_store_ps(dst+(k+3)*80+s+8,x3_1);
 }
}
template<int Width> static __attribute__((noinline)) void copy_four_rows_piece(const float* __restrict__ src,float* __restrict__ dst){
 static_assert(Width==16||Width==64,"valid next-panel widths");
 for(int s=0;s<Width;s+=16){
  __m256 x0_0=_mm256_loadu_ps(src+0*400+s+0);
  __m256 x0_1=_mm256_loadu_ps(src+0*400+s+8);
  __m256 x1_0=_mm256_loadu_ps(src+1*400+s+0);
  __m256 x1_1=_mm256_loadu_ps(src+1*400+s+8);
  __m256 x2_0=_mm256_loadu_ps(src+2*400+s+0);
  __m256 x2_1=_mm256_loadu_ps(src+2*400+s+8);
  __m256 x3_0=_mm256_loadu_ps(src+3*400+s+0);
  __m256 x3_1=_mm256_loadu_ps(src+3*400+s+8);
  asm volatile("" : "+x"(x0_0),"+x"(x0_1),"+x"(x1_0),"+x"(x1_1),"+x"(x2_0),"+x"(x2_1),"+x"(x3_0),"+x"(x3_1));
  _mm256_store_ps(dst+0*80+s+0,x0_0);
  _mm256_store_ps(dst+0*80+s+8,x0_1);
  _mm256_store_ps(dst+1*80+s+0,x1_0);
  _mm256_store_ps(dst+1*80+s+8,x1_1);
  _mm256_store_ps(dst+2*80+s+0,x2_0);
  _mm256_store_ps(dst+2*80+s+8,x2_1);
  _mm256_store_ps(dst+3*80+s+0,x3_0);
  _mm256_store_ps(dst+3*80+s+8,x3_1);
 }
}
