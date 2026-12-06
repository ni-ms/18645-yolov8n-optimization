"""Independent, assembly-free review of the region/A-A ECE diagnostic export."""
from pathlib import Path
import argparse
import collections
import csv
import hashlib
import json
import math
import statistics
import tarfile


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def extract_verified(package, dest):
    require(not dest.exists(), 'Review destination must be new')
    with tarfile.open(package) as tar:
        members = tar.getmembers()
        for member in members:
            path = Path(member.name)
            require(not path.is_absolute() and '..' not in path.parts and member.isfile(), 'Unsafe export member')
            require(not member.name.endswith(('.s', '.disassembly.txt', '.perf.data')) and '.perf.script.' not in member.name,
                    'Raw target inspection data must stay on ECE')
        inventory = json.load(tar.extractfile('summary_export_inventory.json'))
        expected = inventory['returned_files_sha256']
        require({m.name for m in members} == set(expected) | {'summary_export_inventory.json'}, 'Export inventory mismatch')
        for name, digest in expected.items():
            require(hashlib.sha256(tar.extractfile(name).read()).hexdigest() == digest, 'Returned hash mismatch: ' + name)
        dest.mkdir()
        for member in members:
            target = dest / member.name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as f:
                f.write(tar.extractfile(member).read())
    return inventory


