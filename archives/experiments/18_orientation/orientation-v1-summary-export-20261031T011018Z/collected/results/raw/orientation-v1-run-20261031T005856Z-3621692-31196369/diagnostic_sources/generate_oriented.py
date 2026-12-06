"""ECE-only source generator with empty vector register constraints."""
from pathlib import Path
import os

def source():
    assert os.uname().sysname=='Linux' and os.uname().nodename.split('.')[0]=='ece006','ECE only'
    t=['#pragma once','#include <immintrin.h>','#include <cstddef>',
       'template<int N,int V,int U,int C,int K,int XS,int YS,bool Force,bool First>',
       'static __attribute__((always_inline)) inline void oriented_tile(const float* __restrict__ x,const float*w,const float*b,float* __restrict__ y){',
       ' static_assert(K%U==0,"ordered unroll divisible");']
    for n,v in [(2,6),(2,4),(3,4)]:
        t.append(f' if constexpr(N=={n}&&V=={v}){{')
        t.append(f'  alignas(32) float temporary[{v}][{n*8}];')
        t.append(f'  if constexpr(!First)for(int m=0;m<{n*8};++m)for(int j=0;j<{v};++j)temporary[j][m]=y[(size_t)m*YS+j];')
        for j in range(v):
            for g in range(n):t.append(f'  __m256 a{j}_{g}=First?_mm256_loadu_ps(b+{g*8}):_mm256_load_ps(temporary[{j}]+{g*8});')
        t.append('  for(int k=0;k<K;k+=U){')
        for u in range(2):
            t.append(f'   if constexpr(U>{u}){{')
            for g in range(n):t.append(f'    __m256 q{g}=_mm256_loadu_ps(w+((size_t){g}*C+k+{u})*8);')
            t.append('    if constexpr(Force){__asm__ __volatile__("" : '+','.join('"+x"(q%d)'%g for g in range(n))+');}')
            for j in range(v):
                t.append(f'    __m256 xx{j}=_mm256_set1_ps(x[(size_t)(k+{u})*XS+{j}]);')
                for g in range(n):t.append(f'    a{j}_{g}=_mm256_fmadd_ps(q{g},xx{j},a{j}_{g});')
            t.append('   }')
        t.append('  }')
        for j in range(v):
            for g in range(n):t.append(f'  _mm256_store_ps(temporary[{j}]+{g*8},a{j}_{g});')
        t.append(f'  for(int m=0;m<{n*8};++m)for(int j=0;j<{v};++j)y[(size_t)m*YS+j]=temporary[j][m];')
        t.append(' }')
    t.append('}')
    return '\n'.join(t)+'\n'

if __name__=='__main__':
    (Path(__file__).parent/'oriented_tiles.h').write_text(source())
