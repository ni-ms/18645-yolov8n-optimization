#!/usr/bin/env python3
"""Check relocation, frozen identities and resource hashes; never execute target code."""
from pathlib import Path
from urllib.parse import unquote
from zipfile import ZipFile
import argparse
import ast
import hashlib
import json
import os
import re

ROOT = Path(__file__).resolve().parents[2]
AUDIT = ROOT / 'archives/working_materials/20_simple_project_structure'
WORKSPACE = ROOT / '.project'


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def verify():
    inventory = json.loads((AUDIT / 'before_inventory.json').read_text())['entries']
    layout = json.loads((AUDIT / 'moves.json').read_text())
    moves = sorted(layout['moves'], key=lambda row: len(row['old']), reverse=True)
    active_tools = set(layout['tool_split']['active']) | {'verify_project_layout.py'}
    errors, preserved_versions = [], []
    current, symlinks, byte_count = 0, 0, 0
    file_map = []

    def destination(old):
        if old.startswith('tools/'):
            name = old.split('/')[1]
            folder = 'code/tools' if name in active_tools else 'archives/project_support/tools'
            return folder + old[len('tools'):]
        for row in moves:
            if old == row['old'] or old.startswith(row['old'] + '/'):
                return row['new'] + old[len(row['old']):]
        return old

    for row in inventory:
        old = row['path']
        new = destination(old)
        path = ROOT / new
        if row['kind'] == 'symlink':
            symlinks += 1
            if not path.is_symlink() or os.readlink(path) != row['target']:
                errors.append('Changed/missing original symlink: ' + old)
            elif row['existed_before'] and not path.exists():
                errors.append('Newly broken original symlink: ' + old)
            file_map.append({'old': old, 'current': new, 'kind': 'symlink'})
            continue
        byte_count += row['size']
        if path.is_file() and sha(path) == row['sha256']:
            current += 1
            if path.stat().st_mode & 0o777 != row['mode']:
                errors.append('Changed original file permissions: ' + old)
            file_map.append({'old': old, 'current': new, 'kind': 'unchanged_file'})
        else:
            before = AUDIT / 'before' / old
            if before.is_file() and sha(before) == row['sha256']:
                record = {'old': old, 'current': new,
                          'preserved_original': str(before.relative_to(ROOT)),
                          'original_sha256': row['sha256']}
                preserved_versions.append(record)
                file_map.append(dict(record, kind='edited_with_original_preserved'))
            else:
                errors.append('Original bytes not accounted for: ' + old)

    broken = []
    for base, dirs, files in os.walk(ROOT, followlinks=False):
        for name in list(dirs) + files:
            path = Path(base) / name
            if path.is_symlink():
                if not path.exists():
                    broken.append(str(path.relative_to(ROOT)))
                if name in dirs:
                    dirs.remove(name)
    errors += ['Broken link: ' + name for name in broken]

    # No imports or compilation of the candidate, generators or inspection tools.
    manifest = json.loads((ROOT / 'code/optimized/manifest.json').read_text())
    checked_sources = 0
    for name, expected in manifest['files'].items():
        path = ROOT / 'code/optimized' / name
        if not path.is_file() or sha(path) != expected:
            errors.append('Frozen optimized manifest mismatch: ' + name)
        checked_sources += 1
    baseline = json.loads((ROOT / 'code/configs/research_baseline.json').read_text())
    if sha(ROOT / 'code/optimized/candidate.cpp') != baseline['source_sha256']:
        errors.append('Research-baseline source identity mismatch')
    if not (WORKSPACE / baseline['source']).samefile(ROOT / 'code/optimized/candidate.cpp'):
        errors.append('Legacy baseline path points at a different source')
    if not (WORKSPACE / 'diagnostics/block_major_input_v1/runner.py').resolve().parents[2].samefile(WORKSPACE):
        errors.append('Frozen optimized workflow resolves an incorrect project root')

    resource_manifest = json.loads((ROOT / 'resources/manifest.json').read_text())
    package_inputs = 0
    for row in resource_manifest['files']:
        exported = ROOT / 'resources' / row['file']
        if sha(exported) != row['sha256']:
            errors.append('Resource hash mismatch: ' + row['file'])
        if 'source_sha256' in row:
            if sha(WORKSPACE / row['source']) != row['source_sha256'] or row['source_sha256'] != row['sha256']:
                errors.append('Source/export mismatch: ' + row['file'])
        if 'source_files' in row:
            with ZipFile(exported) as archive:
                for item in row['source_files']:
                    package_inputs += 1
                    expected = item['sha256']
                    if sha(WORKSPACE / item['file']) != expected:
                        errors.append('Package source changed: ' + item['file'])
                    if hashlib.sha256(archive.read(item['file'])).hexdigest() != expected:
                        errors.append('Packaged bytes mismatch: ' + item['file'])
    if resource_manifest['submission_ready'] is not False:
        errors.append('Submission readiness unexpectedly changed')

    # Only current navigation is audited here; historical documents retain their original path context.
    navigation = ['README.md', 'status.md', 'report/findings.md', 'code/README.md', 'code/reference/README.md',
                  'code/optimized/README.md', 'report/README.md', 'resources/README.md',
                  'archives/project_support/README.md', 'archives/working_materials/20_simple_project_structure/README.md']
    checked_links = 0
    for name in navigation:
        document = ROOT / name
        for match in re.finditer(r'\]\(([^)]+)\)', document.read_text()):
            target = match.group(1)
            if '://' in target or target.startswith('#'):
                continue
            target = unquote(target.split('#', 1)[0])
            checked_links += 1
            if not (document.parent / target).exists():
                errors.append('Broken navigation: ' + name + ' -> ' + target)

    parsed = []
    for path in sorted((ROOT / 'code/tools').glob('*.py')) + sorted((ROOT / 'report').glob('*.py')):
        ast.parse(path.read_text(), filename=str(path))
        parsed.append(str(path.relative_to(ROOT)))
    frozen = ['report/report.tex', 'report/calculations.tex', 'report/report_detailed.tex',
              'resources/submission/report.pdf', 'resources/supporting/calculations.pdf',
              'resources/supporting/report_detailed.pdf', 'resources/submission/presentation.pptx']
    original = {row['path']: row for row in inventory if row['kind'] == 'file'}
    protected = {name: sha(ROOT / name) == original[name]['sha256'] for name in frozen}
    if not all(protected.values()):
        errors.append('Report/source/PDF/presentation content changed')

    record = {
        'local_date': '2026-11-01 America/Los_Angeles',
        'passed': not errors, 'original_entries': len(inventory),
        'original_regular_files': len(inventory) - symlinks,
        'original_bytes_accounted_for': byte_count,
        'original_files_unchanged_at_current_path': current,
        'edited_files_with_original_bytes_preserved': len(preserved_versions),
        'original_symlinks_preserved': symlinks, 'broken_symlinks': broken,
        'optimized_manifest_entries_checked': checked_sources,
        'optimized_source_sha256': sha(ROOT / 'code/optimized/candidate.cpp'),
        'current_navigation_links_checked': checked_links,
        'resource_exports_checked': len(resource_manifest['files']),
        'kernel_source_package_inputs_checked': package_inputs,
        'python_files_syntax_checked': parsed,
        'protected_documents_byte_identical': protected,
        'scientific_and_submission_records_unchanged': {
            name: sha(ROOT / destination(name)) == original[name]['sha256']
            for name in ['completion.json', 'results/processed/measurement_status.json']
        },
        'target_execution': False, 'assembly_generation_or_inspection': False,
        'errors': errors, 'preserved_versions': preserved_versions,
    }
    if not all(record['scientific_and_submission_records_unchanged'].values()):
        errors.append('Scientific/submission record changed')
        record['passed'] = False
    return record, file_map


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='Save verification and complete old/new file map.')
    args = parser.parse_args()
    record, file_map = verify()
    if args.write:
        (AUDIT / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')
        (AUDIT / 'file_map.json').write_text(json.dumps(file_map, indent=2) + '\n')
    print(json.dumps({key: value for key, value in record.items()
                      if key not in {'preserved_versions', 'python_files_syntax_checked'}}, indent=2))
    raise SystemExit(0 if record['passed'] else 1)


if __name__ == '__main__':
    main()
