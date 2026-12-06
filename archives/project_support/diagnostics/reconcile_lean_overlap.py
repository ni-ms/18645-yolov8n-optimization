"""Reconcile one independently verified Lean overlap trial; no native execution."""
from pathlib import Path
import csv
import json
import sys

R=Path(__file__).resolve().parents[1]
A=R/'archives/experiments/36_lean_copy_compute_overlap'
def read(p):return json.loads(p.read_text())
def save(p,obj):p.write_text(json.dumps(obj,indent=2)+'\n')
def pct(v):return '–'.join(f'{100*x:.3f}' for x in v)+'%'
def changes(v):
    return ' to '.join(f'{100*abs(x):.3f}% '+('faster' if x>0 else 'slower') for x in v)

folder=Path(sys.argv[1]).resolve();syn=read(A/'matched_five_shape_synthesis.json')
pair=read(A/'primary_overlap_pair.json');v=read(folder/'verification.json')
assert v['passed'] and len(v['runs'])==1 and v['runs'][0]['complete']
run=v['runs'][0];st=run['summary'];assert run['all_five_CSVs_byte_identical']
assert st['accepted_rows']==3465 and st['numerical_checks']==280 and st['output_checks']==1215
assert pair['run']==syn['run']==run['run']
consistent=all(pair['comparisons'][n]['all_six_improve'] for n in ['nt_copy_control','frozen_store_previous'])
verdict=('consistent paired improvement; retained baseline stays frozen, no policy adoption' if consistent else
         'no consistent whole-call improvement over both controls; reject overlap schedule and retain frozen baseline')
result=dict(state='Lean_model_proved_Cpp_native_validated_measured_independently_verified',
    local_date='2026-10-30 America/Los_Angeles',run=run['run'],
    verification=str((folder/'verification.json').relative_to(R)),
    candidate_sha256=st['candidate_sha256'],variant_id=1,
    proof_source='proofs/panel_copy_overlap/PanelCopy.lean',
    proof_receipt='archives/experiments/36_lean_copy_compute_overlap/lean-overlap-proof-check-20261031T064107Z-3221d436/receipt.json',
    proof_model_scope='23 kernel-checked theorems;10 printed roots,standard axioms only. Manual C++ correspondence, not C++/ISA proof.',
    candidate_peak_range=pair['candidate_peak_range'],
    cycle_reduction_ranges={n:x['cycle_reduction_range'] for n,x in pair['comparisons'].items()},
    consistent_gain_over_same_context_and_frozen_controls=consistent,decision=verdict,
    optimized_and_sanitizer_guard_calls_each=24432,guard_shapes_each=3053,
    numerical_checks=280,timing_batches=3465,output_checks=1215,
    primary90_in_selected_frame=syn['primary90'],primary95_in_selected_frame=syn['primary95'],
    all_five_above80_in_selected_frame=syn['all_five_above80'],
    current_context_workspace_bytes=163904,original_baseline_workspace_bytes=98368,
    recurring_valid_copy_bytes=409600,
    exact_retained_baseline_sha256='bd709f01c095dcdbab8bb42685f02139d1d419d0cbaeb23acdcfda839ef772fd',
    baseline_frozen=True,policy_adopted_or_replayed=False,submission_ready=False,
    failed_native_attempt='lean-overlap-v1-run-20261031T064310Z-3831407-a61a160d',
    failed_attempt_scope='guard workspace assertion return6;0timing. Corrected guard only; candidate/generators unchanged.')
save(A/'outcome.json',result)
budget=dict(scope='Calculated from this one selected frame only; no speed prediction',
    ideal_FMA_cycles=1638400,target95_cycles=1638400/.95,
    overhead_budget_at95_cycles=1638400/.95-1638400,
    selected_primary_peak_range=syn['cases'][0]['peak_fraction_range'],
    cycle_reduction_to95_from_worst_selected_median=max(0,1-min(syn['cases'][0]['peak_fraction_range'])/.95),
    feasibility_proved=False)
save(A/'calculated_cycle_budgets.json',budget)

# Additive scientific metadata: keep every existing field and its value.
key='lean_copy_compute_overlap_20261030'
for p in [R/'completion.json',R/'results/processed/measurement_status.json']:
    d=read(p);assert key not in d;d[key]=result;save(p,d)
p=R/'docs/optimization_20261030_summary.json';d=read(p)
d['subsequent_previous_full_five_frames'].append({k:d[k] for k in syn if k in d})
d.update(syn);d['findings_anchor']='lean-copy-compute-overlap';d['optimization_inventory_rows']=53
d['completed_native_studies'].append(dict(run=run['run'],verification=result['verification'],
    candidate_sha256=st['candidate_sha256'],variant_count=2,fresh_native_guard_calls_each=24432,
    guard_shapes_each=3053,numerical_checks=280,timing_batches=3465,output_checks=1215,
    short_attempts_retained=st['short_attempts_retained'],descheduling_flags_retained=st['descheduling_flags_retained']))
