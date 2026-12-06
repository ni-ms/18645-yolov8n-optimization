#!/usr/bin/env python3
"""Verify and analyze collected ECE alignment data; no native code is loaded."""
import collections
import csv
import hashlib
import itertools
import json
import math
import statistics as st
from pathlib import Path

R=Path(__file__).resolve().parents[1]
TAG='alignment-probe-20261029T161024Z-1842396'
A=R/'results/collected'/TAG/'results/raw'/TAG
OUT=R/'results/analysis'/TAG
P=R/'results/processed/alignment_probe'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
load=lambda p:json.loads(p.read_text())

def table(p,rows):
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def main():
    OUT.mkdir(parents=True,exist_ok=True);P.mkdir(parents=True,exist_ok=True)
    archive=R/'results'/(TAG+'.tar.gz');assert sha(archive)==archive.with_suffix('.gz.sha256').read_text().split()[0]
    protocol=load(A/'protocol.json');complete=load(A/'complete.json')
    config=load(A/'driver_sources/configs/unstable_rerun.json')
    parent=R/'results/collected'/config['parent_run']
    for path,h in config['build_identities'].items():assert sha(parent/path)==h,path
    for path,h in config['timing_helper_hashes'].items():assert sha(A/'driver_sources'/path)==h,path
    assert complete['passed'] and complete['binary_sha256']==config['binary_sha256']
    assert protocol['processes']==3 and protocol['batches']==7 and protocol['minimum_batch_ms']==50
    names=protocol['operations'];assert names==['direct_5x16','direct_6x16','direct_5x16_panel64']
    for filename in ['input.npy','weights.npy','bias.npy','conv_ref.npy']:
        path=f'data/cases/{protocol["case_id"]}/{filename}'
        assert sha(R/path)==config['input_hashes'][path]
    expected=set(itertools.product(names,[0,16],[0,16],range(7)))
    groups=collections.defaultdict(list);raw=[];envs=[]
    for i in range(1,4):
        folder=A/f'repeat-{i}';env=load(folder/'environment.json');envs.append(env)
        done=load(folder/'complete.json')
        assert done['passed'] and done['all_condition_outputs_checked'] and done['packed_bytes']==0
        assert env['affinity']==[4] and env['binary_sha256']==config['binary_sha256']
        assert done['same_context_handle']==env['context_handle'] and env['same_context_for_all_conditions']
        assert (env['C'],env['S'],env['O'])==(192,1600,64)
        x0,x16=(int(env['input_addresses'][str(k)],16) for k in [0,16]);y0,y16=(int(env['output_addresses'][str(k)],16) for k in [0,16])
        assert x0%64==y0%64==0 and x16-x0==y16-y0==16
        assert x0>=int(env['input_backing_address'],16) and y0>=int(env['output_backing_address'],16)
        assert x16+192*1600*4<=y0 or y16+64*1600*4<=x0,'Input/output ranges overlap'
        rows=[json.loads(l) for l in (folder/'samples.jsonl').read_text().splitlines()]
        accepted=[x for x in rows if x['accepted_duration']]
        assert len(accepted)==84 and {(x['variant'],x['input_offset'],x['output_offset'],x['batch']) for x in accepted}==expected
        for x in rows:
            assert x['repeat']==i and x['elapsed_ns']>0 and x['iterations']>0
            assert math.isclose(x['ns_per_call'],x['elapsed_ns']/x['iterations'],rel_tol=1e-12)
            if x['accepted_duration']:
                assert x['elapsed_ns']>=50e6
                assert x['user_core_cycles']>0 and x['counter_running_ratio']==1
                groups[x['variant'],x['input_offset'],x['output_offset'],i].append(x)
        raw.extend(rows)
    conditions=[];process=[]
    for n,xi,yi in itertools.product(names,[0,16],[0,16]):
        med=[];cyc=[]
        for i in range(1,4):
            xs=groups[n,xi,yi,i];t=st.median(x['ns_per_call'] for x in xs);c=st.median(x['user_core_cycles']/x['iterations'] for x in xs)
            med.append(t);cyc.append(c)
            process.append(dict(variant=n,input_offset=xi,output_offset=yi,repeat=i,median_ns=t,median_user_cycles_per_call=c,
                                within_process_batch_range=(max(x['ns_per_call'] for x in xs)-min(x['ns_per_call'] for x in xs))/t))
        conditions.append(dict(variant=n,input_offset=xi,output_offset=yi,median_ns=st.median(med),relative_process_range=(max(med)-min(med))/st.median(med),
                               min_process_median_ns=min(med),max_process_median_ns=max(med),median_user_cycles_per_call=st.median(cyc),
                               **{f'process_{i}_median_ns':v for i,v in enumerate(med,1)}))
    by={(x['variant'],x['input_offset'],x['output_offset']):x for x in conditions}
    original=list(csv.DictReader((A/'performance.csv').open()))
    for x in original:
        y=by[x['variant'],int(x['input_offset']),int(x['output_offset'])]
        assert all(math.isclose(float(x[k]),y[k],rel_tol=1e-12) for k in ['median_ns','relative_process_range'])
    contrasts=[]
    for n in names:
        for factor in ['input','output']:
            for fixed in [0,16]:
                x,y=(by[n,0,fixed],by[n,16,fixed]) if factor=='input' else (by[n,fixed,0],by[n,fixed,16])
                ratio=y['median_ns']/x['median_ns'];cr=y['median_user_cycles_per_call']/x['median_user_cycles_per_call']
                threshold=max(.02,x['relative_process_range'],y['relative_process_range'])
                gap=max(ratio,1/ratio)-1
                contrasts.append(dict(variant=n,changed_factor=factor,fixed_other_offset=fixed,time_offset0_ns=x['median_ns'],time_offset16_ns=y['median_ns'],
                                      time_ratio_16_over_0=ratio,cycle_ratio_16_over_0=cr,threshold=threshold,decision='unseparated' if gap<=threshold else 'offset16_slower' if ratio>1 else 'offset16_faster'))
    procby={(x['variant'],x['input_offset'],x['output_offset'],x['repeat']):x for x in process}
    paired=[]
    for n,y,i in itertools.product(names,[0,16],range(1,4)):
        b,c=procby[n,0,y,i],procby[n,16,y,i]
        paired.append(dict(variant=n,fixed_output_offset=y,repeat=i,input_time_ratio_16_over_0=c['median_ns']/b['median_ns'],input_cycle_ratio_16_over_0=c['median_user_cycles_per_call']/b['median_user_cycles_per_call']))
    assert all(x['input_time_ratio_16_over_0']>1 and x['input_cycle_ratio_16_over_0']>1 for x in paired)
    table(P/'condition_performance.csv',conditions);table(P/'process_medians.csv',process);table(P/'factor_contrasts.csv',contrasts);table(P/'within_process_input_effects.csv',paired)
    summary=dict(tag=TAG,archive_sha256=sha(archive),binary_sha256=config['binary_sha256'],case_id=protocol['case_id'],C=192,S=1600,O=64,
                 raw_rows=len(raw),accepted_rows=sum(x['accepted_duration'] for x in raw),short_attempts=sum(not x['accepted_duration'] for x in raw),
                 identities_and_raw_medians_verified=True,same_context_and_backings_within_each_process_verified=True,all_outputs_checked=True,
                 min_measured_batch_ms=min(x['elapsed_ns']/1e6 for x in raw),max_measured_batch_ms=max(x['elapsed_ns']/1e6 for x in raw),
                 min_thread_cpu_over_elapsed=min(x['thread_cpu_ns']/x['elapsed_ns'] for x in raw),major_faults=sum(x['major_faults'] for x in raw),
                 fixed_condition_range_min=min(x['relative_process_range'] for x in conditions),fixed_condition_range_max=max(x['relative_process_range'] for x in conditions),
                 all_18_within_process_input_shifts_slower_in_time_and_cycles=True,
                 input_contrast_decisions=dict(collections.Counter(x['decision'] for x in contrasts if x['changed_factor']=='input')),
                 output_contrast_decisions=dict(collections.Counter(x['decision'] for x in contrasts if x['changed_factor']=='output')),
                 causal_scope='Input-pointer placement at 0 versus 16 bytes mod64 causes a large timing/cycle effect on this one shape, with output alignment, context and backings held fixed within each process.',
                 remaining='Specific split-load/cache/TLB mechanism and generalization to other shapes/internal contexts remain unmeasured. No global policy or recurring-copy-free speedup follows.')
    (OUT/'analysis_summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
