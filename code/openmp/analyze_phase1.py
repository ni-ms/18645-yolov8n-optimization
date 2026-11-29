#!/usr/bin/env python3
"""Repeatability and comparison tables for Phase 1 clean runs (CSV only, no execution).

Usage: python3 analyze_phase1.py results/p4-A results/p4-B -o analysis
Reads bench_ours.csv and bench_opencv.csv of each run, label=close only.
Each cell is the median of its repeats (ns_per_call); spread is (max-min)/median of the repeats.
Writes repeatability.csv, comparisons.csv and anomalies.csv to the output folder and prints a summary.
Combined values are the mean of the per-run medians (the median of two values).
"""
import argparse, os
import pandas as pd

FLAG_PCT = 5.0


def load_run(path):
    o = pd.read_csv(os.path.join(path, 'bench_ours.csv'))
    c = pd.read_csv(os.path.join(path, 'bench_opencv.csv'))
    d = pd.concat([o, c], ignore_index=True)
    d = d[d.label == 'close'].copy()
    d['wl'] = 'C' + d.C.astype(str) + '/S' + d.S.astype(str) + '/O' + d.O.astype(str)
    g = d.groupby(['wl', 'config', 'threads'], as_index=False).agg(
        ns=('ns_per_call', 'median'), ns_min=('ns_per_call', 'min'), ns_max=('ns_per_call', 'max'),
        gflops=('gflops', 'median'), n=('repeat', 'count'))
    g['spread_pct'] = 100 * (g.ns_max - g.ns_min) / g.ns
    return g


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('runs', nargs='+')
    ap.add_argument('-o', '--out', default='analysis')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    names = [os.path.basename(os.path.normpath(r)) for r in a.runs]
    runs = {n: load_run(r) for n, r in zip(names, a.runs)}
    keys = ['wl', 'config', 'threads']

    # Repeatability: run-to-run difference between the per-run medians (first run is the reference).
    ref, other = names[0], names[1]
    rep = runs[ref].merge(runs[other], on=keys, suffixes=('_1', '_2'))
    rep['diff_pct'] = 100 * (rep.ns_2 - rep.ns_1) / rep.ns_1
    rep['flag_gt5pct'] = rep.diff_pct.abs() > FLAG_PCT
    rep = rep.rename(columns={'ns_1': f'{ref}_ns', 'ns_2': f'{other}_ns',
                              'spread_pct_1': f'{ref}_spread_pct', 'spread_pct_2': f'{other}_spread_pct'})
    rep = rep[keys + [f'{ref}_ns', f'{other}_ns', 'diff_pct', 'flag_gt5pct',
                      f'{ref}_spread_pct', f'{other}_spread_pct']]
    rep.to_csv(os.path.join(a.out, 'repeatability.csv'), index=False, float_format='%.2f')

    # Comparisons per run and combined.
    rows = []
    for label, src in [(n, runs[n]) for n in names] + [('combined', None)]:
        if src is None:
            src = runs[names[0]].copy()
            src['ns'] = (runs[names[0]].ns.values + runs[names[1]].ns.values) / 2
            src['gflops'] = (runs[names[0]].gflops.values + runs[names[1]].gflops.values) / 2
        for wl in sorted(src.wl.unique()):
            seq = src[(src.wl == wl) & (src.config == 'sequential')].ns.iloc[0]
            for t in sorted(src.threads.unique()):
                get = lambda cfg: src[(src.wl == wl) & (src.config == cfg) & (src.threads == t)]
                auto, p64, cv = get('auto'), get('panel64'), get('opencv')
                if auto.empty:
                    continue
                a_ns = auto.ns.iloc[0]
                row = dict(run=label, wl=wl, threads=t, seq_us=seq / 1e3, auto_us=a_ns / 1e3,
                           auto_gflops=auto.gflops.iloc[0], speedup_auto=seq / a_ns,
                           eff_auto_pct=100 * seq / a_ns / t)
                if not p64.empty:
                    row.update(panel64_us=p64.ns.iloc[0] / 1e3, panel64_over_auto=p64.ns.iloc[0] / a_ns)
                if not cv.empty:
                    row.update(opencv_us=cv.ns.iloc[0] / 1e3, opencv_gflops=cv.gflops.iloc[0],
                               opencv_over_auto=cv.ns.iloc[0] / a_ns)
                rows.append(row)
    comp = pd.DataFrame(rows)
    comp.to_csv(os.path.join(a.out, 'comparisons.csv'), index=False, float_format='%.3f')

    # Anomaly checks: (a) 7->10 threads, (b) C192 panel64 vs auto at 20, (c) C384 one-thread time.
    an = []
    for label in names + ['combined']:
        c = comp[comp.run == label]
        for wl in sorted(c.wl.unique()):
            w = c[c.wl == wl].set_index('threads')
            if 7 in w.index and 10 in w.index:
                an.append(dict(check='a_7_to_10', run=label, wl=wl,
                               auto_10_over_7=w.loc[10, 'auto_us'] / w.loc[7, 'auto_us'],
                               panel64_10_over_7=(w.loc[10, 'panel64_us'] / w.loc[7, 'panel64_us']) if 'panel64_us' in w else None))
            if 20 in w.index and 'panel64_over_auto' in w:
                an.append(dict(check='b_panel_vs_auto_at_20', run=label, wl=wl,
                               panel64_over_auto=w.loc[20, 'panel64_over_auto']))
    seq = {n: runs[n][(runs[n].config == 'sequential')].set_index('wl').ns / 1e3 for n in names}
    for wl in sorted(seq[names[0]].index):
        an.append(dict(check='c_sequential_us', wl=wl, **{n: round(seq[n][wl], 1) for n in names},
                       ratio=round(seq[names[0]][wl] / seq[names[1]][wl], 3)))
    pd.DataFrame(an).to_csv(os.path.join(a.out, 'anomalies.csv'), index=False, float_format='%.3f')

    print(f'== repeatability {ref} vs {other} (close, median us); flagged |diff|>{FLAG_PCT}%')
    show = rep.copy()
    show[f'{ref}_ns'] /= 1e3; show[f'{other}_ns'] /= 1e3
    print(show.round(2).to_string(index=False))
    print(f'\nflagged cells: {int(rep.flag_gt5pct.sum())} of {len(rep)}; '
          f'max |diff| {rep.diff_pct.abs().max():.2f}%; median |diff| {rep.diff_pct.abs().median():.2f}%')
    print(f'max within-run spread: {ref} {rep[f"{ref}_spread_pct"].max():.1f}%, '
          f'{other} {rep[f"{other}_spread_pct"].max():.1f}%')
    print('\n== comparisons (close)')
    print(comp.round(2).to_string(index=False))
    print('\n== anomalies')
    print(pd.DataFrame(an).round(3).to_string(index=False))


if __name__ == '__main__':
    main()
