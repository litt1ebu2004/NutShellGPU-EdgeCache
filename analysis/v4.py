"""Reconstruct the instrumented block and check the CUDA event sweep (stdlib)."""
from pathlib import Path
from collections import Counter
from statistics import median
from zipfile import ZipFile
import csv
import re

root = Path(__file__).resolve().parents[1]
base = root / "measurements"
data = base / "v4"
gpu = root / "gpu_lab/v4"

def rows(p):
    with p.open(newline="") as f:
        return list(csv.DictReader(f))

def save(name, records):
    with (data / name).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(records[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(records)

summary = rows(data/"summary.csv")
policies = {r["mode"]:r for r in rows(data/"policy.csv")}
history = rows(base/"iterations.csv")[:21]
digest = rows(base/"runs.csv")[0]["def_sha256"]
sha = {s.split()[1]:s.split()[0] for s in (data/"sha256.txt").read_text().splitlines()}
assert len(summary)==7 and len(policies)==7
results, iterations, sensitivity = [], [], []
work = None
with ZipFile(data/"records.zip") as z:
    for r in summary:
        m = r["mode"]
        policy = policies[m]
        assert r["def_sha256"] == sha[m+"/def/route.def"] == digest
        assert z.read(m+"/time.csv").decode().strip()==r["elapsed_s"]+","+r["peak_kib"]
        log = z.read(m+"/route.log").decode()
        assert "==== detail route done ====" in log
        grids = [list(map(float,l.split()[1:])) for l in log.splitlines() if l.startswith("[grid]")]
        assert len(grids)==1733
        counts = Counter((n,q) for n,p,q,a,e,b in grids)
        if work is None:
            work = counts
        assert counts==work
        actions = Counter(int(g[3]) for g in grids)
        assert [actions[i] for i in range(3)] == [int(policy[k]) for k in ("direct","cpu","gpu")]
        assert sum(e for n,p,q,a,e,b in grids)==float(policy["exploration"])
        total = sum(q for n,p,q,a,e,b in grids)
        assert total==float(policy["expansions"])==24461347370
        cost = sum(b for n,p,q,a,e,b in grids)/1e9
        assert abs(cost-float(policy["build_ms"])/1000)<1e-7
        violations, wire, vias = [[int(x) for x in re.findall(expr+r"(\d+)",log)]
            for expr in ("Number of violations = ","Total wire length = ","Total number of vias = ")]
        seconds = [3600*int(h)+60*int(mi)+int(s) for h,mi,s in re.findall(
            r"cpu time = .*?elapsed time = (\d+):(\d+):(\d+)",log)][-22:-1]
        assert len(violations)==len(seconds)==21 and violations[-1]==0
        for i,ref in enumerate(history):
            assert (violations[i],wire[i],vias[i])==tuple(int(ref[k]) for k in ("violations","wire_um","vias"))
            iterations.append(dict(mode=m,iteration=i,elapsed_s=seconds[i],violations=violations[i],wire_um=wire[i],vias=vias[i]))
        for delta in (4.5,9,18):
            wrong=[abs(delta*q-2*n) for n,p,q,a,e,b in grids if (delta*q>2*n)!=bool(a)]
            sensitivity.append(dict(mode=m,ns_saved=delta,build_ns_per_node=2,errors=len(wrong),
                                    estimated_loss_ms=sum(wrong)/1e6))
        results.append(dict(mode=m,wall_s=r["elapsed_s"],initial=seconds[0],early=sum(seconds[1:4]),late=sum(seconds[4:]),
            direct=actions[0],cpu=actions[1],gpu=actions[2],build_s=round(cost,8),
            bypass_Q=int(sum(q for n,p,q,a,e,b in grids if not a)),
            new_builds=sum(n<334152 and a!=0 for n,p,q,a,e,b in grids),
            new_skips=sum(n>=334152 and a==0 for n,p,q,a,e,b in grids),
            gpu_exploration=int(sum(e for n,p,q,a,e,b in grids if a==2)),
            proxy_errors=sum((9*q>2*n)!=(a!=0) for n,p,q,a,e,b in grids)))
assert len(iterations)==147
save("iterations.csv",iterations)
save("routes.csv",results)
save("sensitivity.csv",sensitivity)
by = {r["mode"]:r for r in results}
changes=[]
for a,b in (("size","reuse_cpu"),("adaptive","reuse"),("size","adaptive"),("reuse_cpu","reuse"),("single","pinned"),("off","reuse")):
    x,y = by[a],by[b]
    gap = float(x["wall_s"])-float(y["wall_s"])
    changes.append(dict(reference=a,candidate=b,saved_s=round(gap,2),reduction_pct=round(100*gap/float(x["wall_s"]),4),
                        build_change_ms=round(1000*(y["build_s"]-x["build_s"]),4),
                        bypass_change=y["bypass_Q"]-x["bypass_Q"]))
save("contrasts.csv",changes)
events=rows(gpu/"device.csv")
med=rows(gpu/"medians.csv")
assert len(events)==930 and len(med)==30
for r in med:
    obs=[x for x in events if (x["nodes"],x["block"])==(r["nodes"],r["block"])]
    assert sorted(int(x["trial"]) for x in obs)==list(range(31))
    for k in ("h2d_us","kernel_us","d2h_us","logical_GBs","theoretical_occupancy"):
        assert median(float(x[k]) for x in obs)==float(r[k])
print("PASS: 7 routes, 147 iteration records, 12131 grid records, 930 CUDA event trials")

