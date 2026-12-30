set -euo pipefail
cd "$(dirname "$0")"
python3 input.py | docker run -i --rm --pull never -v "$PWD/..:/src:ro" -w /src/v4 nutshell-drt-runtime:b16bda7 bash -ec "g++ -std=c++17 replay.cpp -o /tmp/r && /tmp/r" > replay.tmp
mv replay.tmp replay.csv
tail -1 replay.csv
