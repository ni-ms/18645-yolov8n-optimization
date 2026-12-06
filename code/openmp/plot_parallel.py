#!/usr/bin/env python3
"""Plots and summary table from bench.cpp / bench_opencv.py CSV files.

Usage: python3 plot_parallel.py results/bench_ours.csv results/bench_opencv.csv -o results/plots
           [--label close] [--seq-label spread]
Needs only pandas + matplotlib; reads timing CSVs (no assembly).
--label      thread-placement stage whose OpenMP and OpenCV rows are plotted.
--seq-label  stage whose sequential rows give the baseline (default: --label).
             For runs made before 5 December 2026, use --seq-label spread: in the
             close stage of those runs, the sequential cells of the four workloads
             timed after C256 were 1.26-1.31x slow (status.md Step 150).
Outputs (sized for an IEEE two-column page):
  gflops_vs_threads.pdf/png  2x3 grid, one panel per workload: ours (planner, panels only) vs OpenCV,
                             sequential baseline and nominal peak; full text width (7.16 in)
  workloads_at_max.pdf/png   per workload: ours sequential, OpenCV at 1 thread and at its best
                             thread count (labelled), ours at the largest common thread count;
                             one column (3.5 in)
  efficiency.pdf/png         parallel efficiency of ours relative to the sequential baseline
  summary.csv                medians used in the plots
"""
import argparse, math, os
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OURS, PANELS, CV, CV1, SEQ = '#2a6fdb', '#8fb3ee', '#d9822b', '#f2c08f', '#5b5b5b'
PEAK_CORE = 76.8  # GFLOP/s per core at nominal 2.4 GHz (32 FLOP/cycle)
TEXT_WIDTH, COLUMN_WIDTH = 7.16, 3.5  # inches, IEEEtran conference
plt.rcParams.update({'font.size': 8, 'axes.titlesize': 8, 'axes.labelsize': 8, 'xtick.labelsize': 7,
                     'ytick.labelsize': 7, 'legend.fontsize': 7, 'lines.markersize': 3.5, 'lines.linewidth': 1.2})


def load(paths):
    df = pd.concat([pd.read_csv(p) for p in paths], ignore_index=True)
    df['workload'] = 'C' + df.C.astype(str) + '/S' + df.S.astype(str) + '/O' + df.O.astype(str)
    return df


def summarize(df, label, seq_label):
    # Sequential rows are recorded at the start of every bench stage. Take them from
    # one stage only (seq_label) and everything else from the plotted stage (label).
    seq = df.impl == 'sequential'
    d = df[((df.label == label) & ~seq) | ((df.label == seq_label) & seq)]
    g = d.groupby(['impl', 'config', 'workload', 'threads', 'osplit', 'block'], as_index=False).agg(
        ns=('ns_per_call', 'median'), ns_min=('ns_per_call', 'min'), ns_max=('ns_per_call', 'max'),
        gflops=('gflops', 'median'), actual=('actual_threads', 'max'))
    # Ours is the planner's automatic choice; panel64 (no output split) is kept as
    # the earlier scheme for comparison.
    s = g[(g.impl != 'openmp') | g.config.isin(['auto', 'panel64'])].copy()
    s.loc[s.config == 'panel64', 'impl'] = 'openmp_panel64'
    s['peak_pct'] = 100 * s.gflops / (PEAK_CORE * s.actual)
    return s


def save(fig, out, name):
    for ext in ('pdf', 'png'):
        fig.savefig(os.path.join(out, f'{name}.{ext}'), bbox_inches='tight', pad_inches=0.05, dpi=300)
    plt.close(fig)


def short(wl):
    return wl.replace('/', '\n')


def plot_scaling(s, workloads, out):
    ncol = 3
    nrow = math.ceil((len(workloads) + 1) / ncol)  # one spare panel holds the legend
    fig, axes = plt.subplots(nrow, ncol, figsize=(TEXT_WIDTH, 2.05 * nrow), squeeze=False)
    axes = axes.ravel()
    for j, (ax, wl) in enumerate(zip(axes, workloads)):
        top = 0
        for impl, color, name in (('openmp', OURS, 'Ours, planner'), ('openmp_panel64', PANELS, 'Ours, panels only'),
                                  ('opencv', CV, 'OpenCV 4.12')):
            d = s[(s.workload == wl) & (s.impl == impl)].sort_values('threads')
            if len(d):
                ax.plot(d.threads, d.gflops, 'o-', color=color, label=name)
                top = max(top, d.gflops.max())
        seq = s[(s.workload == wl) & (s.impl == 'sequential')]
        if len(seq):
            ax.axhline(seq.gflops.iloc[0], color=SEQ, ls=':', lw=1, label='Ours, sequential')
            top = max(top, seq.gflops.iloc[0])
        t = sorted(s[(s.workload == wl) & (s.impl != 'sequential')].threads.unique())
        ax.plot(t, [PEAK_CORE * v for v in t], color='#999999', lw=0.8, ls='--', label='Nominal peak')
        ax.set_xscale('log', base=2)
        ax.set_xticks(t)
        ax.set_xticklabels(t)
        ax.minorticks_off()
        ax.margins(x=0.08)
        ax.set_ylim(0, 1.25 * top)  # data first; the peak line may leave the panel
        ax.set_title(wl)
        ax.set_xlabel('threads')
        if j % ncol == 0:
            ax.set_ylabel('GFLOP/s')
        ax.grid(alpha=0.3)
    handles, labels = axes[0].get_legend_handles_labels()
    for ax in axes[len(workloads):]:
        ax.axis('off')
    axes[len(workloads)].legend(handles, labels, loc='center', frameon=False, fontsize=8)
    fig.tight_layout(w_pad=1.0, h_pad=0.8)
    save(fig, out, 'gflops_vs_threads')


