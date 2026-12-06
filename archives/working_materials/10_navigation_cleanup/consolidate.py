from pathlib import Path
import csv
import hashlib
import json
import os
import shutil

R = Path('/Users/nikms/Documents/cmu/fastcode/project2_1x1')
A = R / 'archives/working_materials/10_navigation_cleanup'
B = A / 'before'
moves = []
consolidated = {}

def write(name, text):
    p = R / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text.rstrip() + '\n')

def move(src, dst):
    s, d = R / src, R / dst
    assert s.exists() and not d.exists(), (s, d)
    d.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(s, d)
    moves.append({'original': src, 'current': dst})

sections = [
    ('native_findings.txt', 'original-native-study', 'Original native study', 'Historical notes for the original 35-shape study and early reporting revisions. Later-study pending statements below describe that earlier stage.'),
    ('timing_followup_findings.txt', 'longer-timing-follow-up', 'Longer timing follow-up', 'Historical five-process, 16-case follow-up; keep its ties separate from the full matrix.'),
    ('alignment_probe_findings.txt', 'one-shape-placement-probe', 'One-shape placement probe', 'Historical controlled probe on C192/S1600/O64. Subsequent full-matrix coverage is described in its own section.'),
    ('alignment_smoke_findings.txt', 'recovered-smoke', 'Recovered smoke and copy costs', 'Historical one-shape smoke/recovery review. References to a pending full study describe this earlier stage.'),
    ('full_alignment_findings.txt', 'full-alignment-matrix', 'Full alignment matrix', 'Completed 35-shape study; original and placement-specific winner counts remain separate.'),
    ('timing_data_quality_audit.txt', 'timing-quality', 'Timing repeatability audit', 'Audit following the full matrix. Its proposed diagnostic was subsequently executed and reviewed in the next section.'),
    ('process_shift_diagnostic_findings.txt', 'process-shift-diagnostic', 'Returned three-case diagnostic', 'Newest returned diagnostic review, 30 October 2026. Remaining causes and conditional next experiments are distinguished from measured findings.'),
]
findings = '''# Experiment findings

Updated: 30 October 2026, America/Los_Angeles. [Current progress and next actions](../status.md) · [Project guide](../README.md)

The full alignment matrix and returned three-case diagnostic are complete and independently reviewed. Some timing cells remain variable; no new production policy was selected or replayed. The primary LaTeX report and slides still need reconciliation with this evidence.

Read the [full matrix](#full-alignment-matrix), [timing audit](#timing-quality), and [newest diagnostic](#process-shift-diagnostic) for the latest evidence. Earlier studies below retain their own scope and wording. Statements about work being pending within those explicitly historical sections describe the state when that study was written.

## Contents

'''
for _, anchor, title, _ in sections:
    findings += f'- [{title}](#{anchor})\n'
for name, anchor, title, scope in sections:
    old = 'report/' + name
    consolidated[old] = 'report/findings.md#' + anchor
    findings += f'\n<a id="{anchor}"></a>\n\n## {title}\n\n**Scope:** {scope}\n\n'
    findings += (B / old).read_text().rstrip() + '\n'
    (R / old).unlink()
write('report/findings.md', findings)

move('figures', 'report/generated/figures')
for p in sorted((R / 'output').iterdir()):
    if p.is_symlink():
        # These two optional companions already have canonical archived copies.
        moves.append({'original': str(p.relative_to(R)), 'current': str(p.resolve().relative_to(R)), 'removed_redundant_link': os.readlink(p)})
        p.unlink()
    else:
        move(str(p.relative_to(R)), 'report/generated/' + p.name)
