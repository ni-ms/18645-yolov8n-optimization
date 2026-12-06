#!/usr/bin/env python3
import argparse,copy,json,os,sys,time
from pathlib import Path
ROOT=Path(os.environ.get('LAB_ROOT',Path(__file__).resolve().parents[2]));sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'python'))
import cv2,numpy as np,onnx
from onnx import helper as h,numpy_helper as nh
from yolo_lab.archive import save,digest,freeze_asset,append
from yolo_lab.native import error
from yolo_lab.opencv_reference import load,forward,isolated

def inventory(model,net,size):
    shapes={v.name:[d.dim_value for d in v.type.tensor_type.shape.dim] for v in list(model.graph.input)+list(model.graph.output)+list(model.graph.value_info)}
    weights={v.name:nh.to_array(v).copy() for v in model.graph.initializer}
    names=list(net.getLayerNames());rows=[]
    consumers={}
    for n in model.graph.node:
        for inp in n.input:consumers.setdefault(inp,[]).append(n)
    for i,node in enumerate(model.graph.node):
        if node.op_type!='Conv':continue
        attrs={v.name:h.get_attribute_value(v) for v in node.attribute};w=weights.get(node.input[1]);shape=shapes.get(node.input[0],[])
        eligible=(w is not None and len(shape)==4 and shape[0]==1 and all(d>0 for d in shape) and w.ndim==4 and list(w.shape[2:])==[1,1]
                  and attrs.get('group',1)==1 and attrs.get('strides',[1,1])==[1,1] and attrs.get('dilations',[1,1])==[1,1]
                  and attrs.get('pads',[0,0,0,0])==[0,0,0,0] and attrs.get('auto_pad',b'NOTSET') in (b'NOTSET',b'VALID'))
        matches=[n for n in names if n=='onnx_node!'+node.name or n==node.name]
        successors=consumers.get(node.output[0],[])
        sig=[n for n in successors if n.op_type=='Sigmoid'];mul=[n for n in successors if n.op_type=='Mul']
        silu=bool(sig and mul and sig[0].output[0] in mul[0].input)
        rows.append({'layer_id':node.name,'node_index':i,'opencv_name':matches[0] if len(matches)==1 else None,
          'input_name':node.input[0],'output_name':node.output[0],'input_shape':shape,'weight_shape':list(w.shape) if w is not None else None,
          'attributes':{k:v.decode() if isinstance(v,bytes) else v for k,v in attrs.items()},'eligible':bool(eligible),'activation':'silu' if silu else 'none',
          'bias_present':len(node.input)>2,'batchnorm_folded':True,'resolution':size,'calls_per_inference':1,'layout':'NCHW','dtype':'float32',
          'profile_boundary':'OpenCV getPerfProfile, fusion enabled; includes fused work'})
    return rows,weights

def main():
    p=argparse.ArgumentParser();p.add_argument('--images',type=int,default=10);p.add_argument('--config');a=p.parse_args()
    if a.images!=10:raise ValueError('development capture is fixed at positions 1–10')
    registry=json.loads((ROOT/'data/registry.json').read_text());models=ROOT/registry['models']['path'];inputs=ROOT/registry['inputs']['path']
    manifest=json.loads((inputs/'manifest.json').read_text());work=ROOT/'data/acquisition/cases';work.mkdir(parents=True,exist_ok=True)
    allrows=[];cases=[];checks=[]
    for size in (320,640):
        path=models/('yolov8n-s%d.onnx'%size);model=onnx.shape_inference.infer_shapes(onnx.load(path));net=load(path)
        x=np.load(inputs/manifest['images'][0]['tensors'][str(size)]['path']);forward(net,x)
        _,ticks=net.getPerfProfile();rows,weights=inventory(model,net,size)
        for row in rows:
            row['profile_ns']=float(ticks[net.getLayerId(row['opencv_name'])-1]/cv2.getTickFrequency()*1e9) if row['opencv_name'] else None
        eligible=[r for r in rows if r['eligible']];assert eligible and all(r['opencv_name'] for r in eligible)
        diagnostic=copy.deepcopy(model);existing={v.name for v in diagnostic.graph.output}
        val={v.name:v for v in list(model.graph.value_info)+list(model.graph.input)+list(model.graph.output)}
        capture_names=sorted({r[k] for r in eligible for k in ('input_name','output_name')})
        for name in capture_names:
            if name not in existing:diagnostic.graph.output.append(copy.deepcopy(val[name]))
        diagpath=work/('diagnostic-s%d.onnx'%size);onnx.save(diagnostic,diagpath);diag=load(diagpath,fusion=False)
        for image in manifest['images'][:10]:
            x=np.load(inputs/image['tensors'][str(size)]['path']);names,original=forward(net,x);dn,dv=forward(diag,x);mapping=dict(zip(dn,dv))
            for name,ref in zip(names,original):
                e=error(mapping[name],ref);checks.append({'kind':'diagnostic_final','image':image['position'],'resolution':size,**e});assert e['passed'],checks[-1]
            for row in eligible:
                node=model.graph.node[row['node_index']];w=np.array(weights[node.input[1]],dtype=np.float32);b=np.array(weights[node.input[2]],dtype=np.float32) if len(node.input)>2 else np.zeros(w.shape[0],np.float32)
                xx=np.ascontiguousarray(mapping[row['input_name']]);yy=np.ascontiguousarray(mapping[row['output_name']]);isol=isolated(w,b,xx);_,out=forward(isol,xx)
                e=error(out[0],yy);assert e['passed'],(row,e)
                cid='s%d-i%03d-n%03d'%(size,image['position'],row['node_index']);folder=work/cid;folder.mkdir(exist_ok=True)
                for name,value in [('input',xx),('weights',w),('bias',b),('conv_ref',yy)]:np.save(folder/(name+'.npy'),value,allow_pickle=False)
                case={**row,'case_id':cid,'image_id':image['image_id'],'image_position':image['position'],'shape_id':'x'.join(map(str,[*xx.shape,w.shape[0]])),
                      'input_strides_bytes':list(xx.strides),'input_contiguous':bool(xx.flags.c_contiguous),
                      'semantic_boundary':'Conv+bias before activation','tensors':{n:{'sha256':digest(folder/(n+'.npy')),'dtype':'float32','shape':list(v.shape),'byte_order':'little'} for n,v in [('input',xx),('weights',w),('bias',b),('conv_ref',yy)]},'isolated_replay':e}
                save(folder/'case.json',case);cases.append(case)
            print('Captured',size,image['position'],len(eligible),'layers',flush=True)
        allrows.extend(rows)
    save(work/'inventory.json',allrows);save(work/'cases.json',cases);save(work/'capture_checks.json',checks)
    # Ranking/representatives are frozen before any candidate timing.
    selected=sorted([r for r in allrows if r['eligible'] and r['resolution']==640],key=lambda r:-(r['profile_ns'] or 0))
    save(work/'selection.json',{'first_layer':selected[0]['opencv_name'],'ranked_layers':[r['opencv_name'] for r in selected],
      'timing_representatives':'first development image, every distinct eligible shape at each resolution','correctness':'every eligible layer, development positions 1–10'})
    registry['cases']=freeze_asset(ROOT,'cases',work,{'models':registry['models']['asset_id'],'inputs':registry['inputs']['asset_id'],'fusion':False,'development_images':10})
    save(ROOT/'data/registry.json',registry)
    if os.getenv('LAB_RUN_DIR'):save(Path(os.environ['LAB_RUN_DIR'])/'provenance/generated_data_refs.json',{'cases':registry['cases']})
if __name__=='__main__':main()