d['lean_copy_compute_overlap']=result;save(p,d)
p=R/'docs/systematic_optimization_20261030.json';d=read(p)
d['hypotheses'].append(dict(test='Lean-modelled two-buffer next-panel copy interleaved with current-panel compute',
    motivation='Exact winner profile identifies original-input copy as long-load hotspot; standalone source prefetch failed to improve whole calls.',
    decision_rule='Same correctness and full-five timing; compare allsix paired medians vs same-context control and exact frozenwinner.',
    evidence='archives/experiments/36_lean_copy_compute_overlap/outcome.json',**result))
d['next_action']=('Inspect matched counters for this exact advancing candidate before attributing a physical cause or changing another path.' if consistent else
    'Retain exact original streaming primary. This one tested interleaving does not establish a faster copy/compute path or95% feasibility. Formal report/slides remain separate work.')
save(p,d)

table='\n'.join(f"| {c['C']}/{c['S']}/{c['O']} | {pct(c['peak_fraction_range'])} | `{c['selected_descriptive_variant']}` |" for c in syn['cases'])
section=f'''
<a id="lean-copy-compute-overlap"></a>

## Lean panel/lifetime proofs and one native copy/compute overlap trial

30 October2026, America/Los_Angeles. **Model proved; C++ implemented, native validated,
measured and independently analyzed.** [Lean source](../proofs/panel_copy_overlap/PanelCopy.lean)
contains23 checked theorems under pinnedLean4.19.0/importStd. Ten printed theorem roots depend
only on standard propext/Classical.choice/Quot.sound; no placeholders, native-decide shortcut or
warnings. [Checked transcript/receipt](../{result['proof_receipt']}) records exact source/toolchain
hashes. Proved panel-copy values, source/allocation bounds, four-row/vector/spatial coverage,
vector-store alignment, flat scratch-address injectivity, current-buffer preservation for every
producer prefix, next-buffer readiness, final-panel no-copy and ordered reduction equivalence
for arbitrary deterministic FMA. This proves the model; [manual correspondence](../proofs/panel_copy_overlap/cpp_correspondence.json)
plus native validation connects the implementation. Compiler/ISA behavior and performance are not proved.

The one schedule retainsM6/U4/fullC/panel64/stride80/252+4 and the baseline orderedFMA. It primes
panel0, then after each main six-channel microkernel copies four rows of the next panel into
the other buffer until64pieces complete. Full64-position panels provide168maincalls, plus four
unchanged final-four-channel calls. The next panel is fully ready before reuse; the final16-position
panel copies nothing further. Two primary scratch slots require163904bytes total vs98368 in the
frozen baseline (65536extra bytes); same-library control uses the enlarged allocation too.
All409600validinputcopybytes, extra helper/branch/address work, cleanup, output traffic and
per-callSFENCE are timed. No recurring allocation or software-prefetch hints. Interleaving
alone does not demonstrate useful hardware overlap.

Run `{run['run']}`, librarySHA256`{st['candidate_sha256']}`,
variant1 reaches **{pct(pair['candidate_peak_range'])}**. Paired whole-call changes:

- Same-context full-panel-copy control: **{changes(pair['comparisons']['nt_copy_control']['cycle_reduction_range'])}**.
- Exact retained90%baseline: **{changes(pair['comparisons']['frozen_store_previous']['cycle_reduction_range'])}**.

**Decision: {verdict}.** Ranges are six aligned process/backing medians in this study, not
confidence intervals or cross-run pools. The baseline binarybd709f01…variant1 remains frozen.
ECE-derived inspection reports87instructions/48FMAs/16YMM/no vector-stack or memory-FMAs in
the overlap U4 bodies, versus85instructions/48FMAs/16YMM in the same-library control. These
static counts do not establish dynamic overhead attribution or a cache/stall mechanism.

Fresh optimized and separateClangASan/UBSan guards each pass24432calls/3053shapes;280numerical
checks on35captures pass with bitwise-original/FP64 comparisons before3465accepted timing
batches/1215output checks. Same3processes/2alignedbackings/+16reference/7rotated-reversedrounds/
anchors/75mscalibration/min50ms remain. Five independently recomputedCSVs are byte-identical;
{st['short_attempts_retained']} short attempts and{st['descheduling_flags_retained']} descheduling flags retained,
minimumthreadCPU/elapsed{st['minimum_thread_cpu_over_elapsed']:.6f}. Every failure/sample is preserved.

| C/S/O | Selected six aligned peak range | Descriptive selection in this frame |
|---|---:|---|
{table}

Selected frame: primary90 **{'met' if syn['primary90'] else 'unmet'}**, primary95 **{'met' if syn['primary95'] else 'unmet'}**,
allfive>80 **{'met' if syn['all_five_above80'] else 'unmet'}**. Step61's separate90.026–90.123% result and
all earlier below-target cells remain; no cross-run stability claim. There are now17 separately
recorded complete full-five frames. The exact retained baseline, official policy/estimates and
all earlier frozen evidence are unchanged. No adoption, full35performance campaign or100image
new-policy replay. Formal LaTeX/slides reconciliation, rehearsal and submission remain pending.
The selected primary in this frame is a remeasured earlier prefetch control. Its absolute90%cell
range is not an overlap gain and does not replace the earlier mixed paired-prefetch result or
promote that control into the retained policy. All new-family and exact-control cells remain.

The initial nativeV1 attempt stops before timing on an inherited single-buffer workspace
assertion (return6). V2 corrects that guard assertion; candidate and generators are byte-identical.
A draft preparation check also rejects a version-label change in a Lean comment; canonical
checked proof bytes are restored before source freezing. Default localPython lacksNumPy;
pure preparation checks pass in the existing NumPy environment. All draft packages/failure
records remain. Lean checking, target compilation/execution and all assembly inspection
occurred onECE; only filtered evidence and derived counts were reviewed locally.

[Independent verification](../{result['verification']}),
[primary pairs](../archives/experiments/36_lean_copy_compute_overlap/primary_overlap_pair.json),
[five-shape synthesis](../archives/experiments/36_lean_copy_compute_overlap/matched_five_shape_synthesis.json),
[ECE inspection](../archives/experiments/36_lean_copy_compute_overlap/ECE_copy_store_inspection.json),
[outcome](../archives/experiments/36_lean_copy_compute_overlap/outcome.json).

95%feasibility remains unproved. This candidate's outcome establishes only its measured behavior;
it neither demonstrates a95%implementation nor proves other schedules impossible.
'''
p=R/'report/findings.md';assert 'id="lean-copy-compute-overlap"' not in p.read_text();p.write_text(p.read_text()+section)

