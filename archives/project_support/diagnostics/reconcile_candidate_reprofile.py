"""Summarize independently verified ECE-derived candidate attribution, no raw trace/code."""
from pathlib import Path
import hashlib,json
R=Path(__file__).resolve().parents[1];A=R/'archives/experiments/38_block_major_input_packing/candidate_reprofile'
read=lambda p:json.loads(p.read_text())
def summarize():
 c=read(A/'counters/verification.json');p=read(A/'precise_loads/verification.json');assert c['passed'] and p['passed'];cr=c['runs'][0];pr=p['runs'][0];loss=read(A/'ECE_sampling_loss_audit.json');assert loss['sample_records']==pr['samples'] and loss['lost_record_count']==loss['throttle_record_count']==0
 inv=read(A/'precise_loads/collected/summary_export_inventory.json');assert all(inv['retained_on_ECE_sha256']['results/raw/'+pr['run']+'/'+x['file']]==x['sha256'] for x in loss['files'])
 pairs=[]
 for threshold in [30,128]:
  for repeat in range(1,4):
   for slot in range(2):
    rows=[next(x for x in pr['records'] if (x['ldlat'],x['repeat'],x['slot'],x['variant'])==(threshold,repeat,slot,v)) for v in range(3)];item={'ldlat':threshold,'repeat':repeat,'slot':slot}
    for label,roles in [('original_copy',['input0','input1']),('scratch',['scratch_slot0']),('packed6_weights',['packed6_weights'])]:
     vals=[sum(y['samples_per_call'] for k,y in row['roles'].items() if k in roles) for row in rows]
     for v,n in enumerate(vals):item[f'v{v}_{label}_samples_per_call']=n
     for ref in [0,2]:item[f'{label}_density_reduction_vs_v{ref}']=1-vals[1]/vals[ref] if vals[ref] else None
    pairs.append(item)
 summary={str(t):{k:([min(x[k] for x in pairs if x['ldlat']==t and x[k] is not None),max(x[k] for x in pairs if x['ldlat']==t and x[k] is not None)] if any(x[k] is not None for x in pairs if x['ldlat']==t) else None) for k in pairs[0] if k not in ['ldlat','repeat','slot']} for t in [30,128]}
 out={'state':'exact_advancing_candidate_reprofiled_independently_verified','candidate_sha256':'533ab30d7c4b445e807a8ff0a6a9ed283512cc332b19fc326b574accc8c621c1','candidate_variant':1,'counter_run':cr['run'],'counter_batches':cr['accepted'],'counter_short_retained':cr['short_retained'],'counter_descheduling_retained':cr['descheduling_retained'],'PEBS_run':pr['run'],'PEBS_passes':pr['passes'],'PEBS_samples':pr['samples'],'lost_records':0,'throttled_records':0,'counter_summary':cr['summary'],'PEBS_summary':summary,'PEBS_pairs':pairs,'conclusion':'Named load-pending/L1/L2/RFO events decrease consistently versus matched same-context control; frontend mixed. Supports a delivery-cost improvement in this matched diagnostic. Does not establish exclusive phase time, exact cache residency/set cause, or causal share of measured cycle gain. Whole-call timing is judged separately by unchanged native protocol.','limits':'Groups overlap; SB excludes synchronization drain. One SB counter-group cycle pairing is slower despite full protocol timing gain; retained. PEBS populations depend on threshold/period and are not exact miss rates or CPU-time fractions; latency weights are not exclusive time or predicted savings. Raw assembly/traces stay ECE.','all_profile_records_preserved':True,'causal_cycle_decomposition_established':False}
 (A/'outcome.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({'samples':pr['samples'],'PEBS_summary':summary},indent=2))
if __name__=='__main__':summarize()
