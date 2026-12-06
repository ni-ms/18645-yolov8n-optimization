#!/usr/bin/env python3
"""Controller/planning/analysis tests with synthetic data only; never load native code."""
import copy
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import runner
import analyze


def write_lines(path, values):
    path.write_text(''.join(json.dumps(v)+'\n' for v in values))


def fixture(root):
    config = copy.deepcopy(runner.read(runner.HERE / 'config.json'))
    config['protocol'].update(independent_processes=1, batches=2, fresh_contexts=2, page_offsets=[0, 64])
    config.update(cpu=18, siblings=[18, 38])
    runner.save(root / 'run_config.json', config)
    folder = root / 'repeat-1'
    folder.mkdir()
    runner.save(folder / 'environment.json', {'lib_sha256': config['binary_sha256'], 'affinity': [18], 'protocol': config['protocol'],
         'project_root': '/fixture', 'baseline_loaded_libraries': {'/fixture/'+k: v for k, v in config['baseline_library_hashes'].items()},
         'source_hashes': config['compiled_source_hashes'] | config['timing_helper_hashes']})
    samples, allocations, checks, observer = [], [], [], []
    serial = 0
    for ci, case in enumerate(config['cases']):
        def addr(offset, output=False):
            n = 0x1000000 + ci*0x100000 + (0x80000 if output else 0) + offset
            return {'address': hex(n), 'mod64': offset%64, 'page_offset': offset, 'logical_bytes': 4096}
        by_slot = {}
        slots = ['fixed', 'fresh-0', 'fresh-1']
        for si, slot in enumerate(slots):
            a = {'case_id': case['case_id'], 'slot': slot, 'native_context_handle': hex(0x3000000 + ci*4096 + si*256),
                 'opencv_python_id': hex(0x4000000 + ci*4096 + si*256),
                 'input_views': {str(off): addr(off) for off in [0, 64, 16]}, 'output_views': {str(off): addr(off, True) for off in [0, 64]}}
            allocations.append(a)
            by_slot[slot] = a
            checks += [{'case_id': case['case_id'], 'slot': slot, 'variant': name, 'stage': 'prefault', 'passed': True} for name in case['operations']]
        sequence = list(runner.schedule(config, case, 1, ci))
        for item in sequence:
            start = 1_000_000_000 + serial*100_000_000
            serial += 1
            a = by_slot[item['slot']]
            begin = {'monotonic_ns': start, 'utc_ns': 1_800_000_000_000_000_000 + start}
            end = {'monotonic_ns': start+60_001_000, 'utc_ns': begin['utc_ns']+60_001_000}
            before = {'begin': begin, 'end': begin, 'ticks': {}}
            after = {'begin': end, 'end': end, 'ticks': {}}
            busy = {'18': {'total_ticks': 6, 'busy_fraction': 1}, '38': {'total_ticks': 6, 'busy_fraction': 0}}
            row = {'case_id': case['case_id'], **item, 'repeat': 1, 'iterations': 10, 'elapsed_ns': 60_000_000,
                   'ns_per_call': 6_000_000, 'core_cycles_user': 180_000_000, 'counter_running_ratio': 1,
                   'accepted_duration': True, 'duration_attempt': 0, 'input_buffer': a['input_views'][str(item['input_page_offset'])],
                   'output_buffer': None if item['variant'] == 'opencv_4.12' else a['output_views'][str(item['output_page_offset'])],
                   'context_handle': a['opencv_python_id'] if item['variant'] == 'opencv_4.12' else a['native_context_handle'],
                   'output_placement_controlled': item['variant'] != 'opencv_4.12', 'sample_envelope_start': begin,
                   'sample_envelope_end': end, 'thread_cpu_ns': 60_000_000, 'possible_descheduling': False,
                   'cpu_activity': busy}
            samples.append(row)
            observer.append({'repeat': 1, 'before': before, 'after': after, 'activity': busy})
        unique = {(r['phase'], r['slot'], r['input_page_offset'], r['output_page_offset'], r['variant']) for r in sequence}
        for phase, slot, i, o, name in unique:
            checks += [{'case_id': case['case_id'], 'phase': phase, 'slot': slot, 'input_page_offset': i,
                        'output_page_offset': o, 'variant': name, 'stage': stage, 'passed': True} for stage in ['before', 'after']]
    # A preserved short attempt followed by the accepted retry. No data are thrown away.
    short = copy.deepcopy(samples[0])
    short.update(accepted_duration=False, elapsed_ns=10_000_000, ns_per_call=1_000_000)
    samples[0]['duration_attempt'] = 1
    samples.insert(0, short)
    write_lines(folder / 'samples.jsonl', samples)
    write_lines(folder / 'allocations.jsonl', allocations)
    write_lines(folder / 'output_checks.jsonl', checks)
    write_lines(root / 'core_activity.jsonl', observer)
    runner.save(folder / 'complete.json', {'passed': True, 'accepted_rows': len(samples)-1, 'short_attempts_retained': 1})
    return config


