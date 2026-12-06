#!/usr/bin/env python3
"""Candidate study integrity and peak analysis. No native imports or execution."""
import argparse
import collections
import csv
import math
import re
from pathlib import Path
import statistics as st

import support as s
from plan import grid, schedule, condition, count_rows


def rows(path):
    return [__import__('json').loads(line) for line in Path(path).read_text().splitlines()]


def write_csv(path, records):
    with path.open('x', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(records[0])); w.writeheader(); w.writerows(records)


def ident(r):
    return tuple(r[k] for k in ['case_id', 'variant', 'input_slot', 'input_offset', 'role', 'batch'])


def analyze(attempt, destination=None, final=False):
    attempt = Path(attempt); out = Path(destination) if destination else attempt / 'analysis'
    s.require(not out.exists(), 'Analysis output exists; choose a new directory.')
    config = s.read(attempt / 'run_config.json'); p = config['protocol']
    src = attempt / 'diagnostic_sources'; frozen = s.read(src / 'config.json')
    dynamic = {'cpu', 'siblings', 'allowed_cpus', 'config_sha256'}
    s.require({k: v for k, v in config.items() if k not in dynamic} == frozen, 'Protocol changed.')
    s.require(s.sha(src / 'config.json') == config['config_sha256'], 'Config hash mismatch.')
    for name, digest in s.read(src / 'manifest.json')['files'].items():
        s.require(s.sha(src / name) == digest, 'Returned source mismatch: ' + name)
    identities = s.read(attempt / 'build/identity.json')
    s.require(all(s.sha(attempt / 'build' / n) == h for n, h in identities.items()), 'Built artifact mismatch.')
    validation = s.read(attempt / 'candidate_validation.json')
    checks = rows(attempt / 'candidate_validation.jsonl')
    s.require(validation['passed'] and validation['checks'] == len(checks) == 560 and
              validation['candidate_sha256'] == identities['libpanel5_candidate.so'] and
              validation['original_sha256'] == config['binary_sha256'] and
              all(r['passed'] and r['bitwise_original'] for r in checks), 'Candidate validation failed/incomplete.')
    expected_validation = {(case, v['name'], bias, changed) for case in config['validation_cases']
        for v in config['variants'] for bias in [True, False] for changed in [True, False]}
    s.require({(r['case_id'], r['variant'], r['bias'], r['changed_input']) for r in checks} == expected_validation,
              'Candidate validation grid mismatch.')
    for name in ['guard.log', 'sanitizers.log']:
        text = (attempt / 'build' / name).read_text()
        expected = f"PASS: {config['build']['guard_expected_calls']} candidate-library calls across {config['build']['guard_expected_shapes']} shapes"
        s.require(expected in text and 'ERROR:' not in text and 'runtime error:' not in text, 'Guard/sanitizer failure/coverage mismatch.')
    if final:
        s.require(s.read(attempt / 'complete.json')['passed'] and
                  s.read(attempt / 'identity_after.json')['passed'] and
                  s.read(attempt / 'official_results_check.json')['unchanged'] and
                  s.read(attempt / 'protected_files_before.json') == s.read(attempt / 'protected_files_after.json'),
                  'Final controller/identity/preservation check failed.')
    groups = collections.defaultdict(list); all_samples = []; pids = set(); output_checks = 0
    setup_costs = []
    for repeat in range(1, p['independent_processes'] + 1):
        folder = attempt / f'repeat-{repeat}'; env = s.read(folder / 'environment.json')
        s.require(env['lib_sha256'] == config['binary_sha256'] and env['affinity'] == [config['cpu']] and
                  env['candidate_sha256'] == identities['libpanel5_candidate.so'] and env['protocol'] == p and
                  env['frozen_orientation_sha256'] == config['frozen_orientation']['sha256'] and
                  env['frozen_layout_sha256'] == config['frozen_layout']['sha256'] and env['frozen_tile_sha256']==config['frozen_tile']['sha256'] and env['frozen_compact_sha256']==config['frozen_compact']['sha256'] and env['frozen_tail_sha256']==config['frozen_tail']['sha256'],
                  'Worker original/candidate/affinity/protocol identity mismatch.')
        loaded = {str(Path(n).relative_to(env['project_root'])): h for n, h in env['baseline_loaded_libraries'].items()}
        s.require(loaded == config['baseline_library_hashes'], 'Loaded baseline mismatch.')
        for name, h in config['compiled_source_hashes'].items() | config['timing_helper_hashes'].items():
            s.require(env['source_hashes'].get(name) == h, 'Worker source/helper mismatch.')
        s.require(env['pid'] not in pids, 'Duplicate worker process.'); pids.add(env['pid'])
        samples = rows(folder / 'samples.jsonl'); accepted = [r for r in samples if r['accepted_duration']]
        expected = [dict(r, case_id=c['case_id']) for ci, c in enumerate(config['cases'])
                    for r in schedule(config, c, repeat, ci)]
        s.require(list(map(ident, accepted)) == list(map(ident, expected)) and len(accepted) == count_rows(config),
                  'Missing/duplicate/reordered accepted grid.')
        done = s.read(folder / 'complete.json')
        s.require(done['passed'] and done['accepted_rows'] == len(accepted) and
                  done['short_attempts_retained'] == len(samples) - len(accepted), 'Worker counts mismatch.')
        alloc_rows = rows(folder / 'allocations.jsonl'); allocations = {r['case_id']: r for r in alloc_rows}
        s.require(len(alloc_rows) == len(allocations) == len(config['cases']), 'Allocation grid mismatch.')
        for cid, a in allocations.items():
            s.require(a['candidate_variants_share_context'] and len(a['input_states']) == 3, 'Candidate context/pool mismatch.')
            state_keys = {(r['slot'], r['offset']) for r in a['input_states']}
            s.require(state_keys == {(0, 0), (1, 0), (0, 16)}, 'Input state grid mismatch.')
            bases = {r['slot']: int(r['address'], 16) for r in a['input_states'] if r['offset'] == 0}
            s.require(bases[0] != bases[1], 'Backing allocations alias.')
            case = next(c for c in config['cases'] if c['case_id'] == cid)
            s.require(isinstance(a['candidate_setup_ns'], int) and a['candidate_setup_ns'] >= 0 and
                      a['prepared_weight_bytes'] == (((case['O']//5)*5+(case['O']//6)*6)*case['C']*4+((case['O']//6)*case['C']*48 if (case['C'],case['S'],case['O']) in {(256,400,256),(384,100,256)} else 0)+(case['O']*case['C']*4 if (case['C'],case['S'],case['O'])==(384,100,256) else 0)) and
                      a['workspace_bytes'] == (case['C']*80+16+(case['O']*112+16 if case['S']==100 else 0))*4,
                      'Candidate preparation time/storage mismatch.')
            setup_costs.append({'repeat': repeat, 'case_id': cid,
                'candidate_setup_ns': a['candidate_setup_ns'],
                'prepared_weight_bytes': a['prepared_weight_bytes'], 'workspace_bytes':a['workspace_bytes'],
                'scope': 'entire candidate constructor; not isolated packing time; excluded from repeated calls'})
            nx, ny = 4 * case['C'] * case['S'], 4 * case['O'] * case['S']
            output_address = int(a['output']['address'], 16)
            spans = sorted([(bases[0], bases[0] + nx + 16), (bases[1], bases[1] + nx),
                            (output_address, output_address + ny)])
            s.require(all(left[1] <= right[0] for left, right in zip(spans, spans[1:])),
                      'Independent input/output spans overlap.')
            s.require(all(r['logical_bytes'] == nx for r in a['input_states']) and
                      a['output']['logical_bytes'] == ny, 'Buffer extents mismatch.')
            for r in a['input_states']:
                s.require(int(r['address'], 16) == bases[r['slot']] + r['offset'] and
                          r['page_offset'] == r['offset'] and r['mod64'] == r['offset'], 'Placement arithmetic mismatch.')
            s.require(a['output']['page_offset'] == a['output']['mod64'] == 0, 'Output not aligned.')
        checkrows = rows(folder / 'output_checks.jsonl')
        expected_check = {(c['case_id'], r['variant'], r['input_slot'], r['input_offset'], stage)
                          for c in config['cases'] for r in grid(config, c)
                          for stage in ['prefault', 'before', 'after']}
        actual_check = [(r['case_id'], r['variant'], r['input_slot'], r['input_offset'], r['stage']) for r in checkrows]
        s.require(len(actual_check) == len(expected_check) and set(actual_check) == expected_check and
                  all(r['passed'] for r in checkrows), 'Output checks incomplete/failed.')
        output_checks += len(checkrows)
        index = retry = 0
        for row in samples:
            s.require(index < len(expected) and ident(row) == ident(expected[index]) and row['duration_attempt'] == retry,
                      'Retry/sequence mismatch.')
            case = next(c for c in config['cases'] if c['case_id'] == row['case_id'])
            s.require(row['useful_flops'] == 2 * case['C'] * case['S'] * case['O'] and
                      all(row[k] == case[k] for k in ['C', 'S', 'O']), 'Shape/FLOP mismatch.')
            s.require(row['iterations'] > 0 and row['elapsed_ns'] > 0 and
                      math.isclose(row['ns_per_call'], row['elapsed_ns'] / row['iterations'], rel_tol=1e-12),
                      'Timing arithmetic mismatch.')
            s.require(row['accepted_duration'] == (row['elapsed_ns'] >= p['minimum_measured_batch_seconds'] * 1e9)
                      and row['core_cycles_user'] is not None and row['core_cycles_user'] > 0 and
                      .99 <= row['counter_running_ratio'] <= 1.001, 'Duration/cycle mismatch.')
            s.require(row['pid'] == env['pid'] and row['repeat'] == repeat and
                      row['boundary'] == 'public' and row['recurring_alignment_copy'] is False, 'Sample boundary/identity mismatch.')
            a = allocations[row['case_id']]
            inp = next(r for r in a['input_states'] if (r['slot'], r['offset']) == (row['input_slot'], row['input_offset']))
            s.require(row['input_buffer'] == {k: inp[k] for k in ['address', 'mod64', 'page_offset', 'logical_bytes']},
                      'Input changed.')
            handle = a['opencv_context'] if row['variant'] == 'opencv_4.12' else a['original_context'] if row['variant'] == 'original_panel64' else a['frozen_orientation_context'] if row['variant']=='frozen_orientation_best' else a['frozen_layout_context'] if row['variant']=='frozen_layout_best' else a['frozen_tile_context'] if row['variant']=='frozen_tile_best' else a['frozen_compact_context'] if row['variant']=='frozen_compact_best' else a['frozen_tail_context'] if row['variant']=='frozen_tail_best' else a['candidate_context']
            s.require(row['context_handle'] == handle, 'Fixed context changed.')
            s.require(row['output_buffer'] == (None if row['variant'] == 'opencv_4.12' else a['output']), 'Output changed.')
            s.require(row['sample_envelope_end']['monotonic_ns'] - row['sample_envelope_start']['monotonic_ns'] >= row['elapsed_ns'],
                      'Timestamp envelope mismatch.')
            if row['accepted_duration']:
                key = (repeat, row['case_id'], row['variant'], row['input_slot'], row['input_offset'], row['role'])
                groups[key].append(row); index += 1; retry = 0
            else:
                retry += 1; s.require(retry < p['duration_retries_max'], 'Retry limit exceeded.')
        s.require(index == len(expected) and retry == 0, 'Incomplete retry tail.')
        all_samples.extend(samples)
    fields = ['repeat', 'case_id', 'variant', 'input_slot', 'input_offset', 'role']
    performance = []; lookup = {}
    for key, values in groups.items():
        s.require(len(values) == p['batches'], 'Condition batch count mismatch.')
        times = [r['ns_per_call'] for r in values]; cycles = [r['core_cycles_user'] / r['iterations'] for r in values]
        row = dict(zip(fields, key)); center = st.median(cycles)
        row.update(median_ns=st.median(times), median_user_cycles=center,
                   useful_flops_per_cycle=values[0]['useful_flops'] / center,
                   peak_fraction=values[0]['useful_flops'] / center / 32,
                   time_batch_range=(max(times) - min(times)) / st.median(times),
                   cycle_batch_range=(max(cycles) - min(cycles)) / center)
        performance.append(row); lookup[key] = row
    comparisons = []; ablations = []
    references={'kb128_major_p64':'kb128_group_p64','kb128_major_p32':'kb128_major_p64','kb64_major_p64':'kb128_major_p64'}
    for row in performance:
        if row['role'] != 'grid' or row['variant'] not in {v['name'] for v in config['variants']}:
            continue
        prefix = (row['repeat'], row['case_id']); suffix = (row['input_slot'], row['input_offset'], 'grid')
        base = lookup[prefix + ('original_panel64',) + suffix]
        comparisons.append({k: row[k] for k in fields} | {'time_ratio_to_original': row['median_ns'] / base['median_ns'],
            'cycle_ratio_to_original': row['median_user_cycles'] / base['median_user_cycles'], 'peak_fraction': row['peak_fraction']})
        frozen = lookup[prefix + ('frozen_orientation_best',) + suffix]
        comparisons[-1].update(cycle_ratio_to_frozen_orientation=row['median_user_cycles']/frozen['median_user_cycles'],
            time_ratio_to_frozen_orientation=row['median_ns']/frozen['median_ns'])
        v3 = lookup[prefix + ('frozen_layout_best',) + suffix]
        comparisons[-1].update(cycle_ratio_to_frozen_layout=row['median_user_cycles']/v3['median_user_cycles'],
            time_ratio_to_frozen_layout=row['median_ns']/v3['median_ns'])
        order = lookup[prefix + ('frozen_tile_best',) + suffix]
        comparisons[-1].update(cycle_ratio_to_frozen_tile=row['median_user_cycles']/order['median_user_cycles'])
        chunk=lookup[prefix+('frozen_compact_best',)+suffix]
        comparisons[-1].update(cycle_ratio_to_frozen_compact=row['median_user_cycles']/chunk['median_user_cycles'])
        weight=lookup[prefix+('frozen_tail_best',)+suffix]
        comparisons[-1].update(cycle_ratio_to_frozen_tail=row['median_user_cycles']/weight['median_user_cycles'])
        if row['variant'] in references:
            ref = references[row['variant']]; base = lookup[prefix + (ref,) + suffix]
            ablations.append({k: row[k] for k in fields} | {'reference': ref,
                'time_ratio': row['median_ns'] / base['median_ns'], 'cycle_ratio': row['median_user_cycles'] / base['median_user_cycles']})
    goals = []
    for case in config['cases']:
        for variant in config['variants']:
            selected = [r for r in performance if r['case_id'] == case['case_id'] and
                        r['variant'] == variant['name'] and r['role'] == 'grid' and r['input_offset'] == 0]
            s.require(len(selected) == 6, 'Aligned backing/process goal coverage mismatch.')
            fractions = [r['peak_fraction'] for r in selected]
            goals.append({'case_id': case['case_id'], 'variant': variant['name'],
                'minimum_of_six_aligned_process_medians': min(fractions),
                'maximum_of_six_aligned_process_medians': max(fractions),
                'all_six_at_least_80pct': min(fractions) >= .8,
                'all_six_above_80pct': min(fractions) > .8,
                'all_six_at_least_90pct': min(fractions) >= .9,
                'all_six_at_least_95pct': min(fractions) >= .95,
                'primary_predeclared_peak_case': case['case_id'] == 's640-i001-n074'})
    observers = rows(attempt / 'core_activity.jsonl')
    summary = {'passed': True, 'accepted_rows': sum(r['accepted_duration'] for r in all_samples),
        'short_attempts_retained': sum(not r['accepted_duration'] for r in all_samples),
        'output_checks': output_checks, 'numerical_checks': len(checks), 'processes': len(pids),
        'candidate_sha256': identities['libpanel5_candidate.so'], 'original_sha256': config['binary_sha256'],
        'descheduling_flags_retained': sum(r['possible_descheduling'] for r in all_samples),
        'minimum_thread_cpu_over_elapsed': min(r['thread_cpu_ns'] / r['elapsed_ns'] for r in all_samples),
        'observer_windows': len(observers), 'final_controller_checks_verified': final,
        'goal_policy': p['goal_policy'], 'assembly_manual_review_required': True,
        'limits': 'Observed three-process medians only; no universal tile, policy adoption, physical-cache cause or population confidence claim. Failure to reach a performance target is still a valid completed experiment.'}
    out.mkdir(parents=True, exist_ok=False)
    for name, records in [('condition_medians.csv', performance), ('paired_comparisons.csv', comparisons),
                           ('ablations.csv', ablations), ('peak_goals.csv', goals),
                           ('setup_costs.csv', setup_costs)]: write_csv(out / name, records)
    s.save(out / 'summary.json', summary)
    return summary


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('attempt', type=Path); p.add_argument('--out', type=Path)
    a = p.parse_args(); print(__import__('json').dumps(analyze(a.attempt, a.out, final=True), indent=2))
