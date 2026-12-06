"""Refresh hand-in copies and source packages without changing scientific status."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import hashlib
import json
import shutil

R = Path(__file__).resolve().parents[1]
DEST = R / 'resources'
latest_record = json.loads((R / 'docs/optimization_20261030_summary.json').read_text())
# Keep earlier scientific fields while selecting an explicitly versioned frame.
latest = dict(latest_record)
view_choices = [(1, latest_record.get('active_frame_view_key', 'latest_verified_frame'))]
for key, value in latest_record.items():
    if key.startswith('active_frame_view_revision_') and key.endswith('_key'):
        revision = key.removeprefix('active_frame_view_revision_').removesuffix('_key')
        if revision.isdigit():
            view_choices.append((int(revision), value))
view_key = max(view_choices)[1]
latest.update(latest_record.get(view_key, {}))
primary = latest['cases'][0]
primary_range = '–'.join(f"{100*x:.2f}" for x in primary['peak_fraction_range']) + '%'
best_prior = latest.get('best_retained_prior_primary_observation')
best_note = (' A preserved earlier full-five primary observation is ' + '–'.join(f"{100*x:.2f}" for x in best_prior['case']['peak_fraction_range']) + '% in a separate matched run; it remains frozen and is not pooled into the latest table.') if best_prior else ''
covered = sum(case['all_six_above80'] for case in latest['cases'])
inventory_count = latest['optimization_inventory_rows']
latest_findings_anchor = latest.get('findings_anchor','optimization95-followup-outcome')
target_note = f"Descriptive selected frame: primary 90% {'met' if latest['primary90'] else 'unmet'}, 95% {'met' if latest['primary95'] else 'unmet'}; all five >80% {'met' if latest['all_five_above80'] else 'unmet'}."
lean_trial = latest.get('lean_copy_compute_overlap')
lean_note = ('The [Lean panel/scratch model](../proofs/panel_copy_overlap/PanelCopy.lean) has 23 checked theorems. '
             'The [native copy/compute trial](../report/findings.md#lean-copy-compute-overlap) reaches ' +
             '–'.join(f"{100*x:.3f}" for x in lean_trial['candidate_peak_range']) + '% on primary: ' +
             lean_trial['decision'] + '. Model correctness, native C++ validation and measured performance '
             'are separate evidence. Both same-library variants retain 64 KiB extra scratch; every recurring '
             'copy and fence stays timed. The exact 90% baseline remains frozen.') if lean_trial else ''
block_trial = latest.get('block_major_input_packing')
block_note = (
    'The Step78 [single-buffer block-major trial](../report/findings.md#block-major-input-packing) reaches ' +
    '–'.join(f"{100*x:.3f}" for x in block_trial['candidate_peak_range']) + '% primary peak. ' +
    block_trial['decision'] + '. The new model has18 checked Lean theorems; native gates and independent '
    'five-CSV recomputation are separate evidence. The candidate plus the four predeclared exact controls '
    'does ' + ('meet' if block_trial['candidate_plus_predeclared_controls_all_five_above80'] else 'not meet') +
    ' the all-five>80% goal; the frozen S100 control includes77.219–80.356% cells. The descriptive selected '
    'frame exceeds80% on allfive.95% remains unmet. Exact-candidate reprofile is retained with event/PEBS '
    'limits; no exclusive causal time or detector-level claim. The PDFs covered through Step75 at the '
    'time of this trial; the current report adds the retained91%baseline and its Step94 remeasurement. The original90%baseline stays '
    'frozen. Local C++ draft/source-string preparation is recorded as a source-location deviation; '
    'fixed headers/register constraints and all compiled target/assembly work stayed ECE.'
) if block_trial else ''
working_baseline = latest.get('experimental_working_baseline')
working_note = ('The current primary research baseline is `' + working_baseline['source'] + '` variant ' +
                str(working_baseline['variant_id']) + ', SHA256 `' + working_baseline['sha256'] + '`. '
                'See the [active baseline record](../configs/research_baseline.json). '
                'The original90%binary and prior measurements remain frozen; this reference selection '
                'does not change full35 production dispatch or official estimates.') if working_baseline else ''
driver_trial = latest.get('block_major_driver_followup')
driver_note = ('The [driver follow-up](../report/findings.md#block-major-driver) removed two main-loop '
               'register moves but was0.010–0.393%slower than the exact promoted91%baseline, despite '
               'a0.388–0.563%gain against its same-library control. It is rejected. The retained baseline '
               'remeasured at' + '–'.join(f"{100*x:.3f}" for x in driver_trial['working_baseline_peak_range_this_run']) +
               '% in this separate frame. Primary90met/95unmet; predeclared-control allfive>80unmet '
               '(S10076.965–79.017%),descriptive selected frame met. All new target source generation, '
               'reproduction,compilation,execution and assembly work occurred onECE; native gates and '
               'five-CSV recomputation verify. No new production policy or pooled performance claim.') if driver_trial else ''
weight_trial = latest.get('compact_weight_prefetch_trial')
weight_note = ('The [compact packed-weight PF16 trial](../report/findings.md#compact-weight-prefetch) reaches ' +
               '–'.join(f"{100*x:.3f}" for x in weight_trial['candidate_peak_range']) +
               '% primary peak and is rejected:0.257–0.591%slower than same-contextnoPF and0.501–0.807%slower '
               'than exact533ab30d#1. The frozen baseline remeasures' +
               '–'.join(f"{100*x:.3f}" for x in weight_trial['working_baseline_peak_range_this_run']) +
               '% in this separate frame. Baselineconfig/source/binary remain unchanged. Seven new checked '
               'Lean hint-bound/count lemmas supplement the reused18-theorem model; native gates and five-CSV '
               'recomputation verify. Primary90met/95unmet; predeclaredallfive>80unmet '
               '(S10077.134–81.753%),descriptiveselectionmet. Allnew targetsource generation/reproduction, '
               'compiler/execution/assembly work stayedECE. No exclusive causal loss attribution or newpolicy.') if weight_trial else ''
hot_trial = latest.get('hot_cache_ceiling')
subpanel_trial = latest.get('serial_subpanel32_trial')
ceiling_note = (
    'The [hot-cache study](../report/findings.md#hot-cache-ceiling) reaches97.602–98.519% of arithmetic peak '
    'with one coefficient group, versus97.015–97.778% with all42 groups. This microdiagnostic excludes '
    'preparation/cleanup and does not establish whole-operator95%. Native gates,567 diagnostic batches, '
    '216 output checks and verified small counter groups pass; raw assembly/MCA remainECE. '
    'The [single serial32 scratch-reuse trial](../report/findings.md#serial-subpanel32) reaches' +
    '–'.join(f"{100*x:.3f}" for x in subpanel_trial['candidate_peak_range']) +
    '% primary peak and is rejected:1.591–1.832%slower than its own64 control and1.885–2.101%slower '
    'than exact533ab30d#1 across allsix pairs. Fresh native gates/3,465batches/1,215checks and allfiveCSV '
    'recomputations pass;0short/0descheduling.16new Lean model roots plus18rechecks cover correctness '
    'properties with explicit manual correspondence,not performance. Candidate90/95unmet;retainedbaseline90met/95unmet. '
    'Fixed-controlallfive>80unmet(S10079.277–80.939%),descriptiveframemet. Baseline/formalreport/oldresults frozen; '
    'no stall-improvement claim or policy change.'
) if hot_trial and subpanel_trial else ''
external_trial = latest.get('external_blas_comparison')
external_note = (
    'The [external BLIS/MKL comparison](../report/findings.md#external-blas-comparison) passes both guard '
    'gates and all280 tolerance checks, but BLIS2.1 fails78/140 bitwise-original checks and MKL2024.2.2 '
    'fails94/140. The unchanged strict gate stops before timing: no admissible throughput ranking or95% '
    'claim. All failures remain preserved. Clang sanitizers instrument the wrapper/guard, not third-party '
    'internals. Dependencies and raw assembly remain onECE; the original target environment is unchanged.'
) if external_trial else ''
fused_trial = latest.get('fused_pack_first_use_trial')
fused_note = (
    'The [fused first-use packing trial](../report/findings.md#fused-pack-first-use) reaches ' +
    '–'.join(f"{100*x:.3f}" for x in fused_trial['candidate_peak_range']) + '% primary peak. ' +
    fused_trial['decision'] + ' Both variants use a serial16 schedule inside outer64; the exact frozen '
    '91% reference retains its original64-position schedule. Every409,600 input-copy byte, cleanup and '
    'fence stays charged. ECE inspection finds15YMM/no vector spills in the fused body.24new Lean model '
    'roots plus18rechecks cover stated correctness properties with manual C++ correspondence, not performance. '
    'Native guards/numerics/full-five timing and allfiveCSV recomputations verify. Baseline, prior results '
    'and checked formal report/supplement stay frozen; no new production policy.'
) if fused_trial else ''
pipeline_trial = latest.get('software_pipeline_trial')
pipeline_note = (
    'The [software-pipeline trial](../report/findings.md#software-pipeline-64) keeps full64-position '
    'packing unchanged. Two input vectors and one weight cross the loop boundary, using16YMM with '
    'no vector spills or extra input reads. Primary peak is ' +
    '–'.join(f"{100*x:.3f}" for x in pipeline_trial['candidate_peak_range']) + '%; ' +
    pipeline_trial['decision'] + ' Native guard/numerical/full-five gates and allfiveCSV recomputations '
    'verify.29new Lean model roots plus18rechecks cover stated correctness properties with manual '
    'correspondence; no C++/ISA or performance proof. Every recurring copy, cleanup and fence stays '
    'timed. Baseline and formalreport/supplement stay frozen; no productionpolicy change.'
) if pipeline_trial else ''
pipeline_profile = latest.get('software_pipeline_regression_profile_20261031')
pipeline_profile_note = (
    'The [software-pipeline regression profile](../report/findings.md#pipeline-regression-profile) '
    'verifies648small-group counter records and13,383precise-load samples/36passes. The rejected '
    'pipeline retires3.37%fewer instructions but increasesL1miss/load-pending events; conditional30cycle '
    'weight sample density rises3.0–24.9%versusitscontrol. Zero sampleloss/throttle; the first observer '
    'decoding failure remains preserved. Counts/sampled densities do not partition CPUtime or prove a '
    'unique cause. Exact91%baseline and prior evidence stay frozen.'
) if pipeline_profile else ''
weight_balance_trial = latest.get('pipeline_weight_lookahead_trial')
weight_balance_note = (
    'The [coefficient/input lookahead trial](../report/findings.md#pipeline-weight-lookahead) keeps '
    '64-position packing and read counts unchanged, shifting operand leadtime toward coefficients. '
    'Primary peak is ' + '–'.join(f"{100*x:.3f}" for x in weight_balance_trial['candidate_peak_range']) +
    '%; ' + weight_balance_trial['decision'] + ' Native gates/full-five/fiveCSV recomputation verify. '
    '16new Lean model roots plus29pipeline/18mapping rechecks cover readiness/ordered reduction with '
    'manual correspondence, not C++/ISA/performance. All failures/results and the frozen baseline remain.'
) if weight_balance_trial else ''
balanced_profile = latest.get('balanced_pipeline_profile_20261031')
balanced_profile_note = (
    'The [balanced-pipeline profile](../report/findings.md#balanced-pipeline-profile) verifies648counter '
    'records/12smallgroups and13,167precise-load samples/36passes withzero loss/throttle. Balancing '
    'improves several events versusinputcontrol, but L1missevents remain8.8–13.0%aboveexactbaseline '
    'andotherchanges aremixed. Conditional samples/counters do not isolate a uniquephysicalcause or '
    'partitionCPUtime. Every slowrecord andthe frozenbaseline remains.'
) if balanced_profile else ''
phase_trial = latest.get('scratch_halfline_phase_trial')
phase_note = (
    'The [32-byte scratch-phase trial](../report/findings.md#scratch-halfline-phase) keepscompute/packing '
    'headers andreadcounts unchanged, shiftingonlytheprimaryscratchbase withinthesameallocation. '
    'Primary peak is ' + '–'.join(f"{100*x:.3f}" for x in phase_trial['candidate_peak_range']) + '%; ' +
    phase_trial['decision'] + ' Nativegates/full-five/allfiveCSV verification pass.16newLeanmodelroots '
    'plus63rechecks covertranslation/alignment/bounds/readiness/orderedreduction withmanualcorrespondence, '
    'notC++/ISA/cache/performance. Allresults andfrozenbaseline/formalreport remainpreserved.'
) if phase_trial else ''
SPEC = [
    ('report/generated/pdf/report.pdf', 'submission/report.pdf', 'Four-page report with explicit direct answers to all 18 assignment questions, matched OpenCV latency/peak/speedup graphs and the current 91% result.'),
    ('report/generated/pdf/report_detailed.pdf', 'supporting/report_detailed.pdf', 'Separate nine-page detailed report retaining all compact-report content and adding worked design, instruction, layout, benchmarking and interpretation explanations.'),
    ('report/generated/slides/presentation.pptx', 'submission/presentation.pptx', 'Presentation; newer evidence still needs reconciliation.'),
    ('evidence/handout.pdf', 'assignment/project2_handout.pdf', 'Official problem statement and submission requirements.'),
    ('evidence/proposal.docx', 'assignment/proposal.docx', 'Original project proposal/reference.'),
    ('report/generated/pdf/calculations.pdf', 'supporting/calculations.pdf', 'Twenty-five-page calculation/evidence supplement: historical studies, exact C++ listings, peak derivations and S16 current 91% results with separate run identities.'),
    ('report/generated/pdf/technical_report.pdf', 'supporting/technical_report_with_full_matrix.pdf', 'Alternate technical report including the full matrix; the primary LaTeX report remains the requested deliverable.'),
    ('report/speaker_notes.txt', 'supporting/speaker_notes.txt', 'Presentation notes; reconcile with the report and updated slide scope.'),
    ('report/generated/latex_sources.zip', 'sources/latex_project.zip', 'Current LaTeX sources, vector figures, exact code excerpts, full cited code sources, point data and hash manifests, with build instructions.'),
]


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def package(path, files, extra=None):
    """Stable ZIP metadata makes unchanged sources produce unchanged packages."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, 'w', compression=ZIP_DEFLATED) as archive:
        contents = {name: source.read_bytes() for source, name in files}
        contents.update(extra or {})
        for name, data in sorted(contents.items()):
            entry = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.compress_type = ZIP_DEFLATED
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data)


