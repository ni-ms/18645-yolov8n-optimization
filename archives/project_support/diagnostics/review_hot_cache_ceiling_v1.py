"""Independently verify assembly-free hot-cache timing/counter evidence."""
from pathlib import Path
import argparse
import json
import math
import statistics
from review_systematic_region_profile_v1 import extract_verified, require, sha, read, rows


def review(package, destination):
    require(sha(package) == Path(str(package) + '.sha256').read_text().split()[0], 'Export checksum differs')
    inventory = extract_verified(package, destination)
    require(all('/native_mca/' not in n for n in inventory['returned_files_sha256']), 'Raw MCA data must stay on ECE')
    runs = list((destination / 'results/raw').glob('hot-cache-ceiling-v1-run-*'))
    require(len(runs) == 1, 'Review one run; no pooling')
    run = runs[0]
    complete = read(run / 'complete.json')
    require(complete['passed'] and complete['accepted_rows'] == 567, 'Incomplete study')
    identity = read(run / 'build/identity.json')
    require(sha(run / 'build/libpanel5_candidate.so') == identity['libpanel5_candidate.so'], 'Library identity differs')
    for name in ['guard.log', 'sanitizers.log']:
        require('PASS: 24432 candidate-library calls across 3053 shapes' in (run / 'build' / name).read_text(), 'Public guard gate incomplete')
    for name in ['hot-guard.log', 'hot-sanitizers.log']:
        require('PASS: 360 hot-API checks' in (run / 'build' / name).read_text(), 'Supplemental guard gate incomplete')
    numerical = read(run / 'candidate_validation.json')
    require(numerical['passed'] and numerical['checks'] == 280 and numerical['cases'] == 35 and numerical['all_bitwise_original'], 'Numerical gate incomplete')
    cfg = read(run / 'run_config.json')
    manifest = read(run / 'diagnostic_sources/manifest.json')['files']
    require(all(sha(run / 'diagnostic_sources' / n) == digest for n, digest in manifest.items()), 'Source manifest differs')
    counter_text = (run / 'diagnostic_sources/counters.cpp').read_text()
    require(all(s in counter_text for s in ['a.exclude_kernel=1', 'a.exclude_hv=1', 'PERF_COUNT_HW_CPU_CYCLES', 'PERF_COUNT_HW_INSTRUCTIONS', 'PERF_TYPE_RAW']), 'Counter modes differ')
    resolution = (run / 'build/event-resolution.txt').read_text().lower()
    require('mem_load_uops_retired.l1_miss' in resolution and '0xd1' in resolution and '0x8' in resolution, 'Event resolution differs')
    model = read(run / 'hot_ceiling_inspection.json')
    require(model['passed'] and model['ECE_only_inspection'] and not model['raw_assembly_or_instruction_reports_exported'], 'Native model inspection incomplete')
    for record in model['records'].values():
        require(record['vector_FMAs'] == 48 and record['vector_stack_references'] == 0 and record['model']['Iterations'] == 10000, 'Unexpected modeled body')
    labels = ['hot_one_group', 'hot_42_groups', 'empty_wrapper', 'compact_diagnostic_a', 'compact_diagnostic_b', 'frozen_working_baseline', 'frozen_90_reference']
    states = [(0, 0), (1, 0), (0, 16)]
    pairs, offset_pairs, accepted_all, all_rows, pids = [], [], [], [], []
    for repeat in range(1, 4):
        p = run / f'repeat-{repeat}'
        done = read(p / 'complete.json')
        require(done['passed'] and done['accepted_rows'] == 189, 'Incomplete worker')
        alloc = read(p / 'allocations.json')
        require(alloc['affinity'] == [18] and alloc['hot_tile_calls_per_entry'] == 1050 and alloc['one_shared_output_address_pattern'], 'Diagnostic controls differ')
        require(alloc['exact_baseline_sha256'] == '533ab30d7c4b445e807a8ff0a6a9ed283512cc332b19fc326b574accc8c621c1', 'Frozen baseline differs')
        require(alloc['output']['mod64'] == 0 and {(x['slot'], x['offset'], x['page_offset']) for x in alloc['inputs']} == {(0, 0, 0), (1, 0, 0), (0, 16, 16)}, 'Buffer states differ')
        pids.append(alloc['pid'])
        checks = rows(p / 'output_checks.jsonl')
        require(len(checks) == 72 and all(row['passed'] for row in checks) and
                {(r['label'], r['slot'], r['offset'], r['stage']) for r in checks} ==
                {(label, slot, offset, stage) for label in labels + ['original_anchor'] for slot, offset in states
                 for stage in ['prefault', 'before', 'after']}, 'Output checks incomplete')
        micro = rows(p / 'micro_group_checks.jsonl')
        require(len(micro) == 42 and {r['group'] for r in micro} == set(range(42)) and all(r['passed'] for r in micro), 'Captured group checks incomplete')
        rr = rows(p / 'samples.jsonl')
        accepted = [r for r in rr if r['accepted_duration']]
        all_rows.extend(rr)
        accepted_all.extend(accepted)
        require(len(accepted) == 189 and len(rows(p / 'calibration.jsonl')) == 24, 'Timing/calibration grid differs')
        for r in rr:
            require(r['core_cycles_user'] is not None and r['counter_running_ratio'] >= .99 and r['raw_event'] == '0x08d1', 'Counter invalid')
            require(r['group_time_enabled'] > 0 and r['group_time_running'] / r['group_time_enabled'] >= .99, 'Counter group multiplexed')
            require(not r['accepted_duration'] or r['elapsed_ns'] >= 50_000_000, 'Short accepted batch')
            require(math.isclose(r['cycles_per_call'], r['core_cycles_user'] / r['iterations'], rel_tol=1e-12), 'Cycle arithmetic differs')
            if r['label'] in labels[:2]:
                # Mandatory arithmetic/load subset: (48FMA+24broadcast+8load)*64.
                # Do not assume retired-instruction treatment of fused control.
                require(r['group_instructions'] / r['iterations'] / 1050 >= 5120, 'Expected repeated arithmetic/load work missing')
        for slot, offset in states:
            groups = {label: [r for r in accepted if (r['label'], r['slot'], r['offset']) == (label, slot, offset)] for label in labels}
            require(all(len(v) == 7 and {r['round'] for r in v} == set(range(7)) for v in groups.values()), 'Unbalanced rounds')
            for rnd in range(7):
                anchors = [r for r in accepted if (r['label'], r['slot'], r['offset'], r['round']) == ('original_anchor', slot, offset, rnd)]
                require(len(anchors) == 2 and {r['position'] for r in anchors} == {0, 8}, 'Missing original anchors')
            cycles = {label: statistics.median(r['cycles_per_call'] for r in values) for label, values in groups.items()}
            micro_stats = {}
            for label in labels[:3]:
                values = groups[label]
                micro_stats[label] = dict(cycles_per_tile=cycles[label] / 1050,
                    useful_FMA_peak_fraction=None if label == 'empty_wrapper' else 1612800 / cycles[label],
                    instructions_per_tile=statistics.median(r['group_instructions'] / r['iterations'] / 1050 for r in values),
                    L1_load_misses_per_tile=statistics.median(r['group_l1_load_misses'] / r['iterations'] / 1050 for r in values))
            result = dict(repeat=repeat, slot=slot, offset=offset, cycles_per_entry=cycles, micro_stats=micro_stats,
                hot_cycle_reduction_over_wide=1 - cycles['hot_one_group'] / cycles['hot_42_groups'],
                diagnostic_A_cycle_reduction_vs_exact=1 - cycles['compact_diagnostic_a'] / cycles['frozen_working_baseline'],
                diagnostic_B_cycle_reduction_vs_exact=1 - cycles['compact_diagnostic_b'] / cycles['frozen_working_baseline'])
            (pairs if offset == 0 else offset_pairs).append(result)
    require(len(set(pids)) == 3 and len(accepted_all) == 567 and len(pairs) == 6, 'Process/count mismatch')
    result = dict(passed=True, run=run.name, candidate_sha256=identity['libpanel5_candidate.so'], baseline_unchanged=True,
        returned_hashes_verified=len(inventory['returned_files_sha256']), source_entries_verified=len(manifest),
        native_archive_checks=inventory['native_attempt_checks'], guard_calls_each=24432, guard_shapes_each=3053,
        supplemental_hot_guard_checks_each=360, numerical_checks=280, captures=35, accepted_batches=567,
        output_checks=216, captured_micro_group_checks=126, independent_processes=3,
        six_aligned_pairs=pairs, separate_input_plus16_pairs=offset_pairs, machine_model=model,
        hot_cycle_reduction_over_wide_range=[min(r['hot_cycle_reduction_over_wide'] for r in pairs), max(r['hot_cycle_reduction_over_wide'] for r in pairs)],
        micro_ranges={label: {field: [min(r['micro_stats'][label][field] for r in pairs), max(r['micro_stats'][label][field] for r in pairs)]
                     for field in ['cycles_per_tile', 'instructions_per_tile', 'L1_load_misses_per_tile']} for label in labels[:3]},
        hot_FMA_peak_fraction_range=[min(r['micro_stats']['hot_one_group']['useful_FMA_peak_fraction'] for r in pairs), max(r['micro_stats']['hot_one_group']['useful_FMA_peak_fraction'] for r in pairs)],
        wide_FMA_peak_fraction_range=[min(r['micro_stats']['hot_42_groups']['useful_FMA_peak_fraction'] for r in pairs), max(r['micro_stats']['hot_42_groups']['useful_FMA_peak_fraction'] for r in pairs)],
        short_attempts_retained=len(all_rows) - len(accepted_all), descheduling_flags_retained=sum(r['possible_descheduling'] for r in all_rows),
        minimum_thread_cpu_over_elapsed=min(r['thread_cpu_ns'] / r['elapsed_ns'] for r in all_rows),
        minimum_group_scheduling_ratio=min(r['group_time_running'] / r['group_time_enabled'] for r in all_rows),
        minimum_public_counter_running_ratio=min(r['counter_running_ratio'] for r in all_rows),
        no_new_full_five_frame=True, no_new_production_policy=True,
        limits='Separate microdiagnostic: repeated same input tile and fixed output addresses, no recurring input preparation/4-channel cleanup. Includes call,table,store,fence costs; emptywrapper not subtracted. Hot/wide coefficient working sets differ; counters and model are not exclusive CPU-time partitions or a fulloperator95%speedup prediction. MCA optimistic L1 latency/no cache-hit model; all source/assembly/MCA raw reports remainECE. Backing state for micro affects excluded preparation only. All records and original anchors retained.')
    with (destination / 'verification.json').open('x') as f:
        json.dump(result, f, indent=2)
        f.write('\n')
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('package', type=Path)
    p.add_argument('destination', type=Path)
    args = p.parse_args()
    result = review(args.package, args.destination)
    print(json.dumps({k: result[k] for k in ['passed', 'run', 'hot_cycle_reduction_over_wide_range', 'micro_ranges', 'hot_FMA_peak_fraction_range', 'wide_FMA_peak_fraction_range', 'descheduling_flags_retained']}, indent=2))
