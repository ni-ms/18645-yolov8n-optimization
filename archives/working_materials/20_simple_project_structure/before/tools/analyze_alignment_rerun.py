#!/usr/bin/env python3
"""Offline review of a returned alignment rerun. Standard library; no native imports.

Does not execute, select or validate a new kernel policy. Synthetic self-checks
exercise analysis logic only and never create measurement evidence.
"""
import argparse
import collections
import csv
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import shutil
import statistics as st
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
COPY_BASES = ['direct_5x16', 'direct_6x16', 'direct_5x16_panel64']


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


class Bundle:
    """Read a run directory or a checksum-verified tar without extraction."""
    def __init__(self, path, checksum=None):
        self.path = Path(path).resolve()
        self.tar = None
        self.archive_sha256 = None
        if self.path.is_dir():
            self.name = self.path.name
            require((self.path / 'run_config.json').is_file(), 'Choose the raw run directory, not its collected parent.')
            return
        sidecar = Path(checksum) if checksum else Path(str(self.path)+'.sha256')
        fields = sidecar.read_text().strip().split()
        require(len(fields) == 2 and fields[1].lstrip('*') == self.path.name, 'Checksum sidecar must identify this archive.')
        self.archive_sha256 = digest(self.path)
        require(fields[0].lower() == self.archive_sha256, 'Archive checksum mismatch.')
        self.tar = tarfile.open(self.path, 'r:*')
        self.members = {}
        roots = set()
        for member in self.tar:
            p = PurePosixPath(member.name)
            require(not p.is_absolute() and '..' not in p.parts, 'Unsafe archive member: '+member.name)
            require(member.isdir() or member.isfile(), 'Archive links/special members are not accepted: '+member.name)
            require(member.name not in self.members, 'Duplicate archive member: '+member.name)
            self.members[member.name] = member
            if member.isfile() and p.name == 'run_config.json':
                roots.add(str(p.parent))
        require(len(roots) == 1, 'Expected exactly one archived run_config.json.')
        self.prefix = roots.pop()
        require(len(PurePosixPath(self.prefix).parts) == 3 and self.prefix.startswith(('results/raw/alignment-rerun-', 'results/raw/alignment-resume-smoke-')), 'Unexpected archive run path.')
        self.name = PurePosixPath(self.prefix).name
        require(all(name == self.prefix or name.startswith(self.prefix+'/') for name in self.members), 'Archive contains files outside its run directory.')

    def read(self, relative):
        p = PurePosixPath(relative)
        require(not p.is_absolute() and '..' not in p.parts, 'Unsafe requested path.')
        if self.tar:
            name = self.prefix+'/'+relative
            require(name in self.members and self.members[name].isfile(), 'Missing archived file: '+relative)
            return self.tar.extractfile(self.members[name]).read()
        path = self.path / relative
        require(path.is_file() and not path.is_symlink(), 'Missing file or unsupported symbolic link: '+relative)
        return path.read_bytes()

    def json(self, relative):
        return json.loads(self.read(relative))

    def rows(self, relative):
        return [json.loads(line) for line in self.read(relative).decode().splitlines() if line.strip()]

    def close(self):
        if self.tar:
            self.tar.close()


def dimensions(case):
    batch, c, h, w, o = map(int, case['shape_id'].split('x'))
    require(batch == 1 and min(c, h, w, o) > 0, 'Invalid case dimensions.')
    return c, h*w, o


def boundary(name):
    return ('conversion' if name.endswith('_only') else 'prepared' if name.endswith('_prepared') else
            'public_with_alignment_copy' if name.endswith('_aligned_copy') else 'public')


def finite(value, positive=False):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and (value > 0 if positive else value >= 0)


