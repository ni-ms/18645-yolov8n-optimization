#!/usr/bin/env python3
"""Build report figures and exact C++ excerpts from preserved evidence only.

Never builds, imports, loads or runs a target kernel; never reads assembly.
"""
from pathlib import Path
import csv
import hashlib
import json
import sys
from collections import Counter

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

R = (Path(__file__).resolve().parents[2] / '.project')
OUT = R / 'report/generated/latest'
OUT.mkdir(parents=True, exist_ok=True)
INPUTS = {}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(name):
    p = R / name
    INPUTS[name] = sha(p)
    return p.read_text()


summary = json.loads(read('docs/optimization_20261030_summary.json'))
pair = json.loads(read('archives/experiments/36_lean_copy_compute_overlap/primary_overlap_pair.json'))
verification = json.loads(read(summary['verification']))
assert verification['passed'] and not verification['raw_assembly_inspected_on_Mac']
assert pair['passed'] and pair['run'] == summary['run']
cases = summary['cases']
assert len(cases) == 5
for c in cases:
    eta = 2*c['C']*c['S']*c['O']/np.array(c['six_user_cycle_medians'])/32
    assert np.allclose(eta, c['six_peak_fractions'], rtol=0, atol=1e-12)
    assert np.allclose([min(eta), max(eta)], c['peak_fraction_range'])

plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 8,
                     'axes.spines.top': False, 'axes.spines.right': False,
                     'pdf.fonttype': 42, 'svg.fonttype': 'none',
                     'axes.titlesize': 9, 'axes.labelsize': 8})
colors = ['#196b87', '#d17a2b', '#628451', '#a15674', '#637480']


def save(fig, name):
    if '--keep-figures' in sys.argv:
        plt.close(fig)
        return
    fig.savefig(OUT / (name+'.pdf'), bbox_inches='tight', pad_inches=.04)
    fig.savefig(OUT / (name+'.png'), dpi=240, bbox_inches='tight', pad_inches=.04)
    plt.close(fig)


# Six process/backing medians are visible, with a min-to-max line (no CI).
fig, (ax, bx) = plt.subplots(1, 2, figsize=(7.15, 2.0),
                            gridspec_kw={'width_ratios': [1.28, 1]})
