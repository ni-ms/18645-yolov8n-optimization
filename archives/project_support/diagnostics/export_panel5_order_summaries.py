"""ECE-only complete collection plus an assembly-free return package.

The full collection and raw assembly remain on ECE. Inventory hashes account
for every omitted member; nested archive/raw equality is checked there.
"""
import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tarfile


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    assert os.uname().sysname == 'Linux' and os.uname().nodename.split('.')[0] == 'ece006'
    os.sched_setaffinity(0, {0})
    root = Path('/scratch/nmsharma/project2_1x1')
    sys.path.insert(0, str(root / 'diagnostics/panel5_order_v1'))
    import collect
    full = collect.collect(root)
    checks = []
    for raw in sorted((root / 'results/raw').glob('panel5-order-v1-run-*')):
        native = root / 'results' / (raw.name + '.tar.gz')
        assert native.is_file(), 'Native run archive missing: ' + str(raw)
        assert Path(str(native) + '.sha256').read_text().split()[0] == sha(native)
        expected = {str(p.relative_to(root)): sha(p) for p in raw.rglob('*') if p.is_file()}
        with tarfile.open(native) as archive:
            got = {m.name: hashlib.sha256(archive.extractfile(m).read()).hexdigest()
                   for m in archive.getmembers() if m.isfile()}
        # Runner archives use paths relative to results/raw, rather than root.
        if set(got) != set(expected):
            got = {'results/raw/' + n: h for n, h in got.items()}
        assert got == expected, 'Raw/native archive pair mismatch'
        checks.append(dict(run=raw.name, native_archive=str(native.relative_to(root)),
                           sha256=sha(native), raw_nested_pairs_verified_on_ECE=len(got)))
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out = root / 'results' / ('panel5-order-v1-summary-export-' + stamp + '.tar.gz')
    returned, retained = {}, {}
    with tarfile.open(full) as source, out.open('xb') as stream, tarfile.open(fileobj=stream, mode='w:gz') as target:
        inventory = json.load(source.extractfile('collection_inventory.json'))
        for member in source.getmembers():
            if member.name == 'collection_inventory.json':
                continue
            assert member.isfile() and not Path(member.name).is_absolute() and '..' not in Path(member.name).parts
            payload = source.extractfile(member).read()
            digest = hashlib.sha256(payload).hexdigest()
            assert digest == inventory['source_files_sha256'][member.name]
            if member.name.endswith(('.s', '.disassembly.txt', '.tar.gz', '.tar.gz.sha256')):
                retained[member.name] = digest
            else:
                returned[member.name] = digest
                target.addfile(member, io.BytesIO(payload))
        assert set(inventory['source_files_sha256']) == set(returned) | set(retained)
        manifest = dict(source_collection=str(full), source_collection_sha256=sha(full),
            returned_files_sha256=returned, retained_on_ECE_sha256=retained,
            native_attempt_checks=checks,
            reason='Raw assembly and full native archives remain on ECE; all other collection records returned.')
        for name, obj in [('ece_full_collection_inventory.json', inventory), ('summary_export_inventory.json', manifest)]:
            data = (json.dumps(obj, indent=2) + '\n').encode()
            member = tarfile.TarInfo(name); member.size = len(data)
            target.addfile(member, io.BytesIO(data))
    Path(str(out) + '.sha256').write_text(sha(out) + '  ' + out.name + '\n')
    print(json.dumps(dict(export=str(out), sha256=sha(out), returned=len(returned),
                          retained_on_ECE=len(retained), native_attempt_checks=checks)), flush=True)
    # The post-study diagnostic contains no assembly; preserve it separately.
    for profile in sorted((root / 'results/raw').glob('panel5-order-profile-*')):
        assert json.loads((profile / 'complete.json').read_text())['passed']
        package = root / 'results' / (profile.name + '.tar.gz')
        with package.open('xb') as stream, tarfile.open(fileobj=stream, mode='w:gz') as archive:
            files = {str(p.relative_to(root)): sha(p) for p in profile.rglob('*') if p.is_file()}
            assert not any(n.endswith(('.s', '.disassembly.txt')) for n in files)
            for name in files: archive.add(root / name, arcname=name, recursive=False)
            payload = (json.dumps({'source_files_sha256': files}, indent=2) + '\n').encode()
            member = tarfile.TarInfo('collection_inventory.json'); member.size = len(payload)
            archive.addfile(member, io.BytesIO(payload))
        Path(str(package) + '.sha256').write_text(sha(package) + '  ' + package.name + '\n')
        print(json.dumps(dict(profile_package=str(package), sha256=sha(package), files=len(files))), flush=True)


if __name__ == '__main__':
    main()