p=R/'docs/design.md';s=p.read_text();start=s.index('Updated 30 October 2026, America/Los_Angeles.',s.index('## Complete optimization inventory'));end=s.index('\n\n',start)
s=s[:start]+f"Updated 30 October2026, America/Los_Angeles. This **53-row inventory** now includes the Lean-proved panel/scratch model and one native two-buffer copy/compute trial. Candidate primary{pct(pair['candidate_peak_range'])}; {verdict}. Latest selected frame primary{pct(syn['cases'][0]['peak_fraction_range'])}, primary95{'met' if syn['primary95'] else 'unmet'}. Earlier exact90.026–90.123%confirmation and below-target cells remain separate; baseline/policy unchanged. [Latest evidence](../report/findings.md#lean-copy-compute-overlap)."+s[end:]
i=s.index('\n### Techniques identified in the course slides')
row='\n| 53 | Interleave next-panel copying with current-panel computation using two scratch buffers | Prime firstpanel; copy one four-row next-panel piece after each main M6call until64pieces complete, alternate disjoint stride80slots. SameFMA/outputorder,409600copiedbytes andSFENCE;65536extra retained primaryscratchbytes. | Lean4.19.0 proves modelcopy/bounds/lifetime/orderedreduction; native gates and full-five timing independently verified. '+verdict+'. [Proofs](../proofs/panel_copy_overlap/PanelCopy.lean), [results](../report/findings.md#lean-copy-compute-overlap). |\n'
s=s[:i]+row+s[i:]
s=s.replace('Explicit software pipelining remains unimplemented.','A separate two-buffer copy/compute interleaving is now implemented and measured (row53); useful hardware overlap is not assumed.')
p.write_text(s)

