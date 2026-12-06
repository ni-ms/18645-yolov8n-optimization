"""Build a final, non-pooled result/coverage inventory from verified returns."""
import argparse
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(p.read_text())
def build(last_folder):
    steps=['10_shape_specialization','11_six_channel_layout','12_tile_followup','13_chunk_copy','14_weight_held','15_compact_block','16_tail_vector','17_stream_output','18_orientation','19_reduction_major','20_best_unroll','21_unroll_layout','22_u4_balance']
    studies=[]
    for step in steps:
        folders=sorted((ROOT/'archives/experiments'/step).glob('*summary-export-*/verification.json'))
        for p in folders:
            v=read(p)
            for r in v.get('runs',[]):
                if not r['complete']:continue
                assert v['passed'] and r['all_five_CSVs_byte_identical']
                raw=p.parent/'collected/results/raw'/r['run']
                guards=[]
                for n in ['guard.log','sanitizers.log']:
                    m=re.search(r'PASS: (\d+) candidate-library calls across (\d+) shapes',(raw/'build'/n).read_text());assert m;guards.append(tuple(map(int,m.groups())))
                assert guards[0]==guards[1]
                s=r['summary'];studies.append({'run':r['run'],'verification':str(p.relative_to(ROOT)),'candidate_sha256':s['candidate_sha256'],'variant_count':len(read(raw/'run_config.json')['variants']),'guard_calls_each_build':guards[0][0],'guard_shapes_each_build':guards[0][1],'numerical_checks':s['numerical_checks'],'timing_batches':s['accepted_rows'],'output_checks':s['output_checks'],'short_attempts_retained':s['short_attempts_retained'],'descheduling_flags_retained':s['descheduling_flags_retained']})
    assert len(studies)==13,'All thirteen complete studies required'
    latest=read(last_folder.parent/'matched_synthesis.json');assert latest['run'] in {x['run'] for x in studies}
    inv=(ROOT/'docs/design.md').read_text().split('## Complete optimization inventory',1)[1].split('### Techniques identified in the course slides',1)[0]
    rows=[int(x) for x in re.findall(r'^\| (\d+) \|',inv,re.M)];assert rows==list(range(1,len(rows)+1))
    interrupted=read(ROOT/'archives/experiments/14_weight_held/weight-held-v1-summary-export-20261031T000431Z/partial_integrity_review.json');assert interrupted['passed_integrity'] and interrupted['complete_processes']==0
    totals={key:sum(x[key] for x in studies) for key in ['variant_count','guard_calls_each_build','numerical_checks','timing_batches','output_checks','short_attempts_retained','descheduling_flags_retained']}
    summary=latest|{'local_date':'2026-10-30 America/Los_Angeles','optimization_inventory_rows':len(rows),'completed_native_studies':studies,'engineering_coverage_totals_not_performance_pooling':totals,'separate_counter_profile_batches':240,'separate_counter_profile_verification':'archives/experiments/10_shape_specialization/panel5-specialize-profile-summary-export-20261030T230444Z/verification.json','interrupted_trial':interrupted,'additional_native_failure':read(ROOT/'archives/experiments/17_stream_output/failed_v1_integrity_review.json'),'preparation_metadata_failure_preserved':read(ROOT/'diagnostics/reduction_major_v1/preparation_review.json')['metadata_finalization_failure_retained'],'original_policy_and_official_estimates_unchanged':True,'full35_shape_policy_replay_performed':False,'submission_ready':False}
    prior_path=ROOT/'archives/experiments/21_unroll_layout/twelve_study_summary.json'
    prior=read(prior_path);assert prior['cases'][0]['peak_fraction_range'][0]>latest['cases'][0]['peak_fraction_range'][0]
    summary['best_retained_prior_primary_observation']={'state':'earlier distinct matched run; not pooled or substituted into latest-run table','source_summary':str(prior_path.relative_to(ROOT)),'run':prior['run'],'case':prior['cases'][0],'calculated_gaps':'archives/experiments/21_unroll_layout/calculated_gaps.json','policy_adopted_or_replayed':False}
    for path,value in [(ROOT/'docs/optimization_20261030_summary.json',summary),(last_folder.parent/'final_study_inventory.json',{'studies':studies,'engineering_coverage_totals_not_performance_pooling':totals,'interrupted_trial':interrupted,'additional_native_failure':read(ROOT/'archives/experiments/17_stream_output/failed_v1_integrity_review.json')})]:
        mode='w' if path==ROOT/'docs/optimization_20261030_summary.json' else 'x'
        with path.open(mode) as f:json.dump(value,f,indent=2);f.write('\n')
    gaps={'state':'calculated from final verified medians; no feasibility prediction','starting_gap_record':'archives/experiments/10_shape_specialization/calculated_gaps.json','cases':[]}
    for c in latest['cases']:
        flop=2*c['C']*c['S']*c['O'];ideal=flop/32
        gaps['cases'].append({k:c[k] for k in ['C','S','O']}|{'useful_flops':flop,'ideal_fma_cycles':ideal,'current_worst_aligned_cycle_median':max(c['six_user_cycle_medians']),'current_lowest_peak_fraction':min(c['six_peak_fractions']),'cycles_at_90':ideal/.9,'cycles_at_95':ideal/.95,'required_cycle_reduction_for_90':max(0,1-min(c['six_peak_fractions'])/.9),'required_cycle_reduction_for_95':max(0,1-min(c['six_peak_fractions'])/.95)})
    gaps['primary_recurring_bytes']={'valid_input_copy_bytes':409600,'valid_output_store_bytes':409600,'limits':'Logical bytes do not isolate time; all transfers/fences/cleanup remain timed. Constructor fixed-weight preparation is separately recorded.'}
    with (last_folder.parent/'calculated_gaps.json').open('x') as f:json.dump(gaps,f,indent=2);f.write('\n')
    print(json.dumps({'completed_studies':len(studies),'engineering_counts':totals,'primary90':summary['primary90'],'primary95':summary['primary95'],'all_five_above80':summary['all_five_above80'],'inventory_rows':len(rows)},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('last_folder',type=Path);a=p.parse_args();build(a.last_folder)
