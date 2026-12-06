#!/usr/bin/env python3
"""Synthetic preparation checks; no native kernels, OpenCV or native libraries loaded."""
import copy
import io
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import analyze
import collect
import runner
import support as s


def write_lines(path, records):
    path.write_text(''.join(json.dumps(r) + '\n' for r in records))


def fixture(root):
    config = copy.deepcopy(s.read(runner.HERE / 'config.json'))
    config['protocol'].update(independent_processes=2, batches=2, pool_size=2)
    source = root / 'diagnostic_sources'
    source.mkdir()
    s.save(source / 'config.json', config)
    s.save(source / 'manifest.json', {'files': {'config.json': s.sha(source / 'config.json')}})
    config.update(cpu=18, siblings=[18, 38], allowed_cpus=[0, 18, 38],
                  config_sha256=s.sha(source / 'config.json'))
    s.save(root / 'run_config.json', config)
    observer = []
    serial = 0
    for repeat in range(1, 3):
        folder = root / f'repeat-{repeat}'
        folder.mkdir()
        s.save(folder / 'environment.json', {'lib_sha256': config['binary_sha256'],
            'affinity': [18], 'protocol': config['protocol'], 'project_root': '/fixture',
            'pid': 5000 + repeat,
            'baseline_loaded_libraries': {'/fixture/' + k: v for k, v in config['baseline_library_hashes'].items()},
            'source_hashes': config['compiled_source_hashes'] | config['timing_helper_hashes']})
        samples, allocations, checks, integrity = [], [], [], []
        for ci, case in enumerate(config['cases']):
            def records(output=False):
                size = (case['O'] if output else case['C']) * case['S'] * 4
                return [{'slot': slot, 'address': hex(0x10000000 + repeat * 0x10000000 +
                    ci * 0x4000000 + (0x2000000 if output else 0) + slot * 0x1000000),
                    'mapping_base': hex(0x10000000 + repeat * 0x10000000 +
                    ci * 0x4000000 + (0x2000000 if output else 0) + slot * 0x1000000),
                    'mapped_bytes': math.ceil(size / 4096) * 4096,
                    'allocation_kind': 'anonymous_private_mmap', 'mod64': 0, 'page_offset': 0,
                    'logical_bytes': size} for slot in range(2)]
            a = {'case_id': case['case_id'], 'inputs': records(), 'outputs': records(True),
                'native_context_handle': hex(0x70000000 + ci * 4096),
                'opencv_python_id': hex(0x80000000 + ci * 4096),
                'input_payload_sha256': config['input_payload_sha256'][case['case_id']]}
            allocations.append(a)
            for stage in ['before', 'after']:
                s.save(folder / (case['case_id'] + '-maps-' + stage + '.json'), {'maps': 'synthetic', 'numa_maps': 'synthetic'})
            for item in runner.grid(config, case):
                checks.extend([dict(case_id=case['case_id'], **item, stage=stage, passed=True)
                               for stage in ['prefault', 'before', 'after']])
            integrity.extend([{'case_id': case['case_id'], 'input_slot': slot, 'passed': True,
                'expected_payload_sha256': a['input_payload_sha256'],
                'actual_payload_sha256': a['input_payload_sha256']} for slot in range(2)])
            for sequence_index, item in enumerate(runner.schedule(config, case, repeat, ci)):
                # Inject known independent input/output effects into synthetic timings.
                factor = (1 + .1 * item['input_slot']) * (1 + .2 * (item['output_slot'] or 0))
                duration = round(60_000_000 * factor)
                begin = 1_000_000_000 + serial * 100_000_000
                serial += 1
                start = {'monotonic_ns': begin, 'utc_ns': begin}
                end = {'monotonic_ns': begin + duration + 1000, 'utc_ns': begin + duration + 1000}
                opencv = item['variant'] == 'opencv_4.12'
                address = lambda record: {k: record[k] for k in ['address', 'mod64', 'page_offset', 'logical_bytes']}
                row = dict(case_id=case['case_id'], **item, repeat=repeat, pid=5000 + repeat,
                    sequence_index=sequence_index, iterations=10, elapsed_ns=duration, ns_per_call=duration / 10,
                    C=case['C'], S=case['S'], O=case['O'], core_cycles_user=3 * duration,
                    counter_running_ratio=1, accepted_duration=True, duration_attempt=0,
                    input_buffer=address(a['inputs'][item['input_slot']]),
                    output_buffer=None if opencv else address(a['outputs'][item['output_slot']]),
                    context_handle=a['opencv_python_id'] if opencv else a['native_context_handle'],
                    context_id=f'{repeat}:{case["case_id"]}:fixed' + (':opencv' if opencv else ''),
                    output_placement_controlled=not opencv, boundary='public',
                    recurring_alignment_copy=False, allocation_inside_timing=False,
                    sample_envelope_start=start, sample_envelope_end=end, envelope_extra_ns=1000,
                    thread_cpu_ns=duration, possible_descheduling=False,
                    cpu_activity={'18': {'busy_fraction': 1}, '38': {'busy_fraction': 0}})
                samples.append(row)
                observer.append({'repeat': repeat,
                    'before': {'begin': start, 'end': start}, 'after': {'begin': end, 'end': end},
                    'activity': {'18': {'busy_fraction': 1}, '38': {'busy_fraction': 0}}})
        short = copy.deepcopy(samples[0])
        short.update(accepted_duration=False, elapsed_ns=10_000_000, ns_per_call=1_000_000,
            core_cycles_user=30_000_000, thread_cpu_ns=10_000_000)
        short['sample_envelope_end']['monotonic_ns'] = short['sample_envelope_start']['monotonic_ns'] + 10_001_000
        samples[0]['duration_attempt'] = 1
        samples.insert(0, short)
        write_lines(folder / 'samples.jsonl', samples)
        write_lines(folder / 'allocations.jsonl', allocations)
        write_lines(folder / 'output_checks.jsonl', checks)
        write_lines(folder / 'input_integrity.jsonl', integrity)
        s.save(folder / 'complete.json', {'passed': True, 'accepted_rows': len(samples) - 1, 'short_attempts_retained': 1})
    write_lines(root / 'core_activity.jsonl', observer)
    return config


