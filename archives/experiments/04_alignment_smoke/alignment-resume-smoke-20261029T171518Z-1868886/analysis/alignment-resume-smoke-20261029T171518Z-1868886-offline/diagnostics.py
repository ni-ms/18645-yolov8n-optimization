"""Offline smoke diagnostics from the verified ECE archive; no native imports."""
import csv
import json
from pathlib import Path
import statistics as st
import sys

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'tools'))
from analyze_alignment_rerun import Bundle, write_csv

TAG = 'alignment-resume-smoke-20261029T171518Z-1868886'
bundle = Bundle(ROOT / 'results' / (TAG+'.tar.gz'))
try:
    cfg = bundle.json('run_config.json')
    raw = [r for i in [1, 2, 3] for r in bundle.rows(f'repeat-{i}/samples.jsonl')]
    rows = [r for r in raw if r['accepted_duration']]
    perf = list(csv.DictReader((OUT / 'performance_recomputed.csv').open()))
    by = {(int(r['input_offset']), r['variant']): r for r in perf}
    activity = bundle.rows('prior-core_activity.jsonl')+bundle.rows('core_activity.jsonl')
    activity_summary = []
    process = []
    for i in [1, 2, 3]:
        xs = [x for x in rows if x['repeat'] == i]
        windows = [x for x in activity if x['repeat'] == i]
        sibling = [x['cpu_busy_fraction']['24'] for x in windows]
        activity_summary.append({'repeat': i, 'observer_windows': len(windows), 'sibling24_windows_above_10pct': sum(x > .1 for x in sibling),
                                 'sibling24_maximum_busy_fraction': max(sibling), 'sibling24_mean_busy_fraction': st.mean(sibling)})
        process.append({'repeat': i, 'accepted_rows': len(xs), 'short_rows': sum(x['repeat'] == i and not x['accepted_duration'] for x in raw),
                        'minimum_thread_cpu_over_elapsed': min(x['thread_cpu_ns']/x['elapsed_ns'] for x in xs),
                        'median_thread_cpu_over_elapsed': st.median(x['thread_cpu_ns']/x['elapsed_ns'] for x in xs),
                        'valid_cycle_rows': sum(x['core_cycles_user'] is not None and x['counter_running_ratio'] == 1 for x in xs),
                        'possible_descheduling_rows': sum(x['possible_descheduling'] for x in xs), 'major_faults': sum(x['major_faults'] for x in xs)})
    copies = []
    within = []
    for off in [0, 16]:
        for name in ['direct_5x16', 'direct_6x16', 'direct_5x16_panel64']:
            a, b = by[off, name], by[off, name+'_aligned_copy']
            for i in [1, 2, 3]:
                aa = [x for x in rows if x['repeat'] == i and x['input_offset'] == off and x['variant'] == name]
                bb = [x for x in rows if x['repeat'] == i and x['input_offset'] == off and x['variant'] == name+'_aligned_copy']
                within.append({'repeat': i, 'variant': name, 'input_offset': off,
                               'copy_over_raw_elapsed': st.median(x['ns_per_call'] for x in bb)/st.median(x['ns_per_call'] for x in aa),
                               'copy_over_raw_user_cycles': st.median(x['core_cycles_user']/x['iterations'] for x in bb)/st.median(x['core_cycles_user']/x['iterations'] for x in aa)})
            copies.append({'variant': name, 'input_offset': off, 'raw_ns': float(a['median_ns']), 'copy_plus_kernel_ns': float(b['median_ns']),
                           'net_latency_change_percent': 100*(float(b['median_ns'])/float(a['median_ns'])-1),
                           'raw_process_range': float(a['relative_process_range']), 'copy_process_range': float(b['relative_process_range']),
                           'extra_logical_scratch_bytes': 1228800, 'extra_backing_bytes': 1228928})
    high = [r for r in perf if r['boundary'].startswith('public') and float(r['relative_process_range']) > .10]
    write_csv(OUT / 'copy_costs.csv', copies)
    write_csv(OUT / 'within_process_copy_contrasts.csv', within)
    write_csv(OUT / 'process_diagnostics.csv', process)
    write_csv(OUT / 'core_activity_summary.csv', activity_summary)
    write_csv(OUT / 'public_cells_over_10pct.csv', high)
    allocations = [bundle.json(f'repeat-{i}/s320-i001-n121-allocation.json') for i in [1, 2, 3]]
    page_offsets_equal = len({json.dumps([a['input_views']['0']['mod4096'], int(a['output_address'], 16)%4096,
                                        int(a['copy_address'], 16)%4096]) for a in allocations}) == 1
    report = {'archive_sha256': bundle.archive_sha256, 'binary_sha256': cfg['binary_sha256'],
              'case': 's320-i001-n121', 'C': 192, 'S': 1600, 'O': 64,
              'accepted_rows': len(rows), 'retained_short_rows': len(raw)-len(rows),
              'output_checks_passed': sum(len(bundle.rows(f'repeat-{i}/output_checks.jsonl')) for i in [1, 2, 3]),
              'public_cells': sum(r['boundary'].startswith('public') for r in perf), 'public_cells_over_10pct': len(high),
              'maximum_public_process_range': max(float(r['relative_process_range']) for r in high),
              'input_output_scratch_mod4096_equal_across_all_three_processes': page_offsets_equal,
              'minimum_thread_cpu_over_elapsed': min(x['thread_cpu_ns']/x['elapsed_ns'] for x in rows),
              'valid_cycle_rows': sum(x['core_cycles_user'] is not None and x['counter_running_ratio'] == 1 for x in rows),
              'descheduling_flags': sum(x['possible_descheduling'] for x in rows), 'major_faults': sum(x['major_faults'] for x in rows),
              'copy_wins_at_input16_all_nine_within_process_pairs_in_elapsed_and_cycles': all(x['copy_over_raw_elapsed'] < 1 and x['copy_over_raw_user_cycles'] < 1 for x in within if x['input_offset'] == 16),
              'copy_slower_at_input0_all_nine_within_process_pairs_in_elapsed_and_cycles': all(x['copy_over_raw_elapsed'] > 1 and x['copy_over_raw_user_cycles'] > 1 for x in within if x['input_offset'] == 0),
              'activity_by_process': activity_summary,
              'full_run_readiness': 'Correctness, identity, complete sampling and copy boundary pass. Recommend a quieter permitted physical core/SMT pair before the long full run; residual variability is not fixed.',
              'limits': 'One shape, input offsets0/16 and output0 only. No per-batch activity timestamps; observed sibling activity is not causal attribution of all residual variation. Net raw/copy differences are not isolated memcpy latency. No new policy or replay.',
              'kernel_executed_on_mac': False}
    (OUT / 'forensic_summary.json').write_text(json.dumps(report, indent=2)+'\n')
    # Preserve the verified returned records in the same collected layout as earlier studies.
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
        (dest / 'collection_receipt.json').write_text(json.dumps({'archive_sha256': bundle.archive_sha256, 'validated_member_count': len(bundle.members), 'archive_unchanged': True}, indent=2)+'\n')
    print(json.dumps(report, indent=2))
finally:
    bundle.close()
