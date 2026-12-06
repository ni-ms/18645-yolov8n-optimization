"""Offline public-source review and matched-table arithmetic; no target code runs."""
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/analysis/public_cpu_code_review"
STUDY = ROOT / "archives/experiments/36_lean_copy_compute_overlap/lean-overlap-v2-summary-export-20261031T065257Z"
RUN = "lean-overlap-v2-run-20261031T064427Z-3832376-1f435846"
CSV = STUDY / "analysis" / RUN / "offline-review/condition_medians.csv"
CHOICES = [
    ("s640-i001-n074", (256, 400, 256), "frozen_store_previous"),
    ("s320-i001-n121", (192, 1600, 64), "frozen_compact_best"),
    ("s640-i001-n096", (512, 400, 256), "frozen_compact_best"),
    ("s320-i001-n199", (80, 400, 80), "frozen_layout_best"),
    ("s320-i001-n086", (384, 100, 256), "frozen_store_previous"),
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    manifest = json.loads((OUT / "source_manifest.json").read_text())
    assert len(manifest["files"]) == 12
    for source in manifest["files"]:
        assert sha(ROOT / source["snapshot"]) == source["sha256"]
    verification = json.loads((STUDY / "verification.json").read_text())
    assert verification["passed"]
    native_csv = STUDY / "collected/results/raw" / RUN / "analysis/condition_medians.csv"
    assert CSV.read_bytes() == native_csv.read_bytes()
    rows = [r for r in csv.DictReader(CSV.open()) if r["role"] == "grid" and r["input_offset"] == "0"]
    index = {(r["repeat"], r["case_id"], r["variant"], r["input_slot"]): r for r in rows}
    assert len(index) == len(rows)
    comparisons = []
    for case, shape, variant in CHOICES:
        pairs = []
        for repeat in ("1", "2", "3"):
            for slot in ("0", "1"):
                baseline = index[repeat, case, "opencv_4.12", slot]
                candidate = index[repeat, case, variant, slot]
                pairs.append({
                    "repeat": int(repeat), "aligned_input_slot": int(slot),
                    "baseline_ns": float(baseline["median_ns"]),
                    "candidate_ns": float(candidate["median_ns"]),
                    "elapsed_speedup": float(baseline["median_ns"]) / float(candidate["median_ns"]),
                    "user_cycle_speedup": float(baseline["median_user_cycles"]) / float(candidate["median_user_cycles"]),
                    "candidate_peak_fraction": float(candidate["peak_fraction"]),
                })
        comparisons.append({
            "case_id": case, "C_S_O": shape, "candidate_variant": variant,
            "choice_basis": "Retained algorithms chosen before this review; primary uses exact frozen streaming winner, not the newly selected prefetch frame.",
            "pairs": pairs,
            "elapsed_speedup_range": [min(p["elapsed_speedup"] for p in pairs), max(p["elapsed_speedup"] for p in pairs)],
            "user_cycle_speedup_range": [min(p["user_cycle_speedup"] for p in pairs), max(p["user_cycle_speedup"] for p in pairs)],
            "candidate_peak_fraction_range": [min(p["candidate_peak_fraction"] for p in pairs), max(p["candidate_peak_fraction"] for p in pairs)],
        })
    analysis = {
        "local_date": "2026-10-30", "timezone": "America/Los_Angeles",
        "state": "Public source analyzed; existing matched medians recalculated; optimization hypotheses only.",
        "source_manifest": str((OUT / "source_manifest.json").relative_to(ROOT)),
        "sources": [{k: s[k] for k in ("repository", "revision", "path", "permalink", "sha256")} for s in manifest["files"]],
        "measurement_input": {"run": RUN, "csv": str(CSV.relative_to(ROOT)), "sha256": sha(CSV), "independent_verification": str((STUDY / "verification.json").relative_to(ROOT))},
        "matched_comparisons": comparisons,
        "comparison_limits": [
            "One completed full-five study, six aligned process/backing pairs per shape; ratios of medians are descriptive ranges, not confidence intervals.",
            "OpenCV 4.12.0 setInput+forward versus candidate preallocated public call; recurring candidate copies, cleanup and fence are included.",
            "This establishes isolated public-call speedups against this OpenCV build, not pure-microkernel attribution, every-shape superiority, or integrated YOLOv8 speedup.",
            "No favorable cells are pooled across studies. Original policy and official estimates remain unchanged.",
        ],
        "single_core": {
            "arithmetic_peak_FP32_FLOP_per_cycle": 32,
            "target95_FP32_FLOP_per_cycle": 30.4,
            "primary_FLOPs": 52428800,
            "arithmetic_ideal_cycles": 1638400,
            "target95_cycles": 52428800 / 32 / 0.95,
            "target95_budget_above_arithmetic_ideal": 52428800 / 32 / 0.95 - 1638400,
            "conclusion": "The single-core execution model does not rule out 95% on this dense shape. Whole-public-call feasibility remains unproven; small/low-reuse shapes need separate limits.",
        },
        "public_code_findings": [
            {"id": "P1", "source": "opencv/opencv:conv_block.simd.hpp:25-117", "observed": "AVX float kernel uses 4 output channels by 24 spatial positions and twelve accumulators, with width branches and packed operands.", "implication": "The existing 6x16 candidate already uses a comparable twelve-accumulator outer-product design. 4x24 is already in the project inventory and is not a new optimization."},
            {"id": "P2", "source": "microsoft/onnxruntime:sgemm.cpp:MlasSgemmCopyPackB", "observed": "Packs sixteen-column blocks as contiguous K-by-16 panels, reused by the GEMM kernel; block strides adapt to matrix shape.", "hypothesis": "Pack the retained input as [spatial_block][C][16], keeping M6/U4/fullC, weights, ordered FMAs and output/fence policy fixed. One C256 block occupies 16 KiB; the current stride80 layout spans about 80 KiB per full panel. Packing all valid bytes remains charged. This changes address locality, not useful arithmetic or logical input bytes.", "priority": 1, "native_measured_here": False, "caution": "Prior small-panel and KC sweeps exist; this proposal specifically changes within-panel block-major storage. Smaller span does not establish cache residency or speedup."},
            {"id": "P3", "source": "google/XNNPACK:avx-broadcast.c.in and gemm-config.c", "observed": "C templates use vector accumulators, scalar broadcasts, contiguous packed vectors, min/max epilogues and bounded remainder stores. FMA3 dispatch includes 5x16 C kernels and names a 6x16 implementation; no assembly implementation was downloaded or inspected.", "implication": "Confirms that tile specialization, packed weights and epilogues are standard effective techniques already substantially present here. The bias/vector orientation differs; this is not a drop-in equivalent kernel."},
            {"id": "P4", "source": "ultralytics/ultralytics:conv.py:Conv and block.py:C2f", "observed": "Default Conv includes SiLU even after batchnorm folding; C2f concatenates intermediate tensors before its final pointwise Conv.", "hypothesis": "Where the deployed graph still materializes Concat, pack its source tensor segments directly into the consumer's input panel in channel order, avoiding a concatenated NCHW temporary. Separately test Conv+bias+SiLU epilogue fusion with the same activation semantics.", "priority": 2, "native_measured_here": False, "caution": "Captured cases already have batchnorm_folded=true. BN folding is not a new gain. SiLU/Concat integration expands the current identity-activation operator boundary and needs separate timing/accuracy validation."},
            {"id": "P5", "source": "opencv/opencv:net_impl_fuse.cpp:31-173 and 616-778; convolution_layer.cpp:setActivation", "observed": "OpenCV supports activation fusion and redirects eligible channel-Concat inputs into the final output buffer, eliminating the Concat layer under graph/consumer constraints.", "implication": "Inspect the actual ECE execution graph before counting activation passes or Concat traffic as available savings. Existing report traffic arithmetic is conditional logical opportunity, not observed extra traffic or a new improvement over OpenCV.", "priority": 2, "actual_graph_fusion_verified_here": False},
            {"id": "P6", "source": "google/XNNPACK:avx-broadcast.c.in:153-155; opencv/opencv:conv_block.simd.hpp:114-117; local graph_neighbors.json", "observed": "Reviewed public kernels use ordinary output stores; many local convolution outputs have immediate activation/consumer use.", "hypothesis": "Compare cached versus streaming stores over a real producer-consumer chain. An isolated-call streaming-store gain can trade away useful cache residency for the next operation.", "priority": 3, "native_measured_here": False, "caution": "Consumer-aware store policy is a hypothesis, not a recommendation to replace the frozen isolated-call winner."},
            {"id": "P7", "source": "ultralytics/ultralytics:block.py:DFL", "observed": "DFL uses softmax followed by a fixed weighted 1x1 reduction and reshapes/transposes; the local corpus includes the C16/O1 workload.", "hypothesis": "If full-network profiling makes DFL material, fuse softmax/weighted reduction and simplify layout handoffs. Its low arithmetic intensity and short reduction warrant a different objective from the dense primary's peak fraction.", "priority": 4, "native_measured_here": False, "caution": "Requires detector integration and numerical/detection validation; no gain predicted."},
        ],
        "amdahl_illustration_not_measurement": {"affected_runtime_fraction": 0.30, "isolated_speedup": 1.5, "network_speedup": 1 / (0.70 + 0.30 / 1.5)},
        "existing_overlap_result": "archives/experiments/36_lean_copy_compute_overlap/primary_overlap_pair.json",
        "next_action": "One separate ECE block-major input-layout experiment against the exact frozen primary, charging all recurring packing; separately audit actual full-network fusion and integrate a measured candidate before claiming YOLOv8 acceleration.",
        "new_native_execution": False, "assembly_downloaded_or_inspected": False,
        "kernel_or_policy_changed": False, "submission_status_changed": False,
    }
    target = ROOT / "docs/public_cpu_code_review.json"
    if target.exists():
        raise FileExistsError(target)
    target.write_text(json.dumps(analysis, indent=2) + "\n")
    protected = [ROOT / p for p in ["completion.json", "results/processed/measurement_status.json", "docs/optimization_20261030_summary.json", "report/report.tex", "report/calculations.tex"]]
    for folder in ["stall_store_v1", "lean_overlap_v2"]:
        manifest_path = ROOT / "diagnostics" / folder / "manifest.json"
        original = json.loads(manifest_path.read_text())["files"]
        for name, digest in original.items():
            source = manifest_path.parent / name
            assert sha(source) == digest
            protected.append(source)
        protected.append(manifest_path)
    (OUT / "review_verification.json").write_text(json.dumps({
        "passed": True, "public_source_hashes_verified": len(manifest["files"]),
        "matched_pairs_recalculated": 30, "native_and_independent_csv_identical": True,
        "analysis_sha256": sha(target),
        "protected_hashes_before_documentation_update": {str(p.relative_to(ROOT)): sha(p) for p in protected},
    }, indent=2) + "\n")
    print(json.dumps({"analysis": str(target), "paired_comparisons": 30, "public_sources": 12, "new_native_execution": False}))


if __name__ == "__main__":
    main()
