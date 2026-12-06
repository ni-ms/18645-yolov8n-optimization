"""ECE-only build/gates and three-process coarse phase diagnostic."""
from pathlib import Path
import datetime
import json
import os
import shutil
import subprocess
import sys
import traceback

R = Path('/scratch/nmsharma/project2_1x1')
H = R / 'diagnostics/phase_timing_v1'
assert os.uname().nodename.split('.')[0] == 'ece006'
os.sched_setaffinity(0, {0})
for name in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS']:
    os.environ[name] = '1'
os.environ['P2_BASELINE_CONFIGURATION'] = 'verified-source-matched-compiler'
sys.path.insert(0, str(H))
import support as s
from build import build_and_validate

c = s.read(H / 'config.json')
c.update(cpu=18, siblings=[18, 38], config_sha256=s.sha(H / 'config.json'))
s.target_check()
s.verify(c)
lock = R / 'build/suite.lock'
lock.mkdir()
out = R / 'results/raw' / ('phase-timing-v1-run-' + datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + str(os.getpid()))
out.mkdir()
s.save(lock / 'phase_owner.json', dict(pid=os.getpid(), attempt=str(out)))
print('ATTEMPT:', out, flush=True)
try:
    shutil.copytree(H, out / 'diagnostic_sources', ignore=shutil.ignore_patterns('__pycache__'))
    for name in ['run_phase_timing_v1.py', 'phase_timing_worker_v1.py']:
        shutil.copy2(R / 'diagnostics' / name, out / 'diagnostic_sources' / name)
    s.save(out / 'run_config.json', c)
    build_and_validate(out, c)
    assert s.read(out / 'candidate_validation.json')['checks'] == 280
    print('GATES_PASS 24432each/3053shapes numerical280', flush=True)
    for repeat in range(1, 4):
        with (out / f'worker-{repeat}.log').open('x') as f:
            p = subprocess.run([sys.executable, '-u', str(R / 'diagnostics/phase_timing_worker_v1.py'),
                                str(out / f'repeat-{repeat}'), str(out)], cwd=R, stdout=f, stderr=subprocess.STDOUT)
        assert p.returncode == 0, (repeat, p.returncode)
        print('PHASE_REPEAT_PASS', repeat, flush=True)
    s.verify(c)
    s.save(out / 'complete.json', dict(passed=True, processes=3, accepted_rows=378, output_checks=135,
        scope='Primary diagnostic only; four operations plus original bracketing anchors. No optimization/full-five frame.'))
    print('DONE:', out, flush=True)
except BaseException as exc:
    s.save(out / 'failure.json', dict(error=str(exc), traceback=traceback.format_exc()))
    raise
finally:
    (lock / 'phase_owner.json').unlink()
    lock.rmdir()
    s.archive_attempt(out)
