"""Add scoped verified optimization metadata, preserving every prior field."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def record(folder,key,findings):
    v=read(folder/'verification.json');assert v['passed'];runs=[r for r in v['runs'] if r['complete']];assert len(runs)==1
    r=runs[0];s=r['summary'];assert r['all_five_CSVs_byte_identical'] and s['processes']==3
    native=folder/'collected/results/raw'/r['run'];calls=[]
    for name in ['guard.log','sanitizers.log']:
        m=re.search(r'PASS: (\d+) candidate-library calls across (\d+) shapes',(native/'build'/name).read_text());assert m;calls.append(tuple(map(int,m.groups())))
    assert calls[0]==calls[1]
    synthesis=folder.parent/'matched_synthesis.json';m=read(synthesis);assert m['run']==r['run']
    item={'state':'implemented_native_tested_measured_independently_verified','local_date':'2026-10-30 America/Los_Angeles','run':r['run'],'candidate_sha256':s['candidate_sha256'],'optimized_and_sanitizer_calls_each':calls[0][0],'guard_shapes_each':calls[0][1],'numerical_checks':s['numerical_checks'],'timing_batches':s['accepted_rows'],'timed_output_checks':s['output_checks'],'processes':3,'aligned_backings':2,'all_five_CSVs_byte_identical':True,'short_attempts_retained':s['short_attempts_retained'],'descheduling_flags_retained':s['descheduling_flags_retained'],'best_new_family_cases':r['best_cases'],'verification':str(folder/'verification.json'),'matched_synthesis':str(synthesis),'primary_90pct':m['primary90'],'primary_95pct':m['primary95'],'all_five_above_80pct':m['all_five_above80'],'assembly_location':'ECE only; derived summaries returned; manual-review reminders retained','policy_adopted_or_replayed':False,'official_estimates_replaced':False,'findings':findings,'submission_ready':False}
    before=folder.parent/'scientific_metadata_before';assert not before.exists();before.mkdir();checks=[]
    for rel in ['completion.json','results/processed/measurement_status.json']:
        p=ROOT/rel;old=read(p);assert key not in old;shutil.copy2(p,before/p.name);prior=sha(p)
        current=old|{key:item};assert all(current[k]==x for k,x in old.items());p.write_text(json.dumps(current,indent=2)+'\n')
        checks.append({'file':rel,'before_sha256':prior,'after_sha256':sha(p),'all_prior_fields_unchanged':True,'added_key':key})
    with (folder.parent/'metadata_record_receipt.json').open('x') as f:json.dump({'passed':True,'changes':checks},f,indent=2);f.write('\n')
    print(json.dumps({k:item[k] for k in ['run','timing_batches','primary_90pct','primary_95pct','all_five_above_80pct']},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);p.add_argument('key');p.add_argument('findings');a=p.parse_args();record(a.folder,a.key,a.findings)
