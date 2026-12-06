"""Reconcile verified experiment35 evidence. Pure document/numeric work only."""
import json
import shutil
from pathlib import Path

R = Path(__file__).resolve().parents[1]
A = R / 'archives/experiments/35_copy_prefetch_spatial_unroll'


def read(p):
    return json.loads(p.read_text())


def save(p, d):
    p.write_text(json.dumps(d, indent=2) + '\n')


def peak(values):
    return '–'.join(f'{100*x:.3f}' for x in values) + '%'


def change(values):
    return ' to '.join((f'{100*abs(x):.3f}% ' + ('faster' if x >= 0 else 'slower')) for x in values)


def main():
    synthesis = read(A / 'matched_five_shape_synthesis.json')
    pair = read(A / 'primary_unroll_pair.json')
    receipt = read(R / synthesis['verification'])
    assert receipt['passed'] and not receipt['target_library_loaded_on_Mac']
    run = receipt['runs'][0]
    s = run['summary']
    assert run['all_five_CSVs_byte_identical'] and s['accepted_rows'] == 3465
    assert s['numerical_checks'] == 280 and s['output_checks'] == 1215
    assert pair['passed'] and pair['run'] == synthesis['run']
    comparisons = pair['comparisons']
    retained = all(v['all_six_improve'] for v in comparisons.values())
    verdict = ('consistent paired gain; requires a new matched profile before broader attribution'
               if retained else 'no consistent gain over all exact controls; do not retain the unroll change')
    budget = {
        'scope': 'Arithmetic budgets from selected primary medians of experiment35 only; not a prediction',
        'ideal_FMA_cycles': 1638400, 'target95_cycles': 1638400 / .95,
        'overhead_budget_at95_cycles': 1638400 / .95 - 1638400,
        'selected_primary_peak_fraction_range': synthesis['cases'][0]['peak_fraction_range'],
        'cycle_reduction_to95_from_lowest_median': 1 - max(synthesis['cases'][0]['peak_fraction_range']) / .95,
        'cycle_reduction_to95_from_worst_median': 1 - min(synthesis['cases'][0]['peak_fraction_range']) / .95,
        'feasibility_established': False,
        'remaining_costs': ['409600 valid input bytes copied each call', 'scratch and coefficient delivery',
                            'ordered FMA issue/dependencies', 'tile setup/cleanup and loop/address work',
                            '409600 output bytes and per-call store fence'],
        'limits': 'Overlapping counters are not exclusive time. Failed trials do not prove impossibility.'}
    assert not (A / 'calculated_cycle_budgets.json').exists()
    save(A / 'calculated_cycle_budgets.json', budget)
    p = R / 'docs/optimization_20261030_summary.json'
    d = read(p)
    assert not any(x['run'] == synthesis['run'] for x in d['completed_native_studies'])
    d['subsequent_previous_full_five_frames'].append({k: d[k] for k in synthesis if k in d})
    d.update(synthesis)
    d['findings_anchor'] = 'copy-spatial-unroll-outcome'
    d['completed_native_studies'].append({
        'run': synthesis['run'], 'verification': synthesis['verification'],
        'candidate_sha256': s['candidate_sha256'], 'variant_count': 2,
        'fresh_native_guard_calls_each': 24432, 'guard_shapes_each': 3053, 'numerical_checks': 280,
        'timing_batches': 3465, 'output_checks': 1215,
        'short_attempts_retained': s['short_attempts_retained'],
        'descheduling_flags_retained': s['descheduling_flags_retained']})
    d['subsequent_compiled_engineering_coverage'] = {
        'scope': 'Experiments33 and35; prior13 compiled studies and frozen-binary confirmation separate; no performance pooling',
        'studies': 2, 'guard_calls_each_build': 48864, 'numerical_checks': 560,
        'timing_batches': 6930, 'output_checks': 2430}
    result = {'state': 'native_validated_measured_independently_verified', 'run': synthesis['run'],
              'verification': synthesis['verification'], 'pair_evidence': str((A/'primary_unroll_pair.json').relative_to(R)),
              'candidate_sha256': s['candidate_sha256'], 'variant_id': 1,
              'candidate_peak_range': pair['candidate_peak_range'],
              'cycle_reduction_ranges': {k: v['cycle_reduction_range'] for k, v in comparisons.items()},
              'consistent_gain_over_all_controls': retained, 'decision': verdict,
              'primary90_in_selected_frame': synthesis['primary90'], 'primary95': synthesis['primary95'],
              'all_five_above80': synthesis['all_five_above80'],
              'calculated_budgets': str((A/'calculated_cycle_budgets.json').relative_to(R)),
              'policy_adopted_or_replayed': False, 'submission_ready': False}
    d['precise_load_attribution_followup'].update(state='all_profiles_and_two_supported_copy_trials_independently_verified',
                                               corrective_unroll=result)
    save(p, d)
    before = A / 'scientific_metadata_before'
    before.mkdir()
    for p in [R / 'completion.json', R / 'results/processed/measurement_status.json']:
        shutil.copy2(p, before / p.name)
        d = read(p)
        assert 'copy_spatial_unroll_timing_20261030' not in d
        d['copy_spatial_unroll_timing_20261030'] = result
        save(p, d)
    p = R / 'docs/systematic_optimization_20261030.json'
    d = read(p)
    h = d['hypotheses'][-1]
    assert h['test'] == 'Explicit spatial-copy chunks with the same PF16 hints/order'
    h.update(result)
    d['next_action'] = ('Matched reprofile of an advancing exact candidate before another change.' if retained else
                        'Retain the exact earlier streaming primary. Further native work needs a specific new cost hypothesis;'
                        ' current source-prefetch and copy-unroll trials do not close95%. Reconcile formal report/slides separately.')
    save(p, d)
    table = '\n'.join('| {C}/{S}/{O} | {peak} | `{selected_descriptive_variant}` |'.format(
        **c, peak=peak(c['peak_fraction_range'])) for c in synthesis['cases'])
    section = f'''
<a id="copy-spatial-unroll-outcome"></a>

## Corrective spatial-copy unroll: verified full-cost outcome

30 October 2026, America/Los_Angeles. **Implemented, native checked, measured and independently verified.**
Run `{synthesis['run']}`, candidate library SHA256 `{s['candidate_sha256']}`. Both variants keep the same
6,000 bounded PF16 hints, source/destination order, 409,600 valid copied input bytes, streaming output/fence
and ordered FP32 FMA. Variant1 explicitly emits the spatial chunks and hoists their common bounds condition;
variant0 retains the previous loop. Exact prior streaming primary, previous prefetch and latest other-shape
controls remain. GCC8.5/original flags and all recurring costs are preserved.

Unrolled primary reaches **{peak(pair['candidate_peak_range'])}**. Its paired full-call cycle changes are:

- Against same-library loop control: **{change(comparisons['prefetch_loop_control']['cycle_reduction_range'])}**.
- Against exact prior prefetch: **{change(comparisons['frozen_prefetch_previous']['cycle_reduction_range'])}**.
- Against exact retained streaming winner: **{change(comparisons['frozen_store_previous']['cycle_reduction_range'])}**.

**Decision: {verdict}.** These are six paired process/backing medians, not a confidence interval or a cross-run pool.
ECE inspection finds 8YMM/no scalar or vector-stack references in each copy helper. Explicit Width64 code is
158 static instructions versus64 in the loop helper; static code size and source unrolling do not establish
dynamic instruction savings or cycle benefit. Compute remains 85 instructions/48FMAs,16YMM/no vector-stack
references or memory-operand FMAs. No new counter improvement is inferred for the unrolled implementation.

| C/S/O | Selected six aligned peak range | Descriptive maximin selection |
|---|---:|---|
{table}

In this one frame: primary90 **{'met' if synthesis['primary90'] else 'unmet'}**, primary95 **{'met' if synthesis['primary95'] else 'unmet'}**,
all five>80 **{'met' if synthesis['all_five_above80'] else 'unmet'}**. The separate Step61 primary90.026–90.123%
observation remains frozen and achieved in its scope; earlier and new below-target cells remain. There is no
universal repeatability, new-policy adoption, full35 performance campaign or100-image replay claim.

Fresh optimized and separate ClangASan/UBSan guards each pass24,432 calls/3,053 shapes, then280 numerical
checks/35captures (bitwise original and FP64) before3,465accepted batches/1,215output checks. Three independent
processes/two aligned backings plus separate+16 reference, seven rotated/reversed rounds, original anchors,
75ms calibration and minimum50ms batches are unchanged. All five independently recomputed CSVs match;
{s['short_attempts_retained']} short attempts and{s['descheduling_flags_retained']} descheduling flags retained;
minimum threadCPU/elapsed{s['minimum_thread_cpu_over_elapsed']:.6f}. Every failure/sample is preserved.
Source/register-constraint generation, native execution and assembly inspection stayECE-only; only filtered
records/derived inspection counts are reviewed locally.

[Independent verification](../{synthesis['verification']}),
[primary pairs](../archives/experiments/35_copy_prefetch_spatial_unroll/primary_unroll_pair.json),
[five-shape synthesis](../archives/experiments/35_copy_prefetch_spatial_unroll/matched_five_shape_synthesis.json),
[ECE copy inspection](../archives/experiments/35_copy_prefetch_spatial_unroll/ECE_copy_inspection.json).

95% still permits only1,724,631.58cycles,86,231.58 above the arithmetic FMA ideal. From this selected frame,
the calculated necessary cycle cuts are{100*budget['cycle_reduction_to95_from_lowest_median']:.4f}% from the lowest
median and{100*budget['cycle_reduction_to95_from_worst_median']:.4f}% from the worst. Input copying, packed-data/
coefficient delivery, FMA scheduling, setup/cleanup, output traffic and fence all compete for this budget.
The precise profile identifies long original-copy loads, while the controlled prefetch trial demonstrates
that fewer pending-load events can coexist with extra instructions/ownership traffic and a worse long tail.
No exclusive cost decomposition or demonstrated95% implementation exists. Other delivery/traversal or
overlap designs remain untested possibilities, requiring charged conversions, ordered FMA and the same
native protocol. These unsuccessful trials do not prove impossibility.
[Calculated budgets](../archives/experiments/35_copy_prefetch_spatial_unroll/calculated_cycle_budgets.json).

There are16 separately recorded complete full-five frames: the prior13 compiled studies, one frozen-binary
confirmation and two new copy studies. Engineering coverage is separate from performance comparisons;
counter/PEBS studies are not counted as full-five timing frames. Official estimates/original policy/frozen
archives remain unchanged. Formal LaTeX/slides reconciliation and rehearsal remain pending; submission_ready=false.
'''
    p = R / 'report/findings.md'
    assert 'id="copy-spatial-unroll-outcome"' not in p.read_text()
    p.write_text(p.read_text() + section)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
