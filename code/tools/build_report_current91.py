#!/usr/bin/env python3
"""Reconcile report data from preserved ECE summaries; never execute target code.

Reads JSON, CSV and C++ source only. Does not read or generate assembly.
Historical generated/latest artifacts are left untouched.
"""
from pathlib import Path
import csv
import hashlib
import io
import json

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = (Path(__file__).resolve().parents[2] / '.project')
OUT = ROOT / 'report/generated/current91'
OUT.mkdir(parents=True, exist_ok=True)
INPUTS = {}


def read(name):
    data = (ROOT / name).read_bytes()
    INPUTS[name] = hashlib.sha256(data).hexdigest()
    return data.decode()


def document(name):
    return json.loads(read(name))


def write_csv(name, rows):
    with (OUT / name).open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def export_file(source, name):
    text = read(source)
    (OUT / name).write_text(text)
    return {'source': source, 'source_sha256': INPUTS[source], 'export': name}


studies = []
all_points = []
opencv_points = []
for label, folder, export in [
    ('Original block-major study', '38_block_major_input_packing',
     'block-major-input-v1-summary-export-20261031T072707Z'),
    ('Latest baseline remeasurement', '54_scratch_halfline_phase',
     'scratch-halfline-phase-v1-summary-export-20261031T214437Z'),
]:
    prefix = f'archives/experiments/{folder}/'
    synthesis = document(prefix + 'matched_five_shape_synthesis.json')
    verification = document(synthesis['verification'])
    assert verification['passed'] and not verification['raw_assembly_inspected_on_Mac']
    assert not verification['target_library_loaded_on_Mac']
    run = synthesis['run']
    csv_name = prefix + export + f'/analysis/{run}/offline-review/condition_medians.csv'
    medians = list(csv.DictReader(io.StringIO(read(csv_name))))
    lookup = {(x['case_id'], x['variant'], int(x['repeat']), int(x['input_slot'])): x
              for x in medians if x['role'] == 'grid' and x['input_offset'] == '0'}
    cases = synthesis['cases']
    assert len(cases) == 5
    for case in cases:
        flop = 2 * case['C'] * case['S'] * case['O']
        variant = case['selected_descriptive_variant']
        for index, cycles in enumerate(case['six_user_cycle_medians']):
            process, slot = index // 2 + 1, index % 2
            row = lookup[case['case_id'], variant, process, slot]
            assert abs(float(row['median_user_cycles']) - cycles) < 1e-8
            eta = flop / (32 * cycles)
            assert abs(eta - case['six_peak_fractions'][index]) < 1e-12
            identity = case['exact_identity']
            all_points.append(dict(study=label, run=run, case_id=case['case_id'],
                C=case['C'], S=case['S'], O=case['O'], variant=variant,
                library_sha256=identity['sha256'], variant_id=identity['variant_id'],
                process=process, input_slot=slot, useful_flop=flop,
                user_cycles_per_call=cycles, peak_percent=100 * eta))
            if folder.startswith('54_'):
                base = lookup[case['case_id'], 'opencv_4.12', process, slot]
                opencv_points.append(dict(run=run, case_id=case['case_id'],
                    C=case['C'], S=case['S'], O=case['O'], candidate=variant,
                    process=process, input_slot=slot,
                    candidate_ns=float(row['median_ns']), opencv_ns=float(base['median_ns']),
                    elapsed_speedup=float(base['median_ns']) / float(row['median_ns']),
                    user_cycle_speedup=float(base['median_user_cycles']) / cycles))
        assert abs(min(case['six_peak_fractions']) - case['peak_fraction_range'][0]) < 1e-12
        assert abs(max(case['six_peak_fractions']) - case['peak_fraction_range'][1]) < 1e-12
    studies.append(dict(label=label, folder=folder, synthesis=synthesis,
                        verification=synthesis['verification'], csv=csv_name))

baseline = document('configs/research_baseline.json')
for study in studies:
    assert study['synthesis']['cases'][0]['exact_identity']['sha256'] == baseline['sha256']
    assert study['synthesis']['cases'][0]['exact_identity']['variant_id'] == baseline['variant_id']

layout_pair = document('archives/experiments/38_block_major_input_packing/primary_layout_pair.json')
phase_pair = document('archives/experiments/54_scratch_halfline_phase/primary_phase_pair.json')
for pair in [layout_pair, phase_pair]:
    assert pair['passed'] and pair['no_performance_pooling']
    for comparison in pair['comparisons'].values():
        assert len(comparison['pairs']) == 6
        for point in comparison['pairs']:
            reduction = 1 - point['candidate_cycles'] / point['control_cycles']
            assert abs(reduction - point['cycle_reduction']) < 1e-12