def validate_samples(rows, config, repeat):
    cases = {c['case_id']: c for c in config['cases']}
    names = config['operation_names']
    expected = {(cid, off, name, batch) for cid in cases for off in [0, 16] for name in names for batch in range(7)}
    accepted, attempts = {}, collections.defaultdict(list)
    for row in rows:
        key = (row['case_id'], row['input_offset'], row['variant'], row['batch'])
        require(key in expected, 'Unexpected timing cell: '+str(key))
        require(row['repeat'] == repeat and row['output_offset'] == 0, 'Repeat/output placement mismatch.')
        c, s, o = dimensions(cases[row['case_id']])
        require((row['C'], row['S'], row['O']) == (c, s, o) and row['shape_id'] == cases[row['case_id']]['shape_id'], 'Shape mismatch.')
        require(row['boundary'] == boundary(row['variant']), 'Operation boundary mismatch.')
        copy = row['variant'].endswith('_aligned_copy')
        require(row['recurring_external_copy_calls_per_operation'] == int(copy), 'Recurring-copy count mismatch.')
        require(row['useful_flops'] == (0 if row['boundary'] == 'conversion' else 2*c*s*o), 'Useful FLOP count mismatch.')
        require(type(row['iterations']) is int and row['iterations'] > 0, 'Invalid iteration count.')
        require(finite(row['elapsed_ns'], True) and finite(row['ns_per_call'], True), 'Invalid/non-finite duration.')
        require(math.isclose(row['ns_per_call'], row['elapsed_ns']/row['iterations'], rel_tol=1e-12), 'Per-call arithmetic mismatch.')
        require(type(row['accepted_duration']) is bool and row['accepted_duration'] == (row['elapsed_ns'] >= 50e6), 'Accepted-duration flag/floor mismatch.')
        require(type(row['duration_attempt']) is int and 0 <= row['duration_attempt'] < 4, 'Invalid duration-attempt number.')
        require(finite(row['thread_cpu_ns']) and row['possible_descheduling'] == (row['thread_cpu_ns'] < .98*row['elapsed_ns']), 'Thread-time diagnostic mismatch.')
        require(all(finite(row[k]) for k in ['major_faults', 'minor_faults', 'voluntary_context_switches', 'involuntary_context_switches']), 'Invalid resource counters.')
        cycles, ratio = row['core_cycles_user'], row['counter_running_ratio']
        require((cycles is None and ratio is None) or (finite(cycles, True) and finite(ratio, True) and ratio <= 1.001), 'Malformed cycle-counter pair.')
        attempts[key].append(row['duration_attempt'])
        if row['accepted_duration']:
            require(key not in accepted, 'Duplicate accepted row: '+str(key))
            accepted[key] = row
    require(set(accepted) == expected, 'Missing accepted rows: '+str(len(expected-set(accepted))))
    for key, attempt_ids in attempts.items():
        winner = accepted[key]['duration_attempt']
        require(sorted(attempt_ids) == list(range(winner+1)), 'Missing/duplicate/post-success duration attempt: '+str(key))
    return list(accepted.values())


def decision(a, b):
    threshold = max(.02, a['relative_process_range'], b['relative_process_range'])
    gap = max(a['median_ns'], b['median_ns'])/min(a['median_ns'], b['median_ns'])-1
    return ('tie' if gap <= threshold else a['variant'] if a['median_ns'] < b['median_ns'] else b['variant']), threshold


def summarize(accepted, config):
    groups = collections.defaultdict(list)
    for row in accepted:
        groups[row['case_id'], row['input_offset'], row['variant'], row['repeat']].append(row)
    perf, process = [], []
    for case in config['cases']:
        c, s, o = dimensions(case)
        for off in [0, 16]:
            for name in config['operation_names']:
                xs = [groups[case['case_id'], off, name, i] for i in range(1, 4)]
                medians = [st.median(r['ns_per_call'] for r in rows) for rows in xs]
                cycle_groups = [[r['core_cycles_user']/r['iterations'] for r in rows if r['core_cycles_user'] is not None and r['counter_running_ratio'] >= .99] for rows in xs]
                valid = sum(map(len, cycle_groups))
                cycle = st.median(st.median(values) for values in cycle_groups) if valid == 21 else None
                center = st.median(medians)
                rows = sum(xs, [])
                perf.append(dict(case_id=case['case_id'], shape_id=case['shape_id'], C=c, S=s, O=o,
                                 input_offset=off, output_offset=0, variant=name, boundary=boundary(name),
                                 median_ns=center, min_process_median_ns=min(medians), max_process_median_ns=max(medians),
                                 process_medians_ns=json.dumps(medians),
                                 relative_process_range=(max(medians)-min(medians))/center,
                                 median_user_cycles_per_call=cycle, cycle_valid_rows=valid,
                                 useful_GFLOPs=rows[0]['useful_flops']/center,
                                 useful_flops_per_user_core_cycle=rows[0]['useful_flops']/cycle if cycle else None,
                                 possible_descheduling_rows=sum(r['possible_descheduling'] for r in rows),
                                 major_faults=sum(r['major_faults'] for r in rows)))
                for i, values in enumerate(xs):
                    process.append(dict(case_id=case['case_id'], input_offset=off, variant=name, repeat=i+1,
                                        median_ns=medians[i], median_user_cycles_per_call=st.median(cycle_groups[i]) if len(cycle_groups[i]) == 7 else None))
    return perf, process