tex_files = [
    (R / 'report' / name, name)
    for name in ['report.tex', 'report_detailed.tex', 'calculations.tex', 'cycle_computations.json', 'generated/figures/cycles.png']
]
for generated_folder in ['latest', 'current91', 'succinct']:
    tex_files += [(p, str(p.relative_to(R / 'report')))
                  for p in sorted((R / 'report/generated' / generated_folder).rglob('*'))
                  if p.is_file() and not p.is_symlink()]
for name in ['src/vec8.h', 'src/tiles_generated.h',
             'diagnostics/stall_store_v1/candidate.cpp',
             'diagnostics/stall_store_v1/fixed_tiles.h',
             'diagnostics/stall_store_v1/pack_tiles.h',
             'diagnostics/stall_store_v1/manifest.json',
             'diagnostics/copy_prefetch_v1/candidate.cpp',
             'diagnostics/copy_prefetch_v1/pack_tiles.h',
             'diagnostics/copy_prefetch_v1/manifest.json',
             'diagnostics/lean_overlap_v2/candidate.cpp',
             'diagnostics/lean_overlap_v2/manifest.json',
             'diagnostics/block_major_input_v1/candidate.cpp',
             'diagnostics/block_major_input_v1/fixed_tiles.h',
             'diagnostics/block_major_input_v1/pack_tiles.h',
             'diagnostics/block_major_input_v1/manifest.json',
             'proofs/panel_copy_overlap/PanelCopy.lean']:
    tex_files.append((R / name, 'code_sources/' + name))
