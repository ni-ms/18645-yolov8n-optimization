"""Preserve v1; correct its stale guard workspace assertion in a new version."""
from pathlib import Path
import hashlib
import json
import subprocess
import tarfile

R=Path(__file__).resolve().parents[1]
base=R/'diagnostics/lean_overlap_v1';b=R/'diagnostics/lean_overlap_v2';b.mkdir()
skip={'manifest.json','fixed_tiles.h','tail_tiles.h','pack_tiles.h',
      'preparation_review.json','preparation-tests.txt','syntax-only-preparation.log'}
for p in base.iterdir():
    if p.is_file() and p.name not in skip:
        (b/p.name).write_text(p.read_text().replace('lean_overlap_v1','lean_overlap_v2')
                             .replace('lean-overlap-v1','lean-overlap-v2'))
(b/'PanelCopy.lean').write_bytes((base/'PanelCopy.lean').read_bytes())
p=b/'guard.cpp';s=p.read_text()
old='(size_t)C*96+16+(S==100?(size_t)O*112+16:0)'
new='(size_t)C*((C==256&&S==400&&O==256)?160:96)+16+(S==100?(size_t)O*112+16:0)'
assert old in s;s=s.replace(old,new);p.write_text(s)
assert (b/'candidate.cpp').read_bytes()==(base/'candidate.cpp').read_bytes()
c=json.loads((b/'config.json').read_text())
c['workflow_correction']='V1 guard returned6 at primary workspace assertion: expected old96floats/channel. V2 expects160 for exactprimary. Candidate/generators byte-identical; no timing performed by failed attempt.'
(b/'config.json').write_text(json.dumps(c,indent=2)+'\n')
s=(R/'diagnostics/prepare_lean_overlap_ece.py').read_text().replace('lean_overlap_v1','lean_overlap_v2').replace('lean-overlap-v1','lean-overlap-v2')
(R/'diagnostics/prepare_lean_overlap_guard_fix_ece.py').write_text(s)
a=R/'archives/experiments/36_lean_copy_compute_overlap'
with (a/'local-preparation-v2-tests.txt').open('x') as f:
    result=subprocess.run(['/Users/nikms/miniconda3/envs/dimensionalityreduction/bin/python',str(b/'test_preparation.py')],stdout=f,stderr=subprocess.STDOUT)
assert result.returncode==0
out=a/'local_preparation_v2_sources.tar.gz'
with out.open('xb') as f,tarfile.open(fileobj=f,mode='w:gz') as t:
    for p in sorted(b.iterdir()):
        if p.is_file():t.add(p,arcname=str(p.relative_to(R)),recursive=False)
    p=R/'diagnostics/prepare_lean_overlap_guard_fix_ece.py';t.add(p,arcname=str(p.relative_to(R)),recursive=False)
Path(str(out)+'.sha256').write_text(hashlib.sha256(out.read_bytes()).hexdigest()+'  '+out.name+'\n')
print(out)
