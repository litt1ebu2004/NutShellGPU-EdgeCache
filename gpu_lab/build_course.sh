#!/usr/bin/env bash
set -euo pipefail
# Run inside the Ubuntu build container; /build holds source and dependencies.
cd /build
while [[ ! -f deps-ready ]]; do sleep 5; done
mkdir -p bin
cmake -S source -B obj -G Ninja \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH=/build/ortools \
  -DCMAKE_CXX_FLAGS=-DFMT_DEPRECATED_OSTREAM \
  -DOPENROAD_VERSION=b16bda7-course -DENABLE_TESTS=OFF \
  -DBUILD_GUI=OFF -DBUILD_PYTHON=OFF -DBUILD_TCLX=OFF -DUSE_SYSTEM_BOOST=ON
cmake --build obj --target openroad -j 4
cp obj/src/openroad bin/openroad-original
sha256sum bin/openroad-original > bin/SHA256SUMS
bash /build/lab/apply_edges.sh /build/source
python3 - <<'PY'
from pathlib import Path
p = Path('/build/source/src/drt/CMakeLists.txt')
s = p.read_text().replace('  find_package(CUDAToolkit REQUIRED)', '  include(NvrtcOnly)')
p.write_text(s)
PY
cmake -S source -B obj -DDRT_CUDA_EDGES=ON \
  -DDRT_CUDA_INCLUDE=/cuda/nvidia/cuda_runtime/include \
  -DDRT_NVRTC_INCLUDE=/cuda/nvidia/cuda_nvrtc/include \
  -DDRT_CUDA_DRIVER=/usr/lib/wsl/lib/libcuda.so.1 \
  -DDRT_NVRTC=/cuda/nvidia/cuda_nvrtc/lib/libnvrtc.so.12
cmake --build obj --target openroad -j 4
cp obj/src/openroad bin/openroad-cache
sha256sum bin/openroad-cache >> bin/SHA256SUMS
touch build-ready
