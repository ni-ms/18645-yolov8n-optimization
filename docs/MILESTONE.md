# Milestone (Projects 2–3): sequential 1×1 convolution

**Open:** [report PDF](../report/report.pdf) · [optimized operator](../code/optimized/candidate.cpp) · [compute kernel](../code/optimized/fixed_tiles.h) · [code guide](../code/README.md) · [report guide](../report/README.md)

## Retained kernel

The retained primary kernel is **block-major input, variant 1 (`nt_block_major`)**. It was measured at **91.190–91.373% of arithmetic peak** in its original study and at **90.855–91.019%** in the latest separate remeasurement. [Its identity and scope](../code/configs/research_baseline.json) are frozen. It is the primary C256/S400/O256 research baseline. The five-shape report uses explicitly named selections for the other shapes.

`code/optimized` is a symbolic link into `code/.workspace/diagnostics/block_major_input_v1/`. Git tracks both the link and the kernel files it points to, so a fresh clone builds. The [code guide](../code/README.md) gives the source-only ECE build command and the source and library SHA-256 values.

## Reports

| Document | Source | PDF |
|---|---|---|
| Milestone report (4 pages, answers all 18 assignment questions) | [report.tex](../report/report.tex) | [report.pdf](../resources/submission/report.pdf) |
| Detailed companion (9 pages) | [report_detailed.tex](../report/report_detailed.tex) | [report_detailed.pdf](../resources/supporting/report_detailed.pdf) |
| Calculations (25 pages) | [calculations.tex](../report/calculations.tex) | [calculations.pdf](../resources/supporting/calculations.pdf) |
| Milestone presentation | [create_deck_content.py](../report/create_deck_content.py), [build_slides.mjs](../report/build_slides.mjs) | [presentation.pptx](../resources/submission/presentation.pptx) |

The LaTeX sources include figures, tables and exact code listings from `report/generated/{current91,latest,succinct}/`; those are tracked. [findings.md](../report/findings.md) holds every scientific finding with its evidence. Presentation reconciliation, rehearsal and hand-in were still open at the last milestone update; [status.md](../status.md) is the full timeline.

Earlier experiments, raw results and rejected candidates are kept in the local `archives/` folder and are not in Git (see [WORKSPACE.md](WORKSPACE.md)).