for name in ['docs/public_cpu_code_review.json', 'results/analysis/public_cpu_code_review/source_manifest.json',
             'evidence/broadwell_instructions.json', 'evidence/loop_control_characterization.json',
             'evidence/hardware.json', 'docs/report_detailed_coverage_20261031.json',
             'docs/report_question_coverage_20261031.json']:
    tex_files.append((R / name, 'evidence/' + Path(name).name))
tex_files.append((R / 'archives/working_materials/18_succinct_report_comparison/before/report/report.tex',
                  'evidence/report_step98_source.tex'))
tex_readme = b'''LaTeX report sources

report.tex is the four-page primary report with explicit direct answers to
all 18 assignment questions in order (1a-e, 2a-d, 3a-e, 4, 5a-c), plus direct
matched OpenCV comparisons. evidence/report_question_coverage_20261031.json
maps each answer to its source line and verified PDF page. calculations.tex is a
separate supplement. report_detailed.tex is the unchanged nine-page Step98
companion. Its historical coverage map refers to the preceding compact source,
preserved here as evidence/report_step98_source.tex.
From this extracted folder, with LaTeX installed:

mkdir -p generated/pdf
pdflatex -interaction=nonstopmode -halt-on-error -output-directory=generated/pdf report.tex
pdflatex -interaction=nonstopmode -halt-on-error -output-directory=generated/pdf report.tex
pdflatex -interaction=nonstopmode -halt-on-error -output-directory=generated/pdf calculations.tex
pdflatex -interaction=nonstopmode -halt-on-error -output-directory=generated/pdf report_detailed.tex

The historical full matrix, diagnostics and through-Step75 evidence remain.
The current report adds the retained 91% baseline and its latest Step94
remeasurement, with the 12-by-8 decision and explicit calculations.
Generated/latest retains historical figures/listings. Generated/current91 adds
the current graph, both complete condition-median CSVs, 60 checked selected
points, 30 latest OpenCV ratios, exact source excerpts and provenance manifests.
Generated/succinct adds matched elapsed-time, arithmetic-peak and speedup graphs,
all 30 pairs with both cycle/peak values, per-shape summaries and input hashes.
The five choices are descriptive selections in one verified Step94 run; the
other four shapes do not all use the retained primary block-major kernel.
Bars are medians of six seven-batch condition medians; whiskers are observed
min--max, not confidence intervals. All six conditions remain in the graphs.
code_sources retains complete files cited by the excerpts; compile those target
kernels or inspect their assembly on ECE only. These files are supplied for
source provenance, not a new target experiment. No target code is needed to
compile the documents. Original worked examples remain explicitly historical.
S15 derives the peak and unit conversions and identifies each instruction-timing
input. The three archived timing/hardware JSON records accompany it in evidence/.
Presentation reconciliation, rehearsal and actual hand-in remain outstanding;
this package is not marked submission-ready.
'''
# Validate all inputs before replacing any exported copy.
for source, _, _ in SPEC:
    if source != 'report/generated/latex_sources.zip' and not (R / source).is_file():
        raise FileNotFoundError(R / source)
