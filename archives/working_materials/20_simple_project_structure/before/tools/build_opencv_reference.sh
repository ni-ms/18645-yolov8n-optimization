#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
: "${P2_PYTHON:=$PWD/.venv-target/bin/python}"
: "${CXX:=g++}"
: "${P2_BUILD_JOBS:=2}"
P2_CV_DIR="$PWD/build/opencv-reference"
mkdir -p "$P2_CV_DIR"
"$P2_PYTHON" - <<'PY'
from pathlib import Path
import json,hashlib,tarfile
root=Path('.').resolve();archive=root/'data/opencv-4.12.0.tar.gz'
expected=json.loads((root/'evidence/builds_asset.json').read_text())['metadata']['source_archive_sha256']
assert hashlib.sha256(archive.read_bytes()).hexdigest()==expected
out=root/'build/opencv-reference/source'
out.mkdir(exist_ok=True)
with tarfile.open(archive) as t:
 for f in t.getmembers():
  target=out/f.name
  assert target.resolve().is_relative_to(out.resolve())
  assert f.isfile() or f.isdir(),f.name
  if f.isdir():target.mkdir(parents=True,exist_ok=True)
  else:
   data=t.extractfile(f).read()
   if not target.exists() or target.read_bytes()!=data:
    target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data);target.chmod(f.mode)

PY
P2_SITE=$("$P2_PYTHON" -c 'import sysconfig; print(sysconfig.get_path("platlib"))')
P2_INCLUDE=$("$P2_PYTHON" -c 'import sysconfig; print(sysconfig.get_path("include"))')
P2_NUMPY=$("$P2_PYTHON" -c 'import numpy; print(numpy.get_include())')
P2_INSTALL="$P2_CV_DIR/install"
cmake -S "$P2_CV_DIR/source/opencv-4.12.0" -B "$P2_CV_DIR/cmake" \
 -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER="$CXX" \
 '-DCMAKE_CXX_FLAGS=-g -fno-fast-math -ffp-contract=off' \
 -DCMAKE_INSTALL_PREFIX="$P2_INSTALL" \
 "-DCMAKE_INSTALL_RPATH=$P2_INSTALL/lib;$P2_INSTALL/lib64" \
 -DBUILD_LIST=core,imgproc,dnn,python3 -DBUILD_TESTS=OFF -DBUILD_PERF_TESTS=OFF -DBUILD_EXAMPLES=OFF \
 -DBUILD_opencv_apps=OFF -DWITH_IPP=OFF -DWITH_OPENCL=OFF -DWITH_TBB=OFF -DWITH_OPENMP=OFF \
 -DWITH_ITT=OFF -DCPU_BASELINE=SSE3 -DCPU_DISPATCH=AVX2 \
 -DPYTHON3_EXECUTABLE="$P2_PYTHON" -DPYTHON3_INCLUDE_DIR="$P2_INCLUDE" \
 -DPYTHON3_NUMPY_INCLUDE_DIRS="$P2_NUMPY" -DOPENCV_PYTHON3_INSTALL_PATH="$P2_SITE"
cmake --build "$P2_CV_DIR/cmake" --parallel "$P2_BUILD_JOBS"
cmake --install "$P2_CV_DIR/cmake"
"$P2_PYTHON" - <<'PY'
import cv2,json
from pathlib import Path
assert cv2.__version__=='4.12.0'
lines=Path('/proc/self/maps').read_text().splitlines();dnn={line.split()[-1] for line in lines if 'libopencv_dnn.so' in line}
assert dnn and all('build/opencv-reference/install/' in p for p in dnn),'Python did not load the matching source reference'
Path('build/opencv_reference_status.json').write_text(json.dumps({'source':'unmodified verified OpenCV 4.12.0 archive','dnn_libraries':sorted(dnn),'build_information':cv2.getBuildInformation()},indent=2)+'\n')
PY
