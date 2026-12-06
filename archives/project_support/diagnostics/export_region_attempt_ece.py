"""Export one frozen region-sampling attempt; raw inspection stays on ECE."""
from pathlib import Path
import argparse
import datetime
import hashlib
import io
import json
import os
import tarfile


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('attempt')
    parser.add_argument('--launch-log', required=True)
    args = parser.parse_args()
    assert os.uname().nodename.split('.')[0] == 'ece006'
    root = Path('/scratch/nmsharma/project2_1x1')
    assert Path(args.attempt).name == args.attempt
    assert args.attempt.startswith('systematic-region-profile-v3-run-')
    raw = root / 'results/raw' / args.attempt
    complete = json.loads((raw / 'complete.json').read_text())
    assert complete['passed'] and complete['processes'] == 3
    assert complete['aa_batches'] == 252 and complete['profile_passes'] == 12
    native = root / 'results' / (args.attempt + '.tar.gz')
    sidecar = Path(str(native) + '.sha256')
    assert sidecar.read_text().split()[0] == sha(native)
    files = {str(p.relative_to(root)): p for p in raw.rglob('*') if p.is_file()}
    assert all(not p.is_symlink() for p in files.values())
    expected = {name: sha(path) for name, path in files.items()}
    with tarfile.open(native) as archive:
        archived = {m.name: hashlib.sha256(archive.extractfile(m).read()).hexdigest()
                    for m in archive.getmembers() if m.isfile()}
    assert archived == expected
    checks = [dict(run=args.attempt, raw_native_pairs_verified_on_ECE=len(expected),
                   native_archive=str(native), sha256=sha(native))]
    log = root / args.launch_log
    assert log.parent == root / 'results' and log.is_file() and not log.is_symlink()
    files[str(log.relative_to(root))] = log
    returned, retained = {}, {str(p.relative_to(root)): sha(p) for p in [native, sidecar]}
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    output = root / 'results' / ('region-repeat-flame-summary-export-' + stamp + '.tar.gz')
    with output.open('xb') as stream, tarfile.open(fileobj=stream, mode='w:gz') as archive:
        for name, path in sorted(files.items()):
            digest = sha(path)
            if (name.endswith(('.s', '.S', '.disassembly.txt', '.perf.data', '.tar.gz', '.tar.gz.sha256'))
                    or '.perf.script.' in name):
                retained[name] = digest
                continue
            returned[name] = digest
            archive.add(path, arcname=name, recursive=False)
        inventory = dict(returned_files_sha256=returned, retained_on_ECE_sha256=retained,
                         native_attempt_checks=checks,
                         scope='One completed three-process unchanged-baseline diagnostic. '
                               'Twelve separate passes; raw assembly, perf data/scripts and native archives stay on ECE.')
        data = (json.dumps(inventory, indent=2) + '\n').encode()
        member = tarfile.TarInfo('summary_export_inventory.json')
        member.size = len(data)
        archive.addfile(member, io.BytesIO(data))
    Path(str(output) + '.sha256').write_text(sha(output) + '  ' + output.name + '\n')
    print(json.dumps(dict(export=str(output), sha256=sha(output), returned_files=len(returned),
                          retained_files=len(retained), checks=checks)))


if __name__ == '__main__':
    main()
