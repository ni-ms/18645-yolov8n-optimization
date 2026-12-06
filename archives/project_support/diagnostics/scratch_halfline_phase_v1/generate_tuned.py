"""Generate separate input/output strides and compile-time bias/partial cases."""
from pathlib import Path


def source():
    t=['#pragma once\n#include <immintrin.h>\n#include <cstddef>',
       'template<int M,int V,bool Packed,bool First> static __attribute__((always_inline)) inline void fresh_tile(const float* __restrict__ x,const float*w,const float*b,float* __restrict__ y,int C,int XS,int YS,int kb,int ke){']
    for m in range(1,7):
        for v in [1,2]:
            t.append(f' if constexpr(M=={m}&&V=={v}){{')
            for i in range(m):
                for j in range(v):
                    t.append(f'  __m256 a{i}_{j}=First?_mm256_set1_ps(b[{i}]):_mm256_loadu_ps(y+(size_t){i}*YS+{j*8});')
            t.append('  for(int k=kb;k<ke;++k){')
            for j in range(v): t.append(f'   __m256 x{j}=_mm256_loadu_ps(x+(size_t)k*XS+{j*8});')
            for i in range(m):
                t.append(f'   __m256 q{i}=_mm256_set1_ps(Packed?w[(size_t)k*5+{i}]:w[(size_t){i}*C+k]);')
                for j in range(v): t.append(f'   a{i}_{j}=_mm256_fmadd_ps(x{j},q{i},a{i}_{j});')
            t.append('  }')
            for i in range(m):
                for j in range(v):t.append(f'  _mm256_storeu_ps(y+(size_t){i}*YS+{j*8},a{i}_{j});')
            t.append(' }')
    t.append('}')
    t.append('template<int M,bool First> static __attribute__((always_inline)) inline void fresh_mask(const float* __restrict__ x,const float*w,const float*b,float* __restrict__ y,int C,int XS,int YS,int kb,int ke,int valid){')
    t.append(' __m256i mask=_mm256_cmpgt_epi32(_mm256_set1_epi32(valid),_mm256_setr_epi32(0,1,2,3,4,5,6,7));')
    for m in range(1,11):
        t.append(f' if constexpr(M=={m}){{')
        for i in range(m): t.append(f'  __m256 a{i}=First?_mm256_set1_ps(b[{i}]):_mm256_maskload_ps(y+(size_t){i}*YS,mask);')
        t.append('  for(int k=kb;k<ke;++k){__m256 xx=_mm256_maskload_ps(x+(size_t)k*XS,mask);')
        for i in range(m): t.append(f'   a{i}=_mm256_fmadd_ps(xx,_mm256_set1_ps(w[(size_t){i}*C+k]),a{i});')
        t.append('  }')
        for i in range(m):t.append(f'  _mm256_maskstore_ps(y+(size_t){i}*YS,mask,a{i});')
        t.append(' }')
    t.append('}')
    return '\n'.join(t)+'\n'


if __name__=='__main__':
    (Path(__file__).parent/'tuned_tiles.h').write_text(source())
