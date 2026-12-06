#!/usr/bin/env python3
"""Independent descriptive backing-effect calculations; never loads native code."""
import argparse
import collections
import csv
import json
import math
from pathlib import Path
import statistics as st


def read(path):
    return json.loads(Path(path).read_text())


def lines(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()]


def save_csv(path, values):
    with path.open('x', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(values[0]))
        writer.writeheader(); writer.writerows(values)


def spread(values):
    return (max(values) - min(values)) / st.median(values)


def address_fields(record):
    return {k: record[k] for k in ['address', 'mod64', 'page_offset', 'logical_bytes']}


def analyze(attempt, out):
    out.mkdir(parents=True, exist_ok=False)
    config = read(attempt / 'run_config.json')
    rows = [r for repeat in range(1, 4) for r in lines(attempt / f'repeat-{repeat}/samples.jsonl')]
    assert len(rows) == 2142 and all(r['accepted_duration'] for r in rows)
    buckets = collections.defaultdict(list)
    for r in rows:
        buckets[r['repeat'], r['case_id'], r['variant'], r['role'], r['input_slot'], r['output_slot']].append(r)
    frozen = {}
    for r in csv.DictReader((attempt / 'analysis/per_process_conditions.csv').open()):
        frozen[int(r['repeat']), r['case_id'], r['variant'], r['role'], int(r['input_slot']),
               None if r['output_slot'] == '' else int(r['output_slot'])] = r
    cells, lookup = [], {}
    for key, values in buckets.items():
        assert len(values) == 7
        t = [r['elapsed_ns'] / r['iterations'] for r in values]
        c = [r['core_cycles_user'] / r['iterations'] for r in values]
        assert math.isclose(st.median(t), float(frozen[key]['median_ns']), rel_tol=1e-12)
        assert math.isclose(st.median(c), float(frozen[key]['median_user_cycles_per_call']), rel_tol=1e-12)
        if key[3] != 'grid':
            continue
        rep, case, variant, _, i, o = key
        value = {'repeat': rep, 'case_id': case, 'variant': variant,
                 'input_slot': i, 'output_slot': o, 'median_ns': st.median(t),
                 'median_cycles': st.median(c), 'batch_time_range': spread(t), 'batch_cycle_range': spread(c)}
        cells.append(value); lookup[rep, case, variant, i, o] = value
    assert len(cells) == 264
    raw_lookup = {(r['repeat'], r['case_id'], r['variant'], r['batch'], r['role'],
                   r['input_slot'], r['output_slot']): r for r in rows}
    normalized = []
    for row in cells:
        rep, case, variant, i, o = (row[k] for k in ['repeat', 'case_id', 'variant', 'input_slot', 'output_slot'])
        nt, nc = [], []
        for batch in range(7):
            before, after = [raw_lookup[rep, case, variant, batch, role, 0,
                             None if variant == 'opencv_4.12' else 0]
                             for role in ['anchor_before', 'anchor_after']]
            actual = raw_lookup[rep, case, variant, batch, 'grid', i, o]
            nt.append(actual['ns_per_call'] / st.median([before['ns_per_call'], after['ns_per_call']]))
            nc.append((actual['core_cycles_user'] / actual['iterations']) /
                      st.median([before['core_cycles_user'] / before['iterations'],
                                 after['core_cycles_user'] / after['iterations']]))
        normalized.append({k: row[k] for k in ['repeat', 'case_id', 'variant', 'input_slot', 'output_slot']} |
                          {'median_bracket_normalized_time': st.median(nt),
                           'median_bracket_normalized_cycles': st.median(nc)})
    norm_lookup = {(r['repeat'], r['case_id'], r['variant'], r['input_slot'], r['output_slot']): r
                   for r in normalized}
    summaries, conditional, pair_samples, anchors, process_reference = [], [], [], [], []
    for repeat in range(1, 4):
        for case in config['cases']:
            cid = case['case_id']
            for variant in case['operations']:
                output_slots = [None] if variant == 'opencv_4.12' else list(range(4))
                selected = [lookup[repeat, cid, variant, i, o] for i in range(4) for o in output_slots]
                input_times = {i: st.median(lookup[repeat, cid, variant, i, o]['median_ns']
                                         for o in output_slots) for i in range(4)}
                input_cycles = {i: st.median(lookup[repeat, cid, variant, i, o]['median_cycles']
                                          for o in output_slots) for i in range(4)}
                fast, slow = min(input_cycles, key=input_cycles.get), max(input_cycles, key=input_cycles.get)
                time_ratios, cycle_ratios = [], []
                for batch in range(7):
                    for o in output_slots:
                        a, b = [raw_lookup[repeat, cid, variant, batch, 'grid', i, o] for i in [fast, slow]]
                        time_ratios.append(b['ns_per_call'] / a['ns_per_call'])
                        cycle_ratios.append((b['core_cycles_user'] / b['iterations']) /
                                            (a['core_cycles_user'] / a['iterations']))
                pair_samples.append({'repeat': repeat, 'case_id': cid, 'variant': variant,
                    'fast_input_by_observed_marginal_cycles': fast,
                    'slow_input_by_observed_marginal_cycles': slow,
                    'time_marginal_slow_over_fast': input_times[slow] / input_times[fast],
                    'cycle_marginal_slow_over_fast': input_cycles[slow] / input_cycles[fast],
                    'matched_output_round_pairs': len(time_ratios),
                    'pairs_slow_over_fast_time_above1': sum(r > 1 for r in time_ratios),
                    'pairs_slow_over_fast_cycles_above1': sum(r > 1 for r in cycle_ratios),
                    'minimum_pair_cycle_ratio': min(cycle_ratios), 'maximum_pair_cycle_ratio': max(cycle_ratios),
                    'selection_scope': 'Post-hoc descriptive endpoints within this process; not a policy or significance test.'})
                slices = [('input', o, [lookup[repeat, cid, variant, i, o] for i in range(4)])
                          for o in output_slots]
                if variant != 'opencv_4.12':
                    slices += [('output', i, [lookup[repeat, cid, variant, i, o] for o in range(4)])
                               for i in range(4)]
                for direction, held_slot, values in slices:
                    conditional.append({'repeat': repeat, 'case_id': cid, 'variant': variant,
                        'changed_allocation': direction, 'held_other_slot': held_slot,
                        'time_max_over_min': max(v['median_ns'] for v in values) / min(v['median_ns'] for v in values),
                        'cycle_max_over_min': max(v['median_cycles'] for v in values) / min(v['median_cycles'] for v in values)})
                cond = [r for r in conditional if (r['repeat'], r['case_id'], r['variant']) == (repeat, cid, variant)]
                nvalues = [norm_lookup[repeat, cid, variant, i, o] for i in range(4) for o in output_slots]
                summaries.append({'repeat': repeat, 'case_id': cid, 'variant': variant,
                    'minimum_cell_us': min(v['median_ns'] for v in selected) / 1000,
                    'maximum_cell_us': max(v['median_ns'] for v in selected) / 1000,
                    'all_cell_time_spread': spread([v['median_ns'] for v in selected]),
                    'all_cell_cycle_spread': spread([v['median_cycles'] for v in selected]),
                    'input_marginal_time_spread': spread(list(input_times.values())),
                    'input_marginal_cycle_spread': spread(list(input_cycles.values())),
                    'maximum_input_slice_time_ratio': max(v['time_max_over_min'] for v in cond if v['changed_allocation'] == 'input'),
                    'maximum_input_slice_cycle_ratio': max(v['cycle_max_over_min'] for v in cond if v['changed_allocation'] == 'input'),
                    'maximum_output_slice_time_ratio': max([v['time_max_over_min'] for v in cond if v['changed_allocation'] == 'output'], default=1),
                    'maximum_output_slice_cycle_ratio': max([v['cycle_max_over_min'] for v in cond if v['changed_allocation'] == 'output'], default=1),
                    'bracket_normalized_time_spread': spread([v['median_bracket_normalized_time'] for v in nvalues]),
                    'bracket_normalized_cycle_spread': spread([v['median_bracket_normalized_cycles'] for v in nvalues]),
                    'maximum_within_cell_batch_time_range': max(v['batch_time_range'] for v in selected)})
                before_after_t, before_after_c = [], []
                all_refs = []
                for batch in range(7):
                    a, b = [raw_lookup[repeat, cid, variant, batch, role, 0,
                                     None if variant == 'opencv_4.12' else 0]
                                     for role in ['anchor_before', 'anchor_after']]
                    before_after_t.append(b['ns_per_call'] / a['ns_per_call'])
                    before_after_c.append((b['core_cycles_user'] / b['iterations']) /
                                         (a['core_cycles_user'] / a['iterations']))
                    all_refs.extend([a, b, raw_lookup[repeat, cid, variant, batch, 'grid', 0,
                                                    None if variant == 'opencv_4.12' else 0]])
                anchors.append({'repeat': repeat, 'case_id': cid, 'variant': variant,
                    'anchor_after_before_min': min(before_after_t), 'anchor_after_before_median': st.median(before_after_t),
                    'anchor_after_before_max': max(before_after_t),
                    'anchor_cycle_after_before_min': min(before_after_c),
                    'anchor_cycle_after_before_max': max(before_after_c),
                    'all21_reference_time_spread': spread([r['ns_per_call'] for r in all_refs]),
                    'all21_reference_cycle_spread': spread([r['core_cycles_user'] / r['iterations'] for r in all_refs])})
    for case in config['cases']:
        for variant in case['operations']:
            values = [lookup[repeat, case['case_id'], variant, 0, None if variant == 'opencv_4.12' else 0]
                      for repeat in range(1, 4)]
            process_reference.append({'case_id': case['case_id'], 'variant': variant,
                'process_cell00_us': json.dumps([r['median_ns'] / 1000 for r in values]),
                'process_cell00_Mcycles': json.dumps([r['median_cycles'] / 1e6 for r in values]),
                'time_process_range': spread([r['median_ns'] for r in values]),
                'cycle_process_range': spread([r['median_cycles'] for r in values])})
    mappings, checks = [], []
    for repeat in range(1, 4):
        folder = attempt / f'repeat-{repeat}'
        allocations = {r['case_id']: r for r in lines(folder / 'allocations.jsonl')}
        checks.extend(lines(folder / 'output_checks.jsonl'))
        calibration = lines(folder / 'calibration.jsonl')
        cal = {(r['case_id'], r['variant'], r['input_slot'], r['output_slot']): r for r in calibration}
        assert len(cal) == len(calibration) == 88
        for r in rows:
            if r['repeat'] == repeat:
                assert r['iterations'] == cal[r['case_id'], r['variant'], r['input_slot'], r['output_slot']]['iterations']
        for cid, allocation in allocations.items():
            for stage in ['before', 'after']:
                maps = read(folder / f'{cid}-maps-{stage}.json')
                for kind in ['inputs', 'outputs']:
                    for record in allocation[kind]:
                        address = int(record['address'], 16)
                        region = next(line for line in maps['maps'].splitlines()
                            if int(line.split()[0].split('-')[0], 16) <= address < int(line.split()[0].split('-')[1], 16))
                        start = region.split('-')[0]
                        numa = next(line for line in maps['numa_maps'].splitlines() if line.startswith(start + ' '))
                        mappings.append({'repeat': repeat, 'case_id': cid, 'stage': stage, 'pool': kind,
                            'slot': record['slot'], 'address': record['address'], 'map': region, 'numa_map': numa,
                            'scope': 'Mapping-level NUMA counts can cover multiple adjacent mmap calls; no physical frame identity.'})
    assert len(checks) == 792 and all(r['passed'] and math.isfinite(r['max_scaled_error']) and
                                   0 <= r['max_scaled_error'] <= 1 for r in checks)
    observers = lines(attempt / 'core_activity.jsonl')
    sibling = [v['busy_fraction'] for r in observers for cpu, v in r['activity'].items()
               if int(cpu) != 18 and v['busy_fraction'] is not None]
    quiet = [r for f in [attempt / 'quiet_windows.jsonl'] + sorted(attempt.glob('repeat-*/quiet_windows.jsonl'))
             for r in lines(f)]
    diagnostics = {'accepted_batches': len(rows), 'output_checks': len(checks),
        'maximum_absolute_error': max(r['max_abs'] for r in checks),
        'maximum_error_as_fraction_of_tolerance': max(r['max_scaled_error'] for r in checks),
        'minimum_batch_ms': min(r['elapsed_ns'] for r in rows) / 1e6,
        'median_batch_ms': st.median(r['elapsed_ns'] for r in rows) / 1e6,
        'maximum_batch_ms': max(r['elapsed_ns'] for r in rows) / 1e6,
        'total_accepted_timing_seconds': sum(r['elapsed_ns'] for r in rows) / 1e9,
        'minimum_thread_cpu_over_elapsed': min(r['thread_cpu_ns'] / r['elapsed_ns'] for r in rows),
        'descheduling_flags': sum(r['possible_descheduling'] for r in rows),
        'major_faults': sum(r['major_faults'] for r in rows), 'minor_faults': sum(r['minor_faults'] for r in rows),
        'context_switches': sum(r['voluntary_context_switches'] + r['involuntary_context_switches'] for r in rows),
        'observer_windows': len(observers), 'sibling_windows_above10pct': sum(x > .1 for x in sibling),
        'maximum_sibling_busy': max(sibling), 'quiet_windows': len(quiet),
        'failed_quiet_windows': sum(not r['passed'] for r in quiet),
        'hardware_counter_running_ratios': sorted(set(r['counter_running_ratio'] for r in rows)),
        'host_thp_setting': read(attempt / 'host.json')['transparent_hugepage'],
        'all_base_page_offsets': sorted({r['input_buffer']['page_offset'] for r in rows} |
            {r['output_buffer']['page_offset'] for r in rows if r['output_buffer']}),
        'normalization_scope': 'Supplemental per-round division by the median of the two same-variant reference anchors; assumes no abrupt hidden drift. Raw official data unchanged.',
        'replication_scope': 'Three independent processes; seven repeated batches/condition within each. Allocation labels are process-local.'}
    for name, values in [('cell_medians.csv', cells), ('case_summary.csv', summaries),
        ('conditional_spreads.csv', conditional), ('fast_slow_input_pairs.csv', pair_samples),
        ('round_normalized_cells.csv', normalized), ('reference_drift_summary.csv', anchors),
        ('process_reference.csv', process_reference), ('backing_maps.csv', mappings)]:
        save_csv(out / name, values)
    with (out / 'diagnostics.json').open('x') as f:
        json.dump(diagnostics, f, indent=2); f.write('\n')
    print(json.dumps(diagnostics, indent=2))
    print('Independent grid medians matched every archived grid condition.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('attempt', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    analyze(args.attempt, args.out)