manifest = document('diagnostics/block_major_input_v1/manifest.json')
sources = []
for name in ['candidate.cpp', 'fixed_tiles.h', 'pack_tiles.h']:
    source = 'diagnostics/block_major_input_v1/' + name
    text = read(source)
    assert INPUTS[source] == manifest['files'][name]
    sources.append(dict(source=source, sha256=INPUTS[source]))
    if name == 'fixed_tiles.h':
        lines = text.splitlines(keepends=True)
        (OUT / 'current_kernel_entry.cpp').write_text(''.join(lines[183:220]))
        (OUT / 'current_kernel_complete.cpp').write_text(text)
    if name == 'candidate.cpp':
        lines = text.splitlines(keepends=True)
        assert 'constexpr int C=256,S=400,XS=Compact?16:80;' in text
        (OUT / 'current_driver.cpp').write_text(''.join(lines[196:211]))
assert INPUTS['diagnostics/block_major_input_v1/fixed_tiles.h'] == hashlib.sha256(
    (ROOT / 'report/generated/latest/retained_kernel_complete.cpp').read_bytes()).hexdigest()

inspection = document('archives/experiments/38_block_major_input_packing/ECE_native_loop_summary.json')
assert not inspection['raw_assembly_exported']
current_loops = [x for x in inspection['loops']
                 if x['vector_FMA'] == 48 and x['YMM_registers'] == 16
                 and x['instructions'] == 87 and not x['vector_stack_references']]
assert current_loops

review = {x['function']: x for x in csv.DictReader(io.StringIO(
    read('results/processed/native_assembly_review.csv')))}
for name, reads, stack, bound in [('direct_12_8',15,2,25.6), ('packed_12',14,1,192/7)]:
    row = review[name]
    assert int(row['fma']) == 12 and int(row['memory_read_instructions']) == reads
    assert int(row['scalar_stack_reads']) == stack and int(row['vector_stack_accesses']) == 0
    assert abs(float(row['upper_bound_flops_per_cycle']) - bound) < 1e-12
original_rows = list(csv.DictReader(io.StringIO(read('results/processed/performance_recomputed.csv'))))
original_primary = [x for x in original_rows if (x['C'],x['S'],x['O']) == ('256','400','256')
                    and x['boundary'] == 'public' and x['variant'] in ['direct_12x8','direct_6x16']]
assert len(original_primary) == 2
write_csv('original_primary_tile_comparison.csv', original_primary)
(OUT/'original_loop_review.csv').write_text(read('results/processed/native_assembly_review.csv'))
export_file('results/processed/selection.json', 'original_selection.json')

primary_lines = [r'\begin{tabular}{@{}lrrrr@{}}',
    r'\toprule Process/backing & Original cycles & Original peak & Latest cycles & Latest peak\\\midrule']
for index in range(6):
    first = studies[0]['synthesis']['cases'][0]
    latest = studies[1]['synthesis']['cases'][0]
    primary_lines.append(f"{index//2+1}/{index%2} & {first['six_user_cycle_medians'][index]:,.2f} & "
        f"{100*first['six_peak_fractions'][index]:.3f}\\% & {latest['six_user_cycle_medians'][index]:,.2f} & "
        f"{100*latest['six_peak_fractions'][index]:.3f}\\%" + r'\\')
primary_lines.extend([r'\bottomrule',r'\end{tabular}'])
(OUT/'primary_table.tex').write_text('\n'.join(primary_lines)+'\n')
five_lines = [r'\begin{tabular}{@{}llll@{}}',
    r'\toprule C/S/O & Latest selected algorithm & Peak range & OpenCV elapsed ratio\\\midrule']
names = ['Retained 91\\% baseline','Compact control','Compact control','Layout control','Earlier 90\\% reference']
for case, name in zip(studies[1]['synthesis']['cases'], names):
    ratios = [x['elapsed_speedup'] for x in opencv_points if x['case_id'] == case['case_id']]
    lo,hi = case['peak_fraction_range']
    five_lines.append(f"{case['C']}/{case['S']}/{case['O']} & {name} & {100*lo:.3f}--{100*hi:.3f}\\% & "
                      f"{min(ratios):.3f}--{max(ratios):.3f}" + r'$\times$\\')
five_lines.extend([r'\bottomrule',r'\end{tabular}'])
(OUT/'five_shape_table.tex').write_text('\n'.join(five_lines)+'\n')

plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 8,
    'axes.spines.top': False, 'axes.spines.right': False,
    'pdf.fonttype': 42, 'axes.titlesize': 9, 'axes.labelsize': 8})
colors = ['#196b87', '#d17a2b', '#628451']