(R / 'output').rmdir()
move('report/latex_report/main.tex', 'report/report.tex')
move('report/latex_calculations/main.tex', 'report/calculations.tex')
move('report/latex_report/cycle_computations.json', 'report/cycle_computations.json')
move('report/latex_report/images/cycles.png', 'report/generated/figures/cycles.png')
for folder, label in [('latex_report', 'report'), ('latex_calculations', 'calculations')]:
    move(f'report/{folder}/main.pdf', f'archives/working_materials/10_navigation_cleanup/duplicate_pdfs/{label}.pdf')
    for root, dirs, files in os.walk(R / 'report' / folder, topdown=False):
        assert not files
        Path(root).rmdir()
p = R / 'report/report.tex'
p.write_text(p.read_text().replace('{images/cycles.png}', '{generated/figures/cycles.png}'))
move('report/generated/slides/.validated', 'archives/working_materials/10_navigation_cleanup/slide_validation_copies')
move('diagnostics', 'archives/experiments/06_process_diagnostic/preparation/diagnostics')
move('recovery', 'archives/experiments/04_alignment_smoke/preparation/recovery')
move('tools/organize_project.py', 'archives/working_materials/10_navigation_cleanup/previous_organization_tool.py')

mapping = {
    'report/latex_report/main.tex': 'report/report.tex',
    'report/latex_calculations/main.tex': 'report/calculations.tex',
    'report/latex_report/cycle_computations.json': 'report/cycle_computations.json',
    'docs/design_notes.txt': 'docs/design.md',
    'docs/tile_reasoning.txt': 'docs/design.md#register-tiles',
    'docs/intermediate_representation_proof.txt': 'docs/design.md#direct-layout-proof',
    'docs/loop_control_characterization.md': 'docs/design.md#loop-control',
    'docs/core_code_changes.md': 'docs/design.md#implemented-comparisons',
    'docs/experiment_plan.md': 'docs/workflow.md#measurement-protocol',
    'docs/alignment_rerun_analysis.md': 'docs/workflow.md#offline-analysis',
    'docs/claim_experiment_map.md': 'docs/evidence.md',
    'docs/requirements_checklist.md': 'docs/evidence.md',
    'docs/unfinished_work.md': 'status.md',
    'docs/ECE_AGENT_HANDOFF.txt': 'docs/workflow.md',
    'docs/FOLDER_STRUCTURE.txt': 'README.md',
    'diagnostics/three_case_v1/': 'archives/experiments/06_process_diagnostic/preparation/diagnostics/three_case_v1/',
    'recovery/': 'archives/experiments/04_alignment_smoke/preparation/recovery/',
    **consolidated,
}
for name in ['ECE_ACCESS.txt', 'ECE_SCRIPT_REVIEW.txt', 'ECE_STOP_AND_CLEAN.txt', 'RUN_EXPERIMENTS.txt', 'ECE_ALIGNMENT_PROBE.txt', 'ECE_UNSTABLE_RERUN.txt']:
    mapping['docs/' + name] = 'archives/working_materials/10_navigation_cleanup/before/docs/' + name

def replace_refs(text):
    for old, new in sorted(mapping.items(), key=lambda x: -len(x[0])):
        text = text.replace(old, new)
    return text.replace('output/', 'report/generated/').replace('figures/', 'report/generated/figures/')

def proof_markdown(text):
    # Promote the original proof's short section titles and retain its derivation.
    titles = ['Claim and limits', 'Address proof', 'Reduction proof', 'Bounds proof', 'Executable witnesses', 'What the packing comparison must establish', 'Why the earlier 16-position tiles appear', 'Why 4x24 is not a unique answer', 'Pressure and arithmetic controls']
    for title in titles:
        text = text.replace('\n' + title + '\n', '\n### ' + title + '\n')
    lines = []
    in_code = False
    for line in text.splitlines():
        is_code = line.startswith('    ')
        if is_code and not in_code:
            lines.append('```text'); in_code = True
        elif not is_code and in_code:
            lines.append('```'); in_code = False
        lines.append(line[4:] if is_code else line)
    if in_code: lines.append('```')
    return '\n'.join(lines)

