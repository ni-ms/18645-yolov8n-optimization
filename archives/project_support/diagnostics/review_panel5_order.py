"""Offline hashes and independent calculations; never load a native library."""
from pathlib import Path
import csv
import hashlib
import importlib.util
import json
import statistics
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / 'archives/experiments/09_panel5_tuning'
STUDY = ARCHIVE / 'panel5-order-v1-summary-export-20261030T221728Z'
PROFILE = ARCHIVE / 'panel5-order-profile-20261030T221630Z-3517310'
RUN = 'panel5-order-v1-run-20261030T220015Z-3506437-34c41e89'


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path): return json.loads(path.read_text())
def save(path, obj): path.write_text(json.dumps(obj, indent=2) + '\n')
def rows(path): return list(csv.DictReader(path.open()))


def extract_checked(folder, summary):
    package = next(folder.glob('*.tar.gz'))
    assert sha(package) == Path(str(package) + '.sha256').read_text().split()[0]
    out = folder / 'collected'; out.mkdir(exist_ok=False)
    with tarfile.open(package) as archive:
        members = archive.getmembers()
        assert len({m.name for m in members}) == len(members)
        for member in members:
            assert member.isfile() and not Path(member.name).is_absolute() and '..' not in Path(member.name).parts
            assert not member.name.endswith(('.s', '.disassembly.txt', '.tar.gz', '.tar.gz.sha256'))
            target = out / member.name; target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.extractfile(member).read())
    if summary:
        inventory = read(out / 'summary_export_inventory.json')
        original = read(out / 'ece_full_collection_inventory.json')['source_files_sha256']
        returned, retained = inventory['returned_files_sha256'], inventory['retained_on_ECE_sha256']
        assert set(original) == set(returned) | set(retained) and not set(returned) & set(retained)
        assert all(original[n] == h == sha(out / n) for n, h in returned.items())
        assert all(original[n] == h and n.endswith(('.s', '.disassembly.txt', '.tar.gz', '.tar.gz.sha256')) for n, h in retained.items())
        assert {str(p.relative_to(out)) for p in out.rglob('*') if p.is_file()} == set(returned) | {'summary_export_inventory.json', 'ece_full_collection_inventory.json'}
    else:
        inventory = read(out / 'collection_inventory.json')
        assert all(sha(out / n) == h for n, h in inventory['source_files_sha256'].items())
    return package, out, inventory


def main():
    package, out, inventory = extract_checked(STUDY, True)
    run = out / 'results/raw' / RUN
    prepared = ROOT / 'diagnostics/panel5_order_v1'
    manifest = read(prepared / 'manifest.json')['files']
    assert all(sha(prepared / n) == h == sha(run / 'diagnostic_sources' / n) for n, h in manifest.items())
    assert (prepared / 'manifest.json').read_bytes() == (run / 'diagnostic_sources/manifest.json').read_bytes()
    sys.path.insert(0, str(prepared))
    import analyze
    destination = STUDY / 'analysis/offline-review'
    summary = analyze.analyze(run, destination, final=True)
    assert all((run / 'analysis' / name).read_bytes() == (destination / name).read_bytes() for name in
               ['condition_medians.csv', 'paired_comparisons.csv', 'ablations.csv', 'peak_goals.csv', 'setup_costs.csv'])
    old_summary = read(run / 'analysis/summary.json')
    assert {k: v for k, v in summary.items() if k != 'final_controller_checks_verified'} == {k: v for k, v in old_summary.items() if k != 'final_controller_checks_verified'}
    goals = rows(destination / 'peak_goals.csv'); comparisons = rows(destination / 'paired_comparisons.csv')
    best = []
    for case in read(run / 'run_config.json')['cases']:
        goal = max((x for x in goals if x['case_id'] == case['case_id']), key=lambda x: float(x['minimum_of_six_aligned_process_medians']))
        selection = [x for x in comparisons if x['case_id'] == case['case_id'] and x['variant'] == goal['variant'] and x['input_offset'] == '0' and x['role'] == 'grid']
        assert len(selection) == 6
        item = case | goal
        for reference in ['original', 'frozen_v2', 'frozen_v3', 'opencv']:
            field = 'cycle_ratio_to_' + reference
            if field in selection[0]:
                fractions = [1-float(x[field]) for x in selection]
                item['cycle_reduction_vs_' + reference] = [min(fractions), max(fractions)]
        best.append(item)
    save(STUDY / 'analysis/best_cases.json', best)
    receipt = dict(passed=True, summary_export_sha256=sha(package),
        full_native_collection_preserved_on_ECE=inventory['source_collection'],
        full_native_collection_sha256=inventory['source_collection_sha256'],
        returned_file_hashes_verified=len(inventory['returned_files_sha256']),
        retained_native_files_on_ECE=inventory['retained_on_ECE_sha256'],
        native_archive_pair_verification_performed_on_ECE=inventory['native_attempt_checks'],
        exact_prepared_source_files_verified=len(manifest)+1, native_summary=summary,
        all_recomputed_CSVs_byte_identical=True,
        any_candidate_all_six_80pct=any(x['all_six_at_least_80pct']=='True' for x in goals),
        any_candidate_all_six_90pct=any(x['all_six_at_least_90pct']=='True' for x in goals),
        raw_assembly_inspected_on_Mac=False, target_library_loaded_on_Mac=False)
    save(STUDY / 'verification.json', receipt)
    profile_package, profile_out, profile_inventory = extract_checked(PROFILE, False)
    profile_run = profile_out / 'results/raw' / PROFILE.name
    samples = [json.loads(x) for x in (profile_run / 'samples.jsonl').read_text().splitlines()]
    assert read(profile_run / 'complete.json')['passed'] and len(samples) == 150
    assert all(x['passed'] and x['time_running']/x['time_enabled'] >= .99 for x in samples)
    assert (profile_run / 'panel5_order_profile.py').read_bytes() == (ROOT / 'diagnostics/panel5_order_profile.py').read_bytes()
    assert (profile_run / 'profile_counters.cpp').read_bytes() == (ROOT / 'diagnostics/panel5_order_profile_counters.cpp').read_bytes()
    groups = {}
    for row in samples:
        key = row['case_id'] + '/' + row['variant']; groups.setdefault(key, []).append(row)
    counters = []
    for key, values in groups.items():
        assert len(values) == 6
        item = dict(case_id=values[0]['case_id'], variant=values[0]['variant'])
        for field in ['cycles', 'instructions', 'L1D_read_misses', 'LL_read_misses', 'LL_read_accesses']:
            item[field + '_per_call_median'] = statistics.median(x[field]/x['calls'] for x in values)
        item['IPC_median'] = statistics.median(x['instructions']/x['cycles'] for x in values)
        item['FLOP_per_cycle_median'] = statistics.median(2*x['C']*x['S']*x['O']/(x['cycles']/x['calls']) for x in values)
        counters.append(item)
    save(PROFILE / 'counter_summary.json', counters)
    save(PROFILE / 'verification.json', dict(passed=True, sha256=sha(profile_package), files=len(profile_inventory['source_files_sha256']),
        diagnostic_rows=150, source_bytes_match=True, raw_assembly_inspected_on_Mac=False, target_library_loaded_on_Mac=False,
        scope='Separate one-process counters; diagnostic, not replacements for three-process timing medians.'))
    print(json.dumps(dict(study=summary, best=best, profile_rows=len(samples)), indent=2))


if __name__ == '__main__': main()