def points(ax, values, y):
    ax.plot([min(values), max(values)], [y, y], color='#556975', lw=2)
    for i, value in enumerate(values):
        ax.scatter(value, y + (i - 2.5) * .045, s=15,
                   marker='o' if i % 2 == 0 else 's', color=colors[i // 2], zorder=3)


fig, (ax, bx) = plt.subplots(1, 2, figsize=(7.15, 2.05),
                             gridspec_kw={'width_ratios': [1.25, 1]})
for index, case in enumerate(studies[1]['synthesis']['cases']):
    points(ax, [100 * v for v in case['six_peak_fractions']], index)
ax.set_yticks(range(5), [f"{c['C']}/{c['S']}/{c['O']}" for c in studies[1]['synthesis']['cases']])
ax.invert_yaxis(); ax.set_xlim(79, 96)
for value in [80, 90, 95]:
    ax.axvline(value, ls='--', color='#9ca3aa', lw=.7, zorder=0)
ax.set_ylabel('Shape C/S/O'); ax.set_xlabel('Useful FP32 peak (%)')
ax.set_title('(a) Latest per-shape selections')
for index, study in enumerate(studies):
    points(bx, [100 * v for v in study['synthesis']['cases'][0]['six_peak_fractions']], index)
bx.set_yticks([0, 1], ['Original\nblock-major run', 'Latest\nremeasurement'])
bx.invert_yaxis(); bx.set_xlim(90.7, 91.55)
bx.set_xlabel('Same retained primary: peak (%)')
bx.set_title('(b) Two separate experiments')
for panel in [ax, bx]: panel.grid(axis='x', alpha=.13)
fig.tight_layout(w_pad=1.2)
fig.savefig(OUT / 'current_results.pdf', bbox_inches='tight', pad_inches=.04)
fig.savefig(OUT / 'current_results.png', dpi=240, bbox_inches='tight', pad_inches=.04)
plt.close(fig)

write_csv('selected_points.csv', all_points)
write_csv('latest_opencv_pairs.csv', opencv_points)
exports = []
for source, name in [
    ('configs/research_baseline.json', 'baseline.json'),
    ('archives/experiments/38_block_major_input_packing/primary_layout_pair.json', 'initial_primary_pairs.json'),
    ('archives/experiments/54_scratch_halfline_phase/primary_phase_pair.json', 'latest_primary_pairs.json'),
    ('archives/experiments/54_scratch_halfline_phase/predeclared_goal_frame.json', 'latest_fixed_control_frame.json'),
    ('archives/experiments/38_block_major_input_packing/ECE_native_loop_summary.json', 'ECE_loop_summary.json'),
]: exports.append(export_file(source, name))
for index, study in enumerate(studies):
    prefix = 'initial' if index == 0 else 'latest'
    for source, name in [(f"archives/experiments/{study['folder']}/matched_five_shape_synthesis.json", prefix+'_synthesis.json'),
                         (study['verification'], prefix+'_verification.json'),
                         (study['csv'], prefix+'_condition_medians.csv')]:
        exports.append(export_file(source, name))

primary = studies[1]['synthesis']['cases'][0]
flop = 2 * primary['C'] * primary['S'] * primary['O']
latest_cycles = primary['six_user_cycle_medians']
opencv_primary = [p['elapsed_speedup'] for p in opencv_points if p['C'] == 256]
calculations = dict(useful_flop=flop, arithmetic_floor_cycles=flop/32,
    cycles_for_95_percent=flop/(32*.95),
    latest_primary_cycles_range=[min(latest_cycles), max(latest_cycles)],
    latest_primary_peak_percent_range=[100*v for v in primary['peak_fraction_range']],
    latest_primary_opencv_elapsed_speedup_range=[min(opencv_primary), max(opencv_primary)],
    required_cycle_reduction_for_95_range=[1-flop/(32*.95*c) for c in [min(latest_cycles),max(latest_cycles)]],
    direct12_ideal=dict(reads=13, cycles=13/2, flop_per_cycle=192/(13/2), peak_percent=100*192/(13/2)/32),
    direct12_reviewed=dict(reads=15, cycles=15/2, flop_per_cycle=192/(15/2), peak_percent=100*192/(15/2)/32),
    packed12_reviewed=dict(reads=14, cycles=14/2, flop_per_cycle=192/(14/2), peak_percent=100*192/(14/2)/32),
    twelve_bounds_scope='Conditional bounds for preserved original loops; no newly optimized 12x8/full-call comparison.')
(OUT / 'calculations.json').write_text(json.dumps(calculations, indent=2)+'\n')
(OUT / 'manifest.json').write_text(json.dumps(dict(
    generated_for='Step 97: retained 91% baseline and 12x8 explanation',
    studies=[dict(label=s['label'], run=s['synthesis']['run'], csv=s['csv'], verification=s['verification']) for s in studies],
    source_files=sources, kernel_listing_lines=[184,220], driver_listing_lines=[197,211],
    selected_points_checked=len(all_points), latest_opencv_pairs_checked=len(opencv_points),
    checked_87_instruction_U4_loops=len(current_loops), calculations=calculations,
    copied_evidence=exports, input_sha256=INPUTS, no_cross_run_pooling=True,
    no_target_execution=True, no_assembly_read_or_generated=True), indent=2)+'\n')
print(json.dumps({'selected_points_checked':len(all_points), 'opencv_pairs_checked':len(opencv_points),
                  'calculations':calculations}, indent=2))
