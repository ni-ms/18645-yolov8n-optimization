"""Independently verify assembly-free counter/PEBS evidence and recompute aggregates."""
from pathlib import Path
import collections,csv,hashlib,json,re,statistics,sys,tarfile
R=Path(__file__).resolve().parents[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_text())
def lines(p):return [json.loads(x) for x in p.read_text().splitlines() if x]
def extract(package):
 assert sha(package)==Path(str(package)+'.sha256').read_text().split()[0]
 out=package.parent/'collected';out.mkdir()
 with tarfile.open(package) as t:
  for m in t.getmembers():
   n=Path(m.name);assert m.isfile() and not n.is_absolute() and '..' not in n.parts
   assert not m.name.endswith(('.s','.disassembly.txt','.perf.data','.tar.gz')) and '.perf.script.' not in m.name
   p=out/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(t.extractfile(m).read())
 inv=read(out/'summary_export_inventory.json');assert all(sha(out/n)==h for n,h in inv['returned_files_sha256'].items())
 return out,inv

def review(package):
 out,inv=extract(package);runs=[]
 for check in inv['native_attempt_checks']:
  base=out/'results/raw'/check['run'];c=read(base/'diagnostic_sources/config.json');manifest=read(base/'diagnostic_sources/manifest.json')['files']
  assert all(sha(base/'diagnostic_sources'/n)==h==sha(R/'diagnostics'/c['diagnostic'].replace('-','_')/n) for n,h in manifest.items())
  if not (base/'complete.json').exists():
   assert (base/'failure.json').exists()
   runs.append({'run':base.name,'passed':False,'failure_preserved':read(base/'failure.json')})
   continue
  comp=read(base/'complete.json');assert comp['passed']
  for n in ['guard.log','sanitizers.log']:assert '24432 candidate-library calls across 3053 shapes' in (base/'build'/n).read_text()
  nu=read(base/'candidate_validation.json');assert nu['checks']==280 and nu['all_bitwise_original']
  assert sha(base/'build/libpanel5_candidate.so')==c['candidate_sha256'];assert sha(base/'build/libreference.so')==c['reference']['sha256']
  ids=read(base/'build/identity.json');assert all(sha(base/'build'/n)==h for n,h in ids.items())
  alloc=[read(base/f'repeat-{r}/allocations.json') for r in range(1,4)];assert len({a['pid'] for a in alloc})==3
  assert all(a['context']!=a['reference_context'] and a['output']['mod64']==0 and len({x['address'] for x in a['inputs']})==2 and all(x['mod64']==0 for x in a['inputs']) for a in alloc)
  if 'accepted_records' in comp:
   enc=read(base/'event_encodings.json');assert len(enc)==len(c['events']) and all(e['kernel_encoding_verified'] for e in enc)
   rr=[]
   for r in range(1,4):
    qq=lines(base/f'repeat-{r}/samples.jsonl');assert all(x['passed'] and x['time_running']/x['time_enabled']>=.99 for x in qq)
    rr += [x|{'repeat':r} for x in qq]
   accepted=[x for x in rr if x['accepted_duration']];assert len(accepted)==comp['accepted_records']==c['processes']*c['rounds']*2*len(c['variants'])*len(c['events'])
   for x in rr:
    expected=next(e for e in c['events'] if e['name']==x['event'])
    assert x['raw']==expected['raw'] and x['effective_group_configuration'][:10]==[0,0,0,1,4,int(expected['raw'],16),1,1,15,3]
    assert len(set(x['effective_group_configuration'][10:]))==3
    assert x['accepted_duration']==(x['elapsed_ns']>=c['minimum_batch_ns'])
    assert x['cycles']>0 and x['instructions']>0 and 0<x['time_running']<=x['time_enabled']
   groups=[]
   for event in c['events']:
    for r in range(1,4):
     for slot in range(2):
      item={'event':event['name'],'repeat':r,'slot':slot}
      for v in range(3):
       a=[x for x in accepted if (x['event'],x['repeat'],x['slot'],x['variant'])==(event['name'],r,slot,v)];assert len(a)==3
       for field,key in [('event_count','events'),('instructions','instructions'),('cycles','cycles')]:item[f'v{v}_{key}_per_call']=statistics.median(x[field]/x['calls'] for x in a)
      for v in [0,1]:
       for control in ([0,2] if v==1 else [2]):
        for key in ['events','instructions','cycles']:item[f'v{v}_vs_v{control}_{key}_reduction']=1-item[f'v{v}_{key}_per_call']/item[f'v{control}_{key}_per_call']
      groups.append(item)
   summary={}
   for event in c['events']:
    a=[x for x in groups if x['event']==event['name']];summary[event['name']]={k:([min(x[k] for x in a),max(x[k] for x in a)] if 'reduction' in k else statistics.median(x[k] for x in a)) for k in a[0] if k not in ['event','repeat','slot']}
   runs.append({'run':base.name,'passed':True,'accepted':len(accepted),'short_retained':len(rr)-len(accepted),'descheduling_retained':sum(x['possible_descheduling'] for x in rr),'pairs':groups,'summary':summary})
  else:
   records=[];total=0
   for r in range(1,4):
    sub=base/f'repeat-{r}';a=alloc[r-1];assert a['same_context_and_buffers_all_passes']
    for e in c['events']:
     for v in c['variants']:
      for slot in range(2):
       stem=f"v{v['id']}-ldlat{e['ldlat']}-slot{slot}";m=read(sub/(stem+'.json'));d=read(sub/(stem+'.derived.json'));attrs=(sub/(stem+'.events.txt')).read_text();t=re.search(r'config1\s*}\s*:\s*0x([0-9a-f]+)',attrs);assert t and int(t[1],16)==e['ldlat'] and 'config: 0x1cd' in attrs and 'precise_ip: 2' in attrs
       assert f"sample_freq }}: {e['period']}," in attrs and 'exclude_kernel: 1' in attrs and 'exclude_hv: 1' in attrs
       loss=read(sub/(stem+'.loss.json'));assert loss['passed'] and not any(loss['record_type_counts'].values()) and not loss['dump_returned']
       assert m['passed'] and m['elapsed_ns']>=c['minimum_record_ns'] and [x['command'] for x in m['control_acks']]==['enable','disable'] and m['perf_returncode'] in [0,-2]
       p=sub/(stem+'.derived_samples.csv');assert sha(p)==d['derived_samples_sha256'];rows=list(csv.DictReader(p.open()));assert len(rows)==d['samples'];counts=collections.Counter(x['role'] for x in rows);weights=collections.Counter();joint=collections.Counter()
       for x in rows:weights[x['role']]+=int(x['latency_weight']);joint[x['role']+' / '+x['phase']+' / '+x['instruction_class']+' / '+x['data_source']]+=1
       assert dict(counts)==d['role_sample_counts'] and dict(weights)==d['role_latency_weight_sums'] and dict(joint)==d['role_phase_instruction_data_source_counts']
       for x in rows:
        if x['role'] in ['input0','input1']:assert x['phase']=='input_copy'
        if x['role']=='scratch_slot0':assert 0<=int(x['relative_data_offset'])<65536 and 0<=int(x['input_channel'])<256
        if x['role']=='packed6_weights':assert 0<=int(x['input_channel'])<256 and 0<=int(x['output_channel'])<252
       total+=len(rows)
       roles={role:{'samples':n,'samples_per_call':n/m['calls'],'weight_per_call':weights[role]/m['calls']} for role,n in counts.items()}
       records.append({'repeat':r,'variant':v['id'],'slot':slot,'ldlat':e['ldlat'],'calls':m['calls'],'samples':len(rows),'roles':roles,'phase_counts':dict(collections.Counter(x['phase'] for x in rows)),'descheduling_retained':m['possible_descheduling']})
   assert len(records)==comp['profile_passes']==36 and total==comp['samples']
   runs.append({'passed':True,'run':base.name,'records':records,'samples':total,'passes':len(records)})
 result={'passed':True,'returned_hashes':len(inv['returned_files_sha256']),'native_archive_checks':inv['native_attempt_checks'],'runs':runs,'limits':'Counters overlap. PEBS sample densities/weights are conditional and not exclusive CPU time, exact miss rates or predicted savings. No raw assembly or trace inspected on Mac.'}
 p=package.parent/'verification.json';p.write_text(json.dumps(result,indent=2)+'\n');print(p)
if __name__=='__main__':review(Path(sys.argv[1]))
