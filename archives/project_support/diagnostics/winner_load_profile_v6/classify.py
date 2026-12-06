"""ECE-only instruction/address-role classification; export no raw instructions."""
from pathlib import Path
import bisect,collections,csv,hashlib,json,os,re,statistics

def range_role(addr,ranges):
 ordered=sorted(ranges,key=lambda x:(not x['name'].startswith('scratch_slot'),x['bytes']))
 rr=next((x for x in ordered if x['bytes'] and x['begin']<=addr<x['begin']+x['bytes']),None)
 return (rr['name'],addr-rr['begin']) if rr else ('outside_recorded_buffers',-1)
def field_lines(p):return [s.strip() for s in p.read_text().splitlines() if s.strip() and not s.lstrip().startswith('#')]
def percentile(values,q):
 if not values:return None
 a=sorted(values);return a[min(len(a)-1,int((len(a)-1)*q))]
def classify(source,repeat,c):
 assert os.uname().nodename.split('.')[0]=='ece006','All instruction inspection ECE only'
 meta=json.loads((repeat/'allocations.json').read_text());isref=c.get('classify_reference',False);dis=source/('build/reference.candidate.disassembly.txt' if isref else 'build/candidate.disassembly.txt');
 if isref:meta['ranges']=meta['reference_ranges'];meta['p5_run_address']=meta['reference_p5_run_address']
 functions_dummy=0;functions={};name=None
 for line in dis.read_text().splitlines():
  m=re.match(r'^([0-9a-f]+) <([^>]+)>:',line)
  if m:name=m[2];functions[name]={'start':int(m[1],16),'ins':[]}
  m=re.match(r'^\s*([0-9a-f]+):\s+([a-z][a-z0-9]*)\s*(.*)',line)
  if m and name:functions[name]['ins'].append((int(m[1],16),m[2],m[3]))
 starts=sorted((f['start'],n) for n,f in functions.items());pcs=[x[0] for x in starts];loops=json.loads((source/('build/reference.native_loop_summary.json' if isref else 'build/native_loop_summary.json')).read_text())['loops'];assert hashlib.sha256(dis.read_bytes()).hexdigest()==json.loads((source/('build/reference.native_loop_summary.json' if isref else 'build/native_loop_summary.json')).read_text())['source_sha256']
 maps=[]
 for line in (repeat/'process_maps.txt').read_text().splitlines():
  cols=line.split(None,5)
  if len(cols)==6 and cols[5]==str(source/('build/libreference.so' if isref else 'build/libpanel5_candidate.so')):
   begin,end=[int(x,16) for x in cols[0].split('-')];maps.append((begin,end,int(cols[2],16)))
 def elf_pc(ip):return next((ip-a+off for a,b,off in maps if a<=ip<b),None)
 assert elf_pc(meta['p5_run_address'])==functions['p5_run']['start'],'ELF mapping check failed'
 results=[]
 for event in c['events']:
  for v in c['variants']:
   if (v['id']==2)!=isref:continue
   for slot in range(2):
    stem=f"v{v['id']}-ldlat{event['ldlat']}-slot{slot}";fields={n:field_lines(repeat/(stem+'.perf.script.'+n+'.txt')) for n in ['ip','addr','weight','data_src']};assert len({len(x) for x in fields.values()})==1,(stem,{k:len(v) for k,v in fields.items()});counts=collections.Counter();weights=collections.Counter();values=collections.defaultdict(list);joint=collections.Counter();dst=repeat/(stem+'.derived_samples.csv')
    with dst.open('x',newline='') as stream:
     writer=csv.DictWriter(stream,fieldnames=['index','role','phase','instruction_class','latency_weight','data_source','relative_data_offset','input_channel','output_channel','function','function_offset']);writer.writeheader()
     for i,(ip,addr,weight,data_src) in enumerate(zip(fields['ip'],fields['addr'],fields['weight'],fields['data_src'])):
      assert re.fullmatch(r'(0x)?[0-9a-fA-F]+',ip) and re.fullmatch(r'(0x)?[0-9a-fA-F]+',addr),(ip,addr);ip,addr=int(ip,16),int(addr,16);weight=int(weight);role,offset=range_role(addr,meta['ranges']);pc=elf_pc(ip);phase='outside_winner_library';kind='outside';symbol='';off=-1;ik=ok=-1
      if pc is not None:
       j=bisect.bisect_right(pcs,pc)-1
       if j>=0:
        symbol=starts[j][1];ff=functions[symbol];off=pc-ff['start'];ins=next((x for x in ff['ins'] if x[0]==pc),None);phase='other_kernel_code'
        if 'pack_four_rows' in symbol or 'copy_four_rows_piece' in symbol or 'pack_block_major' in symbol:phase='input_copy'
        elif symbol=='p5_run':phase='public_dispatch'
        elif symbol==f"p5_unroll_{v.get('native_id',v['id'])}" or 'overlap_primary' in symbol:
         inner=[x for x in loops if x['function']==symbol and int(x['start'],16)<=pc<=int(x['end'],16)]
         if inner:phase='main_reduction' if min(inner,key=lambda x:int(x['end'],16)-int(x['start'],16))['vector_FMA']==48 else 'cleanup_reduction'
         else:phase='tile_setup_output_or_control'
        if ins:
         op,args=ins[1:];kind='coefficient_broadcast' if op.startswith('vbroadcast') else 'memory_FMA' if op.startswith('vfmadd') and '[' in args else 'register_FMA' if op.startswith('vfmadd') else 'vector_load' if op.startswith('vmov') and ',' in args and '[' in args.split(',',1)[1] else 'vector_store' if op.startswith('vmov') and '[' in args.split(',',1)[0] else 'other'
        else:kind='unresolved_instruction_boundary'
      if role=='packed6_weights':ik=(offset//4//6)%256;ok=(offset//4//(256*6))*6+(offset//4)%6
      elif role in ['scratch_slot0','scratch_slot1']:ik=(offset%16384)//64 if v['id']==1 else offset//320
      elif role.startswith('input') and role!='input_copy':ik=offset//1600
      elif role=='owned_weights':ik=(offset//4)%256;ok=offset//(256*4)
      writer.writerow({'index':i,'role':role,'phase':phase,'instruction_class':kind,'latency_weight':weight,'data_source':data_src,'relative_data_offset':offset,'input_channel':ik,'output_channel':ok,'function':symbol,'function_offset':off});counts[role]+=1;weights[role]+=weight;values[role].append(weight);joint[role+' / '+phase+' / '+kind+' / '+data_src]+=1
    summary={'passed':True,'variant':v['id'],'variant_name':v['name'],'ldlat':event['ldlat'],'period':event['period'],'slot':slot,'samples':sum(counts.values()),'role_sample_counts':dict(counts),'role_latency_weight_sums':dict(weights),'role_latency_quantiles':{k:{'median':statistics.median(v),'p90':percentile(v,.9),'p99':percentile(v,.99),'maximum':max(v)} for k,v in values.items()},'role_phase_instruction_data_source_counts':dict(joint),'source_disassembly_sha256':hashlib.sha256(dis.read_bytes()).hexdigest(),'derived_samples_sha256':hashlib.sha256(dst.read_bytes()).hexdigest(),'ECE_only_inspection':True,'raw_instructions_exported':False,'limits':'PEBS randomly selects loads; threshold/period condition the sample population. Latency weight sums are not exclusive stalled cycles, do not add across thresholds, and are not a cycle-saving prediction. Exact data-address roles verified separately; reported IP may not uniquely assign causality to its instruction. Check lost/throttle logs.'}
    with (repeat/(stem+'.derived.json')).open('x') as f:json.dump(summary,f,indent=2);f.write('\n')
    results.append(summary)
 if not isref:results+=classify(source,repeat,c|{'classify_reference':True})
 return results
