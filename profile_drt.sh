#!/usr/bin/env bash
# Run from the Ubuntu checkout with the student's checkpoint.
set -euo pipefail
seconds=${PROFILE_SECONDS:-0}
[[ $seconds =~ ^[0-9]+$ ]] || { echo 'PROFILE_SECONDS must be a nonnegative integer.' >&2; exit 2; }
image=efabless/openlane:2024.09.22
odb=baseline_student/work/5_grt.odb
[[ -s "$odb" && -r flow/06_detail_route.tcl ]] || { echo "Run in the project root with $odb" >&2; exit 1; }
[[ -x /usr/bin/gprofng ]] || { echo 'This offline path needs /usr/bin/gprofng in Ubuntu.' >&2; exit 1; }
if [[ ${1:-} == --report ]]; then
  out=$(realpath -e "${2:?pass the profile directory}")
  [[ -d "$out/route.er" ]] || exit 2
  report_only=1
else
  out=$(mktemp -d "$PWD/drt-profile-XXXXXXXX")
  mkdir "$out/work"
  ln -s "/work/$odb" "$out/work/5_grt.odb"
  report_only=0
fi
echo "Profile directory: $out"

docker run -i --pull never --rm --user "$(id -u):$(id -g)" --cpus 2 --memory 9g --memory-swap 9g \
  -v /usr:/usr:ro -v /usr/lib:/lib:ro -v /usr/lib64:/lib64:ro \
  -v "$PWD:/work:ro" -v "$out:/profile" -w /profile \
  --env-file "$PWD/flow/env.config" -e FLOW_DIR=/work/flow -e BASELINE_DIR=/profile \
  -e WORK_DIR=/profile/work -e CORE_UTIL=30 -e HOME=/profile -e "PROFILE_SECONDS=$seconds" -e "REPORT_ONLY=$report_only" \
  "$image" /usr/bin/bash -s <<'CONTAINER'
set -euo pipefail
if (( ! REPORT_ONLY )); then
openroad -version > openroad-version.txt
cmd=(openroad -exit -no_init /work/flow/06_detail_route.tcl)
if (( PROFILE_SECONDS > 0 )); then
  cmd=(/usr/bin/timeout --kill-after=10s "${PROFILE_SECONDS}s" "${cmd[@]}")
fi
rc=0
/usr/bin/gprofng collect app -p 20 -F on -o route.er "${cmd[@]}" 2>&1 | tee route.log || rc=${PIPESTATUS[0]}
if (( rc != 0 )) && ! (( PROFILE_SECONDS > 0 && rc == 124 )); then exit "$rc"; fi
if (( PROFILE_SECONDS == 0 )); then grep -Fq 'detail route done' route.log; fi
fi
# Nix execs .openroad-wrapped. Select the populated experiment for that process.
exp=
while IFS= read -r profile; do
  dir=${profile%/profile}
  if grep -aqF '.openroad-wrapped' "$dir/map.xml"; then exp=$dir; break; fi
done < <(find route.er -name profile -size +0c)
[[ -n "$exp" ]] || { echo 'No OpenROAD samples were recorded.' >&2; exit 1; }
export LC_ALL=C
/usr/bin/gprofng display text -metrics e.totalcpu:i.totalcpu -sort e.totalcpu -functions "$exp" > functions.txt
/usr/bin/gprofng display text -metrics e.totalcpu:i.totalcpu -sort i.totalcpu -functions "$exp" > inclusive.txt
sed -n '1,30p' functions.txt
CONTAINER
