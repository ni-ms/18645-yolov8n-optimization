#!/usr/bin/env python3
"""Map every report source paragraph/table and rendered text line to claim IDs."""
import ast,csv,html,json,re
from pathlib import Path
from difflib import SequenceMatcher
from pypdf import PdfReader
R=Path(__file__).resolve().parents[1]
j={}
claims={x['claim_id']:x for x in csv.DictReader((R/'docs/claim_experiment_map.csv').open())}
rows=[]
def clean(s):return html.unescape(re.sub('<[^>]*>',' ',str(s))).strip()
for item in json.loads((R/'report/report_statements.json').read_text()):
 value=item['content'];f=item['kind']
 content=' | '.join(' / '.join(clean(c) for c in row) for row in value) if f=='table' else clean(value)
 cc=[claims[c] for c in item['claim_ids'].split(',') if c]
 rows.append({'statement_id':item['statement_id'],'page':item['page'],'source_file':item['source_file'],'source_line':item['source_line'],'kind':f,'exact_statement_or_table':content,'claim_ids':item['claim_ids'] or 'heading/author/references','code_experiments':'; '.join(dict.fromkeys(c['code_experiment'] for c in cc)),'evidence_artifacts':'; '.join(dict.fromkeys(c['source_or_result'] for c in cc)),'remaining_evidence':'; '.join(dict.fromkeys(c['remaining_evidence'] for c in cc))})
with (R/'docs/technical_report_statement_map.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
# Match rendered lines to exact statements on the same page. Table headers/numeric
# cells can be ambiguous; ties retain all matches rather than pretending certainty.
norm=lambda s:re.sub('[^a-z0-9]','',s.lower())
line_rows=[]
for pidx,p in enumerate(PdfReader(R/'report/generated/pdf/technical_report.pdf').pages,1):
 for lineno,line in enumerate(p.extract_text().splitlines(),1):
  n=norm(line)
  if not n:continue
  pool=[r for r in rows if r['page']==pidx]
  matches=[r for r in pool if n in norm(r['exact_statement_or_table'])]
  if not matches:
   # Exported spacing/hyphenation can differ at a line break.
   scores=[(SequenceMatcher(None,n,norm(r['exact_statement_or_table'])).find_longest_match().size/max(len(n),1),r) for r in pool]
   best=max(x[0] for x in scores)
   matches=[r for score,r in scores if score==best] if best>=.85 else []
  footer='Project 2' in line and 'October' in line or re.fullmatch(r'\d\s*/\s*4',line.strip())
  if footer:matches=[]
  cc=sorted({c for r in matches for c in r['claim_ids'].split(',') if c.startswith('C')})
  line_rows.append({'pdf_page':pidx,'extracted_line_number':lineno,'exact_rendered_line':line,'statement_ids':','.join(r['statement_id'] for r in matches) if matches else 'page furniture or bibliography','claim_ids':','.join(cc) or 'heading/page furniture/references','code_experiments':'; '.join(dict.fromkeys(claims[c]['code_experiment'] for c in cc)),'match_note':'multiple table/context matches retained' if len(matches)>1 else 'matched statement' if matches else 'non-claim'})
with (R/'docs/technical_report_line_map.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(line_rows[0]));w.writeheader();w.writerows(line_rows)
print(len(rows),'report paragraphs/tables;',len(line_rows),'rendered text lines mapped')
