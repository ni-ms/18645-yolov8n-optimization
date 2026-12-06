#!/usr/bin/env python3
"""Offline forensic analysis of ECE follow-up records; never loads native code."""
import collections
import csv
import datetime
import hashlib
import json
import math
import statistics as st
from pathlib import Path

R = Path(__file__).resolve().parents[1]
TAG = 'unstable-followup-20261029T073245Z-1651678'
A = R/'results/collected'/TAG/'results/raw'/TAG
OUT = R/'results/analysis'/TAG
P = R/'results/processed/followup'

def load(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,x):p.write_text(json.dumps(x,indent=2)+'\n')
def table(p,xs):
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(xs[0]));w.writeheader();w.writerows(xs)
def percentile(xs,q):return sorted(xs)[min(len(xs)-1,int(q*len(xs)))]

def main():
    OUT.mkdir(parents=True,exist_ok=True);P.mkdir(parents=True,exist_ok=True)
    archive=R/'results'/(TAG+'.tar.gz')
    assert sha(archive)==archive.with_suffix('.gz.sha256').read_text().split()[0]
    config=load(A/'run_config.json');original=R/'results/collected'/config['parent_run']
    assert sha(R/'results'/(config['parent_run']+'.tar.gz'))==config['parent_archive_sha256']
    for path,h in config['build_identities'].items():assert sha(original/path)==h,path
    for path,h in config['timing_helper_hashes'].items():assert sha(A/'driver_sources'/path)==h,path
    compiled=load(original/'results/raw'/config['parent_run']/'repeat-1/environment.json')
    assert compiled['lib_sha256']==config['binary_sha256']
    for path,h in config['compiled_source_hashes'].items():
        assert compiled['source_hashes'][path]==h,path
    for path,h in config['input_hashes'].items():assert sha(R/path)==h,path
    expected={(c['case_id'],n,b) for c in config['cases'] for n in config['operation_names'] for b in range(7)}
    assert len(expected)==4928
    raw=[];groups=collections.defaultdict(list);envs=[];quiet=[]
    for i in range(1,6):
        folder=A/f'repeat-{i}';env=load(folder/'environment.json');envs.append(env)
        assert env['affinity']==[4] and env['lib_sha256']==config['binary_sha256']
        assert env['protocol']==config['protocol']
        for name in ['tools/common.py','tools/benchmark.py','tools/rerun_unstable.py','tools/rerun_unstable.sh','configs/unstable_rerun.json']:
            assert sha(A/'driver_sources'/name)==env['source_hashes'][name],name
        assert {p.removeprefix('/scratch/nmsharma/project2_1x1/'):h for p,h in env['baseline_loaded_libraries'].items()}==config['baseline_library_hashes']
        rows=[json.loads(l) for l in (folder/'samples.jsonl').read_text().splitlines()]
        assert len(rows)==4928 and {(x['case_id'],x['variant'],x['batch']) for x in rows}==expected
        assert load(folder/'complete.json')['passed']
        for x in rows:
            assert x['repeat']==i and x['accepted_duration'] and x['elapsed_ns']>=50e6
            assert math.isclose(x['ns_per_call'],x['elapsed_ns']/x['iterations'],rel_tol=1e-12)
            assert x['core_cycles_user']>0 and x['counter_running_ratio']==1
            assert x['useful_flops']==(0 if x['boundary']=='conversion' else 2*x['C']*x['S']*x['O'])
            groups[x['case_id'],x['variant'],i].append(x)
        raw.extend(rows)
        quiet.extend(json.loads(l) for l in (folder/'quiet_windows.jsonl').read_text().splitlines())
    for key in ['source_hashes','baseline_loaded_libraries','affinity','protocol','build_command']:
        assert all(e[key]==envs[0][key] for e in envs)
    public=set(config['public_operation_names']);perf=[];process=[]
    for c in config['cases']:
        cid=c['case_id']
        for name in config['operation_names']:
            times=[];cycle_times=[]
            for i in range(1,6):
                xs=groups[cid,name,i];t=st.median(x['ns_per_call'] for x in xs);cyc=st.median(x['core_cycles_user']/x['iterations'] for x in xs)
                times.append(t);cycle_times.append(cyc)
                process.append(dict(case_id=cid,variant=name,repeat=i,median_ns=t,median_user_cycles_per_call=cyc,
                                    median_cycle_per_thread_ns=st.median(x['core_cycles_user']/x['thread_cpu_ns'] for x in xs),
                                    involuntary_context_switches=sum(x['involuntary_context_switches'] for x in xs),
                                    descheduling_flags=sum(x['possible_descheduling'] for x in xs)))
            center=st.median(times);rel=(max(times)-min(times))/center
            perf.append(dict(case_id=cid,variant=name,median_ns=center,min_process_median_ns=min(times),max_process_median_ns=max(times),relative_process_range=rel,
                             cycle_relative_process_range=(max(cycle_times)-min(cycle_times))/st.median(cycle_times),public=name in public,
                             **{f'process_{i}_median_ns':t for i,t in enumerate(times,1)}))
    archived={(x['case_id'],x['variant']):x for x in csv.DictReader((A/'performance.csv').open())};by={(x['case_id'],x['variant']):x for x in perf}
    for x in perf:
        for k in ['median_ns','relative_process_range']:
            assert math.isclose(x[k],float(archived[x['case_id'],x['variant']][k]),rel_tol=1e-12)
    pairs=[]
    for c in config['cases']:
        cid=c['case_id'];x,y=by[cid,'direct_5x16'],by[cid,'direct_6x16'];noise=max(.02,x['relative_process_range'],y['relative_process_range'])
        gap=max(x['median_ns'],y['median_ns'])/min(x['median_ns'],y['median_ns'])-1
        pairs.append(dict(case_id=cid,time_5x16_ns=x['median_ns'],time_6x16_ns=y['median_ns'],relative_range_5x16=x['relative_process_range'],relative_range_6x16=y['relative_process_range'],threshold=noise,
                          decision='tie' if gap<=noise else '5x16' if x['median_ns']<y['median_ns'] else '6x16'))
    assert all(x['decision']=='tie' for x in pairs)
    allocations=[];association=[]
    process_by={(x['case_id'],x['variant'],x['repeat']):x for x in process}
    for c in config['cases']:
        cid=c['case_id'];alloc=[load(A/f'repeat-{i}/{cid}-allocation.json') for i in range(1,6)]
        for i,d in enumerate(alloc,1):
            allocations.append(dict(case_id=cid,repeat=i,**{f'{n}_mod{m}':d['public_buffers'][n][f'mod{m}'] for n in ['x','w','b','y'] for m in [64,4096]},input_channel_stride_bytes=d['input_channel_stride_bytes']))
        assert len({d['public_buffers']['x']['mod64'] for d in alloc[:4]})==1
        assert (alloc[4]['public_buffers']['x']['mod64']-alloc[0]['public_buffers']['x']['mod64'])%64==16
        assert alloc[0]['input_channel_stride_bytes']%64==0
        # Actual full-tile vector loads are 32 bytes at offsets 0 and 32,
        # repeated at multiples of 64. Count 64-byte boundary crossings.
        def split_count(offset):return sum((offset+j)%64+32>64 for j in [0,32])
        before_split=split_count(alloc[0]['public_buffers']['x']['mod64']);after_split=split_count(alloc[4]['public_buffers']['x']['mod64'])
        for name in ['direct_5x16','direct_6x16','direct_5x16_panel64','opencv_4.12','packed_12x8']:
            first=[process_by[cid,name,i] for i in range(1,5)];last=process_by[cid,name,5]
            time_ratio=last['median_ns']/st.median(x['median_ns'] for x in first)
            cycle_ratio=last['median_user_cycles_per_call']/st.median(x['median_user_cycles_per_call'] for x in first)
            association.append(dict(case_id=cid,variant=name,x_mod64_processes_1_to_4=alloc[0]['public_buffers']['x']['mod64'],x_mod64_process_5=alloc[4]['public_buffers']['x']['mod64'],
                                    y_mod64_processes_1_to_4=alloc[0]['public_buffers']['y']['mod64'],y_mod64_process_5=alloc[4]['public_buffers']['y']['mod64'],
                                    direct_input_split_loads_per_full_16_positions_first4=before_split,direct_input_split_loads_per_full_16_positions_fifth=after_split,
                                    process5_time_over_first4_median=time_ratio,process5_cycles_over_first4_median=cycle_ratio,
                                    time_direction_agrees_with_split_count=(time_ratio>1)==(after_split>before_split),
                                    cycle_direction_agrees_with_split_count=(cycle_ratio>1)==(after_split>before_split),
                                    first4_relative_time_range=(max(x['median_ns'] for x in first)-min(x['median_ns'] for x in first))/st.median(x['median_ns'] for x in first),
                                    caution='Exploratory 4-vs-1 placement contrast, not a replacement for five-process statistics or an isolated causal experiment.'))
    original_rows={(x['case_id'],x['variant']):x for x in csv.DictReader((R/'results/processed/performance_recomputed.csv').open())}
    comparison=[dict(case_id=x['case_id'],variant=x['variant'],original_3_process_relative_range=float(original_rows[x['case_id'],x['variant']]['relative_process_range']),followup_5_process_relative_range=x['relative_process_range'],
                     original_median_ns=float(original_rows[x['case_id'],x['variant']]['median_ns']),followup_median_ns=x['median_ns'],note='Different protocols and process counts; do not pool samples.') for x in perf]
    table(P/'performance_recomputed.csv',perf);table(P/'process_medians.csv',process);table(P/'comparison_5x16_6x16.csv',pairs)
    table(P/'allocation_offsets.csv',allocations);table(P/'alignment_association.csv',association);table(P/'original_vs_followup.csv',comparison)
    activity=[json.loads(l) for l in (A/'core_activity.jsonl').read_text().splitlines()]
    qparent=[json.loads(l) for l in (A/'quiet_windows.jsonl').read_text().splitlines()];quiet+=qparent
    assert all(all(v<=.1 for v in q['quiet_window_busy_fraction'].values()) for q in quiet if q['passed'])
    direct_assoc=[x for x in association if x['variant']=='direct_5x16']
    summary=dict(tag=TAG,parent_run=config['parent_run'],archive_sha256=sha(archive),binary_sha256=config['binary_sha256'],identities_verified=True,raw_rows=len(raw),accepted_rows=len(raw),short_attempts=0,
                 sample_ms=dict(min=min(x['elapsed_ns']/1e6 for x in raw),median=st.median(x['elapsed_ns']/1e6 for x in raw),max=max(x['elapsed_ns']/1e6 for x in raw)),
                 public_cells=len(public)*len(config['cases']),public_cells_over_10pct=sum(x['public'] and x['relative_process_range']>.1 for x in perf),
                 pair_decisions=dict(collections.Counter(x['decision'] for x in pairs)),descheduling_flags=sum(x['possible_descheduling'] for x in raw),
                 thread_cpu_over_elapsed=dict(min=min(x['thread_cpu_ns']/x['elapsed_ns'] for x in raw),median=st.median(x['thread_cpu_ns']/x['elapsed_ns'] for x in raw)),
                 major_faults=sum(x['major_faults'] for x in raw),minor_fault_samples=sum(x['minor_faults']>0 for x in raw),
                 all_cycles_available=all(x['core_cycles_user'] and x['counter_running_ratio']==1 for x in raw),
                 activity_windows=len(activity),sibling24_busy=dict(median=st.median(x['cpu_busy_fraction']['24'] for x in activity),p95=percentile([x['cpu_busy_fraction']['24'] for x in activity],.95),max=max(x['cpu_busy_fraction']['24'] for x in activity),windows_over_10pct=sum(x['cpu_busy_fraction']['24']>.1 for x in activity)),
                 direct5_time_direction_agrees=sum(x['time_direction_agrees_with_split_count'] for x in direct_assoc),direct5_cycle_direction_agrees=sum(x['cycle_direction_agrees_with_split_count'] for x in direct_assoc),
                 direct5_first4_range_over10=sum(x['first4_relative_time_range']>.1 for x in direct_assoc),
                 pure_alignment_causality='_____ <to do>: output/weights/bias and internal buffers can co-vary; process 5 is a single placement observation and later in time.',
                 no_rows_dropped=True,original_results_unchanged=True)
    summary['variants']={n:dict(median_relative_range=st.median(x['relative_process_range'] for x in perf if x['variant']==n),max_relative_range=max(x['relative_process_range'] for x in perf if x['variant']==n),cells_over_10pct=sum(x['relative_process_range']>.1 for x in perf if x['variant']==n)) for n in ['plain_cpp','opencv_4.12','direct_5x16','direct_6x16','direct_5x16_panel64','packed_12x8']}
    write(OUT/'forensic_summary.json',summary)
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
