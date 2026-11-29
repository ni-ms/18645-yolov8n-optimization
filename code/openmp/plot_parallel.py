#!/usr/bin/env python3
"""Plots and summary table from bench.cpp / bench_opencv.py CSV files.

Usage: python3 plot_parallel.py results/bench_ours.csv results/bench_opencv.csv -o results/plots
Needs only pandas + matplotlib; reads timing CSVs (no assembly).
Outputs:
  gflops_vs_threads.pdf/png  one panel per workload: ours (best osplit) vs OpenCV
  workloads_at_max.pdf/png   all workloads at the largest common thread count + sequential
  efficiency.pdf/png         parallel efficiency of ours relative to sequential variant 1
  summary.csv                medians used in the plots
"""
import argparse, os
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OURS, CV, SEQ = '#2a6fdb', '#d9822b', '#5b5b5b'
PEAK_CORE = 76.8  # GFLOP/s per core at nominal 2.4 GHz (32 FLOP/cycle)


def load(paths):
    df = pd.concat([pd.read_csv(p) for p in paths], ignore_index=True)
    df['workload'] = 'C' + df.C.astype(str) + '/S' + df.S.astype(str) + '/O' + df.O.astype(str)
    return df


def summarize(df, label):
    # Sequential rows are recorded at the start of every bench stage; use only the
    # ones from the plotted stage so a noisier stage cannot shift the baseline.
    d = df[(df.label == label) | ((df.impl == 'opencv') & (df.label == label))]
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
        fig.savefig(os.path.join(out, f'{name}.{ext}'), bbox_inches='tight', dpi=200)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('csv', nargs='+')
    ap.add_argument('-o', '--out', default='plots')
    ap.add_argument('--label', default='close', help='thread-placement label to plot')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    s = summarize(load(a.csv), a.label)
    s.sort_values(['workload', 'impl', 'threads']).to_csv(os.path.join(a.out, 'summary.csv'), index=False)
    workloads = sorted(s.workload.unique())

    fig, axes = plt.subplots(1, len(workloads), figsize=(3.2 * len(workloads), 3.2), sharey=False)
    for ax, wl in zip(axes, workloads):
        for impl, color, name in (('openmp', OURS, 'Ours (OpenMP, planned split)'),
                                  ('openmp_panel64', '#8fb3ee', 'Ours (panels only)'), ('opencv', CV, 'OpenCV 4.12')):
            d = s[(s.workload == wl) & (s.impl == impl)].sort_values('threads')
            if len(d):
                ax.plot(d.threads, d.gflops, 'o-', color=color, label=name)
        seq = s[(s.workload == wl) & (s.impl == 'sequential')]
        if len(seq):
            ax.axhline(seq.gflops.iloc[0], color=SEQ, ls=':', lw=1, label='Ours sequential')
        t = sorted(s[s.workload == wl].threads.unique())
        ax.plot(t, [PEAK_CORE * v for v in t], color='#999999', lw=0.8, ls='--', label='Peak (nominal)')
        ax.set_xscale('log', base=2)
        ax.set_xticks(t)
        ax.set_xticklabels(t)
        ax.set_title(wl, fontsize=9)
        ax.set_xlabel('threads')
        ax.grid(alpha=0.3)
    axes[0].set_ylabel('GFLOP/s')
    axes[0].legend(fontsize=7)
    save(fig, a.out, 'gflops_vs_threads')

    common = s[s.impl == 'openmp'].groupby('workload').threads.max().min()
    fig, ax = plt.subplots(figsize=(6.5, 3.2))
    width, xs = 0.27, range(len(workloads))
    for i, (impl, color, name, th) in enumerate((('sequential', SEQ, 'Ours sequential (1 thread)', 1),
                                                  ('opencv', CV, f'OpenCV ({common} threads)', common),
                                                  ('openmp', OURS, f'Ours OpenMP ({common} threads)', common))):
        vals = []
        for wl in workloads:
            d = s[(s.workload == wl) & (s.impl == impl) & (s.threads == th)]
            vals.append(d.gflops.iloc[0] if len(d) else 0)
        ax.bar([x + (i - 1) * width for x in xs], vals, width, color=color, label=name)
    ax.set_xticks(list(xs))
    ax.set_xticklabels(workloads, fontsize=8)
    ax.set_ylabel('GFLOP/s')
    ax.set_ylim(top=ax.get_ylim()[1] * 1.3)
    ax.legend(fontsize=7, loc='upper left', ncol=3)
    ax.grid(axis='y', alpha=0.3)
    save(fig, a.out, 'workloads_at_max')

    fig, ax = plt.subplots(figsize=(4.5, 3.2))
    for wl in workloads:
        seq = s[(s.workload == wl) & (s.impl == 'sequential')]
        d = s[(s.workload == wl) & (s.impl == 'openmp')].sort_values('threads')
        if len(seq) and len(d):
            ax.plot(d.threads, 100 * seq.ns.iloc[0] / (d.ns * d.threads), 'o-', label=wl)
    ax.set_xscale('log', base=2)
    ax.set_xlabel('threads')
    ax.set_ylabel('parallel efficiency vs sequential (%)')
    ax.grid(alpha=0.3)
    ax.legend(fontsize=7)
    save(fig, a.out, 'efficiency')
    print(s.sort_values(['workload', 'impl', 'threads']).to_string(index=False))


if __name__ == '__main__':
    main()
