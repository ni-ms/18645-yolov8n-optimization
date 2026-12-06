"""Offline hashes and independent calculations; never load a native library."""
from pathlib import Path
import csv
import hashlib
import importlib.util
import json
import statistics
import sys
import tarfile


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
            assert not member.name.endswith(('.s', '.disassembly.txt', '.tar.gz', '.tar.gz.sha256', '.mca.raw.txt', '.mca.raw.err'))
            target = out / member.name; target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.extractfile(member).read())
    if summary:
        inventory = read(out / 'summary_export_inventory.json')
        original = read(out / 'ece_full_collection_inventory.json')['source_files_sha256']
        returned, retained = inventory['returned_files_sha256'], inventory['retained_on_ECE_sha256']
        assert set(original) == set(returned) | set(retained) and not set(returned) & set(retained)
        assert all(original[n] == h == sha(out / n) for n, h in returned.items())
        assert all(original[n] == h and n.endswith(('.s', '.disassembly.txt', '.tar.gz', '.tar.gz.sha256', '.mca.raw.txt', '.mca.raw.err')) for n, h in retained.items())
        assert {str(p.relative_to(out)) for p in out.rglob('*') if p.is_file()} == set(returned) | {'summary_export_inventory.json', 'ece_full_collection_inventory.json'}
    else:
        inventory = read(out / 'collection_inventory.json')
        assert all(sha(out / n) == h for n, h in inventory['source_files_sha256'].items())
    return package, out, inventory

