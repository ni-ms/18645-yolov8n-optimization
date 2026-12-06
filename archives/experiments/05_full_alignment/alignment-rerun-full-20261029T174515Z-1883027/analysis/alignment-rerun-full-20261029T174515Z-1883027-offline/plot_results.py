"""Plot verified ECE measurements locally; never imports a kernel."""
import csv
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
perf = list(csv.DictReader((OUT/'performance_recomputed.csv').open()))
pairs = list(csv.DictReader((OUT/'controlled_comparisons.csv').open()))
cases = list(dict.fromkeys(x['case_id'] for x in perf))
by = {(x['case_id'], int(x['input_offset']), x['variant']): x for x in perf}
colors = ['#147a91', '#c37b18', '#c13d50', '#5b49a8', '#4a7a44']
names = ['opencv_4.12', 'direct_5x16', 'direct_6x16', 'direct_5x16_panel64', 'packed_12x8']
labels = ['OpenCV source', '5x16', '6x16', '5x16 panel64', 'Packed12 public']
fig, axes = plt.subplots(1, 2, figsize=(13, 4), sharey=True)
for ax, off in zip(axes, [0, 16]):
    for name, color, label in zip(names, colors, labels):
        ys, low, high = [], [], []
        for case in cases:
            p = by[case, off, name];f = 2*int(p['C'])*int(p['S'])*int(p['O'])
            y = float(p['useful_GFLOPs']);ys.append(y)
            low.append(y-f/float(p['max_process_median_ns']))
            high.append(f/float(p['min_process_median_ns'])-y)
        ax.errorbar(range(1, 36), ys, yerr=[low, high], color=color, label=label, lw=1.05, markersize=2.8, marker='.', elinewidth=.6, capsize=1.2)
    ax.set_title(f'Input offset {off} bytes mod64; output offset0', fontsize=11)
    ax.set_xlabel('Captured shape index (1..35)', fontsize=10)
    ax.set_xticks([1, 5, 10, 15, 20, 25, 30, 35])
    ax.grid(axis='y', alpha=.2)
    ax.set_ylim(bottom=0)
    ax.spines[['top', 'right']].set_visible(False)
axes[0].set_ylabel('Useful GFLOP/s', fontsize=11)
handles, labs = axes[0].get_legend_handles_labels()
fig.legend(handles, labs, loc='upper center', ncol=5, frameon=False, fontsize=10)
fig.text(.5, .008, 'Medians of three process medians; whiskers span process medians, not confidence intervals. Full-run protocols are separate from earlier studies.', ha='center', fontsize=8)
fig.tight_layout(rect=[0, .04, 1, .90])
fig.savefig(ROOT/'figures/full_alignment_performance.png', dpi=190)
plt.close(fig)
fig, axes = plt.subplots(1, 2, figsize=(13, 4.8), sharey=True)
for ax, off in zip(axes, [0, 16]):
    for name, color, label in zip(names[1:4], colors[1:4], labels[1:4]):
        xs = [next(x for x in pairs if x['case_id'] == case and int(x['input_offset']) == off and x['comparison'] == 'raw_vs_aligned_copy' and x['first'] == name) for case in cases]
        values = [float(x['second_over_first']) for x in xs]
        ax.plot(range(1, 36), values, marker='.', ms=4, color=color, lw=1, label=label)
        # Filled points separate under the descriptive rule; hollow ones are ties.
        for i, (p, value) in enumerate(zip(xs, values), 1):
            if p['decision'] == 'tie':
                ax.scatter(i, value, s=25, facecolors='white', edgecolors=color, zorder=3)
    ax.axhline(1, color='black', lw=.8, ls='--')
    ax.set_title(f'Input offset {off}: below1 means copying lowers latency', fontsize=11)
    ax.set_xlabel('Captured shape index; hollow markers retain ties', fontsize=9)
    ax.set_xticks([1, 5, 10, 15, 20, 25, 30, 35])
    ax.grid(axis='y', alpha=.2)
    ax.spines[['top', 'right']].set_visible(False)
axes[0].set_ylabel('Complete copy-plus-kernel / raw-kernel latency')
handles, labs = axes[0].get_legend_handles_labels()
fig.legend(handles, labs, loc='upper center', ncol=3, frameon=False)
fig.text(.5, .01, 'Every recurring NumPy copy and wrapper call is timed; extra scratch is preallocated. Ratios are not isolated memcpy latency.', ha='center', fontsize=9)
fig.tight_layout(rect=[0, .05, 1, .91])
fig.savefig(ROOT/'figures/full_alignment_copy_costs.png', dpi=190)
plt.close(fig)
print('Wrote two figures from verified ECE tables. No native code loaded.')
