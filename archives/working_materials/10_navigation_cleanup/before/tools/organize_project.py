from pathlib import Path
import os,shutil,json
R=Path(__file__).resolve().parents[1];moves=[]
if (R/'archives/organization_manifest.json').exists():
 print('Organization already recorded; preserving the existing inventory. Use refresh_resources.py for exports.');raise SystemExit(0)
def move(src,dst,link=False):
 s=R/src;d=R/dst
 if s.is_symlink() or not s.exists():return
 if d.exists():raise RuntimeError(f'Destination exists: {d}')
 d.parent.mkdir(parents=True,exist_ok=True)
 files=[p for p in s.rglob('*') if p.is_file() and not p.is_symlink()] if s.is_dir() else [s]
 inventory=[dict(path=str(p.relative_to(s)) if s.is_dir() else s.name,bytes=p.stat().st_size) for p in files]
 shutil.move(str(s),str(d))
 if link:s.symlink_to(os.path.relpath(d,s.parent),target_is_directory=d.is_dir())
 moves.append(dict(original=src,canonical=dst,compatibility_link=link,files=inventory))
old='archives/2026-10-28-retired-results'
if (R/old).is_dir() and not (R/old).is_symlink():
 for p in list((R/old).iterdir()):
  category='01_reference_project' if p.name.startswith('reference_project') else '02_retired_outputs' if p.name.startswith('prior_generated') else '00_original_metadata'
  move(str(p.relative_to(R)),f'archives/00_prior_work/{category}/{p.name}')
 (R/old).rmdir()
runs=[('suite-target-20261029T024716Z','01_native_study'),('unstable-followup-20261029T073245Z-1651678','02_timing_followup'),('alignment-probe-20261029T161024Z-1842396','03_alignment_probe'),('alignment-resume-smoke-20261029T171518Z-1868886','04_alignment_smoke'),('alignment-rerun-full-20261029T174515Z-1883027','05_full_alignment')]
for run,step in runs:
 base=f'archives/experiments/{step}/{run}'
 move(f'results/collected/{run}',base+'/collected',True)
 for p in list((R/'results/analysis').glob(run+'*')):move(str(p.relative_to(R)),base+'/analysis/'+p.name,True)
 for p in list((R/'results').glob(run+'.tar.gz*')):move(str(p.relative_to(R)),base+'/bundles/'+p.name,True)
for p in list((R/'results').iterdir()):
 if p.is_symlink() or not p.is_file():continue
 name=p.name
 if 'tools.tar.gz' in name:
  step='06_process_diagnostic' if 'three-case' in name else '05_full_alignment' if 'alignment-rerun' in name else '04_alignment_smoke' if 'alignment-resume' in name else '03_alignment_probe' if 'alignment-probe' in name else '02_timing_followup'
  move(str(p.relative_to(R)),f'archives/experiments/{step}/tool_bundles/{name}',True)
 elif name.startswith('quiet-core-scan-'):move(str(p.relative_to(R)),f'archives/experiments/05_full_alignment/preflight/{name}',True)
for name,step in [('alignment-rerun-preparation','05_full_alignment'),('alignment-rerun-smoke-20261029T165636Z-1858693','04_alignment_smoke')]:
 move(f'results/analysis/{name}',f'archives/experiments/{step}/preparation/{name}',True)
for p in list((R/'results/raw').iterdir()):
 if p.name.startswith('access-'):move(str(p.relative_to(R)),f'archives/experiments/00_setup/{p.name}',True)
for p in list(R.glob('.chart-data-*')):move(p.name,f'archives/working_materials/01_chart_scratch/{p.name}')
move('build','archives/working_materials/02_generated_build/build',True)
move('output/experiment-explorer','archives/working_materials/03_optional_web_companions/experiment-explorer',True)
move('output/convolution-field-guide.html','archives/working_materials/03_optional_web_companions/convolution-field-guide.html',True)
for folder in ['latex_report','latex_calculations']:move(f'report/{folder}/main.log',f'archives/working_materials/04_latex_logs/{folder}.log')
move('.idea','archives/working_materials/05_editor_settings/idea',True)
move('tmp','archives/working_materials/06_temporary_output/tmp')
shutil.copy2(R/'README.md',R/'archives/working_materials/README_before_organization.md')
for step,title in [('00_setup','Access and environment setup'),('01_native_study','Original native study'),('02_timing_followup','Longer timing follow-up'),('03_alignment_probe','Controlled alignment probe'),('04_alignment_smoke','Recovered smoke and recurring-copy checks'),('05_full_alignment','Full placement-controlled matrix'),('06_process_diagnostic','Prepared targeted process-shift diagnostic')]:
 p=R/'archives/experiments'/step;p.mkdir(parents=True,exist_ok=True)
 (p/'README.md').write_text(f'# {title}\n\nBrowse this step first; run identifiers retain exact provenance. Collected holds preserved returned contents, analysis holds offline reviews, and bundles holds compressed evidence and checksum files. Preparation/tool bundles are labeled separately and are not execution evidence.\n\nHistorical paths under results are compatibility symlinks. Do not edit preserved snapshots or recompress evidence bundles.\n')
(R/'archives/organization_manifest.json').write_text(json.dumps(dict(date='2026-10-30',timezone='America/Los_Angeles',policy='Archive rather than delete; preserve run bytes and tool paths.',moves=moves),indent=2)+'\n')
(R/'archives/latest_archive.txt').write_text('archives/00_prior_work\n')
p=R/'completion.json';c=json.loads(p.read_text());c['historical_archives']='archives/00_prior_work';p.write_text(json.dumps(c,indent=2)+'\n')
print(f'Organized {len(moves)} paths.')
