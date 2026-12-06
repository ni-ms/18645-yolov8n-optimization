"""Assembly-free independent reconciliation of coarse phase diagnostic records."""
from pathlib import Path
import argparse
import collections
import csv
import json
import statistics
from review_systematic_region_profile_v1 import extract_verified, require, sha, read, rows


def review(package, dest):
    require(sha(package) == Path(str(package) + '.sha256').read_text().split()[0], 'Export checksum differs')
    inventory = extract_verified(package, dest)
    attempts = sorted((dest / 'results/raw').glob('phase-timing-v1-run-*'))
    require(len(attempts) == 1, 'Review one diagnostic attempt at a time')
    raw = attempts[0]
    require(read(raw / 'complete.json')['passed'], 'Incomplete diagnostic')
    config = read(raw / 'run_config.json')
    identity = read(raw / 'build/identity.json')
    require(sha(raw / 'build/libpanel5_candidate.so') == identity['libpanel5_candidate.so'], 'Library identity differs')
    for log in ['guard.log', 'sanitizers.log']:
        require('PASS: 24432 candidate-library calls across 3053 shapes' in (raw / 'build' / log).read_text(), 'Guard gate incomplete')
    validation = read(raw / 'candidate_validation.json')
    require(validation['passed'] and validation['checks'] == 280 and validation['cases'] == 35 and
            validation['all_bitwise_original'] and validation['candidate_sha256'] == identity['libpanel5_candidate.so'], 'Numerical gates incomplete')
    labels = ['compact_uninstrumented', 'compact_phase_timed', 'frozen_working_baseline', 'frozen_90_reference']
    states = [(0, 0), (1, 0), (0, 16)]
    pairs = []
    separate16 = []
    all_samples = []
    empty = []
    pids = []
    check_count = 0
    for repeat in range(1, 4):
        p = raw / f'repeat-{repeat}'
        complete = read(p / 'complete.json')
        require(complete['passed'] and complete['accepted_rows'] == 126, 'Worker timing grid incomplete')
        alloc = read(p / 'allocations.json')
        require(alloc['affinity'] == [18] and alloc['same_context_two_new_variants'] and alloc['separate_reference_contexts'], 'Context controls differ')
        require(alloc['exact_baseline_sha256'] == config['frozen_tile']['sha256'] == '533ab30d7c4b445e807a8ff0a6a9ed283512cc332b19fc326b574accc8c621c1', 'Frozen reference changed')
        require(alloc['historical90_sha256'] == config['frozen_tail']['sha256'] == 'bd709f01c095dcdbab8bb42685f02139d1d419d0cbaeb23acdcfda839ef772fd', 'Historical reference changed')
        require(alloc['output']['mod64'] == 0 and {(x['slot'], x['offset'], x['page_offset']) for x in alloc['inputs']} ==
                {(0, 0, 0), (1, 0, 0), (0, 16, 16)}, 'Buffer state mismatch')
        pids.append(alloc['pid'])
        checks = rows(p / 'output_checks.jsonl')
        expected = {(label, slot, offset, stage) for label in labels + ['original_anchor']
                    for slot, offset in states for stage in ['prefault', 'before', 'after']}
        require(len(checks) == 45 and all(row['passed'] for row in checks) and
                {(row['label'], row['slot'], row['offset'], row['stage']) for row in checks} == expected, 'Output checks incomplete')
        check_count += len(checks)
        samples = rows(p / 'samples.jsonl')
        all_samples += samples
        accepted = [row for row in samples if row['accepted_duration']]
        require(len(accepted) == 126 and len(rows(p / 'calibration.jsonl')) == 15, 'Timing/calibration count mismatch')
        for row in samples:
            require(row['core_cycles_user'] is not None and row['counter_running_ratio'] >= .99, 'Invalid batch counter')
            require(not row['accepted_duration'] or row['elapsed_ns'] >= 50_000_000, 'Short accepted sample')
            require(abs(row['cycles_per_call'] - row['core_cycles_user'] / row['iterations']) < 1e-7, 'Cycle normalization differs')
            phase = row['phase_counts']
            if row['label'] == 'compact_phase_timed':
                require(phase['calls'] == row['iterations'] and phase['panels'] == 7 * row['iterations'] and phase['invalid_reads'] == 0,
                        'Phase clocks were inactive or incomplete')
                require(phase['inner_cycles'] >= phase['copy_cycles'] + phase['compute_cycles'] + phase['fence_cycles'] > 0, 'Phase intervals overlap or underflow')
                require(phase['inner_cycles'] <= row['core_cycles_user'], 'Inner intervals exceed complete public batch')
        for slot, offset in states:
            grouped = {label: [row for row in accepted if (row['label'], row['slot'], row['offset']) == (label, slot, offset)] for label in labels}
            require(all(len(v) == 7 and {row['round'] for row in v} == set(range(7)) for v in grouped.values()), 'Unbalanced rounds')
            for rnd in range(7):
                anchor = [row for row in accepted if (row['label'], row['slot'], row['offset'], row['round']) == ('original_anchor', slot, offset, rnd)]
                require(len(anchor) == 2 and {row['position'] for row in anchor} == {0, 5}, 'Bracketing anchors missing')
            med = {label: statistics.median(row['cycles_per_call'] for row in values) for label, values in grouped.items()}
            phases = {}
            for field in ['copy_cycles', 'compute_cycles', 'fence_cycles', 'inner_cycles']:
                phases[field] = statistics.median(row['phase_counts'][field] / row['iterations'] for row in grouped['compact_phase_timed'])
            phases['public_residual_cycles'] = statistics.median((row['core_cycles_user'] - row['phase_counts']['copy_cycles'] -
                row['phase_counts']['compute_cycles'] - row['phase_counts']['fence_cycles']) / row['iterations'] for row in grouped['compact_phase_timed'])
            result = dict(repeat=repeat, slot=slot, offset=offset, median_cycles=med, instrumented_phase_medians=phases,
                          copy_fraction_of_instrumented_public=statistics.median(row['phase_counts']['copy_cycles'] / row['core_cycles_user'] for row in grouped['compact_phase_timed']),
                          instrumented_over_same_library=med['compact_phase_timed'] / med['compact_uninstrumented'] - 1,
                          instrumented_over_exact_baseline=med['compact_phase_timed'] / med['frozen_working_baseline'] - 1,
                          recompiled_control_over_exact_baseline=med['compact_uninstrumented'] / med['frozen_working_baseline'] - 1)
            (pairs if offset == 0 else separate16).append(result)
        cost = read(p / 'empty_probe.json')
        require(cost['pairs'] == 10000 and cost['hardware_counter_running'] > 0 and cost['minimum_cycles'] > 0 and
                cost['minimum_cycles'] <= cost['mean_cycles'] <= cost['maximum_cycles'] and cost['mean_cycles'] == cost['sum_cycles'] / 10000, 'Empty counter probe invalid')
        empty.append(dict(repeat=repeat, **cost))
    require(len(set(pids)) == 3 and len(pairs) == 6 and len(separate16) == 3 and check_count == 135, 'Process/grid mismatch')
    result = dict(passed=True, run=raw.name, source_library_sha256=identity['libpanel5_candidate.so'], baseline_frozen=True,
        returned_hashes_verified=len(inventory['returned_files_sha256']), native_archive_checks=inventory['native_attempt_checks'],
        optimized_and_sanitizer_guard_calls_each=24432, guard_shapes_each=3053, numerical_checks=280, captures=35,
        processes=3, independent_pids=pids, accepted_batches=378, output_checks=check_count,
        short_attempts_retained=sum(not row['accepted_duration'] for row in all_samples),
        descheduling_flags_retained=sum(row['possible_descheduling'] for row in all_samples),
        minimum_counter_running_ratio=min(row['counter_running_ratio'] for row in all_samples),
        minimum_thread_cpu_over_elapsed=min(row['thread_cpu_ns'] / row['elapsed_ns'] for row in all_samples),
        six_aligned_pairs=pairs, separate_input_plus16_pairs=separate16, empty_counter_probe=empty,
        aligned_ranges={field: [min(row[field] for row in pairs), max(row[field] for row in pairs)] for field in
                        ['copy_fraction_of_instrumented_public', 'instrumented_over_same_library', 'instrumented_over_exact_baseline', 'recompiled_control_over_exact_baseline']},
        phase_cycle_ranges={field: [min(row['instrumented_phase_medians'][field] for row in pairs), max(row['instrumented_phase_medians'][field] for row in pairs)] for field in pairs[0]['instrumented_phase_medians']},
        new_optimization_or_full_five_frame=False,
        limits='Observed intervals in an instrumented program, not exact exclusive phase costs of the frozen binary. LFENCE/RDPMC, bookkeeping, code placement and register allocation can perturb the call. Deferred stores/cache effects can be charged to later phases. No timer-cost subtraction, no phase-fraction speedup forecast, no TSC conversion. All attempts retained; +16 separate; inherited export one-process prose superseded additively by three verified PIDs.')
    with (dest / 'verification.json').open('x') as f:
        json.dump(result, f, indent=2)
        f.write('\n')
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('package', type=Path)
    p.add_argument('destination', type=Path)
    a = p.parse_args()
    result = review(a.package, a.destination)
    print(json.dumps({k: result[k] for k in ['passed', 'run', 'aligned_ranges', 'phase_cycle_ranges', 'short_attempts_retained', 'descheduling_flags_retained']}, indent=2))
