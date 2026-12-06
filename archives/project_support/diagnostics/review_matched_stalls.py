"""Independent numeric/hash review of filtered matched ECE profiles; no native imports."""
import argparse
import csv
import hashlib
import itertools
import json
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
def read(p): return json.loads(p.read_text())
def lines(p): return [json.loads(s) for s in p.read_text().splitlines() if s]
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def review(base):
    inv=read(base/'summary_export_inventory.json')
    for n,h in inv['returned_files_sha256'].items(): assert sha(base/n)==h,n
    checks=inv['native_attempt_checks']; assert len(checks)==1
    run=checks[0]['run']; source=base/'results/raw'/run
    c=read(source/'diagnostic_sources/config.json'); manifest=read(source/'diagnostic_sources/manifest.json')
    for n,h in manifest['files'].items():
        assert sha(source/'diagnostic_sources'/n)==h
        assert sha(ROOT/'diagnostics'/manifest['diagnostic']/n)==h
    assert read(source/'complete.json')['passed']
    for p in (base/'results').glob('*launch-log*.exit'): assert p.read_text().strip()=='0'
    cfg=read(source/'run_config.json'); guard_calls=cfg['build']['guard_expected_calls']
    for n in ['guard.log','sanitizers.log']:
        text=(source/'build'/n).read_text(); assert f'{guard_calls} candidate-library calls across 3053 shapes' in text
    ident=read(source/'build/identity.json')
    assert all(sha(source/'build'/n)==h for n,h in ident.items())
    assert sha(source/'build/libpanel5_candidate.so')==c['candidate_sha256']
    numeric=read(source/'candidate_validation.json'); rows=lines(source/'candidate_validation.jsonl')
    assert numeric['passed'] and numeric['all_bitwise_original'] and numeric['checks']==len(rows)==280
    assert len({x['case_id'] for x in rows})==35
    assert all(x['passed'] and x['bitwise_original'] and x['FP64']['passed'] for x in rows)
    enc=read(source/'event_encodings.json')
    assert len(enc)==len(c['events'])==7 and all(x['kernel_encoding_verified'] for x in enc)
    assert [(x['name'],x['raw']) for x in enc]==[(x['name'],x['raw']) for x in c['events']]
    all_rows=[];alloc=[];quiet=[];expected=set(itertools.product([x['name'] for x in c['events']],[v['id'] for v in c['variants']],range(2),range(c['rounds'])))
    for repeat in range(1,c['processes']+1):
        b=source/f'repeat-{repeat}';a=read(b/'allocations.json');alloc.append(a)
        assert a['variants_share_context'] and a['candidate_sha256']==c['candidate_sha256']
        assert all(x['mod64']==0 and x['logical_bytes']==409600 for x in a['inputs']+[a['output']])
        assert len({x['address'] for x in a['inputs']+[a['output']]})==3
        rr=lines(b/'samples.jsonl'); accepted=[x for x in rr if x['accepted_duration']]
        assert {(x['event'],x['variant'],x['slot'],x['round']) for x in accepted}==expected
        assert len(accepted)==len(expected)==read(b/'complete.json')['records']
        for x in rr:
            assert x['passed'] and x['cycles']>0 and x['time_enabled']>0 and x['time_running']/x['time_enabled']>=.99
            assert x['accepted_duration']==(x['elapsed_ns']>=c['minimum_batch_ns'])
            x['repeat']=repeat
        all_rows+=rr;qq=lines(b/'quiet_windows.jsonl');assert all(x['passed'] for x in qq);quiet+=qq
    assert len({a['pid'] for a in alloc})==c['processes']==3
    accepted=[x for x in all_rows if x['accepted_duration']]; assert len(accepted)==252
    pairs=[]
    for event in c['events']:
        for repeat in range(1,4):
            for slot in range(2):
                med=[]
                for v in [0,1]:
                    rr=[x for x in accepted if (x['event'],x['repeat'],x['slot'],x['variant'])==(event['name'],repeat,slot,v)]
                    med.append({'events_per_call':median(x['event_count']/x['calls'] for x in rr),'cycles_per_call':median(x['cycles']/x['calls'] for x in rr),'events_per_cycle':median(x['event_count']/x['cycles'] for x in rr)})
                a,b=med;pairs.append({'event':event['name'],'repeat':repeat,'slot':slot,'control_events_per_call':a['events_per_call'],'candidate_events_per_call':b['events_per_call'],'control_cycles_per_call':a['cycles_per_call'],'candidate_cycles_per_call':b['cycles_per_call'],'control_events_per_cycle':a['events_per_cycle'],'candidate_events_per_cycle':b['events_per_cycle'],'event_reduction':1-b['events_per_call']/a['events_per_call'],'cycle_reduction':1-b['cycles_per_call']/a['cycles_per_call']})
    summary={}
    for event in c['events']:
        rr=[x for x in pairs if x['event']==event['name']];s={}
        for name in ['control_events_per_call','candidate_events_per_call','control_cycles_per_call','candidate_cycles_per_call','control_events_per_cycle','candidate_events_per_cycle']:s[name+'_median_of_six']=median(x[name] for x in rr)
        for name in ['event_reduction','cycle_reduction']:s[name+'_range']=[min(x[name] for x in rr),max(x[name] for x in rr)]
        if event['name']=='idq_uops_not_delivered.core':
            for variant in ['control','candidate']:s[variant+'_undelivered_issue_slot_fraction']=s[variant+'_events_per_cycle_median_of_six']/4
        summary[event['name']]=s
    result={'passed':True,'run':run,'scope':c['scope'],'candidate_sha256':c['candidate_sha256'],'variants':c['variants'],'guard_calls_each':guard_calls,'guard_shapes_each':3053,'numerical_checks':len(rows),'captures':35,'all_bitwise_original':True,'accepted_records':len(accepted),'short_records_retained':len(all_rows)-len(accepted),'possible_descheduling_records_retained':sum(x['possible_descheduling'] for x in all_rows),'distinct_processes':3,'aligned_backings_each':2,'shared_context_and_output_per_process':True,'nonmultiplexed_groups_verified':True,'quiet_windows_passed':len(quiet),'native_raw_archive_pairs_verified_on_ECE':checks,'summary':summary,'limits':'Counter groups overlap, sampled in separate batches, with Python call-loop overhead. Counter profiling is diagnostic, not replacement target timing. SB excludes synchronization drain; a drop can hide SFENCE cost. Export inventory generic one-process label is historical helper text: this review verifies three distinct processes.'}
    with (base/'matched_stall_pairs.csv').open('x',newline='') as f:w=csv.DictWriter(f,fieldnames=list(pairs[0]));w.writeheader();w.writerows(pairs)
    with (base/'independent_profile_review.json').open('x') as f:json.dump(result,f,indent=2);f.write('\n')
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);a=p.parse_args();print(json.dumps(review(a.folder),indent=2))