for source, _ in tex_files:
    if not source.is_file():
        raise FileNotFoundError(source)
package(R / 'report/generated/latex_sources.zip', tex_files, {'README.txt': tex_readme})

entries = []
for source, target, note in SPEC:
    original, exported = R / source, DEST / target
    exported.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(original, exported)
    source_hash, export_hash = sha(original), sha(exported)
    assert source_hash == export_hash, target
    entries.append(dict(file=target, source=source, source_sha256=source_hash, sha256=export_hash, note=note))

source_files = []
for folder in ['src', 'include', 'configs', 'tools', 'docs', 'proofs', 'archives/experiments/04_alignment_smoke/preparation/recovery']:
    for source in sorted((R / folder).rglob('*')):
        if source.is_file() and not source.is_symlink() and '__pycache__' not in source.parts and source.suffix != '.pyc':
            source_files.append((source, str(source.relative_to(R))))
# Frozen diagnostic sources accompany the later research record, without changing src/ policy.
for folder in ['diagnostics/compact_weight_prefetch_v1', 'diagnostics/block_major_driver_v1', 'diagnostics/block_major_input_v1', 'diagnostics/matched_stall_profile_v4',
               'diagnostics/winner_load_profile_v5', 'diagnostics/matched_stall_profile_v5',
               'diagnostics/winner_load_profile_v6', 'diagnostics/systematic_region_profile_v3',
               'diagnostics/phase_timing_v1', 'diagnostics/block_first_copy_v1',
               'diagnostics/hot_cache_ceiling_v1', 'diagnostics/serial_subpanel32_v1',
               'diagnostics/external_blas_v1', 'diagnostics/fused_pack_first_use_v1', 'diagnostics/software_pipeline_v1', 'diagnostics/matched_stall_profile_v6',
               'diagnostics/winner_load_profile_v7', 'diagnostics/winner_load_profile_v8',
               'diagnostics/pipeline_weight_lookahead_v1', 'diagnostics/matched_stall_profile_v7',
               'diagnostics/winner_load_profile_v9', 'diagnostics/scratch_halfline_phase_v1']:
    for source in sorted((R / folder).iterdir()):
        if source.is_file() and source.suffix != '.pyc':
            source_files.append((source, str(source.relative_to(R))))
