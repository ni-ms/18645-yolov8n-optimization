"""Correct the measured lookahead prototype's compiler input reloads; ECE generation only."""
from pathlib import Path
import hashlib,json,tarfile
R=Path(__file__).resolve().parents[1];old=R/'diagnostics/primary_load_ahead_v1';b=R/'diagnostics/primary_load_ahead_v2';b.mkdir()
skip={'manifest.json','fixed_tiles.h','tail_tiles.h','pack_tiles.h','preparation_review.json','preparation-tests.txt','syntax-only-preparation.log'}
for p in old.iterdir():
 if p.is_file() and p.name not in skip:(b/p.name).write_text(p.read_text().replace('primary_load_ahead_v1','primary_load_ahead_v2').replace('primary-load-ahead-v1','primary-load-ahead-v2'))
p=b/'generate_fixed.py';s=p.read_text();needle="        lines.append('  for(int k=kb;k<ke;k+=U){')";assert needle in s
needle="            for i in range(m):\n                lines.append(f'    __m256 q=";assert needle in s
s=s.replace(needle,"            lines.append(force_inputs())\n"+needle,1)
s=s.replace('def register_constraint(m):', '''def force_inputs():
    # Emit only on ECE. Unknown identity outputs prevent memory-FMA folding.
    return '    if constexpr(Ahead){asm volatile("" : "+x"(x0),"+x"(x1));}'

def register_constraint(m):''',1)
s=s.replace("return '     asm volatile(\"\" : '+operands+' : \"x\"(carried));'", "return '     asm volatile(\"\" : '+operands+',\"+x\"(x0),\"+x\"(x1) : \"x\"(carried));'")
assert 'force_inputs()' in s and '+x\"(x1)' in s;p.write_text(s)
p=b/'config.json';c=json.loads(p.read_text());c['study']='Corrective lookahead prototype after v1 regresses0.741–0.887% and ECE emits6memory-FMAs. Force current input values into registers to test intended same-load-count schedule. Both retain streaming+fence; no predicted gain.';c['preceding_verified_study']='archives/experiments/29_load_ahead/matched_primary_synthesis.json';c['course_review']+=' Force input outputs are identity empty constraints generatedECE; prohibit folding unchanged memory operands into FMAs. Actual moves/spills/full-call timing decide.';p.write_text(json.dumps(c,indent=2)+'\n')
p=b/'README.txt';p.write_text(p.read_text()+'\nCorrective v2: prior v1 regresses0.741–0.887% and emits6memory-operand FMAs. Add ECE-generated identity register constraints for both current input vectors before arithmetic and across lookahead dependency. Target is zero memory-operand FMAs, with same logical loads/FMA order; compiler allocation and speed unproven. Exact current frozen control remains bd709f01…variant1.\n')
a=R/'archives/experiments/30_load_ahead_registers';a.mkdir();p=a/'local_preparation_sources.tar.gz'
with p.open('xb') as f,tarfile.open(fileobj=f,mode='w:gz') as t:
 for q in sorted(b.iterdir()):
  if q.is_file():t.add(q,arcname=str(q.relative_to(R)),recursive=False)
Path(str(p)+'.sha256').write_text(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name+'\n')
s=(R/'diagnostics/prepare_load_ahead_ece.py').read_text().replace('primary_load_ahead_v1','primary_load_ahead_v2').replace('primary-load-ahead-v1','primary-load-ahead-v2');(R/'diagnostics/prepare_load_ahead_registers_ece.py').write_text(s)
print(hashlib.sha256(p.read_bytes()).hexdigest())
