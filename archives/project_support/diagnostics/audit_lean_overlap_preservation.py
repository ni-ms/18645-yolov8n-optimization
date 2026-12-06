"""Final hash/model/resource audit; never load target libraries or assembly."""
from pathlib import Path
import hashlib
import json
import sys
import tarfile
from zipfile import ZipFile
from audit_optimization_preservation import audit

R=Path(__file__).resolve().parents[1]
A=R/'archives/experiments/36_lean_copy_compute_overlap'
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

older=audit()
before=read(A/'protected_before.json')
changed=[n for n,h in before.items() if sha(R/n)!=h]
assert set(changed)<={'results/processed/measurement_status.json'}
for n in ['completion.json','results/processed/measurement_status.json']:
    previous=read(A/'before'/n);current=read(R/n)
    assert all(current[k]==v for k,v in previous.items())
    assert set(current)-set(previous)=={'lean_copy_compute_overlap_20261030'}
proof=read(A/'lean-overlap-proof-check-20261031T064107Z-3221d436/receipt.json')
assert proof['passed'] and proof['proof_sha256']==sha(R/proof['proof_source'])
log=A/'lean-overlap-proof-check-20261031T064107Z-3221d436/proof-check.log'
assert sha(log)==proof['transcript_sha256'] and 'sorryAx' not in log.read_text()
bridge=read(R/'proofs/panel_copy_overlap/cpp_correspondence.json')
assert bridge['candidate_sha256']==sha(R/bridge['working_implementation'])
packages={}
for version in [1,2]:
    p=R/f'results/lean-overlap-v{version}-tools.tar.gz'
    assert sha(p)==Path(str(p)+'.sha256').read_text().split()[0]
    with tarfile.open(p) as t:
        members=t.getmembers()
        assert all(m.isfile() and hashlib.sha256(t.extractfile(m).read()).hexdigest()==sha(R/m.name) for m in members)
        packages[p.name]={'sha256':sha(p),'source_members':len(members)}
    source=R/f'diagnostics/lean_overlap_v{version}'
    assert sha(source/'PanelCopy.lean')==proof['proof_sha256']
    assert not any(p.suffix in {'.s','.o','.so','.dylib'} or p.name.endswith('.disassembly.txt') for p in source.iterdir() if p.is_file())
drafts={}
for p in A.glob('local_preparation*.tar.gz'):
    assert sha(p)==Path(str(p)+'.sha256').read_text().split()[0]
    drafts[p.name]=sha(p)
returns={}
for p in A.glob('*summary-export-*/*.tar.gz'):
    assert sha(p)==Path(str(p)+'.sha256').read_text().split()[0]
    with tarfile.open(p) as t:
        assert all(m.isfile() and not m.name.endswith(('.s','.disassembly.txt','.tar.gz','.tar.gz.sha256')) for m in t.getmembers())
    returns[str(p.relative_to(R))]=sha(p)
outcome=read(A/'outcome.json')
success=read(R/outcome['verification']);assert success['passed']
failure=read(A/'lean-overlap-v1-summary-export-20261031T064601Z/verification.json')
assert failure['passed'] and len(failure['runs'])==1 and not failure['runs'][0]['complete']
v1=next((A/'lean-overlap-v1-summary-export-20261031T064601Z/collected/results/raw').glob('lean-overlap-v1-run-*'))
v2=R/outcome['verification'];v2=v2.parent/'collected/results/raw'/outcome['run']
binary_same=sha(v1/'build/libpanel5_candidate.so')==sha(v2/'build/libpanel5_candidate.so')
inspection=read(A/'ECE_copy_store_inspection.json')
assert inspection['source_sha256']==read(v2/'build/native_loop_summary.json')['source_sha256']
manifest=read(R/'resources/manifest.json');package=next(x for x in manifest['files'] if x['file']=='sources/kernel_sources.zip')
with ZipFile(R/'resources/sources/kernel_sources.zip') as z:
    proof_exports=[x for x in package['source_files'] if x['file'].startswith('proofs/')]
    assert len(proof_exports)==5
    assert all(sha(R/x['file'])==x['sha256']==hashlib.sha256(z.read(x['file'])).hexdigest() for x in proof_exports)
d=dict(passed=True,local_date='2026-10-30 America/Los_Angeles',
    scope='Hash-only proof/source/package/filtered-return/resources and additive scientific metadata audit',
    original_audit=older,protected_before_entries=len(before),intended_changed_protected_paths=changed,
    exact90_baseline_unchanged=True,proof_receipt_source_and_transcript_verified=True,
    manually_reviewed_bridge_source_verified=True,new_source_packages=packages,
    preserved_local_draft_packages=drafts,filtered_returns_no_raw_assembly=returns,
    failed_native_attempt_preserved_and_verified=True,v1_v2_candidate_binaries_byte_identical=binary_same,
    ECE_inspection_source_hash_matches_native_summary=True,proof_source_exports_verified=proof_exports,
    scientific_metadata_existing_keys_unchanged=True,resources_submission_ready=False,
    target_libraries_loaded_or_assembly_inspected_on_Mac=False)
with Path(sys.argv[1]).open('x') as f:json.dump(d,f,indent=2);f.write('\n')
print(json.dumps({k:d[k] for k in ['passed','exact90_baseline_unchanged','protected_before_entries',
    'intended_changed_protected_paths','v1_v2_candidate_binaries_byte_identical','resources_submission_ready']},indent=2))