def review(package, dest):
    sidecar = Path(str(package) + '.sha256')
    require(sha(package) == sidecar.read_text().split()[0], 'Export checksum mismatch')
    inventory = extract_verified(package, dest)
    attempts = sorted((dest / 'results/raw').glob('systematic-region-profile-v*-run-*'))
    require(len(attempts) == 1, 'Review one attempt at a time; do not pool')
    source = attempts[0]
    complete = read(source / 'complete.json')
    require(complete['passed'], 'Incomplete native attempt')
    c = read(source / 'diagnostic_sources/config.json')
    require(sha(source / 'build/libpanel5_candidate.so') == c['candidate_sha256'], 'Baseline identity mismatch')
    for log in ['guard.log', 'sanitizers.log']:
        require('PASS: 24432 candidate-library calls across 3053 shapes' in (source / 'build' / log).read_text(), 'Guard gate incomplete')
    validation = read(source / 'candidate_validation.json')
    require(validation['passed'] and validation['checks'] == 280 and validation['cases'] == 35
            and validation['all_bitwise_original'] and validation['candidate_sha256'] == c['candidate_sha256'], 'Numerical gate mismatch')
    pairs, offset_pairs, profiles, anchors = [], [], [], []
    aa_rows = []
    check_count = short_count = descheduled = 0
    min_ratio = 1.
    min_running = 1.
    pids = []
    for repeat in range(1, 4):
        path = source / f'repeat-{repeat}'
        done = read(path / 'complete.json')
        require(done['passed'] and done['aa_batches'] == 84 and done['profile_passes'] == 4, 'Incomplete worker')
        alloc = read(path / 'allocations.json')
        require(alloc['same_context_output_and_callable_both_labels'] and alloc['affinity'] == [18], 'A/A controls mismatch')
        require(alloc['output']['mod64'] == 0 and len(alloc['inputs']) == 3, 'Buffer mismatch')
        require({(x['slot'], x['offset'], x['page_offset']) for x in alloc['inputs']} == {(0, 0, 0), (1, 0, 0), (0, 16, 16)}, 'Input states mismatch')
        pids.append(alloc['pid'])
        checks = rows(path / 'output_checks.jsonl')
        require(len(checks) == 27 and all(row['passed'] for row in checks), 'Timed output gates incomplete')
        require({(row['label'], row['slot'], row['offset'], row['stage']) for row in checks} ==
                {(label, slot, off, stage) for label in ['A', 'B', 'original_anchor']
                 for slot, off in [(0, 0), (1, 0), (0, 16)] for stage in ['prefault', 'before', 'after']}, 'Missing output condition')
        check_count += len(checks)
        raw = rows(path / 'aa_samples.jsonl')
        accepted = [row for row in raw if row['accepted_duration']]
        require(len(accepted) == 84, 'A/A accepted count mismatch')
        short_count += len(raw) - len(accepted)
        descheduled += sum(row['possible_descheduling'] for row in raw)
        for row in raw:
            require(row['counter_running_ratio'] >= .99 and row['core_cycles_user'] > 0, 'Unscheduled A/A cycle counter')
            require(math.isclose(row['cycles_per_call'], row['core_cycles_user'] / row['iterations'], rel_tol=1e-12), 'Cycle arithmetic mismatch')
            require(not row['accepted_duration'] or row['elapsed_ns'] >= 50_000_000, 'Short accepted batch')
            min_ratio = min(min_ratio, row['thread_cpu_ns'] / row['elapsed_ns'])
            min_running = min(min_running, row['counter_running_ratio'])
        require(len(rows(path / 'aa_calibration.jsonl')) == 9, 'Calibration grid mismatch')
        for slot, off in [(0, 0), (1, 0), (0, 16)]:
            a = [row for row in accepted if row['label'] == 'A' and (row['slot'], row['offset']) == (slot, off)]
            b = [row for row in accepted if row['label'] == 'B' and (row['slot'], row['offset']) == (slot, off)]
            require(len(a) == len(b) == 7 and {row['round'] for row in a} == set(range(7))
                    and {row['round'] for row in b} == set(range(7)), 'Unbalanced A/A rounds')
            am = statistics.median(row['cycles_per_call'] for row in a)
            bm = statistics.median(row['cycles_per_call'] for row in b)
            result = dict(repeat=repeat, slot=slot, offset=off, A_cycles=am, B_cycles=bm,
                          apparent_B_cycle_reduction=1 - bm / am,
                          round_paired_apparent_reductions=[1 - next(row['cycles_per_call'] for row in b if row['round'] == rnd) /
                                                          next(row['cycles_per_call'] for row in a if row['round'] == rnd) for rnd in range(7)])
            (pairs if off == 0 else offset_pairs).append(result)
            for rnd in range(7):
                anchor = [row for row in accepted if row['label'] == 'original_anchor' and
                          (row['slot'], row['offset'], row['round']) == (slot, off, rnd)]
                require(len(anchor) == 2 and {row['position'] for row in anchor} == {0, 3}, 'Missing bracketing anchors')
                first = next(row['cycles_per_call'] for row in anchor if row['position'] == 0)
                last = next(row['cycles_per_call'] for row in anchor if row['position'] == 3)
                anchors.append(dict(repeat=repeat, slot=slot, offset=off, round=rnd, change=last / first - 1))
        aa_rows.extend(accepted)
        for period in c['periods']:
            for slot in range(2):
                stem = f'cycles-p{period}-slot{slot}'
                timing = read(path / (stem + '.json'))
                audit = read(path / (stem + '.audit.json'))
                summary = read(path / (stem + '.derived.json'))
                require(timing['passed'] and timing['calls'] > 0 and timing['elapsed_ns'] >= 500_000_000, 'Short/failed cycle recording')
                require([ack['command'] for ack in timing['control_acks']] == ['enable', 'disable'] and
                        all('ack' in ack['reply'] for ack in timing['control_acks']), 'Capture acknowledgement missing')
                require(audit['effective_event_verified'] and summary['mapped_runtime_symbol_verified'] and summary['ECE_only_inspection'], 'Native event/mapping checks missing')
                attrs = (path / (stem + '.events.txt')).read_text()
                effective = read(path / (stem + '.effective_attributes.json'))['selected']
                require(effective['type'] == effective['config'] == effective['precise_ip'] == 0 and
                        effective['pinned'] and effective['disabled'] and effective['exclude_kernel'] and
                        not effective['exclude_user'] and not effective['freq'] and
                        effective['sample_period'] == period and str(period) in attrs, 'Wrong event mode/scheduling')
                require(audit['SAMPLE'] == audit['decoded_ip_samples'] == summary['samples'] > 0, 'Decoded count mismatch')
                require(summary['derived_samples_sha256'] == sha(path / (stem + '.derived_samples.csv')), 'Derived CSV hash mismatch')
                with (path / (stem + '.derived_samples.csv')).open() as f:
                    samples = list(csv.DictReader(f))
                require([int(row['index']) for row in samples] == list(range(summary['samples'])), 'Noncontiguous sample indices')
                counts = dict(collections.Counter(row['phase'] for row in samples))
                kinds = dict(collections.Counter(row['instruction_class'] for row in samples))
                joints = dict(collections.Counter(row['phase'] + ' / ' + row['instruction_class'] for row in samples))
                require(counts == summary['phase_sample_counts'] and kinds == summary['instruction_class_sample_counts'] and
                        joints == summary['phase_instruction_counts'], 'Independent category counts differ')
                require(not summary['raw_instructions_exported'], 'Raw instructions must stay on ECE')
                profiles.append(dict(repeat=repeat, period=period, slot=slot, samples=summary['samples'],
                                     phase_counts=counts, phase_fractions={k: v / summary['samples'] for k, v in counts.items()},
                                     loss_audit=audit, possible_descheduling=timing['possible_descheduling'],
                                     calls=timing['calls'], thread_cpu_over_elapsed=timing['thread_cpu_ns'] / timing['elapsed_ns']))
    require(len(set(pids)) == 3 and len(pairs) == 6 and len(offset_pairs) == 3 and len(profiles) == 12, 'Independent process/grid mismatch')
    require(complete['aa_batches'] == len(aa_rows) == 252 and complete['samples'] == sum(row['samples'] for row in profiles), 'Top-level counts differ')
    phases = sorted(set().union(*(row['phase_counts'] for row in profiles)))
    result = dict(passed=True, run=source.name, candidate_sha256=c['candidate_sha256'], variant=1,
                  export_sha256=sha(package), returned_hashes_verified=len(inventory['returned_files_sha256']),
                  native_archive_checks=inventory['native_attempt_checks'], processes=3, independent_pids=pids,
                  optimized_and_sanitizer_guard_calls_each=24432, guard_shapes_each=3053,
                  numerical_checks=280, captures=35, aa_accepted_batches=252, timing_output_checks=check_count,
                  aa_short_attempts_retained=short_count, aa_descheduling_flags_retained=descheduled,
                  aa_minimum_thread_cpu_over_elapsed=min_ratio, aa_minimum_counter_running_ratio=min_running,
                  aa_six_aligned_pairs=pairs, aa_input_plus16_pairs=offset_pairs,
                  aa_aligned_apparent_reduction_range=[min(row['apparent_B_cycle_reduction'] for row in pairs), max(row['apparent_B_cycle_reduction'] for row in pairs)],
                  aa_all_rounds_apparent_reduction_range=[min(v for row in pairs for v in row['round_paired_apparent_reductions']), max(v for row in pairs for v in row['round_paired_apparent_reductions'])],
                  bracketing_original_anchor_changes=anchors,
                  original_anchor_change_range=[min(row['change'] for row in anchors), max(row['change'] for row in anchors)],
                  cycle_profile_passes=12, cycle_samples=sum(row['samples'] for row in profiles), profiles=profiles,
                  all_cycle_profiles_loss_and_throttle_free=all(row['loss_audit']['loss_free'] for row in profiles),
                  profile_descheduling_flags_retained=sum(row['possible_descheduling'] for row in profiles),
                  phase_fraction_ranges={phase: [min(row['phase_fractions'].get(phase, 0) for row in profiles),
                                                 max(row['phase_fractions'].get(phase, 0) for row in profiles)] for phase in phases},
                  baseline_changed=False, new_kernel_or_full_five_frame=False,
                  limits='Descriptive A/A sensitivity in one diagnostic, not a confidence interval, correction factor, universal noise floor or replacement acceptance rule. Cycles samples have skid and period sensitivity; region populations include useful work and stalls. No exclusive instruction/region time or predicted speedup.')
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
    print(json.dumps({k: result[k] for k in ['passed', 'run', 'returned_hashes_verified', 'aa_aligned_apparent_reduction_range', 'cycle_samples', 'phase_fraction_ranges', 'all_cycle_profiles_loss_and_throttle_free']}, indent=2))
