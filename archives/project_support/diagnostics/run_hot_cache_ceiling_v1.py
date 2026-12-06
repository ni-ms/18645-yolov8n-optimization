"""ECE-only fresh gates, machine-code model and three-process hot-cache study."""
from pathlib import Path
import datetime
import os
import shutil
import subprocess
import sys
import traceback

R = Path('/scratch/nmsharma/project2_1x1')
H = R / 'diagnostics/hot_cache_ceiling_v1'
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
out = R / 'results/raw' / ('hot-cache-ceiling-v1-run-' + datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + str(os.getpid()))
out.mkdir()
s.save(lock / 'hot_owner.json', dict(pid=os.getpid(), attempt=str(out)))
print('ATTEMPT:', out, flush=True)
try:
    shutil.copytree(H, out / 'diagnostic_sources', ignore=shutil.ignore_patterns('__pycache__'))
    s.save(out / 'run_config.json', c)
    build_and_validate(out, c)
    assert s.read(out / 'candidate_validation.json')['checks'] == 280
    print('GATES_PASS 24432each/3053shapes numerical280 supplemental360each', flush=True)
    subprocess.run([sys.executable, str(H / 'inspect_hot.py'), str(out)], check=True, cwd=R)
    for repeat in range(1, 4):
        with (out / f'worker-{repeat}.log').open('x') as f:
            p = subprocess.run([sys.executable, '-u', str(H / 'hot_cache_worker_v1.py'),
                                str(out / f'repeat-{repeat}'), str(out)], cwd=R, stdout=f, stderr=subprocess.STDOUT)
        assert p.returncode == 0, (repeat, p.returncode)
        print('HOT_REPEAT_PASS', repeat, flush=True)
    s.verify(c)
    s.save(out / 'complete.json', dict(passed=True, processes=3, accepted_rows=567,
        output_checks=216, captured_micro_group_checks=126,
        scope='Separate diagnostic only. Hot input preparation excluded; full public calls retain all copies/cleanup/fence. Microkernel throughput is not operator peak.'))
    print('DONE:', out, flush=True)
except BaseException as exc:
    s.save(out / 'failure.json', dict(error=str(exc), traceback=traceback.format_exc()))
    raise
finally:
    (lock / 'hot_owner.json').unlink()
    lock.rmdir()
    s.archive_attempt(out)