design = '''# Kernel design

[Project guide](../README.md) · [Evidence map](evidence.md) · [Current progress](../status.md)

This is the main engineering explanation. Detailed worked calculations remain in [calculations.tex](../report/calculations.tex); measured outcomes are collected in [experiment findings](../report/findings.md). Proofs, implementation, and measured performance have different scopes.

## Code map

| File | Responsibility |
|---|---|
| [include/p2.h](../include/p2.h) | Public dense FP32 Conv+bias contract. |
| [src/p2.cpp](../src/p2.cpp) | Context ownership, direct/packed layouts, traversal and cleanup. |
| [src/vec8.h](../src/vec8.h) | Eight-lane vector operations. |
| [src/tiles_generated.h](../src/tiles_generated.h) | Generated outer-product tiles. |
| [tools/generate_tiles.py](../tools/generate_tiles.py) | Tile generator and register-budget enumeration. |
| [configs/variants.json](../configs/variants.json) | The 39 public variants. |
| [src/guard_pages.cpp](../src/guard_pages.cpp) | Optimized and sanitizer memory checks. |

<a id="direct-layout-proof"></a>

## Direct layout proof

'''
design += proof_markdown((B / 'docs/intermediate_representation_proof.txt').read_text().split('\n', 1)[1])
design += '\n\n<a id="register-tiles"></a>\n\n## Register tiles\n\n'
tiles = (B / 'docs/tile_reasoning.txt').read_text().split('\n', 1)[1]
tiles = tiles.replace('The original suite accidentally omitted M=3; the new generator includes it.', 'The initial shortlist omitted M=3; the completed native study includes it.')
design += proof_markdown(tiles)
design += '\n\n<a id="loop-control"></a>\n\n## Loop control\n\n'
loop = (B / 'docs/loop_control_characterization.md').read_text().split('\n', 1)[1]
design += loop.replace('\n## ', '\n### ')
design += '\n\n<a id="implemented-comparisons"></a>\n\n## Implemented comparisons\n\n'
core = (B / 'docs/core_code_changes.md').read_text()
table = core[core.index('| Change |'):core.index('\n\nThe original direct/packed policy')]
design += 'The table below records the **original study and early probe**, preserving their separate counts. The full matrix and newer diagnostic are in [findings](../report/findings.md). No universal tile or new replayed policy follows.\n\n' + table
design = replace_refs(design)
write('docs/design.md', design)

