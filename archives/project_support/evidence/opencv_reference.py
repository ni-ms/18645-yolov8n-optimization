import cv2
import numpy as np
def load(path,threads=1,fusion=True):
    assert cv2.__version__=='4.12.0',cv2.__version__
    cv2.setNumThreads(threads);cv2.ocl.setUseOpenCL(False)
    net=cv2.dnn.readNetFromONNX(str(path));net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV);net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
    net.enableFusion(fusion);net.enableWinograd(False)
    return net
def forward(net,x):
    assert x.dtype==np.float32 and x.shape[0]==1 and x.ndim==4
    net.setInput(x);names=list(net.getUnconnectedOutLayersNames());values=net.forward(names)
    return names,[np.asarray(a).copy() for a in values]
def isolated(weights,bias,x,with_silu=False):
    import onnx
    from onnx import helper as h,numpy_helper as nh,TensorProto as T
    co,ci=weights.shape[:2];shape=list(x.shape)
    node=h.make_node('Conv',['x','w','b'],['pre' if with_silu else 'y'],kernel_shape=[1,1],strides=[1,1],pads=[0,0,0,0],dilations=[1,1],group=1)
    nodes=[node]+([h.make_node('Sigmoid',['pre'],['sigmoid']),h.make_node('Mul',['pre','sigmoid'],['y'])] if with_silu else [])
    graph=h.make_graph(nodes,'isolated',[h.make_tensor_value_info('x',T.FLOAT,shape)],[h.make_tensor_value_info('y',T.FLOAT,[1,co,*shape[2:]])],[nh.from_array(weights.astype(np.float32),'w'),nh.from_array(bias.astype(np.float32),'b')])
    model=h.make_model(graph,opset_imports=[h.make_opsetid('',12)]);model.ir_version=8
    net=cv2.dnn.readNetFromONNX(np.frombuffer(model.SerializeToString(),dtype=np.uint8))
    net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
    net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
    net.enableFusion(with_silu);net.enableWinograd(False)
    return net
