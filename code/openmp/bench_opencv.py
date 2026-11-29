#!/usr/bin/env python3
"""OpenCV 4.12 DNN baseline at matched thread counts.

Builds the same single-node ONNX 1x1 Conv as the milestone baseline
(archives/project_support/tools/common.py: make_net; OpenCV backend, CPU
target, fusion and Winograd off) and times setInput+forward with
cv2.setNumThreads(n). Restrict the CPUs with taskset to match the OpenMP run.

Usage: python bench_opencv.py --threads 1,2,4,7,10,20 --repeats 7 --min-ms 50 \
           --label close --out bench_opencv.csv
"""
import argparse, csv, os, time
import numpy as np
import cv2
import onnx
from onnx import helper as h, numpy_helper as nh

SHAPES = [(256, 400, 256), (192, 1600, 64), (512, 400, 256), (80, 400, 80), (384, 100, 256)]
SPATIAL = {400: (20, 20), 1600: (40, 40), 100: (10, 10)}


def make_net(x, w, b):
    inp = h.make_tensor_value_info('x', onnx.TensorProto.FLOAT, list(x.shape))
    out = h.make_tensor_value_info('y', onnx.TensorProto.FLOAT, [1, w.shape[0], *x.shape[2:]])
    init = [nh.from_array(w, 'w'), nh.from_array(b, 'b')]
    node = h.make_node('Conv', ['x', 'w', 'b'], ['y'], name='pointwise', kernel_shape=[1, 1], strides=[1, 1],
                       pads=[0, 0, 0, 0], dilations=[1, 1], group=1)
    model = h.make_model(h.make_graph([node], 'p4', [inp], [out], init),
                         opset_imports=[h.make_opsetid('', 12)], ir_version=8)
    net = cv2.dnn.readNetFromONNX(np.frombuffer(model.SerializeToString(), dtype=np.uint8))
    net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
    net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
    net.enableFusion(False)
    try:
        net.enableWinograd(False)
    except AttributeError:
        pass
    return net


def batch_ns(fn, n):
    t0 = time.perf_counter_ns()
    for _ in range(n):
        fn()
    return (time.perf_counter_ns() - t0) / n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--threads', default='1,2,4,7,10,20')
    ap.add_argument('--repeats', type=int, default=7)
    ap.add_argument('--min-ms', type=float, default=50)
    ap.add_argument('--label', default='default')
    ap.add_argument('--out', default='bench_opencv.csv')
    a = ap.parse_args()
    print('OpenCV', cv2.__version__, 'affinity', sorted(os.sched_getaffinity(0)))
    cv2.ocl.setUseOpenCL(False)
    rng = np.random.default_rng(7)
    new = not os.path.exists(a.out) or os.path.getsize(a.out) == 0
    with open(a.out, 'a', newline='') as f:
        wr = csv.writer(f)
        if new:
            wr.writerow(['impl', 'label', 'config', 'C', 'S', 'O', 'threads', 'actual_threads', 'osplit', 'block', 'items', 'repeat',
                         'ns_per_call', 'gflops', 'flop_per_nominal_core_cycle', 'cpus'])
        for C, S, O in SHAPES:
            H, W = SPATIAL[S]
            x = rng.uniform(-1, 1, (1, C, H, W)).astype(np.float32)
            w = rng.uniform(-1, 1, (O, C, 1, 1)).astype(np.float32)
            b = rng.uniform(-1, 1, (O,)).astype(np.float32)
            ref = (w.reshape(O, C).astype(np.float64) @ x.reshape(C, S).astype(np.float64) + b[:, None])
            flop = 2.0 * C * S * O
            for t in [int(v) for v in a.threads.split(',')]:
                cv2.setNumThreads(t)
                actual = cv2.getNumThreads()
                net = make_net(x, w, b)
                fn = lambda: (net.setInput(x), net.forward())
                for _ in range(10):
                    fn()
                n = 1
                while batch_ns(fn, n) * n < a.min_ms * 1e6:
                    n *= 2
                times = [batch_ns(fn, n) for _ in range(a.repeats)]
                y = net.forward().reshape(O, S)
                err = float(np.max(np.abs(y - ref) / (1e-4 + np.abs(ref))))
                assert err < 1e-2, f'OpenCV output check failed: {err}'
                cpus = ' '.join(map(str, sorted(os.sched_getaffinity(0))))
                for r, ns in enumerate(times):
                    wr.writerow(['opencv', a.label, 'opencv', C, S, O, t, actual, 0, 0, 0, r, f'{ns:.1f}', f'{flop / ns:.3f}',
                                 f'{flop / (ns * 2.4 * t):.4f}', cpus])
                med = sorted(times)[a.repeats // 2]
                print(f'C{C}/S{S}/O{O} threads={t:2d} (cv {actual}) median {med / 1e3:8.1f} us  '
                      f'{flop / med:.1f} GFLOP/s')
            f.flush()


if __name__ == '__main__':
    main()