workflow = '''# Working with the project

[Project guide](../README.md) · [Progress and next tasks](../status.md) · [Design](design.md)

## Everyday navigation

| I want to… | Open |
|---|---|
| Understand what is finished and what remains | [status.md](../status.md), especially R1–R6 and E1–E5. |
| Edit the required report | [report/report.tex](../report/report.tex). |
| Edit the separate worked calculations | [report/calculations.tex](../report/calculations.tex). |
| Edit the presentation and notes | [report/create_deck_content.py](../report/create_deck_content.py) and [report/build_slides.mjs](../report/build_slides.mjs). |
| Read the newest experiment results | [report/findings.md](../report/findings.md#process-shift-diagnostic). |
| Find a claim's proof or measurement | [evidence.md](evidence.md). |
| Find hand-in copies | [resources/README.md](../resources/README.md). |

## Documents and exports

The report and calculation supplement are separate documents. Their sources now live directly in `report/`, with descriptive names. Run LaTeX from that directory so the relative figure path resolves. Put generated files in `report/generated/`; hand-in copies belong in `resources/`.

When a TeX installation is available, a local document build is:

```sh
cd report
pdflatex -interaction=nonstopmode -halt-on-error -output-directory=generated/pdf report.tex
pdflatex -interaction=nonstopmode -halt-on-error -output-directory=generated/pdf report.tex
pdflatex -interaction=nonstopmode -halt-on-error -output-directory=generated/pdf calculations.tex
```

The report builder `build_report.py` creates the alternate technical PDF; the required report is `report.tex`. The alternate PDF and `report_plain_language.txt` remain supporting explanations. Presentation source generation uses `python3 report/create_deck_content.py`; the slide builder requires the presentation runtime and its documented environment variables.

After editing and checking document sources/exports, run from the project root:

```sh
python3 tools/refresh_resources.py
```

This refreshes hand-in copies, creates a LaTeX source package from the current two TeX files and figure, and records source/export hashes in [resources/manifest.json](../resources/manifest.json). Read its readiness notes. A folder cleanup or successful export does not complete R1–R6 or constitute submission.

<a id="measurement-protocol"></a>

## Measurement protocol and ECE execution

Kernel execution is restricted to the recorded ECE Linux x86_64 Broadwell target. Do not execute the target kernels locally to update documents. Existing original, follow-up, probe, full-matrix and diagnostic runs are already complete; none needs relaunching for this cleanup.

The public boundary is batch-one dense FP32 1×1 NCHW Conv+bias, unit stride/dilation, zero padding, one group. Recurring packed input/output conversion is included; immutable weight preparation is outside recurring timing. Full-detector substitution and new fusion/layout handoff are unimplemented proposals.

The original protocol uses 35 shapes, 44 operations, seven rotating batches and three processes, with ≥20 ms calibration. The later full placement matrix uses 47 operations, two input placements, seven accepted ≥50 ms batches and three processes. Keep the studies separate. Keep all accepted samples and failed/short attempts. The descriptive separation threshold is `gap > max(2%, both process ranges)`; it is not a significance test.

For a deliberately new experiment, start from the recorded protocol and allocate a distinct attempt and output directory. Preserve all frozen remote inventories. Local reorganized tools have different paths and some tool hashes; do not sync them over a frozen measured workspace. The recorded sanitizer override is `/usr/bin/clang++-20`; the source reference is unmodified OpenCV 4.12.0 with the matching compiler and flags. Pinning does not reserve a core or sibling.

| Protocol or helper | Where to find it |
|---|---|
| Frozen alignment matrix protocol | [ECE_ALIGNMENT_RERUN.txt](ECE_ALIGNMENT_RERUN.txt). Its original “pending” title is historical; exact bytes/path are retained because the configuration hashes this file. |
| Original complete-suite procedure | [Preserved run instructions](../archives/working_materials/10_navigation_cleanup/before/docs/RUN_EXPERIMENTS.txt). Commands describe the earlier layout; use the frozen source bundle for reproduction. |
| Earlier timing follow-up and probe | [Follow-up protocol](../archives/working_materials/10_navigation_cleanup/before/docs/ECE_UNSTABLE_RERUN.txt), [probe protocol](../archives/working_materials/10_navigation_cleanup/before/docs/ECE_ALIGNMENT_PROBE.txt). |
| Recovered-smoke helpers | [Preserved recovery](../archives/experiments/04_alignment_smoke/preparation/recovery/README.txt). Run only within its matching frozen source workspace. |
| Executed three-case diagnostic preparation | [Preserved diagnostic](../archives/experiments/06_process_diagnostic/preparation/diagnostics/three_case_v1/README.txt). Restore via its original tool bundle to the recorded remote paths if intentionally reproducing it. |
| Returned runs, tool packages, checksums | [Archive map](../archives/README.md). |

Further research is conditional: the returned diagnostic did not explain all C192/C512 process bands. Whole-backing interventions and affected comparison pairs are the scoped next step if stronger claims are needed. See E1 in status.md; there is no automatic full-matrix rerun or changed dispatch policy.

<a id="offline-analysis"></a>

## Offline analysis

The offline alignment analyzer uses Python's standard library and does not load the native kernel. Give every review a new output directory:

```sh
python3 tools/analyze_alignment_rerun.py PATH_TO_RETURNED_ARCHIVE.tar.gz \
  --out results/analysis/NEW_REVIEW_NAME
```

The matching `.sha256` sidecar is read by default. Archive mode checks the package checksum, safe member paths, source/binary identities recorded in the return, regression coverage, output checks, allocation controls and complete timing grid. Directory mode can review an extracted attempt but does not establish the original archive checksum. Recovery mode also checks unchanged reused repeats and the preserved recovery driver's bytes.

Outputs include `review.json`, `performance_recomputed.csv`, `process_medians.csv`, `controlled_comparisons.csv`, `tested_placement_tie_sets.csv`, and `input_placement_contrasts.csv`. They do not overwrite official processed tables. Placement tie sets remain descriptive; adopting a new policy requires its own lock, validation and isolated-layer replay.

Synthetic integrity/arithmetic checks can be run locally:

```sh
python3 tools/analyze_alignment_rerun.py --self-test
```

These checks are not a native experiment. The original-source and configuration fingerprints remain mandatory; do not weaken an identity check to accommodate the navigation cleanup. Preserve the original suite archive and frozen tensors because amendment archives do not contain every binary/input.

## Maintaining the record

Use `status.md` as the single progress record, preserving its numbered history and concrete evidence. `completion.json` and `results/processed/measurement_status.json` are detailed existing machine records. Older checklists, handoffs and folder maps are archived rather than used as competing current status pages.

Keep data, original run contents, packages and checksum sidecars intact. Preserve the existing `results/`, `build` and `.idea` compatibility links. [The cleanup manifest](../archives/working_materials/10_navigation_cleanup/layout_manifest.json) maps previous names to the current layout, and `before/` beside it preserves the old documents and tools byte for byte.
'''
write('docs/workflow.md', workflow)

