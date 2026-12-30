#!/usr/bin/env bash
# Run from the WSL NutShellGPUbackend-main repository, after build-ready.
set -euo pipefail
repo=$(pwd -P)
build="$repo/gpu_lab/build-course"
test -f "$build/build-ready"
test -f baseline_student/work/5_grt.odb
out=$(mktemp -d "$repo/gpu_lab/route-compare-XXXXXXXX")
printf '%s\n' "$out" > "$build/latest-comparison"
sha256sum baseline_student/work/5_grt.odb flow/{06_detail_route.tcl,config.tcl,constraints.sdc,env.config} > "$out/inputs.sha256"
cp "$build/bin/SHA256SUMS" "$out/binaries.sha256"
docker image inspect nutshell-drt-runtime:b16bda7 --format '{{.Id}}' > "$out/image.txt"
uname -a > "$out/host.txt"
lscpu >> "$out/host.txt"
nvidia-smi >> "$out/host.txt" 2>&1 || true
for mode in original cpu gpu; do
  mkdir -p "$out/$mode/work"
  cp baseline_student/work/5_grt.odb "$out/$mode/work/5_grt.odb"
  relative=${out#"$repo"/}
  echo "[$(date -Is)] start $mode"
  if docker run --rm --name "nutshell-drt-$mode" --cpus=2 --memory=9g --gpus all \
    -v "$repo:/work" -v "$build:/build" -v "$build/pdk:/opt/pdk:ro" \
    -v /tmp/nutshell-drt-tools:/cuda:ro -v /usr/lib/wsl:/usr/lib/wsl:ro \
    -w /work --env-file flow/env.config \
    -e FLOW_DIR=/work/flow -e FLOW_THREADS=2 \
    -e BASELINE_DIR="/work/$relative/$mode" -e WORK_DIR="/work/$relative/$mode/work" \
    -e DRT_EDGE_MODE="$mode" -e DRT_END_ITER= \
    -e LD_LIBRARY_PATH=/cuda/nvidia/cuda_nvrtc/lib:/usr/lib/wsl/lib:/build/ortools/lib \
    nutshell-drt-runtime:b16bda7 bash -c '
      binary=/build/bin/openroad-cache
      if [[ "$DRT_EDGE_MODE" == original ]]; then
        binary=/build/bin/openroad-original
        export DRT_EDGE_MODE=off
      fi
      echo "binary=$binary mode=$DRT_EDGE_MODE threads=$FLOW_THREADS"
      "$binary" -version
      /usr/bin/time -f "elapsed_s=%e\nuser_s=%U\nsystem_s=%S\npeak_rss_kb=%M\nexit_code=%x" \
        -o "$BASELINE_DIR/time.txt" "$binary" -exit /work/flow/06_detail_route.tcl
    ' > "$out/$mode/route.log" 2>&1; then
    echo 0 > "$out/$mode/exit-code"
    grep -q '==== detail route done ====' "$out/$mode/route.log"
    sha256sum "$out/$mode/def/route.def" > "$out/$mode/def.sha256"
    echo "[$(date -Is)] completed $mode"
    cat "$out/$mode/time.txt"
  else
    status=$?
    echo "$status" > "$out/$mode/exit-code"
    tail -40 "$out/$mode/route.log"
    exit "$status"
  fi
done
python3 gpu_lab/summarize_routes.py "$out"
touch "$out/complete"
