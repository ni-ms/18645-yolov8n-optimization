#!/usr/bin/env python3
"""Plot matched public-call results from frozen ECE summaries, without target code.

Only CSV/JSON evidence is read. No kernels, libraries or assembly are executed
or inspected. Existing figures and native run contents remain unchanged.
"""
from pathlib import Path
import csv
import hashlib
import json
import statistics

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

ROOT = (Path(__file__).resolve().parents[2] / '.project')
OUT = ROOT / 'report/generated/succinct'
OUT.mkdir(parents=True, exist_ok=True)
INPUTS = {}


def read(name):
    data = (ROOT / name).read_bytes()
    INPUTS[name] = hashlib.sha256(data).hexdigest()
    return data.decode()


manifest = json.loads(read('report/generated/current91/manifest.json'))
study = manifest['studies'][1]
verification = json.loads(read(study['verification']))
assert verification['passed']
assert not verification['raw_assembly_inspected_on_Mac']
assert not verification['target_library_loaded_on_Mac']
raw = read(study['csv'])
assert INPUTS[study['csv']] == manifest['input_sha256'][study['csv']]
rows = list(csv.DictReader(raw.splitlines()))
lookup = {(r['case_id'], r['variant'], int(r['repeat']), int(r['input_slot'])): r
          for r in rows if r['role'] == 'grid' and r['input_offset'] == '0'}
synthesis = json.loads(read('report/generated/current91/latest_synthesis.json'))
assert synthesis['run'] == study['run'] and synthesis['no_cross_run_pooling']
previous_pairs = list(csv.DictReader(
    read('report/generated/current91/latest_opencv_pairs.csv').splitlines()))
assert len(previous_pairs) == 30
old_lookup = {(r['case_id'], int(r['process']), int(r['input_slot'])): r
              for r in previous_pairs}
names = ['Block-major 6x16', 'Compact control', 'Compact control',
         'Layout control', 'Earlier 90% reference']
tex_names = ['Block-major $6\\times16$', 'Compact control', 'Compact control',
             'Layout control', 'Earlier 90\\% reference']
points, summaries = [], []
for case, name in zip(synthesis['cases'], names):
    group = []
    flop = 2 * case['C'] * case['S'] * case['O']
    for process in (1, 2, 3):
        for slot in (0, 1):
            candidate = lookup[case['case_id'], case['selected_descriptive_variant'], process, slot]
            opencv = lookup[case['case_id'], 'opencv_4.12', process, slot]
            candidate_ns, opencv_ns = float(candidate['median_ns']), float(opencv['median_ns'])
            candidate_cycles = float(candidate['median_user_cycles'])
            opencv_cycles = float(opencv['median_user_cycles'])
            eta, base_eta = 100 * flop / (32 * candidate_cycles), 100 * flop / (32 * opencv_cycles)
            ratio = opencv_ns / candidate_ns
            old = old_lookup[case['case_id'], process, slot]
            assert abs(ratio - float(old['elapsed_speedup'])) < 1e-12
            assert candidate_ns == float(old['candidate_ns'])
            assert opencv_ns == float(old['opencv_ns'])
            assert abs(eta - 100 * float(candidate['peak_fraction'])) < 1e-10
            assert abs(base_eta - 100 * float(opencv['peak_fraction'])) < 1e-10
            index = 2 * (process - 1) + slot
            assert candidate_cycles == case['six_user_cycle_medians'][index]
            assert abs(eta - 100 * case['six_peak_fractions'][index]) < 1e-10
            point = dict(run=study['run'], case_id=case['case_id'],
                C=case['C'], S=case['S'], O=case['O'], process=process, input_slot=slot,
                input_offset=0, output_offset=0, candidate=case['selected_descriptive_variant'],
                candidate_label=name, candidate_library_sha256=case['exact_identity']['sha256'],
                candidate_variant_id=case['exact_identity']['variant_id'], useful_flop=flop,
                candidate_us=candidate_ns / 1000, opencv_us=opencv_ns / 1000,
                candidate_user_cycles=candidate_cycles, opencv_user_cycles=opencv_cycles,
                candidate_peak_percent=eta, opencv_peak_percent=base_eta,
                elapsed_speedup=ratio)
            points.append(point)
            group.append(point)
    summary = dict(case_id=case['case_id'], C=case['C'], S=case['S'], O=case['O'],
                   candidate=case['selected_descriptive_variant'], candidate_label=name)
    for metric in ('candidate_us', 'opencv_us', 'candidate_peak_percent',
                   'opencv_peak_percent', 'elapsed_speedup'):
        values = [p[metric] for p in group]
        summary[metric + '_median'] = statistics.median(values)
        summary[metric + '_min'] = min(values)
        summary[metric + '_max'] = max(values)
    summaries.append(summary)


