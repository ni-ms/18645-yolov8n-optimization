"""Recompute the unchanged-binary SiLU profile without loading target code."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics


def read(path):
    return json.loads(path.read_text())


def review(collection, destination):
    destination.mkdir(exist_ok=False)
    inventory = read(collection / "return_inventory.json")
    for name, expected in inventory["returned_sha256"].items():
        assert hashlib.sha256((collection / name).read_bytes()).hexdigest() == expected, name
    assert read(collection / "complete.json")["passed"]
    assert read(collection / "preservation.json")["passed"]
    plan = read(collection / "diagnostic_sources/plan.json")
    assert plan["kernel_sha256"] == "1c14bc927c62781b7486c2565f0440bead9ab5ed1656b7f0db0a373dc9f40c92"
    assert read(collection / "numerical_validation.json")["checks"] == 560
    assert read(collection / "activation_accuracy.json")["passed"]
    for name, count in [("guard_base", 24432), ("guard_fusion", 48864),
                        ("guard_base_san", 24432), ("guard_fusion_san", 48864)]:
        assert f"PASS: {count} candidate-library calls across 3053 shapes" in (collection / (name + ".log")).read_text()
    events = {row["name"]: row for row in plan["events"]}
    samples, groups = [], {}
    for repeat in range(1, 4):
        folder = collection / f"repeat-{repeat}"
        assert read(folder / "complete.json")["passed"]
        env = read(folder / "environment.json")
        assert env["affinity"] == [18] and env["kernel_sha256"] == plan["kernel_sha256"]
        assert env["counter_helper_sha256"] == plan["counter_helper_sha256"]
        accepted = {}
        for text in (folder / "samples.jsonl").read_text().splitlines():
            row = json.loads(text)
            assert row["repeat"] == repeat and row["event"] in events and row["slot"] in [0, 1]
            assert row["raw"] == events[row["event"]]["raw"]
            assert row["effective"][:10] == [0, 0, 0, 1, 4, row["raw"], 1, 1, 15, 3]
            assert len(set(row["effective"][10:])) == 3
            assert row["time_enabled"] > 0 and row["time_running"] / row["time_enabled"] >= .99
            assert row["calls"] > 0 and row["cycles"] > 0 and row["instructions"] > 0
            assert row["output_passed"] and row["accepted"] == (row["elapsed_ns"] >= 50_000_000)
            assert row["descheduling"] == (row["thread_cpu_ns"] / row["elapsed_ns"] < .98)
            if row["accepted"]:
                key = (row["round"], row["event"], row["name"], row["slot"])
                assert key not in accepted
                accepted[key] = row
                groups.setdefault((repeat, row["event"], row["name"], row["slot"]), []).append(row)
            samples.append(row)
        expected = {(round_, event, name, slot) for round_ in range(3) for event in events
                    for name in plan["operations"] for slot in range(2)}
        assert set(accepted) == expected
    medians = {}
    for key, group in groups.items():
        assert len(group) == 3
        medians[key] = {field: statistics.median(r[field] / r["calls"] for r in group)
                        for field in ["event_count", "cycles", "instructions"]}
    native = read(collection / "native_counter_summary.json")
    comparisons, absolute = {}, {}
    for event in events:
        comparisons[event], absolute[event] = {}, {}
        for name in plan["operations"]:
            absolute[event][name] = {field: [min(medians[rep, event, name, slot][field] for rep in range(1, 4) for slot in range(2)),
                                            max(medians[rep, event, name, slot][field] for rep in range(1, 4) for slot in range(2))]
                                    for field in ["event_count", "instructions", "cycles"]}
            if name == "exact91_separate":
                continue
            comparisons[event][name] = {}
            for reference in ["exact91_separate", "cached_separate"]:
                changes = {}
                for field in ["event_count", "instructions", "cycles"]:
                    ratios = [medians[rep, event, name, slot][field] / medians[rep, event, reference, slot][field] - 1
                              for rep in range(1, 4) for slot in range(2)]
                    changes[field] = [min(ratios), max(ratios)]
                comparisons[event][name][reference] = changes
            for field, native_field in [("event_count", "event_change_percent"), ("instructions", "instruction_change_percent")]:
                for value, saved in zip(comparisons[event][name]["exact91_separate"][field], native[event][name][native_field]):
                    assert math.isclose(100 * value, saved, rel_tol=1e-12, abs_tol=1e-12)
    summary = {
        "verified": True, "returned_hashes_checked": len(inventory["returned_sha256"]),
        "counter_records": sum(r["accepted"] for r in samples),
        "short_records_retained": sum(not r["accepted"] for r in samples),
        "descheduling_flagged": sum(r["descheduling"] for r in samples),
        "counter_groups": len(events), "condition_medians_recomputed": len(medians),
        "kernel_changed": False, "comparisons": comparisons, "absolute_counts_per_call": absolute,
        "scope": "Separate profiling frame on the exact existing binary; events overlap and do not partition time or replace the original timing results.",
        "assembly_inspected_locally": False, "native_code_loaded_locally": False,
    }
    assert summary["counter_records"] == 432 and len(medians) == 144
    (destination / "verification.json").write_text(json.dumps(summary, indent=2) + "\n")
    (destination / "condition_medians.json").write_text(json.dumps([dict(repeat=k[0], event=k[1], name=k[2], slot=k[3], **v) for k, v in medians.items()], indent=2) + "\n")
    print("Verified 432 counter records, 144 medians and all saved change ranges.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collection", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    review(args.collection, args.out)
