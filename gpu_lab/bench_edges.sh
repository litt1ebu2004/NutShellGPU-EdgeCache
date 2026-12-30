#!/usr/bin/env bash
# Run in the Ubuntu course checkout. The input is read-only.
set -euo pipefail
lab=$(cd "$(dirname "$0")" && pwd)
def=${1:-baseline_student/def/route.def}
[[ -s "$def" ]] || { echo "Missing $def" >&2; exit 1; }
out=$(mktemp -d "$PWD/edge-bench-XXXXXXXX")
echo "Output: $out"
if command -v g++ >/dev/null && [[ -r "${CUDA_HOME:-/usr/local/cuda}/include/nvrtc.h" ]]; then
  cuda=${CUDA_HOME:-/usr/local/cuda}
  g++ -std=c++17 -O3 -I"$cuda/include" "$lab/bench_edges.cpp" "$lab/DrtEdgeMasks.cpp" \
    -L"$cuda/lib64" -L"$cuda/lib64/stubs" -lnvrtc -lcuda -o "$out/bench"
  export LD_LIBRARY_PATH="$cuda/lib64:${LD_LIBRARY_PATH:-}"
  runner=("$out/bench")
else
  # Ubuntu WSL with the course image and NVIDIA's standalone CUDA wheels.
  tools=${DRT_TOOLS:-/tmp/nutshell-drt-tools}
  if [[ ! -r "$tools/nvidia/cuda_nvrtc/lib/libnvrtc.so.12" || ! -r "$tools/nvidia/cuda_runtime/include/cuda.h" ]]; then
    python3 "$lab/prepare_nvrtc.py" "$tools"
  fi
  docker run --rm --pull never --user "$(id -u):$(id -g)" \
    -v "$lab:/lab:ro" -v "$tools/nvidia:/nvidia:ro" -v /usr/lib/wsl/lib:/cuda:ro \
    -v "$out:/out" -w /out efabless/openlane:2024.09.22 bash -c '
      /nix/store/*-gcc-wrapper-*/bin/g++ -std=c++17 -O3 -Wall -Wextra \
        -I/nvidia/cuda_runtime/include -I/nvidia/cuda_nvrtc/include \
        /lab/bench_edges.cpp /lab/DrtEdgeMasks.cpp -L/cuda -l:libcuda.so.1 \
        -L/nvidia/cuda_nvrtc/lib -l:libnvrtc.so.12 -o bench'
  export LD_LIBRARY_PATH="$tools/nvidia/cuda_nvrtc/lib:/usr/lib/wsl/lib"
  runner=(/lib64/ld-linux-x86-64.so.2 "$out/bench")
fi
for side in 20000 60000 120000 240000; do
  python3 "$lab/route_window.py" "$def" "$out/grid-$side.dat" --side "$side"
  "${runner[@]}" "$out/grid-$side.dat"
done | tee "$out/results.txt"
