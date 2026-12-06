"""Archive allowlisted public C/C++/Python source for a read-only CPU review.

This does not build or execute target code, and excludes assembly sources.
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/analysis/public_cpu_code_review"
SOURCES = {
    "opencv/opencv": ("4.12.0", [
        "modules/dnn/src/layers/cpu_kernels/convolution.cpp",
        "modules/dnn/src/layers/cpu_kernels/conv_block.simd.hpp",
        "modules/dnn/src/net_impl_fuse.cpp",
        "modules/dnn/src/layers/convolution_layer.cpp",
    ]),
    "microsoft/onnxruntime": ("main", [
        "onnxruntime/core/mlas/lib/sgemm.cpp",
    ]),
    "google/XNNPACK": ("master", [
        "src/f32-gemm/avx-broadcast.c.in",
        "src/configs/gemm-config.c",
        "src/operators/convolution-nhwc.c",
    ]),
    "ultralytics/ultralytics": ("main", [
        "ultralytics/nn/modules/conv.py",
        "ultralytics/nn/modules/block.py",
        "ultralytics/nn/tasks.py",
        "ultralytics/cfg/models/v8/yolov8.yaml",
    ]),
}


def get(url):
    request = urllib.request.Request(url, headers={"User-Agent": "public-cpu-source-review"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def collect_repo(item):
    repo, (ref, paths) = item
    revision = json.loads(get(f"https://api.github.com/repos/{repo}/commits/{ref}"))["sha"]
    entries = []
    for path in paths:
        assert path.endswith((".c", ".cpp", ".hpp", ".py", ".c.in", ".yaml"))
        assert not any(part in path.lower() for part in ("disassembly", "/asm/", "/assembly/"))
        url = f"https://raw.githubusercontent.com/{repo}/{revision}/{path}"
        data = get(url)
        data.decode("utf-8")
        target = OUT / "sources" / repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(data)
        entries.append({
            "repository": repo, "requested_ref": ref, "revision": revision,
            "path": path, "source_url": url,
            "permalink": f"https://github.com/{repo}/blob/{revision}/{path}",
            "snapshot": str(target.relative_to(ROOT)),
            "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
        })
    return entries


def main():
    OUT.mkdir(parents=True, exist_ok=False)
    with ThreadPoolExecutor(max_workers=4) as pool:
        entries = [entry for group in pool.map(collect_repo, SOURCES.items()) for entry in group]
    manifest = {
        "review_local_date": "2026-10-30", "timezone": "America/Los_Angeles",
        "scope": "Public source inspection and offline arithmetic only; no new target experiment.",
        "assembly_downloaded_or_inspected": False, "target_kernel_executed": False,
        "files": entries,
    }
    (OUT / "source_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"files": len(entries), "repositories": list(SOURCES), "manifest": str(OUT / "source_manifest.json")}))


if __name__ == "__main__":
    main()
