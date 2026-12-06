"""Generate ordered intrinsic source, never target code or assembly on Mac."""
from pathlib import Path

def source():
    t=['#pragma once','#include <immintrin.h>','#include <cstddef>',
       'template<int M,int V,int U,int C,int XS,int YS,bool First>',
       'static __attribute__((always_inline)) inline void tile_fixed(const float* __restrict__ x,const float*w,const float*b,float* __restrict__ y,int kb,int ke){']
    for m,v in [(5,2),(4,3),(10,1)]:
        t.append(f' if constexpr(M=={m}&&V=={v}){{')
        for i in range(m):
            for j in range(v):t.append(f'  __m256 a{i}_{j}=First?_mm256_set1_ps(b[{i}]):_mm256_loadu_ps(y+{i}*YS+{j*8});')
        t.append('  for(int k=kb;k<ke;k+=U){')
        for u in range(4):
            t.append(f'   if constexpr(U>{u}){{')
            for j in range(v):t.append(f'    __m256 x{j}=_mm256_loadu_ps(x+(size_t)(k+{u})*XS+{j*8});')
            for i in range(m):
                t.append(('    __m256 q=' if i==0 else '    q=')+f'_mm256_set1_ps(w[(size_t)(k+{u})*M+{i}]);')
                for j in range(v):t.append(f'    a{i}_{j}=_mm256_fmadd_ps(x{j},q,a{i}_{j});')
            t.append('   }')
        t.append('  }')
        for i in range(m):
            for j in range(v):t.append(f'  _mm256_storeu_ps(y+{i}*YS+{j*8},a{i}_{j});')
        t.append(' }')
    t.append('}')
    return '\n'.join(t)+'\n'
if __name__=='__main__':(Path(__file__).parent/'fixed_tiles.h').write_text(source())
