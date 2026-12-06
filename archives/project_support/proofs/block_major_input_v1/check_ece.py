"""Check the pinned Lean model on ECE; preserve a fresh transcript each time."""
from pathlib import Path
import datetime
import hashlib
import json
import os
import re
import subprocess
import uuid

assert os.uname().nodename.split('.')[0] == 'ece006', 'ECE only'
root = Path('/scratch/nmsharma/project2_1x1')
source = root / 'proofs/block_major_input_v1/PanelCopy.lean'
lean = Path('/scratch/nmsharma/p2-lean-toolchain/lean-4.19.0-linux/bin/lean')
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
out = root / 'results' / f'block-major-proof-check-{stamp}-{uuid.uuid4().hex[:8]}'
out.mkdir()
version = subprocess.check_output([str(lean), '--version'], text=True)
(out / 'version.txt').write_text(version)
assert 'version 4.19.0' in version
assert not re.search(r'\b(sorry|admit|axiom)\b', source.read_text())
with (out / 'proof-check.log').open('x') as f:
    result = subprocess.run([str(lean), str(source)], cwd=root, text=True,
                            stdout=f, stderr=subprocess.STDOUT)
text = (out / 'proof-check.log').read_text()
dependencies = re.findall(r'depends on axioms: \[([^]]*)\]', text)
passed = (result.returncode == 0 and len(dependencies) == 18 and
          all(set(x.split(', ')) <= {'propext', 'Classical.choice', 'Quot.sound'}
              for x in dependencies) and 'warning:' not in text)
receipt = dict(passed=passed, lean_version=version.strip(),
               proof_source=str(source.relative_to(root)), proof_sha256=sha(source),
               toolchain_archive_sha256=sha(lean.parents[2] / 'lean-4.19.0-linux.tar.zst'),
               lean_binary_sha256=sha(lean), returncode=result.returncode,
               printed_root_theorems=len(dependencies), proof_placeholder_check_passed=True,
               theorem_dependencies=dependencies,
               transcript_sha256=sha(out / 'proof-check.log'),
               source_assembly_generated=False, target_kernel_executed=False,
               scope='Schedule and memory-index model; not verification of C++ or machine code',
               output=str(out.relative_to(root)))
(out / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps(receipt, indent=2))
assert passed, 'Keep failed proof transcript'
