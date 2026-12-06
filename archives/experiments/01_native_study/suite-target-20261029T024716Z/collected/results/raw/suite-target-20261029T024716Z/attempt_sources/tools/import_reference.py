#!/usr/bin/env python3
"""Read-only import of frozen data. Never imports old performance samples."""
import argparse, hashlib, json, shutil, tarfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()
def main():
 ap=argparse.ArgumentParser();ap.add_argument('reference',type=Path);ap.add_argument('--handout',type=Path,required=True);ap.add_argument('--proposal',type=Path,required=True);a=ap.parse_args()
 old=a.reference/'results/remote/collected-20261027T062902Z'
 cases=next(old.glob('data/frozen/cases/2b6*')); manifest=json.loads((cases/'asset.json').read_text())
 receipt={'reference':str(a.reference.resolve()),'capture_manifest_sha256':sha(cases/'asset.json'),'verified_files':[],'old_timings_imported':False}
 for f in manifest['files']:
  src=cases/f['path'];assert sha(src)==f['sha256'],src
  dst=ROOT/'data/cases'/f['path'];dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
  receipt['verified_files'].append({'path':'data/cases/'+f['path'],'sha256':f['sha256']})
 shutil.copy2(cases/'asset.json',ROOT/'evidence/capture_asset.json')
 run=next(old.glob('results/runs/*/*baseline-and-capture*'))
 for n in ['manifest.json','provenance/hardware.json','provenance/affinity.json','provenance/dependencies.txt','provenance/invocation.json','provenance/reference-source-reference-s320-t1-diagnostic-opencv.json','provenance/source-files.sha256']:
  shutil.copy2(run/n,ROOT/'evidence'/Path(n).name)
 # Retain exact producer source archive and verify its hash against capture run identity.
 src=run/'provenance/source.tar.gz'; ident=json.loads((run/'manifest.json').read_text())['source_snapshot_sha256']
 receipt['source_archive_sha256']=sha(src);receipt['capture_manifest_source_identity']=ident
 assert sha(src)==ident,'capture source archive identity mismatch'
 shutil.copy2(src,ROOT/'evidence/capture_source.tar.gz')
 with tarfile.open(src) as t:
  names=t.getnames()
  for suffix in ['scripts/internal/capture_cases.py','python/yolo_lab/opencv_reference.py']:
   n=next(x for x in names if x.endswith(suffix));(ROOT/'evidence'/Path(n).name).write_bytes(t.extractfile(n).read())
 for kind,pattern in [('models','c599*'),('inputs','1ffa*'),('builds','cab4*')]:
  p=next(old.glob('data/frozen/'+kind+'/'+pattern));shutil.copy2(p/'asset.json',ROOT/'evidence'/(kind+'_asset.json'))
  if kind=='models':
   for n in ['export.json','acquisition.json','yolov8n-s320.onnx','yolov8n-s640.onnx']:
    f=next(x for x in json.loads((p/'asset.json').read_text())['files'] if x['path']==n);assert sha(p/n)==f['sha256'];shutil.copy2(p/n,ROOT/'data'/n)
  if kind=='inputs':shutil.copy2(p/'manifest.json',ROOT/'evidence/inputs_manifest.json')
 shutil.copy2(a.handout,ROOT/'evidence/handout.pdf')
 shutil.copy2(a.proposal,ROOT/'evidence/proposal.docx')
 (ROOT/'evidence/import_receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
 print('Verified and copied',len(receipt['verified_files']),'frozen files. No old timing samples imported.')
if __name__=='__main__':main()
