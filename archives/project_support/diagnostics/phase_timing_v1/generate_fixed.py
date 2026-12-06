"""Generate ordered fixed-stride intrinsic source only; never generate assembly."""
from pathlib import Path
import os


def source():
    assert os.uname().sysname=='Linux' and os.uname().nodename.split('.')[0]=='ece006','ECE only'
    lines=['#pragma once', '#include <immintrin.h>', '#include <cstddef>',
      'template<int M,bool Packed,int U,int C,int XS,int YS,bool PF,bool First,bool Stream=false>',
      'static __attribute__((always_inline)) inline void fixed_tile(const float* __restrict__ x,const float*w,const float*b,float* __restrict__ y,int kb,int ke){',
      ' static_assert(C%U==0,"fixed shapes are unroll divisible");']
    for m in [5,6]:
        lines.append(f' if constexpr(M=={m}){{')
        for i in range(m):
            for j in range(2):
                lines.append(f'  __m256 a{i}_{j}=First?_mm256_set1_ps(b[{i}]):_mm256_loadu_ps(y+{i}*YS+{j*8});')
        lines.append('  for(int k=kb;k<ke;k+=U){')
        lines.append('   if constexpr(PF)if(k+16<ke)__builtin_prefetch(w+(size_t)(k+16)*M,0,3);')
        for u in range(8):
            lines.append(f'   if constexpr(U>{u}){{')
            for j in range(2):
                lines.append(f'    __m256 x{j}=_mm256_loadu_ps(x+(size_t)(k+{u})*XS+{j*8});')
            for i in range(m):
                lines.append(f'    __m256 q=_mm256_set1_ps(Packed?w[(size_t)(k+{u})*M+{i}]:w[{i}*C+k+{u}]);' if i==0 else f'    q=_mm256_set1_ps(Packed?w[(size_t)(k+{u})*M+{i}]:w[{i}*C+k+{u}]);')
                for j in range(2):lines.append(f'    a{i}_{j}=_mm256_fmadd_ps(x{j},q,a{i}_{j});')
            lines.append('   }')
        lines.append('  }')
        for i in range(m):
            for j in range(2):lines.append(f'  if constexpr(Stream)_mm256_stream_ps(y+{i}*YS+{j*8},a{i}_{j});else _mm256_storeu_ps(y+{i}*YS+{j*8},a{i}_{j});')
        lines.append(' }')
    lines.append('}')
    return '\n'.join(lines)+'\n'

if __name__=='__main__':(Path(__file__).parent/'fixed_tiles.h').write_text(source())