source_files.append((R / 'diagnostics/PROFILE_WORKFLOW_SCOPE.md', 'diagnostics/PROFILE_WORKFLOW_SCOPE.md'))
for name in ['diagnostics/review_systematic_region_profile_v1.py', 'diagnostics/test_review_systematic_region_profile.py',
             'diagnostics/export_region_attempt_ece.py', 'diagnostics/review_phase_timing_v1.py',
             'diagnostics/review_hot_cache_ceiling_v1.py', 'diagnostics/inspect_hot_ceiling_v1.py',
             'diagnostics/hot_cache_worker_v1.py', 'diagnostics/run_hot_cache_ceiling_v1.py',
             'diagnostics/review_external_blas_v1.py', 'diagnostics/review_pipeline_return_v1.py',
             'diagnostics/review_software_pipeline_v1.py', 'diagnostics/review_pipeline_regression_profile_v1.py']:
    source_files.append((R / name, name))
for name in ['requirements-target.txt', 'README.md', 'status.md', 'AGENTS.md']:
    source_files.append((R / name, name))
kernel_package = DEST / 'sources/kernel_sources.zip'
package(kernel_package, source_files)
entries.append(dict(
    file='sources/kernel_sources.zip',
    source='src/, include/, configs/, tools/, docs/, proofs/, preserved recovery helpers, root guidance',
    source_files=[dict(file=name, sha256=sha(source)) for source, name in source_files],
    sha256=sha(kernel_package),
    note='Kernel/tool/documentation snapshot; frozen datasets, dependencies and experiment bundles remain in the project.',
))

