import ctypes as ct, hashlib, json
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
VARIANTS=json.loads((ROOT/'configs/variants.json').read_text())
NAMES=[v['name'] for v in VARIANTS]
ATOL=RTOL=1e-4
F32P=ct.POINTER(ct.c_float)
def ptr(x):return x.ctypes.data_as(F32P) if x is not None else None
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,v):Path(p).parent.mkdir(parents=True,exist_ok=True);Path(p).write_text(json.dumps(v,indent=2)+'\n')
def load_case(c):
 p=ROOT/'data/cases'/c['case_id']
 return [np.load(p/(n+'.npy'),allow_pickle=False) for n in ['input','weights','bias','conv_ref']]
def cases():return json.loads((ROOT/'data/cases/cases.json').read_text())
def representatives():
 seen=set();res=[]
 for c in cases():
  if c['image_position']==1 and c['shape_id'] not in seen:seen.add(c['shape_id']);res.append(c)
 return res
class Lib:
 def __init__(self,path):
  self.path=Path(path).resolve();self.lib=ct.CDLL(str(self.path));l=self.lib
  l.p2_create.argtypes=[ct.c_int]*3+[F32P,F32P];l.p2_create.restype=ct.c_void_p
  l.p2_destroy.argtypes=[ct.c_void_p]
  l.p2_create_direct.argtypes=l.p2_create.argtypes;l.p2_create_direct.restype=ct.c_void_p
  l.p2_packed_bytes.argtypes=[ct.c_void_p];l.p2_packed_bytes.restype=ct.c_size_t
  l.p2_layout_calls.argtypes=[ct.c_void_p,ct.c_int];l.p2_layout_calls.restype=ct.c_ulonglong
  l.p2_validate_shape.argtypes=[ct.c_int]*3;l.p2_validate_shape.restype=ct.c_int
  assert l.p2_variant_count()==len(VARIANTS)
  l.p2_run.argtypes=[ct.c_void_p,F32P,F32P,ct.c_int];l.p2_run.restype=ct.c_int
  l.p2_prepare.argtypes=[ct.c_void_p,F32P];l.p2_prepare.restype=ct.c_int
  l.p2_compute.argtypes=[ct.c_void_p,ct.c_int];l.p2_compute.restype=ct.c_int
  l.p2_finish.argtypes=[ct.c_void_p,F32P];l.p2_finish.restype=ct.c_int
 def context(self,x,w,b,direct_only=False):return Context(self,x,w,b,direct_only)
class Context:
 def __init__(self,lib,x,w,b,direct_only=False):
  self.owner=lib;self.l=lib.lib;self.C=x.shape[1];self.S=int(np.prod(x.shape[2:]));self.O=w.shape[0]
  create=self.l.p2_create_direct if direct_only else self.l.p2_create
  self.h=create(self.C,self.S,self.O,ptr(w),ptr(b));assert self.h
 def close(self):
  if self.h:self.l.p2_destroy(self.h);self.h=None
 def __enter__(self):return self
 def __exit__(self,*args):self.close()
 def run(self,x,y,v):
  r=self.l.p2_run(self.h,ptr(x),ptr(y),v)
  if r:raise ValueError('p2_run returned '+str(r))
def errors(actual,reference):
 a=actual.astype(np.float64);r=reference.astype(np.float64);d=np.abs(a-r);tol=ATOL+RTOL*np.abs(r)
 return {'passed':bool(np.isfinite(a).all() and np.all(d<=tol)),'max_abs':float(d.max(initial=0)),'max_scaled_error':float((d/tol).max(initial=0)),'rms':float(np.sqrt(np.mean(d*d))),'elements':int(a.size)}
def oracle(x,w,b):
 # Independent FP64 matrix multiplication of the O x C and C x S matrices.
 return np.einsum('oc,cs->os', w.reshape(w.shape[0],-1).astype('float64'), x.reshape(x.shape[1],-1).astype('float64'), optimize=False) + (b.astype('float64')[:,None] if b is not None else 0)
def make_net(x,w,b):
 import cv2,onnx
 from onnx import helper as h,numpy_helper as nh
 inp=h.make_tensor_value_info('x',onnx.TensorProto.FLOAT,list(x.shape));out=h.make_tensor_value_info('y',onnx.TensorProto.FLOAT,[1,w.shape[0],*x.shape[2:]])
 init=[nh.from_array(w.reshape(w.shape[0],x.shape[1],1,1),'w')];args=['x','w']
 if b is not None:init.append(nh.from_array(b,'b'));args.append('b')
 model=h.make_model(h.make_graph([h.make_node('Conv',args,['y'],name='pointwise',kernel_shape=[1,1],strides=[1,1],pads=[0,0,0,0],dilations=[1,1],group=1)],'p2',[inp],[out],init),opset_imports=[h.make_opsetid('',12)],ir_version=8)
 net=cv2.dnn.readNetFromONNX(np.frombuffer(model.SerializeToString(),dtype=np.uint8))
 net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV);net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU);net.enableFusion(False)
 try:net.enableWinograd(False)
 except AttributeError:pass
 return net