def comparisons(perf, config, allocations):
    by = {(r['case_id'], r['input_offset'], r['variant']): r for r in perf}
    pairs = [('5x16_vs_6x16', 'direct_5x16', 'direct_6x16'),
             ('6x16_vs_4x24', 'direct_6x16', 'direct_4x24'),
             ('packed12_vs_packed4', 'packed_12x8', 'packed_4x8'),
             ('output_major_vs_panel64', 'direct_5x16', 'direct_5x16_panel64'),
             ('output_major_vs_panel256', 'direct_5x16', 'direct_5x16_panel256'),
             ('panel64_vs_panel256', 'direct_5x16_panel64', 'direct_5x16_panel256'),
             ('fused_vs_separate_5x16', 'direct_5x16', 'nofma_5x16'),
             ('fused_vs_separate_4x24', 'direct_4x24', 'nofma_4x24')]
    pairs += [('raw_vs_aligned_copy', n, n+'_aligned_copy') for n in COPY_BASES]
    candidates = [n for n in config['public_operation_names'] if n not in ['plain_cpp', 'opencv_4.12']]
    pair_rows, selections, placement = [], [], []
    for case in config['cases']:
        cid = case['case_id']
        for off in [0, 16]:
            choice = [by[cid, off, n] for n in candidates]
            fastest = min(choice, key=lambda x: x['median_ns'])
            tied = [r['variant'] for r in choice if decision(r, fastest)[0] == 'tie']
            direct = min((r for r in choice if not r['variant'].startswith('packed')), key=lambda r: r['median_ns'])
            packed = min((r for r in choice if r['variant'].startswith('packed')), key=lambda r: r['median_ns'])
            selections.append(dict(case_id=cid, input_offset=off, lowest_observed_variant=fastest['variant'],
                                   lowest_observed_ns=fastest['median_ns'], tied_variants_json=json.dumps(tied),
                                   lowest_id_tied_variant=tied[0], best_direct=direct['variant'], best_packed=packed['variant'],
                                   recommendation='Descriptive tested-placement tie set; no new policy selected or replayed.'))
            all_pairs = pairs + [('best_direct_vs_best_packed', direct['variant'], packed['variant'])]
            for label, first, second in all_pairs:
                a, b = by[cid, off, first], by[cid, off, second]
                win, threshold = decision(a, b)
                pair_rows.append(dict(case_id=cid, input_offset=off, comparison=label, first=first, second=second,
                                      first_ns=a['median_ns'], second_ns=b['median_ns'], second_over_first=b['median_ns']/a['median_ns'],
                                      threshold=threshold, decision=win,
                                      copy_scratch_logical_bytes=allocations[cid]['copy_scratch_logical_bytes'] if label == 'raw_vs_aligned_copy' else '',
                                      copy_scratch_backing_bytes=allocations[cid]['copy_scratch_backing_bytes'] if label == 'raw_vs_aligned_copy' else ''))
        for name in config['operation_names']:
            a, b = by[cid, 0, name], by[cid, 16, name]
            win, threshold = decision(a, b)
            placement.append(dict(case_id=cid, variant=name, offset0_ns=a['median_ns'], offset16_ns=b['median_ns'],
                                  offset16_over_offset0=b['median_ns']/a['median_ns'], threshold=threshold,
                                  decision='tie' if win == 'tie' else 'offset0' if a['median_ns'] < b['median_ns'] else 'offset16'))
    return pair_rows, selections, placement


def verify_recovery(bundle, top, host):
    recovery = bundle.json('recovery.json')
    source = recovery['source_attempt']
    require(top['scope'] == 'smoke' and top['source_attempt'] == source and Path(source).name.startswith('alignment-rerun-smoke-'), 'Recovery source/scope mismatch.')
    require(recovery['completed_repeats_reused'] == [1, 2] and recovery['new_repeat'] == 3 and recovery['old_attempt_modified'] is False and recovery['old_regression_checks_reused'] is True, 'Unsupported recovery policy.')
    require(recovery['cpu'] == host['cpu'] and recovery['siblings'] == host['siblings'] and 1 <= recovery['maximum_controller_wait_minutes'] <= 120, 'Recovery core/wait policy mismatch.')
    failure = bundle.json('prior-failure.json')
    require('Selected CPU/SMT sibling stayed busy' in failure['error'], 'Recovery was not a pre-launch quiet-core timeout.')
    require(bundle.read('recovery_driver.py') == (ROOT/'archives/experiments/04_alignment_smoke/preparation/recovery/resume_alignment.py').read_bytes(), 'Recovery driver differs from the reviewed local driver.')
    hashes = bundle.json('source_attempt_hashes.json')
    require(all(n in hashes for n in ['failure.json', 'run_config.json', 'stages.json', 'validation.json', 'layout_proof.json', 'repeat-1/samples.jsonl', 'repeat-2/samples.jsonl']), 'Recovery source manifest is incomplete.')
    require('complete.json' not in hashes and not any(n.startswith('repeat-3') for n in hashes), 'Recovery manifest includes an already-started/completed third process.')
    renamed = {'failure.json', 'console.log', 'quiet_windows.jsonl', 'core_activity.jsonl'}
    for name, expected in hashes.items():
        p = PurePosixPath(name)
        require(not p.is_absolute() and '..' not in p.parts, 'Unsafe recovery source-manifest path.')
        current = 'prior-'+name if name in renamed else name
        require(hashlib.sha256(bundle.read(current)).hexdigest() == expected, 'Reused source-attempt bytes changed: '+name)
    return dict(source_attempt=source, reused_repeats=[1, 2], new_repeat=3,
                reused_file_hashes_verified=len(hashes), original_attempt_not_modified_recorded=True)


