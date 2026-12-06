"""ECE-only raw perf loss/throttle audit; emits counts, never trace data."""
from pathlib import Path
import hashlib,json,os,re,subprocess,sys
assert os.uname().nodename.split('.')[0]=='ece006';os.sched_setaffinity(0,{0});source=Path(sys.argv[1]);out=Path(sys.argv[2]);records=[]
for p in sorted(source.glob('repeat-*/*.perf.data')):
 text=subprocess.check_output(['perf','script','-D','-i',str(p)],stderr=subprocess.PIPE);counts={n:len(re.findall(('PERF_RECORD_'+n+r'\b').encode(),text)) for n in ['SAMPLE','LOST','LOST_SAMPLES','THROTTLE','UNTHROTTLE']};stem=p.name.removesuffix('.perf.data');expected=json.loads((p.parent/(stem+'.derived.json')).read_text())['samples'];assert counts['SAMPLE']==expected,(p,counts,expected);records.append({'file':str(p.relative_to(source)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'record_type_counts':counts})
r={'passed':True,'ECE_raw_decode_only':True,'run':source.name,'files':records,'sample_records':sum(x['record_type_counts']['SAMPLE'] for x in records),'lost_record_count':sum(x['record_type_counts']['LOST']+x['record_type_counts']['LOST_SAMPLES'] for x in records),'throttle_record_count':sum(x['record_type_counts']['THROTTLE'] for x in records)}
with out.open('x') as f:json.dump(r,f,indent=2);f.write('\n')
print(json.dumps({k:v for k,v in r.items() if k!='files'},indent=2));print('sha256',hashlib.sha256(out.read_bytes()).hexdigest())
