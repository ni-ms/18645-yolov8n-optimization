"""ECE-only fresh safety gates and serialized exact-baseline region diagnostic."""
from pathlib import Path
import datetime
import json
import os
import shutil
import subprocess
import sys
import traceback
from classify import classify

R = Path('/scratch/nmsharma/project2_1x1')
H = Path(__file__).resolve().parent
assert os.uname().nodename.split('.')[0] == 'ece006'
os.sched_setaffinity(0, {0})
for name in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS']:
    os.environ[name] = '1'
c = json.loads((H / 'config.json').read_text())
sys.path.insert(0, str(R / 'diagnostics' / c['source_diagnostic']))
import support as s
s.target_check()
assert all(s.sha(H / name) == digest for name, digest in s.read(H / 'manifest.json')['files'].items())
old = R / 'results/raw' / c['frozen_run']
cfg = s.read(old / 'run_config.json')
s.verify(cfg)
assert s.read(old / 'complete.json')['passed'] and s.sha(old / 'build/libpanel5_candidate.so') == c['candidate_sha256']
lock = R / 'build/suite.lock'
lock.mkdir()
out = R / 'results/raw' / (c['diagnostic'] + '-run-' + datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + str(os.getpid()))
out.mkdir()
s.save(lock / 'profile_owner.json', dict(pid=os.getpid(), attempt=str(out)))
print('ATTEMPT:', out, flush=True)


def run(args, log):
    with log.open('x') as f:
        p = subprocess.run(args, cwd=R, stdout=f, stderr=subprocess.STDOUT)
    assert p.returncode == 0, (p.returncode, str(log))


try:
    shutil.copytree(H, out / 'diagnostic_sources')
    s.save(out / 'run_config.json', cfg)
    b = out / 'build'
    b.mkdir()
    for name in ['identity.json', 'libpanel5_candidate.so', 'libpanel5_candidate_san.so',
                 'guard_candidate', 'guard_sanitized', 'candidate.disassembly.txt', 'native_loop_summary.json']:
        shutil.copy2(old / 'build' / name, b / name)
    identities = s.read(b / 'identity.json')
    assert all(s.sha(b / name) == digest for name, digest in identities.items())
    for exe, log in [('guard_candidate', 'guard.log'), ('guard_sanitized', 'sanitizers.log')]:
        run(['taskset', '-c', str(c['cpu']), str(b / exe)], b / log)
    run(['taskset', '-c', str(c['cpu']), str(R / '.venv-target/bin/python'),
         str(R / 'diagnostics' / c['source_diagnostic'] / 'validate.py'), '--attempt', str(out)], b / 'numerical-validation.log')
    assert s.read(out / 'candidate_validation.json')['checks'] == 280
    print('GATES_PASS 24432each/3053shapes numerical280', flush=True)
    run(['perf', '--version'], out / 'perf-version.txt')
    records = []
    for repeat in range(1, c['processes'] + 1):
        run([str(R / '.venv-target/bin/python'), '-u', str(H / 'profile_worker.py'),
             str(out / f'repeat-{repeat}'), str(out)], out / f'worker-{repeat}.log')
        records += classify(out, out / f'repeat-{repeat}', c)
        print('PROFILE_REPEAT_PASS', repeat, flush=True)
    assert len(records) == 12
    s.verify(cfg)
    assert all(s.sha(b / name) == digest for name, digest in identities.items())
    s.save(out / 'complete.json', dict(passed=True, processes=3, aa_batches=252, profile_passes=12,
                                     samples=sum(row['samples'] for row in records), candidate_unchanged=True, scope=c['scope']))
    print('DONE:', out, flush=True)
except BaseException as error:
    s.save(out / 'failure.json', dict(error=str(error), traceback=traceback.format_exc()))
    raise
finally:
    (lock / 'profile_owner.json').unlink()
    lock.rmdir()
    s.archive_attempt(out)