for i, c in enumerate(cases):
    values = 100*np.array(c['six_peak_fractions'])
    ax.plot([min(values), max(values)], [i, i], color=colors[0], lw=2)
    for j, v in enumerate(values):
        ax.scatter(v, i+(j-2.5)*.045, s=12,
                   marker='o' if j % 2 == 0 else 's',
                   color=colors[j//2], zorder=3)
ax.set_yticks(range(5), [f"{c['C']}/{c['S']}/{c['O']}" for c in cases])
ax.invert_yaxis(); ax.set_xlim(78, 96)
for value in [80, 90, 95]:
    ax.axvline(value, ls='--', color='#9ca3aa', lw=.7, zorder=0)
ax.set_xlabel('Useful FP32 peak (%) = 100 x 2COS / (32c)')
ax.set_ylabel('Shape C/S/O')
ax.set_title('(a) Latest selected observations')
ax.grid(axis='x', alpha=.13)
for i, key in enumerate(['nt_copy_control', 'frozen_store_previous']):
    ps = pair['comparisons'][key]['pairs']
    vals = [100*x['cycle_reduction'] for x in ps]
    bx.plot([min(vals), max(vals)], [i, i], color='#a15674', lw=2)
    for j, v in enumerate(vals):
        bx.scatter(v, i+(j-2.5)*.045, s=12,
                   marker='o' if j % 2 == 0 else 's', color=colors[j//2], zorder=3)
bx.axvline(0, color='#374151', lw=.8)
bx.set_yticks([0, 1], ['Same-library\ncopy control', 'Frozen 90%\nbaseline'])
bx.invert_yaxis(); bx.set_xlim(-1.2, .2)
bx.set_xlabel('Overlap cycle reduction (%)\nPositive values favor overlap')
bx.set_title('(b) Primary: overlap trial rejected')
bx.grid(axis='x', alpha=.13)
fig.tight_layout(w_pad=1.2)
save(fig, 'latest_results')

# Step 75 recalculates the retained algorithms against OpenCV in this SAME run.
# In particular, use frozen_store_previous on primary, not the best prefetch cell.
public = json.loads(read('docs/public_cpu_code_review.json'))
assert public['measurement_input']['run'] == summary['run']
medians_text = read(public['measurement_input']['csv'])
assert INPUTS[public['measurement_input']['csv']] == public['measurement_input']['sha256']
medians = list(csv.DictReader(medians_text.splitlines()))
lookup = {(x['case_id'],x['variant'],int(x['repeat']),int(x['input_slot'])):x
          for x in medians if x['role']=='grid' and x['input_offset']=='0'}
for c in public['matched_comparisons']:
    for p in c['pairs']:
        key = c['case_id'], c['candidate_variant'], p['repeat'],p['aligned_input_slot']
        cand = lookup[key]
        base = lookup[c['case_id'],'opencv_4.12',p['repeat'],p['aligned_input_slot']]
        assert abs(float(base['median_ns'])/float(cand['median_ns'])-p['elapsed_speedup'])<1e-12
        assert abs(float(base['median_user_cycles'])/float(cand['median_user_cycles'])-p['user_cycle_speedup'])<1e-12
source_manifest=json.loads(read(public['source_manifest']))
for source in source_manifest['files']:
    read(source['snapshot'])
    assert INPUTS[source['snapshot']]==source['sha256']
fig, axs = plt.subplots(1,2,figsize=(7.15,2.5),sharey=True)
for ax,metric,label in zip(axs,['elapsed_speedup','user_cycle_speedup'],
                            ['OpenCV elapsed / candidate elapsed',
                             'OpenCV user cycles / candidate user cycles']):
    for i,c in enumerate(public['matched_comparisons']):
        values=[p[metric] for p in c['pairs']]
        ax.plot([min(values),max(values)],[i,i],color=colors[0],lw=2)
        for j,v in enumerate(values):
            ax.scatter(v,i+(j-2.5)*.045,s=18,marker='o' if j%2==0 else 's',
                       color=colors[j//2],zorder=3)
    ax.axvline(1,ls='--',color='#6b7280',lw=.8)
    ax.set_xlim(1,1.8);ax.set_xlabel(label+'\nRatio > 1 favors the candidate')
    ax.grid(axis='x',alpha=.15)
axs[0].set_yticks(range(5),['/'.join(map(str,c['C_S_O'])) for c in public['matched_comparisons']])
axs[0].set_ylabel('Shape C/S/O');axs[0].invert_yaxis()
axs[0].set_title('(a) Matched elapsed public calls')
axs[1].set_title('(b) Matched counted user cycles')
fig.tight_layout(w_pad=1.4);save(fig,'opencv_comparison')
with (OUT/'opencv_comparison.csv').open('w') as f:
    w=csv.writer(f);w.writerow(['run','case_id','candidate_variant','repeat','aligned_input_slot','baseline_ns','candidate_ns','elapsed_speedup','user_cycle_speedup'])
    for c in public['matched_comparisons']:
        for p in c['pairs']:
            w.writerow([summary['run'],c['case_id'],c['candidate_variant'],*[p[k] for k in ['repeat','aligned_input_slot','baseline_ns','candidate_ns','elapsed_speedup','user_cycle_speedup']]])

# Original-study cycles: distinct workloads, not repetitions of one workload.
original = json.loads(read('report/cycle_computations.json'))
order = list(dict.fromkeys(x['case_id'] for x in original))
fig, ax = plt.subplots(figsize=(7.15, 1.35))
names = [('opencv_4.12', 'OpenCV source'), ('direct_5x16', '5x16'),
         ('direct_6x16', '6x16'), ('direct_5x16_panel64', '5x16 panel64'),
         ('packed_12x8', 'Packed12 public')]
for i, (key, label) in enumerate(names):
    rows = {x['case_id']: x for x in original if x['variant'] == key}
    ax.scatter(range(1, len(order)+1),
               [rows[k]['median_cycles_per_call'] for k in order],
               s=9, label=label, color=colors[i], marker=['o','s','^','D','x'][i])
ax.set_yscale('log'); ax.set_ylabel('User cycles/call')
ax.set_xlabel('Original study: 35 distinct workload indices (shape key in CSV)')
ax.set_xticks([1,5,10,15,20,25,30,35]); ax.grid(axis='y', alpha=.15)
ax.legend(ncol=5, loc='upper center', bbox_to_anchor=(.5, 1.32),
          frameon=False, fontsize=7, columnspacing=1, handletextpad=.25)
fig.tight_layout(pad=.2)
save(fig, 'original_cycles')
with (OUT/'original_shape_key.csv').open('w') as f:
    w = csv.writer(f); w.writerow(['index', 'case_id', 'C', 'S', 'O'])
    for i, case in enumerate(order, 1):
        c = next(x for x in original if x['case_id'] == case)
        w.writerow([i, case, c['C'], c['S'], c['O']])

base = 'archives/experiments/05_full_alignment/alignment-rerun-full-20261029T174515Z-1883027/analysis/alignment-rerun-full-20261029T174515Z-1883027-offline/'
comparisons = list(csv.DictReader(read(base+'controlled_comparisons.csv').splitlines()))
contrasts = list(csv.DictReader(read(base+'input_placement_contrasts.csv').splitlines()))
counts = []
for offset, expected in [('0', [1,13,21]), ('16', [0,19,16])]:
    cs = Counter(x['decision'] for x in comparisons
                 if x['comparison']=='5x16_vs_6x16' and x['input_offset']==offset)
    got = [cs[x] for x in ['direct_5x16','direct_6x16','tie']]
    assert got == expected
    counts.append(got)
fig, (ax, bx) = plt.subplots(2, 1, figsize=(7.15, 3.8),
                            gridspec_kw={'height_ratios': [.9, 1.5]})
left = np.zeros(2)
for n, label, color in zip(range(3), ['5x16 wins','6x16 wins','Ties'],
                            [colors[1],colors[0],'#c4cbd0']):
    vals = [x[n] for x in counts]
    ax.barh([0,1], vals, left=left, color=color, label=label, height=.55)
    for j,v in enumerate(vals):
        if v: ax.text(left[j]+v/2,j,str(v),ha='center',va='center',fontsize=9)
    left += vals
ax.set_yticks([0,1], ['Input +0','Input +16']); ax.invert_yaxis()
ax.set_ylim(1.85,-.55)  # Reserve a separate legend row below the bars.
ax.set_xlim(0,35); ax.set_xlabel('Number of shapes (35 per placement)')
ax.set_title('(a) Full matrix: descriptive tile decisions')
ax.legend(ncol=3,loc='lower right',frameon=False,fontsize=7)
for j,(key,label) in enumerate([('direct_5x16','5x16'),('direct_6x16','6x16'),
                                  ('direct_5x16_panel64','5x16 panel64')]):
    rows = {x['case_id']: x for x in contrasts if x['variant']==key}
    assert len(rows) == 35
    bx.scatter(np.arange(1,36)+(j-1)*.16,
               [float(rows[c]['offset16_over_offset0']) for c in order],
               s=17, color=colors[j], marker=['o','s','^'][j], label=label)
bx.axhline(1,color='#374151',lw=.8)
bx.set_xlabel('Workload index (same shape key as original-cycle figure)')
bx.set_ylabel('Elapsed time: input +16 / +0')
bx.set_title('(b) Input placement: above 1 means +16 is slower')
bx.set_xticks([1,5,10,15,20,25,30,35]); bx.grid(axis='y',alpha=.15)
bx.set_ylim(.94,1.80)  # Keep the legend above every recorded point.
bx.legend(ncol=3,frameon=False,fontsize=7,loc='upper right')
fig.tight_layout(h_pad=1.4)
save(fig, 'alignment_results')

# Extract contiguous text; never simplify or regenerate a measured kernel.
manifest = []


def excerpt(key, path, start, end):
    source = read(path)
    lines = source.splitlines(keepends=True)
    data = ''.join(lines[start-1:end])
    target = OUT/(key+'.cpp')
    target.write_text(data)
    assert target.read_text() == ''.join(lines[start-1:end])
    manifest.append(dict(id=key, source=path, first_line=start, last_line=end,
                         source_sha256=INPUTS[path], excerpt_sha256=sha(target)))


def block(source, marker, start_at=0):
    start = source.index(marker,start_at); brace = source.index('{',start); depth = 1; i = brace+1
    while depth:
        if source[i]=='{': depth+=1
        elif source[i]=='}': depth-=1
        i+=1
    return source[:start].count('\n')+1, source[:i].count('\n')+1


p = 'src/tiles_generated.h'; source=read(p)
start,end=block(source,'extern "C" __attribute__((noinline)) void direct_5_16(')
excerpt('direct5_complete',p,start,end)
p='src/vec8.h'; source=read(p); excerpt('vector_helpers',p,1,len(source.splitlines()))
p='diagnostics/stall_store_v1/fixed_tiles.h'; source=read(p)
pos=source.index('if constexpr(M==6)')
u=source.index('if constexpr(U>0)',pos)
start,end=block(source,source[u:source.index('{',u)],u)
excerpt('retained_kernel_entry',p,source[:pos].count('\n')+1,end)
excerpt('retained_kernel_complete',p,1,len(source.splitlines()))
p='diagnostics/stall_store_v1/pack_tiles.h'; source=read(p)
excerpt('retained_copy',p,1,len(source.splitlines()))
p='diagnostics/stall_store_v1/candidate.cpp'; source=read(p)
start=source[:source.index('template<int C,int S,int O,int Mode>')].count('\n')+1
end=source[:source.index(' else if constexpr(C==384',source.index('template<int C,int S,int O,int Mode>'))].count('\n')
excerpt('retained_stream_dispatch',p,start,end)
p='diagnostics/copy_prefetch_v1/pack_tiles.h'; source=read(p)
excerpt('bounded_prefetch_copy',p,1,len(source.splitlines()))
p='diagnostics/lean_overlap_v2/candidate.cpp'; source=read(p)
start,end=block(source,'template<bool Stream> static __attribute__((noinline)) void overlap_primary(')
excerpt('rejected_overlap_schedule',p,start,end)
# Confirm measured-source package identities, separately from measured binary IDs.
for directory in ['stall_store_v1','copy_prefetch_v1','lean_overlap_v2']:
    m=json.loads(read(f'diagnostics/{directory}/manifest.json'))['files']
    for x in manifest:
        if x['source'].startswith(f'diagnostics/{directory}/'):
            assert x['source_sha256']==m[Path(x['source']).name], x['source']

tex=[]
for x in manifest:
    if x['id']=='retained_kernel_complete':
        continue  # Complete compute template has its own supplement section.
    if x['id']=='retained_copy':
        tex.append('\\newpage')  # Keep the short helper together on one page.
    tex.append('\\itemhead{'+x['id'].replace('_',' ')+'.} Exact source: \\path{'+x['source']+'}, lines '+str(x['first_line'])+'--'+str(x['last_line'])+'.')
    tex.append('\\lstinputlisting[firstnumber='+str(x['first_line'])+']{generated/latest/'+x['id']+'.cpp}')
    if x['id'] in ['direct5_complete','retained_copy','bounded_prefetch_copy']:
        tex.append('\\newpage')
(OUT/'snippet_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
(OUT/'exact_listings.tex').write_text('\n'.join(tex)+'\n')
with (OUT/'latest_results.csv').open('w') as f:
    w=csv.writer(f);w.writerow(['run','case_id','C','S','O','variant','library_sha256','variant_id','process','input_slot','user_cycles_per_call','peak_percent'])
    for c in cases:
        for j,(cy,eta) in enumerate(zip(c['six_user_cycle_medians'],c['six_peak_fractions'])):
            ident=c['exact_identity']
            w.writerow([summary['run'],c['case_id'],c['C'],c['S'],c['O'],c['selected_descriptive_variant'],ident['sha256'],ident['variant_id'],j//2+1,j%2,cy,100*eta])
(OUT/'figure_data.json').write_text(json.dumps(dict(
    local_date='2026-10-30 America/Los_Angeles', latest_run=summary['run'],
    original_cycle_scope='Original native study only; median of 21 cycle-per-call batches',
    latest_scope='One matched full-five frame; six medians = 3 processes x 2 aligned backings; seven batches per median; no confidence intervals',
    latest_cases=cases, overlap_pairs=pair, alignment_decision_counts=counts,
    opencv_matched_comparisons=public['matched_comparisons'],public_source_files_verified=len(source_manifest['files']),
    no_target_execution=True, no_assembly_read=True, input_sha256=INPUTS),indent=2)+'\n')
print('Built 4 vector/raster figures, exact C++ listings and evidence manifests.')
