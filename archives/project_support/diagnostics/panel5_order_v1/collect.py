#!/usr/bin/env python3
"""Read every attempt, including unarchived interrupted raw folders, into a new package."""
import datetime
import io
import json
from pathlib import Path
import tarfile
import uuid

import support as s

ROOT = Path(__file__).resolve().parents[2]


def collect(root=ROOT, check_live=True):
    root = Path(root)
    if check_live:
        for proc in Path('/proc').glob('[0-9]*/cmdline'):
            try:
                args = proc.read_bytes().split(b'\0')
            except (FileNotFoundError, PermissionError, ProcessLookupError):
                continue
            target = b'diagnostics/panel5_order_v1/runner.py'
            active = any(arg == target or arg.endswith(b'/' + target) for arg in args)
            active = active or any(b'diagnostics/panel5_order_v1/candidate.cpp' in arg or
                b'diagnostics/panel5_order_v1/guard.cpp' in arg or
                b'diagnostics/panel5_order_v1/validate.py' in arg or
                (b'results/raw/panel5-order-v1-run-' in arg and b'/build/' in arg) for arg in args)
            s.require(not active,
                      'A panel5 candidate study is still running; collect after it stops.')
    candidates = list((root / 'results/raw').glob('panel5-order-v1-run-*'))
    candidates += list((root / 'results/raw').glob('panel5-native-review-*'))
    candidates += list((root / 'results/raw').glob('panel5-profile-v2-*'))
    candidates += list((root / 'results').glob('panel5-order-v1-run-*.tar.gz*'))
    candidates += list((root / 'results').glob('panel5-order-v1-launch-log.*'))
    owner = root / 'build/suite.lock/panel5_opt_owner.json'
    if owner.is_file():
        candidates.append(owner)  # preserve a stale owner; never remove the lock
    s.require(candidates, 'No panel5 candidate attempts/logs to collect.')
    files = []
    for candidate in candidates:
        s.require(not candidate.is_symlink(), 'Unexpected attempt symlink: ' + str(candidate))
        if candidate.is_dir():
            for path in sorted(candidate.rglob('*')):
                s.require(not path.is_symlink(), 'Unexpected raw symlink: ' + str(path))
                if path.is_file():
                    files.append(path)
        elif candidate.is_file():
            files.append(candidate)
    files = sorted(set(files))
    inventory = {str(path.relative_to(root)): s.sha(path) for path in files}
    timestamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    package = root / 'results' / f'panel5-order-v1-collection-{timestamp}-{uuid.uuid4().hex[:8]}.tar.gz'
    with package.open('xb') as stream, tarfile.open(fileobj=stream, mode='w:gz') as archive:
        for path in files:
            archive.add(path, arcname=str(path.relative_to(root)), recursive=False)
        payload = (json.dumps({'source_files_sha256': inventory,
            'scope': 'Every existing panel5 candidate attempt archive, raw file and launch log; no attempt filtered.'},
            indent=2) + '\n').encode()
        member = tarfile.TarInfo('collection_inventory.json')
        member.size = len(payload)
        archive.addfile(member, io.BytesIO(payload))
    s.require(inventory == {str(path.relative_to(root)): s.sha(path) for path in files},
              'An attempt changed while collecting; preserve this collection and retry after it stops.')
    with tarfile.open(package) as archive:
        for name, digest in inventory.items():
            s.require(s.hashlib.sha256(archive.extractfile(name).read()).hexdigest() == digest,
                      'Collection member checksum mismatch.')
    digest = s.sha(package)
    with Path(str(package) + '.sha256').open('x') as stream:
        stream.write(digest + '  ' + package.name + '\n')
    print('COLLECTION:', package, '\nSHA256:', digest, flush=True)
    return package


if __name__ == '__main__':
    s.target_check()
    collect()
