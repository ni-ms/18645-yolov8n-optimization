# Local workspace, Git scope and project rules

## What Git tracks

[.gitignore](../.gitignore) is an allowlist: everything is ignored unless a rule names it, so new files stay out until added to the list. Tracked:

- **Code:** `code/openmp/` (Project 4), the retained sequential kernel (`code/optimized/` and its target under `code/.workspace/diagnostics/block_major_input_v1/`), `code/reference/` (original API, implementation and Python requirements) and `code/configs/`.
- **Run data:** `ece_results/` (Project 4 ECE006 runs: CSVs, logs, machine records, plots, and the Phase 1 analyses).
- **Reports:** `report/project4_final/` (source, PDF, figures and review notes), the milestone LaTeX sources, build scripts and `report/generated/` inputs, and the milestone PDFs and slides in `resources/`.
- **Guides:** `README.md`, `docs/`, `AGENTS.md`, `status.md`, and the folder READMEs. All other guides, plans, reviews and findings are in `docs/`; [INDEX.md](INDEX.md) lists every document and README.

Kept local only: `archives/`, datasets, course handouts (`project4.pdf`, `resources/assignment/`), teammates' files (`teammate_slides/`), source ZIPs, QA page renders, `code/tools/`, `code/experiments/`, build products, caches and editor settings. Links to those paths in the guides and in `status.md` work only in the full local workspace. Ignore rules do not remove a file that is already tracked.

## Local layout

The visible working folders are `report/`, `code/`, `resources/`, `ece_results/` and `archives/`. Every file from before the 1 November cleanup is kept. [Preservation verification](../archives/working_materials/20_simple_project_structure/verification.json) and the [old-to-new path map](../archives/working_materials/20_simple_project_structure/moves.json) document that cleanup. Superseded or duplicate files are moved into numbered steps under `archives/working_materials/` rather than deleted.

- The hidden `.project` link (to `code/.workspace`) resolves the paths used by historical records and workflows. Enter it before running a recorded legacy command.
- `build` and `.idea` are compatibility links. Keep them, and do not recurse through them (or `.project`) when making inventories.
- `report/*.pdf` are links to the hand-in copies in `resources/`.

## Refreshing hand-in copies

After editing report sources or exports, run from the project root (needs the local workspace):

```sh
python3 code/tools/refresh_resources.py
python3 code/tools/verify_project_layout.py
```

## Rules

- Target kernels are built and run on ECE only. Assembly generation, disassembly and inspection also happen on ECE only.
- Frozen inputs, original run contents, archive bytes and checksum sidecars are preserved. New runs or analyses are added beside old evidence, never over it.
- [status.md](../status.md) is the progress source of truth. [AGENTS.md](../AGENTS.md) has the full conventions.
