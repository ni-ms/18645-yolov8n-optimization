"""ECE-only source generator: same bounded prefetches, explicit spatial chunks."""
from pathlib import Path
import os
def chunk(s,prefetch):
 a=[]
 if prefetch:
  for r in range(4):a.append(f'   __builtin_prefetch(src+(k+Ahead+{r})*400+{s},0,3);')
 for r in range(4):
  for v in range(2):a.append(f'   __m256 x{r}_{v}=_mm256_loadu_ps(src+(k+{r})*400+{s}+{v*8});')
 operands=','.join('"+x"(x%d_%d)'%(r,v) for r in range(4) for v in range(2));a.append('   asm volatile("" : '+operands+');')
 for r in range(4):
  for v in range(2):a.append(f'   _mm256_store_ps(dst+(k+{r})*80+{s}+{v*8},x{r}_{v});')
 return a
def source():
 assert os.uname().sysname=='Linux' and os.uname().nodename.split('.')[0]=='ece006','ECEonly'
 a=['#pragma once','#include <immintrin.h>','template<int Width,int Ahead=0,bool Flat=false> static __attribute__((noinline)) void pack_four_rows(const float* __restrict__ src,float* __restrict__ dst){',' static_assert((Width==16||Width==64)&&(Ahead==0||Ahead==16),"predeclared geometry");',' for(int k=0;k<256;k+=4){','  if constexpr(Flat){','   if constexpr(Ahead>0){if(k+Ahead<256){']
 for s in range(0,64,16):a+=[f'   if constexpr(Width>{s}){{']+chunk(str(s),True)+['   }']
 a+=['   }else{']
 for s in range(0,64,16):a+=[f'   if constexpr(Width>{s}){{']+chunk(str(s),False)+['   }']
 a+=['   }}else{']
 for s in range(0,64,16):a+=[f'   if constexpr(Width>{s}){{']+chunk(str(s),False)+['   }']
 a+=['   }','  }else{','   for(int s=0;s<Width;s+=16){','    if constexpr(Ahead>0)if(k+Ahead<256){']
 for r in range(4):a.append(f'     __builtin_prefetch(src+(k+Ahead+{r})*400+s,0,3);')
 a+=['    }']+chunk('s',False)+['   }','  }',' }','}'];return '\n'.join(a)+'\n'
if __name__=='__main__':(Path(__file__).parent/'pack_tiles.h').write_text(source())
