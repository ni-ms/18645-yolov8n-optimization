#!/usr/bin/env python3
"""Validate one diagnostic and write separate summaries; standard library only."""
import argparse
import bisect
import collections
import csv
import json
import math
from pathlib import Path
import statistics as st

import runner
import support as s


def rows(path):
    with Path(path).open() as stream:
        return [json.loads(line) for line in stream]


def write_csv(path, records):
    s.require(bool(records), 'Empty output: ' + str(path))
    with path.open('x', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def identity(row):
    return tuple(row[k] for k in ['case_id', 'batch', 'role', 'variant', 'input_slot',
                                  'output_slot', 'input_page_offset', 'output_page_offset'])


def validate_sources(attempt, config):
    source = attempt / 'diagnostic_sources'
    manifest = s.read(source / 'manifest.json')
    for name, digest in manifest['files'].items():
        s.require(Path(name).name == name and s.sha(source / name) == digest,
                  'Archived diagnostic source mismatch: ' + name)
    frozen = s.read(source / 'config.json')
    dynamic = {'config_sha256', 'cpu', 'allowed_cpus', 'siblings'}
    s.require({k: v for k, v in config.items() if k not in dynamic} == frozen,
              'Run protocol differs from frozen bundle.')
    s.require(s.sha(source / 'config.json') == config['config_sha256'], 'Config fingerprint mismatch.')


def analyze(attempt, destination=None, final=False):
    attempt = Path(attempt)
    destination = Path(destination) if destination else attempt / 'analysis'
    s.require(not destination.exists(), 'Analysis destination already exists; choose a new --out.')
    config = s.read(attempt / 'run_config.json')
    validate_sources(attempt, config)
    if final:
        s.require(s.read(attempt / 'complete.json')['passed'], 'Controller did not complete.')
        s.require(s.read(attempt / 'official_results_check.json')['unchanged'], 'Official results changed.')
        s.require(s.read(attempt / 'identity_after.json')['passed'], 'Final identity check failed.')
        s.require(s.read(attempt / 'protected_files_before.json') ==
                  s.read(attempt / 'protected_files_after.json'), 'Protected-file snapshots differ.')
    p = config['protocol']
    grouped = collections.defaultdict(list)
    joined, all_samples = [], []
    total_checks = 0
    pids = set()
    activity = collections.defaultdict(list)
    for row in rows(attempt / 'core_activity.jsonl'):
        activity[row['repeat']].append(row)
    for repeat in range(1, p['independent_processes'] + 1):
        folder = attempt / f'repeat-{repeat}'
        done, env = s.read(folder / 'complete.json'), s.read(folder / 'environment.json')
        s.require(done['passed'] and env['affinity'] == [config['cpu']] and
                  env['protocol'] == p and env['lib_sha256'] == config['binary_sha256'],
                  'Worker binary/affinity/protocol mismatch.')
        loaded = {str(Path(name).relative_to(env['project_root'])): digest
                  for name, digest in env['baseline_loaded_libraries'].items()}
        s.require(loaded == config['baseline_library_hashes'], 'Loaded baseline mismatch.')
        for name, digest in config['compiled_source_hashes'].items() | config['timing_helper_hashes'].items():
            s.require(env['source_hashes'].get(name) == digest, 'Worker source/helper mismatch: ' + name)
        s.require(env['pid'] not in pids, 'Processes must have distinct identities.')
        pids.add(env['pid'])
        raw = rows(folder / 'samples.jsonl')
        accepted = [row for row in raw if row['accepted_duration']]
        expected = [{'case_id': case['case_id'], **item}
            for ci, case in enumerate(config['cases'])
            for item in runner.schedule(config, case, repeat, ci)]
        s.require([identity(row) for row in accepted] == [identity(row) for row in expected],
                  'Missing, duplicate or reordered accepted grid.')
        s.require(len(accepted) == runner.count_rows(config) == done['accepted_rows'] and
                  done['short_attempts_retained'] == len(raw) - len(accepted), 'Worker row count mismatch.')
        allocation_rows = rows(folder / 'allocations.jsonl')
        allocations = {row['case_id']: row for row in allocation_rows}
        s.require(len(allocations) == len(allocation_rows) == len(config['cases']), 'Allocation grid mismatch.')
        for case in config['cases']:
            a = allocations[case['case_id']]
            s.require(a['input_payload_sha256'] == config['input_payload_sha256'][case['case_id']],
                      'Allocation input payload mismatch.')
            s.require(runner.disjoint(a['inputs'] + a['outputs']), 'Mapping ranges overlap.')
            for field, size, offset in [('inputs', case['C'] * case['S'] * 4, p['input_page_offset']),
                                        ('outputs', case['O'] * case['S'] * 4, p['output_page_offset'])]:
                s.require(len(a[field]) == p['pool_size'], 'Pool length mismatch.')
                for slot, record in enumerate(a[field]):
                    pointer, base = int(record['address'], 16), int(record['mapping_base'], 16)
                    s.require(record['slot'] == slot and record['logical_bytes'] == size and
                        record['allocation_kind'] == 'anonymous_private_mmap' and
                        base % 4096 == 0 and pointer == base + offset and
                        record['page_offset'] == pointer % 4096 == offset and
                        record['mod64'] == pointer % 64 == offset % 64 and
                        pointer + size <= base + record['mapped_bytes'], 'Invalid fixed-offset pool record.')
            for stage in ['before', 'after']:
                s.require((folder / (case['case_id'] + '-maps-' + stage + '.json')).is_file(),
                          'Missing mapping/NUMA record.')
        checks = rows(folder / 'output_checks.jsonl')
        check_key = lambda row: (row['case_id'], row['variant'], row['input_slot'], row['output_slot'], row['stage'])
        expected_checks = {(case['case_id'], item['variant'], item['input_slot'], item['output_slot'], stage)
            for case in config['cases'] for item in runner.grid(config, case)
            for stage in ['prefault', 'before', 'after']}
        s.require(all(row['passed'] for row in checks), 'Output check failure.')
        s.require(len(checks) == len(expected_checks) and set(map(check_key, checks)) == expected_checks,
                  'Missing/duplicate output checks.')
        total_checks += len(checks)
        integrity = rows(folder / 'input_integrity.jsonl')
        expected_inputs = {(case['case_id'], slot) for case in config['cases'] for slot in range(p['pool_size'])}
        s.require(len(integrity) == len(expected_inputs) and
                  {(r['case_id'], r['input_slot']) for r in integrity} == expected_inputs,
                  'Missing input-integrity records.')
        for row in integrity:
            s.require(row['passed'] and row['actual_payload_sha256'] == row['expected_payload_sha256'] ==
                      config['input_payload_sha256'][row['case_id']], 'Input mutation/payload failure.')
        windows = activity[repeat]
        starts = [w['before']['begin']['monotonic_ns'] for w in windows]
        s.require(windows and starts == sorted(starts), 'Missing/unordered observer windows.')
        expected_index = 0
        expected_duration_attempt = 0
        for row in raw:
            s.require(expected_index < len(expected), 'Unexpected extra sample.')
            spec = expected[expected_index]
            s.require(identity(row) == identity(spec) and row['sequence_index'] ==
                      sum(1 for e in expected[:expected_index] if e['case_id'] == row['case_id']) and
                      row['duration_attempt'] == expected_duration_attempt < p['duration_retries_max'],
                      'Sample sequence/retry mismatch.')
            case = next(c for c in config['cases'] if c['case_id'] == row['case_id'])
            s.require(all(row[k] == case[k] for k in ['C', 'S', 'O']), 'Sample shape mismatch.')
            s.require(row['pid'] == env['pid'] and row['repeat'] == repeat and row['iterations'] > 0 and
                      row['elapsed_ns'] > 0 and math.isclose(row['ns_per_call'],
                      row['elapsed_ns'] / row['iterations'], rel_tol=1e-12), 'Timing/identity arithmetic mismatch.')
            s.require(row['accepted_duration'] == (row['elapsed_ns'] >=
                      p['minimum_measured_batch_seconds'] * 1e9), 'Duration classification mismatch.')
            s.require(row['core_cycles_user'] is not None and row['core_cycles_user'] > 0 and
                      .99 <= row['counter_running_ratio'] <= 1.001, 'Invalid hardware cycle observation.')
            s.require(row['boundary'] == 'public' and row['recurring_alignment_copy'] is False and
                      row['allocation_inside_timing'] is False, 'Timing boundary changed.')
            a = allocations[row['case_id']]
            input_record = a['inputs'][row['input_slot']]
            s.require(row['input_buffer'] == {k: input_record[k] for k in
                ['address', 'mod64', 'page_offset', 'logical_bytes']}, 'Input backing changed.')
            opencv = row['variant'] == 'opencv_4.12'
            expected_handle = a['opencv_python_id'] if opencv else a['native_context_handle']
            expected_id = f'{repeat}:{row["case_id"]}:fixed' + (':opencv' if opencv else '')
            s.require(row['context_handle'] == expected_handle and row['context_id'] == expected_id,
                      'Fixed context changed.')
            if opencv:
                s.require(row['output_buffer'] is None and row['output_slot'] is None and
                          row['output_page_offset'] is None and not row['output_placement_controlled'],
                          'OpenCV output falsely controlled.')
            else:
                output_record = a['outputs'][row['output_slot']]
                s.require(row['output_placement_controlled'] and row['output_buffer'] ==
                    {k: output_record[k] for k in ['address', 'mod64', 'page_offset', 'logical_bytes']},
                    'Output backing changed.')
            begin, end = (row['sample_envelope_start']['monotonic_ns'],
                          row['sample_envelope_end']['monotonic_ns'])
            s.require(end - begin >= row['elapsed_ns'] and
                      row['envelope_extra_ns'] == end - begin - row['elapsed_ns'], 'Timestamp envelope mismatch.')
            s.require(row['possible_descheduling'] == (row['thread_cpu_ns'] < .98 * row['elapsed_ns']),
                      'Thread-time flag mismatch.')
            first = max(0, bisect.bisect_left(starts, begin) - 1)
            last = bisect.bisect_right(starts, end)
            overlap = [w for w in windows[first:last] if w['after']['end']['monotonic_ns'] >= begin]
            sibling = [v['busy_fraction'] for w in overlap for cpu, v in w['activity'].items()
                       if int(cpu) != config['cpu'] and v['busy_fraction'] is not None]
            joined.append({k: row[k] for k in ['repeat', 'case_id', 'batch', 'role', 'variant',
                'input_slot', 'output_slot', 'duration_attempt', 'accepted_duration']} | {
                'start_monotonic_ns': begin, 'end_monotonic_ns': end,
                'ns_per_call': row['ns_per_call'],
                'user_cycles_per_call': row['core_cycles_user'] / row['iterations'],
                'thread_cpu_over_elapsed': row['thread_cpu_ns'] / row['elapsed_ns'],
                'possible_descheduling': row['possible_descheduling'],
                'overlapping_observer_windows': len(overlap),
                'observer_sibling_max_busy_fraction': max(sibling, default=None)})
            if row['accepted_duration']:
                key = (repeat, row['case_id'], row['variant'], row['role'], row['input_slot'], row['output_slot'])
                grouped[key].append(row)
                expected_index += 1
                expected_duration_attempt = 0
            else:
                expected_duration_attempt += 1
        s.require(expected_index == len(expected) and expected_duration_attempt == 0, 'Incomplete retry sequence.')
        all_samples.extend(raw)

    fields = ['repeat', 'case_id', 'variant', 'role', 'input_slot', 'output_slot']
    performance, lookup = [], {}
    for key, values in grouped.items():
        s.require(len(values) == p['batches'], 'Condition batch count mismatch.')
        times = [r['ns_per_call'] for r in values]
        center = st.median(times)
        row = dict(zip(fields, key)) | {'batches': len(values), 'median_ns': center,
            'batch_range_over_median': (max(times) - min(times)) / center,
            'median_user_cycles_per_call': st.median(r['core_cycles_user'] / r['iterations'] for r in values),
            'input_address': values[0]['input_buffer']['address'],
            'output_address': None if values[0]['output_buffer'] is None else values[0]['output_buffer']['address'],
            'context_handle': values[0]['context_handle']}
        performance.append(row)
        lookup[key] = row
    contrasts, pairs, pool_summary, anchors, across, interactions = [], [], [], [], [], []
    for row in performance:
        if row['role'] != 'grid':
            continue
        repeat, case_id, variant, _, i, o = (row[f] for f in fields)
        for label, reference_i, reference_o in [('input_at_fixed_output', 0, o),
                                               ('output_at_fixed_input', i, 0)]:
            if (label.startswith('input') and i == 0) or (label.startswith('output') and (o is None or o == 0)):
                continue
            base = lookup[repeat, case_id, variant, 'grid', reference_i, reference_o]
            contrasts.append({k: row[k] for k in fields} | {'contrast': label,
                'reference_input_slot': reference_i, 'reference_output_slot': reference_o,
                'time_ratio': row['median_ns'] / base['median_ns'],
                'cycle_ratio': row['median_user_cycles_per_call'] / base['median_user_cycles_per_call']})
        if variant != 'opencv_4.12':
            if i > 0 and o > 0:
                origin = lookup[repeat, case_id, variant, 'grid', 0, 0]
                input_only = lookup[repeat, case_id, variant, 'grid', i, 0]
                output_only = lookup[repeat, case_id, variant, 'grid', 0, o]
                interactions.append({k: row[k] for k in fields} | {
                    'time_joint_over_independent_product': row['median_ns'] * origin['median_ns'] /
                        (input_only['median_ns'] * output_only['median_ns']),
                    'cycles_joint_over_independent_product': row['median_user_cycles_per_call'] *
                        origin['median_user_cycles_per_call'] / (input_only['median_user_cycles_per_call'] *
                        output_only['median_user_cycles_per_call'])})
            for reference_variant in ['direct_6x16', 'opencv_4.12']:
                if variant == reference_variant:
                    continue
                base = lookup[repeat, case_id, reference_variant, 'grid', i,
                              None if reference_variant == 'opencv_4.12' else o]
                pairs.append({k: row[k] for k in fields} | {'reference_variant': reference_variant,
                    'reference_output_controlled': reference_variant != 'opencv_4.12',
                    'time_ratio': row['median_ns'] / base['median_ns'],
                    'cycle_ratio': row['median_user_cycles_per_call'] / base['median_user_cycles_per_call']})
    for repeat in range(1, p['independent_processes'] + 1):
        for case in config['cases']:
            for variant in case['operations']:
                cells = [r for r in performance if r['repeat'] == repeat and r['case_id'] == case['case_id']
                         and r['variant'] == variant and r['role'] == 'grid']
                medians = [r['median_ns'] for r in cells]
                cycles = [r['median_user_cycles_per_call'] for r in cells]
                pool_summary.append({'repeat': repeat, 'case_id': case['case_id'], 'variant': variant,
                    'allocation_conditions': len(cells), 'minimum_cell_median_ns': min(medians),
                    'median_cell_median_ns': st.median(medians), 'maximum_cell_median_ns': max(medians),
                    'allocation_range_over_median': (max(medians) - min(medians)) / st.median(medians),
                    'cycle_range_over_median': (max(cycles) - min(cycles)) / st.median(cycles),
                    'maximum_within_cell_batch_range': max(r['batch_range_over_median'] for r in cells)})
                for batch in range(p['batches']):
                    matching = [r for r in all_samples if r['accepted_duration'] and r['repeat'] == repeat
                        and r['case_id'] == case['case_id'] and r['variant'] == variant and r['batch'] == batch
                        and r['input_slot'] == 0 and r['output_slot'] in [0, None]]
                    before, after, middle = (next(r for r in matching if r['role'] == role)
                                             for role in ['anchor_before', 'anchor_after', 'grid'])
                    anchors.append({'repeat': repeat, 'case_id': case['case_id'], 'variant': variant,
                        'batch': batch, 'after_over_before_time': after['ns_per_call'] / before['ns_per_call'],
                        'after_over_before_cycles': (after['core_cycles_user'] / after['iterations']) /
                                                  (before['core_cycles_user'] / before['iterations']),
                        'grid00_over_anchor_median': middle['ns_per_call'] /
                            st.median([before['ns_per_call'], after['ns_per_call']])})
    for case in config['cases']:
        for variant in case['operations']:
            refs = [lookup[repeat, case['case_id'], variant, 'grid', 0,
                           None if variant == 'opencv_4.12' else 0]
                    for repeat in range(1, p['independent_processes'] + 1)]
            times = [r['median_ns'] for r in refs]
            across.append({'case_id': case['case_id'], 'variant': variant,
                'process_medians_ns': json.dumps(times),
                'process_range_over_median': (max(times) - min(times)) / st.median(times),
                'scope': 'Pool slot 0 uses a NEW allocation/context in each process; no shared physical identity.'})
    summary = {'passed': True, 'diagnostic': config['diagnostic'],
        'independent_processes': p['independent_processes'],
        'accepted_rows': sum(r['accepted_duration'] for r in all_samples),
        'short_attempts_retained': sum(not r['accepted_duration'] for r in all_samples),
        'output_checks': total_checks, 'allocation_pool_size': p['pool_size'],
        'conditions_per_process': sum(len(runner.grid(config, c)) for c in config['cases']),
        'minimum_thread_cpu_over_elapsed': min(r['thread_cpu_ns'] / r['elapsed_ns'] for r in all_samples),
        'descheduling_flags_retained': sum(r['possible_descheduling'] for r in all_samples),
        'final_controller_checks_verified': final,
        'interpretation': 'Within-process backing contrasts and anchors; slot indices are local to each process. '
            'Physical frames, internal context buffers and exact cache/TLB mechanisms unobserved. '
            'Activity joins are correlations. No old estimate replaced, no policy or winner selected.'}
    destination.mkdir(parents=True, exist_ok=False)
    for name, records in [('per_process_conditions.csv', performance), ('within_process_contrasts.csv', contrasts),
        ('matched_comparisons.csv', pairs), ('allocation_pool_summary.csv', pool_summary),
        ('anchor_drift.csv', anchors), ('across_process_reference.csv', across),
        ('interaction_ratios.csv', interactions),
        ('batch_activity_join.csv', joined)]:
        write_csv(destination / name, records)
    s.save(destination / 'summary.json', summary)
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('attempt', type=Path)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(args.attempt, args.out, final=True), indent=2))
