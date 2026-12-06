"""Build a compact metrics table from preserved matched conditions; no target work."""

import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import median


ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "report/generated/succinct"
POINTS = FOLDER / "matched_points.csv"
SUMMARY = FOLDER / "shape_summary.csv"
TABLE = FOLDER / "performance_metrics_table.tex"
RECORD = FOLDER / "performance_metrics_table.json"


def close(actual, expected):
    assert math.isclose(float(actual), float(expected), rel_tol=1e-12, abs_tol=1e-10)


def build():
    with POINTS.open(newline="") as stream:
        points = list(csv.DictReader(stream))
    with SUMMARY.open(newline="") as stream:
        summary = list(csv.DictReader(stream))
    assert len(points) == 30 and len(summary) == 5
    assert len({row["run"] for row in points}) == 1
    labels = {
        "frozen_working_baseline": (r"Main $6\times16$", "Main 6x16 (Block16)"),
        "frozen_compact_best": (r"Packed16 $5\times16$", "Packed16 5x16"),
        "frozen_layout_best": (r"Direct $5\times16$", "Direct 5x16"),
        "frozen_90_reference": (r"Padded64 $5\times16$", "Padded64 5x16"),
    }
    lines = [
        r"\begin{tabular}{@{}llrrrrrr@{}}",
        r"\toprule",
        r"Shape C/S/O & My version & \multicolumn{3}{c}{OpenCV 4.12.0} & \multicolumn{3}{c}{My implementation}\\",
        r"\cmidrule(lr){3-5}\cmidrule(lr){6-8}",
        r" & & M cycles & FLOP/cycle & Peak \% & M cycles & FLOP/cycle & Peak \%\\\midrule",
    ]
    entries = []
    for shape in summary:
        group = [row for row in points if row["case_id"] == shape["case_id"]]
        assert len(group) == 6
        assert {(row["process"], row["input_slot"]) for row in group} == {
            (str(process), str(slot)) for process in (1, 2, 3) for slot in (0, 1)
        }
        assert all(row["input_offset"] == row["output_offset"] == "0" for row in group)
        assert all(row["candidate"] == shape["candidate"] for row in group)
        useful_flop = 2 * int(shape["C"]) * int(shape["S"]) * int(shape["O"])
        entry = {key: shape[key] for key in ("case_id", "C", "S", "O", "candidate", "candidate_label")}
        entry["source_candidate_label"] = entry["candidate_label"]
        entry["candidate_label"] = labels[shape["candidate"]][1]
        values = []
        for prefix in ("opencv", "candidate"):
            cycles, throughputs, peaks = [], [], []
            for row in group:
                close(row["useful_flop"], useful_flop)
                cycle = float(row[prefix + "_user_cycles"])
                throughput = useful_flop / cycle
                peak = 100 * throughput / 32
                close(row[prefix + "_peak_percent"], peak)
                cycles.append(cycle)
                throughputs.append(throughput)
                peaks.append(peak)
            close(median(peaks), shape[prefix + "_peak_percent_median"])
            metrics = {
                "million_core_cycles_per_call": median(cycles) / 1e6,
                "useful_flop_per_core_cycle": median(throughputs),
                "peak_percent": median(peaks),
            }
            entry[prefix] = metrics
            values.extend([
                f"{metrics['million_core_cycles_per_call']:.3f}",
                f"{metrics['useful_flop_per_core_cycle']:.2f}",
                f"{metrics['peak_percent']:.2f}",
            ])
        dimensions = "/".join(shape[key] for key in ("C", "S", "O"))
        lines.append(" & ".join([dimensions, labels[shape["candidate"]][0], *values]) + r"\\")
        entries.append(entry)
    lines.extend([r"\bottomrule", r"\end{tabular}"])
    TABLE.write_text("\n".join(lines) + "\n")
    record = {
        "study": points[0]["run"],
        "scope": "Conv+bias complete public calls; named descriptive per-shape selections",
        "aggregation": "Compute each condition's useful FLOP/cycle and peak first; independently take each column's median across six process/backing medians.",
        "matched_pairs_checked": len(points),
        "peak_values_recomputed": 2 * len(points),
        "summary_metrics": 6 * len(entries),
        "input_sha256": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in (POINTS, SUMMARY)},
        "table_sha256": hashlib.sha256(TABLE.read_bytes()).hexdigest(),
        "rows": entries,
        "new_native_measurements": 0,
        "figures_changed": False,
    }
    RECORD.write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    build()
