import csv
from pathlib import Path
rows = list(csv.DictReader(open(Path(__file__).resolve().parents[2]/'measurements/workers.csv')))
for r in sorted(rows,key=lambda r:int(r['id'])):
    if r['onepass_warm_ns'] and r['gpu_warm_ns']:
        print(r['nodes'],r['cached'],r['onepass_warm_ns'],r['gpu_warm_ns'])
