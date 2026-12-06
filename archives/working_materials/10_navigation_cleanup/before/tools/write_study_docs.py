#!/usr/bin/env python3
"""Format the authored claim ledger and map every plain-report paragraph."""
import csv
from pathlib import Path
R=Path(__file__).resolve().parents[1]
claims=list(csv.DictReader((R/'docs/claim_experiment_map.csv').open()));byid={c['claim_id']:c for c in claims}
md=['# Report claims and ECE experiments','','Native evidence from suite-target-20261029T024716Z, its separate timing follow-up, controlled alignment probe, recovered one-shape smoke and full 35-shape placement matrix have been verified and analyzed. The probe confirms an input-placement effect on C192/S1600/O64; the full study extends input controls across 35 shapes at output0, with residual variability and retained ties. Original rankings and official ties are retained. The table distinguishes proof, observed scope and remaining limits. Exact artifact hashes: native_artifact_index.csv; detailed findings: ../report/native_findings.txt, ../report/alignment_probe_findings.txt and ../report/alignment_smoke_findings.txt and ../report/full_alignment_findings.txt. C33 records complete recurring-copy comparisons; full-study choices remain descriptive, without a newly replayed policy.','','| Claim | Code experiment or proof | Available support / scope | Missing evidence |','|---|---|---|---|']
for c in claims:md.append('| '+c['claim_id']+' '+c['claim']+' | '+c['code_experiment']+' | '+c['observed_scope']+' | '+c['remaining_evidence']+' |')
md+=['','Exact artifact paths are in claim_experiment_map.csv. Exact JNZ/fused-pair latency, continuous effective frequency, full-model candidate substitution and cross-layer shared-layout integration are not established by this suite. The archived sources/results are preserved separately from revised reporting tools.']
(R/'docs/claim_experiment_map.md').write_text('\n'.join(md)+'\n')
# One source line per natural paragraph; headings have no empirical claim.
ids=['', '', 'C01', 'C02,C03', '', 'C10,C16', 'C04,C16,C21', 'C17,C18,C29', '', 'C07,C08', 'C09', 'C08,C09,C30', '', 'C02,C12', 'C04,C11,C13,C15', 'C07,C14,C31,C06', '', 'C15', 'C22,C23', 'C24', '', 'C25,C26', 'C27', 'C28,C29', 'C29,C31,C32', 'C19,C29,C33', 'C05,C29,C31', 'C27,C30,C31,C32,C33']
rows=[];paragraph=0
for lineno,line in enumerate((R/'report/report_plain_language.txt').read_text().splitlines(),1):
 if not line.strip():continue
 cc=ids[paragraph];paragraph+=1;linked=[byid[c] for c in cc.split(',') if c]
 rows.append({'source_file':'report/report_plain_language.txt','line':lineno,'exact_text':line,'claim_ids':cc or 'heading','code_experiments':'; '.join(dict.fromkeys(c['code_experiment'] for c in linked)),'evidence_artifacts':'; '.join(dict.fromkeys(c['source_or_result'] for c in linked))})
assert paragraph==len(ids)
with (R/'docs/plain_report_line_map.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
print('Formatted',len(claims),'claim rows and',len(rows),'plain-report source rows. No experiments executed.')
