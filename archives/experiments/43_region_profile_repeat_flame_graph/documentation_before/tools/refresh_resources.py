"""Refresh hand-in copies and source packages without changing scientific status."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import hashlib
import json
import shutil

R = Path(__file__).resolve().parents[1]
DEST = R / 'resources'
latest = json.loads((R / 'docs/optimization_20261030_summary.json').read_text())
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
    'limits; no exclusive causal time or detector-level claim. Current report/supplement PDFs retain their '
    'checked through-Step75 scope; later research is recorded in findings. The original90%baseline stays '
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
SPEC = [
    ('report/generated/pdf/report.pdf', 'submission/report.pdf', 'Four-page primary LaTeX report reconciled through Step 75, with actual six-channel convolution arithmetic and measured graphs.'),
    ('report/generated/slides/presentation.pptx', 'submission/presentation.pptx', 'Presentation; newer evidence still needs reconciliation.'),
    ('evidence/handout.pdf', 'assignment/project2_handout.pdf', 'Official problem statement and submission requirements.'),
    ('evidence/proposal.docx', 'assignment/proposal.docx', 'Original project proposal/reference.'),
    ('report/generated/pdf/calculations.pdf', 'supporting/calculations.pdf', 'Expanded separate calculation/evidence supplement: full matrix, diagnostics, latest outcomes, exact C++ listings and the entire optimized compute-kernel template.'),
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
    for name in ['report.tex', 'calculations.tex', 'cycle_computations.json', 'generated/figures/cycles.png']
]
tex_files += [(p, str(p.relative_to(R / 'report')))
              for p in sorted((R / 'report/generated/latest').rglob('*'))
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
             'proofs/panel_copy_overlap/PanelCopy.lean']:
    tex_files.append((R / name, 'code_sources/' + name))
for name in ['docs/public_cpu_code_review.json', 'results/analysis/public_cpu_code_review/source_manifest.json']:
    tex_files.append((R / name, 'evidence/' + Path(name).name))
tex_readme = b'''LaTeX report sources

report.tex is the primary report; calculations.tex is a separate supplement.
From this extracted folder, with LaTeX installed:

mkdir -p generated/pdf
pdflatex -interaction=nonstopmode -halt-on-error -output-directory=generated/pdf report.tex
pdflatex -interaction=nonstopmode -halt-on-error -output-directory=generated/pdf report.tex
pdflatex -interaction=nonstopmode -halt-on-error -output-directory=generated/pdf calculations.tex

The report and expanded supplement reconcile the full matrix, diagnostics and
optimization evidence through Step 75. Generated/latest contains vector figures,
240 dpi raster companions, exact C++ excerpts, point CSVs and SHA256 manifests.
code_sources retains complete files cited by the excerpts; compile those target
kernels or inspect their assembly on ECE only. These files are supplied for
source provenance, not a new target experiment. No target code is needed to
compile the documents. Original worked examples remain explicitly historical.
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
               'diagnostics/winner_load_profile_v6', 'diagnostics/systematic_region_profile_v3']:
    for source in sorted((R / folder).iterdir()):
        if source.is_file() and source.suffix != '.pyc':
            source_files.append((source, str(source.relative_to(R))))
source_files.append((R / 'diagnostics/PROFILE_WORKFLOW_SCOPE.md', 'diagnostics/PROFILE_WORKFLOW_SCOPE.md'))
for name in ['diagnostics/review_systematic_region_profile_v1.py', 'diagnostics/test_review_systematic_region_profile.py']:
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
    reason='Primary report and supplement reconciled through Step 75 and checked; presentation reconciliation, rehearsal and actual hand-in remain separate.',
    files=entries,
)
(DEST / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
lines = [
    '# Submission resources', '',
    'Updated: 31 October 2026. [Project guide](../README.md) · [Progress and remaining tasks](../status.md)', '',
    '## Readiness', '',
    '**Not yet marked submission-ready.** The primary four-page LaTeX report and expanded calculation/evidence supplement now reconcile the full 35-shape matrix, repeatability audit, both diagnostic scopes and optimization findings through Step 75. The main report prints actual bias initialization and FMA arithmetic; the supplement prints the entire optimized compute-kernel template. Exact C++ listings retain source line numbers and hashes; vector graphs show recorded observations with explicit aggregation and study scope. Slides and speaker notes still need reconciliation. Rehearsal and actual hand-in are separate tasks; no submission is recorded.', '',
    'Edit [report.tex](../report/report.tex), [calculations.tex](../report/calculations.tex) and the [presentation source](../report/create_deck_content.py). Read [consolidated findings](../report/findings.md) when updating results. These files are exported copies; keep source edits in `report/`.', '',
    f'The [{inventory_count}-row optimization inventory](../docs/design.md#complete-optimization-inventory) records tested techniques and negative outcomes. The [latest descriptive five-shape comparison](../report/findings.md#{latest_findings_anchor}) reaches {primary_range} on the primary case; {covered}/5 shapes exceed 80% in all six aligned process/backing medians of that one matched study. {target_note}{best_note} All native gates precede timing; every failure/sample remains. Assembly and target execution stayed on ECE. Original policy/official estimates remain unchanged; no new production-policy replay. 95% feasibility remains unproven; unsuccessful trials do not establish impossibility.', '',
    'The [precise-load follow-up](../report/findings.md#winner-load-attribution) profiles the exact retained90% binary: long sampled reads mainly belong to original-input copying. All44,807samples and the paired9,198-sample follow-up are independently checked with zero loss/throttling. Bounded source prefetch reduces pending-load events31.82–34.86%, but adds instructions/RFO traffic and increases the >128-cycle copy-sample density; whole-call timing is mixed. Conditional sample densities are not exact miss rates or CPU-time fractions. The separate corrective spatial-copy test and its complete five-shape timing are recorded in current findings. [Decision ledger](../docs/systematic_optimization_20261030.json). Identity activation remains Conv+bias only. Earlier streaming-output gain0.364–0.648% is preserved;95% remains unmet, no adoption/replay.', '',
    *([lean_note, ''] if lean_note else []),
    *([block_note, ''] if block_note else []),
    *([working_note, ''] if working_note else []),
    *([driver_note, ''] if driver_note else []),
    *([weight_note, ''] if weight_note else []),
    'The [systematic profiling workflow](../docs/systematic_optimization_workflow.md) adds exact frozen91% region-cycle sampling, identical-call A/A sensitivity and a checked cycle-gap calculator. [Step82 evidence](../report/findings.md#systematic-region-profile) is a separate diagnostic, not another full-five kernel experiment. Cycle-IP shares are not exclusive instruction times; Lean checks stated correctness models, not speed. The baseline and reconciled report/supplement retain their existing scope.', '',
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
