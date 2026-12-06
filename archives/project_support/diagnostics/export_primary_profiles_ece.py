"""ECE-only exact raw/archive equality and filtered profiling export."""
from pathlib import Path
import datetime,hashlib,io,json,os,shutil,tarfile
assert os.uname().nodename.split('.')[0]=='ece006'
R=Path('/scratch/nmsharma/project2_1x1');assert not (R/'build/suite.lock').exists()
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()
files={};checks=[];retained={}
for raw in sorted((R/'results/raw').glob('primary-bottleneck-profile-v*-run-*')):
 assert (raw/'complete.json').is_file();p=R/'results'/(raw.name+'.tar.gz');assert sha(p)==Path(str(p)+'.sha256').read_text().split()[0]
 expected={str(q.relative_to(R)):sha(q) for q in raw.rglob('*') if q.is_file()}
 with tarfile.open(p) as t:actual={m.name:hashlib.sha256(t.extractfile(m).read()).hexdigest() for m in t.getmembers() if m.isfile()}
 assert actual==expected
 files.update({n:R/n for n in expected});checks.append({'run':raw.name,'native_archive':str(p),'sha256':sha(p),'raw_native_pairs':len(expected)})
 retained[str(p.relative_to(R))]=sha(p);retained[str(Path(str(p)+'.sha256').relative_to(R))]=sha(Path(str(p)+'.sha256'))
analysis=R/'results/analysis/primary-bottleneck-profile-v1-review-20261031T023935Z';shutil.copy2(R/'results/review_primary_profile_ece.py',analysis/'review_primary_profile_ece.py')
p=R/'results/primary-bottleneck-profile-review-20261031T023935Z.tar.gz'
with p.open('xb') as f,tarfile.open(fileobj=f,mode='w:gz') as t:
 for q in sorted(analysis.iterdir()):t.add(q,arcname=str(q.relative_to(R)),recursive=False)
Path(str(p)+'.sha256').write_text(sha(p)+'  '+p.name+'\n')
expected={str(q.relative_to(R)):sha(q) for q in analysis.iterdir()}
with tarfile.open(p) as t:assert {m.name:hashlib.sha256(t.extractfile(m).read()).hexdigest() for m in t.getmembers()}==expected
files.update({n:R/n for n in expected});checks.append({'analysis':str(analysis),'native_archive':str(p),'sha256':sha(p),'raw_native_pairs':len(expected)})
retained[str(p.relative_to(R))]=sha(p);retained[str(Path(str(p)+'.sha256').relative_to(R))]=sha(Path(str(p)+'.sha256'))
for prefix in ['primary-bottleneck-profile-v1','primary-bottleneck-profile-v2']:
 for q in (R/'results').glob(prefix+'-launch-log.*'):
  if q.is_file():files[str(q.relative_to(R))]=q
stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ');out=R/'results'/('primary-bottleneck-profiles-summary-export-'+stamp+'.tar.gz');returned={}
with out.open('xb') as f,tarfile.open(fileobj=f,mode='w:gz') as t:
 for name,q in sorted(files.items()):
  if q.suffix not in {'.json','.csv','.log','.txt','.py','.cpp','.h'} or name.endswith('.perf.script.txt') or '/data/' in name:
   retained[name]=sha(q);continue
  returned[name]=sha(q);t.add(q,arcname=name,recursive=False)
 data=(json.dumps({'returned_files_sha256':returned,'retained_on_ECE_sha256':retained,'native_archive_checks':checks,'scope':'Two counter attempts and separate sampling recovery. All native code, raw perf data/scripts and disassembly remain ECE-only; only numerical/event/derived inspection records return.'},indent=2)+'\n').encode();m=tarfile.TarInfo('summary_export_inventory.json');m.size=len(data);t.addfile(m,io.BytesIO(data))
Path(str(out)+'.sha256').write_text(sha(out)+'  '+out.name+'\n');print(json.dumps({'export':str(out),'sha256':sha(out),'returned':len(returned),'retained':len(retained),'checks':checks},indent=2))