def csv_export(name, records):
    with (OUT / name).open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


csv_export('matched_points.csv', points)
csv_export('shape_summary.csv', summaries)
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9,
    'axes.spines.top': False, 'axes.spines.right': False,
    'pdf.fonttype': 42, 'axes.titlesize': 10, 'axes.labelsize': 9,
    'axes.edgecolor': '#777777', 'xtick.color': '#333333', 'ytick.color': '#222222'})
BLUE, ORANGE = '#176B91', '#D57730'
labels = [f"{c['C']} / {c['S']} / {c['O']}" for c in summaries]


def bars(ax, metric, numbers=False):
    for prefix, color, offset in [('opencv', ORANGE, -.18), ('candidate', BLUE, .18)]:
        for i, summary in enumerate(summaries):
            field = prefix + '_' + metric
            med, lo, hi = (summary[field + '_' + x] for x in ('median', 'min', 'max'))
            y = i + offset
            ax.barh(y, med, height=.29, color=color, alpha=.88, zorder=2)
            ax.errorbar(med, y, xerr=[[med-lo], [hi-med]], fmt='none',
                        ecolor='#222222', capsize=2.2, elinewidth=.9, zorder=4)
            group = [p for p in points if p['case_id'] == summary['case_id']]
            for j, p in enumerate(group):
                ax.scatter(p[field], y + (j - 2.5) * .014, marker='o' if j % 2 == 0 else 's',
                           s=9, color='white', edgecolor='#222222', linewidth=.45, zorder=5)
            if numbers:
                label = f'{med:,.1f}' if metric == 'us' else f'{med:.1f}'
                ax.text(hi + (15 if metric == 'us' else 1.5), y, label,
                        va='center', fontsize=8, color='#222222')
    ax.set_yticks(range(5), labels)
    ax.set_ylim(4.58, -.65)
    ax.grid(axis='x', color='#DDDDDD', lw=.6, zorder=0)
    ax.set_axisbelow(True)


legend = [Patch(facecolor=ORANGE, label='OpenCV 4.12.0'),
          Patch(facecolor=BLUE, label='Our selected implementation')]
fig, ax = plt.subplots(figsize=(7.15, 2.8))
bars(ax, 'us', numbers=True)
ax.set_xlim(0, 1540)
ax.set_xticks([0, 300, 600, 900, 1200, 1500])
ax.set_xlabel('Elapsed public-call time (microseconds; lower is better)')
ax.set_ylabel('Shape C / S / O')
ax.legend(handles=legend, loc='lower left', bbox_to_anchor=(0, 1.01),
          ncol=2, frameon=False, fontsize=9, borderaxespad=0)
fig.subplots_adjust(left=.20, right=.98, top=.86, bottom=.18)
fig.savefig(OUT / 'opencv_latency.pdf')
fig.savefig(OUT / 'opencv_latency.png', dpi=250)
plt.close(fig)

fig, (ax, bx) = plt.subplots(1, 2, figsize=(7.15, 2.85),
    gridspec_kw={'width_ratios': [1.3, 1]})