def plot_workloads(s, workloads, out):
    common = int(s[s.impl == 'openmp'].groupby('workload').threads.max().min())
    bars = (('sequential', 1, SEQ, 'Ours, sequential'), ('opencv', 1, CV1, 'OpenCV, 1 thread'),
            ('opencv', 'best', CV, 'OpenCV, best thread count'), ('openmp', common, OURS, f'Ours, {common} threads'))
    fig, ax = plt.subplots(figsize=(COLUMN_WIDTH, 2.5))
    width, xs = 0.2, range(len(workloads))
    for i, (impl, th, color, name) in enumerate(bars):
        vals, used = [], []
        for wl in workloads:
            d = s[(s.workload == wl) & (s.impl == impl)]
            d = d.loc[[d.gflops.idxmax()]] if th == 'best' and len(d) else d[d.threads == th]
            vals.append(d.gflops.iloc[0] if len(d) else 0)
            used.append(int(d.threads.iloc[0]) if len(d) else 0)
        pos = [x + (i - 1.5) * width for x in xs]
        ax.bar(pos, vals, width, color=color, label=name)
        if th == 'best':  # label OpenCV's best thread count above its bar
            for p, v, n in zip(pos, vals, used):
                if n:
                    ax.text(p, v + 8, str(n), ha='center', va='bottom', fontsize=6)
    ax.set_xticks(list(xs))
    ax.set_xticklabels([short(wl) for wl in workloads], fontsize=6.5)
    ax.set_ylabel('GFLOP/s')
    ax.set_ylim(top=ax.get_ylim()[1] * 1.4)
    ax.legend(loc='upper left', ncol=2, frameon=False, fontsize=6.5, handlelength=1.2, columnspacing=0.8)
    ax.grid(axis='y', alpha=0.3)
    fig.tight_layout()
    save(fig, out, 'workloads_at_max')


def plot_efficiency(s, workloads, out):
    fig, ax = plt.subplots(figsize=(COLUMN_WIDTH, 2.5))
    for wl in workloads:
        seq = s[(s.workload == wl) & (s.impl == 'sequential')]
        d = s[(s.workload == wl) & (s.impl == 'openmp')].sort_values('threads')
        if len(seq) and len(d):
            ax.plot(d.threads, 100 * seq.ns.iloc[0] / (d.ns * d.threads), 'o-', label=wl)
    ax.set_xscale('log', base=2)
    t = sorted(s[s.impl == 'openmp'].threads.unique())
    ax.set_xticks(t)
    ax.set_xticklabels(t)
    ax.minorticks_off()
    ax.set_xlabel('threads')
    ax.set_ylabel('efficiency vs sequential (%)')
    ax.grid(alpha=0.3)
    ax.legend(fontsize=6.5, frameon=False)
    fig.tight_layout()
    save(fig, out, 'efficiency')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('csv', nargs='+')
    ap.add_argument('-o', '--out', default='plots')
    ap.add_argument('--label', default='close', help='thread-placement stage to plot')
    ap.add_argument('--seq-label', default=None, help='stage whose sequential rows give the baseline')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    s = summarize(load(a.csv), a.label, a.seq_label or a.label)
    s.sort_values(['workload', 'impl', 'threads']).to_csv(os.path.join(a.out, 'summary.csv'), index=False)
    workloads = sorted(s.workload.unique())
    plot_scaling(s, workloads, a.out)
    plot_workloads(s, workloads, a.out)
    plot_efficiency(s, workloads, a.out)
    print(f'plotted stage: {a.label}; sequential baseline stage: {a.seq_label or a.label}')
    print(s.sort_values(['workload', 'impl', 'threads']).to_string(index=False))


if __name__ == '__main__':
    main()
