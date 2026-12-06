"""Summarize one independently verified run; never import native code.

Select a descriptive per-shape maximum of the minimum of six aligned medians.
Keep exact remeasured controls in the candidate pool; never pool earlier runs.
This is a descriptive comparison, not an adopted or replayed policy.
"""
import argparse
import csv
import json
from pathlib import Path

def summarize(folder):
    receipt=json.loads((folder/'verification.json').read_text())
    assert receipt['passed'] and not receipt['target_library_loaded_on_Mac']
    runs=[r for r in receipt['runs'] if r['complete']];assert len(runs)==1
    r=runs[0];assert r['all_five_CSVs_byte_identical'] and r['summary']['processes']==3
    cfg=json.loads((folder/'collected/results/raw'/r['run']/'run_config.json').read_text())
    with (folder/'analysis'/r['run']/'offline-review/condition_medians.csv').open() as f:rows=list(csv.DictReader(f))
    results=[]
    for case in cfg['cases']:
        groups={}
        for row in rows:
            if row['case_id']==case['case_id'] and row['role']=='grid' and row['input_offset']=='0' and row['variant'] not in ['original_panel64','opencv_4.12']:
                groups.setdefault(row['variant'],[]).append(row)
        assert all(len(v)==6 and len({(int(x['repeat']),int(x['input_slot'])) for x in v})==6 for v in groups.values())
        names=sorted(groups,key=lambda n:min(float(x['peak_fraction']) for x in groups[n]),reverse=True)
        name=names[0];selected=sorted(groups[name],key=lambda x:(int(x['repeat']),int(x['input_slot'])))
        peaks=[float(x['peak_fraction']) for x in selected];cycles=[float(x['median_user_cycles']) for x in selected]
        flop=2*case['C']*case['S']*case['O'];assert all(abs(flop/y/32-x)<1e-12 for x,y in zip(peaks,cycles))
        if name.startswith('frozen_'):
            family=cfg.get('frozen_operation_families',{}).get(name,name.removeprefix('frozen_').removesuffix('_best'));ident=cfg['frozen_'+family]
            identity={'family':family,'library':ident['library'],'sha256':ident['sha256'],'variant_id':case[family+'_variant_id']}
        else:
            identity={'family':cfg['diagnostic'],'library':'results/raw/'+r['run']+'/build/libpanel5_candidate.so','sha256':r['summary']['candidate_sha256'],'variant_id':next(v['id'] for v in cfg['variants'] if v['name']==name)}
        ratios={}
        for ref,values in groups.items():
            if not ref.startswith('frozen_'):continue
            lookup={(int(x['repeat']),int(x['input_slot'])):float(x['median_user_cycles']) for x in values}
            changes=[1-float(x['median_user_cycles'])/lookup[int(x['repeat']),int(x['input_slot'])] for x in selected]
            ratios[ref]=[min(changes),max(changes)]
        results.append({k:case[k] for k in ['case_id','C','S','O']}|{'selected_descriptive_variant':name,'exact_identity':identity,'six_peak_fractions':peaks,'six_user_cycle_medians':cycles,'peak_fraction_range':[min(peaks),max(peaks)],'all_six_above80':min(peaks)>.8,'all_six_at_least90':min(peaks)>=.9,'all_six_at_least95':min(peaks)>=.95,'calculated_additional_cycle_reduction_from_worst_median':{str(goal):max(0,1-min(peaks)/goal) for goal in [.8,.9,.95]},'cycle_reduction_vs_exact_matched_controls':ratios,'ranked_variants_by_minimum':names})
    return {'state':'descriptive_synthesis_of_one_independently_verified_run','run':r['run'],'verification':str(folder/'verification.json'),'policy_adopted_or_replayed':False,'no_cross_run_pooling':True,'cases':results,'measured_case_count':len(results),'primary90':results[0]['all_six_at_least90'],'primary95':results[0]['all_six_at_least95'],'all_measured_cases_above80':all(x['all_six_above80'] for x in results),'all_five_above80':all(x['all_six_above80'] for x in results) if len(results)==5 else None}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);p.add_argument('output',type=Path);a=p.parse_args();d=summarize(a.folder)
    with a.output.open('x') as f:json.dump(d,f,indent=2);f.write('\n')
    print(json.dumps({'run':d['run'],'primary90':d['primary90'],'primary95':d['primary95'],'all_five_above80':d['all_five_above80'],'cases':[{k:x[k] for k in ['C','S','O','selected_descriptive_variant','peak_fraction_range']} for x in d['cases']]},indent=2))
