import sys, csv
from pathlib import Path
root=Path(sys.argv[1])
with (root/'policy.csv').open('w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['mode','grids','direct','cpu','gpu','exploration','admission_errors_at_2ns_per_node','build_ms','expansions'])
    for path in sorted(root.glob('*/grids.txt')):
        a=[list(map(float,line.split()[1:])) for line in path.read_text().splitlines()]
        assert a
        w.writerow([path.parent.name,len(a),*[sum(r[3]==i for r in a) for i in range(3)],sum(r[4] for r in a),sum((q*9>n*2)!=(m!=0) for n,p,q,m,e,b in a),sum(r[5] for r in a)/1e6,sum(r[2] for r in a)])
print((root/'policy.csv').read_text())