def verify_bundle(bundle, prepared):
    config = bundle.json('run_config.json')
    for key, value in prepared.items():
        if key != 'cases':
            require(config.get(key) == value, 'Prepared configuration changed: '+key)
    scope = config.get('scope')
    expected_cases = prepared['cases'] if scope == 'full' else [c for c in prepared['cases'] if c['case_id'] == 's320-i001-n121']
    require(scope in ['smoke', 'full'] and config['cases'] == expected_cases, 'Unexpected scope/case selection.')
    top = bundle.json('complete.json')
    stages = bundle.json('stages.json')
    require(top['passed'] is True and top['original_results_replaced'] is False and top['scope'] == scope and top['stages'] == stages, 'Incomplete/changed top-level completion record.')
    require([s['name'] for s in stages] == ['guard_pages', 'sanitizers', 'numerical', 'zero_packing'] and all(s['exit_code'] == 0 for s in stages), 'Required regression stage missing/failed.')
    host = bundle.json('host.json')
    if top.get('recovery') is True:
        require(bundle.name.startswith('alignment-resume-smoke-'), 'Recovered run has an unexpected name.')
        bundle.recovery_provenance = verify_recovery(bundle, top, host)
    else:
        require(bundle.name.startswith('alignment-rerun-'), 'Normal run has an unexpected name.')
        bundle.recovery_provenance = None
    for name in ['guard_pages', 'sanitizers']:
        require('PASS: 64116 optimized-library calls across 411 shapes' in bundle.read(name+'.log').decode(), name+' coverage not confirmed.')
    validation = bundle.json('validation.json')['summary']
    require(validation['passed'] is True and validation['checks'] == 90544 and validation['real_cases'] == 500 and validation['lib_sha256'] == config['binary_sha256'], 'Numerical regression identity/coverage mismatch.')
    proof = bundle.json('layout_proof.json')['summary']
    require(proof['passed'] is True and proof['cases'] == 500 and proof['checks'] == 17000 and proof['packed_tensor_bytes_per_direct_context'] == 0 and proof['direct_conversion_invocations'] == 0 and proof['lib_sha256'] == config['binary_sha256'], 'Zero-packing regression mismatch.')
    for path, expected in config['timing_helper_hashes'].items():
        require(hashlib.sha256(bundle.read('driver_sources/'+path)).hexdigest() == expected, 'Archived driver hash mismatch: '+path)
    require(json.loads(bundle.read('driver_sources/configs/alignment_rerun.json')) == prepared, 'Archived prepared configuration mismatch.')
    accepted, all_rows, fingerprints, allocations = [], [], [], {}
    for repeat in range(1, 4):
        prefix = f'repeat-{repeat}/'
        env = bundle.json(prefix+'environment.json')
        require(env['lib_sha256'] == config['binary_sha256'] and env['protocol'] == config['protocol'], 'Worker binary/protocol mismatch.')
        require(env['host'].split('.')[0] == 'ece006' and env['platform'].startswith('Linux-'), 'Worker target mismatch.')
        require(env['affinity'] == [host['cpu']], 'Worker CPU differs from the recorded host/controller CPU.')
        for path, expected in config['compiled_source_hashes'].items():
            require(env['source_hashes'].get(path) == expected, 'Worker compiled source identity mismatch: '+path)
        baseline = {}
        for path, expected in config['baseline_library_hashes'].items():
            matches = [v for k, v in env['baseline_loaded_libraries'].items() if k == path or k.endswith('/'+path)]
            require(matches == [expected], 'Worker baseline identity mismatch: '+path)
            baseline[path] = matches[0]
        require(len(baseline) == len(env['baseline_loaded_libraries']), 'Unexpected extra baseline library.')
        fingerprints.append(json.dumps({k: env[k] for k in ['lib_sha256', 'baseline_loaded_libraries', 'source_hashes', 'affinity', 'protocol']}, sort_keys=True))
        checks = bundle.json(prefix+'output_checks.json')
        streamed = bundle.rows(prefix+'output_checks.jsonl')
        require(checks['passed'] is True and checks['records'] == streamed, 'Output-check summary/stream mismatch.')
        expected_checks = {(c['case_id'], off, n, stage) for c in config['cases'] for off in [0, 16] for n in config['operation_names'] if n != 'input_pack_only' for stage in ['before', 'after']}
        check_keys = [(r['case_id'], r['input_offset'], r['variant'], r['stage']) for r in streamed]
        require(len(check_keys) == len(expected_checks) and set(check_keys) == expected_checks and all(r['passed'] is True and finite(r['max_scaled_error']) and r['max_scaled_error'] <= 1 for r in streamed), 'Missing/duplicate/failed output checks.')
        rows = bundle.rows(prefix+'samples.jsonl')
        current = validate_samples(rows, config, repeat)
        worker = bundle.json(prefix+'complete.json')
        require(worker['passed'] is True and worker['accepted_rows'] == len(current) and worker['short_attempts_retained'] == len(rows)-len(current) and worker['output_checks_passed'] == len(streamed), 'Worker completion counts mismatch.')
        for case in config['cases']:
            cid = case['case_id']; c, s, o = dimensions(case)
            a = bundle.json(prefix+cid+'-allocation.json')
            require((a['case_id'], a['C'], a['S'], a['O']) == (cid, c, s, o), 'Allocation shape mismatch.')
            require(a['same_contexts_and_backings_for_both_input_offsets'] is True and a['input_channel_stride_bytes'] == 4*s and a['output_offset'] == 0 and a['copy_scratch_offset'] == 0, 'Allocation control mismatch.')
            v0, v16 = a['input_views']['0'], a['input_views']['16']
            require(int(v0['address'], 16)%64 == v0['mod64'] == 0 and int(v16['address'], 16)%64 == v16['mod64'] == 16 and int(v16['address'], 16)-int(v0['address'], 16) == 16, 'Input view placement mismatch.')
            require(int(a['output_address'], 16)%64 == 0 and int(a['copy_address'], 16)%64 == 0 and a['copy_scratch_logical_bytes'] == 4*c*s and a['copy_scratch_backing_bytes'] == 4*(c*s+32), 'Output/copy placement or scratch mismatch.')
            allocations[cid] = a
        accepted.extend(current); all_rows.extend(rows)
    require(len(set(fingerprints)) == 1, 'Build/source/baseline/CPU/protocol changed between workers.')
    return config, accepted, all_rows, allocations


