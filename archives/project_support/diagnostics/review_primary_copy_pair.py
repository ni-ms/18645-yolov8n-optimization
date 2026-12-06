"""Compare six primary medians from a verified full-five study; no native imports."""
import argparse
import csv
import json
from pathlib import Path


def review(folder, candidate, controls):
    receipt = json.loads((folder / 'verification.json').read_text())
    assert receipt['passed'] and not receipt['target_library_loaded_on_Mac']
    runs = [r for r in receipt['runs'] if r['complete']]
    assert len(runs) == 1 and runs[0]['all_five_CSVs_byte_identical']
    run = runs[0]['run']
    cfg = json.loads((folder / 'collected/results/raw' / run / 'run_config.json').read_text())
    assert len(cfg['cases']) == 5
    case = cfg['cases'][0]
    assert (case['C'], case['S'], case['O']) == (256, 400, 256)
    with (folder / 'analysis' / run / 'offline-review/condition_medians.csv').open() as f:
        rows = list(csv.DictReader(f))
    def group(name):
        values = [r for r in rows if r['case_id'] == case['case_id'] and
                  r['variant'] == name and r['role'] == 'grid' and r['input_offset'] == '0']
        keyed = {(int(r['repeat']), int(r['input_slot'])): r for r in values}
        assert len(values) == len(keyed) == 6
        assert set(keyed) == {(r, s) for r in [1, 2, 3] for s in [0, 1]}
        return keyed
    selected = group(candidate)
    result = {'passed': True, 'scope': 'six primary paired medians within one verified full-five study',
              'run': run, 'candidate': candidate, 'comparisons': {}, 'no_performance_pooling': True}
    peaks = [float(r['peak_fraction']) for r in selected.values()]
    result['candidate_peak_range'] = [min(peaks), max(peaks)]
    for name in controls:
        control = group(name)
        pairs = [{'repeat': k[0], 'input_slot': k[1],
                  'candidate_cycles': float(selected[k]['median_user_cycles']),
                  'control_cycles': float(control[k]['median_user_cycles']),
                  'cycle_reduction': 1 - float(selected[k]['median_user_cycles']) /
                                     float(control[k]['median_user_cycles'])}
                 for k in sorted(selected)]
        changes = [p['cycle_reduction'] for p in pairs]
        result['comparisons'][name] = {'pairs': pairs, 'cycle_reduction_range': [min(changes), max(changes)],
                                       'all_six_improve': min(changes) > 0}
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('candidate')
    p.add_argument('output', type=Path)
    p.add_argument('controls', nargs='+')
    a = p.parse_args()
    result = review(a.folder, a.candidate, a.controls)
    with a.output.open('x') as f:
        json.dump(result, f, indent=2)
        f.write('\n')
    print(json.dumps({k: result[k] for k in ['passed', 'run', 'candidate_peak_range']} |
                     {'cycle_reduction_ranges': {k: v['cycle_reduction_range']
                      for k, v in result['comparisons'].items()}}, indent=2))
