#!/usr/bin/env bash
set -euo pipefail
cd ~/NutShellGPUbackend-main
src=$(cd "$(dirname "$0")" && pwd)
b=$PWD/gpu_lab/build-course
exec 9>gpu_lab/v3.lock
flock -n 9 || { echo 'V3 already running'; exit 1; }
out=$(mktemp -d "$PWD/gpu_lab/v3-XXXXXXXX")
echo "$out" > gpu_lab/latest-v3
echo "$out"
cp "$src"/{EdgeCache.cpp,build.py,cache_smoke.tcl,run.sh} "$out/"
mkdir "$out/work"
cp baseline_student/work/5_grt.odb "$out/work/"
test "$(sha256sum "$out/work/5_grt.odb" | cut -d' ' -f1)" = dc0e15ad7ebcd467c8ec470e2b213be218b28e011c469c8b132352b1ac0a12cd
docker run --rm --name nutshell-drt-v3 --pull never --cpus=2 --memory=9g --gpus all \
-v "$PWD:/work:ro" -v "$out:/result" -v "$b:/build:ro" -v "$b/pdk:/opt/pdk:ro" \
-v "$b/cuda:/cuda:ro" -v /usr/lib/wsl:/usr/lib/wsl:ro -w /build/obj \
--env-file flow/env.config -e FLOW_DIR=/work/flow -e FLOW_THREADS=2 -e DRT_END_ITER= \
-e LD_LIBRARY_PATH=/cuda/nvidia/cuda_nvrtc/lib:/usr/lib/wsl/lib:/build/ortools/lib \
nutshell-drt-runtime:b16bda7 bash -ec '
set -uo pipefail
python3 /result/build.py
cd /build/source/src/drt/test
for m in original single pinned check adaptive; do
  exe=/result/openroad-v3
  if [[ $m == original ]]; then exe=/build/bin/openroad-original; fi
  export DRT_EDGE_MODE=$m CACHE_TEST_OUTPUT=/result/smoke/$m
  log=/result/$m-smoke.log
  "$exe" -exit /result/cache_smoke.tcl >"$log" 2>&1 || { tail -30 "$log"; exit 1; }
  grep -q CACHE_SMOKE_COMPLETE "$log"
  cmp /result/smoke/original/route.def "$CACHE_TEST_OUTPUT/route.def"
  if [[ $m == check ]]; then grep -q "bit check passed" "$log"; fi
  echo "Smoke passed $m"
done
cd /result
echo mode,elapsed_s,peak_kib,violations,def_sha256 >summary.csv
for m in single pinned adaptive cpu gpu off; do
  export BASELINE_DIR=/result/$m WORK_DIR=/result/$m/work DRT_EDGE_MODE=$m
  mkdir -p "$BASELINE_DIR"/{work,logs,rpt,def,guide,gds,netlist,spef,metrics}
  cp work/5_grt.odb "$WORK_DIR/"
  log=$m/route.log
  echo "$(date -Is) start $m"
  /usr/bin/time -o "$m/time.csv" -f "%e,%M" ./openroad-v3 -exit /work/flow/06_detail_route.tcl >"$log" 2>&1 || { tail -30 "$log"; exit 1; }
  grep -q "==== detail route done ====" "$log"
  v=$(sed -n "s/.*Number of violations = \([0-9]*\).*/\1/p" "$log" | tail -1)
  hash=$(sha256sum "$m/def/route.def" | cut -d" " -f1)
  echo "$m,$(cat "$m/time.csv"),$v,$hash" | tee -a summary.csv
  [[ $v == 0 && $hash == 2b16dcc3c470924605ccda7c3c3c9ec1573487413225919f2b8eacef7b2c0ae6 ]]
  if [[ $m == pinned || $m == gpu ]]; then grep -q "CUDA edge masks active" "$log"; fi
  grep -F "[policy]" "$log" || true
done
touch complete
echo ALL_DONE'