evidence_header = '''# Report requirements and evidence

[Project guide](../README.md) · [Current progress](../status.md) · [All study findings](../report/findings.md)

This file maps requirements to sources and evidence. `status.md` owns completion and next actions. Existing CSV ledgers retain their original study scope and source-line provenance; historical paths can be resolved through the [cleanup map](../archives/working_materials/10_navigation_cleanup/layout_manifest.json) and its preserved `before/` snapshot.

## Report requirements

| Requirement | Main explanation / evidence | Writing state |
|---|---|---|
| 1. Kernel and dependence | [Design](design.md), `include/p2.h`, `src/p2.cpp`. | Written. |
| 2. Peak and instruction limits | [Register model](design.md#register-tiles), [loop control](design.md#loop-control), `evidence/broadwell_instructions.json`. | Written with explicit unmeasured frequency/branch limits. |
| 3. Implementation, registers, cleanup | [Code map and proof](design.md), `results/processed/native_assembly_review.csv`. | Written; tested scope is preserved. |
| 4. Layout and memory | [Direct-layout proof](design.md#direct-layout-proof), [full matrix](../report/findings.md#full-alignment-matrix). | Primary LaTeX needs newer study reconciliation. |
| 5. Measurements and interpretation | [Findings](../report/findings.md), `results/processed/`, preserved returned studies. | R1–R3 remain open; timing limits and the diagnostic need incorporation. |
| Final submission | [Resources](../resources/README.md), status tasks R4–R6. | Package is not marked ready; rehearsal and hand-in are separate. |

## Detailed maps

| File | Purpose |
|---|---|
| [claim_experiment_map.csv](claim_experiment_map.csv) | Authored claim ledger behind the table below. |
| [core_code_changes.csv](core_code_changes.csv) | Original controlled implementation comparisons. |
| [native_artifact_index.csv](native_artifact_index.csv) | Exact original-study artifact identities. |
| [tile_design_space.csv](tile_design_space.csv) | Calculated source tile/register space. |
| [technical_report_statement_map.csv](technical_report_statement_map.csv) | Alternate technical-report statements and evidence. |
| [technical_report_line_map.csv](technical_report_line_map.csv) | Rendered alternate-report line provenance. |
| [plain_report_line_map.csv](plain_report_line_map.csv) | Supporting plain-language report line provenance. |

## Claim ledger

The ledger below covers the original study through the full alignment matrix. The newer returned diagnostic is separately recorded in [findings](../report/findings.md#process-shift-diagnostic) and status Step 21; it does not replace official estimates or resolve all process shifts.

'''
claims = list(csv.DictReader((R / 'docs/claim_experiment_map.csv').open()))
ledger = '| Claim | Code experiment or proof | Available support / scope | Missing evidence |\n|---|---|---|---|\n'
for c in claims:
    ledger += '| ' + ' | '.join([c['claim_id'] + ' ' + c['claim'], c['code_experiment'], c['observed_scope'], c['remaining_evidence']]) + ' |\n'