p=R/'status.md';s=p.read_text();start=s.index('**Current user priority:**');end=s.index('\n\n',start)
s=s[:start]+f"**Current user priority completed:** Lean panel/scratch model proved (23theorems), one two-buffer schedule implemented/tested onECE under unchanged gates/timing. Candidate primary{pct(pair['candidate_peak_range'])}; {verdict}. [Evidence](report/findings.md#lean-copy-compute-overlap). Exact retainedbd709f01variant1 stays frozen; separate Step61primary90.026–90.123%achievement and all below90/80cells remain. Latest selected frame primary{pct(syn['cases'][0]['peak_fraction_range'])};95%remains{'met' if syn['primary95'] else 'unmet'}, cross-run stable90%unproven. Modelproof is separate from nativeC++validation and measured speed. No adoption/replay or official-estimate change. All target/assemblywork stayedECE-only."+s[end:]
i=s.index('## What remains')
entry=f'''### 73. Verified Lean-backed overlap trial and retained the frozen baseline

**30 October2026 PDT — proved/implemented/native tested/measured/independently analyzed/written.** `{run['run']}`, candidateSHA`{st['candidate_sha256']}`variant1. Primary{pct(pair['candidate_peak_range'])}; vs same-contextcontrol{changes(pair['comparisons']['nt_copy_control']['cycle_reduction_range'])}; vs exactbaseline{changes(pair['comparisons']['frozen_store_previous']['cycle_reduction_range'])}. **{verdict}.** [Outcome](archives/experiments/36_lean_copy_compute_overlap/outcome.json), [verification]({result['verification']}). Lean23modeltheorems/10auditedroots pass; manualC++correspondence/native gates remain separate. NewU4bodies87instructions/48FMAs/16YMM/no vector-stack or memory-FMAs vs85control; no dynamiccause inferred.

Fresh24432-call optimized/sanitizer gates EACH/3053shapes and280bitwise/FP64checks/35captures precede3465acceptedbatches/1215checks. Same3process/2aligned/+16/7round/anchors/min50ms; allfiveCSVs byte-identical, {st['short_attempts_retained']}short/{st['descheduling_flags_retained']}descheduling flags retained. Primaryscratch163904vs98368baselinebytes; all409600validcopybytes/fence remain charged. FailedV1guard/workflowdrafts and every sample preserved; no extra schedule trial. Latest selected primary90{'met' if syn['primary90'] else 'unmet'},95{'met' if syn['primary95'] else 'unmet'},allfive>80{'met' if syn['all_five_above80'] else 'unmet'} in this frame; original Step61achievement stays scoped. **Report:** Requirements3–5/E6. **Next action:** preserve/reconcile resources and scientific metadata; any further optimization needs a new measured hypothesis. Original90%baseline/policy/officialestimates remain frozen; full35performance/new100imagepolicyreplay and formalreport/slides/rehearsal/submission not done.

'''
s=s[:i]+entry+s[i:]
row_start=s.index('| E6 |');row_end=s.index('\n',row_start)
s=s[:row_start]+f"| E6 | Profile first; optimize toward primary90/95% and all five>80% | Steps71–73 prove23Lean model theorems, implement one two-buffer copy/compute schedule and complete unchanged native gates/full-five timing. Candidate primary{pct(pair['candidate_peak_range'])}; {verdict}. Latest selected frame primary{pct(syn['cases'][0]['peak_fraction_range'])},95{'met' if syn['primary95'] else 'unmet'},allfive>80{'met' if syn['all_five_above80'] else 'unmet'}. [Evidence](report/findings.md#lean-copy-compute-overlap). Exactbaselinebd709f01variant1 and its separate90.026–90.123%confirmation remain frozen; earlier below-target cells preserved, no cross-run pooling/adoption/replay. Further optimization needs another measured hypothesis. |"+s[row_end:]
p.write_text(s)

p=R/'docs/optimization_20261030_followup.txt';s=p.read_text();prefix=f'''LATEST LEAN OVERLAP CHECKPOINT —30 October2026 America/Los_Angeles,Steps71–73

PinnedLean4.19.0 checks23modeltheorems/10auditedroots, no placeholders. Proofs coverpanelcopy,bounds,disjointslots,lifetime,nextreadiness,finalguard,orderedFMA; manualC++correspondence andnativegates are separate.
One two-buffer schedule tested: {run['run']}, candidate{st['candidate_sha256']}#1.
Primary{pct(pair['candidate_peak_range'])}; vs samecontext{changes(pair['comparisons']['nt_copy_control']['cycle_reduction_range'])}; vs exactfrozenwinner{changes(pair['comparisons']['frozen_store_previous']['cycle_reduction_range'])}.
Decision:{verdict}. All24432guardsEACH/3053shapes,280numerics before3465batches/1215checks pass; unchangedprotocol, independentfiveCSVmatch. Initialguardworkspacemismatch anddraftproofoverwrite rejection preserved; samecandidate/generators inV1/V2.
Evidence:archives/experiments/36_lean_copy_compute_overlap/outcome.json andreport/findings.md#lean-copy-compute-overlap.
Exact90%baselinebd709f01#1 unchanged.95%unmet/feasibilityunproved; noadoption/replay/submission. Historicalcheckpoints below preserved separately.

''';p.write_text(prefix+s)
p=R/'archives/README.md';p.write_text(p.read_text()+'\n- experiments/36_lean_copy_compute_overlap/: Lean4.19.0 checked panel/scratch model, one native two-buffer copy/compute schedule and unchanged full-five protocol. Failed guard/workflow drafts preserved; independently verified outcome, exact90%baseline frozen.\n')
print(json.dumps(result,indent=2))
