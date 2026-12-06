// Generated ONLY for panel5_specialize_v1.
#pragma once
#include <immintrin.h>

static __attribute__((always_inline)) inline void tile_1_1(const float*x,const float*w,const float*b,float*y,int C,int S,int kb,int ke,bool first) {
 __m256 a0_0=first?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+(size_t)0*S+0);
 for(int k=kb;k<ke;++k){
  __m256 x0=_mm256_loadu_ps(x+(size_t)k*S+0);
  __m256 w0=_mm256_set1_ps(w[(size_t)0*C+k]);
  a0_0=_mm256_fmadd_ps(x0,w0,a0_0);
 }
 _mm256_storeu_ps(y+(size_t)0*S+0,a0_0);
}
static __attribute__((always_inline)) inline void tile_1_2(const float*x,const float*w,const float*b,float*y,int C,int S,int kb,int ke,bool first) {
 __m256 a0_0=first?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+(size_t)0*S+0);
 __m256 a0_1=first?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+(size_t)0*S+8);
 for(int k=kb;k<ke;++k){
  __m256 x0=_mm256_loadu_ps(x+(size_t)k*S+0);
  __m256 x1=_mm256_loadu_ps(x+(size_t)k*S+8);
  __m256 w0=_mm256_set1_ps(w[(size_t)0*C+k]);
  a0_0=_mm256_fmadd_ps(x0,w0,a0_0);
  a0_1=_mm256_fmadd_ps(x1,w0,a0_1);
 }
 _mm256_storeu_ps(y+(size_t)0*S+0,a0_0);
 _mm256_storeu_ps(y+(size_t)0*S+8,a0_1);
}
static __attribute__((always_inline)) inline void masked_1(const float*x,const float*w,const float*b,float*y,int C,int S,int kb,int ke,bool first,int valid) {
 __m256i mask=_mm256_cmpgt_epi32(_mm256_set1_epi32(valid),_mm256_setr_epi32(0,1,2,3,4,5,6,7));
 __m256 a0=first?_mm256_set1_ps(b[0]):_mm256_maskload_ps(y+(size_t)0*S,mask);
 for(int k=kb;k<ke;++k){ __m256 xx=_mm256_maskload_ps(x+(size_t)k*S,mask);
  a0=_mm256_fmadd_ps(xx,_mm256_set1_ps(w[(size_t)0*C+k]),a0);
 }
 _mm256_maskstore_ps(y+(size_t)0*S,mask,a0);
}
static __attribute__((always_inline)) inline void tile_2_1(const float*x,const float*w,const float*b,float*y,int C,int S,int kb,int ke,bool first) {
 __m256 a0_0=first?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+(size_t)0*S+0);
 __m256 a1_0=first?_mm256_set1_ps(b[1]):_mm256_loadu_ps(y+(size_t)1*S+0);
 for(int k=kb;k<ke;++k){
  __m256 x0=_mm256_loadu_ps(x+(size_t)k*S+0);
  __m256 w0=_mm256_set1_ps(w[(size_t)0*C+k]);
  a0_0=_mm256_fmadd_ps(x0,w0,a0_0);
  __m256 w1=_mm256_set1_ps(w[(size_t)1*C+k]);
  a1_0=_mm256_fmadd_ps(x0,w1,a1_0);
 }
 _mm256_storeu_ps(y+(size_t)0*S+0,a0_0);
 _mm256_storeu_ps(y+(size_t)1*S+0,a1_0);
}
static __attribute__((always_inline)) inline void tile_2_2(const float*x,const float*w,const float*b,float*y,int C,int S,int kb,int ke,bool first) {
 __m256 a0_0=first?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+(size_t)0*S+0);
 __m256 a0_1=first?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+(size_t)0*S+8);
 __m256 a1_0=first?_mm256_set1_ps(b[1]):_mm256_loadu_ps(y+(size_t)1*S+0);
 __m256 a1_1=first?_mm256_set1_ps(b[1]):_mm256_loadu_ps(y+(size_t)1*S+8);
 for(int k=kb;k<ke;++k){
  __m256 x0=_mm256_loadu_ps(x+(size_t)k*S+0);
  __m256 x1=_mm256_loadu_ps(x+(size_t)k*S+8);
  __m256 w0=_mm256_set1_ps(w[(size_t)0*C+k]);
  a0_0=_mm256_fmadd_ps(x0,w0,a0_0);
  a0_1=_mm256_fmadd_ps(x1,w0,a0_1);
  __m256 w1=_mm256_set1_ps(w[(size_t)1*C+k]);
  a1_0=_mm256_fmadd_ps(x0,w1,a1_0);
  a1_1=_mm256_fmadd_ps(x1,w1,a1_1);
 }
 _mm256_storeu_ps(y+(size_t)0*S+0,a0_0);
 _mm256_storeu_ps(y+(size_t)0*S+8,a0_1);
 _mm256_storeu_ps(y+(size_t)1*S+0,a1_0);
 _mm256_storeu_ps(y+(size_t)1*S+8,a1_1);
}
static __attribute__((always_inline)) inline void masked_2(const float*x,const float*w,const float*b,float*y,int C,int S,int kb,int ke,bool first,int valid) {
 __m256i mask=_mm256_cmpgt_epi32(_mm256_set1_epi32(valid),_mm256_setr_epi32(0,1,2,3,4,5,6,7));
 __m256 a0=first?_mm256_set1_ps(b[0]):_mm256_maskload_ps(y+(size_t)0*S,mask);
 __m256 a1=first?_mm256_set1_ps(b[1]):_mm256_maskload_ps(y+(size_t)1*S,mask);
 for(int k=kb;k<ke;++k){ __m256 xx=_mm256_maskload_ps(x+(size_t)k*S,mask);
  a0=_mm256_fmadd_ps(xx,_mm256_set1_ps(w[(size_t)0*C+k]),a0);
  a1=_mm256_fmadd_ps(xx,_mm256_set1_ps(w[(size_t)1*C+k]),a1);
 }
 _mm256_maskstore_ps(y+(size_t)0*S,mask,a0);
 _mm256_maskstore_ps(y+(size_t)1*S,mask,a1);
}
static __attribute__((always_inline)) inline void tile_3_1(const float*x,const float*w,const float*b,float*y,int C,int S,int kb,int ke,bool first) {
 __m256 a0_0=first?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+(size_t)0*S+0);
 __m256 a1_0=first?_mm256_set1_ps(b[1]):_mm256_loadu_ps(y+(size_t)1*S+0);
 __m256 a2_0=first?_mm256_set1_ps(b[2]):_mm256_loadu_ps(y+(size_t)2*S+0);
 for(int k=kb;k<ke;++k){
  __m256 x0=_mm256_loadu_ps(x+(size_t)k*S+0);
  __m256 w0=_mm256_set1_ps(w[(size_t)0*C+k]);
  a0_0=_mm256_fmadd_ps(x0,w0,a0_0);
  __m256 w1=_mm256_set1_ps(w[(size_t)1*C+k]);
  a1_0=_mm256_fmadd_ps(x0,w1,a1_0);
  __m256 w2=_mm256_set1_ps(w[(size_t)2*C+k]);
  a2_0=_mm256_fmadd_ps(x0,w2,a2_0);
 }
 _mm256_storeu_ps(y+(size_t)0*S+0,a0_0);
 _mm256_storeu_ps(y+(size_t)1*S+0,a1_0);
 _mm256_storeu_ps(y+(size_t)2*S+0,a2_0);
}
static __attribute__((always_inline)) inline void tile_3_2(const float*x,const float*w,const float*b,float*y,int C,int S,int kb,int ke,bool first) {
 __m256 a0_0=first?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+(size_t)0*S+0);
 __m256 a0_1=first?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+(size_t)0*S+8);
 __m256 a1_0=first?_mm256_set1_ps(b[1]):_mm256_loadu_ps(y+(size_t)1*S+0);
 __m256 a1_1=first?_mm256_set1_ps(b[1]):_mm256_loadu_ps(y+(size_t)1*S+8);
 __m256 a2_0=first?_mm256_set1_ps(b[2]):_mm256_loadu_ps(y+(size_t)2*S+0);
 __m256 a2_1=first?_mm256_set1_ps(b[2]):_mm256_loadu_ps(y+(size_t)2*S+8);
 for(int k=kb;k<ke;++k){
  __m256 x0=_mm256_loadu_ps(x+(size_t)k*S+0);
  __m256 x1=_mm256_loadu_ps(x+(size_t)k*S+8);
  __m256 w0=_mm256_set1_ps(w[(size_t)0*C+k]);
  a0_0=_mm256_fmadd_ps(x0,w0,a0_0);
  a0_1=_mm256_fmadd_ps(x1,w0,a0_1);
  __m256 w1=_mm256_set1_ps(w[(size_t)1*C+k]);
  a1_0=_mm256_fmadd_ps(x0,w1,a1_0);
  a1_1=_mm256_fmadd_ps(x1,w1,a1_1);
  __m256 w2=_mm256_set1_ps(w[(size_t)2*C+k]);
  a2_0=_mm256_fmadd_ps(x0,w2,a2_0);
  a2_1=_mm256_fmadd_ps(x1,w2,a2_1);
 }
 _mm256_storeu_ps(y+(size_t)0*S+0,a0_0);
 _mm256_storeu_ps(y+(size_t)0*S+8,a0_1);
 _mm256_storeu_ps(y+(size_t)1*S+0,a1_0);
 _mm256_storeu_ps(y+(size_t)1*S+8,a1_1);
 _mm256_storeu_ps(y+(size_t)2*S+0,a2_0);
 _mm256_storeu_ps(y+(size_t)2*S+8,a2_1);
}
static __attribute__((always_inline)) inline void masked_3(const float*x,const float*w,const float*b,float*y,int C,int S,int kb,int ke,bool first,int valid) {
 __m256i mask=_mm256_cmpgt_epi32(_mm256_set1_epi32(valid),_mm256_setr_epi32(0,1,2,3,4,5,6,7));
 __m256 a0=first?_mm256_set1_ps(b[0]):_mm256_maskload_ps(y+(size_t)0*S,mask);
 __m256 a1=first?_mm256_set1_ps(b[1]):_mm256_maskload_ps(y+(size_t)1*S,mask);
 __m256 a2=first?_mm256_set1_ps(b[2]):_mm256_maskload_ps(y+(size_t)2*S,mask);
 for(int k=kb;k<ke;++k){ __m256 xx=_mm256_maskload_ps(x+(size_t)k*S,mask);
  a0=_mm256_fmadd_ps(xx,_mm256_set1_ps(w[(size_t)0*C+k]),a0);
  a1=_mm256_fmadd_ps(xx,_mm256_set1_ps(w[(size_t)1*C+k]),a1);
  a2=_mm256_fmadd_ps(xx,_mm256_set1_ps(w[(size_t)2*C+k]),a2);
 }
 _mm256_maskstore_ps(y+(size_t)0*S,mask,a0);
 _mm256_maskstore_ps(y+(size_t)1*S,mask,a1);
 _mm256_maskstore_ps(y+(size_t)2*S,mask,a2);
}
static __attribute__((always_inline)) inline void tile_4_1(const float*x,const float*w,const float*b,float*y,int C,int S,int kb,int ke,bool first) {
 __m256 a0_0=first?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+(size_t)0*S+0);
 __m256 a1_0=first?_mm256_set1_ps(b[1]):_mm256_loadu_ps(y+(size_t)1*S+0);
 __m256 a2_0=first?_mm256_set1_ps(b[2]):_mm256_loadu_ps(y+(size_t)2*S+0);
 __m256 a3_0=first?_mm256_set1_ps(b[3]):_mm256_loadu_ps(y+(size_t)3*S+0);
 for(int k=kb;k<ke;++k){
  __m256 x0=_mm256_loadu_ps(x+(size_t)k*S+0);
  __m256 w0=_mm256_set1_ps(w[(size_t)0*C+k]);
  a0_0=_mm256_fmadd_ps(x0,w0,a0_0);
  __m256 w1=_mm256_set1_ps(w[(size_t)1*C+k]);
  a1_0=_mm256_fmadd_ps(x0,w1,a1_0);
  __m256 w2=_mm256_set1_ps(w[(size_t)2*C+k]);
  a2_0=_mm256_fmadd_ps(x0,w2,a2_0);
  __m256 w3=_mm256_set1_ps(w[(size_t)3*C+k]);
  a3_0=_mm256_fmadd_ps(x0,w3,a3_0);
 }
 _mm256_storeu_ps(y+(size_t)0*S+0,a0_0);
 _mm256_storeu_ps(y+(size_t)1*S+0,a1_0);
 _mm256_storeu_ps(y+(size_t)2*S+0,a2_0);
 _mm256_storeu_ps(y+(size_t)3*S+0,a3_0);
}
static __attribute__((always_inline)) inline void tile_4_2(const float*x,const float*w,const float*b,float*y,int C,int S,int kb,int ke,bool first) {
 __m256 a0_0=first?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+(size_t)0*S+0);
 __m256 a0_1=first?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+(size_t)0*S+8);
 __m256 a1_0=first?_mm256_set1_ps(b[1]):_mm256_loadu_ps(y+(size_t)1*S+0);
 __m256 a1_1=first?_mm256_set1_ps(b[1]):_mm256_loadu_ps(y+(size_t)1*S+8);
 __m256 a2_0=first?_mm256_set1_ps(b[2]):_mm256_loadu_ps(y+(size_t)2*S+0);
 __m256 a2_1=first?_mm256_set1_ps(b[2]):_mm256_loadu_ps(y+(size_t)2*S+8);
 __m256 a3_0=first?_mm256_set1_ps(b[3]):_mm256_loadu_ps(y+(size_t)3*S+0);
 __m256 a3_1=first?_mm256_set1_ps(b[3]):_mm256_loadu_ps(y+(size_t)3*S+8);
 for(int k=kb;k<ke;++k){
  __m256 x0=_mm256_loadu_ps(x+(size_t)k*S+0);
  __m256 x1=_mm256_loadu_ps(x+(size_t)k*S+8);
  __m256 w0=_mm256_set1_ps(w[(size_t)0*C+k]);
  a0_0=_mm256_fmadd_ps(x0,w0,a0_0);
  a0_1=_mm256_fmadd_ps(x1,w0,a0_1);
  __m256 w1=_mm256_set1_ps(w[(size_t)1*C+k]);
  a1_0=_mm256_fmadd_ps(x0,w1,a1_0);
  a1_1=_mm256_fmadd_ps(x1,w1,a1_1);
  __m256 w2=_mm256_set1_ps(w[(size_t)2*C+k]);
  a2_0=_mm256_fmadd_ps(x0,w2,a2_0);
  a2_1=_mm256_fmadd_ps(x1,w2,a2_1);
  __m256 w3=_mm256_set1_ps(w[(size_t)3*C+k]);
  a3_0=_mm256_fmadd_ps(x0,w3,a3_0);
  a3_1=_mm256_fmadd_ps(x1,w3,a3_1);
 }
 _mm256_storeu_ps(y+(size_t)0*S+0,a0_0);
 _mm256_storeu_ps(y+(size_t)0*S+8,a0_1);
 _mm256_storeu_ps(y+(size_t)1*S+0,a1_0);
 _mm256_storeu_ps(y+(size_t)1*S+8,a1_1);
 _mm256_storeu_ps(y+(size_t)2*S+0,a2_0);
 _mm256_storeu_ps(y+(size_t)2*S+8,a2_1);
 _mm256_storeu_ps(y+(size_t)3*S+0,a3_0);
 _mm256_storeu_ps(y+(size_t)3*S+8,a3_1);
}
static __attribute__((always_inline)) inline void masked_4(const float*x,const float*w,const float*b,float*y,int C,int S,int kb,int ke,bool first,int valid) {
 __m256i mask=_mm256_cmpgt_epi32(_mm256_set1_epi32(valid),_mm256_setr_epi32(0,1,2,3,4,5,6,7));
 __m256 a0=first?_mm256_set1_ps(b[0]):_mm256_maskload_ps(y+(size_t)0*S,mask);
 __m256 a1=first?_mm256_set1_ps(b[1]):_mm256_maskload_ps(y+(size_t)1*S,mask);
 __m256 a2=first?_mm256_set1_ps(b[2]):_mm256_maskload_ps(y+(size_t)2*S,mask);
 __m256 a3=first?_mm256_set1_ps(b[3]):_mm256_maskload_ps(y+(size_t)3*S,mask);
 for(int k=kb;k<ke;++k){ __m256 xx=_mm256_maskload_ps(x+(size_t)k*S,mask);
  a0=_mm256_fmadd_ps(xx,_mm256_set1_ps(w[(size_t)0*C+k]),a0);
  a1=_mm256_fmadd_ps(xx,_mm256_set1_ps(w[(size_t)1*C+k]),a1);
  a2=_mm256_fmadd_ps(xx,_mm256_set1_ps(w[(size_t)2*C+k]),a2);
  a3=_mm256_fmadd_ps(xx,_mm256_set1_ps(w[(size_t)3*C+k]),a3);
 }
 _mm256_maskstore_ps(y+(size_t)0*S,mask,a0);
 _mm256_maskstore_ps(y+(size_t)1*S,mask,a1);
 _mm256_maskstore_ps(y+(size_t)2*S,mask,a2);
 _mm256_maskstore_ps(y+(size_t)3*S,mask,a3);
}
static __attribute__((always_inline)) inline void tile_5_1(const float*x,const float*w,const float*b,float*y,int C,int S,int kb,int ke,bool first) {
 __m256 a0_0=first?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+(size_t)0*S+0);
 __m256 a1_0=first?_mm256_set1_ps(b[1]):_mm256_loadu_ps(y+(size_t)1*S+0);
 __m256 a2_0=first?_mm256_set1_ps(b[2]):_mm256_loadu_ps(y+(size_t)2*S+0);
 __m256 a3_0=first?_mm256_set1_ps(b[3]):_mm256_loadu_ps(y+(size_t)3*S+0);
 __m256 a4_0=first?_mm256_set1_ps(b[4]):_mm256_loadu_ps(y+(size_t)4*S+0);
 for(int k=kb;k<ke;++k){
  __m256 x0=_mm256_loadu_ps(x+(size_t)k*S+0);
  __m256 w0=_mm256_set1_ps(w[(size_t)0*C+k]);
  a0_0=_mm256_fmadd_ps(x0,w0,a0_0);
  __m256 w1=_mm256_set1_ps(w[(size_t)1*C+k]);
  a1_0=_mm256_fmadd_ps(x0,w1,a1_0);
  __m256 w2=_mm256_set1_ps(w[(size_t)2*C+k]);
  a2_0=_mm256_fmadd_ps(x0,w2,a2_0);
  __m256 w3=_mm256_set1_ps(w[(size_t)3*C+k]);
  a3_0=_mm256_fmadd_ps(x0,w3,a3_0);
  __m256 w4=_mm256_set1_ps(w[(size_t)4*C+k]);
  a4_0=_mm256_fmadd_ps(x0,w4,a4_0);
 }
 _mm256_storeu_ps(y+(size_t)0*S+0,a0_0);
 _mm256_storeu_ps(y+(size_t)1*S+0,a1_0);
 _mm256_storeu_ps(y+(size_t)2*S+0,a2_0);
 _mm256_storeu_ps(y+(size_t)3*S+0,a3_0);
 _mm256_storeu_ps(y+(size_t)4*S+0,a4_0);
}
static __attribute__((always_inline)) inline void tile_5_2(const float*x,const float*w,const float*b,float*y,int C,int S,int kb,int ke,bool first) {
 __m256 a0_0=first?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+(size_t)0*S+0);
 __m256 a0_1=first?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+(size_t)0*S+8);
 __m256 a1_0=first?_mm256_set1_ps(b[1]):_mm256_loadu_ps(y+(size_t)1*S+0);
 __m256 a1_1=first?_mm256_set1_ps(b[1]):_mm256_loadu_ps(y+(size_t)1*S+8);
 __m256 a2_0=first?_mm256_set1_ps(b[2]):_mm256_loadu_ps(y+(size_t)2*S+0);
 __m256 a2_1=first?_mm256_set1_ps(b[2]):_mm256_loadu_ps(y+(size_t)2*S+8);
 __m256 a3_0=first?_mm256_set1_ps(b[3]):_mm256_loadu_ps(y+(size_t)3*S+0);
 __m256 a3_1=first?_mm256_set1_ps(b[3]):_mm256_loadu_ps(y+(size_t)3*S+8);
 __m256 a4_0=first?_mm256_set1_ps(b[4]):_mm256_loadu_ps(y+(size_t)4*S+0);
 __m256 a4_1=first?_mm256_set1_ps(b[4]):_mm256_loadu_ps(y+(size_t)4*S+8);
 for(int k=kb;k<ke;++k){
  __m256 x0=_mm256_loadu_ps(x+(size_t)k*S+0);
  __m256 x1=_mm256_loadu_ps(x+(size_t)k*S+8);
  __m256 w0=_mm256_set1_ps(w[(size_t)0*C+k]);
  a0_0=_mm256_fmadd_ps(x0,w0,a0_0);
  a0_1=_mm256_fmadd_ps(x1,w0,a0_1);
  __m256 w1=_mm256_set1_ps(w[(size_t)1*C+k]);
  a1_0=_mm256_fmadd_ps(x0,w1,a1_0);
  a1_1=_mm256_fmadd_ps(x1,w1,a1_1);
  __m256 w2=_mm256_set1_ps(w[(size_t)2*C+k]);
  a2_0=_mm256_fmadd_ps(x0,w2,a2_0);
  a2_1=_mm256_fmadd_ps(x1,w2,a2_1);
  __m256 w3=_mm256_set1_ps(w[(size_t)3*C+k]);
  a3_0=_mm256_fmadd_ps(x0,w3,a3_0);
  a3_1=_mm256_fmadd_ps(x1,w3,a3_1);
  __m256 w4=_mm256_set1_ps(w[(size_t)4*C+k]);
  a4_0=_mm256_fmadd_ps(x0,w4,a4_0);
  a4_1=_mm256_fmadd_ps(x1,w4,a4_1);
 }
 _mm256_storeu_ps(y+(size_t)0*S+0,a0_0);
 _mm256_storeu_ps(y+(size_t)0*S+8,a0_1);
 _mm256_storeu_ps(y+(size_t)1*S+0,a1_0);
 _mm256_storeu_ps(y+(size_t)1*S+8,a1_1);
 _mm256_storeu_ps(y+(size_t)2*S+0,a2_0);
 _mm256_storeu_ps(y+(size_t)2*S+8,a2_1);
 _mm256_storeu_ps(y+(size_t)3*S+0,a3_0);
 _mm256_storeu_ps(y+(size_t)3*S+8,a3_1);
 _mm256_storeu_ps(y+(size_t)4*S+0,a4_0);
 _mm256_storeu_ps(y+(size_t)4*S+8,a4_1);
}
static __attribute__((always_inline)) inline void masked_5(const float*x,const float*w,const float*b,float*y,int C,int S,int kb,int ke,bool first,int valid) {
 __m256i mask=_mm256_cmpgt_epi32(_mm256_set1_epi32(valid),_mm256_setr_epi32(0,1,2,3,4,5,6,7));
 __m256 a0=first?_mm256_set1_ps(b[0]):_mm256_maskload_ps(y+(size_t)0*S,mask);
 __m256 a1=first?_mm256_set1_ps(b[1]):_mm256_maskload_ps(y+(size_t)1*S,mask);
 __m256 a2=first?_mm256_set1_ps(b[2]):_mm256_maskload_ps(y+(size_t)2*S,mask);
 __m256 a3=first?_mm256_set1_ps(b[3]):_mm256_maskload_ps(y+(size_t)3*S,mask);
 __m256 a4=first?_mm256_set1_ps(b[4]):_mm256_maskload_ps(y+(size_t)4*S,mask);
 for(int k=kb;k<ke;++k){ __m256 xx=_mm256_maskload_ps(x+(size_t)k*S,mask);
  a0=_mm256_fmadd_ps(xx,_mm256_set1_ps(w[(size_t)0*C+k]),a0);
  a1=_mm256_fmadd_ps(xx,_mm256_set1_ps(w[(size_t)1*C+k]),a1);
  a2=_mm256_fmadd_ps(xx,_mm256_set1_ps(w[(size_t)2*C+k]),a2);
  a3=_mm256_fmadd_ps(xx,_mm256_set1_ps(w[(size_t)3*C+k]),a3);
  a4=_mm256_fmadd_ps(xx,_mm256_set1_ps(w[(size_t)4*C+k]),a4);
 }
 _mm256_maskstore_ps(y+(size_t)0*S,mask,a0);
 _mm256_maskstore_ps(y+(size_t)1*S,mask,a1);
 _mm256_maskstore_ps(y+(size_t)2*S,mask,a2);
 _mm256_maskstore_ps(y+(size_t)3*S,mask,a3);
 _mm256_maskstore_ps(y+(size_t)4*S,mask,a4);
}
template<int U,bool Packed> static __attribute__((always_inline)) inline void course_tile5(const float*x,const float*w,const float*b,float*y,int C,int S,int kb,int ke,bool first){
 static_assert(U==1||U==2||U==4,"supported unroll");
 __m256 a0_0=first?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+(size_t)0*S+0);
 __m256 a0_1=first?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+(size_t)0*S+8);
 __m256 a1_0=first?_mm256_set1_ps(b[1]):_mm256_loadu_ps(y+(size_t)1*S+0);
 __m256 a1_1=first?_mm256_set1_ps(b[1]):_mm256_loadu_ps(y+(size_t)1*S+8);
 __m256 a2_0=first?_mm256_set1_ps(b[2]):_mm256_loadu_ps(y+(size_t)2*S+0);
 __m256 a2_1=first?_mm256_set1_ps(b[2]):_mm256_loadu_ps(y+(size_t)2*S+8);
 __m256 a3_0=first?_mm256_set1_ps(b[3]):_mm256_loadu_ps(y+(size_t)3*S+0);
 __m256 a3_1=first?_mm256_set1_ps(b[3]):_mm256_loadu_ps(y+(size_t)3*S+8);
 __m256 a4_0=first?_mm256_set1_ps(b[4]):_mm256_loadu_ps(y+(size_t)4*S+0);
 __m256 a4_1=first?_mm256_set1_ps(b[4]):_mm256_loadu_ps(y+(size_t)4*S+8);
 if constexpr(Packed){
  const float*xp=x+(size_t)kb*S;
  const float*pw=w+(size_t)kb*5;
  int k=kb;
  for(;k<ke-U;k+=U){
   if constexpr(U>0){
   {
    __m256 x0=_mm256_loadu_ps(xp+(size_t)0*S+0);
    __m256 x1=_mm256_loadu_ps(xp+(size_t)0*S+8);
    __m256 q0=_mm256_set1_ps(pw[0]);
    a0_0=_mm256_fmadd_ps(x0,q0,a0_0);
    a0_1=_mm256_fmadd_ps(x1,q0,a0_1);
    __m256 q1=_mm256_set1_ps(pw[1]);
    a1_0=_mm256_fmadd_ps(x0,q1,a1_0);
    a1_1=_mm256_fmadd_ps(x1,q1,a1_1);
    __m256 q2=_mm256_set1_ps(pw[2]);
    a2_0=_mm256_fmadd_ps(x0,q2,a2_0);
    a2_1=_mm256_fmadd_ps(x1,q2,a2_1);
    __m256 q3=_mm256_set1_ps(pw[3]);
    a3_0=_mm256_fmadd_ps(x0,q3,a3_0);
    a3_1=_mm256_fmadd_ps(x1,q3,a3_1);
    __m256 q4=_mm256_set1_ps(pw[4]);
    a4_0=_mm256_fmadd_ps(x0,q4,a4_0);
    a4_1=_mm256_fmadd_ps(x1,q4,a4_1);
   }
   }
   if constexpr(U>1){
   {
    __m256 x0=_mm256_loadu_ps(xp+(size_t)1*S+0);
    __m256 x1=_mm256_loadu_ps(xp+(size_t)1*S+8);
    __m256 q0=_mm256_set1_ps(pw[5]);
    a0_0=_mm256_fmadd_ps(x0,q0,a0_0);
    a0_1=_mm256_fmadd_ps(x1,q0,a0_1);
    __m256 q1=_mm256_set1_ps(pw[6]);
    a1_0=_mm256_fmadd_ps(x0,q1,a1_0);
    a1_1=_mm256_fmadd_ps(x1,q1,a1_1);
    __m256 q2=_mm256_set1_ps(pw[7]);
    a2_0=_mm256_fmadd_ps(x0,q2,a2_0);
    a2_1=_mm256_fmadd_ps(x1,q2,a2_1);
    __m256 q3=_mm256_set1_ps(pw[8]);
    a3_0=_mm256_fmadd_ps(x0,q3,a3_0);
    a3_1=_mm256_fmadd_ps(x1,q3,a3_1);
    __m256 q4=_mm256_set1_ps(pw[9]);
    a4_0=_mm256_fmadd_ps(x0,q4,a4_0);
    a4_1=_mm256_fmadd_ps(x1,q4,a4_1);
   }
   }
   if constexpr(U>2){
   {
    __m256 x0=_mm256_loadu_ps(xp+(size_t)2*S+0);
    __m256 x1=_mm256_loadu_ps(xp+(size_t)2*S+8);
    __m256 q0=_mm256_set1_ps(pw[10]);
    a0_0=_mm256_fmadd_ps(x0,q0,a0_0);
    a0_1=_mm256_fmadd_ps(x1,q0,a0_1);
    __m256 q1=_mm256_set1_ps(pw[11]);
    a1_0=_mm256_fmadd_ps(x0,q1,a1_0);
    a1_1=_mm256_fmadd_ps(x1,q1,a1_1);
    __m256 q2=_mm256_set1_ps(pw[12]);
    a2_0=_mm256_fmadd_ps(x0,q2,a2_0);
    a2_1=_mm256_fmadd_ps(x1,q2,a2_1);
    __m256 q3=_mm256_set1_ps(pw[13]);
    a3_0=_mm256_fmadd_ps(x0,q3,a3_0);
    a3_1=_mm256_fmadd_ps(x1,q3,a3_1);
    __m256 q4=_mm256_set1_ps(pw[14]);
    a4_0=_mm256_fmadd_ps(x0,q4,a4_0);
    a4_1=_mm256_fmadd_ps(x1,q4,a4_1);
   }
   }
   if constexpr(U>3){
   {
    __m256 x0=_mm256_loadu_ps(xp+(size_t)3*S+0);
    __m256 x1=_mm256_loadu_ps(xp+(size_t)3*S+8);
    __m256 q0=_mm256_set1_ps(pw[15]);
    a0_0=_mm256_fmadd_ps(x0,q0,a0_0);
    a0_1=_mm256_fmadd_ps(x1,q0,a0_1);
    __m256 q1=_mm256_set1_ps(pw[16]);
    a1_0=_mm256_fmadd_ps(x0,q1,a1_0);
    a1_1=_mm256_fmadd_ps(x1,q1,a1_1);
    __m256 q2=_mm256_set1_ps(pw[17]);
    a2_0=_mm256_fmadd_ps(x0,q2,a2_0);
    a2_1=_mm256_fmadd_ps(x1,q2,a2_1);
    __m256 q3=_mm256_set1_ps(pw[18]);
    a3_0=_mm256_fmadd_ps(x0,q3,a3_0);
    a3_1=_mm256_fmadd_ps(x1,q3,a3_1);
    __m256 q4=_mm256_set1_ps(pw[19]);
    a4_0=_mm256_fmadd_ps(x0,q4,a4_0);
    a4_1=_mm256_fmadd_ps(x1,q4,a4_1);
   }
   }
   xp+=(size_t)U*S;
   pw+=(size_t)5*U;
  }
  for(;k<ke;++k){
   {
    __m256 x0=_mm256_loadu_ps(xp+(size_t)0*S+0);
    __m256 x1=_mm256_loadu_ps(xp+(size_t)0*S+8);
    __m256 q0=_mm256_set1_ps(pw[0]);
    a0_0=_mm256_fmadd_ps(x0,q0,a0_0);
    a0_1=_mm256_fmadd_ps(x1,q0,a0_1);
    __m256 q1=_mm256_set1_ps(pw[1]);
    a1_0=_mm256_fmadd_ps(x0,q1,a1_0);
    a1_1=_mm256_fmadd_ps(x1,q1,a1_1);
    __m256 q2=_mm256_set1_ps(pw[2]);
    a2_0=_mm256_fmadd_ps(x0,q2,a2_0);
    a2_1=_mm256_fmadd_ps(x1,q2,a2_1);
    __m256 q3=_mm256_set1_ps(pw[3]);
    a3_0=_mm256_fmadd_ps(x0,q3,a3_0);
    a3_1=_mm256_fmadd_ps(x1,q3,a3_1);
    __m256 q4=_mm256_set1_ps(pw[4]);
    a4_0=_mm256_fmadd_ps(x0,q4,a4_0);
    a4_1=_mm256_fmadd_ps(x1,q4,a4_1);
   }
   if(k+1<ke){
   xp+=(size_t)1*S;
   pw+=(size_t)5*1;
   }
  }
 }else{
  const float*xp=x+(size_t)kb*S;
  const float*w0=w+(size_t)0*C+kb;
  const float*w1=w+(size_t)1*C+kb;
  const float*w2=w+(size_t)2*C+kb;
  const float*w3=w+(size_t)3*C+kb;
  const float*w4=w+(size_t)4*C+kb;
  int k=kb;
  for(;k<ke-U;k+=U){
   if constexpr(U>0){
   {
    __m256 x0=_mm256_loadu_ps(xp+(size_t)0*S+0);
    __m256 x1=_mm256_loadu_ps(xp+(size_t)0*S+8);
    __m256 q0=_mm256_set1_ps(w0[0]);
    a0_0=_mm256_fmadd_ps(x0,q0,a0_0);
    a0_1=_mm256_fmadd_ps(x1,q0,a0_1);
    __m256 q1=_mm256_set1_ps(w1[0]);
    a1_0=_mm256_fmadd_ps(x0,q1,a1_0);
    a1_1=_mm256_fmadd_ps(x1,q1,a1_1);
    __m256 q2=_mm256_set1_ps(w2[0]);
    a2_0=_mm256_fmadd_ps(x0,q2,a2_0);
    a2_1=_mm256_fmadd_ps(x1,q2,a2_1);
    __m256 q3=_mm256_set1_ps(w3[0]);
    a3_0=_mm256_fmadd_ps(x0,q3,a3_0);
    a3_1=_mm256_fmadd_ps(x1,q3,a3_1);
    __m256 q4=_mm256_set1_ps(w4[0]);
    a4_0=_mm256_fmadd_ps(x0,q4,a4_0);
    a4_1=_mm256_fmadd_ps(x1,q4,a4_1);
   }
   }
   if constexpr(U>1){
   {
    __m256 x0=_mm256_loadu_ps(xp+(size_t)1*S+0);
    __m256 x1=_mm256_loadu_ps(xp+(size_t)1*S+8);
    __m256 q0=_mm256_set1_ps(w0[1]);
    a0_0=_mm256_fmadd_ps(x0,q0,a0_0);
    a0_1=_mm256_fmadd_ps(x1,q0,a0_1);
    __m256 q1=_mm256_set1_ps(w1[1]);
    a1_0=_mm256_fmadd_ps(x0,q1,a1_0);
    a1_1=_mm256_fmadd_ps(x1,q1,a1_1);
    __m256 q2=_mm256_set1_ps(w2[1]);
    a2_0=_mm256_fmadd_ps(x0,q2,a2_0);
    a2_1=_mm256_fmadd_ps(x1,q2,a2_1);
    __m256 q3=_mm256_set1_ps(w3[1]);
    a3_0=_mm256_fmadd_ps(x0,q3,a3_0);
    a3_1=_mm256_fmadd_ps(x1,q3,a3_1);
    __m256 q4=_mm256_set1_ps(w4[1]);
    a4_0=_mm256_fmadd_ps(x0,q4,a4_0);
    a4_1=_mm256_fmadd_ps(x1,q4,a4_1);
   }
   }
   if constexpr(U>2){
   {
    __m256 x0=_mm256_loadu_ps(xp+(size_t)2*S+0);
    __m256 x1=_mm256_loadu_ps(xp+(size_t)2*S+8);
    __m256 q0=_mm256_set1_ps(w0[2]);
    a0_0=_mm256_fmadd_ps(x0,q0,a0_0);
    a0_1=_mm256_fmadd_ps(x1,q0,a0_1);
    __m256 q1=_mm256_set1_ps(w1[2]);
    a1_0=_mm256_fmadd_ps(x0,q1,a1_0);
    a1_1=_mm256_fmadd_ps(x1,q1,a1_1);
    __m256 q2=_mm256_set1_ps(w2[2]);
    a2_0=_mm256_fmadd_ps(x0,q2,a2_0);
    a2_1=_mm256_fmadd_ps(x1,q2,a2_1);
    __m256 q3=_mm256_set1_ps(w3[2]);
    a3_0=_mm256_fmadd_ps(x0,q3,a3_0);
    a3_1=_mm256_fmadd_ps(x1,q3,a3_1);
    __m256 q4=_mm256_set1_ps(w4[2]);
    a4_0=_mm256_fmadd_ps(x0,q4,a4_0);
    a4_1=_mm256_fmadd_ps(x1,q4,a4_1);
   }
   }
   if constexpr(U>3){
   {
    __m256 x0=_mm256_loadu_ps(xp+(size_t)3*S+0);
    __m256 x1=_mm256_loadu_ps(xp+(size_t)3*S+8);
    __m256 q0=_mm256_set1_ps(w0[3]);
    a0_0=_mm256_fmadd_ps(x0,q0,a0_0);
    a0_1=_mm256_fmadd_ps(x1,q0,a0_1);
    __m256 q1=_mm256_set1_ps(w1[3]);
    a1_0=_mm256_fmadd_ps(x0,q1,a1_0);
    a1_1=_mm256_fmadd_ps(x1,q1,a1_1);
    __m256 q2=_mm256_set1_ps(w2[3]);
    a2_0=_mm256_fmadd_ps(x0,q2,a2_0);
    a2_1=_mm256_fmadd_ps(x1,q2,a2_1);
    __m256 q3=_mm256_set1_ps(w3[3]);
    a3_0=_mm256_fmadd_ps(x0,q3,a3_0);
    a3_1=_mm256_fmadd_ps(x1,q3,a3_1);
    __m256 q4=_mm256_set1_ps(w4[3]);
    a4_0=_mm256_fmadd_ps(x0,q4,a4_0);
    a4_1=_mm256_fmadd_ps(x1,q4,a4_1);
   }
   }
   xp+=(size_t)U*S;
   w0+=U;
   w1+=U;
   w2+=U;
   w3+=U;
   w4+=U;
  }
  for(;k<ke;++k){
   {
    __m256 x0=_mm256_loadu_ps(xp+(size_t)0*S+0);
    __m256 x1=_mm256_loadu_ps(xp+(size_t)0*S+8);
    __m256 q0=_mm256_set1_ps(w0[0]);
    a0_0=_mm256_fmadd_ps(x0,q0,a0_0);
    a0_1=_mm256_fmadd_ps(x1,q0,a0_1);
    __m256 q1=_mm256_set1_ps(w1[0]);
    a1_0=_mm256_fmadd_ps(x0,q1,a1_0);
    a1_1=_mm256_fmadd_ps(x1,q1,a1_1);
    __m256 q2=_mm256_set1_ps(w2[0]);
    a2_0=_mm256_fmadd_ps(x0,q2,a2_0);
    a2_1=_mm256_fmadd_ps(x1,q2,a2_1);
    __m256 q3=_mm256_set1_ps(w3[0]);
    a3_0=_mm256_fmadd_ps(x0,q3,a3_0);
    a3_1=_mm256_fmadd_ps(x1,q3,a3_1);
    __m256 q4=_mm256_set1_ps(w4[0]);
    a4_0=_mm256_fmadd_ps(x0,q4,a4_0);
    a4_1=_mm256_fmadd_ps(x1,q4,a4_1);
   }
   if(k+1<ke){
   xp+=(size_t)1*S;
   w0+=1;
   w1+=1;
   w2+=1;
   w3+=1;
   w4+=1;
   }
  }
 }
 _mm256_storeu_ps(y+(size_t)0*S+0,a0_0);
 _mm256_storeu_ps(y+(size_t)0*S+8,a0_1);
 _mm256_storeu_ps(y+(size_t)1*S+0,a1_0);
 _mm256_storeu_ps(y+(size_t)1*S+8,a1_1);
 _mm256_storeu_ps(y+(size_t)2*S+0,a2_0);
 _mm256_storeu_ps(y+(size_t)2*S+8,a2_1);
 _mm256_storeu_ps(y+(size_t)3*S+0,a3_0);
 _mm256_storeu_ps(y+(size_t)3*S+8,a3_1);
 _mm256_storeu_ps(y+(size_t)4*S+0,a4_0);
 _mm256_storeu_ps(y+(size_t)4*S+8,a4_1);
}
