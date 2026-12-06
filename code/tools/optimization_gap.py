"""Pure analysis: turn a verified six-pair primary study into a cycle gap/decision report.

This never loads native libraries. It does not replace full-five validation/review.
Inputs must be the independently verified paired JSON from the unchanged protocol.
"""
from pathlib import Path
import argparse
import hashlib
import json
import math


def cycle_budget(C, S, O, cycles, peak_flops_per_cycle=32, goal=.95):
    if min(C, S, O, cycles, peak_flops_per_cycle, goal) <= 0 or goal > 1 or not math.isfinite(cycles):
        raise ValueError('Invalid dimensions/cycles/goal')
    flops = 2 * C * S * O
    ideal = flops / peak_flops_per_cycle
    target = ideal / goal
    return dict(useful_flops=flops, ideal_FMA_cycles=ideal, goal_fraction=goal,
                goal_cycles=target, observed_cycles=cycles, observed_peak_fraction=ideal / cycles,
                cycles_above_goal=max(0, cycles - target), required_cycle_reduction=max(0, 1 - target / cycles))


def check_pairs(pairs):
    expected = {(repeat, slot) for repeat in [1, 2, 3] for slot in [0, 1]}
    if len(pairs) != 6 or {(row['repeat'], row['input_slot']) for row in pairs} != expected:
        raise ValueError('Expected six unique aligned process/backing cells; do not pool')
    for row in pairs:
        if not all(math.isfinite(row[name]) and row[name] > 0 for name in ['candidate_cycles', 'control_cycles']):
            raise ValueError('Invalid cycle observation')
        if not math.isclose(row['cycle_reduction'], 1 - row['candidate_cycles'] / row['control_cycles'], abs_tol=1e-12):
            raise ValueError('Paired reduction arithmetic differs')


def gap_report(study, exact='frozen_working_baseline', control='compact_no_prefetch'):
    if not study.get('passed') or not study.get('no_performance_pooling'):
        raise ValueError('Requires a verified unpooled primary study')
    comparisons = study['comparisons']
    for name in [exact, control]:
        check_pairs(comparisons[name]['pairs'])
    baseline = comparisons[exact]['pairs']
    matched = {(row['repeat'], row['input_slot']): row for row in comparisons[control]['pairs']}
    for row in baseline:
        if row['candidate_cycles'] != matched[row['repeat'], row['input_slot']]['candidate_cycles']:
            raise ValueError('Controls must compare the same candidate observations')
    budgets = [dict(repeat=row['repeat'], slot=row['input_slot'], **cycle_budget(256, 400, 256, row['control_cycles'])) for row in baseline]
    gains = {name: [1 - row['candidate_cycles'] / row['control_cycles'] for row in comparisons[name]['pairs']] for name in [exact, control]}
    advances = all(gain > 0 for values in gains.values() for gain in values)
    return dict(scope='Primary descriptive gate; full-five correctness/timing/reprofile review still required',
                run=study['run'], candidate=study['candidate'], baseline_budgets=budgets,
                required_cycle_reduction_range=[min(row['required_cycle_reduction'] for row in budgets), max(row['required_cycle_reduction'] for row in budgets)],
                cycles_above_goal_range=[min(row['cycles_above_goal'] for row in budgets), max(row['cycles_above_goal'] for row in budgets)],
                candidate_cycle_reduction_ranges={name: [min(values), max(values)] for name, values in gains.items()},
                same_context_control_relative_to_exact_baseline=[dict(repeat=row['repeat'], slot=row['input_slot'],
                    cycle_difference=matched[row['repeat'], row['input_slot']]['control_cycles'] / row['control_cycles'] - 1) for row in baseline],
                all_six_improve_over_both_controls=advances,
                next_action='Reprofile advancing candidate and review all predeclared shape controls before retention' if advances else 'Retain exact frozen baseline; reject or leave unresolved according to signed paired changes',
                limits='No speedup forecast, no pooled runs, no statistical confidence claim, no production-policy decision. Event/sample fractions do not partition the measured cycle gap.')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('paired_study', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--exact', default='frozen_working_baseline')
    p.add_argument('--control', default='compact_no_prefetch')
    a = p.parse_args()
    result = gap_report(json.loads(a.paired_study.read_text()), a.exact, a.control)
    result['input'] = str(a.paired_study)
    result['input_sha256'] = hashlib.sha256(a.paired_study.read_bytes()).hexdigest()
    with a.output.open('x') as f:
        json.dump(result, f, indent=2)
        f.write('\n')
