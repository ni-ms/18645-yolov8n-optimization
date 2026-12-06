"""Hash-only final preservation/resource audit; never load target code or assembly."""
import argparse
import hashlib
import json
from pathlib import Path
import tarfile
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
    return h.hexdigest()
def read(p):return json.loads(p.read_text())
def audit():
    old=read(ROOT/'archives/experiments/10_shape_specialization/protected_before.json')
    allowed={'results/processed/measurement_status.json','completion.json','status.md','report/findings.md','docs/design.md','resources/manifest.json'}
    changed={n for n,h in old.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h}
    assert changed<=allowed,changed-allowed
    originals={}
    for name in ['completion.json','measurement_status.json']:
        before=read(ROOT/'archives/experiments/10_shape_specialization/scientific_metadata_before'/('results/processed/'+name if name=='measurement_status.json' else name))
        current=read(ROOT/('results/processed/'+name if name=='measurement_status.json' else name))
        assert all(k in current and current[k]==v for k,v in before.items())
        originals[name]={'original_keys_unchanged':len(before),'additive_keys':sorted(set(current)-set(before))}
    for base in sorted((ROOT/'archives/experiments').glob('*/scientific_metadata_before')):
        for p in [base/'completion.json',base/'measurement_status.json',base/'results/processed/measurement_status.json']:
            if not p.is_file():continue
            prior=read(p);current=read(ROOT/('completion.json' if p.name=='completion.json' else 'results/processed/measurement_status.json'))
            assert all(k in current and current[k]==v for k,v in prior.items()),p
    manifests={}
    for p in sorted((ROOT/'diagnostics').glob('*/manifest.json')):
        files=read(p)['files'];assert all(sha(p.parent/n)==h for n,h in files.items()),p
        manifests[str(p.relative_to(ROOT))]={'source_files_verified':len(files),'manifest_sha256':sha(p)}
    for name in ['panel5_specialize_v1','panel6_layout_v1','tile_followup_v1','chunk_copy_v1','weight_held_v1','weight_held_v2','compact_block_v1','tail_vector_v1','stream_output_v1','stream_output_v2','orientation_v1','reduction_major_v1','unroll_best_v1','unroll_layout_v1','u4_balance_v1','primary_bottleneck_profile_v1','primary_bottleneck_profile_v2','primary_direct_v1','primary_packbatch_v1','matched_stall_profile_v1','stall_store_v1','matched_stall_profile_v2','primary_load_ahead_v1','primary_load_ahead_v2','stall_confirm_v1','winner_load_profile_v1','winner_load_profile_v2','winner_load_profile_v3','winner_load_profile_v4','matched_stall_profile_v3','copy_prefetch_v1','copy_prefetch_v2']:
        folder=ROOT/'diagnostics'/name
        assert not any(p.suffix in {'.s','.o','.so','.dylib'} or p.name.endswith('.disassembly.txt') for p in folder.iterdir() if p.is_file()),folder
    packages={}
    for prefix in ['panel5-specialize-v1','panel6-layout-v1','tile-followup-v1','chunk-copy-v1','weight-held-v1','weight-held-v2','compact-block-v1','tail-vector-v1','stream-output-v1','stream-output-v2','orientation-v1','reduction-major-v1','unroll-best-v1','unroll-layout-v1','u4-balance-v1','primary-bottleneck-profile-v1','primary-bottleneck-profile-v2','primary-direct-v1','primary-packbatch-v1','matched-stall-profile-v1','stall-store-v1','matched-stall-profile-v2','primary-load-ahead-v1','primary-load-ahead-v2','stall-confirm-v1','winner-load-profile-v1','winner-load-profile-v2','winner-load-profile-v3','winner-load-profile-v4','matched-stall-profile-v3','copy-prefetch-v1','copy-prefetch-v2']:
        p=ROOT/'results'/(prefix+'-tools.tar.gz')
        if not p.exists():continue
        assert Path(str(p)+'.sha256').read_text().split()[0]==sha(p)
        with tarfile.open(p) as t:
            count=0
            for m in t.getmembers():
                assert m.isfile() and not Path(m.name).is_absolute() and '..' not in Path(m.name).parts
                assert hashlib.sha256(t.extractfile(m).read()).hexdigest()==sha(ROOT/m.name);count+=1
        packages[str(p.relative_to(ROOT))]={'sha256':sha(p),'source_members_verified':count}
    root_archives={}
    for p in sorted((ROOT/'results').glob('*.tar.gz')):
        side=Path(str(p)+'.sha256')
        if side.is_file():assert side.read_text().split()[0]==sha(p);root_archives[p.name]=sha(p)
    returns={}
    for step in ['10_shape_specialization','11_six_channel_layout','12_tile_followup','13_chunk_copy','14_weight_held','15_compact_block','16_tail_vector','17_stream_output','18_orientation','19_reduction_major','20_best_unroll','21_unroll_layout','22_u4_balance','23_primary_bottleneck_profile','24_profile_driven_direct','25_profile_driven_packbatch','26_matched_stall_profile','27_stall_targeted_store','28_store_stall_profile','29_load_ahead','30_load_ahead_registers','31_stall_five_shape_confirmation','32_winner_load_attribution','33_profile_driven_copy_prefetch','34_copy_prefetch_followup','35_copy_prefetch_spatial_unroll']:
        for p in sorted((ROOT/'archives/experiments'/step).rglob('*summary-export-*.tar.gz')):
            assert Path(str(p)+'.sha256').read_text().split()[0]==sha(p)
            with tarfile.open(p) as t:
                for m in t.getmembers():
                    assert m.isfile() and not m.name.endswith(('.s','.disassembly.txt','.tar.gz','.tar.gz.sha256','.perf.data')) and '.perf.script.' not in m.name,m.name
            returns[str(p.relative_to(ROOT))]=sha(p)
    draft_snapshots={}
    for p in sorted(list((ROOT/'archives/experiments').glob('*/local_preparation_sources*.tar.gz'))+list((ROOT/'archives/experiments').glob('*/profile_sources.tar.gz'))):
        side=Path(str(p)+'.sha256')
        assert side.is_file() and side.read_text().split()[0]==sha(p)
        draft_snapshots[str(p.relative_to(ROOT))]=sha(p)
    with ZipFile(ROOT/'archives/experiments/10_shape_specialization/documentation_before/resources/sources/kernel_sources.zip') as z:
        original_handoff_hash=hashlib.sha256(z.read('docs/optimization_95_handoff.txt')).hexdigest()
    assert sha(ROOT/'docs/optimization_95_handoff.txt')==original_handoff_hash
    manifest=read(ROOT/'resources/manifest.json');assert manifest['submission_ready'] is False
    entries=[];oldres=read(ROOT/'archives/experiments/10_shape_specialization/documentation_before/resources/manifest.json')
    prior={x['file']:x for x in oldres['files']}
    for item in manifest['files']:
        p=ROOT/'resources'/item['file'];assert sha(p)==item['sha256']
        if 'source_files' in item:
            with ZipFile(p) as z:
                assert set(z.namelist())=={x['file'] for x in item['source_files']}
                for source in item['source_files']:
                    assert sha(ROOT/source['file'])==source['sha256']==hashlib.sha256(z.read(source['file'])).hexdigest()
        else:
            assert sha(ROOT/item['source'])==item['source_sha256']==item['sha256']
            assert item['sha256']==prior[item['file']]['sha256'],'Unexpected report/assignment/slide/latex export change'
        entries.append(item['file'])
    return {'passed':True,'scope':'hash-only source/package/archive/resource and additive metadata audit','baseline_entries':len(old),'baseline_entries_unchanged':len(old)-len(changed),'intended_changed_paths':sorted(changed),'original_scientific_fields':originals,'frozen_manifests':manifests,'new_source_packages':packages,'new_preparation_source_snapshots':draft_snapshots,'original_handoff_matches_before_package_sha256':original_handoff_hash,'root_result_archives_with_verified_sidecars':root_archives,'filtered_returns_verified_no_raw_assembly_members':returns,'resource_files_source_and_export_verified':entries,'original_primary_reports_slides_notes_calculations_latex_exports_unchanged':True,'resources_submission_ready':False,'native_libraries_loaded_or_assembly_inspected_on_Mac':False,'limits':'Native/raw pair equality and ECE binary protections are separately evidenced in each native controller and return verification.'}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);a=p.parse_args();d=audit()
    with a.output.open('x') as f:json.dump(d,f,indent=2);f.write('\n')
    print(json.dumps({k:d[k] for k in ['passed','baseline_entries','baseline_entries_unchanged','intended_changed_paths','resources_submission_ready']},indent=2))
