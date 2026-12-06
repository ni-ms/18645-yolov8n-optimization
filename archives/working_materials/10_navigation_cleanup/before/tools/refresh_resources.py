"""Refresh curated hand-in/reference copies; never edits source documents."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import shutil,json,hashlib
R=Path(__file__).resolve().parents[1]
dest=R/'resources'
spec=[
 ('output/pdf/project2_report_latex.pdf','submission/report.pdf','Four-page calculation-led LaTeX report; needs newer full-matrix findings reconciled.'),
 ('output/slides/project2_implementation.pptx','submission/presentation.pptx','Presentation; newer full-matrix findings not yet included.'),
 ('evidence/handout.pdf','assignment/project2_handout.pdf','Official problem statement and submission requirements.'),
 ('evidence/proposal.docx','assignment/proposal.docx','Original project proposal/reference.'),
 ('output/pdf/project2_calculations.pdf','supporting/calculations.pdf','Eight-page worked calculation supplement; not part of the four-page report limit.'),
 ('output/pdf/project2_report.pdf','supporting/technical_report_with_full_matrix.pdf','Later technical report incorporating the full alignment matrix; alternate supporting report, not silently substituted for the requested LaTeX report.'),
 ('report/speaker_notes.txt','supporting/speaker_notes.txt','Presentation notes.'),
 ('report/full_alignment_findings.txt','supporting/full_alignment_findings.txt','Latest complete placement-controlled study.'),
 ('report/timing_data_quality_audit.txt','supporting/timing_data_quality_audit.txt','Timing repeatability limits and required follow-up.'),
 ('output/project2_latex_source.zip','sources/latex_project.zip','Editable LaTeX report and calculation project.')]
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
entries=[]
for original,target,note in spec:
 s=R/original;d=dest/target
 if not s.is_file():raise FileNotFoundError(s)
 d.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(s,d)
 entries.append(dict(file=target,source=original,sha256=sha(d),note=note))
p=dest/'sources/kernel_sources.zip'
with ZipFile(p,'w',compression=ZIP_DEFLATED) as z:
 for folder in ['src','include','configs','tools']:
  for f in sorted((R/folder).rglob('*')):
   if f.is_file() and '__pycache__' not in f.parts and f.suffix!='.pyc':z.write(f,f.relative_to(R))
 for name in ['requirements-target.txt','README.md','status.md','AGENTS.md']:z.write(R/name,name)
entries.append(dict(file='sources/kernel_sources.zip',source='src/, include/, configs/, tools/, root guidance',sha256=sha(p),note='Source snapshot; native datasets and bundled dependencies remain in the project.'))
(dest/'manifest.json').write_text(json.dumps(dict(updated='2026-10-30',submission_ready=False,reason='Full matrix is verified, but LaTeX/slides need reconciliation and timing/rehearsal limits remain.',files=entries),indent=2)+'\n')
lines=['# Submission resources','','Updated: 30 October 2026. Read [project status](../status.md) before hand-in.','','## Readiness','','Files are collected here, but this package is not yet marked submission-ready. The requested LaTeX report/calculation supplement describe the later controlled evidence as covering one shape and omit the completed full alignment matrix. They need reconciliation with that newer evidence. The alternate technical report includes newer results; the presentation also needs reconciliation. See status.md and the timing-quality audit. No file has been submitted to Canvas.','','## Files','','| File | Purpose / scope |','|---|---|']
lines += [f"| [{e['file']}]({e['file']}) | {e['note']} |" for e in entries]
lines+=['','The handout requests an individual 3–4-page PDF and a 20-minute presentation. Keep calculations.pdf as supporting material unless the professor permits an appendix. The assignment/proposal files are references, not additional required submissions.','','Refresh these copies after approved source changes with python3 tools/refresh_resources.py. The manifest records each source and copied-file SHA-256. Do not edit exported copies as the only editable source.','']
(dest/'README.md').write_text('\n'.join(lines))
print(f'Resources refreshed: {len(entries)} files.')
