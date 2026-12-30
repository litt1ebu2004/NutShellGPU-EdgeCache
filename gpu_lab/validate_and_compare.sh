#!/usr/bin/env bash
set -euo pipefail
repo=$(pwd -P)
build="$repo/gpu_lab/build-course"
test -f "$build/build-ready"
smoke=$(mktemp -d "$build/smoke-XXXXXXXX")
for mode in original cpu gpu verify; do
  testout="/build/${smoke##*/}/$mode"
  binary=/build/bin/openroad-cache
  edge_mode=$mode
  if [[ "$mode" == original ]]; then
    binary=/build/bin/openroad-original
    edge_mode=off
  fi
  docker run --rm --gpus all --cpus=2 --memory=9g \
    -v "$build:/build" -v /tmp/nutshell-drt-tools:/cuda:ro \
    -v /usr/lib/wsl:/usr/lib/wsl:ro \
    -e DRT_EDGE_MODE="$edge_mode" -e CACHE_TEST_OUTPUT="$testout" \
    -e LD_LIBRARY_PATH=/cuda/nvidia/cuda_nvrtc/lib:/usr/lib/wsl/lib:/build/ortools/lib \
    -w /build/source/src/drt/test nutshell-drt-runtime:b16bda7 \
    "$binary" -exit /build/cache_smoke.tcl > "$smoke/$mode.log" 2>&1
  grep -q CACHE_SMOKE_COMPLETE "$smoke/$mode.log"
  if [[ "$mode" != original ]]; then
    cmp "$smoke/original/route.def" "$smoke/$mode/route.def"
  fi
  if [[ "$mode" == gpu || "$mode" == verify ]]; then
    grep -q 'CUDA edge masks active' "$smoke/$mode.log"
  fi
  echo "GCD smoke passed: $mode"
done
sha256sum "$smoke"/*/route.def > "$smoke/def.sha256"
echo "Smoke results: $smoke"
bash gpu_lab/compare_routes.sh
if [[ -n "${REPORT_EXPORT_DIR:-}" ]]; then
  result=$(cat "$build/latest-comparison")
  export_dir="$REPORT_EXPORT_DIR/${result##*/}"
  mkdir -p "$export_dir"
  cp "$result"/{comparison.csv,host.txt,inputs.sha256,binaries.sha256,image.txt,complete} "$export_dir/"
  for mode in original cpu gpu; do
    mkdir -p "$export_dir/$mode"
    cp "$result/$mode"/{route.log,time.txt,exit-code,def.sha256} "$export_dir/$mode/"
  done
  cp "$smoke/def.sha256" "$export_dir/smoke-def.sha256"
fi
