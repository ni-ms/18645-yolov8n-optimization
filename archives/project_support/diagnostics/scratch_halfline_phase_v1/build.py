#!/usr/bin/env python3
"""ECE-only isolated candidate build and safety/numerical gates."""
from pathlib import Path
import os
import signal
import subprocess
import sys
import support as s
from inspect_assembly import inspect

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def run_stage(args, stream):
    process = subprocess.Popen(args, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT,
                               start_new_session=True)
    try:
        return process.wait()
    except BaseException:
        try: os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError: pass
        try: process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            try: os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError: pass
            process.wait()
        raise


def build_and_validate(attempt, config):
    s.target_check()
    folder = attempt / 'build'; folder.mkdir(exist_ok=False)
    geometry = {}
    for index in Path(f'/sys/devices/system/cpu/cpu{config["cpu"]}/cache').glob('index*'):
        geometry[index.name] = {}
        for name in ['level', 'type', 'size', 'number_of_sets', 'ways_of_associativity', 'coherency_line_size']:
            try: geometry[index.name][name] = (index / name).read_text().strip()
            except OSError as error: geometry[index.name][name] = str(error)
    s.save(folder / 'cache_geometry.json', geometry)
    commands = []
    journal = folder / 'commands.jsonl'
    with journal.open('x'):
        pass

    def run(args, filename):
        commands.append(args)
        with journal.open('a') as record:
            s.emit(record, {'command': args, 'log': filename, 'start': s.stamp()})
        with (folder / filename).open('x') as stream:
            returncode = run_stage(args, stream)
        with journal.open('a') as record:
            s.emit(record, {'log': filename, 'returncode': returncode, 'end': s.stamp()})
        s.require(returncode == 0, 'Build/validation failed; preserve ' + filename)

    proof = s.read(HERE / 'proof_receipt.json')
    s.require(proof['passed'] and proof['proof_sha256'] == config['proof_sha256'] == s.sha(HERE / 'PanelCopy.lean'),
              'Lean proof identity mismatch.')
    run(['/scratch/nmsharma/p2-lean-toolchain/lean-4.19.0-linux/bin/lean','-o',str(folder/'PanelCopy.olean'),str(HERE/'PanelCopy.lean')],'lean-proof-check.log')
    proof_text=(folder/'lean-proof-check.log').read_text()
    s.require(proof_text.count('depends on axioms:')==18 and 'sorryAx' not in proof_text and 'warning:' not in proof_text,
              'Lean proof check/audit failed.')

    newproof=s.read(HERE/'pipeline_proof_receipt.json')
    s.require(newproof['passed'] and newproof['proof_sha256']==config['pipeline_proof_sha256']==s.sha(HERE/'Pipeline.lean'),'Pipeline proof identity mismatch')
    run(['/usr/bin/env','LEAN_PATH='+str(folder),'/scratch/nmsharma/p2-lean-toolchain/lean-4.19.0-linux/bin/lean','-o',str(folder/'Pipeline.olean'),str(HERE/'Pipeline.lean')],'pipeline-proof-check.log')
    text=(folder/'pipeline-proof-check.log').read_text()
    s.require(text.count('depends on axioms:')+text.count('does not depend on any axioms')==29 and 'sorryAx' not in text and 'warning:' not in text,'Pipeline proof audit failed')
    weightproof=s.read(HERE/'weight_proof_receipt.json')
    s.require(weightproof['passed'] and weightproof['proof_sha256']==config['weight_proof_sha256']==s.sha(HERE/'WeightPipeline.lean'),'Weight proof identity mismatch')
    run(['/usr/bin/env','LEAN_PATH='+str(folder),'/scratch/nmsharma/p2-lean-toolchain/lean-4.19.0-linux/bin/lean','-o',str(folder/'WeightPipeline.olean'),str(HERE/'WeightPipeline.lean')],'weight-proof-check.log')
    text=(folder/'weight-proof-check.log').read_text()
    s.require(text.count('depends on axioms:')+text.count('does not depend on any axioms')==16 and 'sorryAx' not in text and 'warning:' not in text,'Weight proof audit failed')
    phaseproof=s.read(HERE/'phase_proof_receipt.json')
    s.require(phaseproof['passed'] and phaseproof['proof_sha256']==config['phase_proof_sha256']==s.sha(HERE/'ScratchPhase.lean'),'Phase proof identity mismatch')
    run(['/usr/bin/env','LEAN_PATH='+str(folder),'/scratch/nmsharma/p2-lean-toolchain/lean-4.19.0-linux/bin/lean',str(HERE/'ScratchPhase.lean')],'phase-proof-check.log')
    text=(folder/'phase-proof-check.log').read_text()
    s.require(text.count('depends on axioms:')+text.count('does not depend on any axioms')==16 and 'sorryAx' not in text and 'warning:' not in text,'Phase proof audit failed')
    compiler = config['build']['compiler']
    run([compiler, '--version'], 'compiler.txt')
    s.require(config['build']['compiler_version_required'] in (folder / 'compiler.txt').read_text(),
              'Use the original GCC8.5 compiler; no compiler substitution.')
    flags = config['build']['flags']
    source = HERE / 'candidate.cpp'
    library = folder / 'libpanel5_candidate.so'
    run([compiler, *flags, '-fPIC', '-shared', str(source), '-o', str(library)], 'candidate-build.log')
    run([compiler, *flags, '-S', '-masm=intel', str(source), '-o', str(folder / 'candidate.intel.s')], 'assembly-build.log')
    run(['objdump', '-d', '-M', 'intel', '--no-show-raw-insn', str(library)], 'candidate.disassembly.txt')
    s.save(folder / 'assembly_review.json', inspect((folder / 'candidate.disassembly.txt').read_text()))
    run([sys.executable,str(HERE/'inspect_native_deep.py'),str(folder/'candidate.disassembly.txt'),
         str(folder/'native_loop_summary.json')], 'native-deep-inspection.log')
    run([sys.executable,str(HERE/'inspect_pipeline.py'),str(folder)], 'pipeline-feasibility.log')
    guard = folder / 'guard_candidate'
    run([compiler, *flags, str(HERE / 'guard.cpp'), '-L' + str(folder), '-lpanel5_candidate',
         '-Wl,-rpath,$ORIGIN', '-o', str(guard)], 'guard-build.log')
    run(['ldd', str(guard)], 'guard-linked-libraries.txt')
    s.require(str(library) in (folder / 'guard-linked-libraries.txt').read_text(), 'Guard did not resolve this candidate library.')
    run(['taskset', '-c', str(config['cpu']), str(guard)], 'guard.log')
    sanitizer = config['build']['sanitizer_compiler']
    sanitized = folder / 'libpanel5_candidate_san.so'
    sanflags = [*flags, '-g', '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
                '-fno-sanitize-recover=all']
    run([sanitizer, '--version'], 'sanitizer-compiler.txt')
    run([sanitizer, *sanflags, '-fPIC', '-shared', str(source), '-o', str(sanitized)], 'sanitizer-build.log')
    san_guard = folder / 'guard_sanitized'
    run([sanitizer, *sanflags, str(HERE / 'guard.cpp'), '-L' + str(folder), '-lpanel5_candidate_san',
         '-Wl,-rpath,$ORIGIN', '-o', str(san_guard)], 'sanitizer-guard-build.log')
    run(['ldd', str(san_guard)], 'sanitizer-linked-libraries.txt')
    s.require(str(sanitized) in (folder / 'sanitizer-linked-libraries.txt').read_text(), 'Sanitizer guard resolved another candidate.')
    run(['taskset', '-c', str(config['cpu']), str(san_guard)], 'sanitizers.log')
    identities = {p.name: s.sha(p) for p in [library, guard, sanitized, san_guard]}
    s.save(folder / 'identity.json', identities)
    run(['taskset', '-c', str(config['cpu']), sys.executable, '-u', str(HERE / 'validate.py'),
         '--attempt', str(attempt)], 'numerical-validation.log')
    s.save(folder / 'commands.json', commands)
    s.require(all(s.sha(folder / name) == digest for name, digest in identities.items()),
              'Built artifacts changed during validation.')
