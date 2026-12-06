#!/usr/bin/env python3
import xml.etree.ElementTree as E
from common import ROOT,sha,save
want={'VFMADD231PS (YMM, YMM, YMM)','VMOVUPS (YMM, M256)','VMOVUPS (M256, YMM)','VBROADCASTSS (YMM, M32)','ADD (R64, I8)','CMP (R64, R64)','JNZ (Rel8)','LEA_B_I (R64)','LEA_B_IS_D8 (R64)','LEA_B_I_D8 (R64)'}
xml=ROOT/'evidence/uops-instructions.xml';rows=[]
for ev,e in E.iterparse(xml,events=['end']):
 if e.tag=='instruction':
  if e.get('string') in want:
   a=e.find("architecture[@name='BDW']/measurement")
   if a is not None:rows.append({'instruction':e.attrib,'measurement':a.attrib,'latencies':[v.attrib for v in a.findall('latency')]})
  e.clear()
save(ROOT/'evidence/broadwell_instructions.json',{'source':'https://uops.info/instructions.xml','sha256':sha(xml),'microarchitecture':'BDW','records':rows})
for r in rows:print(r['instruction']['string'],r['measurement'],r['latencies'])
