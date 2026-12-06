#!/usr/bin/env python3
"""Validate frozen study inputs/source archives before target compilation."""
import hashlib,json
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for block in iter(lambda:f.read(1<<20),b''):h.update(block)
 return h.hexdigest()
def load(p):return json.loads((R/p).read_text())
r=load('evidence/import_receipt.json')
for e in r['verified_files']:assert sha(R/e['path'])==e['sha256'],e['path']
for e in load('evidence/model_inputs_receipt.json')['files']:assert sha(R/'data/model_inputs'/e['path'])==e['sha256'],e['path']
assert sha(R/'data/opencv-4.12.0.tar.gz')==load('evidence/builds_asset.json')['metadata']['source_archive_sha256']
assert sha(R/'evidence/capture_source.tar.gz')==r['source_archive_sha256']==r['capture_manifest_source_identity']
print('Frozen tensors, 100-image inputs, OpenCV archive and capture producer hashes match.')
