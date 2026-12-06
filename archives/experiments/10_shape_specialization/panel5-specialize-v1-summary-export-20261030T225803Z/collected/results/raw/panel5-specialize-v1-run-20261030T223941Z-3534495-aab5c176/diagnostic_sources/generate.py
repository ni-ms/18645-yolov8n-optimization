#!/usr/bin/env python3
"""Generate this experiment's explicit register tiles; never edits original sources."""
from pathlib import Path


def course_source():
    """Pointer streams and explicit unrolling, preserving each FMA chain."""
    t = ['template<int U,bool Packed> static __attribute__((always_inline)) inline void course_tile5(const float*x,const float*w,const float*b,float*y,int C,int S,int kb,int ke,bool first){',
         ' static_assert(U==1||U==2||U==4,"supported unroll");']
    for m in range(5):
        for v in range(2):
            t.append(f' __m256 a{m}_{v}=first?_mm256_set1_ps(b[{m}]):_mm256_loadu_ps(y+(size_t){m}*S+{8*v});')
    for packed in [True, False]:
        t.append(' if constexpr(Packed){' if packed else ' }else{')
        t.append('  const float*xp=x+(size_t)kb*S;')
        if packed:
            t.append('  const float*pw=w+(size_t)kb*5;')
        else:
            for m in range(5): t.append(f'  const float*w{m}=w+(size_t){m}*C+kb;')
        t.append('  int k=kb;')

        def step(j):
            lines = ['   {']
            for v in range(2):
                lines.append(f'    __m256 x{v}=_mm256_loadu_ps(xp+(size_t){j}*S+{8*v});')
            for m in range(5):
                weight = f'pw[{5*j+m}]' if packed else f'w{m}[{j}]'
                lines.append(f'    __m256 q{m}=_mm256_set1_ps({weight});')
                for v in range(2): lines.append(f'    a{m}_{v}=_mm256_fmadd_ps(x{v},q{m},a{m}_{v});')
            lines.append('   }')
            return lines

        def advance(amount):
            lines = [f'   xp+=(size_t){amount}*S;']
            if packed: lines.append(f'   pw+=(size_t)5*{amount};')
            else:
                for m in range(5): lines.append(f'   w{m}+={amount};')
            return lines

        # Leave 1..U steps for cleanup. Thus xp never advances beyond the
        # valid last-channel tile, even when the tile starts at spatial s>0.
        t.append('  for(;k<ke-U;k+=U){')
        for j in range(4):
            t.append(f'   if constexpr(U>{j}){{')
            t.extend(step(j));t.append('   }')
        t.extend(advance('U'));t.append('  }')
        t.append('  for(;k<ke;++k){');t.extend(step(0))
        t.append('   if(k+1<ke){');t.extend(advance(1));t.append('   }')
        t.append('  }')
    t.append(' }')
    for m in range(5):
        for v in range(2): t.append(f' _mm256_storeu_ps(y+(size_t){m}*S+{8*v},a{m}_{v});')
    t.append('}')
    return '\n'.join(t)


def source():
    text = ['// Generated ONLY for panel5_specialize_v1.\n#pragma once\n#include <immintrin.h>\n']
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
    text.append(course_source())
    return '\n'.join(text) + '\n'


if __name__ == '__main__':
    (Path(__file__).resolve().parent / 'tiles.h').write_text(source())
