"""Reconcile completed, independently verified U4 layout evidence into working docs."""
import argparse,csv,json,re,shutil
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def load(p):return json.loads(p.read_text())
def rng(c):return '–'.join(f'{100*x:.2f}' for x in c['peak_fraction_range'])+'%'
def replace_line(text,start,line):
 a=text.index(start);b=text.index('\n',a);return text[:a]+line+text[b:]
def main(folder):
 folder=folder.resolve();v=load(folder/'verification.json');assert v['passed'];runs=[r for r in v['runs'] if r['complete']];assert len(runs)==1
 run=runs[0];st=run['summary'];base=folder.parent;summary=load(R/'docs/optimization_20261030_summary.json');assert summary['run']==run['run'] and len(summary['completed_native_studies'])==12
 cases=summary['cases'];primary=cases[0];gap=load(base/'calculated_gaps.json')['cases'][0];counts=summary['engineering_coverage_totals_not_performance_pooling']
 cfg=load(folder/'collected/results/raw'/run['run']/'run_config.json')
 with (folder/'analysis'/run['run']/'offline-review/ablations.csv').open() as f:ab=list(csv.DictReader(f))
 paired={}
 for name in ['u4_p32_s48','u4_p64_s64','u4_p64_s96']:
  changes=[1-float(x['cycle_ratio']) for x in ab if x['case_id']==primary['case_id'] and x['variant']==name and x['input_offset']=='0' and x['role']=='grid'];assert len(changes)==6;paired[name]=[min(changes),max(changes)]
 before=base/'documentation_before_final';assert not before.exists();before.mkdir()
 for n in ['status.md','report/findings.md','docs/design.md','docs/optimization_20261030_followup.txt','archives/README.md','tools/refresh_resources.py','resources/README.md','resources/manifest.json','resources/sources/kernel_sources.zip']:
  dest=before/n;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(R/n,dest)
 rel=lambda p:str(p.relative_to(R))
 verify=rel(folder/'verification.json');syn=rel(base/'matched_synthesis.json');gaps=rel(base/'calculated_gaps.json');audit=rel(base/'final_preservation.json')
 state90='achieved in all six aligned medians' if summary['primary90'] else 'unmet'
 state95='achieved in all six aligned medians' if summary['primary95'] else 'unmet'
 state80='achieved in this matched study' if summary['all_five_above80'] else 'unmet in this matched study'
 goals=f'primary ≥90% {state90}; primary ≥95% {state95}; all five strictly >80% {state80}'
 table='| C / S / O | Selected descriptive variant | Six aligned median peak range |\n|---|---|---|\n'
 for c in cases:table+=f"| {c['C']} / {c['S']} / {c['O']} | `{c['selected_descriptive_variant']}` | {rng(c)} |\n"
 budget=(f"Calculated from the worst primary median ({gap['current_worst_aligned_cycle_median']:,.1f} cycles): the 90% budget is {gap['cycles_at_90']:,.1f} cycles and requires another {100*gap['required_cycle_reduction_for_90']:.3f}% cycle reduction; the 95% budget is {gap['cycles_at_95']:,.1f} cycles and requires {100*gap['required_cycle_reduction_for_95']:.3f}%. The compute-only 32-FLOP/cycle floor is 1,638,400 cycles, leaving just 86,231.6 cycles above that floor at 95%. These are necessary arithmetic budgets, not predictions or an impossibility proof.")
 body='''<a id="unroll-layout-followup"></a>\n\n## Ordered U4 panel and scratch-stride interaction\n\n'''
 body+=f"30 October 2026, America/Los_Angeles. **Implemented, native validated, measured and independently verified.** Run `{run['run']}`, candidate SHA256 `{st['candidate_sha256']}`, controller exit 0. Only the primary panel/stride changes: (64,80), (32,48), (64,64), (64,96). All retain M6×16, U4, fullC/KC256, ascending FMA order and 252+4 output handling. The in-library (64,80) control and exact frozen U4/layout/tile/compact/tail controls are predeclared. Other measured shapes retain their fixed algorithms. The shared scratch allocation supports stride 96; logical placement/context equality across libraries is not claimed.\n\n"
 for name,val in paired.items():body+=f"`{name}` primary cycle reduction versus in-library `u4_p64_s80`: {100*val[0]:.3f}–{100*val[1]:.3f}% (negative is regression). "
 body+='The frozen preparation-only bottleneck_model.json inherited the previous [1,2,4,8] list; the actual primary uses U4 in all four variants. This is [corrected outside the frozen package](../archives/experiments/21_unroll_layout/preparation_metadata_correction.json), along with a four-other-shapes wording typo. Config/source hashes and native checks establish what executed; no frozen source was edited. '
 body+='These six matched interventions establish whole-call effects, without isolating a physical cache/TLB mechanism. Valid input copying, output and cleanup remain inside every public call; fixed weight preparation and maximum-stride workspace are recorded separately. No output caching or free conversion is used.\n\n'
 body+=f"Both optimized and separate Clang ASan/UBSan guards pass 48,848 calls across 3,053 shapes EACH. All 560 numerical checks across 35 captures pass before timing, including bias/no-bias, changed input, FP64 comparison and bitwise original comparison. The three-process/two-aligned-backing protocol retains the separate input+16 reference, seven rotated/reversed rounds and original anchors. All {st['accepted_rows']:,} accepted batches and {st['output_checks']:,} output checks pass. Five independently recomputed CSVs are byte-identical. Retained: {st['short_attempts_retained']} short attempts, {st['descheduling_flags_retained']} descheduling flags; minimum CPU/elapsed {st['minimum_thread_cpu_over_elapsed']:.6f}. [Verification](../{verify}) verifies {v['returned_files_verified']} returned hashes, {v['exact_prepared_source_files']} source/manifest files and {v['native_archive_pair_checks_on_ECE'][0]['raw_nested_pairs_verified_on_ECE']} ECE native/raw pairs, plus four members retained on ECE. Full native collection SHA256 `{v['full_native_collection_sha256']}`; filtered export `{v['summary_export_sha256']}`. Assembly generation/disassembly/inspection and target execution stayed on ECE; manual-review reminders remain unchanged.\n\n"
 body+='''<a id="optimization95-followup-outcome"></a>\n\n## Current 90/95% outcome and remaining costs\n\n'''
 body+=f"**{goals}.** Primary reaches **{rng(primary)}** in the final matched run. Select each descriptive per-shape choice by its minimum of six aligned process/backing medians from this run alone. Exact frozen controls retain earlier gains where better. This is an experimental selection; original production policy and official estimates remain unchanged.\n\n"+table+'\n'
 body+='S100 reached 80.73–81.82% in Step 39, remeasured 79.81–81.30% in Step 40, then returned above 80% in subsequent controls. The earlier below-80% cell remains evidence of a repeatability limit and is not pooled away. The full original 35-shape alignment matrix remains complete; universal timing-repeatability claims require separate evidence.\n\n'
 body+=budget+'\n\n'
 body+='Every primary call still copies 409,600 valid input bytes and writes 409,600 valid output bytes. Coefficient loads/broadcasts, tile setup and cleanup, loop work and data-delivery stalls also remain. Individual cycle fractions are unisolated: logical bytes cannot be added as separate stall times. Reduction-major weights improve same-KC controls but lose to the retained fullC primary; full-operator channel SIMD is slower with all rearrangement costs charged; fenced output streaming does not close the target. U4 improves the retained U2 primary by 0.42–0.64% in Step 43, while U8 regresses. A separate early counter diagnostic lowers retired instructions 7.010M→6.031M while cycles slightly rise, so fewer instructions and a fitting register count do not alone prove faster execution.\n\n'
 body+='95% feasibility remains unproven. Unsuccessful implementations do not prove impossibility. Explicit staged-load/software-pipeline schedules, targeted data-delivery profiling and other layouts under the same compiler policy remain untested possibilities, without predicted gains. No compiler substitution, reassociation, precision change, denominator change, cached output or uncharged recurring conversion was used. Further trials require separate frozen sources and the same native safety/numerical/replicated protocol.\n\n'
 body+=f"Across 12 complete studies: {counts['variant_count']} variant entries, {counts['guard_calls_each_build']:,} guard calls in EACH optimized/sanitizer build class, {counts['numerical_checks']:,} captured numerical checks, {counts['timing_batches']:,} accepted timing batches and {counts['output_checks']:,} output checks. These are engineering coverage totals, not pooled performance statistics. The separate 240-batch counter profile, 382 accepted samples from interrupted weight-held v1, zero-sample failed store v1, all preparation failures and the retained descheduling flag remain separate records.\n\n"
 body+=f"[Final matched synthesis](../{syn}), [calculated gaps](../{gaps}), [12-study inventory](../docs/optimization_20261030_summary.json), [preservation/resource audit](../{audit}). The [eleven-study checkpoint](../archives/experiments/20_best_unroll/eleven_study_summary.json) remains separate. All frozen source/package/input/archive bytes and sidecars, original handoff, official estimates and prior scientific fields are preserved. No full-35-shape performance-policy selection, new 100-image replay, policy adoption, report reconciliation or submission is claimed; resources remain submission_ready=false.\n"
 p=R/'report/findings.md';s=p.read_text();a=s.index('<a id="optimization95-followup-outcome"></a>');s=s[:a]+body
 s=replace_line(s,'**Current optimization follow-up:**',f'**Current optimization follow-up:** {goals}. Primary {rng(primary)}, S100 {rng(cases[-1])}; exact better controls retain the remaining gains in one matched run. All 12 complete studies independently verified; every failed/partial attempt retained. [Current outcome and remaining costs](#optimization95-followup-outcome). Earlier S100 79.81–81.30% remains a repeatability limit. Original policy/official estimates unchanged.')
 s=s.replace('- [Current90/95% outcome and limits](#optimization95-followup-outcome)','- [Ordered U4 panel/stride interaction](#unroll-layout-followup)\n- [Current 90/95% outcome and limits](#optimization95-followup-outcome)');p.write_text(s)
 p=R/'status.md';s=p.read_text();s=replace_line(s,'**Current user priority:**',f'**Current user priority:** {goals}. Primary {rng(primary)}; all per-shape choices in the [final one-run matched table](report/findings.md#optimization95-followup-outcome). All 12 complete studies pass native safety/numerics and independent CSV recomputation; failures/partial samples remain. Earlier S100 79.81–81.30% remains a repeatability limit. All assembly and target work stayed on ECE. Frozen sources, inputs, packages, archives, official estimates and original policy preserved. No policy adoption, 100-image replay or submission; 95% feasibility remains unproven.')
 s=s.replace('### 45. Launched the focused ordered-U4 panel/stride interaction','### 45. Completed and independently verified the ordered-U4 panel/stride interaction',1)
 a=s.index('30 October 2026, America/Los_Angeles.',s.index('### 45.'))
 completion=f"**30 October completion update:** `{run['run']}` completes, exit 0; candidate SHA256 `{st['candidate_sha256']}`. Each optimized/sanitizer guard: 48,848 calls/3,053 shapes; all 560 numerical checks/35 captures pass before timing; {st['accepted_rows']:,} batches/{st['output_checks']:,} output checks pass. Five independently recomputed CSVs byte-identical. {goals}; primary {rng(primary)}, S100 {rng(cases[-1])}. [Matched synthesis]({syn}) retains exact better frozen controls; [verification]({verify}) accounts for all returned/native pairs. Retained {st['short_attempts_retained']} short attempts/{st['descheduling_flags_retained']} flags; minimum CPU/elapsed {st['minimum_thread_cpu_over_elapsed']:.6f}. [Paired layout results](report/findings.md#unroll-layout-followup) distinguish changes from calculated budgets and untested possibilities. **Next action:** further target improvements need separate ECE experiments; reconcile exports/audit, leaving R1–R3 primary document work pending.\n\n**Historical launch state:** "
 s=s[:a]+completion+s[a:]
 s=replace_line(s,'| E6 |',f'| E6 | Optimize toward primary 90/95% and all five shapes >80% | {goals}. Latest primary {rng(primary)}, S100 {rng(cases[-1])}; 12 studies independently verified, all failed/partial records retained. Earlier S100 below-80% control remains a repeatability limit. 95% feasibility unproven; original policy unchanged. |')
 text=f"### 46. Reconciled verified optimization results and refreshed reproducible exports\n\n30 October 2026, America/Los_Angeles. **Measured/analyzed/written:** 12 complete ECE studies; {counts['timing_batches']:,} accepted timing batches, {counts['numerical_checks']:,} captured numerical checks. All failed, partial and profile records remain distinct. {goals}. [Findings](report/findings.md#optimization95-followup-outcome), [50-row inventory](docs/design.md#complete-optimization-inventory), [exact identities/coverage](docs/optimization_20261030_summary.json) and [new continuation handoff](docs/optimization_20261030_followup.txt) reconcile current observations, calculated remaining cycle budgets and untested possibilities. {budget}\n\n**Report:** Requirements 2–5/E6. Original full alignment matrix complete. Primary LaTeX/slides remain unreconciled; no new policy selection/adoption, replay, rehearsal or submission.\n\n**Preservation/export verification:** [Final audit]({audit}) verifies protected baseline hashes, frozen manifests, source packages and sidecars, all filtered returns, original handoff, prior scientific fields and resource source/export hashes. Existing primary reports, slides, notes, supplement and LaTeX exports remain unchanged. Resources refreshed with submission_ready=false. All target execution and assembly work ECE-only.\n\n**Next action:** any unmet performance target requires new validated/replicated ECE evidence. 95% is not established or disproved by these trials. R1–R3 report/slide reconciliation remains pending.\n\n"
 assert '### 46.' not in s;s=s.replace('## What remains — in the order needed to finish the report',text+'## What remains — in the order needed to finish the report',1);p.write_text(s)
 p=R/'docs/design.md';s=p.read_text();a=s.index('Updated30 October2026, America/Los_Angeles. This **50-row inventory**');b=s.index('\n\nThe original [39-variant',a)
 s=s[:a]+f'Updated 30 October 2026, America/Los_Angeles. This **50-row inventory** covers original techniques and separate ECE experiments through Step 45. All 12 complete follow-ups have verified native evidence; interrupted weight-held v1 and failed store v1 remain explicitly incomplete with separate corrected studies. Native tested does not imply an isolated speedup. {goals}. [Current measured outcome/costs](../report/findings.md#optimization95-followup-outcome) preserves earlier S100 threshold variation and failures. Original policy unchanged.'+s[b:]
 a=s.index('| 33 |');b=s.index('\n',a);s=s[:a]+'| 33 | Padded input-panel leading dimension | Compare 64/80-float strides for 64-position panels; v3 tests stride 48 for 32-position panels. Step 45 retests U4 with (panel,stride)=(64,80),(32,48),(64,64),(64,96), valid-only input copying and recorded maximum scratch. | Native validated/measured; [paired U4 layout results](../report/findings.md#unroll-layout-followup) use exact frozen controls. Original focused variants 11/1 isolate stride 64→80; unique physical cache/TLB attribution remains unresolved. |'+s[b:]
 s=re.sub(r'\nCurrent one-run primary.*?\n',f'\nCurrent one-run primary {rng(primary)}; {goals}. All new code remains experimental; original policy and estimates unchanged. [Current outcome](../report/findings.md#optimization95-followup-outcome).\n',s);p.write_text(s)
 p=R/'archives/README.md';s=p.read_text();s=replace_line(s,'- experiments/21_unroll_layout/:',f'- experiments/21_unroll_layout/: completed, independently verified ordered-U4 panel/stride study; primary {rng(primary)}, exact frozen current controls, all samples/failures and final preservation/resource audit.')
 s=s.replace('final primary89.15–89.48%','eleven-study primary 89.15–89.48%');p.write_text(s)
 (base/'README.md').write_text(f'''# Ordered U4 panel/stride interaction

30 October 2026, America/Los_Angeles. **Complete and independently verified.** Run `{run['run']}`; candidate SHA256 `{st['candidate_sha256']}`. [Verification]({folder.name}/verification.json), [matched synthesis](matched_synthesis.json), [calculated gaps](calculated_gaps.json), [final audit](final_preservation.json), [status](../../../status.md).

{goals}. Primary {rng(primary)}. Each optimized/sanitizer guard passes 48,848 calls/3,053 shapes; 560 numerical checks/35 captures precede {st['accepted_rows']:,} accepted timing batches/{st['output_checks']:,} output checks. Five CSVs independently byte-identical. Retained {st['short_attempts_retained']} short attempts/{st['descheduling_flags_retained']} flags. No pooling or policy adoption.

The original draft's operation-name mismatch and its snapshot/log are preserved. Corrected tests initially lacked local NumPy; bundled Python passes 23 with one explicit ECE-generation deferral, all 24 pass on ECE. ECE-only generation/syntax/freeze yields [source receipt](ECE_source_package_receipt.json). All draft tar snapshots/sidecars remain. No target library was loaded on the Mac.

Full collection remains on ECE `{v['full_native_collection_preserved_on_ECE']}`, SHA256 `{v['full_native_collection_sha256']}`. Filtered return SHA256 `{v['summary_export_sha256']}`; {v['returned_files_verified']} hashes, {v['exact_prepared_source_files']} source files, {v['native_archive_pair_checks_on_ECE'][0]['raw_nested_pairs_verified_on_ECE']} native/raw pairs plus four retained members verified. All assembly generation/disassembly/inspection and target execution ECE-only. Previous fields/official estimates/original policy remain unchanged.
''')
 handoff=f'''Optimization follow-up continuation — 30 October 2026, America/Los_Angeles

Original docs/optimization_95_handoff.txt remains byte-identical.
Current verified run: {run['run']}
{goals}.
Verification: {verify}
Matched synthesis: {syn}
12-study summary: docs/optimization_20261030_summary.json
Calculated budgets: {gaps}
Preservation/resource audit: {audit}

'''
 for c in cases:
  ident=c['exact_identity'];handoff+=f"C{c['C']}/S{c['S']}/O{c['O']}: {rng(c)}, {c['selected_descriptive_variant']}; family {ident['family']}, variant {ident['variant_id']}, SHA256 {ident['sha256']}\n ECE project-relative library: {ident['library']}\n"
 handoff+='\nRanges are six process/backing medians from this one run; no pooling.\nDescriptive per-shape choices are not an adopted production policy. Preserve\nthe earlier S100 79.81–81.30% control as repeatability evidence. Original full\n35-shape alignment matrix remains complete; universal repeatability is separate.\n\n'+budget+'\n\n'
 handoff+='''Every recurring copy, partial output, tail/rearrangement/conversion and fence
(where used) is inside its public call. Fixed-weight setup/storage is separately
recorded; no one-shot claim. Primary copies 409,600 valid input bytes and writes
409,600 valid output bytes per call. Remaining loads/broadcasts, tile setup and
cleanup, loop work and data-delivery costs are not individually isolated.
No failed implementation proves impossibility. Explicit staged-load/software
pipelines, targeted data-delivery profiling and other layouts under the original
compiler policy remain untested possibilities with no promised gain. No compiler
substitution, reassociation, precision/denominator change, cached output or free
recurring conversion was used.

'''
 handoff+=f"12 complete studies: {counts['variant_count']} variant entries, {counts['guard_calls_each_build']:,} guard calls in each optimized/sanitizer build class, {counts['numerical_checks']:,} numerical checks, {counts['timing_batches']:,} accepted batches and {counts['output_checks']:,} output checks. These coverage totals are not pooled performance. Separate 240 profile batches, 382 interrupted samples, zero-sample store failure and all preparation failures remain.\n\n"
 handoff+='''All assembly generation, disassembly, inspection and target execution occurred
only on ECE. Only filtered records and ECE-derived counts returned. Full native
archives and raw assembly stay on ECE, with all members accounted by hash.
Manual-review reminders remain true; no separate human raw-assembly review is
claimed. Frozen sources, packages, inputs, archive bytes/sidecars, original
handoff, prior scientific fields, official estimates and policy preserved.
Primary report/slides/supplement/notes/LaTeX exports remain unchanged. Resources
hashes refreshed, submission_ready=false; R1–R3 reconciliation still pending.

Further experiments: NEW source folder/package/attempt; no frozen-source edits.
One native study/profile at a time; respect locks. Verify source/library/input/
compiler identities. Optimized guards, separate Clang ASan/UBSan and 35-capture
numerics (bias/no-bias, changed input, FP64 and bitwise original) BEFORE
timing. Same three processes, two aligned backings plus separate input+16,
seven rotated/reversed rounds, original anchors, 75ms calibration and >=50ms
accepted batches. Retain all slow/short/failing/partial samples; no filtering or
result-dependent relaunch. Charge all recurring work, preserve ordered FMA and
GCC8.5/original flags/source-matched OpenCV baseline. Compare exact current
frozen controls. Collect/verify native/raw pairs on ECE; export only filtered
summaries, independently reproduce five CSVs without loading target code.
Update numbered status/E6, findings, inventory, additive scientific metadata and
resource/source hashes. Adoption still needs locked full-35-shape performance
validation and a new 100-image isolated-layer replay; detector integration is
separate. No adoption, replay, rehearsal or submission occurred here.
'''
 (R/'docs/optimization_20261030_followup.txt').write_text(handoff)
 print(json.dumps({'written':True,'goals':goals,'primary_range':rng(primary),'paired_layout_cycle_reductions':paired},indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);a=p.parse_args();main(a.folder)
