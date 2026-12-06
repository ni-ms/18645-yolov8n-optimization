# Report

## Current: Project 4 final phase → [project4_final/](project4_final/)

| Open | Edit / notes |
|---|---|
| [final_1x1.pdf](project4_final/final_1x1.pdf): the 1×1 sections in IEEE format (3 pages; not yet merged into the team report) | [final_1x1.tex](project4_final/final_1x1.tex) and [figures/](project4_final/figures/) (run C plots) |
| [Review, 3 Dec 2026](../docs/project4/REVIEW_2026-12-03.md): requirement checklist, logic issues and office-hours questions | Requirements: [project4.pdf](../project4.pdf); progress: [PROJECT4_STATUS.md](../docs/PROJECT4_STATUS.md) |

Build from inside `project4_final/`. The figure paths are relative, and the build needs `IEEEtran.cls`, which isn't installed on this Mac. For a local preview, run `pdflatex '\def\localbuild{}\input{final_1x1}'`. The compiled PDF is tracked in Git. Code and the zip README are in [../code/openmp/](../code/openmp/); the ECE run data is in [../ece_results/](../ece_results/).

## Earlier: Project 2/3 milestone report (frozen; files stay at this level)

These files stay at their original paths because `code/tools/refresh_resources.py`, `resources/manifest.json` and many historical `status.md` links point to them. Don't move them.

| Open | Edit |
|---|---|
| [Milestone report](report.pdf) (4 pages, 18 assignment questions) | [report.tex](report.tex) |
| [Detailed companion](report_detailed.pdf) (9 pages) | [report_detailed.tex](report_detailed.tex) |
| [Calculations](calculations.pdf) (25 pages) | [calculations.tex](calculations.tex) |
| [Milestone presentation](../resources/submission/presentation.pptx) | [create_deck_content.py](create_deck_content.py), [build_slides.mjs](build_slides.mjs), [speaker_notes.txt](speaker_notes.txt), [deck_content.json](deck_content.json) |

Supporting files:
- [findings.md](../docs/findings.md) holds every scientific finding and its evidence.
- `build_report.py`, `make_correctness_figure.py`, `cycle_computations.json`, `report_statements.json` and `report_plain_language.txt` are inputs to the milestone build.
- `generated/` contains the compiled milestone PDFs, figures, exact source excerpts, graph data and provenance.
- The PDF links above open the hand-in copies in `resources/`.

To update the milestone, edit its sources, compile LaTeX from this folder, then run `python3 code/tools/refresh_resources.py` from the project root.
