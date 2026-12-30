#!/bin/bash
set -euo pipefail
cd /result
echo "$(date -u -Is) mode=$DRT_EDGE_MODE threads=$FLOW_THREADS"
if ! /usr/bin/time -o time.csv -f '%e,%M' /build/bin/openroad-cache -exit /work/flow/06_detail_route.tcl >route.log 2>&1; then
  tail -30 route.log
  exit 1
fi
grep -q '==== detail route done ====' route.log
v=$(sed -n 's/.*Number of violations = \([0-9]*\).*/\1/p' route.log | tail -1)
active=no
if grep -q 'CUDA edge masks active' route.log; then active=yes; fi
sha256sum def/route.def > def.sha256
digest=$(cut -d' ' -f1 def.sha256)
cp controls.csv summary.csv
echo "4,auto,$(cat time.csv),$v,$active,$digest" | tee -a summary.csv
if grep -q 'CUDA unavailable' route.log; then echo 'CUDA fallback detected'; exit 2; fi
[[ "$active" == yes && "$v" == 0 && "$digest" == "$(tail -1 controls.csv | cut -d, -f7)" ]]
touch complete
echo "$(date -u -Is) Completed, zero violations, matching DEF."
