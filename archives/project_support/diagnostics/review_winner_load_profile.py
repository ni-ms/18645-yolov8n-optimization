"""Independent numeric/hash PEBS review; consume derived rows, never native code/assembly."""
from pathlib import Path
import collections,csv,hashlib,json,re,statistics,tarfile
ROOT=Path(__file__).resolve().parents[1];B=ROOT/'archives/experiments/32_winner_load_attribution'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def medrange(v):return {'minimum':min(v),'median':statistics.median(v),'maximum':max(v)}
def role_group(role):return 'copy_source' if role in ['input0','input1'] else role
def extract(folder):
 p=next(folder.glob('*.tar.gz'));assert sha(p)==Path(str(p)+'.sha256').read_text().split()[0];out=folder/'collected';out.mkdir()
 with tarfile.open(p) as t:
  for m in t.getmembers():
   assert m.isfile() and not Path(m.name).is_absolute() and '..' not in Path(m.name).parts and not m.name.endswith(('.s','.disassembly.txt','.perf.data','.tar.gz')) and '.perf.script.' not in m.name
   q=out/m.name;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(t.extractfile(m).read())
 inv=read(out/'summary_export_inventory.json');assert all(sha(out/n)==h for n,h in inv['returned_files_sha256'].items());assert len(inv['native_attempt_checks'])==1
 source=out/'results/raw'/inv['native_attempt_checks'][0]['run'];manifest=read(source/'diagnostic_sources/manifest.json')
 assert all(sha(source/'diagnostic_sources'/n)==h==sha(ROOT/'diagnostics'/manifest['diagnostic']/n) for n,h in manifest['files'].items())
 cfg=read(source/'diagnostic_sources/config.json');assert sha(source/'build/libpanel5_candidate.so')==cfg['candidate_sha256'];ids=read(source/'build/identity.json');assert all(sha(source/'build'/n)==h for n,h in ids.items())
 for n in ['guard.log','sanitizers.log']:assert '24432 candidate-library calls across 3053 shapes' in (source/'build'/n).read_text()
 numeric=read(source/'candidate_validation.json');nr=[json.loads(s) for s in (source/'candidate_validation.jsonl').read_text().splitlines()];assert numeric['passed'] and numeric['checks']==len(nr)==280 and numeric['all_bitwise_original'] and len({x['case_id'] for x in nr})==35 and all(x['passed'] and x['bitwise_original'] for x in nr)
 return source,cfg,inv