write('docs/evidence.md', evidence_header + replace_refs(ledger))

# Remove superseded live notes only after their exact originals and replacements exist.
keep = {'design.md', 'workflow.md', 'evidence.md', 'ECE_ALIGNMENT_RERUN.txt'}
for p in list((R / 'docs').iterdir()):
    if p.is_file() and p.suffix != '.csv' and p.name not in keep:
        assert (B / 'docs' / p.name).is_file()
        consolidated.setdefault('docs/' + p.name, mapping.get('docs/' + p.name, 'archives/working_materials/10_navigation_cleanup/before/docs/' + p.name))
        p.unlink()

# Update only live filesystem dependencies. Fingerprinted timing helpers stay exact.
for folder in ['tools', 'report']:
    for p in (R / folder).glob('*'):
        if p.suffix not in {'.py', '.mjs', '.sh'}: continue
        if p.name == 'write_study_docs.py': continue
        t = p.read_text(); original = t
        for root in ['R', 'ROOT']:
            t = t.replace(root + "/'figures/", root + "/'report/generated/figures/")
            t = t.replace(root + "/'figures'", root + "/'report/generated/figures'")
            t = t.replace(root + "/'output/", root + "/'report/generated/")
        t = t.replace("'output/slides/", "'report/generated/slides/")
        t = t.replace("ROOT/'recovery/resume_alignment.py'", "ROOT/'archives/experiments/04_alignment_smoke/preparation/recovery/resume_alignment.py'")
        if p.name == 'run_suite.py':
            t = t.replace("arcname=str(folder.relative_to(R))", "arcname='figures' if folder == R/'report/generated/figures' else str(folder.relative_to(R))")
        if p.name == 'analyze_collected.py':
            t = t.replace("    for f in (B/'figures').iterdir():", "    (R/'report/generated/figures').mkdir(parents=True, exist_ok=True)\n    for f in (B/'figures').iterdir():")
        if t != original: p.write_text(t)

# The ledger generator must keep producing the consolidated guide.
p = R / 'tools/write_study_docs.py'
t = p.read_text()
start, end = t.index('md=['), t.index('\n# One source line')
replacement = 'md=' + repr((evidence_header + '| Claim | Code experiment or proof | Available support / scope | Missing evidence |\n|---|---|---|---|').splitlines()) + '\n'
replacement += "for c in claims:md.append('| '+c['claim_id']+' '+c['claim']+' | '+c['code_experiment']+' | '+c['observed_scope']+' | '+c['remaining_evidence']+' |')\n"
replacement += 'references=' + repr(mapping) + '\n'
replacement += "text='\\n'.join(md)+'\\n'\nfor old,new in sorted(references.items(),key=lambda item:-len(item[0])):text=text.replace(old,new)\n(R/'docs/evidence.md').write_text(text)"
t = t[:start] + replacement + t[end:]
p.write_text(t)

