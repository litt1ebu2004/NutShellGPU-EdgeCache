"""Report measured full-route times and final quality; no timing estimates."""
import csv
import hashlib
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])
rows = []
for mode in ("original", "cpu", "gpu"):
    run = root / mode
    values = dict(line.split("=", 1) for line in (run / "time.txt").read_text().splitlines())
    log = (run / "route.log").read_text(errors="replace")
    violations = re.findall(r"Number of violations\s*=\s*(\d+)", log)
    route = run / "def/route.def"
    rows.append(dict(mode=mode, **values,
                     final_violations=violations[-1] if violations else "unknown",
                     def_sha256=hashlib.sha256(route.read_bytes()).hexdigest(),
                     gpu_active="CUDA edge masks active" in log,
                     completed="==== detail route done ====" in log))
baseline = float(rows[0]["elapsed_s"])
for row in rows:
    elapsed = float(row["elapsed_s"])
    row["speedup"] = round(baseline / elapsed, 4)
    row["time_saved_pct"] = round(100 * (1 - elapsed / baseline), 3)
    row["same_def_as_original"] = row["def_sha256"] == rows[0]["def_sha256"]
with (root / "comparison.csv").open("w", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
print((root / "comparison.csv").read_text())
