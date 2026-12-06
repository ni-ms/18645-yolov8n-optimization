#!/usr/bin/env python3
"""Stream all 100 images through unmodified reference graphs and replay Conv nodes.
This does not substitute native kernels into the full inference graph.
"""
import argparse,time
import cv2,onnx
from common import *
def net(path,fusion):
 n=cv2.dnn.readNetFromONNX(str(path));n.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV);n.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU);n.enableFusion(fusion);n.enableWinograd(False);return n
def forward(n,x):
 n.setInput(x);names=list(n.getUnconnectedOutLayersNames());return dict(zip(names,n.forward(names)))
def main():
 p=argparse.ArgumentParser();p.add_argument('--lib',default='build/libp2.so');p.add_argument('--inputs',type=Path,default=ROOT/'data/model_inputs');p.add_argument('--out',required=True);p.add_argument('--variant',type=int,default=3);p.add_argument('--selection',type=Path);p.add_argument('--limit',type=int,default=100);a=p.parse_args()
 cv2.setNumThreads(1);cv2.ocl.setUseOpenCL(False);lib=Lib(ROOT/a.lib);manifest=json.loads((a.inputs/'manifest.json').read_text());start=time.perf_counter();records=[];policy={}
 if a.selection:
  sel=json.loads(a.selection.read_text())
  assert sel['target_source_identity'][0]==sha(lib.path),'Selection belongs to a different candidate binary'
  shapes={c['case_id']:c['shape_id'] for c in representatives()}
  assert len(sel['decisions'])==len(shapes)==35 and {d['case_id'] for d in sel['decisions']}==set(shapes),'Incomplete selection policy'
  for d in sel['decisions']:policy[shapes[d['case_id']]]=min(NAMES.index(n) for n in d['tie_set'])
 for size in [320,640]:
  normal=net(ROOT/f'data/yolov8n-s{size}.onnx',True);diagnostic=net(ROOT/f'data/cases/diagnostic-s{size}.onnx',False)
  layers=[c for c in cases() if c['resolution']==size and c['image_position']==1]
  wb={c['case_id']:load_case(c)[1:3] for c in layers}
  for image in manifest['images'][:a.limit]:
   t=image['tensors'][str(size)];path=a.inputs/t['path'];assert sha(path)==t['sha256'];x=np.load(path,allow_pickle=False)
   actual=forward(normal,x);captured=forward(diagnostic,x)
   for name,y in actual.items():
    e=errors(captured[name],y);assert e['passed'],('diagnostic graph differs',image['position'],size,e)
   for c in layers:
    xx=np.ascontiguousarray(captured[c['input_name']]);yy=captured[c['output_name']];w,b=wb[c['case_id']];v=policy.get(c['shape_id'],a.variant);out=np.empty_like(yy)
    with lib.context(xx,w,b,direct_only=VARIANTS[v]['kind']=='direct') as ctx:ctx.run(xx,out,v)
    ref=oracle(xx,w,b);e=errors(out,yy);f=errors(out.reshape(ref.shape),ref);assert e['passed'] and f['passed'],(size,image['position'],c['layer_id'],e,f)
    records.append({'image':image['position'],'resolution':size,'layer':c['layer_id'],'variant':NAMES[v],'opencv':e,'FP64':f})
   if image['position']%10==0:print('Validated',size,image['position'],'images',flush=True)
 save(ROOT/a.out,{'summary':{'passed':True,'images_per_resolution':a.limit,'cases':len(records),'lib_sha256':sha(lib.path),'elapsed_s':time.perf_counter()-start,'policy':'locked benchmark tie-set policy' if a.selection else 'fixed variant '+NAMES[a.variant],'selection_sha256':sha(a.selection) if a.selection else None,'selected_variants_by_shape':{s:NAMES[v] for s,v in policy.items()},'scope':'isolated pointwise replay from full reference captures; no substituted full-model inference'},'records':records})
 print('Full replay passed',len(records),'layer cases',flush=True)
if __name__=='__main__':main()
