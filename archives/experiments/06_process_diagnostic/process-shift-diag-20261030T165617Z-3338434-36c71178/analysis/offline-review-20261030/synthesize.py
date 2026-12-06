"""Offline diagnostic synthesis. Reads frozen evidence; creates new derived files only."""
import collections
import csv
import hashlib
import json
from pathlib import Path
import statistics as st

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
PROJECT = HERE.parents[5]
RAW = BASE / 'collected/results/raw' / BASE.name
OUT = HERE / 'synthesis'


def load(path):
    return json.loads(path.read_text())


def lines(path):
    return [json.loads(x) for x in path.read_text().splitlines()]


def csv_read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def save(name, value):
    with (OUT / name).open('x') as f:
        json.dump(value, f, indent=2)
        f.write('\n')


def csv_write(name, records):
    with (OUT / name).open('x', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)


def main():
    OUT.mkdir(exist_ok=False)
    config = load(RAW / 'run_config.json')
    expected = load(RAW / 'diagnostic_sources/config.json')
    assert {k: config[k] for k in expected} == expected
    assert config['config_sha256'] == sha(RAW / 'diagnostic_sources/config.json')
    manifest = load(RAW / 'diagnostic_sources/manifest.json')
    assert sha(RAW / 'diagnostic_sources/manifest.json') == sha(PROJECT / 'diagnostics/three_case_v1/manifest.json')
    for name, digest in manifest['files'].items():
        assert sha(RAW / 'diagnostic_sources' / name) == digest
    for name, digest in config['input_hashes'].items():
        assert sha(PROJECT / name) == digest
    assert load(RAW / 'protected_files_before.json') == load(RAW / 'protected_files_after.json')
    assert load(RAW / 'official_results_check.json')['unchanged'] is True
    recomputation = {}
    for p in sorted((HERE / 'recomputed').iterdir()):
        assert p.read_bytes() == (RAW / 'analysis' / p.name).read_bytes()
        recomputation[p.name] = sha(p)
    samples = []
    maps = []
    for repeat in [1, 2, 3]:
        folder = RAW / f'repeat-{repeat}'
        env = load(folder / 'environment.json')
        assert env['repeat'] == repeat and env['affinity'] == [18]
        rs = lines(folder / 'samples.jsonl')
        assert {r['pid'] for r in rs} == {env['pid']}
        samples += rs
        alloc = lines(folder / 'allocations.jsonl')
        for case in config['cases']:
            aa = [a for a in alloc if a['case_id'] == case['case_id']]
            assert len(aa) == 4 and len({a['native_context_handle'] for a in aa}) == 4
            assert len({a['opencv_python_id'] for a in aa}) == 4
            for key in ['input_backing', 'output_backing', 'input_views', 'output_views', 'source_weights', 'source_bias']:
                assert all(a[key] == aa[0][key] for a in aa)
            captured = load(folder / (case['case_id'] + '-maps.txt.json'))
            for key in ['input_backing', 'output_backing', 'source_weights', 'source_bias']:
                a = aa[0][key]
                addr = int(a['address'], 16)
                mapping = next(l for l in captured['maps'].splitlines() if
                               int(l.split()[0].split('-')[0], 16) <= addr < int(l.split()[0].split('-')[1], 16))
                low = int(mapping.split()[0].split('-')[0], 16)
                numa = next(l for l in captured['numa_maps'].splitlines() if int(l.split()[0], 16) == low)
                maps.append({'repeat': repeat, 'case_id': case['case_id'], 'buffer': key, 'address': a['address'],
                             'mod4096': a['page_offset'], 'mod2MiB': addr % (2 << 20),
                             'mapping': mapping, 'numa_mapping': numa,
                             'scope': 'Source weights/bias are not owned native-context weights/bias.'})
    observer = lines(RAW / 'core_activity.jsonl')
    diagnostics = []
    for repeat in [1, 2, 3]:
        rs = [r for r in samples if r['repeat'] == repeat]
        ws = [w for w in observer if w['repeat'] == repeat]
        sibling = [w['activity']['38']['busy_fraction'] for w in ws if w['activity']['38']['busy_fraction'] is not None]
        diagnostics.append({'repeat': repeat, 'rows': len(rs),
             'minimum_thread_cpu_over_elapsed': min(r['thread_cpu_ns']/r['elapsed_ns'] for r in rs),
             'median_thread_cpu_over_elapsed': st.median(r['thread_cpu_ns']/r['elapsed_ns'] for r in rs),
             'median_user_cycles_per_thread_ns': st.median(r['core_cycles_user']/r['thread_cpu_ns'] for r in rs),
             'descheduling_flags': sum(r['possible_descheduling'] for r in rs),
             'major_faults': sum(r['major_faults'] for r in rs), 'minor_faults': sum(r['minor_faults'] for r in rs),
             'observer_windows': len(ws), 'sibling_windows_above_10pct': sum(x > .1 for x in sibling),
             'sibling_max_busy_fraction': max(sibling)})
    perf = csv_read(HERE / 'recomputed/per_process_conditions.csv')
    across = csv_read(HERE / 'recomputed/across_process_conditions.csv')
    con = csv_read(HERE / 'recomputed/within_process_contrasts.csv')
    placement = []
    for case in config['cases']:
        cid = case['case_id']
        for name in case['operations']:
            cc = [r for r in con if r['case_id'] == cid and r['variant'] == name and r['contrast'] == 'fresh_context_vs_fixed_same_epoch']
            page = [r for r in perf if r['case_id'] == cid and r['variant'] == name and r['phase'] == 'pages' and r['input_page_offset'] != '16']
            ranges = []
            for repeat in ['1','2','3']:
                times = [float(r['median_ns']) for r in page if r['repeat'] == repeat]
                ranges.append(max(times)/min(times)-1)
            processes = [float(r['relative_process_range']) for r in across if r['case_id'] == cid and r['variant'] == name and r['phase'] == 'pages' and r['input_page_offset'] != '16']
            ref = [r for r in con if r['case_id'] == cid and r['variant'] == name and r['contrast'] == 'input16_reference_vs_aligned']
            placement.append({'case_id': cid, 'variant': name,
                'fresh_over_fixed_min': min(float(r['time_ratio_second_over_first']) for r in cc),
                'fresh_over_fixed_median': st.median(float(r['time_ratio_second_over_first']) for r in cc),
                'fresh_over_fixed_max': max(float(r['time_ratio_second_over_first']) for r in cc),
                'aligned_condition_span_max_over_min_minus1_by_process': json.dumps(ranges),
                'aligned_fixed_placement_process_range_min': min(processes),
                'aligned_fixed_placement_process_range_median': st.median(processes),
                'aligned_fixed_placement_process_range_max': max(processes),
                'aligned_conditions_over_10pct': sum(r > .1 for r in processes),
                'aligned_conditions': len(processes),
                'input16_over_input0_time_ratios': json.dumps([float(r['time_ratio_second_over_first']) for r in ref]),
                'input16_over_input0_cycle_ratios': json.dumps([float(r['cycle_ratio_second_over_first']) for r in ref])})
    index = {(r['case_id'],r['variant'],int(r['input_page_offset']),int(r['output_page_offset']),int(r['repeat'])):r
             for r in perf if r['phase'] == 'pages'}
    pairs = []
    for case in config['cases']:
        names = [('direct_5x16', 'direct_6x16')]
        if 'direct_3x8' in case['operations']:
            names += [('direct_3x8', 'direct_6x16')]
        if 'direct_5x16_panel64' in case['operations']:
            names += [('direct_5x16_panel64','opencv_4.12'), ('direct_5x16_panel64','direct_6x16')]
        else:
            names += [('direct_4x8','opencv_4.12')]
        for first, second in names:
            for off in [0,16]:
                for repeat in [1,2,3]:
                    a,z=[index[case['case_id'],name,off,0,repeat] for name in [first,second]]
                    pairs.append({'case_id':case['case_id'],'input_page_offset':off,'output_page_offset':0,
                         'repeat':repeat,'first':first,'second':second,'first_ns':float(a['median_ns']),
                         'second_ns':float(z['median_ns']), 'second_over_first':float(z['median_ns'])/float(a['median_ns']),
                         'scope':'Matched diagnostic process medians; no official ranking replacement.'})
    bursts=[]
    for w in observer:
        fraction=w['activity']['38']['busy_fraction']
        if fraction is None or fraction <= .1:
            continue
        overlap=[r for r in samples if r['repeat']==w['repeat'] and
                 r['sample_envelope_start']['monotonic_ns'] <= w['after']['end']['monotonic_ns'] and
                 r['sample_envelope_end']['monotonic_ns'] >= w['before']['begin']['monotonic_ns']]
        for r in overlap:
            group=[x for x in samples if all(x[k]==r[k] for k in ['repeat','case_id','phase','epoch','variant','slot','input_page_offset','output_page_offset'])]
            bursts.append({'repeat':r['repeat'],'case_id':r['case_id'],'variant':r['variant'],'phase':r['phase'],
                  'batch':r['batch'],'input_page_offset':r['input_page_offset'],'output_page_offset':r['output_page_offset'],
                  'window':w,'sample':r,
                  'time_over_own_condition_median':r['ns_per_call']/st.median(x['ns_per_call'] for x in group),
                  'cycles_over_own_condition_median':(r['core_cycles_user']/r['iterations'])/st.median(x['core_cycles_user']/x['iterations'] for x in group),
                  'scope':'Co-occurrence only; sample retained, no causal attribution or exclusion.'})
    csv_write('process_diagnostics.csv',diagnostics)
    csv_write('placement_context_summary.csv',placement)
    csv_write('matched_comparison_ratios.csv',pairs)
    csv_write('observed_buffer_mappings.csv',maps)
    save('sibling_burst_overlap.json',bursts)
    save('verification.json',{'run':BASE.name,'archive_sha256':sha(BASE/'bundles'/(BASE.name+'.tar.gz')),
         'returned_unique_attempts':1,'returned_attempts_complete':1,'returned_failed_attempts':0,
         'scope_of_inventory':'Incoming results/ and existing diagnostic archive step, no symlink recursion; copied archive is the same attempt, not a second attempt. Does not assert existence/absence of unreturned remote attempts.',
         'accepted_rows':len(samples),'short_attempts_retained':sum(not r['accepted_duration'] for r in samples),
         'output_checks':sum(len(lines(RAW/f'repeat-{repeat}/output_checks.jsonl')) for repeat in [1,2,3]),
         'minimum_batch_ms':min(r['elapsed_ns'] for r in samples)/1e6,
         'accepted_timed_minutes':sum(r['elapsed_ns'] for r in samples)/60e9,
         'all_counter_running_ratios_equal_one':all(r['counter_running_ratio']==1 for r in samples),
         'all_independent_recomputed_files_identical_to_archived':recomputation,
         'bundle_manifest_exact_match':True,'selected_tensor_hashes_match':True,
         'same_backings_verified_across_all_context_slots':True,
         'four_distinct_live_native_contexts_per_case_verified':True,
         'ece_protected_files_unchanged':len(load(RAW/'protected_files_before.json')),
         'numerical_flags':0,'descheduling_flags':sum(r['possible_descheduling'] for r in samples),
         'official_results_replaced_or_trimmed':False,'kernel_executed_locally':False,'remote_changes':False})
    print(json.dumps({'synthesis':str(OUT),'rows':len(samples),'native_attempts':1,'independent_processes':3},indent=2))


if __name__=='__main__':
    main()
