"""Build a region flame graph from verified ECE-derived categories only."""
from pathlib import Path
import argparse
import collections
import csv
import hashlib
import json


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('verified', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('fragment', type=Path)
    args = parser.parse_args()
    verification = read(args.verified / 'verification.json')
    assert verification['passed'] and verification['all_cycle_profiles_loss_and_throttle_free']
    assert verification['candidate_sha256'] == '533ab30d7c4b445e807a8ff0a6a9ed283512cc332b19fc326b574accc8c621c1'
    assert verification['cycle_profile_passes'] == 12
    source = args.verified / 'results/raw' / verification['run']
    profiles = []
    for profile in verification['profiles']:
        repeat, period, slot = [profile[k] for k in ['repeat', 'period', 'slot']]
        path = source / f'repeat-{repeat}' / f'cycles-p{period}-slot{slot}.derived_samples.csv'
        counts, joints = collections.Counter(), collections.defaultdict(collections.Counter)
        with path.open() as stream:
            for row in csv.DictReader(stream):
                counts[row['phase']] += 1
                joints[row['phase']][row['instruction_class']] += 1
        assert dict(counts) == profile['phase_counts']
        assert sum(counts.values()) == profile['samples']
        assert all(sum(joints[phase].values()) == count for phase, count in counts.items())
        profiles.append(dict(repeat=repeat, period=period, slot=slot, samples=profile['samples'],
                             phase_counts=dict(counts), joints=dict(joints),
                             derived_csv_sha256=sha(path)))
    periods = sorted({row['period'] for row in profiles})
    assert periods == [1000003, 1500007]
    assert {(p['repeat'], p['slot'], p['period']) for p in profiles} == {
        (repeat, slot, period) for repeat in range(1, 4) for slot in range(2) for period in periods}
    phases = sorted(set().union(*(p['phase_counts'] for p in profiles)))
    ranges = {str(period): {phase: [
        min(p['phase_counts'].get(phase, 0) / p['samples'] for p in profiles if p['period'] == period),
        max(p['phase_counts'].get(phase, 0) / p['samples'] for p in profiles if p['period'] == period)]
        for phase in phases} for period in periods}
    total = sum(p['samples'] for p in profiles)
    assert total == verification['cycle_samples']
    loss = sum(sum(p['loss_audit'][key] for key in ['LOST', 'LOST_SAMPLES', 'THROTTLE', 'UNTHROTTLE'])
               for p in verification['profiles'])
    assert loss == 0
    data = dict(run=verification['run'], baseline_sha256=verification['candidate_sha256'], variant=1,
                periods=periods, profiles=profiles, total_samples=total, loss_records=loss,
                ranges_by_period=ranges, verification_sha256=sha(args.verified / 'verification.json'),
                limits='Hierarchy of ECE-classified sampled cycle IPs, not recorded call stacks. '
                       'Instruction labels identify sampled locations, not exclusive costs. '
                       'Passes and periods are separate; no pooling with previous diagnostics.')
    args.output.mkdir(exist_ok=True)
    output = args.output / 'flame_graph_data.json'
    with output.open('x') as stream:
        json.dump(data, stream, indent=2)
        stream.write('\n')
    with (args.output / 'phase_samples_by_pass.csv').open('x', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['repeat', 'period', 'slot', 'samples', 'phase', 'phase_samples', 'phase_fraction'])
        for p in profiles:
            for phase in phases:
                count = p['phase_counts'].get(phase, 0)
                writer.writerow([p['repeat'], p['period'], p['slot'], p['samples'], phase, count, count/p['samples']])
    fragment = args.fragment.read_text()
    assert fragment.count('__ECE_REGION_DATA__') == 1
    args.fragment.write_text(fragment.replace('__ECE_REGION_DATA__', json.dumps(data, separators=(',', ':'))))
    print(json.dumps(dict(run=data['run'], samples=total, loss_records=loss, ranges_by_period=ranges,
                          data_sha256=sha(output), fragment_sha256=sha(args.fragment)), indent=2))


if __name__ == '__main__':
    main()
