"""Audit repeatability from existing ECE samples; never filter official data."""
import collections as co
import csv
import json
from pathlib import Path
import statistics as st
import sys

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
OUT = BASE/'outlier-audit'
OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT/'tools'))
from analyze_alignment_rerun import Bundle, write_csv

TAG = 'alignment-rerun-full-20261029T174515Z-1883027'
b = Bundle(ROOT/'results'/(TAG+'.tar.gz'))
try:
    rows = [x for i in [1, 2, 3] for x in b.rows(f'repeat-{i}/samples.jsonl') if x['accepted_duration']]
    groups = co.defaultdict(list)
    for x in rows:
        groups[x['case_id'], x['input_offset'], x['variant'], x['repeat']].append(x)
    perf = list(csv.DictReader((BASE/'performance_recomputed.csv').open()))
    public = [x for x in perf if x['boundary'].startswith('public')]
    high = sorted([x for x in public if float(x['relative_process_range']) > .1], key=lambda p: float(p['relative_process_range']), reverse=True)
    spikes = co.Counter()
    stable_but_shifted = 0
    quality = []
    batch_details = []
    for p in public:
        cid, off, name = p['case_id'], int(p['input_offset']), p['variant']
        within = []
        for i in [1, 2, 3]:
            g = groups[cid, off, name, i]
            median = st.median(x['ns_per_call'] for x in g)
            within.append((max(x['ns_per_call'] for x in g)-min(x['ns_per_call'] for x in g))/median)
            for x in g:
                ratio = x['ns_per_call']/median
                for threshold in [1.1, 1.2, 1.5, 2.]:
                    spikes[threshold] += ratio > threshold
        if float(p['relative_process_range']) > .1 and max(within) < .1:
            stable_but_shifted += 1
        quality.append({'case_id': cid, 'input_offset': off, 'variant': name,
                        'process_range': float(p['relative_process_range']), 'max_within_process_batch_range': max(within),
                        'process_medians_ns': p['process_medians_ns'],
                        'diagnostic_only_all_within_ranges_below10pct': max(within) < .1})
    examples = []
    for p in high[:5]:
        cid, off, name = p['case_id'], int(p['input_offset']), p['variant']
        for i in [1, 2, 3]:
            g = groups[cid, off, name, i]
            for x in g:
                batch_details.append({'case_id': cid, 'input_offset': off, 'variant': name, 'repeat': i, 'batch': x['batch'],
                                      'ns_per_call': x['ns_per_call'], 'user_cycles_per_call': x['core_cycles_user']/x['iterations'],
                                      'thread_cpu_over_elapsed': x['thread_cpu_ns']/x['elapsed_ns'], 'possible_descheduling': x['possible_descheduling']})
            a = b.json(f'repeat-{i}/{cid}-allocation.json')
            examples.append({'case_id': cid, 'input_offset': off, 'variant': name, 'repeat': i,
                             'median_ns': st.median(x['ns_per_call'] for x in g),
                             'median_user_cycles_per_call': st.median(x['core_cycles_user']/x['iterations'] for x in g),
                             'within_process_range': (max(x['ns_per_call'] for x in g)-min(x['ns_per_call'] for x in g))/st.median(x['ns_per_call'] for x in g),
                             'descheduling_flags': sum(x['possible_descheduling'] for x in g),
                             'input_page_offset': a['input_views']['0']['mod4096']+off,
                             'output_page_offset': int(a['output_address'], 16)%4096,
                             'scratch_page_offset': int(a['copy_address'], 16)%4096,
                             'context_handle_page_offset': int(a['direct_context'], 16)%4096})
    pairs = list(csv.DictReader((BASE/'controlled_comparisons.csv').open()))
    wins = []
    for p in pairs:
        if p['decision'] == 'tie':
            continue
        directions = []
        for i in [1, 2, 3]:
            a = st.median(x['ns_per_call'] for x in groups[p['case_id'], int(p['input_offset']), p['first'], i])
            v = st.median(x['ns_per_call'] for x in groups[p['case_id'], int(p['input_offset']), p['second'], i])
            directions.append(p['first'] if a < v else p['second'])
        wins.append({'case_id': p['case_id'], 'input_offset': int(p['input_offset']), 'comparison': p['comparison'],
                     'first': p['first'], 'second': p['second'], 'official_decision': p['decision'],
                     'per_process_directions': json.dumps(directions), 'all_three_agree_with_official': all(x == p['decision'] for x in directions)})
    flag = next(x for x in rows if x['possible_descheduling'])
    before, after = [], []
    for i in [1, 2, 3]:
        xs = groups[flag['case_id'], flag['input_offset'], flag['variant'], i]
        before.append(st.median(x['ns_per_call'] for x in xs))
        after.append(st.median(x['ns_per_call'] for x in xs if not x['possible_descheduling']))
    sensitivity = {'scope': 'Diagnostic only; no source rows, official tables or decisions changed.',
                   'case_id': flag['case_id'], 'variant': flag['variant'], 'input_offset': flag['input_offset'],
                   'all_sample_process_medians_ns': before, 'diagnostic_without_one_flag_process_medians_ns': after,
                   'official_process_range': (max(before)-min(before))/st.median(before),
                   'diagnostic_process_range': (max(after)-min(after))/st.median(after)}
    summary = {'archive_sha256': b.archive_sha256, 'raw_record_consistency': 'Previously independently verified; no arithmetic/aggregation error found.',
               'public_cells': len(public), 'public_samples': len(public)*21, 'public_cells_with_range_above10pct': len(high),
               'high_range_cells_with_all_three_within_process_ranges_below10pct': stable_but_shifted,
               'public_batches_above_own_process_median_by_threshold': {str(k): v for k, v in spikes.items()},
               'maximum_raw_sample_useful_flops_per_user_cycle': max(x['useful_flops']*x['iterations']/x['core_cycles_user'] for x in rows),
               'direction_checks': {label: {'official_non_ties': sum(x['comparison'] == label for x in wins),
                                          'not_all_three_processes_agree': sum(x['comparison'] == label and not x['all_three_agree_with_official'] for x in wins)}
                                    for label in ['5x16_vs_6x16', 'raw_vs_aligned_copy', 'best_direct_vs_best_packed']},
               'single_flag_sensitivity': sensitivity,
               'interpretation': 'Numerical correctness and record fidelity pass; some timing conditions are not reproducible enough for precise rankings. Tight process-local bands can shift across processes. Cause unisolated; targeted validation justified for decisions relying on unstable cells.',
               'limits': 'Exploratory diagnostics, not new significance tests or outlier-removal rules. Agreement of three processes is not proof of universal reproducibility.',
               'official_data_modified_or_trimmed': False, 'kernel_executed_on_mac': False}
    for name, table in [('cell_repeatability.csv', quality), ('worst_cells_processes.csv', examples),
                        ('worst_cells_raw_batches.csv', batch_details), ('per_process_decision_consistency.csv', wins)]:
        write_csv(OUT/name, table)
    (OUT/'summary.json').write_text(json.dumps(summary, indent=2)+'\n')
    print(json.dumps(summary, indent=2))
finally:
    b.close()