readme = '''# YOLOv8n 1×1 convolution

This project implements and studies a batch-one FP32 Conv+bias kernel on an Intel Broadwell CPU. Start here; use [status.md](status.md) for the current progress and remaining work.

## Open the file you need

| I want to… | Go to |
|---|---|
| See what is done and what remains | [status.md](status.md). |
| Edit the required report | [report/report.tex](report/report.tex). |
| Edit the separate calculations | [report/calculations.tex](report/calculations.tex). |
| Work on slides | [report/create_deck_content.py](report/create_deck_content.py); [speaker notes](report/speaker_notes.txt). |
| Read results | [report/findings.md](report/findings.md), with a contents list for each study. |
| Understand the kernel | [docs/design.md](docs/design.md). |
| Build, export or review a returned run | [docs/workflow.md](docs/workflow.md). |
| Trace a report claim | [docs/evidence.md](docs/evidence.md). |
| Find the hand-in files | [resources/README.md](resources/README.md). |

## Folder map

```text
report/       Report.tex, calculations.tex, slide sources, findings
  generated/  PDFs, slides, plots and source export
docs/         Design, workflow, evidence map and reference tables
src/          Kernel implementation and memory checks
include/      Public kernel API
configs/      Variant definitions and frozen study configuration
tools/        Build, validation, analysis and export workflows
resources/    Curated hand-in copies and source packages
data/         Frozen tensors and model inputs
evidence/     Assignment, references and provenance
results/      Processed tables and historical compatibility links
archives/     Preserved studies and retired working material
```

The code folders follow standard C++ conventions. Large input/run trees are evidence and usually do not need browsing. [archives/README.md](archives/README.md) locates preserved experiments by purpose and step. Existing `results/`, `build` and `.idea` compatibility links remain available.

## Current state

The original study, full 35-shape alignment matrix and returned three-case diagnostic are complete and independently reviewed. Some timing comparisons remain variable. The primary LaTeX report, calculation supplement and slides still need reconciliation with the newest evidence; the hand-in package is **not marked ready**. Exact progress and next actions are recorded only in [status.md](status.md).

Generated report files now live together under `report/generated/`. Refresh hand-in copies with `python3 tools/refresh_resources.py` after checking edited sources and exports. Kernel experiments run only under the recorded ECE protocol; document maintenance does not require executing a kernel locally.

Older folder maps, checklists and handoffs are preserved in [the cleanup history](archives/working_materials/10_navigation_cleanup/before/). [The move/consolidation manifest](archives/working_materials/10_navigation_cleanup/layout_manifest.json) resolves previous names. The frozen alignment protocol retains its original path and bytes because it participates in experiment fingerprints. Project conventions remain in [AGENTS.md](AGENTS.md).
'''
write('README.md', readme.replace('Report.tex, calculations.tex', 'report.tex, calculations.tex'))

# Keep the numbered historical timeline, redirecting only its navigation links.
p = R / 'status.md'
t = p.read_text()
for old, new in sorted(mapping.items(), key=lambda x: -len(x[0])):
    t = t.replace(old, new)
p.write_text(t)

# Machine status values remain unchanged; update only relocated pointer strings.
p = R / 'completion.json'
t = p.read_text()
for old, new in sorted(mapping.items(), key=lambda x: -len(x[0])):
    t = t.replace(old, new)
p.write_text(t)

write('archives/working_materials/10_navigation_cleanup/layout_manifest.json', json.dumps({
    'date': '2026-10-30', 'timezone': 'America/Los_Angeles',
    'scope': 'Navigation and documentation consolidation only; no new scientific or submission status.',
    'moves': moves, 'consolidated': consolidated, 'references': mapping,
    'old_document_snapshot': 'archives/working_materials/10_navigation_cleanup/before',
    'protected_inventory': 'archives/working_materials/10_navigation_cleanup/protected_before.json',
}, indent=2))
shutil.copy2(__file__, A / 'consolidate.py')
print(f'Consolidated notes and moved {len(moves)} paths; frozen protocol/helpers preserved.')
