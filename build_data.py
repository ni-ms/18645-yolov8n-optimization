"""Embed the recorded experiment tables in the standalone HTML deliverable."""
import collections
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RAW = ROOT / 'results/collected/suite-target-20261029T024716Z/results/raw/suite-target-20261029T024716Z'
rows = list(csv.DictReader((ROOT / 'results/processed/performance.csv').open()))
cases = json.loads((ROOT / 'data/cases/cases.json').read_text())
if isinstance(cases, dict):
    cases = cases.get('cases', cases)
case_map = {c['case_id']: c for c in cases}
policy = json.loads((RAW / 'validation_100.json').read_text())['summary']['selected_variants_by_shape']
grouped = collections.defaultdict(dict)
for r in rows:
    grouped[r['case_id']][r['variant']] = r
shapes = []
for cid, variants in grouped.items():
    r = variants['opencv_4.12']
    selected = policy[r['shape_id']]
    a, b = variants[selected], variants['opencv_4.12']
    ta, tb = float(a['median_ns']), float(b['median_ns'])
    threshold = max(.02, float(a['relative_process_range']), float(b['relative_process_range']))
    decision = 'tie' if max(ta, tb) / min(ta, tb) - 1 <= threshold else 'ours' if ta < tb else 'opencv'
    public = [n for n, v in variants.items() if v['boundary'] == 'public' and n not in ['plain_cpp', 'opencv_4.12']]
    best = min(public, key=lambda n: float(variants[n]['median_ns']))
    direct = min((n for n in public if not n.startswith('packed')), key=lambda n: float(variants[n]['median_ns']))
    packed = min((n for n in public if n.startswith('packed')), key=lambda n: float(variants[n]['median_ns']))
    c = case_map[cid]
    shapes.append(dict(id=cid, shape=r['shape_id'], C=int(r['C']), S=int(r['S']), O=int(r['O']),
                       H=int(c['input_shape'][2]), W=int(c['input_shape'][3]), resolution=c['resolution'],
                       selected=selected, best=best, direct=direct, packed=packed, decision=decision,
                       threshold=round(threshold, 6), ratio=round(ta / tb, 6),
                       perf={n: dict(us=round(float(v['median_ns']) / 1000, 6),
                                     spread=round(float(v['relative_process_range']), 6),
                                     low=round(float(v['min_process_median_ns']) / 1000, 6),
                                     high=round(float(v['max_process_median_ns']) / 1000, 6),
                                     gflops=round(float(v['useful_GFLOPs']), 6),
                                     fpc=round(float(v['useful_flops_per_user_core_cycle']), 6) if v['useful_flops_per_user_core_cycle'] else None,
                                     boundary=v['boundary']) for n, v in variants.items()}))
counts = dict(collections.Counter(s['decision'] for s in shapes))
assert counts == {'ours': 10, 'tie': 9, 'opencv': 16}, counts
assert len(shapes) == 35
data = dict(run='suite-target-20261029T024716Z', performance_scope='Original three-process run; rankings conditional on observed placement',
            evidence_update='2026-10-29', followup_focused_ties=16, probe_shape='C192/S1600/O64',
            counts=counts, shapes=shapes,
            loopRows=list(csv.DictReader((ROOT / 'results/processed/native_assembly_review.csv').open())),
            numerical=json.loads((ROOT / 'results/analysis/suite-target-20261029T024716Z/analysis_summary.json').read_text())['validation_summary'])
template = (HERE / 'index.template.html').read_text()
assert template.count('/*__EXPERIMENT_DATA__*/null') == 1
result = template.replace('/*__EXPERIMENT_DATA__*/null', json.dumps(data, separators=(',', ':')).replace('</', '<\\/'))
(HERE / 'dist').mkdir(exist_ok=True)
(HERE / 'dist/index.html').write_text(result)
(ROOT / 'output/convolution-field-guide.html').write_text(result)
print(json.dumps(dict(shapes=len(shapes), rows=len(rows), comparisons=counts, html_bytes=len(result.encode()))))
