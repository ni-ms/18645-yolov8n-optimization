"""One weight/input-balanced four-role M6/U4 pipeline; ECE source generation only."""
from pathlib import Path
import os
def source():
 assert os.uname().nodename.split('.')[0]=='ece006' and os.uname().sysname=='Linux','ECE only'
 a=[f'a{i}_{j}' for i in range(6) for j in range(2)]
 lines=['#pragma once','#include <immintrin.h>','#include <cstddef>',
 'template<bool Stream> static __attribute__((always_inline)) inline void pipeline_tile(const float* __restrict__ x,const float* w,const float* b,float* __restrict__ y){']
 for i in range(6):
  for j in range(2):lines.append(f' __m256 a{i}_{j}=_mm256_set1_ps(b[{i}]);')
 lines+=[' register __m256 t0 asm("ymm12")=_mm256_loadu_ps(x);',
 ' register __m256 t1 asm("ymm13")=_mm256_loadu_ps(x+8);',
 ' register __m256 t2 asm("ymm14")=_mm256_set1_ps(w[0]);',
 ' register __m256 t3 asm("ymm15");']
 def group(ops,role,carry=[]):
  L,H,Q,F=role
  used=list(dict.fromkeys(('t'+str({'L':L,'H':H,'Q':Q,'F':F}[r])) for i,j,r in ops for r in ['L' if j==0 else 'H',r]))
  out=a+carry
  ins=[v for v in used if v not in out]
  body=[]
  for i,j,r in ops:
   xx='t'+str(L if j==0 else H);qq='t'+str({'Q':Q,'F':F}[r]);aa=f'a{i}_{j}'
   body.append('vfmadd231ps {%['+xx+'], %['+qq+'], %['+aa+']|%['+aa+'], %['+qq+'], %['+xx+']}')
  lines.append(' asm volatile("'+r'\n\t'.join(body)+'" : '+', '.join('['+v+'] "+&x"('+v+')' for v in out)+' : '+', '.join('['+v+'] "x"('+v+')' for v in ins)+' : "memory");')
 def stage(k,role,future):
  L,H,Q,F=role
  lines.append(f' t{F}=_mm256_set1_ps(w[({k})*6+1]);')
  group([(0,0,'Q'),(1,0,'F'),(0,1,'Q'),(1,1,'F')],role)
  lines.append(f' t{Q}=_mm256_set1_ps(w[({k})*6+2]);')
  lines.append(f' t{F}=_mm256_set1_ps(w[({k})*6+3]);')
  group([(2,0,'Q'),(2,1,'Q')],role,['t'+str(F)])
  lines.append(f' t{Q}=_mm256_set1_ps(w[({k})*6+4]);')
  group([(3,0,'F'),(3,1,'F')],role,['t'+str(Q)])
  lines.append(f' t{F}=_mm256_set1_ps(w[({k})*6+5]);')
  group([(4,0,'Q'),(4,1,'Q')],role,['t'+str(F)])
  if future:lines.append(f' t{Q}=_mm256_loadu_ps(x+(({k})+1)*16);')
  group([(5,0,'F')],role,['t'+str(Q)] if future else [])
  if future:lines.append(f' t{L}=_mm256_set1_ps(w[(({k})+1)*6]);')
  group([(5,1,'F')],role,['t'+str(Q),'t'+str(L)] if future else [])
  if future:lines.append(f' t{F}=_mm256_loadu_ps(x+(({k})+1)*16+8);')
  return Q,F,L,H
 role=(0,1,2,3)
 lines.append(' for(int k=0;k<252;k+=4){')
 for r in range(4):role=stage('k+'+str(r),role,True)
 assert role==(0,1,2,3)
 lines.append(' }')
 for r in range(4):role=stage(str(252+r),role,r<3)
 for i in range(6):
  for j in range(2):lines.append(f' if constexpr(Stream)_mm256_stream_ps(y+{i}*400+{j*8},a{i}_{j});else _mm256_storeu_ps(y+{i}*400+{j*8},a{i}_{j});')
 lines.append('}')
 return '\n'.join(lines)+'\n'
if __name__=='__main__':(Path(__file__).parent/'pipeline_tiles.h').write_text(source())
