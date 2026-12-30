set -euo pipefail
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
for m in off gpu cpu adaptive pinned single; do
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
echo ALL_DONE