class PreparationTests(unittest.TestCase):
    def test_full_protocol_counts_and_factorial(self):
        config = s.read(runner.HERE / 'config.json')
        self.assertEqual(runner.count_rows(config), 714)
        self.assertEqual(sum(len(runner.grid(config, c)) for c in config['cases']), 88)
        for repeat in [1, 2, 3]:
            for ci, case in enumerate(config['cases']):
                plan = list(runner.schedule(config, case, repeat, ci))
                for batch in range(7):
                    round_rows = [r for r in plan if r['batch'] == batch]
                    self.assertEqual(round_rows[0]['role'], 'anchor_before')
                    self.assertEqual(round_rows[-1]['role'], 'anchor_after')
                    for name in case['operations']:
                        pairs = {(r['input_slot'], r['output_slot']) for r in round_rows
                                 if r['role'] == 'grid' and r['variant'] == name}
                        expected = {(i, o) for i in range(4) for o in
                                    ([None] if name == 'opencv_4.12' else range(4))}
                        self.assertEqual(pairs, expected)
                self.assertTrue(all(r['input_page_offset'] == 0 and
                    r['output_page_offset'] in [None, 0] for r in plan))

    def test_synthetic_roundtrip_contrasts_and_all_short_rows(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); config = fixture(root)
            summary = analyze.analyze(root)
            self.assertEqual(summary['accepted_rows'], 2 * runner.count_rows(config))
            self.assertEqual(summary['short_attempts_retained'], 2)
            self.assertIn('False', (root / 'analysis/batch_activity_join.csv').read_text())
            import csv
            with (root / 'analysis/within_process_contrasts.csv').open() as stream:
                contrasts = list(csv.DictReader(stream))
            for row in contrasts:
                target = 1.1 if row['contrast'] == 'input_at_fixed_output' else 1.2
                self.assertAlmostEqual(float(row['time_ratio']), target)
                self.assertAlmostEqual(float(row['cycle_ratio']), target)
            with (root / 'analysis/interaction_ratios.csv').open() as stream:
                for row in csv.DictReader(stream):
                    self.assertAlmostEqual(float(row['time_joint_over_independent_product']), 1)
                    self.assertAlmostEqual(float(row['cycles_joint_over_independent_product']), 1)
            with self.assertRaisesRegex(RuntimeError, 'already exists'):
                analyze.analyze(root)

    def test_corrupt_sample_rejected_before_analysis_creation(self):
        mutations = {
            'missing': lambda rs: rs.pop(),
            'duplicate': lambda rs: rs.append(copy.deepcopy(rs[-1])),
            'arithmetic': lambda rs: rs[1].update(ns_per_call=1),
            'duration': lambda rs: rs[1].update(accepted_duration=False),
            'cycles': lambda rs: rs[1].update(core_cycles_user=None),
            'context': lambda rs: rs[1].update(context_handle='0xbad'),
            'input': lambda rs: rs[1]['input_buffer'].update(address='0xbad'),
            'page': lambda rs: rs[1].update(input_page_offset=64),
            'retry': lambda rs: rs[1].update(duration_attempt=2),
            'sequence': lambda rs: rs[1].update(sequence_index=9),
            'timestamp': lambda rs: rs[1].update(envelope_extra_ns=99),
            'copy': lambda rs: rs[1].update(recurring_alignment_copy=True),
            'allocation': lambda rs: rs[1].update(allocation_inside_timing=True),
        }
        for name, mutate in mutations.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as d:
                root = Path(d); fixture(root)
                path = root / 'repeat-1/samples.jsonl'; values = analyze.rows(path)
                mutate(values); write_lines(path, values)
                with self.assertRaises(RuntimeError):
                    analyze.analyze(root)
                self.assertFalse((root / 'analysis').exists())

    def test_mapping_alias_and_offset_rejected(self):
        for field in ['alias', 'offset']:
            with self.subTest(field=field), tempfile.TemporaryDirectory() as d:
                root = Path(d); fixture(root)
                path = root / 'repeat-1/allocations.jsonl'; values = analyze.rows(path)
                if field == 'alias':
                    values[0]['outputs'][0].update(values[0]['inputs'][0])
                else:
                    values[0]['inputs'][0]['page_offset'] = 64
                write_lines(path, values)
                with self.assertRaises(RuntimeError):
                    analyze.analyze(root)

    def test_output_failure_and_input_mutation_rejected(self):
        for filename in ['output_checks.jsonl', 'input_integrity.jsonl']:
            with self.subTest(filename=filename), tempfile.TemporaryDirectory() as d:
                root = Path(d); fixture(root)
                path = root / 'repeat-1' / filename; values = analyze.rows(path)
                values[-1]['passed'] = False; write_lines(path, values)
                with self.assertRaises(RuntimeError):
                    analyze.analyze(root)

    def test_bundle_and_protocol_tampering_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); fixture(root)
            path = root / 'diagnostic_sources/config.json'
            path.write_text(path.read_text() + ' ')
            with self.assertRaisesRegex(RuntimeError, 'source mismatch'):
                analyze.analyze(root)

    def test_final_analysis_requires_successful_controller_and_unchanged_official_files(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); fixture(root)
            s.save(root / 'complete.json', {'passed': True})
            s.save(root / 'official_results_check.json', {'unchanged': False})
            with self.assertRaisesRegex(RuntimeError, 'Official results changed'):
                analyze.analyze(root, final=True)
            (root / 'official_results_check.json').write_text('{"unchanged":true}')
            s.save(root / 'identity_after.json', {'passed': True})
            s.save(root / 'protected_files_before.json', {'official': 'unchanged'})
            s.save(root / 'protected_files_after.json', {'official': 'unchanged'})
            self.assertTrue(analyze.analyze(root, final=True)['final_controller_checks_verified'])

    def test_original_binary_baseline_helper_and_input_mismatch_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); here = root / 'diag'; here.mkdir()
            fields = ['build_identities', 'compiled_source_hashes', 'baseline_library_hashes',
                      'timing_helper_hashes', 'input_hashes']
            config = {field: {} for field in fields}
            for field in fields:
                path = root / field; path.write_text('original'); config[field][field] = s.sha(path)
            (here / 'config.json').write_text('{}')
            config['config_sha256'] = s.sha(here / 'config.json')
            s.save(here / 'manifest.json', {'files': {'config.json': config['config_sha256']}})
            with patch.object(s, 'ROOT', root), patch.object(s, 'HERE', here):
                s.verify(config)
                for field in fields:
                    path = root / field; path.write_text('changed')
                    with self.assertRaisesRegex(RuntimeError, 'mismatch'):
                        s.verify(config)
                    path.write_text('original')

    def test_busy_gate_keeps_every_window(self):
        config = {'protocol': {'quiet_wait_max_seconds': 3, 'quiet_window_seconds': 1, 'quiet_max_fraction': .1}}
        log = io.StringIO()
        with patch.object(s, 'snapshot', return_value={}), \
             patch.object(s, 'activity', return_value={'38': {'busy_fraction': 1}}), \
             patch.object(s.time, 'perf_counter', side_effect=[0, 0, 1, 2, 3]), \
             patch.object(s.time, 'sleep'):
            with self.assertRaisesRegex(RuntimeError, 'remained busy'):
                s.quiet([38], config, log)
        self.assertEqual(len(log.getvalue().splitlines()), 3)

    def parent_failure(self, existing_lock):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); (root / 'build').mkdir()
            lock = root / 'build/suite.lock'
            if existing_lock:
                lock.mkdir(); (lock / 'existing-owner').write_text('keep')
            original_read = Path.read_text
            def fake_read(path, *args, **kwargs):
                return '18,38' if str(path).startswith('/sys/devices/system/cpu/') else original_read(path, *args, **kwargs)
            config = s.read(runner.HERE / 'config.json')
            with patch.object(runner, 'ROOT', root), patch.object(s, 'ROOT', root), \
                 patch.object(s, 'target_check'), patch.object(s, 'verify', side_effect=RuntimeError('binary mismatch')), \
                 patch.object(runner.os, 'sched_getaffinity', return_value={0, 18, 38}, create=True), \
                 patch.object(runner.os, 'sched_setaffinity', create=True), patch.object(Path, 'read_text', fake_read):
                with self.assertRaisesRegex(RuntimeError, 'Existing build/suite.lock' if existing_lock else 'binary mismatch'):
                    runner.parent(config)
            self.assertEqual(lock.exists(), existing_lock)
            if existing_lock:
                self.assertEqual((lock / 'existing-owner').read_text(), 'keep')
            attempts = list((root / 'results/raw').iterdir())
            self.assertEqual(len(attempts), 1)
            self.assertTrue((attempts[0] / 'failure.json').is_file())
            self.assertTrue((attempts[0] / 'diagnostic_sources/config.json').is_file())
            self.assertEqual(len(list((root / 'results').glob('*.tar.gz.sha256'))), 1)

    def test_existing_lock_preserved_and_failure_packaged(self):
        self.parent_failure(True)

    def test_identity_failure_packaged_and_only_owned_lock_released(self):
        self.parent_failure(False)

    def test_stop_child_before_archive(self):
        child = Mock(); child.poll.return_value = None
        child.wait.side_effect = [subprocess.TimeoutExpired('fake', 10), 0]
        s.stop_child(child)
        child.terminate.assert_called_once(); child.kill.assert_called_once()

    def test_sampler_uses_unchanged_helper_boundary(self):
        helper = Mock(return_value=(90, 270, 1))
        with patch.object(s, 'snapshot', return_value={}), patch.object(s, 'activity', return_value={}), \
             patch.object(s, 'usage', side_effect=[{'thread_cpu_ns': 0}, {'thread_cpu_ns': 95}]), \
             patch.object(s, 'stamp', side_effect=[{'monotonic_ns': 10}, {'monotonic_ns': 110}]):
            row = s.measured('call', 3, 'library', 5, helper, [18, 38])
        helper.assert_called_once_with('call', 3, 'library', 5)
        self.assertEqual((row['ns_per_call'], row['thread_cpu_ns'], row['envelope_extra_ns']), (30, 95, 10))

    def test_collection_includes_unarchived_failed_raw_and_launch_files(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); raw = root / 'results/raw/whole-backing-diag-forced-kill'; raw.mkdir(parents=True)
            (raw / 'samples.jsonl').write_text('partial\n')
            (root / 'results/whole-backing-launch-log.fake').write_text('launch\n')
            before = s.sha(raw / 'samples.jsonl')
            package = collect.collect(root, check_live=False)
            with tarfile.open(package) as archive:
                self.assertIn('results/raw/whole-backing-diag-forced-kill/samples.jsonl', archive.getnames())
                self.assertIn('results/whole-backing-launch-log.fake', archive.getnames())
            self.assertEqual(s.sha(raw / 'samples.jsonl'), before)
            self.assertTrue(Path(str(package) + '.sha256').is_file())

    def test_collection_refuses_live_runner_and_symlinks(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); (root / 'results/raw').mkdir(parents=True)
            (root / 'results/whole-backing-launch-log.link').symlink_to('/dev/null')
            with self.assertRaisesRegex(RuntimeError, 'symlink'):
                collect.collect(root, check_live=False)
            with patch.object(Path, 'glob', return_value=[Path('/fake/cmdline')]), \
                 patch.object(Path, 'read_bytes', return_value=b'python\0diagnostics/whole_backing_v1/runner.py\0'):
                with self.assertRaisesRegex(RuntimeError, 'still running'):
                    collect.collect(root)

    def test_real_mmap_pools_are_disjoint_fixed_offset_and_prefilled(self):
        import numpy as np
        expected = np.arange(24, dtype=np.float32).reshape(1, 3, 1, 8)
        inputs = runner.Pool(np, expected.shape, 4, 0, expected)
        outputs = runner.Pool(np, (1, 2, 1, 8), 4, 0)
        try:
            self.assertTrue(runner.disjoint(inputs.records + outputs.records))
            self.assertTrue(all(r['page_offset'] == r['mod64'] == 0 for r in inputs.records + outputs.records))
            self.assertTrue(all(np.array_equal(a, expected) for a in inputs.arrays))
            self.assertTrue(all(np.all(a == 0) for a in outputs.arrays))
            inputs.arrays[1].fill(-1)
            self.assertTrue(np.array_equal(inputs.arrays[0], expected))
            self.assertTrue(np.array_equal(inputs.arrays[2], expected))
        finally:
            inputs.close(); outputs.close()

    def test_worker_loop_with_real_arrays_and_simulated_backend(self):
        # Real allocations and worker loops; p2_run/OpenCV/sample are Python fakes.
        # No shared library, compiler, target kernel or real OpenCV is used.
        import numpy as np
        events, observer = [], []
        class Function:
            def __init__(self, callback): self.callback = callback
            def __call__(self, *args): return self.callback(*args)
        contexts = []
        class Context:
            def __init__(self, output_shape):
                self.h = 0x5000000 + len(contexts) * 4096
                self.closed = False; self.shape = output_shape
                contexts.append(self); events.append('create-context')
            def close(self): self.closed = True
        def native(handle, x, y, variant):
            self.assertTrue(any(ctx.h == handle and not ctx.closed for ctx in contexts))
            y.fill(float(x.reshape(-1)[0]) + 2)
            return 0
        library = SimpleNamespace(**{k: Function(v) for k, v in {
            'p2_has_avx2_fma': lambda: 1, 'p2_cycles_open': lambda: 5,
            'p2_cycles_begin': lambda *a: 0, 'p2_cycles_end': lambda *a: 0,
            'p2_cycles_close': lambda *a: events.append('close-counter'), 'p2_run': native,
            'p2_packed_bytes': lambda *a: 0, 'p2_layout_calls': lambda *a: 0}.items()})
        class Lib:
            def __init__(self, path): self.lib = library
            def context(self, x, w, b, direct_only=False):
                self.assert_direct = direct_only
                return Context((1, w.shape[0], 1, x.shape[-1]))
        class Net:
            def __init__(self, shape): self.shape = shape
            def setInput(self, x): self.input_value = float(x.reshape(-1)[0])
            def forward(self): return np.full(self.shape, self.input_value + 2, dtype=np.float32)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            frozen = copy.deepcopy(s.read(runner.HERE / 'config.json'))
            frozen['protocol'].update(independent_processes=1, batches=2, pool_size=2)
            for i, case in enumerate(frozen['cases']):
                case.update(C=i + 2, S=8, O=i + 2)
                source = np.full((1, case['C'], 1, case['S']), 3, dtype=np.float32)
                frozen['input_payload_sha256'][case['case_id']] = runner.payload_sha(source)
            sources = root / 'diagnostic_sources'; sources.mkdir()
            s.save(sources / 'config.json', frozen)
            s.save(sources / 'manifest.json', {'files': {'config.json': s.sha(sources / 'config.json')}})
            config = copy.deepcopy(frozen)
            config.update(cpu=18, siblings=[18, 38], allowed_cpus=[0, 18, 38],
                          config_sha256=s.sha(sources / 'config.json'))
            s.save(root / 'run_config.json', config)
            (root / 'data/cases').mkdir(parents=True)
            s.save(root / 'data/cases/cases.json', config['cases'])
            (root / 'results/raw').mkdir(parents=True)
            s.save(root / 'results/raw/validation_native.json', {'summary': {'passed': True,
                'real_cases': 500, 'lib_sha256': config['binary_sha256']}})
            def load_case(case):
                return (np.full((1, case['C'], 1, case['S']), 3, dtype=np.float32),
                    np.ones((case['O'], case['C'], 1, 1), dtype=np.float32),
                    np.zeros(case['O'], dtype=np.float32),
                    np.full((1, case['O'], 1, case['S']), 5, dtype=np.float32))
            env = {'lib_sha256': config['binary_sha256'], 'affinity': [18],
                'baseline_loaded_libraries': {str(root / k): v for k, v in config['baseline_library_hashes'].items()},
                'source_hashes': config['compiled_source_hashes'] | config['timing_helper_hashes']}
            common = SimpleNamespace(Lib=Lib, VARIANTS=s.read(runner.ROOT / 'configs/variants.json'),
                load_case=load_case, make_net=lambda x, w, b: Net((1, w.shape[0], 1, x.shape[-1])),
                ptr=lambda a: a, errors=lambda a, b: {'passed': bool(np.array_equal(a, b))})
            benchmark = SimpleNamespace(environment=lambda lib: copy.deepcopy(env),
                calibrate=lambda f, seconds: 2, sample=None)
            cv2 = SimpleNamespace(__version__='4.12.0', setNumThreads=lambda n: None,
                                  ocl=SimpleNamespace(setUseOpenCL=lambda b: None))
            def measured(f, n, *args):
                events.append('sample'); f()
                begin = 1_000_000_000 + len(observer) * 100_000_000
                start = {'monotonic_ns': begin, 'utc_ns': begin}
                end = {'monotonic_ns': begin + 60_001_000, 'utc_ns': begin + 60_001_000}
                busy = {'18': {'busy_fraction': 1}, '38': {'busy_fraction': 0}}
                observer.append({'repeat': 1, 'before': {'begin': start}, 'after': {'end': end}, 'activity': busy})
                return {'iterations': n, 'elapsed_ns': 60_000_000, 'ns_per_call': 60_000_000 / n,
                    'core_cycles_user': 180_000_000, 'counter_running_ratio': 1,
                    'sample_envelope_start': start, 'sample_envelope_end': end, 'envelope_extra_ns': 1000,
                    'thread_cpu_ns': 60_000_000, 'cpu_activity': busy}
            original_read = Path.read_text
            def fake_read(path, *args, **kwargs):
                return 'simulated maps' if str(path).startswith('/proc/self/') else original_read(path, *args, **kwargs)
            with patch.object(runner, 'ROOT', root), patch.object(s, 'verify'), patch.object(s, 'quiet'), \
                 patch.object(s, 'measured', measured), patch.object(runner.os, 'sched_setaffinity', create=True), \
                 patch.object(runner.os, 'sysconf', return_value=4096), \
                 patch.object(Path, 'read_text', fake_read), \
                 patch.dict(sys.modules, {'common': common, 'benchmark': benchmark, 'cv2': cv2}):
                runner.worker(root / 'repeat-1', 1, config)
            write_lines(root / 'core_activity.jsonl', observer)
            summary = analyze.analyze(root)
            self.assertEqual(summary['accepted_rows'], runner.count_rows(config))
            self.assertEqual(len(contexts), 2)
            self.assertTrue(all(ctx.closed for ctx in contexts))
            self.assertEqual(events[-1], 'close-counter')
            self.assertEqual(events[:events.index('sample')].count('create-context'), 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
