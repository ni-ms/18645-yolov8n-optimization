"""Generate ordered output-channel SIMD for exactly four valid tail positions.
ECE adds the empty register constraint before freezing this new experiment.
This generator emits C++ source, never assembly.
"""
from pathlib import Path
import os

def register_constraint(n):
    return '   if constexpr(Force){__asm__ __volatile__("" : '+','.join('"+x"(q%d)'%g for g in range(n))+');}'

def source():
 assert os.uname().sysname=='Linux' and os.uname().nodename.split('.')[0]=='ece006','ECE only'
 t=['#pragma once','#include <immintrin.h>','#include <cstddef>',
    'template<int N,bool Force,int C,int XS,int YS>',
    'static __attribute__((always_inline)) inline void tail_tile(const float* __restrict__ x,const float*w,const float*b,float* __restrict__ y){']
 for n in [2,3]:
  t.append(f' if constexpr(N=={n}){{')
  for j in range(4):
   for g in range(n):t.append(f'  __m256 a{j}_{g}=_mm256_loadu_ps(b+{g*8});')
  t.append('  for(int k=0;k<C;++k){')
  for g in range(n):t.append(f'   __m256 q{g}=_mm256_loadu_ps(w+((size_t){g}*C+k)*8);')
  t.append(register_constraint(n))
  for j in range(4):
   t.append(f'   __m256 xx{j}=_mm256_set1_ps(x[(size_t)k*XS+{j}]);')
   for g in range(n):t.append(f'   a{j}_{g}=_mm256_fmadd_ps(q{g},xx{j},a{j}_{g});')
  t.append('  }')
  t.append(f'  alignas(32) float temporary[4][{n*8}];')
  for j in range(4):
   for g in range(n):t.append(f'  _mm256_store_ps(temporary[{j}]+{g*8},a{j}_{g});')
  t.append(f'  for(int m=0;m<{n*8};++m)for(int j=0;j<4;++j)y[(size_t)m*YS+j]=temporary[j][m];')
  t.append(' }')
 t.append('}');return '\n'.join(t)+'\n'
if __name__=='__main__':(Path(__file__).parent/'tail_tiles.h').write_text(source())
