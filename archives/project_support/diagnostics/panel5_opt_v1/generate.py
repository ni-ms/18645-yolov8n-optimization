#!/usr/bin/env python3
"""Generate this experiment's explicit register tiles; never edits original sources."""
from pathlib import Path


def source():
    text = ['// Generated ONLY for panel5_opt_v1.\n#pragma once\n#include <immintrin.h>\n']
    for m in range(1, 6):
        for vectors in [1, 2]:
            text.append(f'static __attribute__((always_inline)) inline void tile_{m}_{vectors}(const float*x,const float*w,const float*b,float*y,int C,int S,int kb,int ke,bool first) {{')
            for i in range(m):
                for v in range(vectors):
                    text.append(f' __m256 a{i}_{v}=first?_mm256_set1_ps(b[{i}]):_mm256_loadu_ps(y+(size_t){i}*S+{v*8});')
            text.append(' for(int k=kb;k<ke;++k){')
            for v in range(vectors):
                text.append(f'  __m256 x{v}=_mm256_loadu_ps(x+(size_t)k*S+{v*8});')
            for i in range(m):
                text.append(f'  __m256 w{i}=_mm256_set1_ps(w[(size_t){i}*C+k]);')
                for v in range(vectors):
                    text.append(f'  a{i}_{v}=_mm256_fmadd_ps(x{v},w{i},a{i}_{v});')
            text.append(' }')
            for i in range(m):
                for v in range(vectors):
                    text.append(f' _mm256_storeu_ps(y+(size_t){i}*S+{v*8},a{i}_{v});')
            text.append('}')
        text.append(f'static __attribute__((always_inline)) inline void masked_{m}(const float*x,const float*w,const float*b,float*y,int C,int S,int kb,int ke,bool first,int valid) {{')
        text.append(' __m256i mask=_mm256_cmpgt_epi32(_mm256_set1_epi32(valid),_mm256_setr_epi32(0,1,2,3,4,5,6,7));')
        for i in range(m):
            text.append(f' __m256 a{i}=first?_mm256_set1_ps(b[{i}]):_mm256_maskload_ps(y+(size_t){i}*S,mask);')
        text.append(' for(int k=kb;k<ke;++k){ __m256 xx=_mm256_maskload_ps(x+(size_t)k*S,mask);')
        for i in range(m):
            text.append(f'  a{i}=_mm256_fmadd_ps(xx,_mm256_set1_ps(w[(size_t){i}*C+k]),a{i});')
        text.append(' }')
        for i in range(m): text.append(f' _mm256_maskstore_ps(y+(size_t){i}*S,mask,a{i});')
        text.append('}')
    return '\n'.join(text) + '\n'


if __name__ == '__main__':
    (Path(__file__).resolve().parent / 'tiles.h').write_text(source())