attempts=[];passes=[];allocations=[];rows_total=0
for folder in sorted(B.glob('winner-load-profile-*-summary-export-*')):
 source,c,inv=extract(folder);complete=(source/'complete.json').is_file();attempts.append({'run':source.name,'complete':complete,'failure':read(source/'failure.json') if not complete else None,'native_archive_checks':inv['native_attempt_checks'],'returned_hashes':len(inv['returned_files_sha256']),'summary_export_sha256':sha(next(folder.glob('*.tar.gz')))})
 if not complete:continue
 assert read(source/'complete.json')['profile_passes']==18
 loop=read(source/'build/native_loop_summary.json');assert loop['source_sha256']=='2bba0133ba04d9ddaae2ac74f4d5fc15e24d377108d615f4288c4c8a8b6ab004'
 for repeat in range(1,4):
  sub=source/f'repeat-{repeat}';a=read(sub/'allocations.json');allocations.append(a);assert a['same_context_and_buffers_all_passes'] and a['affinity']==[18] and len({x['address'] for x in a['inputs']})==2 and all(x['mod64']==0 for x in a['inputs']) and a['output']['mod64']==0
  assert {x['name']:x['bytes'] for x in a['range_value_proofs']}=={'owned_weights':262144,'bias':1024,'packed5_weights':261120,'packed6_weights':258048}
  for x in [json.loads(s) for s in (sub/'quiet_windows.jsonl').read_text().splitlines()]:assert x['passed']
  for e in c['events']:
   for slot in range(2):
    stem=f"ldlat{e['ldlat']}-slot{slot}";d=read(sub/(stem+'.derived.json'));m=read(sub/(stem+'.json'));assert m['passed'] and m['elapsed_ns']>=c['minimum_record_ns'] and m['perf_returncode'] in [0,-2] and [x['command'] for x in m['control_acks']]==['enable','disable'];assert m['perf_returncode']==0 or m['intentional_sigint_sent']
    attrs=(sub/(stem+'.events.txt')).read_text();actual=re.search(r'config1\s*}\s*:\s*0x([0-9a-f]+)',attrs);assert actual and int(actual[1],16)==e['ldlat'] and 'config: 0x1cd' in attrs and 'precise_ip: 2' in attrs
    p=sub/(stem+'.derived_samples.csv');assert sha(p)==d['derived_samples_sha256'];rr=list(csv.DictReader(p.open()));assert len(rr)==d['samples'] and [int(x['index']) for x in rr]==list(range(len(rr)))
    counts=collections.Counter(x['role'] for x in rr);weights=collections.Counter();joint=collections.Counter();kernel_counts=collections.Counter();kernel_weights=collections.Counter();latencies=collections.defaultdict(list);out_of_threshold=0
    for x in rr:
     w=int(x['latency_weight']);assert w>=0;weights[x['role']]+=w;joint[x['role']+' / '+x['phase']+' / '+x['instruction_class']+' / '+x['data_source']]+=1;out_of_threshold+=w<=e['ldlat'];role=role_group(x['role'])
     if x['role']=='packed6_weights':off=int(x['relative_data_offset'])//4;assert int(x['input_channel'])==(off//6)%256 and int(x['output_channel'])==off//1536*6+off%6
     if x['phase']!='outside_winner_library':kernel_counts[role]+=1;kernel_weights[role]+=w;latencies[role].append(w)
    assert dict(counts)==d['role_sample_counts'] and dict(weights)==d['role_latency_weight_sums'] and dict(joint)==d['role_phase_instruction_data_source_counts'];assert d['ECE_only_inspection'] and not d['raw_instructions_exported'];rows_total+=len(rr)
    kernel_n=sum(kernel_counts.values());kernel_w=sum(kernel_weights.values());passes.append({'repeat':repeat,'slot':slot,'ldlat':e['ldlat'],'samples':len(rr),'kernel_samples':kernel_n,'kernel_role_counts':dict(kernel_counts),'kernel_role_latency_weight_sums':dict(kernel_weights),'copy_source_sample_fraction':kernel_counts['copy_source']/kernel_n if kernel_n else None,'copy_source_latency_weight_fraction':kernel_weights['copy_source']/kernel_w if kernel_w else None,'copy_source_latency_median':statistics.median(latencies['copy_source']) if latencies['copy_source'] else None,'copy_source_latency_p90':sorted(latencies['copy_source'])[int((len(latencies['copy_source'])-1)*.9)] if latencies['copy_source'] else None,'out_of_threshold_samples_retained':out_of_threshold,'possible_descheduling_retained':m['possible_descheduling']})
assert len(attempts)==3 and sum(x['complete'] for x in attempts)==1 and len(passes)==18 and len({x['pid'] for x in allocations})==3
summary={}
for t in [4,30,128]:
 pp=[x for x in passes if x['ldlat']==t];summary[str(t)]={'placements':len(pp),'samples':sum(x['samples'] for x in pp),'copy_source_sample_fraction_range':medrange([x['copy_source_sample_fraction'] for x in pp]),'copy_source_latency_weight_fraction_range':medrange([x['copy_source_latency_weight_fraction'] for x in pp]),'copy_source_latency_median_range':medrange([x['copy_source_latency_median'] for x in pp]),'copy_source_latency_p90_range':medrange([x['copy_source_latency_p90'] for x in pp])}
result={'passed':True,'state':'three-process exact-winner PEBS profile independently reaggregated; two failed profiler attempts retained','candidate_sha256':'bd709f01c095dcdbab8bb42685f02139d1d419d0cbaeb23acdcfda839ef772fd','variant':1,'attempts':attempts,'fresh_guard_calls_each_each_attempt':24432,'fresh_numerical_checks_each_attempt':280,'numeric_captures':35,'successful_profile_processes':3,'aligned_backings_each':2,'successful_profile_passes':18,'derived_samples_reaggregated':rows_total,'per_placement':passes,'summary':summary,'limits':'Independent hashes/numeric aggregates only; instruction/address-role classifications derived onECE. Random PEBS populations differ by threshold/period; latency sums are not uncovered stall cycles or timing gains. No performance target inference. Sampling enabled/running fractions not recorded, one hardware event per pass. Raw perf/field scripts/assembly retainedECE; loss audit separate.'}
with (B/'independent_load_profile_review.json').open('x') as f:json.dump(result,f,indent=2);f.write('\n')
print(json.dumps({'passed':True,'derived_samples':rows_total,'summary':summary},indent=2))
