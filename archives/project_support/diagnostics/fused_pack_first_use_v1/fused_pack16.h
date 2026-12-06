#pragma once
#include <immintrin.h>
template<bool Stream> static __attribute__((noinline)) void fused_pack_first_tile(const float* __restrict__ x,const float* __restrict__ w,const float* __restrict__ b,float* __restrict__ packed,float* __restrict__ y){
 __m256 a00=_mm256_set1_ps(b[0]);
 __m256 a01=_mm256_set1_ps(b[0]);
 __m256 a10=_mm256_set1_ps(b[1]);
 __m256 a11=_mm256_set1_ps(b[1]);
 __m256 a20=_mm256_set1_ps(b[2]);
 __m256 a21=_mm256_set1_ps(b[2]);
 __m256 a30=_mm256_set1_ps(b[3]);
 __m256 a31=_mm256_set1_ps(b[3]);
 __m256 a40=_mm256_set1_ps(b[4]);
 __m256 a41=_mm256_set1_ps(b[4]);
 __m256 a50=_mm256_set1_ps(b[5]);
 __m256 a51=_mm256_set1_ps(b[5]);
 for(int k=0;k<256;k+=4){
  {
   __m256 lo=_mm256_loadu_ps(x+(k+0)*400);
   __m256 hi=_mm256_loadu_ps(x+(k+0)*400+8);
   _mm256_store_ps(packed+(k+0)*16,lo);
   _mm256_store_ps(packed+(k+0)*16+8,hi);
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+0)*6+0);
    a00=_mm256_fmadd_ps(lo,z,a00);
    a01=_mm256_fmadd_ps(hi,z,a01);
   }
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+0)*6+1);
    a10=_mm256_fmadd_ps(lo,z,a10);
    a11=_mm256_fmadd_ps(hi,z,a11);
   }
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+0)*6+2);
    a20=_mm256_fmadd_ps(lo,z,a20);
    a21=_mm256_fmadd_ps(hi,z,a21);
   }
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+0)*6+3);
    a30=_mm256_fmadd_ps(lo,z,a30);
    a31=_mm256_fmadd_ps(hi,z,a31);
   }
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+0)*6+4);
    a40=_mm256_fmadd_ps(lo,z,a40);
    a41=_mm256_fmadd_ps(hi,z,a41);
   }
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+0)*6+5);
    a50=_mm256_fmadd_ps(lo,z,a50);
    a51=_mm256_fmadd_ps(hi,z,a51);
   }
   asm volatile("" : "+x"(a00),"+x"(a01),"+x"(a10),"+x"(a11),"+x"(a20),"+x"(a21),"+x"(a30),"+x"(a31),"+x"(a40),"+x"(a41),"+x"(a50),"+x"(a51) : : "memory");
  }
  {
   __m256 lo=_mm256_loadu_ps(x+(k+1)*400);
   __m256 hi=_mm256_loadu_ps(x+(k+1)*400+8);
   _mm256_store_ps(packed+(k+1)*16,lo);
   _mm256_store_ps(packed+(k+1)*16+8,hi);
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+1)*6+0);
    a00=_mm256_fmadd_ps(lo,z,a00);
    a01=_mm256_fmadd_ps(hi,z,a01);
   }
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+1)*6+1);
    a10=_mm256_fmadd_ps(lo,z,a10);
    a11=_mm256_fmadd_ps(hi,z,a11);
   }
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+1)*6+2);
    a20=_mm256_fmadd_ps(lo,z,a20);
    a21=_mm256_fmadd_ps(hi,z,a21);
   }
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+1)*6+3);
    a30=_mm256_fmadd_ps(lo,z,a30);
    a31=_mm256_fmadd_ps(hi,z,a31);
   }
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+1)*6+4);
    a40=_mm256_fmadd_ps(lo,z,a40);
    a41=_mm256_fmadd_ps(hi,z,a41);
   }
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+1)*6+5);
    a50=_mm256_fmadd_ps(lo,z,a50);
    a51=_mm256_fmadd_ps(hi,z,a51);
   }
   asm volatile("" : "+x"(a00),"+x"(a01),"+x"(a10),"+x"(a11),"+x"(a20),"+x"(a21),"+x"(a30),"+x"(a31),"+x"(a40),"+x"(a41),"+x"(a50),"+x"(a51) : : "memory");
  }
  {
   __m256 lo=_mm256_loadu_ps(x+(k+2)*400);
   __m256 hi=_mm256_loadu_ps(x+(k+2)*400+8);
   _mm256_store_ps(packed+(k+2)*16,lo);
   _mm256_store_ps(packed+(k+2)*16+8,hi);
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+2)*6+0);
    a00=_mm256_fmadd_ps(lo,z,a00);
    a01=_mm256_fmadd_ps(hi,z,a01);
   }
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+2)*6+1);
    a10=_mm256_fmadd_ps(lo,z,a10);
    a11=_mm256_fmadd_ps(hi,z,a11);
   }
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+2)*6+2);
    a20=_mm256_fmadd_ps(lo,z,a20);
    a21=_mm256_fmadd_ps(hi,z,a21);
   }
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+2)*6+3);
    a30=_mm256_fmadd_ps(lo,z,a30);
    a31=_mm256_fmadd_ps(hi,z,a31);
   }
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+2)*6+4);
    a40=_mm256_fmadd_ps(lo,z,a40);
    a41=_mm256_fmadd_ps(hi,z,a41);
   }
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+2)*6+5);
    a50=_mm256_fmadd_ps(lo,z,a50);
    a51=_mm256_fmadd_ps(hi,z,a51);
   }
   asm volatile("" : "+x"(a00),"+x"(a01),"+x"(a10),"+x"(a11),"+x"(a20),"+x"(a21),"+x"(a30),"+x"(a31),"+x"(a40),"+x"(a41),"+x"(a50),"+x"(a51) : : "memory");
  }
  {
   __m256 lo=_mm256_loadu_ps(x+(k+3)*400);
   __m256 hi=_mm256_loadu_ps(x+(k+3)*400+8);
   _mm256_store_ps(packed+(k+3)*16,lo);
   _mm256_store_ps(packed+(k+3)*16+8,hi);
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+3)*6+0);
    a00=_mm256_fmadd_ps(lo,z,a00);
    a01=_mm256_fmadd_ps(hi,z,a01);
   }
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+3)*6+1);
    a10=_mm256_fmadd_ps(lo,z,a10);
    a11=_mm256_fmadd_ps(hi,z,a11);
   }
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+3)*6+2);
    a20=_mm256_fmadd_ps(lo,z,a20);
    a21=_mm256_fmadd_ps(hi,z,a21);
   }
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+3)*6+3);
    a30=_mm256_fmadd_ps(lo,z,a30);
    a31=_mm256_fmadd_ps(hi,z,a31);
   }
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+3)*6+4);
    a40=_mm256_fmadd_ps(lo,z,a40);
    a41=_mm256_fmadd_ps(hi,z,a41);
   }
   {
    const __m256 z=_mm256_broadcast_ss(w+(k+3)*6+5);
    a50=_mm256_fmadd_ps(lo,z,a50);
    a51=_mm256_fmadd_ps(hi,z,a51);
   }
   asm volatile("" : "+x"(a00),"+x"(a01),"+x"(a10),"+x"(a11),"+x"(a20),"+x"(a21),"+x"(a30),"+x"(a31),"+x"(a40),"+x"(a41),"+x"(a50),"+x"(a51) : : "memory");
  }
 }
 if constexpr(Stream)_mm256_stream_ps(y+0*400+0,a00);else _mm256_storeu_ps(y+0*400+0,a00);
 if constexpr(Stream)_mm256_stream_ps(y+0*400+8,a01);else _mm256_storeu_ps(y+0*400+8,a01);
 if constexpr(Stream)_mm256_stream_ps(y+1*400+0,a10);else _mm256_storeu_ps(y+1*400+0,a10);
 if constexpr(Stream)_mm256_stream_ps(y+1*400+8,a11);else _mm256_storeu_ps(y+1*400+8,a11);
 if constexpr(Stream)_mm256_stream_ps(y+2*400+0,a20);else _mm256_storeu_ps(y+2*400+0,a20);
 if constexpr(Stream)_mm256_stream_ps(y+2*400+8,a21);else _mm256_storeu_ps(y+2*400+8,a21);
 if constexpr(Stream)_mm256_stream_ps(y+3*400+0,a30);else _mm256_storeu_ps(y+3*400+0,a30);
 if constexpr(Stream)_mm256_stream_ps(y+3*400+8,a31);else _mm256_storeu_ps(y+3*400+8,a31);
 if constexpr(Stream)_mm256_stream_ps(y+4*400+0,a40);else _mm256_storeu_ps(y+4*400+0,a40);
 if constexpr(Stream)_mm256_stream_ps(y+4*400+8,a41);else _mm256_storeu_ps(y+4*400+8,a41);
 if constexpr(Stream)_mm256_stream_ps(y+5*400+0,a50);else _mm256_storeu_ps(y+5*400+0,a50);
 if constexpr(Stream)_mm256_stream_ps(y+5*400+8,a51);else _mm256_storeu_ps(y+5*400+8,a51);
}
