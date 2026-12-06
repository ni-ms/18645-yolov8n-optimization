#!/usr/bin/env python3
"""Fallback trace of actual unmodified baseline entry points using debug symbols."""
import argparse,subprocess,shutil,json
from common import *
p=argparse.ArgumentParser();p.add_argument('out',type=Path);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
status=a.out/'gdb-status.json'
missing=[tool for tool in ['gdb','nm'] if not shutil.which(tool)]
if missing:
 save(status,{'captured':False,'inner_path':'_____ <to do>','reason':'unavailable tools: '+', '.join(missing)});raise SystemExit(0)
libraries=list((ROOT/'build/opencv-reference/install').glob('lib*/libopencv_dnn.so.4.12.0'))
if not libraries:save(status,{'captured':False,'reason':'matching unstripped baseline library unavailable'});raise SystemExit(0)
symbol_result=subprocess.run(['nm','-a',str(libraries[0])],capture_output=True,text=True)
(a.out/'nm.log').write_text(symbol_result.stdout+'\n'+symbol_result.stderr)
if symbol_result.returncode:
 save(status,{'captured':False,'inner_path':'_____ <to do>','reason':'nm failed; see nm.log','exit_code':symbol_result.returncode});raise SystemExit(0)
symbols=symbol_result.stdout
names=sorted({s.split()[-1] for s in symbols.splitlines() if any(t in s for t in ['convBlock_F32','convBlockMR1_F32','runFastConv']) and s.split()[-1].startswith('_Z')})
commands=['set pagination off','set confirm off','set breakpoint pending on','set disassembly-flavor intel','set print thread-events off']
for i,name in enumerate(names,1):
 commands+=['break '+name,'commands','silent','printf "P2_PATH_HIT '+name+'\\n"','bt 3','x/20i $pc',f'disable {i}','continue','end']
commands+=['run','quit'];script=a.out/'gdb-commands.txt';script.write_text('\n'.join(commands)+'\n')
argv=['gdb','-q','-batch','-x',str(script),'--args',__import__('sys').executable,'tools/probe_baseline.py','--seconds','.1','--out',str(a.out/'baseline-gdb.json')]
try:r=subprocess.run(argv,cwd=ROOT,capture_output=True,text=True,timeout=45)
except subprocess.TimeoutExpired as exc:
 def decoded(s):return s.decode(errors='replace') if isinstance(s,bytes) else s or ''
 (a.out/'gdb-trace.txt').write_text(decoded(exc.stdout)+'\n'+decoded(exc.stderr))
 save(status,{'captured':False,'inner_path':'_____ <to do>','reason':'gdb trace timeout'});raise SystemExit(0)
(a.out/'gdb-trace.txt').write_text(r.stdout+'\n'+r.stderr)
hits=[s for s in r.stdout.splitlines() if s.startswith('P2_PATH_HIT ')]
save(status,{'captured':bool(hits),'exit_code':r.returncode,'hit_symbols':hits,'library':str(libraries[0]),'library_sha256':sha(libraries[0]),'inner_path':'actual hit symbols above; interpret CPU dispatch from symbol/disassembly' if hits else '_____ <to do>'})
