#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
out=$(mktemp -d)
echo "Temporary results: $out"
python3 input.py > "$out/input"
python3 -c 'import csv
a=sorted((int(r["nodes"]),r["nx"],r["ny"],r["nz"]) for r in csv.DictReader(open("../../measurements/workers.csv")) if r["gpu_warm_ns"])
for i in (0,8,16,24,-1): print(*a[i][1:])' > "$out/shapes"
docker run --rm --pull never --gpus all -v "$PWD/..:/src:ro" -v "$out:/tmp/test" \
-v "$HOME/NutShellGPUbackend-main/gpu_lab/build-course/cuda:/cuda:ro" -v /usr/lib/wsl:/usr/lib/wsl:ro \
-e LD_LIBRARY_PATH=/cuda/nvidia/cuda_nvrtc/lib:/usr/lib/wsl/lib -w /src/v4 \
nutshell-drt-runtime:b16bda7 bash -ec '
g++ -O2 -std=c++17 replay.cpp -o /tmp/test/replay
/tmp/test/replay </tmp/test/input >/tmp/test/replay.csv
g++ -std=c++17 -O3 bench.cpp -I/cuda/nvidia/cuda_runtime/include -I/cuda/nvidia/cuda_nvrtc/include /cuda/nvidia/cuda_nvrtc/lib/libnvrtc.so.12 /usr/lib/wsl/lib/libcuda.so.1 -o /tmp/test/bench
/tmp/test/bench </tmp/test/shapes >/tmp/test/device.csv'
cp "$out"/*.csv .
python3 report.py
