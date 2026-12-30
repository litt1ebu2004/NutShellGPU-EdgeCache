#!/usr/bin/env bash
# Run from ~/NutShellGPUbackend-main. No rebuild or changes to the routing tree.
set -euo pipefail
repo=$(pwd -P)
build="$repo/gpu_lab/build-course"
image=nutshell-drt-runtime:b16bda7
cuda="$build/cuda"
if [[ $# == 0 ]]; then set -- off cpu gpu; fi
for mode in "$@"; do
  case "$mode" in off|cpu|gpu|verify) ;; *) echo "Expected off, cpu, gpu or verify" >&2; exit 2;; esac
done
test -s "$cuda/nvidia/cuda_nvrtc/lib/libnvrtc.so.12" || { echo "Missing NVRTC in $cuda"; exit 1; }
test -s "$build/bin/openroad-cache"
docker image inspect "$image" --format '{{.Id}}'
sha256sum -c gpu_lab/route-compare-f0F8s17H/inputs.sha256
(cd "$build" && sha256sum -c bin/SHA256SUMS)
out=$(mktemp -d "$repo/gpu_lab/cache-check-XXXXXXXX")
echo "Output: $out"
printf 'run,mode,elapsed_s,peak_kib,violations,cuda_active,def_sha256\n' > "$out/summary.csv"
n=0
for mode in "$@"; do
  n=$((n+1))
  dir="$out/$n-$mode"
  mkdir -p "$dir/work"
  cp baseline_student/work/5_grt.odb "$dir/work/"
  echo "[$(date -Is)] $mode"
  docker run --rm --pull never --name nutshell-cache-validation \
    --cpus=2 --memory=9g --gpus all \
    -v "$repo:/work:ro" -v "$dir:/result" -v "$build:/build:ro" \
    -v "$build/pdk:/opt/pdk:ro" -v "$cuda:/cuda:ro" -v /usr/lib/wsl:/usr/lib/wsl:ro \
    -w /work --env-file flow/env.config -e FLOW_DIR=/work/flow -e FLOW_THREADS=2 \
    -e BASELINE_DIR=/result -e WORK_DIR=/result/work -e DRT_END_ITER= \
    -e DRT_EDGE_MODE="$mode" \
    -e LD_LIBRARY_PATH=/cuda/nvidia/cuda_nvrtc/lib:/usr/lib/wsl/lib:/build/ortools/lib \
    "$image" /usr/bin/time -o /result/time.csv -f '%e,%M' \
    /build/bin/openroad-cache -exit /work/flow/06_detail_route.tcl \
    > "$dir/route.log" 2>&1 || { tail -30 "$dir/route.log"; exit 1; }
  grep -q '==== detail route done ====' "$dir/route.log"
  v=$(sed -n 's/.*Number of violations = \([0-9]*\).*/\1/p' "$dir/route.log" | tail -1)
  active=no
  if grep -q 'CUDA edge masks active' "$dir/route.log"; then active=yes; fi
  digest=$(sha256sum "$dir/def/route.def" | cut -d' ' -f1)
  echo "$n,$mode,$(cat "$dir/time.csv"),$v,$active,$digest" | tee -a "$out/summary.csv"
  [[ "$v" == 0 && "$digest" == 2b16dcc3c470924605ccda7c3c3c9ec1573487413225919f2b8eacef7b2c0ae6 ]] || { echo "Route differs from baseline"; exit 1; }
  case "$mode" in gpu|verify) test "$active" = yes;; *) test "$active" = no;; esac
done
echo "Completed. Exclude verify rows from timing comparisons."
