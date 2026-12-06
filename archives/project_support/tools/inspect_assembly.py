#!/usr/bin/env python3
"""Compare emitted loops to generated expectations. Not a memory-safety proof."""
import argparse,re,csv
from common import *
def main():
 p=argparse.ArgumentParser();p.add_argument('assembly');p.add_argument('--out',default='evidence/assembly_v2.json');a=p.parse_args()
 asm=Path(a.assembly).read_text();meta={d['function']:d for d in VARIANTS if d['kind']=='direct'}
 meta.update({f'packed_{P}':{'kind':'packed','P':P,'accumulators':P,'fused':True} for P in [4,12]})
 rows=[]
 for name,d in meta.items():
  match=re.search(r'^_?'+name+r':.*?\.cfi_endproc',asm,re.M|re.S)
  if not match:raise ValueError('Missing emitted function '+name)
  lines=match.group().splitlines();candidates=[]
  for i,line in enumerate(lines):
   lab=re.match(r'([.A-Za-z_][\w.]*):',line)
   if not lab:continue
   for j in range(i+1,len(lines)):
    if re.search(r'\bj\w*\s+'+re.escape(lab[1])+r'\b',lines[j]):
     ins=[x.strip().split('#')[0].strip() for x in lines[i+1:j+1] if x.startswith('\t') and not x.lstrip().startswith('.')]
     candidates.append((sum(bool(re.match(r'v(?:fmadd\d+ps|mulps|addps)\b',x)) for x in ins),lab[1],ins));break
  if not candidates:raise ValueError('No reduction loop '+name)
  # GCC can jump backward from the null-bias block to setup. That lexical
  # interval contains the reduction, stores and ret but is not the steady loop.
  # Prefer the shortest interval with the maximum arithmetic count.
  _,label,ins=max(candidates,key=lambda x:(x[0],-len(x[2])));ops=[x.split()[0] for x in ins if x]
  fma=sum(bool(re.match(r'vfmadd\d+ps',x)) for x in ops);mul=ops.count('vmulps');add=ops.count('vaddps');A=d['accumulators']
  semantic= (fma>=A and fma%A==0 and not mul and not add) if d['fused'] else (fma==0 and mul>=A and mul%A==0 and mul==add)
  calls=[x for x in ins if re.match(r'call\w*\b',x)]
  assert semantic and not calls,(name,'emitted arithmetic differs from expected',fma,mul,add,calls)
  regs=sorted(set(re.findall(r'\bymm\d+', '\n'.join(ins))),key=lambda x:int(x[3:]));assert all(int(x[3:])<16 for x in regs)
  frame_pointer=bool(re.search(r'\bmov\s+rbp,\s*rsp\b',match.group()))
  stack_bases=r'(?:rsp|rbp)' if frame_pointer else r'rsp'
  stack=[x for x in ins if re.search(r'\b[xy]mm\d+\b',x) and re.search(r'\['+stack_bases+r'\b',x)]
  row={'function':name,'M':d.get('M'),'N':d.get('N'),'expected_accumulators':A,'modeled_live_YMM':d.get('minimum_live_YMM',A+2),'pressure_control':d.get('pressure_control',False),'actual_YMM_count':len(regs),'YMM_registers':regs,'fma_instructions':fma,'mul_instructions':mul,'add_instructions':add,'reduction_unroll':(fma if d['fused'] else mul)//A,'arithmetic_expectation_passed':semantic,'calls_in_loop':calls,'vector_stack_accesses_in_loop':stack,'loop_label':label,'steady_state_instructions':ins,'instruction_count':len(ins),'frame_pointer_established':frame_pointer,'memory_safety_proven_by_assembly':False}
  rows.append(row)
 out=ROOT/a.out;save(out,{'assembly':str(Path(a.assembly)),'assembly_sha256':sha(a.assembly),'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in (ROOT/'src').glob('*') if p.is_file()},'target_execution':False,'all_arithmetic_expectations_passed':True,'records':rows})
 with out.with_suffix('.csv').open('w',newline='') as f:
  cols=['function','M','N','expected_accumulators','modeled_live_YMM','actual_YMM_count','reduction_unroll','fma_instructions','mul_instructions','add_instructions','instruction_count','pressure_control','vector_stack_accesses_in_loop'];w=csv.DictWriter(f,fieldnames=cols,extrasaction='ignore');w.writeheader();w.writerows(rows)
 print('Audited',len(rows),'functions; arithmetic/call checks passed; vector-stack accesses:',[(r['function'],len(r['vector_stack_accesses_in_loop'])) for r in rows if r['vector_stack_accesses_in_loop']])
if __name__=='__main__':main()
