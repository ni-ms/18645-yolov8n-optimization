"""Independently reconcile an assembly-free ECE Conv+bias+SiLU collection."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def review(collection, output):
    output.mkdir(parents=True, exist_ok=False)
    inventory = read(collection / "return_inventory.json")
    for name, expected in inventory["returned_sha256"].items():
        path = collection / name
        assert path.is_file() and digest(path) == expected, name
    assert read(collection / "complete.json")["passed"]
    assert read(collection / "preservation.json")["passed"]
    source = collection / "diagnostic_sources"
    manifest = read(source / "source_manifest.json")
    for name, expected in manifest.items():
        assert digest(source / name) == expected, name
    plan = read(source / "plan.json")
    assert plan["baseline"]["sha256"] == "533ab30d7c4b445e807a8ff0a6a9ed283512cc332b19fc326b574accc8c621c1"
    identity = read(collection / "build/identity.json")
    assert inventory["retained_on_ECE_sha256"]["build/libpanel5_candidate.so"] == identity["library"]
    for suffix in ["", "_san"]:
        for kind, calls in [("base", 24432), ("fusion", 48864)]:
            text = (collection / f"build/guard_{kind}{suffix}.log").read_text()
            assert f"PASS: {calls} candidate-library calls across 3053 shapes" in text
    activation = read(collection / "activation_accuracy.json")
    assert activation["passed"] and activation["max_scaled"] <= 1
    validation = read(collection / "numerical_validation.json")
    assert validation["passed"] and validation["checks"] == 560 and validation["captures"] == 35
    numerical = lines(collection / "numerics.jsonl")
    assert len(numerical) == 560
    assert all(row["FP64"]["passed"] and row["bitwise_separate"] and row["conv_bitwise_frozen"] for row in numerical)
    all_samples, all_checks, medians = [], [], []
    names = plan["operations"]
    assert len(names) == 6 and len(set(names)) == 6
    states = [(0, 0), (1, 0), (0, 16)]
    for repeat in range(1, 4):
        folder = collection / f"repeat-{repeat}"
        assert read(folder / "complete.json")["passed"]
        environment = read(folder / "environment.json")
        assert environment["affinity"] == [18]
        assert environment["candidate_sha256"] == identity["library"]
        assert environment["exact91_sha256"] == plan["baseline"]["sha256"]
        assert environment["historical90_sha256"] == plan["historical90"]["sha256"]
        samples = lines(folder / "samples.jsonl")
        checks = lines(folder / "checks.jsonl")
        assert len(checks) == 354 and all(row["passed"] for row in checks)
        all_checks.extend(checks)
        expected = {
            (round_, role, name, slot, offset)
            for round_ in range(7)
            for role in ["anchor_before", "grid", "anchor_after"]
            for name in (names if role == "grid" else ["exact91_separate"])
            for slot, offset in states
        }
        accepted = {}
        for row in samples:
            assert row["repeat"] == repeat
            key = (row["round"], row["role"], row["name"], row["slot"], row["offset"])
            assert key in expected and row["iterations"] > 0
            assert row["user_cycles"] > 0 and row["counter_running_ratio"] >= .99
            assert row["accepted"] == (row["elapsed_ns"] >= 50_000_000)
            assert math.isfinite(row["cpu_elapsed_ratio"])
            if row["accepted"]:
                assert key not in accepted, key
                accepted[key] = row
        assert set(accepted) == expected
        for name in names:
            for slot, offset in states:
                group = [accepted[round_, "grid", name, slot, offset] for round_ in range(7)]
                medians.append({
                    "repeat": repeat, "name": name, "slot": slot, "offset": offset,
                    "cycles": statistics.median(row["user_cycles"] / row["iterations"] for row in group),
                    "ns": statistics.median(row["elapsed_ns"] / row["iterations"] for row in group),
                })
        all_samples.extend(samples)
    with (collection / "condition_medians.csv").open() as stream:
        recorded = list(csv.DictReader(stream))
    recorded = {(int(r["repeat"]), r["name"], int(r["slot"]), int(r["offset"])): r for r in recorded}
    assert len(recorded) == len(medians) == 54
    lookup = {}
    for row in medians:
        key = (row["repeat"], row["name"], row["slot"], row["offset"])
        assert math.isclose(row["cycles"], float(recorded[key]["cycles"]), rel_tol=1e-14)
        assert math.isclose(row["ns"], float(recorded[key]["ns"]), rel_tol=1e-14)
        lookup[key] = row
    with (output / "condition_medians.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(medians[0]))
        writer.writeheader()
        writer.writerows(sorted(medians, key=lambda r: (r["repeat"], r["name"], r["slot"], r["offset"])))
    paired = []
    for repeat in range(1, 4):
        for slot in [0, 1]:
            exact = lookup[repeat, "exact91_separate", slot, 0]
            cached = lookup[repeat, "cached_separate", slot, 0]
            for name in names:
                item = lookup[repeat, name, slot, 0]
                paired.append({
                    "repeat": repeat, "slot": slot, "name": name,
                    "cycles": item["cycles"], "microseconds": item["ns"] / 1000,
                    "cycle_change_vs_exact91": item["cycles"] / exact["cycles"] - 1,
                    "cycle_change_vs_cached": item["cycles"] / cached["cycles"] - 1,
                    "elapsed_speedup_vs_exact91": exact["ns"] / item["ns"],
                })
    native_pairs = read(collection / "paired_comparison.json")
    assert len(native_pairs) == 30
    paired_lookup = {(r["repeat"], r["slot"], r["name"]): r for r in paired}
    for row in native_pairs:
        own = paired_lookup[row["repeat"], row["slot"], row["name"]]
        for field in ["cycles", "cycle_change_vs_exact91", "cycle_change_vs_cached"]:
            assert math.isclose(own[field], row[field], rel_tol=1e-13, abs_tol=1e-14)
        assert math.isclose(own["microseconds"] * 1000, row["ns"], rel_tol=1e-13)
        assert math.isclose(own["elapsed_speedup_vs_exact91"], row["time_speedup_vs_exact91"], rel_tol=1e-13)
    write(output / "paired_comparison.json", paired)
    summaries = {}
    for name in names:
        chosen = [r for r in paired if r["name"] == name]
        summaries[name] = {
            "cycles_range": [min(r["cycles"] for r in chosen), max(r["cycles"] for r in chosen)],
            "microseconds_range": [min(r["microseconds"] for r in chosen), max(r["microseconds"] for r in chosen)],
            "median_microseconds": statistics.median(r["microseconds"] for r in chosen),
            "cycle_change_vs_exact91_range": [min(r["cycle_change_vs_exact91"] for r in chosen), max(r["cycle_change_vs_exact91"] for r in chosen)],
            "cycle_change_vs_cached_range": [min(r["cycle_change_vs_cached"] for r in chosen), max(r["cycle_change_vs_cached"] for r in chosen)],
            "elapsed_speedup_vs_exact91_range": [min(r["elapsed_speedup_vs_exact91"] for r in chosen), max(r["elapsed_speedup_vs_exact91"] for r in chosen)],
        }
    native_outcome = read(collection / "outcome.json")
    for name in names:
        for a, b in zip(summaries[name]["cycles_range"], native_outcome["summaries"][name]["cycles_range"]):
            assert math.isclose(a, b, rel_tol=1e-13)
        for a, b in zip(summaries[name]["microseconds_range"], native_outcome["summaries"][name]["ns_range"]):
            assert math.isclose(a * 1000, b, rel_tol=1e-13)
    decisions = {}
    for name in ["fused_m6", "fused_m5"]:
        observations = [r for r in paired if r["name"] == name]
        cells_win = all(r["cycle_change_vs_exact91"] < 0 and r["cycle_change_vs_cached"] < 0 for r in observations)
        contrasts = []
        for reference in ["exact91_separate", "cached_separate"]:
            for slot in [0, 1]:
                a = [lookup[rep, reference, slot, 0]["cycles"] for rep in range(1, 4)]
                b = [lookup[rep, name, slot, 0]["cycles"] for rep in range(1, 4)]
                ma, mb = statistics.median(a), statistics.median(b)
                ra, rb = (max(a) - min(a)) / ma, (max(b) - min(b)) / mb
                gap = ma / mb - 1
                contrasts.append({"reference": reference, "slot": slot, "reference_relative_process_range": ra,
                                  "candidate_relative_process_range": rb, "ratio_gap": gap,
                                  "threshold": max(.02, ra, rb), "descriptively_separated": gap > max(.02, ra, rb)})
        decisions[name] = {"all_six_aligned_cells_win_against_both": cells_win,
                           "all_backing_contrasts_descriptively_separated": all(r["descriptively_separated"] for r in contrasts),
                           "contrasts": contrasts}
    result = {
        "verified": True, "source_files_checked": len(manifest),
        "returned_files_checked": len(inventory["returned_sha256"]),
        "accepted_batches": sum(r["accepted"] for r in all_samples),
        "short_batches_retained": sum(not r["accepted"] for r in all_samples),
        "output_checks": len(all_checks), "numerical_checks": len(numerical),
        "activation_accuracy": activation, "native_paired_ratios_recomputed": len(native_pairs),
        "native_condition_medians_recomputed": len(medians),
        "descheduling_flagged_records": sum(r["cpu_elapsed_ratio"] < .98 for r in all_samples),
        "minimum_cpu_elapsed_ratio": min(r["cpu_elapsed_ratio"] for r in all_samples),
        "summaries": summaries, "decisions": decisions,
        "scope": "Complete primary C256/S400/O256 Conv+bias+identical finite-FP32 SiLU sequences; no detector substitution, full-five result, baseline promotion or Conv-only95% claim.",
        "raw_assembly_read": False, "native_libraries_loaded_locally": False,
    }
    assert result["accepted_batches"] == 504 and result["output_checks"] == 1062
    write(output / "verification.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collection", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    review(args.collection, args.out)
