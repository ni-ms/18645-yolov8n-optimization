#!/usr/bin/env python3
"""Read frozen graph metadata and check a proposed layout's integer addresses.

This standard-library analysis does not import or execute a convolution, native
library, ONNX runtime, compiler or assembly tool. It is not a target experiment.
The small wire reader only extracts metadata using ONNX's published schema:
https://github.com/onnx/onnx/blob/v1.16.2/onnx/onnx.proto
It is not a general ONNX checker or shape-inference implementation.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def varint(buf, pos):
    value = 0
    for shift in range(0, 70, 7):
        if pos >= len(buf):
            raise ValueError("truncated protobuf varint")
        byte = buf[pos]
        pos += 1
        value |= (byte & 127) << shift
        if byte < 128:
            return value, pos
    raise ValueError("oversized protobuf varint")


def fields(buf):
    buf, pos = memoryview(buf), 0
    while pos < len(buf):
        tag, pos = varint(buf, pos)
        number, wire = tag >> 3, tag & 7
        if number == 0:
            raise ValueError("invalid protobuf field number")
        if wire == 0:
            value, pos = varint(buf, pos)
        elif wire in (1, 5):
            size = 8 if wire == 1 else 4
            value, pos = buf[pos:pos + size], pos + size
        elif wire == 2:
            size, pos = varint(buf, pos)
            value, pos = buf[pos:pos + size], pos + size
        else:
            raise ValueError(f"unsupported protobuf wire type {wire}")
        if pos > len(buf):
            raise ValueError("truncated protobuf field")
        yield number, wire, value


def values(buf, number):
    return [v for n, _, v in fields(buf) if n == number]


def first(buf, number):
    result = values(buf, number)
    return result[0] if result else None


def string(buf, number):
    value = first(buf, number)
    return bytes(value).decode("utf-8") if value is not None else ""


def integers(buf, number):
    result = []
    for n, wire, value in fields(buf):
        if n != number:
            continue
        if wire == 0:
            result.append(value)
        elif wire == 2:
            pos = 0
            while pos < len(value):
                item, pos = varint(value, pos)
                result.append(item)
        else:
            raise ValueError("unexpected integer encoding")
    return [x - (1 << 64) if x >= 1 << 63 else x for x in result]


def graph(path):
    model = path.read_bytes()
    payload = first(model, 7)  # ModelProto.graph
    if payload is None:
        raise ValueError("model has no graph")
    nodes, shapes, weight_shapes = [], {}, {}
    for field, _, value in fields(payload):
        if field == 1:  # GraphProto.node
            attrs = {}
            for attr in values(value, 5):
                kind = first(attr, 20)
                if kind == 2:
                    attrs[string(attr, 1)] = integers(attr, 3)[0]
                elif kind == 7:
                    attrs[string(attr, 1)] = integers(attr, 8)
                elif kind == 3:
                    attrs[string(attr, 1)] = string(attr, 4)
            nodes.append({
                "name": string(value, 3), "op": string(value, 4),
                "inputs": [bytes(x).decode() for x in values(value, 1)],
                "outputs": [bytes(x).decode() for x in values(value, 2)],
                "attributes": attrs,
            })
        elif field == 5:  # TensorProto initializer: metadata only
            weight_shapes[string(value, 8)] = integers(value, 1)
        elif field in (11, 12, 13):
            typ = first(value, 2)  # ValueInfoProto.type
            tensor = first(typ, 1) if typ is not None else None
            shape = first(tensor, 2) if tensor is not None else None
            if shape is not None:
                shapes[string(value, 1)] = [
                    first(dim, 1) for dim in values(shape, 1)
                ]
    return nodes, shapes, weight_shapes


def address_checks():
    checks = {}
    # Compare a persistent block with the *existing* per-panel scratch mapping.
    count = 0
    for s in range(400):
        p0, local = (s // 64) * 64, s % 64
        for c in range(256):
            persistent = (s // 16) * 256 * 16 + c * 16 + s % 16
            scratch = (local // 16) * 256 * 16 + c * 16 + local % 16
            assert persistent == (p0 // 16) * 256 * 16 + scratch
            count += 1
    checks["primary_existing_pack_correspondence_addresses"] = count
    # Exhaustively check inversion, valid-lane coverage and allocation bounds on
    # odd channels and partial blocks, without running any numerical kernel.
    count = 0
    for channels, spatial in ((1, 1), (3, 15), (7, 17), (13, 100), (256, 400)):
        seen = set()
        for s in range(spatial):
            for c in range(channels):
                index = (s // 16) * channels * 16 + c * 16 + s % 16
                assert index < ((spatial + 15) // 16) * channels * 16
                b, rem = divmod(index, channels * 16)
                recovered_c, lane = divmod(rem, 16)
                assert (recovered_c, b * 16 + lane) == (c, s)
                assert index not in seen
                seen.add(index)
                count += 1
    checks["inverse_bounds_injectivity_addresses"] = count
    # A channel slice needs its parent's block pitch, not a compact child pitch.
    parent_channels, offset, child_channels = 256, 128, 128
    correct = parent_channels * 16 + offset * 16
    incorrect = offset * 16 + child_channels * 16
    assert correct != incorrect
    checks["split_requires_parent_block_pitch"] = {
        "parent_channels": parent_channels, "child_channels": child_channels,
        "channel_offset": offset, "block1_correct_float_offset": correct,
        "block1_naive_compact_float_offset": incorrect,
    }
    # Producer views into a shared concat destination must cover it exactly.
    occupied = set()
    for block in range(3):
        for segment in range(3):
            for c in range(128):
                for lane in range(16):
                    view = block * 384 * 16 + segment * 128 * 16 + c * 16 + lane
                    assert view not in occupied
                    occupied.add(view)
    assert occupied == set(range(3 * 384 * 16))
    checks["concat_three_parent_pitched_views_covered_floats"] = len(occupied)
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError("preserve prior analysis; choose a new output")
    cases = json.loads((ROOT / "data/cases/cases.json").read_text())
    expected = {x["path"]: x["sha256"] for x in
                json.loads((ROOT / "evidence/models_asset.json").read_text())["files"]}
    previous = json.loads((ROOT / "evidence/graph_neighbors.json").read_text())
    models = []
    for resolution in (320, 640):
        path = ROOT / f"data/yolov8n-s{resolution}.onnx"
        assert digest(path) == expected[path.name]
        nodes, _, weights = graph(path)
        diagnostic = ROOT / f"data/cases/diagnostic-s{resolution}.onnx"
        diag_nodes, shapes, _ = graph(diagnostic)
        assert nodes == diag_nodes, "diagnostic changed graph nodes"
        producer = {out: n for n in nodes for out in n["outputs"]}
        consumers = defaultdict(list)
        for n in nodes:
            for inp in n["inputs"]:
                consumers[inp].append(n)
        by_name = {n["name"]: n for n in nodes}
        selected = [c for c in cases if c["resolution"] == resolution
                    and c["image_position"] == 1]
        assert len(selected) == 25
        rows = []
        for c in selected:
            n = by_name[c["layer_id"]]
            assert shapes[c["input_name"]] == c["input_shape"]
            assert weights[n["inputs"][1]] == c["weight_shape"]
            p = producer.get(n["inputs"][0])
            succ = consumers[n["outputs"][0]]
            muls = [x for x in succ if x["op"] == "Mul"]
            after = consumers[muls[0]["outputs"][0]] if muls else []
            C, H, W = c["input_shape"][1:]
            S, O = H * W, c["weight_shape"][0]
            rows.append({
                "layer": n["name"], "case_id": c["case_id"],
                "C": C, "S": S, "O": O, "activation": c["activation"],
                "producer": {"name": p["name"], "op": p["op"]} if p else None,
                "consumers": [{"name": x["name"], "op": x["op"]} for x in succ],
                "after_silu": [{"name": x["name"], "op": x["op"]} for x in after],
                "padded_S16": ((S + 15) // 16) * 16,
                "persistent_input_bytes": 4 * C * ((S + 15) // 16) * 16,
                "input_copy_logical_read_plus_write_bytes_if_packed": 8 * C * S,
            })
        if resolution == 320:
            for row, old in zip(rows, previous):
                assert {k: row[k] for k in ("layer", "producer", "consumers")} == {
                    k: old[k] for k in ("layer", "producer", "consumers")}
        models.append({
            "resolution": resolution, "model": str(path.relative_to(ROOT)),
            "model_sha256": digest(path),
            "diagnostic": str(diagnostic.relative_to(ROOT)),
            "diagnostic_sha256": digest(diagnostic),
            "node_count": len(nodes), "ops": dict(Counter(n["op"] for n in nodes)),
            "pointwise_producer_counts": dict(Counter(r["producer"]["op"] for r in rows)),
            "pointwise_cases": rows,
            "primary_neighborhood": [n for n in nodes if n["name"].startswith(
                ("/model.7/", "/model.8/", "/model.9/cv1/"))],
        })
    result = {
        "local_date": "2026-10-31 America/Los_Angeles",
        "state": "static_metadata_and_integer_address_analysis_only",
        "script_sha256": digest(Path(__file__)),
        "schema": "https://github.com/onnx/onnx/blob/v1.16.2/onnx/onnx.proto",
        "models": models, "address_checks": address_checks(),
        "scope": "Original hashes checked; diagnostic node topology and captured shapes checked. No shape inference, model execution, native kernel, compiler or assembly inspection.",
        "limits": "Address checks validate a proposed mathematical representation, not C++/ISA correctness or performance. Graph semantics do not identify actual backend materialization/fusion costs.",
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"output": str(args.out),
                      "models": [{"resolution": m["resolution"],
                                  "nodes": m["node_count"],
                                  "producers": m["pointwise_producer_counts"]} for m in models],
                      "address_checks": result["address_checks"]}, indent=2))


if __name__ == "__main__":
    main()
