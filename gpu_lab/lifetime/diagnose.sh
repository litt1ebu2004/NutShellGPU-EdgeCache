#!/usr/bin/env bash
# Run from the WSL project root. Never updates the actual OpenROAD build.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
b="$PWD/gpu_lab/build-course"
test -r "$b/obj/compile_commands.json"
if docker ps --format '{{.Names}}' | grep -Eq '^nutshell-drt-'; then
    echo "Wait for the full routing job before profiling." >&2
    exit 1
fi
out=$(mktemp -d "$PWD/gpu_lab/lifetime-XXXXXXXX")
echo "Output $out"
printf '%s\n' "$out" > "$PWD/gpu_lab/latest-lifetime"
mkdir "$out/work" "$out/data"
cp baseline_student/work/5_grt.odb "$out/work/"
cp "$here"/{instrument.py,builders.inc,fusion.inc,query.inc,Lifetime.h} "$out/"
sha256sum baseline_student/work/5_grt.odb flow/06_detail_route.tcl "$b/bin/openroad-cache" > "$out/inputs.sha256"
docker run --rm --pull never --name nutshell-lifetime-probe --cpus=2 --memory=9g --gpus all \
  -v "$PWD:/work:ro" -v "$out:/result" -v "$b:/build:ro" -v "$b/pdk:/opt/pdk:ro" \
  -v "$b/cuda:/cuda:ro" -v /usr/lib/wsl:/usr/lib/wsl:ro -w /build/obj \
  --env-file flow/env.config -e FLOW_DIR=/work/flow -e FLOW_THREADS=2 \
  -e BASELINE_DIR=/result -e WORK_DIR=/result/work -e DRT_EDGE_MODE=cpu \
  -e LD_LIBRARY_PATH=/cuda/nvidia/cuda_nvrtc/lib:/usr/lib/wsl/lib:/build/ortools/lib \
  nutshell-drt-runtime:b16bda7 bash -ec '
python3 /result/instrument.py
cd /work
echo "Starting 190-second diagnostic capture"
rc=0
timeout -k 5 190 /result/probe -exit /work/flow/06_detail_route.tcl >/result/probe.log 2>&1 || rc=$?
if [[ $rc != 124 && $rc != 0 ]]; then tail -24 /result/probe.log; exit "$rc"; fi
grep -q "Start 0th optimization iteration" /result/probe.log
if grep -E "(\[ERROR|terminate called|mismatch|flags differ|unexpected grid)" /result/probe.log; then exit 2; fi
ls /result/data/done-*.csv | wc -l
test -f /result/data/done-0.csv
echo "$rc" >/result/probe-exit.txt' 2>&1 | tee "$out/build.log"
echo "Diagnostic finished at $(date -Is)"

