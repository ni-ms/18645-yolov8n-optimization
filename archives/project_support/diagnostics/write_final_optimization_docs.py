"""Write current outcome documents from one independently verified matched run."""
import argparse
import csv
import json
from pathlib import Path
import re
import shutil

ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(p.read_text())
def rng(c):return '–'.join(f'{100*x:.2f}' for x in c['peak_fraction_range'])+'%'
def main(folder):
    folder=folder.resolve()
    receipt=read(folder/'verification.json');assert receipt['passed']
    rr=[r for r in receipt['runs'] if r['complete']];assert len(rr)==1
    run=rr[0];stats=run['summary'];summary=read(ROOT/'docs/optimization_20261030_summary.json')
    assert summary['run']==run['run'] and len(summary['completed_native_studies'])==11
    cases=summary['cases'];primary=cases[0];assert (primary['C'],primary['S'],primary['O'])==(256,400,256)
    gaps=read(folder.parent/'calculated_gaps.json')['cases'][0]
    counts=summary['engineering_coverage_totals_not_performance_pooling']
    state90='observed' if summary['primary90'] else 'unmet'
    state95='observed' if summary['primary95'] else 'unmet'
    state80='observed in this matched study' if summary['all_five_above80'] else 'not met in this matched study'
    before=folder.parent/'documentation_before_final';before.mkdir(exist_ok=True)
    for name in ['status.md','report/findings.md','docs/design.md','archives/README.md','tools/refresh_resources.py','resources/README.md','resources/manifest.json','resources/sources/kernel_sources.zip']:
        p=ROOT/name;dest=before/name;dest.parent.mkdir(parents=True,exist_ok=True)
        if dest.exists():assert dest.read_bytes()==p.read_bytes(),dest
        else:shutil.copy2(p,dest)
    analysis=folder/'analysis'/run['run']/'offline-review'
    with (analysis/'ablations.csv').open() as f:ab=list(csv.DictReader(f))
    changes={}
    for name in ['m6_u1','m6_u4','m6_u8']:
        vals=[1-float(x['cycle_ratio']) for x in ab if x['case_id']==primary['case_id'] and x['variant']==name and x['input_offset']=='0' and x['role']=='grid']
        assert len(vals)==6;changes[name]=[min(vals),max(vals)]
    goals='; '.join([f'primary90% {state90}',f'primary95% {state95}',f'all-five strictly>80% {state80}'])
    table='| C / S / O | Selected descriptive variant | All-six aligned peak range |\n|---|---|---|\n'
    for c in cases:table+=f"| {c['C']} /{c['S']} /{c['O']} | `{c['selected_descriptive_variant']}` | {rng(c)} |\n"
    gaptext=(f"Calculated from the worst primary median:90% permits{gaps['cycles_at_90']:,.1f} cycles and needs another{100*gaps['required_cycle_reduction_for_90']:.3f}% cycle reduction;95% permits{gaps['cycles_at_95']:,.1f} and needs{100*gaps['required_cycle_reduction_for_95']:.3f}%. "
             f"Current worst median is{gaps['current_worst_aligned_cycle_median']:,.1f} cycles. The compute-only32-FLOP/cycle floor is1,638,400 cycles;95% allows only86,231.6 cycles above it. These are necessary arithmetic budgets, not predictions or an impossibility proof.")
    rel=str(folder.relative_to(ROOT));evidence=f'{rel}/verification.json';synthesis=str((folder.parent/'matched_synthesis.json').relative_to(ROOT));gapfile=str((folder.parent/'calculated_gaps.json').relative_to(ROOT));audit=str((folder.parent/'final_preservation.json').relative_to(ROOT))
    out='''\n<a id="best-unroll-followup"></a>\n\n## Ordered unroll in the retained six-channel primary\n\n'''
    out+=f"30 October2026, America/Los_Angeles. **Implemented, native validated, measured and independently verified.** Run `{run['run']}`, candidate SHA256 `{stats['candidate_sha256']}`, controller exit0. U1/U2/U4/U8 retain the same primary M6×16/fullC/panel64/stride80 and252+4 output handling. U2 is an in-library control; exact major/layout/tile/compact/tail controls remain fixed. Every output keeps ascending FP32 FMA order. S100 uses the canonical unforced fullC tail and all recurring copying/conversion remains timed. Original GCC8.5 flags/baselines stay unchanged.\n\n"
    for name,v in changes.items():out+=f"Primary `{name}` cycle reduction versus in-library U2: {100*v[0]:.3f}–{100*v[1]:.3f}% (negative is regression). "
    out+='''These are matched six-median interventions, not isolated instruction-cache or stall attribution. ECE long-loop classes U4=48FMAs/85 instructions/16YMM, U8=96/165/16, no scalar/vector-stack references or memory-FMAs in those classes. Fewer loop-control instructions and a fitting register assignment do not alone establish whole-call performance. Manual-review reminders remain true; no separate human raw-assembly review is claimed.\n\n'''
    out+=f"Both optimized and separate Clang ASan/UBSan guards pass48,848 calls/3,053 shapes EACH. All560 numerical checks/35 captures,4,095 accepted timing batches and1,485 output checks pass. Five independently recomputed CSVs byte-identical. {stats['short_attempts_retained']} short attempts/{stats['descheduling_flags_retained']} descheduling flags retained; minimum CPU/elapsed{stats['minimum_thread_cpu_over_elapsed']:.6f}. [Verification](../{evidence}) accounts for{receipt['native_archive_pair_checks_on_ECE'][0]['raw_nested_pairs_verified_on_ECE']} ECE native/raw pairs,{receipt['returned_files_verified']} returned hashes,{receipt['exact_prepared_source_files']} source/manifest files and four retained assembly/archive members. Full ECE collection SHA256 `{receipt['full_native_collection_sha256']}`; filtered return `{receipt['summary_export_sha256']}`.\n\n"
    out+='''<a id="optimization95-followup-outcome"></a>\n\n## Current90/95% outcome, limits and preserved evidence\n\n'''
    out+=f"**{goals}.** The following table uses ONLY this final run's three-process/two-aligned-backing medians, selecting each variant by its minimum of six. Exact frozen controls retain prior gains wherever better. It is a descriptive per-shape selection, not a new production policy, full35-shape performance selection or100-image replay.\n\n"+table+'\n'
    out+='''S100's exact tail reached80.73–81.82% in Step39, remeasured79.81–81.30% in Step40, then returned above80% in later controls. The below80% cell remains valid evidence; do not pool it away or infer a universal lower bound from the latest table. The full original35-shape alignment matrix remains complete; timing repeatability is a separate claim.\n\n'''
    out+=gaptext+'\n\n'
    out+='''Every primary call still copies409,600 valid input bytes and writes409,600 valid output bytes, with coefficient loads/broadcasts, tile setup/cleanup, loop work and data-delivery stalls. Their individual cycle fractions have not been isolated; logical byte counts cannot be added as independent stall times. New block-major weights improve their same-KC controls but lose to the retained fullC primary; full-operator channel-SIMD conversions are slower despite clean main loops; output streaming includes its fence and does not close the target. A separate early counter diagnostic lowers retired instructions7.010M→6.031M with U4 while cycles slightly rise, so instruction count alone is insufficient.\n\n'''
    if not summary['primary95']:
        out+='''95% feasibility remains unproven. These unsuccessful implementations do not prove impossibility. Explicit staged-load/software-pipeline schedules, more targeted data-delivery profiling and other same-policy layouts remain untested possibilities, with no claimed gain. They require separate source/package/native attempts and the same safety/numerical/full-cost/replicated protocol. No compiler substitution, precision change, reassociation, denominator change, cached output or uncharged conversion was used.\n\n'''
    out+=f"Engineering coverage across{len(summary['completed_native_studies'])} complete studies: {counts['variant_count']} variant entries,{counts['guard_calls_each_build']:,} guard calls in EACH optimized/sanitizer build class,{counts['numerical_checks']:,} captured numerical checks,{counts['timing_batches']:,} accepted batches and{counts['output_checks']:,} output checks. These totals are coverage accounting, not pooled performance statistics. Separate240-batch counter profile,382 accepted partial samples from the interrupted weight-held v1,zero-sample failed store v1,all preparation failures and the retained descheduling flag remain separate evidence.\n\n"
    out+=f"All assembly generation/disassembly/inspection and target execution occurred on ECE; only filtered records and ECE-derived inspection summaries returned. Original src,inputs,frozen kernels/packages/archive bytes/sidecars,official estimates and selected policy remain preserved. Scoped completion/measurement updates preserve all prior fields. Resource source/export hashes are checked separately; primary LaTeX/slides remain unreconciled, submission_ready=false. [Final matched synthesis](../{synthesis}), [calculated gaps](../{gapfile}), [coverage/source summary](../docs/optimization_20261030_summary.json), [preservation/resource audit](../{audit}).\n"
    p=ROOT/'report/findings.md';text=p.read_text();assert '<a id="best-unroll-followup">' not in text;text+=out
    a=text.index('**Current optimization follow-up:**');b=text.index('\n',a)
    text=text[:a]+f"**Current optimization follow-up:** {goals}. Latest primary{rng(primary)}, S100{rng(cases[-1])}; exact better frozen controls retain the other gains in one matched study. Earlier S10079.81–81.30% remains a repeatability limit. All11 complete new studies are independently verified, with every failed/partial attempt retained. [Current outcome and remaining costs](#optimization95-followup-outcome). No new production policy or report submission."+text[b:]
    needle='- [Paired output stores and later S100 control](#stream-output-followup)';text=text.replace(needle,needle+'\n- [Full-operator channel SIMD](#orientation-followup)\n- [Reduction-major weights and valid-only output pitch](#reduction-major-followup)\n- [Retained-kernel ordered unroll](#best-unroll-followup)\n- [Current90/95% outcome and limits](#optimization95-followup-outcome)',1);p.write_text(text)
    p=ROOT/'status.md';text=p.read_text();a=text.index('**Current user priority:**');b=text.index('\n',a)
    text=text[:a]+f"**Current user priority:** {goals}. Latest primary{rng(primary)}; other per-shape ranges are in the [final one-run matched table](report/findings.md#optimization95-followup-outcome). All11 complete studies pass native safety/numerics and independent CSV recomputation; failures/partial samples remain. Earlier S10079.81–81.30% is retained as a repeatability limit. All assembly/target work stayed ECE-only. Original source,inputs,frozen kernels/packages/archives/official estimates and policy preserved. No new policy adoption/100-image replay or submission.95% feasibility remains unproven if unmet; report reconciliation separate."+text[b:]
    mark='### 43. Launched ordered U1/U2/U4/U8 in the retained six-channel primary';text=text.replace(mark,'### 43. Completed and independently verified ordered unroll in the retained primary',1)
    at=text.index('30 October2026, America/Los_Angeles.',text.index('### 43.'))
    completion=f"**30 October completion update:** `{run['run']}` completes, exit0, SHA256 `{stats['candidate_sha256']}`. Each optimized/sanitizer guard48,848 calls/3,053 shapes;560 numerics/35 captures;4,095 batches/1,485 output checks pass. Five independent CSVs byte-identical. {goals}; primary{rng(primary)}, S100{rng(cases[-1])}. [Matched synthesis]({synthesis}) retains exact better controls. {stats['short_attempts_retained']} short attempts/{stats['descheduling_flags_retained']} descheduling flags retained; minimum CPU/elapsed{stats['minimum_thread_cpu_over_elapsed']:.6f}. [Verification]({evidence}) verifies{receipt['native_archive_pair_checks_on_ECE'][0]['raw_nested_pairs_verified_on_ECE']} ECE pairs,{receipt['returned_files_verified']} returned hashes,{receipt['exact_prepared_source_files']} sources and four retained members.95% arithmetic budget/costs and untested possibilities are [written](report/findings.md#optimization95-followup-outcome), without an impossibility claim. All original scientific fields/official estimates/policy preserved. **Next action:** any further kernel work must use new validated/replicated ECE experiments; R1–R3 document reconciliation remains pending.\n\n**Historical launch state:** "
    text=text[:at]+completion+text[at:]
    a=text.index('| E6 |');b=text.index('\n',a);text=text[:a]+f"| E6 | Optimize toward primary90/95% and all five shapes>80% | {goals}. Latest primary{rng(primary)}, S100{rng(cases[-1])};11 complete studies independently verified, failed/partial records preserved. Earlier S100 control below80% remains a repeatability limit.95% unproven if unmet; no policy adoption or impossibility claim. |"+text[b:]
    marker='## What remains — in the order needed to finish the report'
    final=f"### 44. Reconciled verified optimization evidence and refreshed reproducible exports\n\n30 October2026, America/Los_Angeles. **Measured/analyzed/written:**11 completed ECE studies,{counts['timing_batches']:,} accepted batches,{counts['numerical_checks']:,} numerical checks; all failures/partial/profile records distinct. {goals}. Current per-shape choices,exact library identities/calculated gaps and50-row inventory are reconciled in [findings](report/findings.md#optimization95-followup-outcome), [machine-readable summary](docs/optimization_20261030_summary.json), [new continuation handoff](docs/optimization_20261030_followup.txt) and [inventory](docs/design.md#complete-optimization-inventory).\n\n**Report:** Requirements2–5/E6: achieved observations versus necessary arithmetic budgets and untested possibilities. Original full alignment matrix remains complete; newest evidence is not yet incorporated into primary LaTeX/slides.\n\n**Preservation/export verification:** [Final audit]({audit}) checks baseline protected hashes,all frozen source manifests/package/return checksums,unchanged original scientific fields,original handoff,source/export hashes and unchanged primary PDF/slides/supplement/notes/LaTeX export. Resources are refreshed with submission_ready=false. No target execution/assembly work on Mac,policy adoption,rehearsal or submission.\n\n**Next action:** primary kernel targets still marked unmet above require further distinct ECE evidence;95% feasibility is not settled by failed trials. R1–R3 report/slide reconciliation remains separate and pending.\n\n"
    assert '### 44.' not in text;text=text.replace(marker,final+marker,1);p.write_text(text)
    p=ROOT/'docs/design.md';text=p.read_text();a=text.index('Updated30 October2026, America/Los_Angeles. This **50-row inventory**');b=text.index('\n\nThe original [39-variant',a)
    text=text[:a]+f"Updated30 October2026, America/Los_Angeles. This **50-row inventory** covers original techniques and separate ECE experiments through Step43. Each named implementation has its stated native evidence; the interrupted weight-held trial and failed store harness remain explicitly incomplete, with corrected versions measured separately. Native tested does not imply an isolated speedup. {goals}. [Current measured outcome/costs](../report/findings.md#optimization95-followup-outcome) preserves earlier S100 threshold variation and all failures. Original policy unchanged."+text[b:]
    a=text.index('| 29 |');b=text.index('\n',a);text=text[:a]+"| 29 | Explicit ordered reduction-loop unrolling and end peeling | Original U2/U4 with peeled ends; Step43 tests U1/U2/U4/U8 in retained M6 primary, preserving one ascending FMA chain/output. | Native validated/measured; U4/U8 main classes16YMM, no scalar/vector stack or memory-FMAs. Whole-call paired results/limits in [findings](../report/findings.md#best-unroll-followup); source budget/instruction reduction alone is not a speed proof. |"+text[b:]
    text+='\nCurrent one-run primary'+rng(primary)+'; '+goals+'. All new code remains experimental; original policy/official estimates unchanged. [Current outcome](../report/findings.md#optimization95-followup-outcome).\n';p.write_text(text)
    for step in ['17_stream_output','18_orientation','19_reduction_major','20_best_unroll']:
        base=ROOT/'archives/experiments'/step
        matches=[]
        for vp in base.glob('*summary-export-*/verification.json'):
            v=read(vp)
            matches.extend((vp,v,r) for r in v.get('runs',[]) if r['complete'])
        assert len(matches)==1
        vp,v,r=matches[0];s=r['summary']
        txt=f"# {step.removeprefix(step[:3]).replace('_',' ')}\n\n30 October2026, America/Los_Angeles. [Complete verification]({vp.relative_to(base)}), [matched synthesis](matched_synthesis.json), [status](../../../status.md).\n\nRun `{r['run']}` complete/independently verified: {s['numerical_checks']} numerical checks/35 captures,{s['accepted_rows']} timing batches,{s['output_checks']} output checks; five CSVs byte-identical. {s['short_attempts_retained']} short attempts/{s['descheduling_flags_retained']} descheduling flags retained. Per-run target states/controls are in the matched synthesis; no cross-run pooling or policy adoption.\n\nFull native collection/assembly on ECE `{v['full_native_collection_preserved_on_ECE']}` SHA256 `{v['full_native_collection_sha256']}`. Filtered return `{v['summary_export_sha256']}`; {v['returned_files_verified']} returned hashes,{v['exact_prepared_source_files']} source files,{v['native_archive_pair_checks_on_ECE'][0]['raw_nested_pairs_verified_on_ECE']} native/raw pairs plus four retained members verified. All assembly/target work ECE-only. Original inputs/packages/archives/estimates/policy preserved; scoped scientific fields additive.\n\nPreparation logs,draft tar/sidecars and source/hash receipts preserve provenance."
        if step=='17_stream_output':txt+=' Failed v1 has zero timing samples; [failure integrity](failed_v1_integrity_review.json) and full failed export remain frozen.'
        if step=='19_reduction_major':txt+=' Preparation receipt failure preserved in the source package, original driver and separate finalizer. [Ten-study checkpoint](ten_study_summary.json) remains; final global summary also includes the later unroll study.'
        txt+='\n';(base/'README.md').write_text(txt)
    p=ROOT/'archives/README.md';text=p.read_text();a=text.index('- experiments/20_best_unroll/:');b=text.index('\n',a);text=text[:a]+f"- experiments/20_best_unroll/: complete/verified retained M6 U1/U2/U4/U8; final primary{rng(primary)}, all target states/remaining gaps and final preservation/resource audit recorded here."+text[b:];p.write_text(text)
    handoff=f"""Optimization follow-up continuation --30 October2026, America/Los_Angeles

Original docs/optimization_95_handoff.txt remains byte-identical. This new file
records verified follow-up state, without replacing original policy/estimates.

CURRENT ONE-RUN OBSERVATIONS
{goals}.
Run: {run['run']}
Verification: {evidence}
Matched synthesis: {synthesis}
Summary: docs/optimization_20261030_summary.json

"""
    for c in cases:
        identity=c['exact_identity'];handoff+=f"C{c['C']}/S{c['S']}/O{c['O']}: {rng(c)}; {c['selected_descriptive_variant']}; family{identity['family']},variant{identity['variant_id']},SHA256 {identity['sha256']}\n"
        if 'library' in identity:handoff+=' ECE project-relative library: '+identity['library']+'\n'
    handoff+='\nAll ranges contain six process/backing medians from this single matched run.\nDescriptive per-shape choices are not an adopted policy. Preserve earlier exact\nS10079.81–81.30% even where later observations exceed80%; no universal bound.\n\n'
    handoff+=gaptext+'\n\n'
    handoff+='''EVIDENCE / REMAINING COSTS
Every recurring copy,partial output,tail/rearrangement/conversion/fence (where
used) is inside its public call. Fixed weights/storage/constructor setup are
separate, not a one-shot claim. Current primary copies409,600 input bytes and
writes409,600 output bytes; other tile/instruction/data-delivery costs remain.
Individual cycle fractions are unisolated. Fitting registers/fewer instructions
and capacity arithmetic did not predict whole-call speed in several trials.
No failed trial establishes impossibility of90/95%. Same-policy software
pipelines,more targeted data-delivery profiling or other layouts are untested;
no promised gain. Original GCC8.5/flags and matching OpenCV baseline preserved.
No compiler substitution,fast-math,reassociation,lower precision,cached output,
reduced work,denominator change or free recurring conversion.

VALIDATION / PRESERVATION
'''
    handoff+=f"11 complete studies,{counts['timing_batches']:,} accepted batches,{counts['numerical_checks']:,} numerical checks,{counts['guard_calls_each_build']:,} guard calls in each optimized/sanitizer build class. Coverage totals are not pooled performance statistics. Separate240 profile batches,382 interrupted partial samples,zero-sample store failure and all preparation failures remain.\n"
    handoff+=f"Final preservation/resource audit: {audit}\n"
    handoff+='''All assembly generation,disassembly,inspection and target execution only ECE.
Only filtered raw timing/correctness data and ECE-derived summaries returned;
raw assembly/full native archives remain ECE,all members accounted by hash.
Mac source/model/fake-backend/syntax-only preparation is not native evidence.
No raw assembly inspected or native target library loaded on Mac. All frozen
sources/manifests/packages/archive bytes/sidecars,inputs,official estimates and
original policy preserved. Previous scientific fields unchanged; new fields
scoped/additive. PDF/slides/supplement/notes/LaTeX exports unchanged; resources
hashes refreshed but submission_ready=false,R1–R3 reconciliation still pending.

NEXT EXPERIMENT RULES
Use a NEW working folder/package/attempt; do not edit frozen experiments.
One native study/profile at a time,observe locks; never delete another lock.
Verify exact source/library/input/compiler identities. Native optimized guards,
separate Clang ASan/UBSan and35-capture numerical checks (bias/no-bias,changed
input,FP64 and bitwise original) BEFORE timing. Three processes,two aligned
backings plus separate input+16,seven rotated/reversed rounds,anchors,75ms
calibration,>=50ms accepted batches; retain every slow/short/failing/partial
record. Compare exact current frozen controls,original/OpenCV; do not filter
samples/relaunch to reach a target. Source W preparation only amortized if
recorded; recurring input/output work always charged. Keep ordered FMA.
Collect all attempts on ECE,verify native/raw equality,return only filtered
summaries/checksums; independently reproduce five CSVs without loading kernels.
Update numbered status/E6,findings,inventory,scoped scientific metadata and
resources/readiness hashes. Adoption still requires locked full35-shape/full-
cost validation and a new100-image isolated-layer replay; detector integration
separate. No adoption,rehearsal or submission has occurred.
'''
    (ROOT/'docs/optimization_20261030_followup.txt').write_text(handoff)
    print(json.dumps({'written':True,'primary_range':rng(primary),'primary90':summary['primary90'],'primary95':summary['primary95'],'all_five_above80':summary['all_five_above80'],'primary_paired_unroll_cycle_reductions':changes},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);a=p.parse_args();main(a.folder)