def write_csv(path, rows):
    with path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)


def check_published(bundle, perf, pairs, accepted, all_rows):
    rows = list(csv.DictReader(io.StringIO(bundle.read('performance.csv').decode())))
    by = {(r['case_id'], str(r['input_offset']), r['variant']): r for r in perf}
    require(len(rows) == len(by), 'Published performance row count mismatch.')
    require(len({(r['case_id'], r['input_offset'], r['variant']) for r in rows}) == len(rows), 'Published performance contains duplicate keys.')
    for row in rows:
        item = by[row['case_id'], row['input_offset'], row['variant']]
        require(int(row['output_offset']) == 0 and row['boundary'] == item['boundary'], 'Published placement/boundary mismatch.')
        published_medians, raw_medians = json.loads(row['process_medians_ns']), json.loads(item['process_medians_ns'])
        require(len(published_medians) == 3 and all(math.isclose(a, b, rel_tol=1e-10) for a, b in zip(published_medians, raw_medians)), 'Published process medians differ from raw samples.')
        for key in ['median_ns', 'relative_process_range', 'useful_GFLOPs', 'median_user_cycles_per_call']:
            require((row[key] == '' and item[key] is None) or (item[key] is not None and math.isclose(float(row[key]), item[key], rel_tol=1e-10, abs_tol=1e-9)), 'Published performance differs from raw samples: '+key)
        for key in ['cycle_valid_rows', 'possible_descheduling_rows', 'major_faults']:
            require(int(row[key]) == item[key], 'Published diagnostic mismatch: '+key)
    published = list(csv.DictReader(io.StringIO(bundle.read('comparisons.csv').decode())))
    original_labels = {'5x16_vs_6x16', 'output_major_vs_panel64', 'raw_vs_aligned_copy'}
    expected = {(r['case_id'], str(r['input_offset']), r['comparison'], r['first'], r['second']): r for r in pairs if r['comparison'] in original_labels}
    require(len(published) == len(expected), 'Published comparison row count mismatch.')
    keys = []
    for row in published:
        key = (row['case_id'], row['input_offset'], row['comparison'], row['first'], row['second']); keys.append(key)
        require(key in expected and row['decision'] == expected[key]['decision'], 'Published comparison decision mismatch.')
        for column in ['first_ns', 'second_ns', 'second_over_first', 'threshold']:
            require(math.isclose(float(row[column]), expected[key][column], rel_tol=1e-10), 'Published comparison numeric mismatch: '+column)
    require(len(set(keys)) == len(keys), 'Published duplicate comparison.')
    summary = bundle.json('summary.json')
    require(summary['passed'] is True and summary['accepted_rows'] == len(accepted) and summary['short_attempts_retained'] == len(all_rows)-len(accepted) and summary['original_results_replaced'] is False, 'Published summary count/status mismatch.')
    require(summary['cases'] == len({r['case_id'] for r in perf}) and summary['operations'] == len({r['variant'] for r in perf}), 'Published matrix dimensions mismatch.')
    require(summary['public_cells_over_10pct'] == sum(r['relative_process_range'] > .10 and r['boundary'].startswith('public') for r in perf), 'Published variability count mismatch.')
    expected_decisions = {str(off): dict(collections.Counter(r['decision'] for r in pairs if r['input_offset'] == off and r['comparison'] == '5x16_vs_6x16')) for off in [0, 16]}
    require(summary['pair_decisions_by_input_offset'] == expected_decisions, 'Published placement-stratified decisions mismatch.')


