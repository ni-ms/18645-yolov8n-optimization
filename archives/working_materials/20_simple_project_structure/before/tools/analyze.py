#!/usr/bin/env python3
import argparse,csv,json,math,statistics
from collections import defaultdict
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from common import *
(ROOT/'report/generated/figures').mkdir(parents=True,exist_ok=True)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':150,'savefig.bbox':'tight'})
def table(path,rows):
 if not rows:return
 with open(path,'w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def static():
 work=[]
 for c in representatives():
  C=c['input_shape'][1];S=int(np.prod(c['input_shape'][2:]));O=c['weight_shape'][0];Op=(O+7)//8*8
  work.append({'case_id':c['case_id'],'shape_id':c['shape_id'],'C':C,'S':S,'O':O,'useful_flops':2*O*C*S,'active_direct_bytes':4*(C*S+O*C+O*S+O),'packed_extra_bytes':4*(S*C+S*Op+Op*C+Op),'panel64_input_bytes':4*64*C,'panel256_input_bytes':4*256*C,'tail_spatial_16':S%16,'tail_channels_5':O%5})
 table(ROOT/'results/processed/workloads.csv',work)
 model=[d for d in VARIANTS if d['kind']=='direct' and d['fused'] and not d.get('panel')]
 table(ROOT/'results/processed/tile_model.csv',[{k:d.get(k) for k in ['id','name','M','V','N','outputs','accumulators','minimum_live_YMM','optimistic_cycles_per_k','optimistic_flops_per_core_cycle','pressure_control']} for d in model])
 return work

def target(path,work):
 reps=sorted(path.glob('repeat-*'));reps=[p for p in reps if p.is_dir()]
 assert len(reps)==3,'Three independent repeats required'
 samples=[];expected={c['case_id'] for c in representatives()}
 fingerprints=[]
 for ri,p in enumerate(reps):
  done=json.loads((p/'complete.json').read_text());assert done=={'complete':True,'cases':35,'variants':44,'batches':7}
  env=json.loads((p/'environment.json').read_text());assert env['protocol']=={'batches':7,'minimum_batch_seconds':.02,'warmup_calls':5,'independent_processes_planned':3}
  fingerprints.append((env['lib_sha256'],json.dumps(env['source_hashes'],sort_keys=True),json.dumps(env['baseline_loaded_libraries'],sort_keys=True),json.dumps(env['affinity'])))
  rows=[json.loads(x) for x in (p/'samples.jsonl').read_text().splitlines()];assert {r['case_id'] for r in rows}==expected
  variants=set(NAMES)|{'opencv_4.12','packed_4x8_prepared','packed_12x8_prepared','input_pack_only','output_unpack_only'}
  keys={(r['case_id'],r['variant'],r['batch']) for r in rows}
  assert len(keys)==len(rows)==35*44*7 and keys=={(c,v,b) for c in expected for v in variants for b in range(7)},'Incomplete or duplicate timing cells'
  for r in rows:r['repeat']=ri;samples.append(r)
 assert len(set(fingerprints))==1,'Candidate, sources, baseline libraries or affinity changed between repeats'
 grouped=defaultdict(list)
 for r in samples:grouped[r['case_id'],r['variant'],r['repeat']].append(r['ns_per_call'])
 assert all(len(v)==7 for v in grouped.values()),'Seven raw batch means per cell required'
 med={k:statistics.median(v) for k,v in grouped.items()};summ=[]
 first={(r['case_id'],r['variant']):r for r in samples}
 for (cid,name),r in first.items():
  times=[med[cid,name,i] for i in range(3)];t=statistics.median(times);g=r['useful_flops']/t
  summ.append({'case_id':cid,'shape_id':r['shape_id'],'C':r['C'],'S':r['S'],'O':r['O'],'variant':name,'boundary':r['boundary'],'median_ns':t,'min_process_median_ns':min(times),'max_process_median_ns':max(times),'relative_process_range':(max(times)-min(times))/t,'useful_GFLOPs':g,'pct_nominal_76_8':g/76.8*100,'pct_turbo_envelope_108_8':g/108.8*100,'useful_flops_per_user_core_cycle':statistics.median([r['useful_flops_per_user_core_cycle'] for r in samples if r['case_id']==cid and r['variant']==name and r['useful_flops_per_user_core_cycle'] is not None]) if any(r['useful_flops_per_user_core_cycle'] is not None for r in samples if r['case_id']==cid and r['variant']==name) else None})
 for row in summ:row['pct_arithmetic_peak_user_cycles']=row['useful_flops_per_user_core_cycle']/32*100 if row['useful_flops_per_user_core_cycle'] is not None else None
 table(ROOT/'results/processed/performance.csv',summ)
 # Conservative indistinguishability set by shape. No inferential statistics claim.
 decisions=[]
 for cid in sorted(expected):
  opts=sorted([r for r in summ if r['case_id']==cid and r['variant'] in NAMES[1:]],key=lambda r:r['median_ns']);best=opts[0];ties=[]
  for r in opts:
   gap=r['median_ns']/best['median_ns']-1;noise=max(.02,best['relative_process_range'],r['relative_process_range'])
   if gap<=noise:ties.append(r['variant'])
  decisions.append({'case_id':cid,'fastest_observed':best['variant'],'tie_set':ties,'rule':'gap <= max(2%, both independent-process relative ranges)','optimality':'only within declared alternatives'})
 save(ROOT/'results/processed/selection.json',{'decisions':decisions,'target_source_identity':fingerprints[0],'global_winner':None,'note':'Select per-shape or justify a fixed policy using this evidence. No unmeasured optimum.'})
 order=[c['case_id'] for c in representatives()];display=['opencv_4.12','plain_cpp','direct_5x16','direct_4x24','packed_12x8']
 fig,axs=plt.subplots(2,1,figsize=(10.2,5.7),sharex=True)
 for name in display:
  rs={r['case_id']:r for r in summ if r['variant']==name};yy=np.array([rs[c]['useful_GFLOPs'] for c in order]);tt=np.array([rs[c]['median_ns']/1000 for c in order]);axs[0].plot(yy,'.-',label=name);axs[1].plot(tt,'.-',label=name)
 axs[0].axhline(76.8,ls='--',color='grey',label='nominal arithmetic ref at 2.4 GHz');axs[0].axhline(108.8,ls=':',color='black',label='maximum turbo arithmetic envelope');axs[0].set_ylabel('Useful GFLOP/s');axs[0].legend(ncol=3,fontsize=7);axs[1].set_ylabel('Elapsed microseconds');axs[1].set_yscale('log');axs[1].set_xticks(range(len(order)),[c.replace('s','').replace('-i001','') for c in order],rotation=90,fontsize=7);axs[1].set_xlabel('Captured shape identifiers (workloads.csv gives C,S,O)');fig.tight_layout();fig.savefig(ROOT/'report/generated/figures/performance.png');plt.close(fig)
 # Additional question-specific plots retain all variants in processed CSV.
 fig,ax=plt.subplots(figsize=(10.2,3))
 for name in ['direct_2x16','direct_4x16','direct_5x16','direct_6x16','direct_4x24','direct_5x16_panel64','direct_5x16_panel256','packed_4x8','packed_12x8','packed_12x8_prepared']:
  rs={r['case_id']:r for r in summ if r['variant']==name};ax.plot([rs[c]['useful_GFLOPs'] for c in order],'.-',label=name)
 ax.set_ylabel('Useful GFLOP/s');ax.set_xlabel('Shape index in workloads.csv');ax.legend(ncol=4,fontsize=7);fig.tight_layout();fig.savefig(ROOT/'report/generated/figures/alternatives.png');plt.close(fig)
 print('Processed',len(samples),'fresh timing batches')

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--target',type=Path);a=ap.parse_args();w=static()
 if a.target:target(a.target,w)
 else:save(ROOT/'results/processed/measurement_status.json',{'target_measurements':'_____ <to do>','target_performance_plots':'not generated without measurements','implementation_selection':'open'})
if __name__=='__main__':main()