class DiagnosticTests(unittest.TestCase):
    def test_predeclared_grid_and_controls(self):
        c = runner.read(runner.HERE / 'config.json')
        self.assertEqual(runner.count_rows(c), 1841)
        for repeat in [1, 2, 3]:
            for ci, case in enumerate(c['cases']):
                plan = list(runner.schedule(c, case, repeat, ci))
                self.assertEqual(len(plan), len({analyze.identity({'case_id': case['case_id'], **r}) for r in plan}))
                native_pairs = {(r['input_page_offset'], r['output_page_offset']) for r in plan if r['phase']=='pages' and r['variant']!='opencv_4.12'}
                self.assertEqual(native_pairs, {(i,o) for i in c['protocol']['page_offsets'] for o in c['protocol']['page_offsets']} | {(16,0)})
                self.assertTrue(all(r['output_page_offset']==0 for r in plan if r['variant']=='opencv_4.12'))
                self.assertEqual({r['slot'] for r in plan if r['phase']=='contexts'}, {'fixed','fresh-0','fresh-1','fresh-2'})

    def test_all_float_base_offsets_fit_backings(self):
        for base in range(0x100000, 0x101000, 4):
            first = runner.first_index(base, 4096)
            self.assertEqual((base+4*first)%4096, 0)
            for size in [33600*16, 512*400, 192*1600, 33600]:
                for off in [0,16,64,2048,4032]:
                    self.assertLessEqual(first + off//4 + size, size + 3*4096//4)
                    self.assertEqual((base+4*first+off)%4096, off)

    def test_synthetic_analysis_keeps_short_attempt(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); c=fixture(root)
            summary=analyze.analyze(root)
            self.assertEqual(summary['accepted_rows'], runner.count_rows(c))
            self.assertEqual(summary['short_attempts_retained'], 1)
            self.assertIn('False', (root/'analysis/batch_activity_join.csv').read_text())
            self.assertIn('fresh_context_vs_fixed_same_epoch', (root/'analysis/within_process_contrasts.csv').read_text())
            with self.assertRaisesRegex(RuntimeError, 'already exists'):
                analyze.analyze(root)

    def test_corruption_rejected_without_publishing_analysis(self):
        changes = {
            'missing': lambda rs: rs.pop(),
            'duplicate': lambda rs: rs.append(copy.deepcopy(rs[-1])),
            'arithmetic': lambda rs: rs[1].update(ns_per_call=1),
            'duration': lambda rs: rs[1].update(elapsed_ns=1),
            'address': lambda rs: rs[1]['input_buffer'].update(address='0xBAD'),
            'context': lambda rs: rs[1].update(context_handle='0xBAD'),
            'cycles': lambda rs: rs[1].update(core_cycles_user=None),
            'timestamps': lambda rs: rs[1]['sample_envelope_end'].update(monotonic_ns=0),
        }
        for label, change in changes.items():
            with self.subTest(label=label), tempfile.TemporaryDirectory() as d:
                root=Path(d); fixture(root)
                p=root/'repeat-1/samples.jsonl'; rs=analyze.rows(p); change(rs); write_lines(p,rs)
                with self.assertRaises(RuntimeError):
                    analyze.analyze(root)
                self.assertFalse((root/'analysis').exists())

    def test_failed_output_check_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); fixture(root)
            p=root/'repeat-1/output_checks.jsonl'; rs=analyze.rows(p); rs[-1]['passed']=False; write_lines(p,rs)
            with self.assertRaisesRegex(RuntimeError, 'Output check failure'):
                analyze.analyze(root)

    def test_mismatched_binary_baseline_helper_input_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); here=root/'diag'; here.mkdir()
            config={field: {} for field in ['build_identities','compiled_source_hashes','baseline_library_hashes','timing_helper_hashes','input_hashes']}
            for field in config:
                p=root/field; p.write_text('original');config[field][field]=runner.sha(p)
            (here/'config.json').write_text('{}')
            config['config_sha256']=runner.sha(here/'config.json')
            runner.save(here/'manifest.json', {'files': {'config.json': config['config_sha256']}})
            with patch.object(runner,'ROOT',root), patch.object(runner,'HERE',here):
                runner.verify(config)
                for field in ['build_identities','baseline_library_hashes','timing_helper_hashes','input_hashes']:
                    p=root/field;p.write_text('changed')
                    with self.assertRaisesRegex(RuntimeError,'mismatch'):
                        runner.verify(config)
                    p.write_text('original')

    def test_existing_lock_is_preserved_and_failure_archived(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); lock=root/'build/suite.lock';lock.mkdir(parents=True)
            (lock/'existing-owner').write_text('keep me')
            original_read=Path.read_text
            def fake_read(path,*args,**kwargs):
                return '18,38' if str(path).startswith('/sys/devices/system/cpu/') else original_read(path,*args,**kwargs)
            c=runner.read(runner.HERE/'config.json')
            with patch.object(runner,'ROOT',root), patch.object(runner,'target_check'), patch.object(runner.os,'sched_getaffinity',return_value={0,18,38},create=True), patch.object(runner.os,'sched_setaffinity',create=True), patch.dict(runner.os.environ,{'P2_CPU':'18'}), patch.object(Path,'read_text',fake_read):
                with self.assertRaisesRegex(RuntimeError,'Existing build/suite.lock'):
                    runner.parent(c)
            self.assertEqual((lock/'existing-owner').read_text(),'keep me')
            attempts=list((root/'results/raw').iterdir())
            self.assertEqual(len(attempts),1)
            self.assertTrue((attempts[0]/'failure.json').exists())
            self.assertTrue((root/'results'/(attempts[0].name+'.tar.gz.sha256')).exists())

    def test_busy_quiet_gate_preserves_windows(self):
        c={'protocol':{'quiet_wait_max_seconds':3,'quiet_window_seconds':1,'quiet_max_fraction':.1}}
        snap={'ticks':{'38':{'total':1,'idle':0}},'begin':{},'end':{}}
        log=io.StringIO()
        with patch.object(runner,'snapshot',return_value=snap), patch.object(runner,'activity',return_value={'38':{'busy_fraction':1}}), patch.object(runner.time,'perf_counter',side_effect=[0,0,1,2,3]), patch.object(runner.time,'sleep'):
            with self.assertRaisesRegex(RuntimeError,'remained busy'):
                runner.quiet([38],c,log)
        self.assertEqual(len(log.getvalue().splitlines()),3)
        self.assertTrue(all(not json.loads(s)['passed'] for s in log.getvalue().splitlines()))

    def test_identity_failure_archives_attempt_and_releases_only_owned_lock(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'build').mkdir()
            original_read=Path.read_text
            def fake_read(path,*args,**kwargs):
                return '18,38' if str(path).startswith('/sys/devices/system/cpu/') else original_read(path,*args,**kwargs)
            c=runner.read(runner.HERE/'config.json')
            with patch.object(runner,'ROOT',root),patch.object(runner,'target_check'),patch.object(runner,'verify',side_effect=RuntimeError('binary mismatch')),patch.object(runner.os,'sched_getaffinity',return_value={0,18,38},create=True),patch.object(runner.os,'sched_setaffinity',create=True),patch.dict(runner.os.environ,{'P2_CPU':'18'}),patch.object(Path,'read_text',fake_read):
                with self.assertRaisesRegex(RuntimeError,'binary mismatch'):
                    runner.parent(c)
            self.assertFalse((root/'build/suite.lock').exists())
            self.assertEqual(len(list((root/'results').glob('*.tar.gz.sha256'))),1)
            self.assertTrue(next((root/'results/raw').glob('*/failure.json')).is_file())

    def test_controller_stops_child_before_archiving(self):
        child=Mock()
        child.poll.return_value=None
        child.wait.side_effect=[subprocess.TimeoutExpired('fake',10),0]
        runner.stop_child(child)
        child.terminate.assert_called_once()
        child.kill.assert_called_once()
        self.assertEqual(child.wait.call_count,2)

    def test_sampler_preserves_helper_and_diagnostic_boundaries(self):
        clock=[{'monotonic_ns':10,'utc_ns':100}, {'monotonic_ns':110,'utc_ns':200}]
        before={'thread_cpu_ns':0,'minor_faults':0};after={'thread_cpu_ns':95,'minor_faults':1}
        helper=Mock(return_value=(90,270,1))
        with patch.object(runner,'snapshot',return_value={'ticks':{}}), patch.object(runner,'usage',side_effect=[before,after]), patch.object(runner,'stamp',side_effect=clock), patch.object(runner,'activity',return_value={}):
            r=runner.measured('call',3,'library',5,helper,[18,38])
        helper.assert_called_once_with('call',3,'library',5)
        self.assertEqual((r['ns_per_call'],r['thread_cpu_ns'],r['envelope_extra_ns']),(30,95,10))

    def test_worker_round_trip_with_fake_arrays_and_backend(self):
        # Exercise the real worker/control loops without NumPy, OpenCV, CDLL, affinity
        # changes or a single native instruction. Check every generated output record.
        import math
        counter = [0x100004]
        events, activity = [], []
        class Array:
            def __init__(self, shape, location=None, marker=None):
                self.shape=tuple(shape);self.marker=marker
                if location is None:
                    location=counter[0];counter[0]+=0x1000000
                self.ctypes=SimpleNamespace(data=location)
                self.flags=SimpleNamespace(c_contiguous=True)
                self.nbytes=4*math.prod(shape)
            def __getitem__(self, view):
                return Array((view.stop-view.start,),self.ctypes.data+4*view.start,self.marker)
            def reshape(self, shape):
                return Array(shape,self.ctypes.data,self.marker)
        def copyto(dst,src):
            dst.marker=src.marker
            events.append('copy')
        class Function:
            def __init__(self, callback):self.callback=callback
            def __call__(self,*args):return self.callback(*args)
        contexts=[]
        class Context:
            def __init__(self):
                self.h=0x5000000+len(contexts)*4096;self.closed=False
                contexts.append(self);events.append('create')
            def close(self):self.closed=True
        def native(h,x,y,v):
            self.assertIn(h,[ctx.h for ctx in contexts if not ctx.closed])
            y.marker=x.marker
            return 0
        library=SimpleNamespace(**{k:Function(v) for k,v in {
            'p2_has_avx2_fma':lambda:1, 'p2_cycles_open':lambda:5,
            'p2_cycles_begin':lambda *a:0, 'p2_cycles_end':lambda *a:0,
            'p2_cycles_close':lambda *a:events.append('close-counter'),
            'p2_run':native, 'p2_packed_bytes':lambda *a:0, 'p2_layout_calls':lambda *a:0}.items()})
        class Lib:
            def __init__(self,path):self.lib=library
            def context(self,*args,**kwargs):return Context()
        class Net:
            def setInput(self,x):self.x=x
            def forward(self):return Array(self.x.shape,marker=self.x.marker)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            config=runner.read(runner.HERE/'config.json')
            config['protocol'].update(independent_processes=1,batches=2,fresh_contexts=2,page_offsets=[0,64])
            config.update(cpu=18,siblings=[18,38],allowed_cpus=[0,18,38])
            runner.save(root/'run_config.json',config)
            (root/'data/cases').mkdir(parents=True)
            runner.save(root/'data/cases/cases.json',config['cases'])
            (root/'results/raw').mkdir(parents=True)
            runner.save(root/'results/raw/validation_native.json',{'summary':{'passed':True,'real_cases':500,'lib_sha256':config['binary_sha256']}})
            def load_case(c):
                return (Array((1,c['C'],1,c['S']),marker=c['case_id']),Array((c['O'],c['C'],1,1)),
                        Array((c['O'],)),Array((1,c['O'],1,c['S']),marker=c['case_id']))
            env={'lib_sha256':config['binary_sha256'],'affinity':[18],
                 'baseline_loaded_libraries':{str(root/k):v for k,v in config['baseline_library_hashes'].items()},
                 'source_hashes':config['compiled_source_hashes'] | config['timing_helper_hashes']}
            variants=runner.read(runner.ROOT/'configs/variants.json')
            common=SimpleNamespace(Lib=Lib,VARIANTS=variants,load_case=load_case,make_net=lambda *a:Net(),ptr=lambda a:a,
                                   errors=lambda a,b:{'passed':a.marker==b.marker})
            def calibrate(f,seconds):f();return 2
            benchmark=SimpleNamespace(environment=lambda lib:copy.deepcopy(env),calibrate=calibrate,sample=None)
            numpy=SimpleNamespace(zeros=lambda n,dtype:Array((n,)),float32='fake_float32',copyto=copyto)
            cv2=SimpleNamespace(__version__='4.12.0',setNumThreads=lambda n:None,ocl=SimpleNamespace(setUseOpenCL=lambda b:None))
            def fake_measured(f,n,*args):
                events.append('sample');f()
                t=1_000_000_000+len(activity)*100_000_000
                begin={'monotonic_ns':t,'utc_ns':t};end={'monotonic_ns':t+60_001_000,'utc_ns':t+60_001_000}
                before={'begin':begin,'end':begin,'ticks':{}};after={'begin':end,'end':end,'ticks':{}}
                busy={'18':{'total_ticks':6,'busy_fraction':1},'38':{'total_ticks':6,'busy_fraction':0}}
                activity.append({'repeat':1,'before':before,'after':after,'activity':busy})
                return {'iterations':n,'elapsed_ns':60_000_000,'ns_per_call':60_000_000/n,'core_cycles_user':180_000_000,
                        'counter_running_ratio':1,'sample_envelope_start':begin,'sample_envelope_end':end,'envelope_extra_ns':1000,
                        'activity_before':before,'activity_after':after,'cpu_activity':busy,'thread_cpu_ns':60_000_000,
                        'voluntary_context_switches':0,'involuntary_context_switches':0,'minor_faults':0,'major_faults':0}
            original_read=Path.read_text
            def fake_read(path,*args,**kwargs):
                return 'fake maps' if str(path).startswith('/proc/self/') else original_read(path,*args,**kwargs)
            with patch.object(runner,'ROOT',root),patch.object(runner,'verify'),patch.object(runner,'quiet'),patch.object(runner,'measured',fake_measured),patch.object(runner.os,'sched_setaffinity',create=True),patch.object(runner.os,'sysconf',return_value=4096),patch.object(Path,'read_text',fake_read),patch.dict(sys.modules,{'common':common,'benchmark':benchmark,'numpy':numpy,'cv2':cv2}):
                runner.worker(root/'repeat-1',1,config)
            write_lines(root/'core_activity.jsonl',activity)
            summary=analyze.analyze(root)
            self.assertEqual(summary['accepted_rows'],runner.count_rows(config))
            self.assertEqual(summary['short_attempts_retained'],0)
            self.assertTrue(all(ctx.closed for ctx in contexts))
            self.assertEqual(len(contexts),9)
            self.assertEqual(events[-1],'close-counter')
            first_sample=events.index('sample')
            self.assertEqual(events[:first_sample].count('create'),3)


if __name__=='__main__':
    unittest.main(verbosity=2)
