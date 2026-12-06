#!/usr/bin/env python3
"""Audit identified ECE output only; never manufacture pending results."""
import hashlib,itertools,json,re
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
marker=R/'results/latest_target.txt'
if not marker.exists():raise SystemExit('Native evidence: _____ <to do>')
run=R/marker.read_text().strip();load=lambda f:json.loads((run/f).read_text())
assert not (run/'failure.json').exists(),'This attempt failed; inspect failure.json'
complete=load('complete.json');v=load('validation.json');p=load('layout_proof.json');h=load('validation_100.json');a=load('assembly.json');t=load('tile_entry_checks.json')
assert complete['passed'] and complete['mode']=='target'
assert complete['baseline_configuration']=='verified-source-matched-compiler'
assert all(stage['exit_code']==0 for stage in complete['stages'])
binary=sha(R/'build/libp2.so')
assert v['summary']['lib_sha256']==p['summary']['lib_sha256']==h['summary']['lib_sha256']==t['lib_sha256']==binary
assert v['summary']['native_target_validated'] and all(r['passed'] for r in v['records'])
assert v['summary']['checks']==len(v['records']) and v['summary']['worst_max_abs']==max(r['max_abs'] for r in v['records'])
variants=json.loads((R/'configs/variants.json').read_text());names=[d['name'] for d in variants]
assert len(variants)==39 and v['summary']['real_cases']==500 and v['summary']['real_variants']==list(range(39))
cases=json.loads((R/'data/cases/cases.json').read_text());assert len(cases)==500
synthetic={(f'synthetic-{C}-{S}-{O}-bias{bias}-rep{rep}',name,'FP64') for C,S,O in itertools.product([1,3,16,17],[1,7,8,15,16,17,23,24,25],[1,3,4,5,6,7,8,9,13]) for bias in [False,True] for rep in [0,1] for name in names}
real={(c['case_id'],name,ref) for c in cases for name in names+['opencv_4.12'] for ref in ['FP64','captured OpenCV']}
keys={(r['case'],r['variant'],r['reference']) for r in v['records']}
assert len(keys)==len(v['records'])==90544 and keys==synthetic|real,'Incomplete or duplicate numerical coverage'
assert p['summary']['packed_tensor_bytes_per_direct_context']==p['summary']['direct_conversion_invocations']==0 and all(r['passed'] for r in p['records'])
direct_names={d['name'] for d in variants if d['kind']=='direct' and not d.get('pressure_control')}
assert p['summary']['cases']==500 and p['summary']['checks']==len(p['records'])==500*len(direct_names)
assert {(r['case'],r['variant']) for r in p['records']}=={(c['case_id'],n) for c in cases for n in direct_names}
assert h['summary']['cases']==len(h['records'])==5000 and all(r['opencv']['passed'] and r['FP64']['passed'] for r in h['records'])
assert h['summary']['selection_sha256']==sha(R/'results/processed/selection.json')
assert a['all_arithmetic_expectations_passed'] and sha(R/a['assembly'])==a['assembly_sha256']
assert t['passed'] and t['function_count']==36 and len(t['records'])==216
functions={d['function'] for d in variants if d['kind']=='direct'}|{'packed_4','packed_12'}
assert {(r['function'],r['C']) for r in t['records']}=={(f,C) for f in functions for C in [1,2,3,16,64,256]}
assert all(r['passed'] for r in t['records'])
guard_shapes=set()
for d in variants:
 M,N=(8,d['P']) if d['kind']=='packed' else (d.get('M',0),d.get('N',0))
 if not M:continue
 guard_shapes.update((C,N+ds,M+do) for C in [1,3,17] for do in [-1,0,1] for ds in [-1,0,1] if M+do>0 and N+ds>0)
guard_shapes.update((17,S,9) for S in [63,64,65,255,256,257])
guard_calls=len(guard_shapes)*4*len(variants)
for f in ['guard_pages.log','sanitizers.log']:
 text=(run/f).read_text();match=re.search(r'^PASS: (\d+) optimized-library calls across (\d+) shapes;',text,re.M)
 assert match and (int(match[1]),int(match[2]))==(guard_calls,len(guard_shapes))
 assert not any(s in text for s in ['runtime error:','ERROR: AddressSanitizer','ERROR: LeakSanitizer'])
san=next(s for s in complete['stages'] if s['name']=='sanitizer_build')
assert '-fno-sanitize-recover=all' in san['argv']
identities=load('artifact_identities.json')
assert set(identities)=={'build/libp2.so','build/p2.intel.s','build/libp2.disassembly.txt','build/compiler.txt','build/command.txt','build/guard_pages','build/guard_sanitized'}
assert all(sha(R/path)==digest for path,digest in identities.items())
files=['complete.json','validation.json','layout_proof.json','validation_100.json','assembly.json','tile_entry_checks.json','guard_pages.log','sanitizers.log','artifact_identities.json']
report={'status':'native artifacts checked','run':str(run.relative_to(R)),'binary_sha256':binary,'checks':v['summary']['checks'],'guarded_calls':guard_calls,'sanitized_calls':guard_calls,'zero_storage_checks':p['summary']['checks'],'hundred_image_layer_cases':5000,'evidence_sha256':{f:sha(run/f) for f in files},'scope':'isolated Conv+bias; baseline-path attribution and performance conclusions require review'}
(R/'evidence/report_claim_audit.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
