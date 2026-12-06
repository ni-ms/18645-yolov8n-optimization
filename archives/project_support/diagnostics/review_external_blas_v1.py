"""Reconcile strict external-library gate failures; never load target libraries."""
import argparse
import collections
import hashlib
import itertools
import json
from pathlib import Path


def read(p):
    return json.loads(p.read_text())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def review(folder, prepared):
    package = next(folder.glob('*.tar.gz'))
    assert sha(package) == Path(str(package) + '.sha256').read_text().split()[0]
    root = folder / 'collected'
    inventory = read(root / 'summary_export_inventory.json')
    assert all(sha(root / n) == h for n, h in inventory['returned_files_sha256'].items())
    checks = inventory['native_attempt_checks']
    assert len(checks) == 1
    run = root / 'results/raw' / checks[0]['run']
    assert (run / 'failure.json').is_file() and not (run / 'complete.json').exists()
    assert not list(run.glob('repeat-*'))
    manifest = read(prepared / 'manifest.json')['files']
    assert all(sha(prepared / n) == h == sha(run / 'diagnostic_sources' / n)
               for n, h in manifest.items())
    assert sha(prepared / 'manifest.json') == sha(run / 'diagnostic_sources/manifest.json')
    identity = read(run / 'build/identity.json')
    assert all(sha(run / 'build' / n) == h for n, h in identity.items())
    config = read(run / 'run_config.json')
    assert config['build']['guard_expected_calls'] == 24432
    for name in ['guard.log', 'sanitizers.log']:
        assert 'PASS: 24432 candidate-library calls across 3053 shapes' in (run / 'build' / name).read_text()
    numerical = read(run / 'candidate_validation.json')
    rows = [json.loads(line) for line in (run / 'candidate_validation.jsonl').read_text().splitlines()]
    variants = [v['name'] for v in config['variants']]
    expected = set(itertools.product(config['validation_cases'], variants, [True, False], [True, False]))
    assert len(rows) == len(expected) == numerical['checks'] == 280
    assert {(r['case_id'], r['variant'], r['bias'], r['changed_input']) for r in rows} == expected
    assert numerical['candidate_sha256'] == identity['libpanel5_candidate.so']
    assert all(r['passed'] == (r['FP64']['passed'] and r['frozen_original']['passed'] and
               (r['captured'] is None or r['captured']['passed'])) for r in rows)
    assert numerical['tolerance_failures'] == sum(not r['passed'] for r in rows) == 0
    assert numerical['bitwise_failures'] == sum(not r['bitwise_original'] for r in rows) == 172
    assert not numerical['passed'] and not numerical['all_bitwise_original']
    summaries = {}
    for variant in variants:
        rr = [r for r in rows if r['variant'] == variant]
        assert len(rr) == 140 and len({r['case_id'] for r in rr}) == 35
        summaries[variant] = dict(checks=len(rr), tolerance_failures=sum(not r['passed'] for r in rr),
                                  FP64_failures=sum(not r['FP64']['passed'] for r in rr),
                                  bitwise_failures=sum(not r['bitwise_original'] for r in rr),
                                  eligible_for_unchanged_timing=False)
    assert [summaries[v]['bitwise_failures'] for v in variants] == [78, 94]
    launches = [p for p in (root / 'results').glob('external-blas-v1-launch-log.*')
                if p.is_file() and not p.name.endswith(('.pid', '.exit')) and run.name in p.read_text()]
    assert len(launches) == 1 and Path(str(launches[0]) + '.exit').read_text().strip() == '1'
    assert read(run / 'identity_after.json')['passed']
    assert read(run / 'official_results_check.json')['unchanged']
    receipt = dict(verification_passed=True, run=run.name, library_eligibility_passed=False,
                   reason='Strict bitwise-original incompatibility; no timing under unchanged protocol.',
                   optimized_and_sanitizer_guard_calls_each=24432, guard_shapes_each=3053,
                   numerical_checks=280, captures=35, per_library=summaries,
                   returned_hashes_verified=len(inventory['returned_files_sha256']),
                   native_archive_checks=checks, prepared_source_entries_including_manifest=len(manifest)+1,
                   candidate_sha256=identity['libpanel5_candidate.so'], launch_exit=1,
                   timing_batches=0, output_timing_checks=0, five_CSVs_expected=False,
                   numerical_failures_preserved=True, tolerance_or_bitwise_requirement_relaxed=False,
                   wrapper_sanitizer_scope=read(prepared / 'dependency_identity.json')['ASan_scope'],
                   target_library_loaded_on_Mac=False, raw_assembly_inspected_on_Mac=False)
    with (folder / 'verification.json').open('x') as f:
        json.dump(receipt, f, indent=2)
        f.write('\n')
    return receipt


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('--prepared', type=Path, default=Path('diagnostics/external_blas_v1'))
    a = p.parse_args()
    print(json.dumps(review(a.folder, a.prepared), indent=2))
