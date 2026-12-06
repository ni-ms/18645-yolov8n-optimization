"""Plot numerical evidence from the identified native ECE suite."""
from pathlib import Path
import csv,json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
R=(Path(__file__).resolve().parents[1] / '.project')
(R/'report/generated/figures').mkdir(parents=True,exist_ok=True);run=R/(R/'results/latest_target.txt').read_text().strip()
x=json.loads((run/'validation.json').read_text());variants=json.loads((R/'configs/variants.json').read_text());index={d['name']:d for d in variants}
labels=['Plain C++','Fused direct\n30 tiles','Packed\n2 tiles','Panel\n2 traversals','Pressure\n2 controls','Mul/add\n2 controls','OpenCV']
groups={k:[] for k in labels}
for r in x['records']:
 d=index.get(r['variant'])
 if d is None:k=labels[6]
 elif d['kind']=='plain':k=labels[0]
 elif d['kind']=='packed':k=labels[2]
 elif d.get('panel'):k=labels[3]
 elif d.get('pressure_control'):k=labels[4]
 elif not d['fused']:k=labels[5]
 else:k=labels[1]
 groups[k].append(r['max_scaled_error'])
assert all(groups.values())
rows=[{'group':k.replace('\n',' '),'maximum_error_over_tolerance':max(v),'comparisons':len(v)} for k,v in groups.items()]
with (R/'results/processed/correctness_groups.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
plt.rcParams.update({'font.size':9,'font.family':'DejaVu Sans','axes.spines.right':False,'axes.spines.top':False})
fig,ax=plt.subplots(figsize=(9.6,2.65));bars=ax.bar(labels,[max(groups[k]) for k in labels],color='#246b80',width=.58)
ax.axhline(1,color='#8a4a18',ls='--',lw=1,label='Tolerance limit = 1');ax.set_ylim(0,1.12);ax.set_ylabel('Maximum error / tolerance');ax.legend(frameon=False,loc='upper right',fontsize=8)
for b,k in zip(bars,labels):ax.text(b.get_x()+b.get_width()/2,b.get_height()+.025,f'{max(groups[k]):.3f}',ha='center',fontsize=8)
fig.tight_layout(pad=.4);fig.savefig(R/'report/generated/figures/correctness.png',dpi=180);plt.close(fig)
print(rows)
