#!/usr/bin/env python3
"""Offline analysis of preserved ECE data. Never imports or loads native kernels."""
import collections
import csv
import hashlib
import itertools
import json
import math
import re
import shutil
import statistics as st
from pathlib import Path

R = Path(__file__).resolve().parents[1]
TAG = 'suite-target-20261029T024716Z'
B = R / 'results/collected' / TAG
RAW = B / 'results/raw' / TAG
OUT = R / 'results/analysis' / TAG
P = R / 'results/processed'

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def read(p):
    return json.loads(p.read_text())

def save(p, x):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(x, indent=2) + '\n')

def table(p, rows):
    with p.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    archive = R / 'results' / (TAG + '.tar.gz')
    assert sha(archive) == archive.with_suffix('.gz.sha256').read_text().split()[0]
    audit = read(archive.with_suffix('.gz.evidence-audit.json'))
    for name, digest in audit['evidence_sha256'].items():
        assert sha(RAW / name) == digest, name
    ids = read(RAW / 'artifact_identities.json')
    for name, digest in ids.items():
        assert sha(B / name) == digest, name
    assert ids['build/libp2.so'] == audit['binary_sha256']
    v = read(RAW / 'validation.json')
    variants = read(B / 'configs/variants.json')
    names = [x['name'] for x in variants]
    cases = read(R / 'data/cases/cases.json')
    for item in read(B / 'evidence/import_receipt.json')['verified_files']:
        assert sha(R / item['path']) == item['sha256'], item['path']
    synthetic = {(f'synthetic-{C}-{S}-{O}-bias{bias}-rep{rep}', n, 'FP64')
                 for C, S, O in itertools.product([1, 3, 16, 17], [1, 7, 8, 15, 16, 17, 23, 24, 25], [1, 3, 4, 5, 6, 7, 8, 9, 13])
                 for bias in [False, True] for rep in [0, 1] for n in names}
    real = {(c['case_id'], n, ref) for c in cases for n in names + ['opencv_4.12'] for ref in ['FP64', 'captured OpenCV']}
    assert len(v['records']) == 90544
    assert {(x['case'], x['variant'], x['reference']) for x in v['records']} == synthetic | real
    assert all(x['passed'] and x['max_scaled_error'] <= 1 for x in v['records'])
    assert max(x['max_abs'] for x in v['records']) == v['summary']['worst_max_abs']
    assert max(x['max_scaled_error'] for x in v['records']) == v['summary']['worst_scaled_error']
    lp = read(RAW / 'layout_proof.json')
    direct = {x['name'] for x in variants if x['kind'] == 'direct' and not x.get('pressure_control')}
    assert len(lp['records']) == 17000
    assert {(x['case'], x['variant']) for x in lp['records']} == {(c['case_id'], n) for c in cases for n in direct}
    assert all(x['passed'] for x in lp['records'])
    assert lp['summary']['packed_tensor_bytes_per_direct_context'] == lp['summary']['direct_conversion_invocations'] == 0
    replay = read(RAW / 'validation_100.json')
    assert len(replay['records']) == 5000 and replay['summary']['images_per_resolution'] == 100
    expected_replay = {(c['resolution'], i, c['layer_id']) for c in cases if c['image_position'] == 1 for i in range(1, 101)}
    assert {(x['resolution'], x['image'], x['layer']) for x in replay['records']} == expected_replay
    assert all(x['FP64']['passed'] and x['opencv']['passed'] for x in replay['records'])
    assert sha(B / 'results/processed/selection.json') == replay['summary']['selection_sha256']
    assert all(x['variant'] == replay['summary']['selected_variants_by_shape'][next(c['shape_id'] for c in cases if c['resolution'] == x['resolution'] and c['layer_id'] == x['layer'])] for x in replay['records'])
    for d in [v['summary'], lp['summary'], replay['summary'], read(RAW / 'tile_entry_checks.json'), read(RAW / 'diagnostic.json')]:
        assert d['lib_sha256'] == audit['binary_sha256']
    for name in ['guard_pages.log', 'sanitizers.log']:
        text = (RAW / name).read_text()
        assert 'PASS: 64116 optimized-library calls across 411 shapes;' in text
        assert not any(e in text for e in ['runtime error:', 'ERROR: AddressSanitizer', 'ERROR: LeakSanitizer'])

    representatives = {}
    for c in cases:
        if c['image_position'] == 1:
            representatives.setdefault(c['shape_id'], c)
    expected = {c['case_id'] for c in representatives.values()}
    assert len(expected) == 35
    all_names = names + ['opencv_4.12', 'packed_4x8_prepared', 'packed_12x8_prepared', 'input_pack_only', 'output_unpack_only']
    groups = collections.defaultdict(list)
    samples, envs = [], []
    for i in range(1, 4):
        env = read(RAW / f'repeat-{i}/environment.json'); envs.append(env)
        assert env['affinity'] == [4] and env['host'] == 'ece006.ece.local.cmu.edu'
        assert env['baseline_configuration'] == 'verified-source-matched-compiler'
        for path, digest in env['source_hashes'].items():
            source = B / path
            if not source.exists() and path.startswith('data/'):
                source = R / path
            assert sha(source) == digest, path
        rows = [json.loads(l) for l in (RAW / f'repeat-{i}/samples.jsonl').read_text().splitlines()]
        assert len(rows) == 10780
        assert {(x['case_id'], x['variant'], x['batch']) for x in rows} == {(c, n, j) for c in expected for n in all_names for j in range(7)}
        for x in rows:
            assert x['elapsed_ns'] > 0 and x['iterations'] > 0
            assert math.isclose(x['ns_per_call'], x['elapsed_ns'] / x['iterations'], rel_tol=1e-12)
            assert x['useful_flops'] == (0 if x['boundary'] == 'conversion' else 2*x['C']*x['S']*x['O'])
            if x['core_cycles_user'] is not None:
                assert x['counter_running_ratio'] >= .99
                if x['boundary'] != 'conversion':
                    assert math.isclose(x['useful_flops_per_user_core_cycle'], x['useful_flops']*x['iterations']/x['core_cycles_user'], rel_tol=1e-12)
            groups[x['case_id'], x['variant'], i].append(x)
        samples.extend(rows)
    for key in ['lib_sha256', 'source_hashes', 'baseline_loaded_libraries', 'opencv_build', 'build_command', 'protocol']:
        assert all(e[key] == envs[0][key] for e in envs)
    baseline_dnn = B / 'build/baseline/libopencv_dnn.so.4.12.0'
    dnn_hash = next(h for p, h in envs[0]['baseline_loaded_libraries'].items() if Path(p).name == baseline_dnn.name)
    assert sha(baseline_dnn) == dnn_hash
    perf, by = [], {}
    for c, n in sorted({(x['case_id'], x['variant']) for x in samples}):
        proc = [st.median(x['ns_per_call'] for x in groups[c, n, i]) for i in range(1, 4)]
        t = st.median(proc); x = groups[c, n, 1][0]
        cycles = [y['useful_flops_per_user_core_cycle'] for i in range(1, 4) for y in groups[c, n, i] if y['useful_flops_per_user_core_cycle'] is not None]
        row = dict(case_id=c, shape_id=x['shape_id'], C=x['C'], S=x['S'], O=x['O'], variant=n, boundary=x['boundary'],
                   median_ns=t, min_process_median_ns=min(proc), max_process_median_ns=max(proc), relative_process_range=(max(proc)-min(proc))/t,
                   useful_GFLOPs=x['useful_flops']/t, useful_flops_per_user_core_cycle=st.median(cycles) if cycles else None,
                   process_1_median_ns=proc[0], process_2_median_ns=proc[1], process_3_median_ns=proc[2])
        by[c,n] = row; perf.append(row)
    archived = list(csv.DictReader((B / 'results/processed/performance.csv').open()))
    for row in archived:
        for key in ['median_ns','relative_process_range','useful_GFLOPs','useful_flops_per_user_core_cycle']:
            if row[key] == '':
                assert by[row['case_id'],row['variant']][key] is None
                continue
            assert math.isclose(float(row[key]), by[row['case_id'],row['variant']][key], rel_tol=1e-12)
    table(P / 'performance_recomputed.csv', perf)
    for f in ['performance.csv', 'selection.json', 'workloads.csv', 'tile_model.csv']:
        shutil.copy2(B / 'results/processed' / f, P / f)
    (R/'report/generated/figures').mkdir(parents=True, exist_ok=True)
    for f in (B/'figures').iterdir():
        if f.is_file():shutil.copy2(f,R/'report/generated/figures'/f.name)
    (R/'results/latest_target.txt').write_text(str(RAW.relative_to(R))+'\n')

    def comparison(c, a, z):
        x, y = by[c,a], by[c,z]
        gap = max(x['median_ns'], y['median_ns']) / min(x['median_ns'], y['median_ns']) - 1
        threshold = max(.02,x['relative_process_range'],y['relative_process_range'])
        return dict(case_id=c,C=x['C'],S=x['S'],O=x['O'],variant_a=a,variant_b=z,
                    a_ns=x['median_ns'],b_ns=y['median_ns'],a_min_ns=x['min_process_median_ns'],a_max_ns=x['max_process_median_ns'],
                    b_min_ns=y['min_process_median_ns'],b_max_ns=y['max_process_median_ns'],a_over_b=x['median_ns']/y['median_ns'],
                    a_relative_range=x['relative_process_range'],b_relative_range=y['relative_process_range'],threshold=threshold,
                    decision='tie' if gap<=threshold else a if x['median_ns']<y['median_ns'] else z)
    pair = [comparison(c,'direct_5x16','direct_6x16') for c in sorted(expected)]
    for row in pair:row.update(O_mod_5=row['O']%5,O_mod_6=row['O']%6,S_mod_16=row['S']%16)
    table(P/'comparison_5x16_6x16.csv',pair)
    pairs=[('direct_5x16','direct_5x16_panel64'),('direct_5x16','direct_5x16_panel256'),('direct_5x16_panel64','direct_5x16_panel256'),
           ('packed_4x8','packed_12x8'),('direct_5x16','nofma_5x16'),('direct_4x24','nofma_4x24'),('direct_6x16','direct_4x24')]
    comparisons=[comparison(c,a,z) for a,z in pairs for c in sorted(expected)]
    table(P/'controlled_comparisons.csv',comparisons)
    layouts=[]
    for c in sorted(expected):
        dn=min((by[c,d['name']] for d in variants if d['kind']=='direct'),key=lambda x:x['median_ns'])['variant']
        pn=min(['packed_4x8','packed_12x8'],key=lambda n:by[c,n]['median_ns'])
        row=comparison(c,dn,pn)
        row['phase_sum_over_packed_public']=(by[c,'input_pack_only']['median_ns']+by[c,'output_unpack_only']['median_ns'])/by[c,pn]['median_ns']
        row['prepared_packed_ns']=by[c,pn+'_prepared']['median_ns']
        layouts.append(row)
    table(P/'layout_comparison.csv',layouts)

    dis=(B/'build/libp2.disassembly.txt').read_text(); fnmeta={d['function']:d for d in variants if d['kind']=='direct'}
    fnmeta.update({f'packed_{p}':dict(accumulators=p,minimum_live_YMM=p+2,fused=True) for p in [4,12]})
    original={d['function']:d for d in read(RAW/'assembly.json')['records']};loops=[]
    for name,d in fnmeta.items():
        match=re.search(r'^[0-9a-f]+ <'+name+r'>:\n.*?(?=\n[0-9a-f]+ <|\Z)',dis,re.M|re.S)
        assert match,name
        ins=[(int(m[1],16),m[2]) for m in re.finditer(r'^\s*([0-9a-f]+):\s*\t(.+)$',match[0],re.M)]
        candidates=[]
        for j,(addr,s) in enumerate(ins):
            jump=re.match(r'j(?!mp)\w+\s+([0-9a-f]+)\b',s)
            if not jump:continue
            dest=int(jump[1],16)
            if dest>=addr:continue
            seq=[(a,t) for a,t in ins[:j+1] if a>=dest]
            count=sum(t.startswith(('vfmadd','vmulps','vaddps')) for _,t in seq)
            if count:candidates.append((count,-len(seq),seq))
        _,_,seq=max(candidates,key=lambda x:x[:2]);text='\n'.join(s for _,s in seq)
        ops=collections.Counter(s.split()[0] for _,s in seq)
        loads=[s for _,s in seq if '[' in s and not s.startswith(('lea','nop','data16')) and not (s.startswith(('vmov','mov')) and '[' in s.split(',')[0])]
        vfma=sum(n for op,n in ops.items() if op.startswith('vfmadd'))
        assert vfma==d['accumulators'] if d['fused'] else vfma==0 and ops['vmulps']==ops['vaddps']==d['accumulators']
        assert not any(s.startswith('call') for _,s in seq)
        stack_vector=[s for _,s in seq if re.search(r'\[(?:rsp|rbp)',s) and re.search(r'\b[xy]mm\d+',s)]
        assert not stack_vector,name
        model=max(d['accumulators']/2,5,len(loads)/2) if d['fused'] else None
        row=dict(function=name,loop_start=hex(seq[0][0]),loop_branch=hex(seq[-1][0]),instructions=len(seq),
                 fma=vfma,multiply=ops['vmulps'],add=ops['vaddps'],YMM_count=len(set(re.findall(r'\bymm\d+',text))),
                 modeled_source_YMM=d['minimum_live_YMM'],memory_read_instructions=len(loads),memory_arithmetic_instructions=sum('[' in s and s.startswith(('vfmadd','vmulps')) for _,s in seq),
                 vector_stack_accesses=len(stack_vector),scalar_stack_reads=sum(bool(re.search(r'\[(?:rsp|rbp)',s)) for s in loads),
                 lower_bound_cycles_per_k=model,upper_bound_flops_per_cycle=16*d['accumulators']/model if model else None,
                 archived_checker_instructions=original[name]['instruction_count'],archived_checker_includes_ret=any(s=='ret' for s in original[name]['steady_state_instructions']))
        loops.append(row)
        (OUT/(name+'.disassembly.txt')).write_text(match[0])
        save(OUT/(name+'.loop.json'),{'binary_sha256':audit['binary_sha256'],'loop':row,'instructions':[dict(address=hex(a),instruction=s) for a,s in seq]})
    table(P/'native_assembly_review.csv',loops)
    loopby={x['function']:x for x in loops}
    groups=collections.defaultdict(list)
    for x in v['records']:groups[x['variant'],x['reference']].append(x)
    errors=[dict(variant=n,reference=ref,checks=len(xs),max_abs=max(x['max_abs'] for x in xs),max_scaled_error=max(x['max_scaled_error'] for x in xs)) for (n,ref),xs in sorted(groups.items())]
    table(P/'numerical_errors.csv',errors)
    summary={'run':TAG,'archive_sha256':sha(archive),'binary_sha256':audit['binary_sha256'],'baseline_dnn_sha256':dnn_hash,
             'audit_hashes_verified':True,'input_receipt_hashes_verified':True,'timing_rows':len(samples),'valid_cycle_rows':sum(x['core_cycles_user'] is not None for x in samples),
             'minimum_batch_ms':min(x['elapsed_ns']/1e6 for x in samples),'batches_under_20ms':sum(x['elapsed_ns']<20e6 for x in samples),
             'pair_5x16_6x16':dict(collections.Counter(x['decision'] for x in pair)),
             'controlled_comparisons':{a+' vs '+z:dict(collections.Counter(x['decision'] for x in comparisons if x['variant_a']==a and x['variant_b']==z)) for a,z in pairs},
             'layout_counts':dict(collections.Counter('tie' if x['decision']=='tie' else 'packed' if x['decision'].startswith('packed') else 'direct' for x in layouts)),
             'validation_summary':v['summary'],'replay_maxima':{ref:dict(max_abs=max(x[ref]['max_abs'] for x in replay['records']),max_scaled_error=max(x[ref]['max_scaled_error'] for x in replay['records'])) for ref in ['FP64','opencv']},
             'elapsed_s':read(RAW/'complete.json')['elapsed_s'],'locked_policy_counts':dict(collections.Counter(replay['summary']['selected_variants_by_shape'].values())),
             'limitations':['No continuous effective-frequency or sibling-occupancy measurement','No new independent timing processes beyond the three archived ones','Exact tile diagnostics include ctypes/init/store overhead','Only the first representative baseline shape was traced','No candidate substitution into the full detector or detection-quality validation']}
    for n in all_names:
        xs=[x for x in perf if x['variant']==n]
        summary.setdefault('variant_summary',{})[n]=dict(min_GFLOPs=min(x['useful_GFLOPs'] for x in xs),max_GFLOPs=max(x['useful_GFLOPs'] for x in xs),
            min_flops_user_cycle=min(x['useful_flops_per_user_core_cycle'] for x in xs if x['useful_flops_per_user_core_cycle'] is not None) if xs[0]['useful_flops_per_user_core_cycle'] else None,
            max_flops_user_cycle=max(x['useful_flops_per_user_core_cycle'] for x in xs if x['useful_flops_per_user_core_cycle'] is not None) if xs[0]['useful_flops_per_user_core_cycle'] else None,
            median_relative_range=st.median(x['relative_process_range'] for x in xs),max_relative_range=max(x['relative_process_range'] for x in xs))
    save(OUT/'analysis_summary.json',summary)
    print(json.dumps({k:v for k,v in summary.items() if k!='variant_summary'},indent=2))

if __name__ == '__main__':
    main()
