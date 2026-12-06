"""Pure CSV comparison of one verified primary pair; no target imports."""
from pathlib import Path
import argparse,csv,json
p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);p.add_argument('control');p.add_argument('candidate');p.add_argument('output',type=Path);a=p.parse_args()
v=json.loads((a.folder/'verification.json').read_text());assert v['passed'] and len(v['runs'])==1 and v['runs'][0]['all_five_CSVs_byte_identical'];run=v['runs'][0]['run'];rows=list(csv.DictReader((a.folder/'analysis'/run/'offline-review/condition_medians.csv').open()));g={}
for x in rows:
 if x['role']=='grid' and x['input_offset']=='0':g.setdefault(x['variant'],[]).append(x)
assert len({x['case_id'] for x in rows})==1
lookup=lambda n:{(x['repeat'],x['input_slot']):float(x['median_user_cycles']) for x in g[n]}
control=lookup(a.control);candidate=lookup(a.candidate);assert len(control)==len(candidate)==6 and control.keys()==candidate.keys();reductions=[1-candidate[k]/control[k] for k in control]
d={'run':run,'scope':'primary-only, no all-five/adoption claim','control':a.control,'candidate':a.candidate,'six_paired_cycle_reductions':reductions,'paired_cycle_reduction_range':[min(reductions),max(reductions)],'all_six_candidate_improves':min(reductions)>0,'variant_peak_ranges':{n:[min(float(x['peak_fraction']) for x in rr),max(float(x['peak_fraction']) for x in rr)] for n,rr in g.items()},'verification':str(a.folder/'verification.json')}
with a.output.open('x') as f:json.dump(d,f,indent=2);f.write('\n')
print(json.dumps(d,indent=2))
