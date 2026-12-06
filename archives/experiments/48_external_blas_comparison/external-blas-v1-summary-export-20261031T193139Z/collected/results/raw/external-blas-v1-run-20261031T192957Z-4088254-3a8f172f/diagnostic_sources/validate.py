#!/usr/bin/env python3
"""ECE-only captured-case regression; no dispatch policy is adopted or replayed."""
import argparse
from pathlib import Path
import sys
import support as s

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def validate(attempt):
    s.target_check()
    sys.path.insert(0, str(ROOT / 'tools'))
    import numpy as np
    from common import Lib, load_case, ptr, errors, oracle
    from candidate import Candidate
    config = s.read(attempt / 'run_config.json')
    s.verify(config)
    original = Lib(ROOT / 'build/libp2.so')
    identity = s.read(attempt / 'build/identity.json')
    candidate = Candidate(attempt / 'build/libpanel5_candidate.so', identity['libpanel5_candidate.so'])
    lookup = {r['case_id']: r for r in s.read(ROOT / 'data/cases/cases.json')}
    checked = 0
    failures = 0
    bitwise_failures = 0
    with (attempt / 'candidate_validation.jsonl').open('x', buffering=1) as log:
        for case_id in config['validation_cases']:
            source, w, bias, captured = load_case(lookup[case_id])
            for with_bias in [True, False]:
                b = bias if with_bias else None
                with original.context(source, w, b, direct_only=True) as ctx:
                    h = candidate.context(source, w, b)
                    try:
                        for changed in [False, True]:
                            x = source.copy() if not changed else np.ascontiguousarray(-.5 * source)
                            ref = oracle(x, w, b).reshape(captured.shape)
                            yref = np.empty_like(captured)
                            s.require(original.lib.p2_run(ctx.h, ptr(x), ptr(yref), 8) == 0, 'Original reference failed.')
                            for variant in config['variants']:
                                storage=np.empty(captured.size+16,dtype=np.float32)
                                offset=(-int(storage.ctypes.data))%64//4
                                y=storage[offset:offset+captured.size].reshape(captured.shape);y.fill(np.nan)
                                s.require(int(y.ctypes.data)%64==0,'Aligned numerical output failed.')
                                s.require(candidate.lib.p5_run(h, ptr(x), ptr(y), variant['id']) == 0, 'Candidate returned failure.')
                                result = errors(y, ref)
                                original_error = errors(y, yref)
                                frozen_error = errors(y, captured) if with_bias and not changed else None
                                bitwise = bool(np.array_equal(y.view(np.uint32), yref.view(np.uint32)))
                                passed = result['passed'] and original_error['passed'] and (frozen_error is None or frozen_error['passed'])
                                s.emit(log, {'case_id': case_id, 'variant': variant['name'], 'bias': with_bias,
                                    'changed_input': changed, 'passed': passed, 'FP64': result,
                                    'frozen_original': original_error, 'captured': frozen_error,
                                    'bitwise_original': bitwise})
                                failures += int(not passed)
                                bitwise_failures += int(not bitwise)
                                checked += 1
                    finally:
                        candidate.lib.p5_destroy(h)
    s.save(attempt / 'candidate_validation.json', {'passed': failures == 0 and bitwise_failures == 0, 'checks': checked,
        'cases': len(config['validation_cases']), 'candidate_sha256': identity['libpanel5_candidate.so'],
        'original_sha256': config['binary_sha256'], 'all_bitwise_original': bitwise_failures == 0, 'tolerance_failures': failures, 'bitwise_failures': bitwise_failures,
        'scope': '35 captured shapes, bias/no-bias and changed inputs; guard/sanitizer coverage separate. No policy replay.'})
    print('NUMERICAL_COMPLETE', checked, 'tolerance_failures', failures, 'bitwise_failures', bitwise_failures, flush=True)
    s.require(failures == 0 and bitwise_failures == 0, 'External library incompatible with unchanged ordered-FMA/bitwise gate; all280 records retained, no timing.')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('--attempt', type=Path, required=True)
    validate(p.parse_args().attempt)
