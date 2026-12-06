"""Verify filtered profile records and summarize numbers without native imports/inspection."""
import argparse,collections,csv,hashlib,json,re,statistics,tarfile
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_text())
def main(folder):
 packages=list(folder.glob('*.tar.gz'));assert len(packages)==1;p=packages[0];assert sha(p)==Path(str(p)+'.sha256').read_text().split()[0]
 out=folder/'collected';assert not out.exists();out.mkdir()
 with tarfile.open(p) as t:
  for m in t.getmembers():
   n=Path(m.name);assert m.isfile() and not n.is_absolute() and '..' not in n.parts and n.suffix in {'.json','.jsonl','.csv','.log','.txt','.py','.cpp','.h'} and not m.name.endswith('.perf.script.txt'),m.name
   dest=out/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(t.extractfile(m).read())
 inv=load(out/'summary_export_inventory.json');assert all(sha(out/n)==h for n,h in inv['returned_files_sha256'].items());assert len(list(q for q in out.rglob('*') if q.is_file()))==len(inv['returned_files_sha256'])+1
 groups=collections.defaultdict(list);coverage=[];guardchecks=[]
 for raw in sorted((out/'results/raw').glob('primary-bottleneck-profile-v*-run-*')):
  complete=load(raw/'complete.json');assert complete['passed'] and not complete['kernel_mutated'] and not complete['performance_target_claim'];assert load(raw/'candidate_validation.json')['checks']==560
  checks=[json.loads(x) for x in (raw/'candidate_validation.jsonl').read_text().splitlines()];assert len(checks)==560 and all(x['passed'] and x['bitwise_original'] for x in checks)
  for n in ['guard.log','sanitizers.log']:
   assert 'PASS: 48848 candidate-library calls across 3053 shapes' in (raw/'build'/n).read_text()
  src=raw/'diagnostic_sources';manifest=load(src/'manifest.json')['files'];local=R/'diagnostics'/('primary_bottleneck_profile_v1' if '-v1-' in raw.name else 'primary_bottleneck_profile_v2');assert all(sha(src/n)==h==sha(local/n) for n,h in manifest.items());assert (src/'manifest.json').read_bytes()==(local/'manifest.json').read_bytes()
  caps=load(raw/'capabilities.json');coverage.append({'run':raw.name,'successful_counter_records':complete['successful_counter_records'],'unsupported_groups_retained':[k for k,x in caps.items() if x['unsupported']]})
  guardchecks.append({'run':raw.name,'guard_calls_each':48848,'guard_shapes_each':3053,'numerical_checks':560,'source_files_verified':len(manifest)+1})
  for f in (raw/'counter_batches').glob('*.csv'):
   values={}
   for row in csv.reader(f.open()):
    if len(row)<5 or row[0].startswith('#'):continue
    count=float(row[0]);assert float(row[4])>=99,(f,row);values[row[2]]=count
   assert values['cycles:u']>0 and values['instructions:u']>0
   meta=load(f.with_suffix('.json'));assert meta['passed'] and meta['calls']==1024
   for event,count in values.items():groups[event].append({'per_cycle':count/values['cycles:u'],'per_call':count/meta['calls'],'source_csv':str(f.relative_to(out))})
 metrics={k:{'samples':len(v),'per_cycle_median':statistics.median(x['per_cycle'] for x in v),'per_cycle_range':[min(x['per_cycle'] for x in v),max(x['per_cycle'] for x in v)],'per_call_median':statistics.median(x['per_call'] for x in v)} for k,v in groups.items()}
 assert all(v['samples']==6 for k,v in metrics.items() if k not in {'cycles:u','instructions:u'})
 recovery=next((out/'results/analysis').glob('primary-bottleneck-profile-v1-review-*'));rr=load(recovery/'recovery_receipt.json');assert rr['passed'];sampling=[]
 for f in sorted(recovery.glob('*.derived.json')):
  d=load(f);assert d['passed'] and d['samples']>1000 and sum(d['phase_sample_counts'].values())==d['samples'] and d['ECE_inspection_only'] and not d['raw_assembly_exported']
  sampling.append({'source':str(f.relative_to(out)),'samples':d['samples'],'phase_sample_percent':{k:100*v/d['samples'] for k,v in d['phase_sample_counts'].items()},'phase_instruction_class_sample_counts':d['phase_instruction_class_sample_counts']})
 assert len(sampling)==4
 result={'passed':True,'state':'verified separate bottleneck diagnostic, not a target performance result','source_export_sha256':sha(p),'returned_file_hashes_verified':len(inv['returned_files_sha256']),'native_archive_checks_on_ECE':inv['native_archive_checks'],'retained_on_ECE_members':len(inv['retained_on_ECE_sha256']),'fresh_native_gates':guardchecks,'counter_coverage':coverage,'metrics':metrics,'sampling':sampling,'frontend_undelivered_slot_fraction_estimate':metrics['idq_uops_not_delivered.core:u']['per_cycle_median']/4,'activation_scope':'Identity; public operation is Conv+bias. SiLU outside measured kernel.','interpretation':'Main reduction dominates sampled cycles; recurring copy is a measurable secondary hot spot. Memory-pending/store-buffer stalls visible, front-end starvation and page-walk duration small. Counts overlap; no additive phase-cost or exact causal instruction-time claim.','next_controlled_test':'Primary-only same M6/U4/packed6-weight computation, packed input versus direct NCHW input. Charge all public-call costs, preserve ordered FMA and exact frozen controls.','native_code_loaded_or_raw_assembly_inspected_on_Mac':False,'limitations':'C++ diagnostic harness/context placements differ from benchmark worker. Counter passes are separate processes/groups. Cycle IP samples skid; PEBS sample proportions are not converted to absolute per-call miss counts. No predicted speedup or90/95 claim.'}
 with (folder/'verification.json').open('x') as f:json.dump(result,f,indent=2);f.write('\n')
 print(json.dumps({'passed':True,'returned_hashes':result['returned_file_hashes_verified'],'counter_batches':sum(x['successful_counter_records'] for x in coverage),'event_metrics':len(metrics),'cycle_sampling':[x for x in sampling if 'cycles-slot' in x['source']],'frontend_starvation_slot_fraction_estimate':result['frontend_undelivered_slot_fraction_estimate']},indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('folder',type=Path);a=p.parse_args();main(a.folder)
