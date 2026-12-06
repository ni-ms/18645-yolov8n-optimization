#!/usr/bin/env python3
"""Plot collected ECE measurements only; no candidate library is loaded."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

R = Path(__file__).resolve().parents[1]
(R/'report/generated/figures').mkdir(parents=True,exist_ok=True)
p = list(csv.DictReader((R/'results/processed/performance_recomputed.csv').open()))
pairs = list(csv.DictReader((R/'results/processed/comparison_5x16_6x16.csv').open()))
b = {(x['case_id'],x['variant']):x for x in p}
order = [x['case_id'] for x in pairs]
plt.rcParams.update({'font.size':9,'font.family':'DejaVu Sans','axes.spines.top':False,'axes.spines.right':False})
fig,ax=plt.subplots(figsize=(9.5,10))
for i,x in enumerate(pairs):
    mid=float(x['a_over_b']);lo=float(x['a_min_ns'])/float(x['b_max_ns']);hi=float(x['a_max_ns'])/float(x['b_min_ns'])
    color={'tie':'#7c8790','direct_6x16':'#246b80','direct_5x16':'#ac5a20'}[x['decision']]
    ax.errorbar(mid,i,xerr=[[mid-lo],[hi-mid]],fmt='o',color=color,ms=4,capsize=2)
ax.axvline(1,color='black',lw=.8)
ax.set_yticks(range(35),[x['case_id'].replace('-i001','') for x in pairs],fontsize=8)
ax.invert_yaxis();ax.set_xlabel('5x16 time / 6x16 time (right favors 6x16)')
ax.set_title('12 shapes favor 6x16; 2 favor 5x16; 21 ties\nWhiskers span ratios of process-median extremes; not confidence intervals',fontsize=10)
fig.tight_layout();fig.savefig(R/'report/generated/figures/comparison_5x16_6x16.png',dpi=180);plt.close(fig)
fig,axs=plt.subplots(2,1,figsize=(10.2,5.6),sharex=True)
for n,label in [('opencv_4.12','OpenCV source'),('plain_cpp','Plain C++'),('direct_5x16','5x16'),('direct_6x16','6x16'),('direct_5x16_panel64','5x16 panel64'),('packed_12x8','Packed12 public')]:
    xs=[b[c,n] for c in order];g=np.array([float(x['useful_GFLOPs']) for x in xs]);times=np.array([float(x['median_ns'])/1000 for x in xs])
    axs[0].plot(g,'.-',label=label,ms=3,lw=.9);axs[1].plot(times,'.-',ms=3,lw=.9)
axs[0].axhline(76.8,color='gray',ls='--',lw=.8,label='76.8 nominal reference')
axs[0].set_ylabel('Useful GFLOP/s');axs[0].legend(ncol=4,fontsize=7,frameon=False)
axs[1].set_ylabel('Elapsed microseconds');axs[1].set_yscale('log')
axs[1].set_xticks(range(35),[c.replace('-i001','') for c in order],rotation=90,fontsize=6)
fig.tight_layout();fig.savefig(R/'report/generated/figures/native_performance.png',dpi=180);plt.close(fig)
fig,ax=plt.subplots(figsize=(10.2,2.45))
for n,label in [('opencv_4.12','OpenCV source'),('plain_cpp','Plain C++'),('direct_5x16','5x16'),('direct_6x16','6x16'),('direct_5x16_panel64','5x16 panel64'),('packed_12x8','Packed12 public')]:
    ax.plot([float(b[c,n]['useful_GFLOPs']) for c in order],'.-',label=label,ms=3,lw=.9)
ax.axhline(76.8,color='gray',ls='--',lw=.8,label='Nominal 2.4 GHz reference')
ax.set_ylabel('Useful GFLOP/s');ax.set_xlabel('35 matched shape indices; workloads.csv supplies C, S, O')
ax.legend(ncol=4,fontsize=7,frameon=False);fig.tight_layout();fig.savefig(R/'report/generated/figures/report_performance.png',dpi=180);plt.close(fig)
print('Created three figures from archived measurements only.')
