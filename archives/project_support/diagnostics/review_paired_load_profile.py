"""Independent hash/numeric comparison of ECE-derived paired load samples."""
from pathlib import Path
import collections,csv,hashlib,json,re,statistics,tarfile
R=Path(__file__).resolve().parents[1];B=R/'archives/experiments/34_copy_prefetch_followup';folder=B/'winner-load-profile-v4-summary-export-20261031T061227Z';p=next(folder.glob('*.tar.gz'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();read=lambda p:json.loads(p.read_text());assert sha(p)==Path(str(p)+'.sha256').read_text().split()[0];out=folder/'collected';out.mkdir()
with tarfile.open(p) as t:
 for m in t.getmembers():
  assert m.isfile() and not Path(m.name).is_absolute() and '..' not in Path(m.name).parts and not m.name.endswith(('.s','.disassembly.txt','.perf.data','.tar.gz')) and '.perf.script.' not in m.name
  q=out/m.name;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(t.extractfile(m).read())
inv=read(out/'summary_export_inventory.json');assert all(sha(out/n)==h for n,h in inv['returned_files_sha256'].items());assert len(inv['native_attempt_checks'])==1;run=inv['native_attempt_checks'][0]['run'];source=out/'results/raw'/run;complete=read(source/'complete.json');assert complete['passed'] and complete['profile_passes']==24;c=read(source/'diagnostic_sources/config.json');manifest=read(source/'diagnostic_sources/manifest.json');assert all(sha(source/'diagnostic_sources'/n)==h==sha(R/'diagnostics/winner_load_profile_v4'/n) for n,h in manifest['files'].items());assert sha(source/'build/libpanel5_candidate.so')==c['candidate_sha256'];ids=read(source/'build/identity.json');assert all(sha(source/'build'/n)==h for n,h in ids.items())
for n in ['guard.log','sanitizers.log']:assert '24432 candidate-library calls across 3053 shapes' in (source/'build'/n).read_text()
num=read(source/'candidate_validation.json');assert num['passed'] and num['checks']==280 and num['all_bitwise_original'];loss=read(B/'ECE_sampling_loss_audit.json');assert sha(B/'ECE_sampling_loss_audit.json')=='6f01352c3602d91d6d7b52d980eaf7b8e3860c6e28159994bffaa017d4d89acd' and loss['lost_record_count']==loss['throttle_record_count']==0
for x in loss['files']:assert inv['retained_on_ECE_sha256']['results/raw/'+run+'/'+x['file']]==x['sha256']
measurements=[];pids=[];total=0
for repeat in range(1,4):
 sub=source/f'repeat-{repeat}';a=read(sub/'allocations.json');pids.append(a['pid']);assert a['same_context_and_buffers_all_passes'] and a['affinity']==[18] and a['output']['mod64']==0 and all(x['mod64']==0 for x in a['inputs']) and len({x['address'] for x in a['inputs']})==2
 for e in c['events']:
  for variant in c['variants']:
   for slot in range(2):
    stem=f"v{variant['id']}-ldlat{e['ldlat']}-slot{slot}";m=read(sub/(stem+'.json'));d=read(sub/(stem+'.derived.json'));attrs=(sub/(stem+'.events.txt')).read_text();match=re.search(r'config1\s*}\s*:\s*0x([0-9a-f]+)',attrs);assert match and int(match[1],16)==e['ldlat'] and 'precise_ip: 2' in attrs;assert m['passed'] and m['variant']==variant['id'] and m['elapsed_ns']>=c['minimum_record_ns'] and m['perf_returncode'] in [0,-2] and [x['command'] for x in m['control_acks']]==['enable','disable']
    p=sub/(stem+'.derived_samples.csv');assert sha(p)==d['derived_samples_sha256'];rows=list(csv.DictReader(p.open()));assert len(rows)==d['samples'];counts=collections.Counter(x['role'] for x in rows);weights=collections.Counter();joint=collections.Counter();copy=[];kernel=[]
    for x in rows:
     weight=int(x['latency_weight']);weights[x['role']]+=weight;joint[x['role']+' / '+x['phase']+' / '+x['instruction_class']+' / '+x['data_source']]+=1
     if x['phase']!='outside_winner_library':kernel.append(weight)
     if x['role'] in ['input0','input1']:copy.append(weight);assert x['phase']=='input_copy'
    assert dict(counts)==d['role_sample_counts'] and dict(weights)==d['role_latency_weight_sums'] and dict(joint)==d['role_phase_instruction_data_source_counts'];total+=len(rows);measurements.append({'repeat':repeat,'slot':slot,'ldlat':e['ldlat'],'variant':variant['id'],'calls':m['calls'],'all_samples':len(rows),'kernel_samples':len(kernel),'original_copy_samples':len(copy),'original_copy_sample_density_per_call':len(copy)/m['calls'],'copy_latency_weight_sum_per_call':sum(copy)/m['calls'],'copy_conditional_latency_median':statistics.median(copy) if copy else None,'copy_conditional_latency_p90':sorted(copy)[int((len(copy)-1)*.9)] if copy else None,'possible_descheduling_retained':m['possible_descheduling']})
assert len(set(pids))==3 and len(measurements)==24 and total==complete['samples']==loss['sample_records']==9198;pairs=[]
for threshold in [30,128]:
 for repeat in range(1,4):
  for slot in range(2):
   a,b=[next(x for x in measurements if (x['ldlat'],x['repeat'],x['slot'],x['variant'])==(threshold,repeat,slot,v)) for v in [0,1]];assert a['original_copy_samples']>0;pairs.append({'ldlat':threshold,'repeat':repeat,'slot':slot,'control_copy_samples_per_call':a['original_copy_sample_density_per_call'],'prefetch_copy_samples_per_call':b['original_copy_sample_density_per_call'],'copy_sample_density_reduction':1-b['original_copy_sample_density_per_call']/a['original_copy_sample_density_per_call'],'copy_latency_weight_density_reduction':1-b['copy_latency_weight_sum_per_call']/a['copy_latency_weight_sum_per_call']})
summary={str(t):{name:[min(x[name] for x in pairs if x['ldlat']==t),max(x[name] for x in pairs if x['ldlat']==t)] for name in ['copy_sample_density_reduction','copy_latency_weight_density_reduction']} for t in [30,128]}
result={'passed':True,'scope':c['scope'],'run':run,'candidate_sha256':c['candidate_sha256'],'variants':c['variants'],'fresh_guard_calls_each':24432,'fresh_numerical_checks':280,'processes':3,'shared_context_output_and_two_inputs_each':True,'profile_passes':24,'samples':total,'lost_records':0,'throttled_records':0,'measurements':measurements,'pairs':pairs,'summary':summary,'native_archive_checks':inv['native_attempt_checks'],'returned_hashes':len(inv['returned_files_sha256']),'limits':'PEBS densities compare identical thresholds/periods, normalized by completed calls; random selected sample counts are not exact load-miss rates. Conditional latency medians can rise when faster loads move below threshold. Weight sums not exclusive stall time or performance predictions. All raw traces/assembly stayECE; Mac only recomputes derived aggregates.'}
with (B/'independent_paired_load_review.json').open('x') as f:json.dump(result,f,indent=2);f.write('\n')
print(json.dumps({'passed':True,'samples':total,'summary':summary},indent=2))
