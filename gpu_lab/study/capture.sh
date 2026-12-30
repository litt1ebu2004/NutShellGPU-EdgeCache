#!/bin/bash
set -euo pipefail
b="$PWD/gpu_lab/build-course"
out="$PWD/gpu_lab/$1"
mkdir -p "$out/work"
cp baseline_student/work/5_grt.odb "$out/work/"
docker run --rm --pull never --cpus=2 --memory=9g --gpus all \
  -v "$PWD:/work:ro" -v "$out:/result" -v "$b:/build:ro" -v "$b/pdk:/opt/pdk:ro" \
  -v "$b/cuda:/cuda:ro" -v /usr/lib/wsl:/usr/lib/wsl:ro -w /build/obj \
  --env-file flow/env.config -e FLOW_DIR=/work/flow -e FLOW_THREADS=2 \
  -e BASELINE_DIR=/result -e WORK_DIR=/result/work -e DRT_EDGE_MODE=cpu \
  -e LD_LIBRARY_PATH=/cuda/nvidia/cuda_nvrtc/lib:/usr/lib/wsl/lib:/build/ortools/lib \
  nutshell-drt-runtime:b16bda7 bash -ec '
python3 /result/capture.py
cd /work
timeout -k 5 95 /result/probe -exit /work/flow/06_detail_route.tcl >/result/probe.log 2>&1 || test $? = 124
ls /result/grid-*.dat | wc -l'