bars(ax, 'peak_percent')
ax.set_xlim(0, 102)
ax.set_xticks([0, 20, 40, 60, 80, 100])
ax.axvline(95, color='#777777', lw=.7, ls='--', zorder=1)
ax.set_xlabel('Useful FP32 peak (%; higher is better)')
ax.set_title('(a) Arithmetic utilization', loc='left', pad=27)
ax.legend(handles=legend, loc='lower left', bbox_to_anchor=(0, 1.0),
          frameon=False, fontsize=7.8, borderaxespad=0, handlelength=1.1,
          handletextpad=.5, labelspacing=.3)
for i, summary in enumerate(summaries):
    lo, hi, med = [summary['elapsed_speedup_' + key] for key in ('min', 'max', 'median')]
    bx.plot([lo, hi], [i, i], color=BLUE, lw=2.0, zorder=2)
    group = [p for p in points if p['case_id'] == summary['case_id']]
    for j, p in enumerate(group):
        bx.scatter(p['elapsed_speedup'], i + (j - 2.5)*.045,
                   marker='o' if j % 2 == 0 else 's', s=15,
                   color=BLUE, edgecolor='white', lw=.4, zorder=3)
    bx.text(hi + .045, i, f'{med:.2f}x', va='center', fontsize=8)
bx.set_xlim(.95, 1.95)
bx.set_xticks([1, 1.25, 1.5, 1.75])
bx.set_xticklabels(['1.00', '1.25', '1.50', '1.75'])
bx.set_ylim(ax.get_ylim())
bx.set_yticks(range(5), ['']*5)
bx.axvline(1, color='#777777', lw=1, ls='--', zorder=1)
bx.grid(axis='x', color='#DDDDDD', lw=.6)
bx.set_xlabel('Elapsed speedup vs OpenCV (x)')
bx.set_title('(b) Paired elapsed speedup', loc='left', pad=27)
bx.text(1.025, -.44, 'OpenCV parity', fontsize=7.5, color='#666666')
fig.subplots_adjust(left=.18, right=.985, top=.75, bottom=.18, wspace=.17)
fig.savefig(OUT / 'opencv_peak_speedup.pdf')
fig.savefig(OUT / 'opencv_peak_speedup.png', dpi=250)
plt.close(fig)

table = [r'\begin{tabular}{@{}lllll@{}}',
 r'\toprule Shape C/S/O & Our implementation & OpenCV peak & Our peak & Time speedup\\\midrule']
for summary, name in zip(summaries, tex_names):
    shape = f"{summary['C']}/{summary['S']}/{summary['O']}"
    def span(metric, digits=2):
        return f"{summary[metric+'_min']:.{digits}f}--{summary[metric+'_max']:.{digits}f}"
    table.append(f"{shape} & {name} & {span('opencv_peak_percent')}\\% & "
                 f"{span('candidate_peak_percent')}\\% & {span('elapsed_speedup',3)}" + r'$\times$\\')
table.extend([r'\bottomrule', r'\end{tabular}'])
(OUT / 'comparison_table.tex').write_text('\n'.join(table)+'\n')
record = dict(timeline_step=99, local_date='2026-10-31 America/Los_Angeles',
    run=study['run'], condition_medians=study['csv'], input_sha256=INPUTS,
    matched_pairs_checked=len(points), peak_values_recomputed=2*len(points),
    shapes=len(summaries), process_count=3, aligned_backings_per_process=2,
    batches_per_condition_median=7,
    bar_height='Median of six process/backing seven-batch medians',
    whiskers='Min--max of six process/backing medians; not confidence intervals',
    speedup='Median and range of six individually matched OpenCV/candidate elapsed ratios',
    all_six_conditions_shown=True, no_cross_run_pooling=True,
    descriptive_per_shape_selection=True, production_dispatch_adopted=False,
    new_native_measurements=0, target_execution=False, assembly_access=False,
    primary_elapsed_speedup_range=[summaries[0]['elapsed_speedup_min'],summaries[0]['elapsed_speedup_max']],
    summaries=summaries,
    output_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in OUT.iterdir() if p.suffix in {'.csv','.tex','.pdf','.png'}})
(OUT / 'manifest.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps({k:record[k] for k in ['run','matched_pairs_checked',
    'peak_values_recomputed','shapes','primary_elapsed_speedup_range']}, indent=2))
