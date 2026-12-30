#!/usr/bin/env bash
# Usage: bash apply_edges.sh /path/to/OpenROAD
set -euo pipefail
lab=$(cd "$(dirname "$0")" && pwd)
cd "${1:?specify the OpenROAD source directory}"
dest=src/drt/src/dr
files=(DrtEdgeMasks.cpp DrtEdgeMasks.h EdgeCache.cpp)
for variant in course bundled; do
  patch="$lab/$variant.patch"
  if git apply --reverse --check "$patch" 2>/dev/null; then
    for file in "${files[@]}"; do cmp "$lab/$file" "$dest/$file"; done
    echo "$variant patch already installed"
    exit 0
  fi
  if git apply --check "$patch" 2>/dev/null; then
    for file in "${files[@]}"; do
      if [[ -e "$dest/$file" ]]; then cmp "$lab/$file" "$dest/$file"; fi
    done
    for file in "${files[@]}"; do cp -n "$lab/$file" "$dest/$file"; done
    git apply "$patch"
    echo "Installed $variant DRT edge cache. Configure CMake with -DDRT_CUDA_EDGES=ON for GPU."
    exit 0
  fi
done
echo "Incompatible source. Expected course b16bda7 or the supplied snapshot." >&2
exit 1
