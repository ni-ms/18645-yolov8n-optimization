"""Weight-held3x32 intrinsic source; no native output generated locally."""
from pathlib import Path

def source():
 t=['#pragma once','#include <immintrin.h>','#include <cstddef>',
 'template<int M,int U,int XS,int YS,bool Force,bool First> static __attribute__((always_inline)) inline void held_tile(const float* __restrict__ x,const float*w,const float*b,float* __restrict__ y,int len){']
 for m in [1,2,3]:
  t.append(f' if constexpr(M=={m}){{')
  for i in range(m):
   for j in range(4):t.append(f'  __m256 a{i}_{j}=First?_mm256_set1_ps(b[{i}]):_mm256_loadu_ps(y+{i}*YS+{j*8});')
  t.append('  for(int k=0;k<len;k+=U){')
  for u in range(2):
   t.append(f'   if constexpr(U>{u}){{')
   for i in range(m):t.append(f'    __m256 q{i}=_mm256_set1_ps(w[(size_t)(k+{u})*M+{i}]);')
   for j in range(4):
    t.append(f'    {{__m256 xx=_mm256_loadu_ps(x+(size_t)(k+{u})*XS+{j*8});')
    t.append('     if constexpr(Force){__asm__ __volatile__("" : "+x"(xx));}')
    for i in range(m):t.append(f'     a{i}_{j}=_mm256_fmadd_ps(xx,q{i},a{i}_{j});')
    t.append('    }')
   t.append('   }')
  t.append('  }')
  for i in range(m):
   for j in range(4):t.append(f'  _mm256_storeu_ps(y+{i}*YS+{j*8},a{i}_{j});')
  t.append(' }')
 t.append('}');return '\n'.join(t)+'\n'
if __name__=='__main__':(Path(__file__).parent/'fixed_tiles.h').write_text(source())
