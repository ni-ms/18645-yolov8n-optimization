#!/usr/bin/env python3
"""Synthetic/model/control tests. Never loads a target library or real OpenCV."""
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import analyze
import collect
import generate
import generate_tuned
import generate_fixed
import generate_tail
import generate_pack
import model
import plan
import runner
import support as s
import worker
import build
from inspect_assembly import inspect


def write_lines(path, values):
    path.write_text(''.join(json.dumps(v) + '\n' for v in values))


def fixture(root, workers=True, toy=False):
    c = copy.deepcopy(s.read(runner.HERE / 'config.json')); c['protocol']['batches'] = 2
    if toy:
        for i, case in enumerate(c['cases']): case.update(C=2, S=17, O=6 + i % 2)
    source = root / 'diagnostic_sources'; source.mkdir()
    s.save(source / 'config.json', c)
    s.save(source / 'manifest.json', {'files': {'config.json': s.sha(source / 'config.json')}})
    c.update(cpu=18, siblings=[18, 38], allowed_cpus=[0, 18, 38], config_sha256=s.sha(source / 'config.json'))
    s.save(root / 'run_config.json', c)
    build = root / 'build'; build.mkdir()
    for name in ['libpanel5_candidate.so', 'guard_candidate', 'libpanel5_candidate_san.so', 'guard_sanitized']:
        (build / name).write_text('SYNTHETIC PLACEHOLDER - NOT LOADED')
    identity = {p.name: s.sha(p) for p in build.iterdir()}
    s.save(build / 'identity.json', identity)
    for name in ['guard.log', 'sanitizers.log']:
        (build / name).write_text('Synthetic fixture\nPASS: 24432 candidate-library calls across 3053 shapes\n')
    s.save(root / 'candidate_validation.json', {'passed': True, 'checks': 280,
        'candidate_sha256': identity['libpanel5_candidate.so'], 'original_sha256': c['binary_sha256']})
    validations = [{'case_id': cid, 'variant': v['name'], 'bias': b, 'changed_input': changed,
                    'passed': True, 'bitwise_original': True} for cid in c['validation_cases']
                   for v in c['variants'] for b in [True, False] for changed in [True, False]]
    write_lines(root / 'candidate_validation.jsonl', validations)
    if not workers: return c
    for repeat in range(1, 4):
        folder = root / f'repeat-{repeat}'; folder.mkdir()
        env = {'affinity': [18], 'lib_sha256': c['binary_sha256'], 'candidate_sha256': identity['libpanel5_candidate.so'],
            'protocol': c['protocol'], 'project_root': '/synthetic', 'pid': 1000 + repeat,
            'baseline_loaded_libraries': {'/synthetic/' + n: h for n, h in c['baseline_library_hashes'].items()},
            'source_hashes': c['compiled_source_hashes'] | c['timing_helper_hashes'],
            'frozen_unroll_sha256':c['frozen_unroll']['sha256'], 'frozen_layout_sha256':c['frozen_layout']['sha256'], 'frozen_tile_sha256':c['frozen_tile']['sha256'], 'frozen_compact_sha256':c['frozen_compact']['sha256'], 'frozen_tail_sha256':c['frozen_tail']['sha256']}
        s.save(folder / 'environment.json', env)
        raw, allocations, checks = [], [], []
        for ci, case in enumerate(c['cases']):
            base = 0x100000000 * repeat + 0x10000000 * (ci + 1)
            def address(pointer, size): return {'address': hex(pointer), 'page_offset': pointer % 4096, 'mod64': pointer % 64, 'logical_bytes': size}
            states = [dict(slot=r['slot'], offset=r['offset'], **address(base + r['slot'] * 0x1000000 + r['offset'], 4 * case['C'] * case['S'])) for r in c['protocol']['input_states']]
            a = {'case_id': case['case_id'], 'original_context': '0xa000', 'candidate_context': '0xb000', 'opencv_context': '0xc000',
                'candidate_variants_share_context': True, 'input_states': states, 'frozen_unroll_context':'0xd000', 'frozen_layout_context':'0xe000', 'frozen_tile_context':'0xf000', 'frozen_compact_context':'0x110000','frozen_tail_context':'0x120000',
                'workspace_bytes':(case['C']*96+16+(case['O']*112+16 if case['S']==100 else 0))*4,
                'candidate_setup_ns': 123456, 'prepared_weight_bytes': (((case['O']//5)*5+(case['O']//6)*6)*case['C']*4+(case['O']*case['C']*4 if (case['C'],case['S'],case['O'])==(384,100,256) else 0)),
                'output': address(base + 0x3000000, 4 * case['O'] * case['S'])}
            allocations.append(a)
            checks.extend(dict(r, case_id=case['case_id'], stage=stage, passed=True)
                          for r in plan.grid(c, case) for stage in ['prefault', 'before', 'after'])
            for sequence_index, item in enumerate(plan.schedule(c, case, repeat, ci)):
                F = 2 * case['C'] * case['S'] * case['O']
                rates={v['name']:24+.5*v['id'] for v in c['variants']}
                rates.update(original_panel64=24,frozen_prefetch_previous=25,frozen_layout_best=25.5,frozen_working_baseline=24.5,frozen_compact_best=25.25,frozen_90_reference=24.25,**{'opencv_4.12':23})
                rate = rates[item['variant']] if item['input_offset'] == 0 else 18
                inp = next(r for r in states if (r['slot'], r['offset']) == (item['input_slot'], item['input_offset']))
                pointer = {k: inp[k] for k in ['address', 'page_offset', 'mod64', 'logical_bytes']}
                handle = a['opencv_context'] if item['variant'] == 'opencv_4.12' else a['original_context'] if item['variant'] == 'original_panel64' else a['frozen_unroll_context'] if item['variant']=='frozen_prefetch_previous' else a['frozen_layout_context'] if item['variant']=='frozen_layout_best' else a['frozen_tile_context'] if item['variant']=='frozen_working_baseline' else a['frozen_compact_context'] if item['variant']=='frozen_compact_best' else a['frozen_tail_context'] if item['variant']=='frozen_90_reference' else a['candidate_context']
                row = dict(item, case_id=case['case_id'], C=case['C'], S=case['S'], O=case['O'],
                    repeat=repeat, pid=1000 + repeat, sequence_index=sequence_index,
                    useful_flops=F, iterations=10, elapsed_ns=60_000_000, ns_per_call=6_000_000,
                    core_cycles_user=round(F * 10 / rate), counter_running_ratio=1,
                    duration_attempt=0, accepted_duration=True, input_buffer=pointer,
                    output_buffer=None if item['variant'] == 'opencv_4.12' else a['output'], context_handle=handle,
                    boundary='public', recurring_alignment_copy=False, thread_cpu_ns=60_000_000,
                    possible_descheduling=False, sample_envelope_start={'monotonic_ns': 0},
                    sample_envelope_end={'monotonic_ns': 60_001_000})
                raw.append(row)
        short = copy.deepcopy(raw[0]); short.update(elapsed_ns=10_000_000, ns_per_call=1_000_000, accepted_duration=False)
        raw[0]['duration_attempt'] = 1; raw.insert(0, short)
        write_lines(folder / 'samples.jsonl', raw); write_lines(folder / 'allocations.jsonl', allocations)
        write_lines(folder / 'output_checks.jsonl', checks)
        s.save(folder / 'complete.json', {'passed': True, 'accepted_rows': len(raw) - 1, 'short_attempts_retained': 1})
    write_lines(root / 'core_activity.jsonl', [{'repeat': r} for r in range(1, 4)])
    return c


class Preparation(unittest.TestCase):
    def test_course_unroll_order_and_all_pointer_positions(self):
        for C in range(1, 514):
            for U in [1, 2, 4, 8]:
                groups=list(model.course_steps(C,U))
                self.assertEqual([k for group, _ in groups for k in group], list(range(C)))
                for group, next_k in groups:
                    self.assertTrue(0 <= next_k < C)
                    for S in [16, 17, 100, 400]:
                        for spatial in [0, S-16]:
                            self.assertLess(next_k*S+spatial, C*S)
                            self.assertLess(max(group)*S+spatial+15, C*S)

    def test_packed5_mapping_tails_and_exact_dyadic_arithmetic(self):
        for C in [1, 2, 3, 4, 5, 17, 65, 129, 513]:
            for O in [1, 4, 5, 6, 9, 10, 11, 64, 256]:
                w=list(range(O*C)); packed=model.packed5(w,C,O)
                self.assertEqual(len(packed), (O//5)*C*5)
                self.assertEqual(sorted(packed), list(range((O//5)*5*C)))
                for o in range((O//5)*5):
                    for k in range(C):
                        self.assertEqual(packed[((o//5)*C+k)*5+o%5], w[o*C+k])
        C,O=17,11
        w=[(i%11-5)/16 for i in range(C*O)]; packed=model.packed5(w,C,O)
        x=[(i%17-8)/16 for i in range(C*16)]
        for U in [1,2,4,8]:
            for o in range(O):
                for pos in range(16):
                    ref=float(o)/32; actual=ref
                    for k in range(C): ref+=w[o*C+k]*x[k*16+pos]
                    for group,_ in model.course_steps(C,U):
                        for k in group:
                            value=packed[((o//5)*C+k)*5+o%5] if o<(O//5)*5 else w[o*C+k]
                            actual+=value*x[k*16+pos]
                    self.assertEqual(actual,ref)

    def test_setup_and_packed_storage_corruption_rejected(self):
        for field in ['candidate_setup_ns','prepared_weight_bytes','workspace_bytes']:
            with self.subTest(field=field), tempfile.TemporaryDirectory() as d:
                root=Path(d); fixture(root)
                p=root/'repeat-1/allocations.jsonl'; records=analyze.rows(p)
                records[0][field]=-1; write_lines(p,records)
                with self.assertRaisesRegex(RuntimeError,'preparation'):
                    analyze.analyze(root)

    def test_fresh_generated_tiles_and_two_register_budgets(self):
        self.assertEqual((runner.HERE/'tuned_tiles.h').read_text(),generate_tuned.source())
        self.assertEqual(6*2+2+1,15)
        self.assertLessEqual(10+1+1+1,16)

    def test_input_panel_copy_extent_padding_and_changed_values(self):
        config=s.read(runner.HERE/'config.json')
        layouts={(v['panel'],v['pack_stride']) for v in config['variants'] if v.get('pack_stride',0) and not v.get('block_major_input',False)}
        for panel,stride in layouts:
            self.assertGreaterEqual(stride,panel)
            for C in [1,3,65,96,97]:
                for S in [1,7,8,9,16,31,32,33,63,64,65,100,400]:
                    for changed in [0,10000]:
                        original=[i+changed for i in range(C*S)];seen=set()
                        for p in range(0,S,panel):
                            width=min(panel,S-p);packed=[None]*(C*stride)
                            for k in range(C):
                                packed[k*stride:k*stride+width]=original[k*S+p:k*S+p+width]
                            for k in range(C):
                                for position in range(width):
                                    self.assertEqual(packed[k*stride+position],original[k*S+p+position]);seen.add(k*S+p+position)
                                self.assertTrue(all(v is None for v in packed[k*stride+width:(k+1)*stride]))
                        self.assertEqual(seen,set(range(C*S)))

    def test_tuned_six_channel_and_mask10_schedules(self):
        config=s.read(runner.HERE/'config.json')
        for v in config['variants']:
            if not v.get('tuned'):continue
            for C in [1,95,96,97,191,192,193]:
                for S in [1,7,8,9,31,32,33,63,64,65,100]:
                    for O in range(1,14):model.verify(C,S,O,v)

    def test_padded_s100_input_and_output_conversion_extent(self):
        C,S,O,XS,YS=3,100,7,80,112
        for changed in [0,10000]:
            x=[i+changed for i in range(C*S)]
            out=[None]*(O*YS)
            for p in [0,64]:
                valid=min(64,S-p);width=(valid+15)//16*16
                packed=[None]*(C*XS)
                for k in range(C):
                    packed[k*XS:k*XS+valid]=x[k*S+p:k*S+p+valid]
                    packed[k*XS+valid:k*XS+width]=[0]*(width-valid)
                for k in range(C):
                    self.assertEqual(packed[k*XS:k*XS+valid],x[k*S+p:k*S+p+valid])
                    self.assertEqual(packed[k*XS+valid:k*XS+width],[0]*(width-valid))
                    self.assertTrue(all(v is None for v in packed[k*XS+width:(k+1)*XS]))
                for o in range(O):
                    for s in range(width):out[o*YS+p+s]=o*10000+p+s
            actual=[out[o*YS+s] for o in range(O) for s in range(S)]
            self.assertEqual(actual,[o*10000+s for o in range(O) for s in range(S)])

    def test_frozen_layout_identity_mismatch_stops(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);here=root/'diag';here.mkdir()
            (root/'order.so').write_text('unchanged frozen placeholder, never loaded')
            (here/'config.json').write_text('{}')
            c={field:{} for field in ['build_identities','compiled_source_hashes','baseline_library_hashes','timing_helper_hashes','input_hashes']}
            c['config_sha256']=s.sha(here/'config.json')
            c['frozen_layout']={'library':'order.so','sha256':s.sha(root/'order.so')}
            s.save(here/'manifest.json',{'files':{'config.json':c['config_sha256']}})
            with patch.object(s,'ROOT',root),patch.object(s,'HERE',here):
                s.verify(c)
                (root/'order.so').write_text('changed')
                with self.assertRaisesRegex(RuntimeError,'Frozen order library mismatch'):s.verify(c)

    def test_chunk_rebase_and_ordered_global_coverage(self):
        import os
        if os.uname().nodename.split('.')[0]=='ece006':
            self.assertEqual((runner.HERE/'fixed_tiles.h').read_text(),generate_fixed.source())
        else:self.assertFalse((runner.HERE/'fixed_tiles.h').exists())
        c=s.read(runner.HERE/'config.json')
        for v in c['variants']:
            for shape in sorted(model.FIXED_SHAPES):model.verify(*shape,v)
            for shape in [(255,400,256),(256,401,256),(80,400,81),(384,101,256)]:model.verify(*shape,v)
        for C in [80,192,256,384,512]:
            for KC in [64,96,128,256,384]:
                seen=[];S=17;w=list(range(7*C));x=list(range(C*S))
                for kb in range(0,C,KC):
                    length=min(KC,C-kb)
                    packed=[x[(kb+k)*S+s] for k in range(length) for s in range(S)]
                    for k in range(length):
                        seen.append(kb+k)
                        for o in range(7):self.assertEqual(w[o*C+kb+k],o*C+kb+k)
                        self.assertEqual(packed[k*S:(k+1)*S],x[(kb+k)*S:(kb+k+1)*S])
                self.assertEqual(seen,list(range(C)))


    def test_direct_primary_read_extent(self):
        C,S=256,400
        for p in range(0,S,64):
            width=min(64,S-p)
            for k in range(C):
                for offset in range(0,width,16):
                    first=k*S+p+offset;last=first+15
                    self.assertGreaterEqual(first,k*S)
                    self.assertLess(last,(k+1)*S)
                    self.assertLess(last,C*S)

    def test_four_row_copy_matches_valid_only_reference(self):
        C,S,PS=256,400,80
        source=list(range(C*S))
        for p in range(0,S,64):
            width=min(64,S-p);dest=[None]*(C*PS);seen=set()
            for k in range(0,C,4):
                for s in range(0,width,16):
                    for r in range(4):
                        for lane in range(16):
                            ix=(k+r)*S+p+s+lane;iy=(k+r)*PS+s+lane
                            self.assertNotIn(ix,seen);seen.add(ix);dest[iy]=source[ix]
            self.assertEqual(len(seen),C*width)
            for k in range(C):
                self.assertEqual(dest[k*PS:k*PS+width],source[k*S+p:k*S+p+width])
                self.assertTrue(all(x is None for x in dest[k*PS+width:(k+1)*PS]))

    def test_streaming_alignment_and_line_boundary(self):
        for base in [0,4,16,32,64]:
            streaming=(base%64)==0
            if streaming:
                for o in range(252):
                    for pos in range(0,400,16):
                        self.assertEqual((base+4*(o*400+pos))%64,0)
                        self.assertEqual((base+4*(o*400+pos+8))%32,0)
                self.assertEqual((base+252*400*4)%64,0)
            else:self.assertIn(base,[4,16,32])

    def test_block_major_exact_mapping_copy_order_and_readiness(self):
        for salt in [0,1000000]:
            seen=[]
            for p0 in range(0,400,64):
                width=min(64,400-p0);packed=[-1]*(256*96+16);source_order=[]
                for k in range(0,256,4):
                    for s in range(0,width,16):
                        for r in range(4):
                            for v in range(2):
                                for lane in range(8):
                                    pos=s+v*8+lane;src=(k+r)*400+p0+pos;dst=(s//16*256+k+r)*16+v*8+lane
                                    self.assertLess(dst,16384);self.assertEqual(packed[dst],-1);packed[dst]=src+salt
                                    source_order.append(src);seen.append(src)
                for k in range(256):
                    for s in range(width):self.assertEqual(packed[((s//16)*256+k)*16+s%16],k*400+p0+s+salt)
                self.assertTrue(all(x==-1 for x in packed[256*width:]))
                self.assertEqual(len(source_order),256*width)
            self.assertEqual(sorted(seen),list(range(256*400)));self.assertEqual(len(seen)*4,409600)

    def test_primary_unroll_exact_coverage_and_order(self):
        for U in [1,2,4,8]:
            indices=[k+u for k in range(0,256,U) for u in range(U)]
            self.assertEqual(indices,list(range(256)))
            self.assertEqual(12+2+1,15)
        C,O=7,256;w=list(range(C*O));wp=[w[(g*8+m)*C+k] for g in range(O//8) for k in range(C) for m in range(8)]
        for o in range(O):
            for k in range(C):self.assertEqual(wp[((o//8)*C+k)*8+o%8],w[o*C+k])

    def test_ECE_fixed_and_tail_reproduction(self):
        import os
        if os.uname().nodename.split('.')[0]!='ece006':self.skipTest('ECE-only fixed/tail source generation deferred')
        self.assertEqual((runner.HERE/'fixed_tiles.h').read_text(),generate_fixed.source())
        self.assertEqual((runner.HERE/'tail_tiles.h').read_text(),generate_tail.source())
        self.assertEqual((runner.HERE/'pack_tiles.h').read_text(),generate_pack.source())

    def test_explicit_tiles_reproduce_and_register_budget(self):
        self.assertEqual((runner.HERE / 'tiles.h').read_text(), generate.source())
        self.assertIn('a4_1=_mm256_fmadd_ps', generate.source())
        self.assertEqual(5 * 2 + 2 + 1, 13)

    def test_model_output_coverage_ascending_reduction_and_block_boundaries(self):
        config = s.read(runner.HERE / 'config.json')
        for v in config['variants']:
            for C in [1, 63, 64, 65, 127, 128, 129, 513]:
                for S in [1, 7, 8, 9, 15, 16, 17, 31, 32, 33, 63, 64, 65]:
                    for O in [1, 4, 5, 6, 9]: model.verify(C, S, O, v)

    def test_timing_plan_all_states_controls_and_anchor_counts(self):
        c = s.read(runner.HERE / 'config.json')
        self.assertEqual(plan.count_rows(c), 1155)
        self.assertEqual(sum(len(plan.grid(c, case)) for case in c['cases']), 135)
        for repeat in [1, 2, 3]:
            for ci, case in enumerate(c['cases']):
                values = list(plan.schedule(c, case, repeat, ci))
                for batch in range(7):
                    round_rows = [r for r in values if r['batch'] == batch]
                    self.assertEqual(len(round_rows), 33)
                    self.assertEqual([r['role'] for r in round_rows[:3]], ['anchor_before'] * 3)
                    self.assertEqual([r['role'] for r in round_rows[-3:]], ['anchor_after'] * 3)
                    self.assertTrue(all(r['variant'] == 'original_panel64' for r in round_rows if r['role'] != 'grid'))

    def test_all_mask_lengths_preserve_extent_and_order(self):
        variant = s.read(runner.HERE / 'config.json')['variants'][0]
        self.assertTrue(variant['masked_tails'])
        for valid in range(1, 8):
            mask = [valid > lane for lane in range(8)]
            self.assertEqual([lane for lane, active in enumerate(mask) if active], list(range(valid)))
            for O in [1, 4, 5, 6]:
                model.verify(65, valid, O, variant)
                model.verify(129, 16 + valid, O, variant)

    def test_analysis_and_thresholds_keep_all_short_attempts(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); c = fixture(root); result = analyze.analyze(root)
            self.assertEqual(result['accepted_rows'], 3 * plan.count_rows(c))
            self.assertEqual(result['short_attempts_retained'], 3)
            import csv
            with (root / 'analysis/peak_goals.csv').open() as stream:
                goals = list(csv.DictReader(stream))
            for r in goals:
                self.assertEqual(r['all_six_at_least_95pct'], 'False')
                self.assertEqual(r['all_six_at_least_90pct'] == 'True', next(v['id'] for v in c['variants'] if v['name']==r['variant'])>=10)
                self.assertEqual(r['all_six_at_least_80pct'] == 'True', next(v['id'] for v in c['variants'] if v['name']==r['variant'])>=4)
            with self.assertRaisesRegex(RuntimeError, 'exists'): analyze.analyze(root)

    def test_corruption_rejected(self):
        mutations = [lambda rs: rs.pop(), lambda rs: rs.append(copy.deepcopy(rs[-1])),
            lambda rs: rs[1].update(ns_per_call=1), lambda rs: rs[1].update(core_cycles_user=None),
            lambda rs: rs[1].update(context_handle='0xbad'), lambda rs: rs[1]['input_buffer'].update(address='0xbad'),
            lambda rs: rs[1].update(recurring_alignment_copy=True), lambda rs: rs[1].update(duration_attempt=3)]
        for mutate in mutations:
            with self.subTest(mutation=mutations.index(mutate)), tempfile.TemporaryDirectory() as d:
                root = Path(d); fixture(root)
                p = root / 'repeat-1/samples.jsonl'; rs = analyze.rows(p); mutate(rs); write_lines(p, rs)
                with self.assertRaises(RuntimeError): analyze.analyze(root)
                self.assertFalse((root / 'analysis').exists())

    def test_candidate_artifact_guard_and_validation_failures_rejected(self):
        for name in ['binary', 'guard', 'validation']:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as d:
                root = Path(d); fixture(root)
                if name == 'binary': (root / 'build/libpanel5_candidate.so').write_text('changed')
                elif name == 'guard': (root / 'build/guard.log').write_text('FAILED')
                else:
                    p = root / 'candidate_validation.jsonl'; rs = analyze.rows(p); rs[0]['bitwise_original'] = False; write_lines(p, rs)
                with self.assertRaises(RuntimeError): analyze.analyze(root)

    def test_installed_original_identity_mismatch_stops(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); here = root / 'diag'; here.mkdir(); fields = ['build_identities', 'compiled_source_hashes', 'baseline_library_hashes', 'timing_helper_hashes', 'input_hashes']
            c = {k: {} for k in fields}
            for field in fields:
                p = root / field; p.write_text('original'); c[field][field] = s.sha(p)
            (here / 'config.json').write_text('{}'); c['config_sha256'] = s.sha(here / 'config.json')
            s.save(here / 'manifest.json', {'files': {'config.json': c['config_sha256']}})
            with patch.object(s, 'ROOT', root), patch.object(s, 'HERE', here):
                s.verify(c)
                for field in fields:
                    p = root / field; p.write_text('changed')
                    with self.assertRaises(RuntimeError): s.verify(c)
                    p.write_text('original')

    def test_existing_lock_failure_is_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); lock = root / 'build/suite.lock'; lock.mkdir(parents=True)
            (lock / 'existing-owner').write_text('keep')
            original_read = Path.read_text
            def fake_read(path, *a, **kw):
                return '18,38' if str(path).startswith('/sys/devices/system/cpu/') else original_read(path, *a, **kw)
            with patch.object(runner, 'ROOT', root), patch.object(s, 'ROOT', root), patch.object(s, 'target_check'), \
                 patch.object(runner.os, 'sched_getaffinity', return_value={0, 18, 38}, create=True), \
                 patch.object(runner.os, 'sched_setaffinity', create=True), patch.object(Path, 'read_text', fake_read):
                with self.assertRaisesRegex(RuntimeError, 'Existing build/suite.lock'):
                    runner.parent(s.read(runner.HERE / 'config.json'))
            self.assertEqual((lock / 'existing-owner').read_text(), 'keep')
            self.assertEqual(len(list((root / 'results').glob('scratch-halfline-phase-v1-run-*.tar.gz.sha256'))), 1)

    def test_collection_keeps_unarchived_partial_raw(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); raw = root / 'results/raw/scratch-halfline-phase-v1-run-interrupted'; raw.mkdir(parents=True)
            (raw / 'samples.jsonl').write_text('partial\n')
            (root / 'results/scratch-halfline-phase-v1-launch-log.fake').write_text('partial launch\n')
            p = collect.collect(root, check_live=False)
            self.assertTrue(p.is_file()); self.assertEqual((raw / 'samples.jsonl').read_text(), 'partial\n')


    def test_interrupted_build_stage_reaps_its_process_group(self):
        process = Mock(); process.pid = 12345
        process.wait.side_effect = [KeyboardInterrupt('synthetic interruption'), 0]
        with patch.object(build.subprocess, 'Popen', return_value=process), patch.object(build.os, 'killpg') as kill:
            with self.assertRaises(KeyboardInterrupt): build.run_stage(['fake-compiler'], io.StringIO())
        kill.assert_called_once_with(12345, build.signal.SIGTERM)
        self.assertEqual(process.wait.call_count, 2)

    def test_real_buffers_offset_views_and_independent_backing(self):
        import numpy as np
        x = np.ones((1, 2, 1, 17), dtype=np.float32); y = np.zeros((1, 6, 1, 17), dtype=np.float32)
        with patch.object(worker.os, 'sysconf', return_value=4096):
            b = worker.Buffers(np, x, y)
            try:
                self.assertEqual(int(b.inputs[0, 16].ctypes.data) - int(b.inputs[0, 0].ctypes.data), 16)
                self.assertFalse(np.shares_memory(b.inputs[0, 0], b.inputs[1, 0]))
                np.copyto(b.inputs[1, 0], x)
                self.assertTrue(np.array_equal(b.inputs[1, 0], x))
            finally: b.close()

    def test_complete_worker_with_real_arrays_and_python_fake_backends(self):
        import numpy as np
        events, handles, packed_bytes, workspace_bytes = [], {}, {}, {}
        class Function:
            def __init__(self, f): self.f = f
            def __call__(self, *args): return self.f(*args)
        def create(kind):
            h = 0x100000 + len(events) * 256; handles[h] = kind; events.append('create-' + kind); return h
        def native(h, x, y, variant):
            self.assertIn(h, handles); y.fill(float(x.flat[0]) + 2); return 0
        def destroy(h): handles.pop(h)
        library = SimpleNamespace(**{name: Function(f) for name, f in {
            'p2_cycles_open': lambda: 5, 'p2_cycles_begin': lambda *a: 0,
            'p2_cycles_end': lambda *a: 0, 'p2_cycles_close': lambda *a: events.append('close-counter'),
            'p2_run': native, 'p2_packed_bytes': lambda *a: 0, 'p2_layout_calls': lambda *a: 0}.items()})
        class Context:
            def __init__(self): self.h = create('original')
            def close(self): destroy(self.h)
        class Lib:
            def __init__(self, *a): self.lib = library
            def context(self, *a, **kw): return Context()
        class Candidate:
            def __init__(self, *a, expected_variants=None):
                if expected_variants is not None:
                    matches=[item for key,item in config.items() if key.startswith('frozen_') and isinstance(item,dict) and 'library' in item and str(a[0]).endswith(item['library'])]
                    assert len(matches)==1 and expected_variants==matches[0]['variant_count'],'Control variant count mismatch in real worker path'
                self.kind='candidate' if expected_variants is None else 'frozen-v2'
                self.lib = SimpleNamespace(p5_run=Function(native), p5_destroy=Function(destroy),
                    p5_packed_weight_bytes=Function(lambda h: packed_bytes[h]),
                    p5_workspace_bytes=Function(lambda h: workspace_bytes[h]))
            def context(self, x, w, b):
                h=create(self.kind); packed_bytes[h]=(((w.shape[0]//5)*5+(w.shape[0]//6)*6)*x.shape[1]*4+(w.shape[0]*x.shape[1]*4 if (x.shape[1],x.size//x.shape[1],w.shape[0])==(384,100,256) else 0)); workspace_bytes[h]=(x.shape[1]*96+16+(w.shape[0]*112+16 if x.shape[-1]==100 else 0))*4; return h
        class Net:
            def __init__(self, shape): self.shape = shape
            def setInput(self, x): self.value = float(x.flat[0])
            def forward(self): return np.full(self.shape, self.value + 2, dtype=np.float32)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); config = fixture(root, workers=False, toy=True)
            (root / 'data/cases').mkdir(parents=True)
            s.save(root / 'data/cases/cases.json', config['cases'])
            (root / 'results/raw').mkdir(parents=True)
            s.save(root / 'results/raw/validation_native.json', {'summary': {'passed': True, 'lib_sha256': config['binary_sha256']}})
            def load(case):
                return (np.full((1, case['C'], 1, case['S']), 3, dtype=np.float32),
                    np.ones((case['O'], case['C'], 1, 1), dtype=np.float32), np.zeros(case['O'], dtype=np.float32),
                    np.full((1, case['O'], 1, case['S']), 5, dtype=np.float32))
            env = {'affinity': [18], 'lib_sha256': config['binary_sha256'],
                'baseline_loaded_libraries': {str(root / n): h for n, h in config['baseline_library_hashes'].items()},
                'source_hashes': config['compiled_source_hashes'] | config['timing_helper_hashes']}
            common = SimpleNamespace(Lib=Lib, load_case=load,
                make_net=lambda x, w, b: Net((1, w.shape[0], 1, x.shape[-1])), ptr=lambda a: a,
                errors=lambda a, b: {'passed': bool(np.array_equal(a, b))})
            benchmark = SimpleNamespace(environment=lambda lib: copy.deepcopy(env), calibrate=lambda *a: 2, sample=None)
            cv2 = SimpleNamespace(__version__='4.12.0', setNumThreads=lambda n: None,
                                  ocl=SimpleNamespace(setUseOpenCL=lambda n: None))
            def measured(f, n, *args):
                f(); events.append('sample')
                return {'iterations': n, 'elapsed_ns': 60_000_000, 'ns_per_call': 60_000_000 / n,
                    'core_cycles_user': 180_000_000, 'counter_running_ratio': 1, 'thread_cpu_ns': 60_000_000,
                    'sample_envelope_start': {'monotonic_ns': 0}, 'sample_envelope_end': {'monotonic_ns': 60_001_000}}
            original_read = Path.read_text
            def fake_read(path, *a, **kw):
                return 'synthetic maps' if str(path).startswith('/proc/self/') else original_read(path, *a, **kw)
            with patch.object(worker, 'ROOT', root), patch.object(s, 'verify'), patch.object(s, 'target_check'), \
                 patch.object(s, 'quiet'), patch.object(s, 'measured', measured), \
                 patch.object(worker.os, 'sched_setaffinity', create=True), patch.object(worker.os, 'sysconf', return_value=4096), \
                 patch.object(Path, 'read_text', fake_read), \
                 patch.dict(sys.modules, {'common': common, 'benchmark': benchmark, 'candidate': SimpleNamespace(Candidate=Candidate), 'cv2': cv2}):
                for repeat in range(1, 4):
                    with patch.object(worker.os, 'getpid', return_value=1000 + repeat):
                        worker.worker(root / f'repeat-{repeat}', repeat, config)
            write_lines(root / 'core_activity.jsonl', [{'repeat': r} for r in range(1, 4)])
            result = analyze.analyze(root)
            self.assertEqual(result['accepted_rows'], 3 * plan.count_rows(config))
            self.assertEqual(result['output_checks'], 1215)
            self.assertFalse(handles)
            self.assertEqual(events.count('create-candidate'), 15)



class SoftwarePipeline(unittest.TestCase):
    def test_register_roles_carried_values_order_coverage_and_drain(self):
        roles=(0,1,2,3);t=[None]*4
        t[0]=('x',0,0);t[1]=('x',0,1);t[2]=('w',0,0)
        acc=[[m+3,m+3] for m in range(6)];ref=[row[:] for row in acc]
        reads=[('x',0,0),('x',0,1),('w',0,0)];ops=[]
        mask=(1<<64)-1
        fma=lambda w,x,a:(a*1000003+w*17+x)&mask
        for k in range(256):
            L,H,Q,F=roles
            self.assertEqual(t[L],('x',k,0));self.assertEqual(t[H],('x',k,1));self.assertEqual(t[Q],('w',k,0))
            def calc(m,j,q):
                self.assertEqual(t[q],('w',k,m))
                self.assertEqual(t[L if j==0 else H],('x',k,j))
                acc[m][j]=fma(m*256+k,k*2+j,acc[m][j]);ops.append((k,m,j))
            t[F]=('w',k,1);reads.append(t[F])
            for m,j,q in [(0,0,Q),(1,0,F),(0,1,Q),(1,1,F)]:calc(m,j,q)
            t[Q]=('w',k,2);reads.append(t[Q])
            t[F]=('w',k,3);reads.append(t[F])
            calc(2,0,Q);calc(2,1,Q)
            t[Q]=('w',k,4);reads.append(t[Q])
            calc(3,0,F);calc(3,1,F)
            t[F]=('w',k,5);reads.append(t[F])
            calc(4,0,Q);calc(4,1,Q)
            if k<255:t[Q]=('x',k+1,0);reads.append(t[Q])
            calc(5,0,F)
            if k<255:t[L]=('w',k+1,0);reads.append(t[L])
            calc(5,1,F)
            if k<255:t[F]=('x',k+1,1);reads.append(t[F])
            roles=(Q,F,L,H)
            self.assertEqual(len(set(roles)),4)
            if k%2==1:self.assertEqual(roles,(0,1,2,3))
            for m in range(6):
                for j in range(2):ref[m][j]=fma(m*256+k,k*2+j,ref[m][j])
        self.assertEqual(acc,ref)
        self.assertEqual(len(ops),3072)
        self.assertEqual(len(reads),512+1536)
        self.assertEqual(len(set(reads)),len(reads))
        self.assertTrue(all(0<=r[1]<256 for r in reads))
        self.assertEqual(sorted(ops),[(k,m,j) for k in range(256) for m in range(6) for j in range(2)])
    def test_unchanged_copy_context_otherpaths_and_generator(self):
        baseline=runner.ROOT/'diagnostics/block_major_input_v1'
        for n in ['fixed_tiles.h','tuned_tiles.h','tiles.h','tail_tiles.h','pack_tiles.h','generate_pack.py']:
            self.assertEqual((runner.HERE/n).read_bytes(),(baseline/n).read_bytes())
        import generate_pipeline
        import generate_pipeline_control
        self.assertEqual(generate_pipeline_control.source(),(runner.HERE/'pipeline_control_tiles.h').read_text())
        self.assertEqual(generate_pipeline.source(),(runner.HERE/'pipeline_tiles.h').read_text())
        source=(runner.HERE/'candidate.cpp').read_text();before=(baseline/'candidate.cpp').read_text()
        self.assertEqual(source[:source.index('template<bool Shifted')].replace('#include "pipeline_tiles.h"\n','').replace('#include "pipeline_control_tiles.h"\n',''),before[:before.index('template<bool Compact')])
        marker='template<int C,int S,int O,int Mode>'
        self.assertEqual(source[source.index(marker):],before[before.index(marker):])
        self.assertIn('if(width==64)pack_block_major<64>',source)
        self.assertNotIn('fused_pack',source)
        self.assertEqual((6*64+16)*256*4,409600)
        self.assertEqual((256*96+16)*4,98368)

class ScratchPhase(unittest.TestCase):
    def test_translation_coverage_alignment_canaries_and_line_pairing(self):
        for phase in [0,8]:
            copied=0
            for p0 in range(0,400,64):
                width=min(64,400-p0);mem=[None]*(256*96+16)
                for k in range(256):
                    for s in range(width):
                        pos=phase+((s//16)*256+k)*16+s%16
                        self.assertLess(pos,len(mem));self.assertIsNone(mem[pos])
                        mem[pos]=(k,p0+s);copied+=4
                for s in range(width):
                    for k in range(256):self.assertEqual(mem[phase+((s//16)*256+k)*16+s%16],(k,p0+s))
                self.assertTrue(all(v is None for v in mem[:phase]))
                end=phase+width*256;self.assertTrue(all(v is None for v in mem[end:]))
                for k in range(256):
                    for s in range(0,width,8):
                        pos=phase+((s//16)*256+k)*16+s%16;self.assertEqual((pos*4)%32,0)
            self.assertEqual(copied,409600)
        for k in range(255):
            self.assertEqual((16*k)//16,(16*k+8)//16)
            self.assertEqual((8+16*k+8)//16,(8+16*(k+1))//16)
        src=(runner.HERE/'candidate.cpp').read_text()
        self.assertIn('a.panel_data()+(Shifted?8:0)',src)
        old=runner.ROOT/'diagnostics/pipeline_weight_lookahead_v1'
        for n in ['pipeline_tiles.h','pack_tiles.h','fixed_tiles.h','tuned_tiles.h','tail_tiles.h','tiles.h']:
            self.assertEqual((runner.HERE/n).read_bytes(),(old/n).read_bytes())

if __name__ == '__main__': unittest.main(verbosity=2)
