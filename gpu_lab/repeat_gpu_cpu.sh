#!/usr/bin/env bash
set -euo pipefail

cd ~/NutShellGPUbackend-main

repo="$PWD"
build="$repo/gpu_lab/build-course"
cuda="$build/cuda"
out="$repo/gpu_lab/repeat-$(date +%Y%m%d-%H%M%S)"

mkdir -p "$out"
echo "$out" > gpu_lab/latest-gpu-cpu

# 检查 CUDA 运行库
if [[ ! -s "$cuda/nvidia/cuda_nvrtc/lib/libnvrtc.so.12" ]]; then
    echo "正在恢复 CUDA 运行库..."
    python3 gpu_lab/prepare_nvrtc.py "$cuda"
fi

echo "实验目录：$out"

for mode in gpu cpu; do
    echo "========================================"
    echo "[$(date)] 开始运行 $mode"
    echo "========================================"

    mkdir -p "$out/$mode/work"
    cp baseline_student/work/5_grt.odb "$out/$mode/work/"

    if docker run --rm \
      --name "nutshell-repeat-$mode" \
      --cpus=2 --memory=9g --gpus all \
      -v "$repo:/work:ro" \
      -v "$out/$mode:/result" \
      -v "$build:/build:ro" \
      -v "$build/pdk:/opt/pdk:ro" \
      -v "$cuda:/cuda:ro" \
      -v /usr/lib/wsl:/usr/lib/wsl:ro \
      -w /work \
      --env-file flow/env.config \
      -e FLOW_DIR=/work/flow \
      -e FLOW_THREADS=2 \
      -e BASELINE_DIR=/result \
      -e WORK_DIR=/result/work \
      -e DRT_EDGE_MODE="$mode" \
      -e DRT_END_ITER= \
      -e LD_LIBRARY_PATH=/cuda/nvidia/cuda_nvrtc/lib:/usr/lib/wsl/lib:/build/ortools/lib \
      nutshell-drt-runtime:b16bda7 \
      bash -c '
        /usr/bin/time \
          -f "elapsed_s=%e\nuser_s=%U\nsystem_s=%S\npeak_rss_kb=%M\nexit_code=%x" \
          -o /result/time.txt \
          /build/bin/openroad-cache -exit /work/flow/06_detail_route.tcl
      ' > "$out/$mode/route.log" 2>&1
    then
        echo "[$(date)] $mode 运行完成"
        cat "$out/$mode/time.txt"
        grep "Number of violations" "$out/$mode/route.log" | tail -1
        sha256sum "$out/$mode/def/route.def" | tee "$out/$mode/def.sha256"
        if [[ "$mode" == gpu ]]; then
            grep 'CUDA edge masks active' "$out/$mode/route.log" || echo "警告：未检测到 CUDA 启用记录"
        fi
    else
        echo "[$(date)] $mode 运行失败"
        tail -30 "$out/$mode/route.log"
    fi
done

echo "========================================"
echo "两组实验均已结束，请检查各组退出码"
echo "结果目录：$out"
echo "========================================"
