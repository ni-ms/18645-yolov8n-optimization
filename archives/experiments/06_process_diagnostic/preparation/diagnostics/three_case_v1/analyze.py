#!/usr/bin/env python3
"""Read one diagnostic attempt; write new diagnostic-only summaries. No trimming."""
import argparse
import bisect
import collections
import csv
import json
from pathlib import Path
import statistics as st

from runner import count_rows, phases, read, require, save, schedule


def rows(path):
    with path.open() as f:
        return [json.loads(line) for line in f]


def csv_write(path, records):
    require(bool(records), 'No records for ' + str(path))
    with path.open('x', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def identity(row):
    return tuple(row[k] for k in ['case_id', 'phase', 'epoch', 'batch', 'mode', 'slot', 'input_page_offset', 'output_page_offset', 'variant'])


def analyze(attempt, destination=None):
    attempt = Path(attempt)
    config = read(attempt / 'run_config.json')
    destination = Path(destination) if destination is not None else attempt / 'analysis'
    require(not destination.exists(), 'Analysis destination already exists; use a new --out folder.')
    grouped = collections.defaultdict(list)
    all_rows = []
    activity = rows(attempt / 'core_activity.jsonl')
    observer = collections.defaultdict(list)
    for r in activity:
        observer[r['repeat']].append(r)
    starts = {repeat: [r['before']['begin']['monotonic_ns'] for r in rs] for repeat, rs in observer.items()}
    joined = []
    expected_checks = 0
    for repeat in range(1, config['protocol']['independent_processes'] + 1):
        folder = attempt / f'repeat-{repeat}'
        require(read(folder / 'complete.json')['passed'], 'Incomplete worker.')
        env = read(folder / 'environment.json')
        require(env['lib_sha256'] == config['binary_sha256'] and env['affinity'] == [config['cpu']] and env['protocol'] == config['protocol'], 'Worker binary/affinity/protocol mismatch.')
        loaded = {str(Path(p).relative_to(env['project_root'])): digest for p, digest in env['baseline_loaded_libraries'].items()}
        require(loaded == config['baseline_library_hashes'], 'Worker baseline mismatch.')
        for name, digest in config['compiled_source_hashes'].items() | config['timing_helper_hashes'].items():
            require(env['source_hashes'].get(name) == digest, 'Worker source/helper mismatch: ' + name)
        samples = rows(folder / 'samples.jsonl')
        accepted = [r for r in samples if r['accepted_duration']]
        expected_sequence = [{'case_id': c['case_id'], **r} for ci, c in enumerate(config['cases']) for r in schedule(config, c, repeat, ci)]
        require([identity(r) for r in accepted] == [identity(r) for r in expected_sequence], 'Missing, duplicate or reordered accepted grid.')
        require(len(accepted) == count_rows(config), 'Accepted count mismatch.')
        require(len({identity(r) for r in accepted}) == len(accepted), 'Duplicate accepted condition/batch.')
        require(read(folder / 'complete.json')['accepted_rows'] == len(accepted), 'Published worker count mismatch.')
        require(read(folder / 'complete.json')['short_attempts_retained'] == len(samples)-len(accepted), 'Short-attempt count mismatch.')
        allocs = {(r['case_id'], r['slot']): r for r in rows(folder / 'allocations.jsonl')}
        require(len(allocs) == len(config['cases']) * (1 + config['protocol']['fresh_contexts']), 'Context allocation grid mismatch.')
        checks = rows(folder / 'output_checks.jsonl')
        require(all(r['passed'] for r in checks), 'Output check failure.')
        check_keys = lambda r: (r['case_id'], r['phase'], r['slot'], r['input_page_offset'], r['output_page_offset'], r['variant'], r['stage'])
        expected_before_after = {(r['case_id'], r['phase'], r['slot'], r['input_page_offset'], r['output_page_offset'], r['variant'], stage) for r in expected_sequence for stage in ['before', 'after']}
        actual_before_after = [check_keys(r) for r in checks if r['stage'] != 'prefault']
        require(len(actual_before_after) == len(expected_before_after) and set(actual_before_after) == expected_before_after, 'Missing/duplicate before-after output checks.')
        expected_prefault = {(c['case_id'], slot, name) for c in config['cases'] for slot in ['fixed']+[f'fresh-{n}' for n in range(config['protocol']['fresh_contexts'])] for name in c['operations']}
        prefault = [(r['case_id'], r['slot'], r['variant']) for r in checks if r['stage'] == 'prefault']
        require(len(prefault) == len(expected_prefault) and set(prefault) == expected_prefault, 'Missing/duplicate context prefault checks.')
        expected_checks += len(checks)
        for r in samples:
            require(r['repeat'] == repeat and r['iterations'] > 0, 'Sample identity mismatch.')
            require(abs(r['ns_per_call'] - r['elapsed_ns']/r['iterations']) < 1e-6, 'Timing arithmetic mismatch.')
            require(r['accepted_duration'] == (r['elapsed_ns'] >= config['protocol']['minimum_measured_batch_seconds'] * 1e9), 'Duration classification mismatch.')
            require(r['core_cycles_user'] is not None and r['counter_running_ratio'] >= .99, 'Invalid cycle observation retained in unsuccessful attempt.')
            a = allocs[r['case_id'], r['slot']]
            require(r['input_buffer'] == a['input_views'][str(r['input_page_offset'])], 'Input placement/address changed.')
            if r['variant'] == 'opencv_4.12':
                require(r['output_buffer'] is None and not r['output_placement_controlled'] and r['context_handle'] == a['opencv_python_id'], 'OpenCV output/control identity mismatch.')
            else:
                require(r['output_buffer'] == a['output_views'][str(r['output_page_offset'])] and r['context_handle'] == a['native_context_handle'], 'Native output/context changed.')
            require(r['sample_envelope_end']['monotonic_ns'] - r['sample_envelope_start']['monotonic_ns'] >= r['elapsed_ns'], 'Timestamp envelope mismatch.')
            if r['accepted_duration']:
                key = tuple(r[k] for k in ['case_id', 'phase', 'epoch', 'mode', 'slot', 'variant', 'input_page_offset', 'output_page_offset', 'repeat'])
                grouped[key].append(r)
            begin, end = r['sample_envelope_start']['monotonic_ns'], r['sample_envelope_end']['monotonic_ns']
            windows = observer[repeat]
            first = max(0, bisect.bisect_left(starts[repeat], begin)-1)
            last = bisect.bisect_right(starts[repeat], end)
            overlap = [w for w in windows[first:last] if w['after']['end']['monotonic_ns'] >= begin]
            sibling = [v['busy_fraction'] for w in overlap for cpu, v in w['activity'].items() if int(cpu) != config['cpu'] and v['busy_fraction'] is not None]
            local_sibling = [v['busy_fraction'] for cpu, v in r['cpu_activity'].items() if int(cpu) != config['cpu'] and v['busy_fraction'] is not None]
            joined.append({'repeat': repeat, 'case_id': r['case_id'], 'phase': r['phase'], 'epoch': r['epoch'], 'batch': r['batch'],
                           'variant': r['variant'], 'slot': r['slot'], 'input_page_offset': r['input_page_offset'], 'output_page_offset': r['output_page_offset'],
                           'duration_attempt': r['duration_attempt'], 'accepted_duration': r['accepted_duration'],
                           'sample_start_utc_ns': r['sample_envelope_start']['utc_ns'], 'sample_start_monotonic_ns': begin,
                           'sample_end_monotonic_ns': end, 'ns_per_call': r['ns_per_call'], 'user_cycles_per_call': r['core_cycles_user']/r['iterations'],
                           'thread_cpu_over_elapsed': r['thread_cpu_ns']/r['elapsed_ns'], 'possible_descheduling': r['possible_descheduling'],
                           'batch_sibling_max_busy_fraction': max(local_sibling, default=None), 'overlapping_observer_windows': len(overlap),
                           'observer_sibling_max_busy_fraction': max(sibling, default=None)})
        all_rows.extend(samples)
    fields = ['case_id', 'phase', 'epoch', 'mode', 'slot', 'variant', 'input_page_offset', 'output_page_offset', 'repeat']
    performance = []
    lookup = {}
    for key, rs in grouped.items():
        times = [r['ns_per_call'] for r in rs]
        center = st.median(times)
        item = dict(zip(fields, key))
        item.update(batches=len(rs), median_ns=center, within_process_batch_range=(max(times)-min(times))/center,
                    median_user_cycles_per_call=st.median(r['core_cycles_user']/r['iterations'] for r in rs),
                    minimum_thread_cpu_over_elapsed=min(r['thread_cpu_ns']/r['elapsed_ns'] for r in rs),
                    descheduling_flags=sum(r['possible_descheduling'] for r in rs),
                    input_address=rs[0]['input_buffer']['address'], output_address=None if rs[0]['output_buffer'] is None else rs[0]['output_buffer']['address'],
                    context_handle=rs[0]['context_handle'])
        performance.append(item)
        lookup[key] = item
    contrasts = []
    def contrast(label, first, second):
        contrasts.append({k: second[k] for k in fields} | {'contrast': label, 'reference_input_page_offset': first['input_page_offset'],
             'reference_output_page_offset': first['output_page_offset'], 'reference_slot': first['slot'],
             'time_ratio_second_over_first': second['median_ns']/first['median_ns'],
             'cycle_ratio_second_over_first': second['median_user_cycles_per_call']/first['median_user_cycles_per_call']})
    for r in performance:
        if r['phase'] == 'contexts' and r['mode'] == 'fresh':
            key = (r['case_id'], 'contexts', r['epoch'], 'fixed', 'fixed', r['variant'], 0, 0, r['repeat'])
            contrast('fresh_context_vs_fixed_same_epoch', lookup[key], r)
        if r['phase'] == 'contexts' and r['mode'] == 'fixed' and r['epoch'] > 0:
            key = (r['case_id'], 'contexts', 0, 'fixed', 'fixed', r['variant'], 0, 0, r['repeat'])
            contrast('fixed_context_epoch_vs_epoch0', lookup[key], r)
        if r['phase'] == 'pages':
            base = (r['case_id'], 'pages', 0, 'fixed', 'fixed', r['variant'])
            if r['input_page_offset'] != 0:
                label = 'input16_reference_vs_aligned' if r['input_page_offset'] == 16 else 'input_page_at_fixed_output'
                contrast(label, lookup[base + (0, r['output_page_offset'], r['repeat'])], r)
            if r['output_page_offset'] != 0:
                contrast('output_page_at_fixed_input', lookup[base + (r['input_page_offset'], 0, r['repeat'])], r)
    destination.mkdir(parents=True, exist_ok=False)
    csv_write(destination / 'per_process_conditions.csv', performance)
    across = collections.defaultdict(list)
    for r in performance:
        across[tuple(r[k] for k in fields[:-1])].append(r)
    process_ranges = []
    for key, rs in across.items():
        require(len(rs) == config['protocol']['independent_processes'], 'Process comparison grid incomplete.')
        medians = [r['median_ns'] for r in sorted(rs, key=lambda x: x['repeat'])]
        center = st.median(medians)
        process_ranges.append(dict(zip(fields[:-1], key)) | {'median_of_process_medians_ns': center,
             'process_medians_ns': json.dumps(medians), 'relative_process_range': (max(medians)-min(medians))/center})
    csv_write(destination / 'across_process_conditions.csv', process_ranges)
    csv_write(destination / 'within_process_contrasts.csv', contrasts)
    csv_write(destination / 'batch_activity_join.csv', joined)  # includes short attempts
    summary = {'complete_grid_verified': True, 'independent_processes': config['protocol']['independent_processes'],
               'accepted_rows': sum(r['accepted_duration'] for r in all_rows),
               'short_attempts_retained': sum(not r['accepted_duration'] for r in all_rows),
               'output_checks_passed': expected_checks, 'descheduling_flags': sum(r['possible_descheduling'] for r in all_rows),
               'rows_without_overlapping_observer_window': sum(r['overlapping_observer_windows'] == 0 for r in joined),
               'official_results_modified': False, 'new_policy_selected': False,
               'interpretation': 'Diagnostic ratios only; no automatic cause, exclusion, winner or policy decision. Repeated batches/contexts within one process are not independent process repetitions.',
               'limits': ['Internal owned buffer/physical-page placement unobserved.', 'OpenCV output placement uncontrolled.',
                          'Activity ticks and overlapping observer windows are coarse evidence, not proof of interference causality.',
                          'All aligned page offsets remain separate from input16 references. Contexts coexist and have construction excluded from timing.']}
    save(destination / 'summary.json', summary)
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('attempt', type=Path)
    parser.add_argument('--out', required=True, type=Path, help='New diagnostic-only output directory; never overwritten.')
    args = parser.parse_args()
    print(json.dumps(analyze(args.attempt, args.out), indent=2))
