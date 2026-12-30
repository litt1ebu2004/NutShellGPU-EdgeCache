#!/bin/bash
set -euo pipefail
d="$PWD/gpu_lab/$1"
b="$PWD/gpu_lab/build-course"
cp gpu_lab/DrtEdgeMasks.{h,cpp} "$d/"
docker run --rm --pull never --cpus=2 --memory=9g --gpus all \
 -v "$d:/result" -v "$b/cuda:/cuda:ro" -v /usr/lib/wsl:/usr/lib/wsl:ro -w /result \
 -e LD_LIBRARY_PATH=/cuda/nvidia/cuda_nvrtc/lib:/usr/lib/wsl/lib \
 nutshell-drt-runtime:b16bda7 bash -ec '
g++ -std=c++17 -O3 -pthread replay.cpp -I/cuda/nvidia/cuda_runtime/include -I/cuda/nvidia/cuda_nvrtc/include -L/usr/lib/wsl/lib -l:libcuda.so.1 -L/cuda/nvidia/cuda_nvrtc/lib -l:libnvrtc.so.12 -o replay
n=0
for t in 1 2 2 1 1 2; do
  n=$((n+1))
  echo "trial $n workers $t"
  ./replay "$n" "$t" grid-*.dat
done'
