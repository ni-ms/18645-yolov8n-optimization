"""ECE-only preserve every profile archive and export assembly-free records."""
from pathlib import Path
import argparse,datetime,hashlib,io,json,os,tarfile

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main(prefix):
    assert os.uname().sysname=='Linux' and os.uname().nodename.split('.')[0]=='ece006'
    root=Path('/scratch/nmsharma/project2_1x1');returned={};retained={};checks=[];files={}
    for raw in sorted((root/'results/raw').glob(prefix+'-*')):
        if not raw.is_dir():continue
        native=root/'results'/(raw.name+'.tar.gz')
        assert native.is_file() and Path(str(native)+'.sha256').read_text().split()[0]==sha(native)
        expected={str(p.relative_to(root)):sha(p) for p in raw.rglob('*') if p.is_file()}
        with tarfile.open(native) as z:got={m.name:hashlib.sha256(z.extractfile(m).read()).hexdigest() for m in z.getmembers() if m.isfile()}
        assert got==expected
        files.update({n:root/n for n in expected})
        checks.append(dict(run=raw.name,raw_native_pairs_verified_on_ECE=len(expected),native_archive=str(native),sha256=sha(native)))
        for p in [native,Path(str(native)+'.sha256')]:retained[str(p.relative_to(root))]=sha(p)
    assert checks
    for p in (root/'results').glob(prefix+'-launch-log.*'):
        if p.is_file():files[str(p.relative_to(root))]=p
    timestamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out=root/'results'/(prefix+'-summary-export-'+timestamp+'.tar.gz')
    with out.open('xb') as f,tarfile.open(fileobj=f,mode='w:gz') as z:
        for name,p in sorted(files.items()):
            digest=sha(p)
            if name.endswith(('.s','.disassembly.txt','.tar.gz','.tar.gz.sha256','.perf.data')) or '.perf.script.' in name:retained[name]=digest;continue
            returned[name]=digest;z.add(p,arcname=name,recursive=False)
        data=(json.dumps(dict(returned_files_sha256=returned,retained_on_ECE_sha256=retained,native_attempt_checks=checks,scope='Three-process/two-aligned-backing precise-load diagnostic; raw perf/field scripts/assembly and native archives retained onECE. Derived samples and numerical records returned; no replacement performance timing.'),indent=2)+'\n').encode()
        member=tarfile.TarInfo('summary_export_inventory.json');member.size=len(data);z.addfile(member,io.BytesIO(data))
    Path(str(out)+'.sha256').write_text(sha(out)+'  '+out.name+'\n')
    print(json.dumps(dict(export=str(out),sha256=sha(out),returned_files=len(returned),retained_files=len(retained),checks=checks)))
if __name__=='__main__':
    main('winner-load-profile-v8')
