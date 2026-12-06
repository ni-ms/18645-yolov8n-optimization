#!/usr/bin/env python3
"""Plot ECE follow-up data only; native kernels are never loaded."""
import csv
import statistics as st
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
R=Path(__file__).resolve().parents[1]
(R/'report/generated/figures').mkdir(parents=True,exist_ok=True)
rows=list(csv.DictReader((R/'results/processed/followup/process_medians.csv').open()))
alloc=list(csv.DictReader((R/'results/processed/followup/allocation_offsets.csv').open()))
assoc=list(csv.DictReader((R/'results/processed/followup/alignment_association.csv').open()))
fig,axes=plt.subplots(1,2,figsize=(10.4,4.4))
for ax,cid in zip(axes,['s320-i001-n121','s640-i001-n114']):
    xs=[x for x in rows if x['case_id']==cid and x['variant']=='direct_5x16']
    offsets=[int(x['x_mod64']) for x in alloc if x['case_id']==cid]
    times=[float(x['median_ns'])/1e6 for x in xs]
    ax.bar(range(1,6),times,color=['#246b80' if o%32==0 else '#b06328' for o in offsets])
    ax.set_xticks(range(1,6),[f'{i}\n{o} B' for i,o in enumerate(offsets,1)])
    ax.set_xlabel('Process / input address modulo 64')
    ax.set_ylabel('5x16 elapsed milliseconds per call')
    a=next(x for x in assoc if x['case_id']==cid and x['variant']=='direct_5x16')
    ax.set_title(f"{cid}\nP5 / first-four median: time {float(a['process5_time_over_first4_median']):.3f}, cycles {float(a['process5_cycles_over_first4_median']):.3f}",fontsize=10)
    ax.spines[['top','right']].set_visible(False)
fig.legend(handles=[Patch(color='#246b80',label='Input aligned to 32 bytes'),Patch(color='#b06328',label='Input offset by 16 bytes from 32-byte alignment')],loc='lower center',ncol=2,fontsize=9,frameon=False)
fig.suptitle('Placement association persists in elapsed time and user cycles\nOutput and internal placement can co-vary; this is not an isolated causal test',fontsize=11)
fig.tight_layout(rect=(0,.10,1,.88))
fig.savefig(R/'report/generated/figures/followup_alignment_association.png',dpi=180)
print('Saved follow-up placement association plot from ECE data.')
