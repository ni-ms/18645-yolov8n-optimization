"""ECE-only fused first-use source generation; never run on Mac."""
from pathlib import Path
import os
def source():
 assert os.uname().sysname=="Linux" and os.uname().nodename.split(".")[0]=="ece006","ECE only"
 a=['#pragma once','#include <immintrin.h>','template<bool Stream> static __attribute__((noinline)) void fused_pack_first_tile(const float* __restrict__ x,const float* __restrict__ w,const float* __restrict__ b,float* __restrict__ packed,float* __restrict__ y){']
 for m in range(6):
  for v in range(2):a.append(f' __m256 a{m}{v}=_mm256_set1_ps(b[{m}]);')
 a.append(' for(int k=0;k<256;k+=4){')
 operands=','.join(f'"+x"(a{m}{v})' for m in range(6) for v in range(2))
 for r in range(4):
  a.extend(['  {',f'   __m256 lo=_mm256_loadu_ps(x+(k+{r})*400);',f'   __m256 hi=_mm256_loadu_ps(x+(k+{r})*400+8);',f'   _mm256_store_ps(packed+(k+{r})*16,lo);',f'   _mm256_store_ps(packed+(k+{r})*16+8,hi);'])
  for m in range(6):
   a.extend(['   {',f'    const __m256 z=_mm256_broadcast_ss(w+(k+{r})*6+{m});',f'    a{m}0=_mm256_fmadd_ps(lo,z,a{m}0);',f'    a{m}1=_mm256_fmadd_ps(hi,z,a{m}1);','   }'])
  a.extend(['   asm volatile("" : '+operands+' : : "memory");','  }'])
 a.append(' }')
 for m in range(6):
  for v in range(2):a.append(f' if constexpr(Stream)_mm256_stream_ps(y+{m}*400+{v*8},a{m}{v});else _mm256_storeu_ps(y+{m}*400+{v*8},a{m}{v});')
 a.append('}')
 return "\n".join(a)+"\n"
if __name__=="__main__":Path(__file__).with_name("fused_pack16.h").write_text(source())
