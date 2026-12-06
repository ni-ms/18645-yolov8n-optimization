"""ECE-only pipeline dataflow and MCA summaries. Never export instructions."""
from pathlib import Path
import os,re,json,hashlib,collections,sys,importlib.util
assert os.uname().nodename.split('.')[0]=='ece006'
spec=importlib.util.spec_from_file_location('mca', str(Path(__file__).parent/'inspect_mca.py'))
mca=importlib.util.module_from_spec(spec);spec.loader.exec_module(mca)
def audit(path,fun):
 name,body=mca.loops(path,lambda n:n==fun)
 n=len(body); tags={}; records=[]
 for it in range(4):
  for j,(_,op,args) in enumerate(body):
   pos=it*n+j
   operands=[s.strip() for s in args.split(',')]
   dst=operands[0] if operands else ''
   if op in ['vmovaps','vmovups'] and dst.startswith('ymm'):
    if '[' in operands[1]:
     r=dict(kind='input',iteration=it,load_position=pos,uses=[]);records.append(r);tags[dst]=r
    else: tags[dst]=tags.get(operands[1])
   elif op=='vbroadcastss':
    r=dict(kind='weight',iteration=it,load_position=pos,uses=[]);records.append(r);tags[dst]=r
   elif op.startswith('vfmadd'):
    for reg in dict.fromkeys(operands):
     r=tags.get(reg)
     if r is not None:r['uses'].append(pos)
    tags[dst]=None
 def summarize(kind,expected):
  rows=[r for r in records if r['iteration']==1 and r['kind']==kind]
  assert len(rows)==expected
  dist=[r['uses'][0]-r['load_position'] for r in rows]
  return dict(loads_per_U4=len(rows),direct_FMA_uses=[len(r['uses']) for r in rows],
   first_use_instruction_distance=dist,load_crosses_backedge=sum(r['uses'][0]//n>r['load_position']//n for r in rows),
   all_uses_complete=all(len(r['uses'])==(6 if kind=='input' else 2) for r in rows))
 return dict(input=summarize('input',8),weight=summarize('weight',24),
  limitations='Register dataflow over repeated native loop; instruction distances are not cycles or exclusive time.')
def main(folder):
 baseline=Path('results/raw/pipeline-weight-lookahead-v1-run-20261031T210055Z-4119169-603536b1/build/candidate.disassembly.txt')
 candidate=folder/'candidate.disassembly.txt'
 out=dict(ECE_only=True,baseline=audit(baseline,'p5_unroll_1'),candidate=audit(candidate,'p5_unroll_1'),same_context_control=audit(candidate,'p5_unroll_0'))
 native=json.loads((folder/'native_loop_summary.json').read_text())['loops']
 main=[x for x in native if x['function'] in ['p5_unroll_0','p5_unroll_1'] and x['vector_FMA']==48]
 assert len(main)==4 and all(x['instructions']==84 and x['YMM_registers']==16 and not x['vector_stack_references'] and not x['memory_operand_FMAs'] and not x['calls'] for x in main)
 out['MCA']={}
 for label,path,fun in [('baseline',baseline,'p5_unroll_1'),('candidate',candidate,'p5_unroll_1')]:
  out['MCA'][label]=mca.analyze_loop(path,lambda n:n==fun,folder,label)
 out['passed']=all(v['input']['all_uses_complete'] and v['weight']['all_uses_complete'] for v in [out['baseline'],out['candidate']]) and out['candidate']['input']['load_crosses_backedge']>=2
 (folder/'feasibility.json').write_text(json.dumps(out,indent=2)+'\n')
 print(json.dumps(out))
 assert out['passed']
if __name__=='__main__':main(Path(sys.argv[1]))
