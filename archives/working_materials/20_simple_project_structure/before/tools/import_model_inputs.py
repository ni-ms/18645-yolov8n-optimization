#!/usr/bin/env python3
"""Import immutable preprocessed inputs for the proposal's 100-image replay."""
import argparse,hashlib,json,shutil
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def digest(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for x in iter(lambda:f.read(1<<20),b''):h.update(x)
 return h.hexdigest()
p=argparse.ArgumentParser();p.add_argument('frozen_inputs',type=Path);a=p.parse_args();src=a.frozen_inputs
manifest=json.loads((src/'manifest.json').read_text());asset=json.loads((src/'asset.json').read_text());expected={f['path']:f['sha256'] for f in asset['files']}
assert len(manifest['images'])==100
assert [x['filename'] for x in manifest['images']]==sorted(x['filename'] for x in manifest['images'])
dst=R/'data/model_inputs';dst.mkdir(exist_ok=True);receipt=[]
for image in manifest['images']:
 for tensor in image['tensors'].values():
  name=tensor['path'];assert Path(name).name==name
  assert digest(src/name)==tensor['sha256']==expected[name]
  shutil.copy2(src/name,dst/name);receipt.append({'path':name,'sha256':tensor['sha256']})
shutil.copy2(src/'manifest.json',dst/'manifest.json')
(R/'evidence/model_inputs_receipt.json').write_text(json.dumps({'source':str(src),'source_asset_sha256':digest(src/'asset.json'),'files':receipt,'images':100,'selection_record':'evidence/inputs_manifest.json and original frozen input manifest'},indent=2)+'\n')
print('Verified and copied',len(receipt),'input tensors for 100 images at both resolutions.')
