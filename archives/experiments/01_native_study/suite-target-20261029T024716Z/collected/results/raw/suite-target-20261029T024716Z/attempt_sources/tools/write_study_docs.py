#!/usr/bin/env python3
"""Format the authored claim ledger and map every plain-report paragraph."""
import csv
from pathlib import Path
R=Path(__file__).resolve().parents[1]
claims=list(csv.DictReader((R/'docs/claim_experiment_map.csv').open()));byid={c['claim_id']:c for c in claims}
md=['# Report claims and ECE experiments','','Current evidence is mathematical/source reasoning, primary instruction data and archived target/capture provenance. Every new execution result is pending. The table distinguishes proof from a planned experiment.','','| Claim | Code experiment or proof | Available support / scope | Missing evidence |','|---|---|---|---|']
for c in claims:md.append('| '+c['claim_id']+' '+c['claim']+' | '+c['code_experiment']+' | '+c['observed_scope']+' | '+c['remaining_evidence']+' |')
md+=['','Exact artifact paths are in claim_experiment_map.csv. Paths containing <timestamp> designate expected ECE outputs, not existing results. Individual compare/branch dependence, full-model candidate substitution and cross-layer shared-layout integration are not implemented by this suite.']
(R/'docs/claim_experiment_map.md').write_text('\n'.join(md)+'\n')
# One source line per natural paragraph; headings have no empirical claim.
ids=['','','C01','C02,C03','','C10,C16','C04,C16,C21','C17,C18,C29','','C07,C08','C09','C08,C09,C30','','C02,C12','C04,C11,C13,C15','C07,C14,C31','','C15','C22,C23','C24','','C25,C26','C27','C28,C29','C30,C31']
rows=[];paragraph=0
for lineno,line in enumerate((R/'report/report_plain_language.txt').read_text().splitlines(),1):
 if not line.strip():continue
 cc=ids[paragraph];paragraph+=1;linked=[byid[c] for c in cc.split(',') if c]
 rows.append({'source_file':'report/report_plain_language.txt','line':lineno,'exact_text':line,'claim_ids':cc or 'heading','code_experiments':'; '.join(dict.fromkeys(c['code_experiment'] for c in linked)),'evidence_artifacts':'; '.join(dict.fromkeys(c['source_or_result'] for c in linked))})
assert paragraph==len(ids)
with (R/'docs/plain_report_line_map.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
print('Formatted',len(claims),'claim rows and',len(rows),'plain-report source rows. No experiments executed.')
