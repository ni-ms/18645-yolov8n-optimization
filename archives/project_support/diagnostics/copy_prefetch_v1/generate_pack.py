"""ECE-only intrinsic/register-constraint source generation, never run on Mac."""
from pathlib import Path
import os
def source():
 assert os.uname().sysname=='Linux' and os.uname().nodename.split('.')[0]=='ece006','ECE only'
 a=['#pragma once','#include <immintrin.h>','template<int Width,int Ahead=0> static __attribute__((noinline)) void pack_four_rows(const float* __restrict__ src,float* __restrict__ dst){',' static_assert(Width==16||Width==64,"valid primary panel widths");',' for(int k=0;k<256;k+=4)for(int s=0;s<Width;s+=16){']
 a.append('  static_assert(Ahead==0||Ahead==16,"predeclared source prefetch");')
 a.append('  if constexpr(Ahead>0)if(k+Ahead<256){')
 for r in range(4):a.append(f'   __builtin_prefetch(src+(k+Ahead+{r})*400+s,0,3);')
 a.append('  }')
 for r in range(4):
  for v in range(2):a.append(f'  __m256 x{r}_{v}=_mm256_loadu_ps(src+(k+{r})*400+s+{v*8});')
 operands=','.join('"+x"(x%d_%d)'%(r,v) for r in range(4) for v in range(2))
 a.append('  asm volatile("" : '+operands+');')
 for r in range(4):
  for v in range(2):a.append(f'  _mm256_store_ps(dst+(k+{r})*80+s+{v*8},x{r}_{v});')
 a+=[' }','}'];return '\n'.join(a)+'\n'
if __name__=='__main__':(Path(__file__).parent/'pack_tiles.h').write_text(source())
