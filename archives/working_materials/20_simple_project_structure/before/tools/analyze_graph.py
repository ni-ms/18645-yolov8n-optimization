#!/usr/bin/env python3
import onnx
from common import *
m=onnx.load(ROOT/'data/yolov8n-s320.onnx');producer={o:n for n in m.graph.node for o in n.output};consumer={}
for n in m.graph.node:
 for x in n.input:consumer.setdefault(x,[]).append(n)
rows=[]
for c in cases():
 if c['resolution']!=320 or c['image_position']!=1:continue
 n=next(n for n in m.graph.node if n.name==c['layer_id'])
 p=producer.get(n.input[0]);outs=consumer.get(n.output[0],[])
 rows.append({'layer':n.name,'input':n.input[0],'producer':{'name':p.name,'op':p.op_type} if p else None,'consumers':[{'name':v.name,'op':v.op_type} for v in outs]})
save(ROOT/'evidence/graph_neighbors.json',rows)
print(json.dumps(rows[:5]+rows[-3:],indent=2))
