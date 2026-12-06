"""Show actual ECE batch timings; no trimming or native kernel execution."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent
rows = list(csv.DictReader((OUT/'worst_cells_raw_batches.csv').open()))
medians = list(csv.DictReader((OUT/'worst_cells_processes.csv').open()))
examples = [('s640-i001-n229',16,'direct_4x8','C16, S33600, O1; input+16'),
            ('s320-i001-n121',0,'direct_3x8','C192, S1600, O64; input0'),
            ('s640-i001-n096',0,'direct_5x16_panel64','C512, S400, O256; input0')]
fig, axes = plt.subplots(1, 3, figsize=(12.5, 4.2))
for ax, (case, off, name, dims) in zip(axes, examples):
    for rep, color in zip([1,2,3], ['#287d98','#ab6a21','#7442a0']):
        xs = [x for x in rows if x['case_id']==case and int(x['input_offset'])==off and x['variant']==name and int(x['repeat'])==rep]
        for x in xs:
            flagged = x['possible_descheduling']=='True'
            ax.scatter(rep+(int(x['batch'])-3)*.047, float(x['ns_per_call'])/1e6,
                       marker='x' if flagged else 'o', s=55 if flagged else 24,
                       color='#c43036' if flagged else color, zorder=3)
        center = next(float(x['median_ns'])/1e6 for x in medians if x['case_id']==case and int(x['input_offset'])==off and x['variant']==name and int(x['repeat'])==rep)
        ax.hlines(center, rep-.22, rep+.22, color='black', lw=1.2)
    ax.set_title(name+'\n'+dims, fontsize=10)
    ax.set_xticks([1,2,3], ['Process1','Process2','Process3'])
    ax.set_xlim(.6,3.4)
    ax.grid(axis='y',alpha=.2)
    ax.spines[['top','right']].set_visible(False)
axes[0].set_ylabel('Milliseconds per public call')
fig.suptitle('Seven raw batches per process: large ranges are not all isolated spikes', fontsize=13)
fig.text(.5,.015,'Black bars: medians. Red cross: the one descheduling flag. Every accepted sample is retained; axes differ between shapes.',ha='center',fontsize=9)
fig.tight_layout(rect=[0,.05,1,.89])
fig.savefig(ROOT/'figures/full_outlier_raw_batches.png',dpi=180)
print('Saved raw-batch diagnostic figure from unchanged ECE data.')
