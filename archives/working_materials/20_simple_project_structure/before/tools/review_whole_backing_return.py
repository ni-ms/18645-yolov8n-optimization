#!/usr/bin/env python3
"""Read-only scientific return audit. Extracts only into a new review location."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]


def require(value, message):
    if not value:
        raise RuntimeError(message)


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for part in iter(lambda: f.read(1 << 20), b''):
            h.update(part)
    return h.hexdigest()


def save(path, value):
    with Path(path).open('x') as f:
        json.dump(value, f, indent=2)
        f.write('\n')


def read(path):
    return json.loads(Path(path).read_text())


def checked_members(archive):
    result = archive.getmembers()
    names = [m.name for m in result]
    require(len(names) == len(set(names)), 'Duplicate archive names.')
    for m in result:
        p = Path(m.name)
        require(not p.is_absolute() and '..' not in p.parts and
                (m.isfile() or m.isdir()), 'Unsafe/unsupported archive member: ' + m.name)
    return result


def members_hashes(archive):
    return {m.name: hashlib.sha256(archive.extractfile(m).read()).hexdigest()
            for m in checked_members(archive) if m.isfile()}


def snapshot():
    paths = [p for p in (ROOT / 'results/processed').rglob('*') if p.is_file()]
    paths += [ROOT / p for p in ['completion.json', 'results/latest_target.txt',
        'results/raw/validation_native.json', 'configs/alignment_rerun.json', 'configs/unstable_rerun.json']]
    prepared = ROOT / 'diagnostics/whole_backing_v1'
    paths += [p for p in prepared.iterdir() if p.is_file()]
    paths += [ROOT / p for p in read(prepared / 'protected_preparation_before.json')]
    paths += list((ROOT / 'results').glob('whole-backing-diagnostic-v1*'))
    # Preserve incoming bytes and sidecars, including duplicate received packages.
    for base, dirs, files in os.walk(ROOT / 'results', followlinks=False):
        dirs[:] = [d for d in dirs if not (Path(base) / d).is_symlink()]
        paths += [Path(base) / name for name in files if name.endswith(('.tar.gz', '.sha256'))]
    return {str(p.relative_to(ROOT)): sha(p) for p in sorted(set(paths)) if p.is_file()}


def audit(collection, out):
    collection, out = Path(collection).resolve(), Path(out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    protected = snapshot()
    save(out / 'protected_before.json', protected)
    expected = Path(str(collection) + '.sha256').read_text().split()
    require(expected[0] == sha(collection) and expected[-1] == collection.name, 'Collection checksum mismatch.')
    with tarfile.open(collection) as archive:
        hashes = members_hashes(archive)
        inventory = json.load(archive.extractfile('collection_inventory.json'))['source_files_sha256']
        require(set(hashes) == set(inventory) | {'collection_inventory.json'}, 'Collection inventory coverage mismatch.')
        require(all(hashes[n] == h for n, h in inventory.items()), 'Collection member checksum mismatch.')
        bundles, extracted = out / 'bundles', out / 'collected'
        bundles.mkdir(); extracted.mkdir()
        shutil.copy2(collection, bundles / collection.name)
        shutil.copy2(Path(str(collection) + '.sha256'), bundles / (collection.name + '.sha256'))
        for member in checked_members(archive):
            target = extracted / member.name
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open('xb') as stream, archive.extractfile(member) as source:
                    shutil.copyfileobj(source, stream)
                require(sha(target) == hashes[member.name], 'Extracted member mismatch.')
    save(out / 'collection_member_hashes.json', hashes)
    attempts = sorted((extracted / 'results/raw').glob('whole-backing-diag-*'))
    packages = sorted((extracted / 'results').glob('whole-backing-diag-*.tar.gz'))
    package_ids = {p.name[:-7] for p in packages}
    attempt_ids = {p.name for p in attempts}
    require(package_ids <= attempt_ids, 'Archive with no raw counterpart in collection.')
    prepared = ROOT / 'diagnostics/whole_backing_v1'
    manifest = read(prepared / 'manifest.json')
    require(all(sha(prepared / name) == digest for name, digest in manifest['files'].items()),
            'Local prepared protocol changed.')
    reports = []
    for attempt in attempts:
        report = {'id': attempt.name, 'raw_present': True, 'archive_present': attempt.name in package_ids}
        package = extracted / 'results' / (attempt.name + '.tar.gz')
        if package.exists():
            sidecar = Path(str(package) + '.sha256').read_text().split()
            require(sha(package) == sidecar[0] and sidecar[-1] == package.name, 'Attempt archive checksum mismatch.')
            with tarfile.open(package) as archive:
                member_hashes = members_hashes(archive)
                prefix = 'results/raw/' + attempt.name + '/'
                require(all(n.startswith(prefix) for n in member_hashes), 'Unexpected attempt archive path.')
                require(all((extracted / n).is_file() and sha(extracted / n) == h
                            for n, h in member_hashes.items()), 'Attempt archive/raw mismatch.')
                raw_names = {str(p.relative_to(extracted)) for p in attempt.rglob('*') if p.is_file()}
                require(raw_names == set(member_hashes), 'Attempt raw/archive file inventory differs.')
            report.update(archive_sha256=sha(package), raw_archive_files_identical=len(member_hashes))
        for name, digest in manifest['files'].items():
            require(sha(attempt / 'diagnostic_sources' / name) == digest,
                    'Returned source differs from exact prepared bundle: ' + name)
        require(sha(attempt / 'diagnostic_sources/manifest.json') == sha(prepared / 'manifest.json'),
                'Returned source manifest differs.')
        config = read(attempt / 'run_config.json')
        for field in ['compiled_source_hashes', 'timing_helper_hashes', 'input_hashes']:
            for name, digest in config[field].items():
                require(sha(ROOT / name) == digest, 'Local original source/input/helper mismatch: ' + name)
        native = ROOT / 'archives/experiments/01_native_study/suite-target-20261029T024716Z/collected/build/libp2.so'
        baseline = native.parent / 'baseline/libopencv_dnn.so.4.12.0'
        require(sha(native) == config['binary_sha256'], 'Preserved original native binary mismatch.')
        baseline_expected = next(v for k, v in config['baseline_library_hashes'].items()
                                 if k.endswith('/libopencv_dnn.so.4.12.0'))
        require(sha(baseline) == baseline_expected, 'Preserved baseline DNN mismatch.')
        complete = (attempt / 'complete.json').is_file() and read(attempt / 'complete.json').get('passed')
        report['complete'] = bool(complete)
        if complete:
            recomputed = out / 'analysis' / attempt.name / 'recomputed'
            recomputed.parent.mkdir(parents=True)
            env = os.environ.copy(); env['PYTHONDONTWRITEBYTECODE'] = '1'
            command = [sys.executable, str(prepared / 'analyze.py'), str(attempt), '--out', str(recomputed)]
            run = subprocess.run(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            with (recomputed.parent / 'analyzer.log').open('x') as f:
                f.write(run.stdout)
            require(run.returncode == 0, 'Offline analyzer failed: ' + run.stdout)
            equal = {p.name: sha(p) == sha(attempt / 'analysis' / p.name) for p in recomputed.glob('*.csv')}
            require(len(equal) == 8 and all(equal.values()), 'Recomputed analysis CSV differs.')
            original, new = read(attempt / 'analysis/summary.json'), read(recomputed / 'summary.json')
            require(original.pop('final_controller_checks_verified') is False and
                    new.pop('final_controller_checks_verified') is True and original == new,
                    'Summary differs beyond expected final-check flag.')
            report.update(csv_byte_comparison=equal, summary=read(recomputed / 'summary.json'),
                recomputed=str(recomputed.relative_to(out)),
                remote_protected_files=len(read(attempt / 'protected_files_before.json')))
        else:
            report['failure'] = read(attempt / 'failure.json') if (attempt / 'failure.json').exists() else 'Incomplete/interrupted raw attempt retained.'
        reports.append(report)
    logs = []
    for log in sorted((extracted / 'results').glob('whole-backing-launch-log.*')):
        if log.name.endswith(('.pid', '.exit')):
            continue
        text = log.read_text()
        matches = [r['id'] for r in reports if r['id'] in text]
        logs.append({'name': log.name, 'matched_attempts': matches,
            'exit': Path(str(log) + '.exit').read_text().strip() if Path(str(log) + '.exit').exists() else None,
            'pid': Path(str(log) + '.pid').read_text().strip() if Path(str(log) + '.pid').exists() else None,
            'contains_DONE': 'DONE:' in text})
        for attempt_id in matches:
            report = next(r for r in reports if r['id'] == attempt_id)
            if report['complete']:
                require('DONE:' in text and Path(str(log) + '.exit').read_text().strip() == '0' and
                        report['archive_sha256'] in text, 'Completed attempt/launch mismatch.')
    after = {p: sha(ROOT / p) for p in protected}
    require(after == protected, 'Protected local files changed.')
    save(out / 'protected_after.json', after)
    result = {'verified_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'collection': str(collection.relative_to(ROOT)), 'collection_sha256': sha(collection),
        'collection_member_count': len(hashes), 'member_inventory_verified': True,
        'attempts': reports, 'launch_logs': logs,
        'scope': 'Every returned attempt; nested raw/archive copies are one attempt, not independent repeats. No claim about unreturned remote attempts.',
        'protected_local_files_unchanged': len(protected), 'native_kernel_execution_performed': False,
        'official_results_changed': False}
    save(out / 'verification.json', result)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('collection', type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    audit(args.collection, args.out)