def synthetic_bundle_checks(folder, config, rows, perf):
    """Full schema fixtures live only in a TemporaryDirectory, never results/."""
    prepared = json.loads((ROOT/'configs/alignment_rerun.json').read_text())
    case = config['cases'][0]; cid = case['case_id']; c, s, o = dimensions(case)
    run = folder/'alignment-rerun-smoke-synthetic-only'
    run.mkdir()

    def save(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value)+'\n')

    stages = [dict(name=n, exit_code=0, seconds=0, argv=['SYNTHETIC ONLY']) for n in ['guard_pages', 'sanitizers', 'numerical', 'zero_packing']]
    save(run/'run_config.json', config); save(run/'stages.json', stages)
    save(run/'host.json', dict(cpu=4, siblings=[4, 24]))
    save(run/'complete.json', dict(passed=True, scope='smoke', stages=stages, original_results_replaced=False))
    save(run/'validation.json', dict(summary=dict(passed=True, checks=90544, real_cases=500, lib_sha256=config['binary_sha256']), records=[]))
    save(run/'layout_proof.json', dict(summary=dict(passed=True, cases=500, checks=17000, packed_tensor_bytes_per_direct_context=0, direct_conversion_invocations=0, lib_sha256=config['binary_sha256']), records=[]))
    for name in ['guard_pages', 'sanitizers']:
        (run/(name+'.log')).write_text('SYNTHETIC ONLY\nPASS: 64116 optimized-library calls across 411 shapes\n')
    for name in config['timing_helper_hashes']:
        path = run/'driver_sources'/name; path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((ROOT/name).read_bytes())
    save(run/'driver_sources/configs/alignment_rerun.json', prepared)
    allocation = dict(case_id=cid, C=c, S=s, O=o, same_contexts_and_backings_for_both_input_offsets=True,
                      input_channel_stride_bytes=4*s, output_offset=0, copy_scratch_offset=0,
                      input_views={'0': dict(address='0x1000', mod64=0), '16': dict(address='0x1010', mod64=16)},
                      output_address='0x2000', copy_address='0x3000', copy_scratch_logical_bytes=4*c*s,
                      copy_scratch_backing_bytes=4*(c*s+32))
    for repeat in range(1, 4):
        part = run/f'repeat-{repeat}'; part.mkdir()
        save(part/'environment.json', dict(host='ece006.synthetic-only', platform='Linux-synthetic-only', affinity=[4],
                                           lib_sha256=config['binary_sha256'], protocol=config['protocol'],
                                           source_hashes=config['compiled_source_hashes'], baseline_loaded_libraries=config['baseline_library_hashes']))
        current = [r for r in rows if r['repeat'] == repeat]
        (part/'samples.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in current))
        checks = [dict(case_id=cid, input_offset=off, variant=n, stage=stage, passed=True, max_scaled_error=0)
                  for off in [0, 16] for n in config['operation_names'] if n != 'input_pack_only' for stage in ['before', 'after']]
        save(part/'output_checks.json', dict(passed=True, records=checks))
        (part/'output_checks.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in checks))
        save(part/'complete.json', dict(passed=True, accepted_rows=658, short_attempts_retained=0, output_checks_passed=184))
        save(part/(cid+'-allocation.json'), allocation)
    pairs, _, _ = comparisons(perf, config, {cid: allocation})
    write_csv(run/'performance.csv', perf)
    write_csv(run/'comparisons.csv', [{k:v for k, v in r.items() if not k.startswith('copy_scratch_')} for r in pairs if r['comparison'] in {'5x16_vs_6x16', 'output_major_vs_panel64', 'raw_vs_aligned_copy'}])
    save(run/'summary.json', dict(passed=True, cases=1, operations=47, accepted_rows=1974, short_attempts_retained=0,
                                  public_cells_over_10pct=0, original_results_replaced=False,
                                  pair_decisions_by_input_offset={'0': {'tie': 1}, '16': {'tie': 1}}))

    def review(bundle):
        cfg, valid, all_rows, allocations = verify_bundle(bundle, prepared)
        derived, _ = summarize(valid, cfg)
        paired, _, _ = comparisons(derived, cfg, allocations)
        check_published(bundle, derived, paired, valid, all_rows)
        require(len(valid) == 1974 and len(derived) == 94, 'Synthetic full-bundle dimensions failed.')

    def archive(path):
        package = folder/(path.name+'.tar.gz')
        with tarfile.open(package, 'w:gz') as tar:
            tar.add(path, arcname='results/raw/'+path.name)
        Path(str(package)+'.sha256').write_text(digest(package)+'  '+package.name+'\n')
        return package

    bundle = Bundle(run)
    try:
        review(bundle)
    finally:
        bundle.close()
    package = archive(run); bundle = Bundle(package)
    try:
        review(bundle)
    finally:
        bundle.close()
    wrong = folder/'wrong.sha256'; wrong.write_text('0'*64+'  '+package.name+'\n')
    try:
        Bundle(package, wrong)
    except ValueError:
        pass
    else:
        raise ValueError('Synthetic archive checksum-mismatch rejection failed.')

    # Model the supported recovery: original regression checks/repeats 1/2,
    # quiet timeout before repeat3 exists, followed by a new repeat3 only.
    third = folder/'synthetic-third-process'; shutil.copytree(run/'repeat-3', third)
    saved = {name: (run/name).read_bytes() for name in ['performance.csv', 'comparisons.csv', 'summary.json']}
    for name in ['complete.json', *saved]:
        (run/name).unlink()
    shutil.rmtree(run/'repeat-3')
    save(run/'failure.json', dict(passed=False, error='Selected CPU/SMT sibling stayed busy; SYNTHETIC ONLY'))
    for name in ['console.log', 'quiet_windows.jsonl', 'core_activity.jsonl']:
        (run/name).write_text('SYNTHETIC ONLY\n')
    before = {str(p.relative_to(run)): digest(p) for p in run.rglob('*') if p.is_file()}
    resumed = folder/'alignment-resume-smoke-synthetic-only'; shutil.copytree(run, resumed)
    for name in ['failure.json', 'console.log', 'quiet_windows.jsonl', 'core_activity.jsonl']:
        (resumed/name).rename(resumed/('prior-'+name))
    save(resumed/'source_attempt_hashes.json', before)
    (resumed/'recovery_driver.py').write_bytes((ROOT/'archives/experiments/04_alignment_smoke/preparation/recovery/resume_alignment.py').read_bytes())
    save(resumed/'recovery.json', dict(source_attempt=str(run), completed_repeats_reused=[1, 2], new_repeat=3,
                                      old_attempt_modified=False, old_regression_checks_reused=True, cpu=4,
                                      siblings=[4, 24], maximum_controller_wait_minutes=30))
    shutil.copytree(third, resumed/'repeat-3')
    for name, data in saved.items():
        (resumed/name).write_bytes(data)
    save(resumed/'complete.json', dict(passed=True, scope='smoke', stages=stages, recovery=True,
                                      source_attempt=str(run), original_results_replaced=False))
    bundle = Bundle(archive(resumed))
    try:
        review(bundle)
        require(bundle.recovery_provenance['reused_file_hashes_verified'] == len(before), 'Synthetic recovery provenance was not checked.')
    finally:
        bundle.close()
    with (resumed/'repeat-1/samples.jsonl').open('a') as stream:
        stream.write('\n')
    bundle = Bundle(resumed)
    try:
        try:
            review(bundle)
        except ValueError as exc:
            require('Reused source-attempt bytes changed' in str(exc), 'Recovery mutation did not fail at provenance check.')
        else:
            raise ValueError('Synthetic reused-source mutation rejection failed.')
    finally:
        bundle.close()


def self_test():
    config = json.loads((ROOT/'configs/alignment_rerun.json').read_text())
    config['cases'] = [c for c in config['cases'] if c['case_id'] == 's320-i001-n121']
    config['scope'] = 'smoke'
    case = config['cases'][0]; c, s, o = dimensions(case)
    rows = []
    for repeat in range(1, 4):
        for off in [0, 16]:
            for name in config['operation_names']:
                for batch in range(7):
                    elapsed = 60e6*(2 if off == 16 else 1)
                    rows.append(dict(case_id=case['case_id'], shape_id=case['shape_id'], C=c, S=s, O=o,
                                     variant=name, input_offset=off, output_offset=0, boundary=boundary(name),
                                     recurring_external_copy_calls_per_operation=int(name.endswith('_aligned_copy')),
                                     repeat=repeat, batch=batch, duration_attempt=0, iterations=100, elapsed_ns=elapsed,
                                     ns_per_call=elapsed/100, useful_flops=0 if boundary(name) == 'conversion' else 2*c*s*o,
                                     core_cycles_user=None, counter_running_ratio=None, accepted_duration=True,
                                     thread_cpu_ns=elapsed, possible_descheduling=False, major_faults=0, minor_faults=0,
                                     voluntary_context_switches=0, involuntary_context_switches=0))
    accepted = sum((validate_samples([r for r in rows if r['repeat'] == i], config, i) for i in range(1, 4)), [])
    perf, process = summarize(accepted, config)
    require(len(perf) == 94 and len(process) == 282 and all(r['median_user_cycles_per_call'] is None for r in perf), 'Synthetic grouping/missing-cycle test failed.')
    by = {(r['input_offset'], r['variant']): r for r in perf}
    require(by[16, 'direct_5x16']['median_ns'] == 2*by[0, 'direct_5x16']['median_ns'], 'Placements were pooled.')
    require(decision(by[0, 'direct_5x16'], by[0, 'direct_6x16'])[0] == 'tie', 'Synthetic tie test failed.')
    for label, altered in [('missing', rows[1:]), ('duplicate', rows+[rows[0]]), ('nonfinite', [{**rows[0], 'ns_per_call': float('nan')}, *rows[1:]])]:
        try:
            validate_samples([r for r in altered if r['repeat'] == 1], config, 1)
        except ValueError:
            pass
        else:
            raise ValueError('Synthetic '+label+' rejection failed.')
    with tempfile.TemporaryDirectory(prefix='p2-alignment-offline-check-') as folder:
        synthetic_bundle_checks(Path(folder), config, rows, perf)
        path = Path(folder)/'unsafe.tar.gz'
        with tarfile.open(path, 'w:gz') as tar:
            payload = b'{}'; item = tarfile.TarInfo('../run_config.json'); item.size = len(payload)
            tar.addfile(item, io.BytesIO(payload))
        Path(str(path)+'.sha256').write_text(digest(path)+'  '+path.name+'\n')
        try:
            bundle = Bundle(path)
        except ValueError:
            pass
        else:
            bundle.close(); raise ValueError('Unsafe archive-member rejection failed.')
    print(json.dumps({'synthetic_only': True, 'passed': True, 'checks': ['complete smoke-sized matrix', 'placement separation', 'descriptive ties', 'missing hardware counters', 'missing row rejection', 'duplicate row rejection', 'non-finite rejection', 'full directory and archive schema round trips', 'recovery archive and reused-source provenance', 'reused-source mutation rejection', 'archive checksum mismatch rejection', 'unsafe archive rejection'], 'kernel_executed': False}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', nargs='?', type=Path, help='Returned .tar.gz or extracted raw alignment-rerun directory')
    parser.add_argument('--checksum', type=Path, help='Archive checksum sidecar (default: archive path + .sha256)')
    parser.add_argument('--out', type=Path, help='New offline-analysis directory; existing paths are refused')
    parser.add_argument('--self-test', action='store_true', help='Synthetic arithmetic/integrity checks only; no kernels or measurement outputs')
    args = parser.parse_args()
    if args.self_test:
        require(args.run is None and args.out is None, 'Do not combine synthetic self-checks with real inputs/outputs.')
        self_test(); return
    require(args.run is not None and args.out is not None, 'Supply a returned run and --out, or use --self-test.')
    require(not args.out.exists(), 'Analysis output already exists; choose a new path.')
    prepared = json.loads((ROOT/'configs/alignment_rerun.json').read_text())
    bundle = Bundle(args.run, args.checksum)
    try:
        config, accepted, all_rows, allocations = verify_bundle(bundle, prepared)
        perf, process = summarize(accepted, config)
        pairs, selection, placement = comparisons(perf, config, allocations)
        check_published(bundle, perf, pairs, accepted, all_rows)
        summary = dict(passed=True, run=bundle.name, scope=config['scope'], archive_sha256=bundle.archive_sha256,
                       archive_checksum_verified=bundle.archive_sha256 is not None, cases=len(config['cases']), operations=len(config['operation_names']),
                       accepted_rows=len(accepted), short_attempts_retained=len(all_rows)-len(accepted),
                       independent_recomputation=True, published_summary_checked=True, original_results_replaced=False,
                       native_binary_executed_locally=False, new_policy_selected=False,
                       recovery_provenance=bundle.recovery_provenance,
                       comparisons_by_input_offset={str(off): {label: dict(collections.Counter(r['decision'] for r in pairs if r['input_offset'] == off and r['comparison'] == label)) for label in sorted({r['comparison'] for r in pairs})} for off in [0, 16]},
                       public_cells_over_10pct_by_offset={str(off): sum(r['relative_process_range'] > .10 and r['boundary'].startswith('public') for r in perf if r['input_offset'] == off) for off in [0, 16]},
                       min_accepted_duration_ms=min(r['elapsed_ns'] for r in accepted)/1e6,
                       limits=['Only tested input offsets 0/16 mod64 and external output0; not the full legal placement contract.',
                               'Internal context addresses are not exposed by the unchanged ABI.',
                               'Archived identities/input hashes attest to target verification; absent native binaries/input tensors cannot be rehashed from this amendment archive alone.',
                               'No hardware-mechanism attribution, frequency measurement, new selection policy or replay is produced.'])
        args.out.mkdir(parents=True)
        for filename, rows in [('performance_recomputed.csv', perf), ('process_medians.csv', process), ('controlled_comparisons.csv', pairs), ('tested_placement_tie_sets.csv', selection), ('input_placement_contrasts.csv', placement)]:
            write_csv(args.out/filename, rows)
        (args.out/'review.json').write_text(json.dumps(summary, indent=2)+'\n')
        print(json.dumps({'passed': True, 'run': bundle.name, 'accepted_rows': len(accepted), 'analysis': str(args.out.resolve()), 'new_policy_selected': False}))
    finally:
        bundle.close()


if __name__ == '__main__':
    main()