manifest = dict(
    updated='2026-10-31',
    submission_ready=False,
    reason='Four-page report directly answers all 18 assignment questions and includes matched OpenCV graphs; presentation reconciliation, rehearsal and actual hand-in remain separate.',
    files=entries,
)
(DEST / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
lines = [
    '# Submission resources', '',
    'Updated: 31 October 2026. [Project guide](../README.md) · [Progress and remaining tasks](../status.md)', '',
    '## Readiness', '',
    '**Not yet marked submission-ready.** The four-page primary report now gives explicit direct answers to all 18 assignment questions, in order: 1(a–e), 2(a–d), 3(a–e), 4 and 5(a–c). The [question coverage record](../docs/report_question_coverage_20261031.json) verifies each answer and PDF page. It retains the three OpenCV comparison views: elapsed public-call time, arithmetic peak utilization and paired speedup. All six process/backing medians on each of five shapes remain; ranges are observed min–max, not confidence intervals. Named per-shape selections are descriptive. The retained primary reaches 90.855–91.019% and 1.258–1.294× OpenCV speedup; its separate original 91.190–91.373% result remains explicit. The exact arithmetic excerpt is lines200–219, with initialization and the complete template/caller in S14/S16. Stride16 layout, conditional 12-by-8 bounds, full-matrix findings and the 95% cycle budget remain. The detailed companion, supplement and graph/data bytes are unchanged. Slides/notes reconciliation, rehearsal and actual hand-in remain separate; no submission is recorded.', '',
    'Edit [report.tex](../report/report.tex), [calculations.tex](../report/calculations.tex) and the [presentation source](../report/create_deck_content.py). Read [consolidated findings](../report/findings.md) when updating results. These files are exported copies; keep source edits in `report/`.', '',
    'The separate [detailed report](supporting/report_detailed.pdf) remains the nine-page Step98 companion. Its [source](../report/report_detailed.tex) and [historical coverage record](../docs/report_detailed_coverage_20261031.json) accompany the source package; that record refers to the preceding compact source, now preserved as `evidence/report_step98_source.tex`. The primary was condensed in Step99 and its explicit question-by-question answers restored in Step100. The detailed report and twenty-five-page supplement remain unchanged. [Graph data and provenance](../report/generated/succinct/manifest.json) retain all 30 matched pairs and 60 checked peak values.', '',
    f'The [{inventory_count}-row optimization inventory](../docs/design.md#complete-optimization-inventory) records tested techniques and negative outcomes. The [latest descriptive five-shape comparison](../report/findings.md#{latest_findings_anchor}) reaches {primary_range} on the primary case; {covered}/5 shapes exceed 80% in all six aligned process/backing medians of that one matched study. {target_note}{best_note} All native gates precede timing; every failure/sample remains. Assembly and target execution stayed on ECE. Original policy/official estimates remain unchanged; no new production-policy replay. 95% feasibility remains unproven; unsuccessful trials do not establish impossibility.', '',
    'The [precise-load follow-up](../report/findings.md#winner-load-attribution) profiles the exact retained90% binary: long sampled reads mainly belong to original-input copying. All44,807samples and the paired9,198-sample follow-up are independently checked with zero loss/throttling. Bounded source prefetch reduces pending-load events31.82–34.86%, but adds instructions/RFO traffic and increases the >128-cycle copy-sample density; whole-call timing is mixed. Conditional sample densities are not exact miss rates or CPU-time fractions. The separate corrective spatial-copy test and its complete five-shape timing are recorded in current findings. [Decision ledger](../docs/systematic_optimization_20261030.json). Identity activation remains Conv+bias only. Earlier streaming-output gain0.364–0.648% is preserved;95% remains unmet, no adoption/replay.', '',
    *([lean_note, ''] if lean_note else []),
    *([block_note, ''] if block_note else []),
    *([working_note, ''] if working_note else []),
    *([driver_note, ''] if driver_note else []),
    *([weight_note, ''] if weight_note else []),
    'The [systematic profiling workflow](../docs/systematic_optimization_workflow.md) adds exact frozen91% region-cycle sampling, identical-call A/A sensitivity and a checked cycle-gap calculator. [Step82 evidence](../report/findings.md#systematic-region-profile) is a separate diagnostic, not another full-five kernel experiment. Cycle-IP shares are not exclusive instruction times; Lean checks stated correctness models, not speed. The baseline and reconciled report/supplement retain their existing scope.', '',
    'A [fresh ECE repeat and region flame graph](../report/findings.md#region-profile-repeat-flame) independently verify76,908cycle samples in twelve passes,252A/A batches and zero loss/throttle. Main reductions dominate; copy fractions remain period/process sensitive. The graph hierarchy is ECE-derived sampled categories, not recorded call stacks. Earlier Step82 remains separate; current baseline and full-five goal evidence are unchanged.', '',
    'The [coarse copy/compute diagnostic](../report/findings.md#copy-compute-timing) observes copy77,453–80,430cycles and compute1,706,355–1,715,436cycles in an instrumented program, with0.052–0.283%whole-call observer perturbation versus its same-library control. These are not exclusive frozen-binary phase costs. The [single copy-traversal trial](../report/findings.md#block-first-copy) reaches90.666–90.828%,0.147–0.609%slower than exact533ab30d#1,reject. Freshnativegates/full-five/recomputation pass; oneflaggedOpenCVbatch remains. Original91%baseline and reconciled report/supplement remain frozen. Primary90met/95unmet;fixed-controlallfive>80unmet,descriptiveframemet.', '',
    *([ceiling_note, ''] if ceiling_note else []),
    *([external_note, ''] if external_note else []),
    *([fused_note, ''] if fused_note else []),
    *([pipeline_note, ''] if pipeline_note else []),
    *([pipeline_profile_note, ''] if pipeline_profile_note else []),
    *([weight_balance_note, ''] if weight_balance_note else []),
    *([balanced_profile_note, ''] if balanced_profile_note else []),
    *([phase_note, ''] if phase_note else []),
    '## Files', '',
    '| File | Purpose / scope |', '|---|---|',
]
lines += [f"| [{entry['file']}]({entry['file']}) | {entry['note']} |" for entry in entries]
lines += [
    '', 'The handout requests an individual 3–4-page PDF and a 20-minute presentation. Keep the calculation supplement separate unless an appendix is permitted. Assignment/proposal files are references.', '',
    'After checking source changes and exports, run `python3 tools/refresh_resources.py` from the project root. [manifest.json](manifest.json) records source and copied-file SHA-256 hashes; source package entries also identify their inputs. The LaTeX ZIP is rebuilt from the current sources, not copied from an old package.', '',
]
(DEST / 'README.md').write_text('\n'.join(lines))
print(f'Resources refreshed and source/export hashes matched: {len(entries)} files.')
