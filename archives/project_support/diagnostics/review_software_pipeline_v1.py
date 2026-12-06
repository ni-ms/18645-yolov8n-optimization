"""Verify assembly-free ECE returns and recompute without native imports."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys
from review_pipeline_return_v1 import extract_checked

ROOT=Path(__file__).resolve().parents[1]

def read(path):return json.loads(path.read_text())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def save(path,value):
    with path.open('x') as f:json.dump(value,f,indent=2);f.write('\n')
def rows(path):
    with path.open() as f:return list(csv.DictReader(f))

def main(folder, prepared):
    package,out,inventory=extract_checked(folder,True)
    manifest=read(prepared/'manifest.json')['files']
    sys.path.insert(0,str(prepared))
    import analyze
    runs=[];best_by_run={}
    raw=out/'results/raw'
    prefix=read(prepared/'config.json')['diagnostic'].replace('_','-')+'-run-*'
    for run in sorted(raw.glob(prefix)):
        assert all(sha(prepared/n)==h==sha(run/'diagnostic_sources'/n) for n,h in manifest.items())
        assert (prepared/'manifest.json').read_bytes()==(run/'diagnostic_sources/manifest.json').read_bytes()
        launches=[p for p in (out/'results').glob(read(prepared/'config.json')['diagnostic'].replace('_','-')+'-launch-log.*') if p.is_file() and not p.name.endswith(('.pid','.exit')) and run.name in p.read_text()]
        assert len(launches)==1,'Expected one matching launch log'
        exit_path=Path(str(launches[0])+'.exit');assert exit_path.is_file()
        if not (run/'complete.json').exists():
            assert (run/'failure.json').is_file()
            runs.append(dict(run=run.name,complete=False,failure=read(run/'failure.json'),launch_exit=exit_path.read_text().strip()))
            continue
        assert exit_path.read_text().strip()=='0'
        dest=folder/'analysis'/run.name/'offline-review'
        summary=analyze.analyze(run,dest,final=True)
        names=['condition_medians.csv','paired_comparisons.csv','ablations.csv','peak_goals.csv','setup_costs.csv']
        assert all((run/'analysis'/n).read_bytes()==(dest/n).read_bytes() for n in names)
        old=read(run/'analysis/summary.json')
        assert {k:v for k,v in summary.items() if k!='final_controller_checks_verified'}=={k:v for k,v in old.items() if k!='final_controller_checks_verified'}
        goals=rows(dest/'peak_goals.csv');pairs=rows(dest/'paired_comparisons.csv');medians=rows(dest/'condition_medians.csv')
        best=[]
        for case in read(run/'run_config.json')['cases']:
            goal=max((g for g in goals if g['case_id']==case['case_id']),key=lambda g:float(g['minimum_of_six_aligned_process_medians']))
            selected=[x for x in pairs if x['case_id']==case['case_id'] and x['variant']==goal['variant'] and x['input_offset']=='0' and x['role']=='grid']
            assert len(selected)==6
            item={k:case[k] for k in ['case_id','C','S','O','order_variant_id']}|goal
            for ref in [field.removeprefix('cycle_ratio_to_') for field in selected[0] if field.startswith('cycle_ratio_to_')]:
                values=[1-float(x['cycle_ratio_to_'+ref]) for x in selected]
                item['cycle_reduction_vs_'+ref]=[min(values),max(values)]
            reference='frozen_order_best' if 'frozen_order_best' in case['operations'] else 'frozen_layout_best'
            control=[float(x['peak_fraction']) for x in medians if x['case_id']==case['case_id'] and x['variant']==reference and x['input_offset']=='0' and x['role']=='grid']
            assert len(control)==6;item['matched_control_variant']=reference;item['matched_control_peak_range']=[min(control),max(control)]
            best.append(item)
        save(dest.parent/'best_cases.json',best);best_by_run[run.name]=best
        runs.append(dict(run=run.name,complete=True,launch_exit=0,summary=summary,all_five_CSVs_byte_identical=True,best_cases=best))
    assert runs
    checked={x['run'] for x in inventory['native_attempt_checks']}
    assert checked=={x['run'] for x in runs},'Unaccounted native attempt'
    receipt=dict(passed=True,summary_export_sha256=sha(package),full_native_collection_preserved_on_ECE=inventory['source_collection'],full_native_collection_sha256=inventory['source_collection_sha256'],returned_files_verified=len(inventory['returned_files_sha256']),retained_files_on_ECE=inventory['retained_on_ECE_sha256'],native_archive_pair_checks_on_ECE=inventory['native_attempt_checks'],exact_prepared_source_files=len(manifest)+1,runs=runs,raw_assembly_inspected_on_Mac=False,target_library_loaded_on_Mac=False)
    save(folder/'verification.json',receipt)
    print(json.dumps(dict(passed=True,runs=runs),indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);p.add_argument('--prepared',type=Path,default=ROOT/'diagnostics/panel5_specialize_v1');a=p.parse_args();main(a.folder,a.prepared)
