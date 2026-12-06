"""Offline interpretation of the verified full ECE alignment study; stdlib only."""
import collections as co
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path
import statistics as st
import sys

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
TAG = 'alignment-rerun-full-20261029T174515Z-1883027'
sys.path.insert(0, str(ROOT / 'tools'))
from analyze_alignment_rerun import Bundle, write_csv

sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
table = lambda name: list(csv.DictReader((OUT / name).open()))
bundle = Bundle(ROOT / 'results' / (TAG+'.tar.gz'))
try:
    cfg = bundle.json('run_config.json')
    host = bundle.json('host.json')
    assert host['cpu'] == 18 and host['siblings'] == [18, 38]
    baseline = ROOT / 'results/collected/suite-target-20261029T024716Z'
    assert sha(baseline/'build/libp2.so') == cfg['binary_sha256']
    for name, h in cfg['compiled_source_hashes'].items():
        assert sha(ROOT/name) == h
        if (baseline/name).is_file():
            assert sha(baseline/name) == h
    for name, h in cfg['input_hashes'].items():
        assert sha(ROOT/name) == h
    raw = [x for i in [1, 2, 3] for x in bundle.rows(f'repeat-{i}/samples.jsonl')]
    accepted = [x for x in raw if x['accepted_duration']]
    perf = table('performance_recomputed.csv')
    pairs = table('controlled_comparisons.csv')
    place = table('input_placement_contrasts.csv')
    selections = table('tested_placement_tie_sets.csv')
    by = {(x['case_id'], int(x['input_offset']), x['variant']): x for x in perf}
    pl = {(x['case_id'], x['variant']): x for x in place}
    activity = bundle.rows('core_activity.jsonl')
    process_stats = []
    for rep in [1, 2, 3]:
        xs = [x for x in accepted if x['repeat'] == rep]
        windows = [x for x in activity if x['repeat'] == rep]
        sibling = [x['cpu_busy_fraction']['38'] for x in windows]
        process_stats.append({'repeat': rep, 'accepted_rows': len(xs), 'minimum_thread_cpu_over_elapsed': min(x['thread_cpu_ns']/x['elapsed_ns'] for x in xs),
                              'median_thread_cpu_over_elapsed': st.median(x['thread_cpu_ns']/x['elapsed_ns'] for x in xs),
                              'valid_cycle_rows': sum(x['core_cycles_user'] is not None and x['counter_running_ratio'] == 1 for x in xs),
                              'possible_descheduling_rows': sum(x['possible_descheduling'] for x in xs), 'major_faults': sum(x['major_faults'] for x in xs),
                              'observer_windows': len(windows), 'sibling38_windows_above_10pct': sum(x > .1 for x in sibling),
                              'sibling38_max_busy_fraction': max(sibling), 'sibling38_mean_busy_fraction': st.mean(sibling)})
    geometry = []
    page_phase = co.Counter()
    for c in cfg['cases']:
        _, C, H, W, O = map(int, c['shape_id'].split('x')); S = H*W
        fractions = {off: sum((off+4*S*k+v) % 64 > 32 for k in range(C) for v in [0, 32])/(2*C) for off in [0, 16]}
        row = {'case_id': c['case_id'], 'C': C, 'S': S, 'O': O, 'channel_stride_mod64': (4*S)%64,
               'modeled_full16_load_split_fraction_input0': fractions[0], 'modeled_full16_load_split_fraction_input16': fractions[16],
               'O_mod5': O%5, 'O_mod6': O%6, 'S_mod16': S%16, 'common_1x8_fallback_for_focused_pair': O < 5,
               'model_scope': 'Address geometry of two 32-byte loads, not a hardware split-load count or latency attribution.'}
        for name in ['direct_5x16', 'direct_6x16', 'direct_5x16_panel64']:
            row[name+'_time16_over_0'] = float(pl[c['case_id'], name]['offset16_over_offset0'])
            row[name+'_placement_decision'] = pl[c['case_id'], name]['decision']
        geometry.append(row)
        aa = [bundle.json(f'repeat-{i}/'+c['case_id']+'-allocation.json') for i in [1, 2, 3]]
        for key, values in [('input', [x['input_views']['0']['mod4096'] for x in aa]),
                            ('output', [int(x['output_address'], 16)%4096 for x in aa]), ('scratch', [int(x['copy_address'], 16)%4096 for x in aa])]:
            page_phase[key] += int(len(set(values)) == 1)
    pair_counts = []
    for off in [0, 16]:
        for label in sorted({x['comparison'] for x in pairs}):
            xs = [x for x in pairs if int(x['input_offset']) == off and x['comparison'] == label]
            counts = co.Counter('tie' if x['decision'] == 'tie' else 'first' if x['decision'] == x['first'] else 'second' for x in xs)
            pair_counts.append({'input_offset': off, 'comparison': label, 'first_wins': counts['first'], 'second_wins': counts['second'], 'ties': counts['tie']})
    copy_counts = []
    for off in [0, 16]:
        for name in ['direct_5x16', 'direct_6x16', 'direct_5x16_panel64']:
            xs = [x for x in pairs if int(x['input_offset']) == off and x['comparison'] == 'raw_vs_aligned_copy' and x['first'] == name]
            counts = co.Counter('tie' if x['decision'] == 'tie' else 'raw' if x['decision'] == name else 'copy' for x in xs)
            ratios = [float(x['second_over_first']) for x in xs]
            copy_counts.append({'input_offset': off, 'kernel': name, 'copy_wins': counts['copy'], 'raw_wins': counts['raw'], 'ties': counts['tie'],
                                'copy_over_raw_min': min(ratios), 'copy_over_raw_shape_median': st.median(ratios), 'copy_over_raw_max': max(ratios)})
    public = [x for x in perf if x['boundary'].startswith('public')]
    high = [x for x in public if float(x['relative_process_range']) > .1]
    variability = []
    for off in [0, 16]:
        values = [float(x['relative_process_range']) for x in public if int(x['input_offset']) == off]
        variability.append({'input_offset': off, 'public_cells': len(values), 'cells_over_10pct': sum(x > .1 for x in values),
                            'median_process_range': st.median(values), 'maximum_process_range': max(values)})
    peak = []
    for off in [0, 16]:
        for name in ['opencv_4.12', 'direct_5x16', 'direct_6x16', 'direct_5x16_panel64', 'packed_12x8']:
            xs = [x for x in perf if int(x['input_offset']) == off and x['variant'] == name]
            cyc = [float(x['useful_flops_per_user_core_cycle']) for x in xs if x['useful_flops_per_user_core_cycle']]
            peak.append({'input_offset': off, 'variant': name, 'min_useful_GFLOPs': min(float(x['useful_GFLOPs']) for x in xs),
                         'max_useful_GFLOPs': max(float(x['useful_GFLOPs']) for x in xs), 'maximum_useful_flops_per_user_core_cycle': max(cyc),
                         'fraction_of_modeled32_core_cycle_ceiling': max(cyc)/32})
    scout = json.loads((ROOT / 'results/quiet-core-scan-20261029T174515Z-1883027.json').read_text())
    assert scout['scores'][0]['cpu'] == 18 and scout['scores'][0]['siblings'] == [18, 38]
    assert scout['scores'][0]['windows_over_10pct'] == 0 and scout['scores'][0]['maximum_busy_fraction'] <= .1
    start = dt.datetime(2026, 10, 29, 17, 45, 15, tzinfo=dt.timezone.utc)
    last = dt.datetime.fromisoformat(activity[-1]['utc'])
    summary = {'archive_sha256': bundle.archive_sha256, 'binary_sha256': cfg['binary_sha256'], 'cpu': 18, 'siblings': [18, 38],
               'cases': len(cfg['cases']), 'accepted_rows': len(accepted), 'retained_short_rows': len(raw)-len(accepted),
               'output_checks_passed': sum(len(bundle.json(f'repeat-{i}/output_checks.json')['records']) for i in [1, 2, 3]),
               'valid_hardware_user_cycle_rows': sum(x['core_cycles_user'] is not None and x['counter_running_ratio'] == 1 for x in accepted),
               'possible_descheduling_rows': [x for x in accepted if x['possible_descheduling']], 'major_faults': sum(x['major_faults'] for x in accepted),
               'public_cells': len(public), 'public_cells_over_10pct': len(high), 'variability_by_offset': variability,
               'process_diagnostics': process_stats, 'same_external_mod4096_across_all_processes_case_counts': dict(page_phase),
               'total_accepted_batch_minutes': sum(x['elapsed_ns'] for x in accepted)/6e10,
               'observed_start_to_last_activity_minutes': (last-start).total_seconds()/60,
               'duration_scope': 'Run-name launch timestamp to last observer record; excludes final summarization/archive transfer, not exact end-to-end time.',
               'shape_counts_by_channel_stride_mod64': dict(co.Counter(x['channel_stride_mod64'] for x in geometry)),
               'scratch_logical_bytes_min': min(4*x['C']*x['S'] for x in geometry), 'scratch_logical_bytes_max': max(4*x['C']*x['S'] for x in geometry),
               'tie_set_intersection_by_offset': {off: sorted(set.intersection(*(set(json.loads(x['tied_variants_json'])) for x in selections if int(x['input_offset']) == off))) for off in [0, 16]},
               'new_policy_selected_or_replayed': False, 'kernel_execution_on_mac': False,
               'remaining': 'Exact hardware cause, all legal placements/internal context states, native copy/dispatch implementation and validation of any newly selected policy: _____ <to do>'}
    for name, rows in [('pair_counts.csv', pair_counts), ('copy_counts.csv', copy_counts), ('stride_alignment_model.csv', geometry),
                       ('process_diagnostics.csv', process_stats), ('public_cells_over_10pct.csv', high), ('variability_summary.csv', variability), ('public_peak_comparison.csv', peak)]:
        write_csv(OUT / name, rows)
    (OUT / 'forensic_summary.json').write_text(json.dumps(summary, indent=2)+'\n')
    dest = ROOT / 'results/collected' / TAG
    if not dest.exists():
        dest.mkdir(parents=True)
        for name, member in bundle.members.items():
            path = dest / name
            if member.isdir():
                path.mkdir(parents=True, exist_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(bundle.tar.extractfile(member).read())
        (dest / 'collection_receipt.json').write_text(json.dumps({'archive_sha256': bundle.archive_sha256, 'validated_member_count': len(bundle.members),
                                                               'original_suite_binary_rehashed': cfg['binary_sha256'], 'frozen_tensor_hashes_rehashed': len(cfg['input_hashes'])}, indent=2)+'\n')
    print(json.dumps(summary, indent=2))
finally:
    bundle.close()
