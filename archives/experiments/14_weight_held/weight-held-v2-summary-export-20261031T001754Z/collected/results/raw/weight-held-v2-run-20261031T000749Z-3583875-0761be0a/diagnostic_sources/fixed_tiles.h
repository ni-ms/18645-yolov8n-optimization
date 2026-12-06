#pragma once
#include <immintrin.h>
#include <cstddef>
template<int M,int U,int XS,int YS,bool Force,bool First> static __attribute__((always_inline)) inline void held_tile(const float* __restrict__ x,const float*w,const float*b,float* __restrict__ y,int len){
 if constexpr(M==1){
  __m256 a0_0=First?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+0*YS+0);
  __m256 a0_1=First?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+0*YS+8);
  __m256 a0_2=First?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+0*YS+16);
  __m256 a0_3=First?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+0*YS+24);
  for(int k=0;k<len;k+=U){
   if constexpr(U>0){
    __m256 q0=_mm256_set1_ps(w[(size_t)(k+0)*M+0]);
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+0)*XS+0);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_0=_mm256_fmadd_ps(xx,q0,a0_0);
    }
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+0)*XS+8);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_1=_mm256_fmadd_ps(xx,q0,a0_1);
    }
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+0)*XS+16);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_2=_mm256_fmadd_ps(xx,q0,a0_2);
    }
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+0)*XS+24);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_3=_mm256_fmadd_ps(xx,q0,a0_3);
    }
   }
   if constexpr(U>1){
    __m256 q0=_mm256_set1_ps(w[(size_t)(k+1)*M+0]);
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+1)*XS+0);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_0=_mm256_fmadd_ps(xx,q0,a0_0);
    }
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+1)*XS+8);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_1=_mm256_fmadd_ps(xx,q0,a0_1);
    }
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+1)*XS+16);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_2=_mm256_fmadd_ps(xx,q0,a0_2);
    }
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+1)*XS+24);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_3=_mm256_fmadd_ps(xx,q0,a0_3);
    }
   }
  }
  _mm256_storeu_ps(y+0*YS+0,a0_0);
  _mm256_storeu_ps(y+0*YS+8,a0_1);
  _mm256_storeu_ps(y+0*YS+16,a0_2);
  _mm256_storeu_ps(y+0*YS+24,a0_3);
 }
 if constexpr(M==2){
  __m256 a0_0=First?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+0*YS+0);
  __m256 a0_1=First?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+0*YS+8);
  __m256 a0_2=First?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+0*YS+16);
  __m256 a0_3=First?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+0*YS+24);
  __m256 a1_0=First?_mm256_set1_ps(b[1]):_mm256_loadu_ps(y+1*YS+0);
  __m256 a1_1=First?_mm256_set1_ps(b[1]):_mm256_loadu_ps(y+1*YS+8);
  __m256 a1_2=First?_mm256_set1_ps(b[1]):_mm256_loadu_ps(y+1*YS+16);
  __m256 a1_3=First?_mm256_set1_ps(b[1]):_mm256_loadu_ps(y+1*YS+24);
  for(int k=0;k<len;k+=U){
   if constexpr(U>0){
    __m256 q0=_mm256_set1_ps(w[(size_t)(k+0)*M+0]);
    __m256 q1=_mm256_set1_ps(w[(size_t)(k+0)*M+1]);
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+0)*XS+0);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_0=_mm256_fmadd_ps(xx,q0,a0_0);
     a1_0=_mm256_fmadd_ps(xx,q1,a1_0);
    }
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+0)*XS+8);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_1=_mm256_fmadd_ps(xx,q0,a0_1);
     a1_1=_mm256_fmadd_ps(xx,q1,a1_1);
    }
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+0)*XS+16);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_2=_mm256_fmadd_ps(xx,q0,a0_2);
     a1_2=_mm256_fmadd_ps(xx,q1,a1_2);
    }
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+0)*XS+24);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_3=_mm256_fmadd_ps(xx,q0,a0_3);
     a1_3=_mm256_fmadd_ps(xx,q1,a1_3);
    }
   }
   if constexpr(U>1){
    __m256 q0=_mm256_set1_ps(w[(size_t)(k+1)*M+0]);
    __m256 q1=_mm256_set1_ps(w[(size_t)(k+1)*M+1]);
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+1)*XS+0);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_0=_mm256_fmadd_ps(xx,q0,a0_0);
     a1_0=_mm256_fmadd_ps(xx,q1,a1_0);
    }
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+1)*XS+8);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_1=_mm256_fmadd_ps(xx,q0,a0_1);
     a1_1=_mm256_fmadd_ps(xx,q1,a1_1);
    }
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+1)*XS+16);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_2=_mm256_fmadd_ps(xx,q0,a0_2);
     a1_2=_mm256_fmadd_ps(xx,q1,a1_2);
    }
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+1)*XS+24);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_3=_mm256_fmadd_ps(xx,q0,a0_3);
     a1_3=_mm256_fmadd_ps(xx,q1,a1_3);
    }
   }
  }
  _mm256_storeu_ps(y+0*YS+0,a0_0);
  _mm256_storeu_ps(y+0*YS+8,a0_1);
  _mm256_storeu_ps(y+0*YS+16,a0_2);
  _mm256_storeu_ps(y+0*YS+24,a0_3);
  _mm256_storeu_ps(y+1*YS+0,a1_0);
  _mm256_storeu_ps(y+1*YS+8,a1_1);
  _mm256_storeu_ps(y+1*YS+16,a1_2);
  _mm256_storeu_ps(y+1*YS+24,a1_3);
 }
 if constexpr(M==3){
  __m256 a0_0=First?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+0*YS+0);
  __m256 a0_1=First?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+0*YS+8);
  __m256 a0_2=First?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+0*YS+16);
  __m256 a0_3=First?_mm256_set1_ps(b[0]):_mm256_loadu_ps(y+0*YS+24);
  __m256 a1_0=First?_mm256_set1_ps(b[1]):_mm256_loadu_ps(y+1*YS+0);
  __m256 a1_1=First?_mm256_set1_ps(b[1]):_mm256_loadu_ps(y+1*YS+8);
  __m256 a1_2=First?_mm256_set1_ps(b[1]):_mm256_loadu_ps(y+1*YS+16);
  __m256 a1_3=First?_mm256_set1_ps(b[1]):_mm256_loadu_ps(y+1*YS+24);
  __m256 a2_0=First?_mm256_set1_ps(b[2]):_mm256_loadu_ps(y+2*YS+0);
  __m256 a2_1=First?_mm256_set1_ps(b[2]):_mm256_loadu_ps(y+2*YS+8);
  __m256 a2_2=First?_mm256_set1_ps(b[2]):_mm256_loadu_ps(y+2*YS+16);
  __m256 a2_3=First?_mm256_set1_ps(b[2]):_mm256_loadu_ps(y+2*YS+24);
  for(int k=0;k<len;k+=U){
   if constexpr(U>0){
    __m256 q0=_mm256_set1_ps(w[(size_t)(k+0)*M+0]);
    __m256 q1=_mm256_set1_ps(w[(size_t)(k+0)*M+1]);
    __m256 q2=_mm256_set1_ps(w[(size_t)(k+0)*M+2]);
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+0)*XS+0);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_0=_mm256_fmadd_ps(xx,q0,a0_0);
     a1_0=_mm256_fmadd_ps(xx,q1,a1_0);
     a2_0=_mm256_fmadd_ps(xx,q2,a2_0);
    }
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+0)*XS+8);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_1=_mm256_fmadd_ps(xx,q0,a0_1);
     a1_1=_mm256_fmadd_ps(xx,q1,a1_1);
     a2_1=_mm256_fmadd_ps(xx,q2,a2_1);
    }
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+0)*XS+16);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_2=_mm256_fmadd_ps(xx,q0,a0_2);
     a1_2=_mm256_fmadd_ps(xx,q1,a1_2);
     a2_2=_mm256_fmadd_ps(xx,q2,a2_2);
    }
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+0)*XS+24);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_3=_mm256_fmadd_ps(xx,q0,a0_3);
     a1_3=_mm256_fmadd_ps(xx,q1,a1_3);
     a2_3=_mm256_fmadd_ps(xx,q2,a2_3);
    }
   }
   if constexpr(U>1){
    __m256 q0=_mm256_set1_ps(w[(size_t)(k+1)*M+0]);
    __m256 q1=_mm256_set1_ps(w[(size_t)(k+1)*M+1]);
    __m256 q2=_mm256_set1_ps(w[(size_t)(k+1)*M+2]);
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+1)*XS+0);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_0=_mm256_fmadd_ps(xx,q0,a0_0);
     a1_0=_mm256_fmadd_ps(xx,q1,a1_0);
     a2_0=_mm256_fmadd_ps(xx,q2,a2_0);
    }
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+1)*XS+8);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_1=_mm256_fmadd_ps(xx,q0,a0_1);
     a1_1=_mm256_fmadd_ps(xx,q1,a1_1);
     a2_1=_mm256_fmadd_ps(xx,q2,a2_1);
    }
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+1)*XS+16);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_2=_mm256_fmadd_ps(xx,q0,a0_2);
     a1_2=_mm256_fmadd_ps(xx,q1,a1_2);
     a2_2=_mm256_fmadd_ps(xx,q2,a2_2);
    }
    {__m256 xx=_mm256_loadu_ps(x+(size_t)(k+1)*XS+24);
     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}
     a0_3=_mm256_fmadd_ps(xx,q0,a0_3);
     a1_3=_mm256_fmadd_ps(xx,q1,a1_3);
     a2_3=_mm256_fmadd_ps(xx,q2,a2_3);
    }
   }
  }
  _mm256_storeu_ps(y+0*YS+0,a0_0);
  _mm256_storeu_ps(y+0*YS+8,a0_1);
  _mm256_storeu_ps(y+0*YS+16,a0_2);
  _mm256_storeu_ps(y+0*YS+24,a0_3);
  _mm256_storeu_ps(y+1*YS+0,a1_0);
  _mm256_storeu_ps(y+1*YS+8,a1_1);
  _mm256_storeu_ps(y+1*YS+16,a1_2);
  _mm256_storeu_ps(y+1*YS+24,a1_3);
  _mm256_storeu_ps(y+2*YS+0,a2_0);
  _mm256_storeu_ps(y+2*YS+8,a2_1);
  _mm256_storeu_ps(y+2*YS+16,a2_2);
  _mm256_storeu_ps(y+2*YS+24,a2_3);
 }
}
