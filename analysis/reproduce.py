"""Offline analysis of archived observations. No GPU, network or router needed."""
import csv
import re
import shutil
import statistics as st
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "measurements"
if not __debug__:
    raise RuntimeError("Run without -O to keep validation enabled")

def read(p):
    with p.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))

def write(name, rows):
    with (OUT/name).open("w", newline="", encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

def check(lab):
    life=lab/"lifetime"
    v=lab/"v3/results"
    rounds=read(life/"stage_times.csv")
    iters=read(life/"iterations.csv")
    defhash=rounds[0]["def_sha256"]
    odb=(life/"inputs.sha256").read_text().split()[0]
    for m in ["original","single","pinned","check","adaptive"]:
        log=(v/(m+"-smoke.log")).read_text()
        assert "CACHE_SMOKE_COMPLETE" in log
        if m=="check":
            print("Smoke bit checks",log.count("bit check passed"))
            assert "bit check passed" in log
    s=read(v/"summary.csv")
    assert [x["mode"] for x in s]==["single","pinned","adaptive","cpu","gpu","off"]
    reverse=v.parent/'reverse'
    assert (v/'binary.sha256').read_bytes()==(reverse/'binary.sha256').read_bytes()
    extra=read(reverse/'summary.csv')
    assert [x['mode'] for x in extra]==[x['mode'] for x in reversed(s)]
    s+=extra
    phases=[]
    clocks=[]
    progress=[]
    for i,t in enumerate(s,11):
        m=t["mode"]
        control=float(s[5 if i<=16 else 6]['elapsed_s'])
        folder=(v if i<=16 else reverse)/m
        log=(folder/"route.log").read_text()
        assert "==== detail route done ====" in log and "CUDA unavailable" not in log
        assert (folder/"time.csv").read_text().strip()==t["elapsed_s"]+","+t["peak_kib"]
        assert (folder/"hashes.txt").read_text().split()==[defhash,odb]
        assert t["def_sha256"]==defhash and int(t["violations"])==0
        active="CUDA edge masks active" in log
        assert active==(m in ("adaptive","gpu","pinned"))
        parts=re.split(r"\[INFO DRT-0195\] Start \d+\w+ optimization iteration\.",log)[1:]
        assert len(parts)==21
        markers=re.findall(r'Completing (\d+)% with (\d+) violations',log)
        assert len(markers)==210
        if i==11:
            reference=markers
        assert markers==reference
        for n,(pct,viol) in enumerate(markers):
            progress.append(dict(run=i,mode=m,iteration=n//10,percent=pct,violations=viol))
        def seconds(t):
            h,mn,sec=map(int,t.split(':'))
            return h*3600+mn*60+sec
        def timing(p):
            return [(seconds(a),seconds(b)) for a,b in re.findall(r'DRT-0267\] cpu time = ([\d:]+), elapsed time = ([\d:]+)',p)]
        spans=[timing(p)[0] for p in parts]
        cpu,wall=timing(log)[-1]
        phases.append(dict(run=i,mode=m,initial=spans[0][1],repair1_3=sum(x[1] for x in spans[1:4]),
            repair4_20=sum(x[1] for x in spans[4:]),outside_iterations=round(float(t['elapsed_s'])-sum(x[1] for x in spans),2),
            drt_wall=wall,drt_cpu=cpu,cpu_per_wall=round(cpu/wall,4),process_s=t['elapsed_s']))
        for j,p in enumerate(parts):
            clocks.append(dict(run=i,mode=m,iteration=j,cpu_s=spans[j][0],wall_s=spans[j][1]))
            clock=re.search(r"DRT-0267.+elapsed time = (\d+):(\d+):(\d+)",p).groups()
            elapsed=sum(int(k)*unit for k,unit in zip(clock,[3600,60,1]))
            fields=[int(re.findall(label+r" = (\d+)",p)[-1]) for label in
                    ["Number of violations","Total wire length","Total number of vias"]]
            iters.append(dict(run=i,mode=m,iteration=j,elapsed_s=elapsed,
                              violations=fields[0],wire_um=fields[1],vias=fields[2]))
        rounds.append(dict(run=i,mode=m,elapsed_s=t["elapsed_s"],peak_kib=t["peak_kib"],
                           cuda_active=active,final_violations=fields[0],wire_um=fields[1],
                           vias=fields[2],def_sha256=defhash))
        print(m,t["elapsed_s"],"reduction %",round(100*(1-float(t["elapsed_s"])/control),3))
        # Stats is thread_local. A destructor report cannot be treated as a stage total.
        print("Partial thread records",re.findall(r"\[policy\].*",log))
    assert len(rounds)==22 and len(iters)==462
    for j in range(21):
        group=[x for x in iters if int(x['iteration'])==j]
        assert len(group)==22
        for k in ['wire_um','vias','violations']:
            assert len({int(x[k]) for x in group})==1,(k,j)
    for a,b in [(1,3),(4,6),(7,10),(11,16),(17,22)]:
        for i in range(a,b+1):
            r=rounds[i-1]
            r['block_start_run']=a
            r['control_run']=16 if a==11 else a
            ref=float(rounds[r['control_run']-1]['elapsed_s'])
            r['reduction_pct']=round(100*(1-float(r['elapsed_s'])/ref),4)
            sec=[int(x["elapsed_s"]) for x in iters if int(x["run"])==i]
            print(i, r["mode"], "0 / 1-3 / 4-20 (s)",sec[0],sum(sec[1:4]),sum(sec[4:]))
    write('progress.csv',progress)
    write('phases.csv',phases)
    write('clocks.csv',clocks)
    contrasts=[]
    for x,y in zip(phases[:5],reversed(phases[7:])):
        assert x['mode']==y['mode']
        def gap(k):
            return round((float(y[k])-float(phases[6][k]))-(float(x[k])-float(phases[5][k])),2)
        contrasts.append(dict(mode=x['mode'],**{k:gap(k) for k in list(x)[2:] if k!='cpu_per_wall'}))
    write('reversal.csv',contrasts)
    write("runs.csv",rounds)
    write("iterations.csv",iters)
    workers=read(life/"workers.csv")
    write("workers.csv",workers)
    write("grids.csv",read(lab/"study/grid_summary.csv"))
    b=[r for r in workers if r['onepass_warm_ns']]
    assert len(b)==32
    out=[]
    for r in sorted(b,key=lambda r:int(r["nodes"])):
        c=float(r['onepass_warm_ns'])/1e6
        g=float(r['gpu_warm_ns'])/1e6
        out.append(dict(grid=r['id'],nodes=r['nodes'],onepass_ms=c,cuda_ms=g,
                        lower_ms=min(c,g),relative=c/g))
    write("paired.csv",out)
    for z in [out,[r for r in out if int(r['nodes'])>=334152]]:
        cpu,gpu,oracle=[sum(r[k] for r in z) for k in ['onepass_ms','cuda_ms','lower_ms']]
        print("Grids, sum of per-grid medians (ms), onepass / CUDA / hindsight min, reduction %:",
              len(z),cpu,gpu,oracle,100*(1-oracle/cpu))
    print("PASS: 22 routes, 462 iterations, matching metrics and recorded DEF digests.")

def main():
    with tempfile.TemporaryDirectory() as work:
        lab=Path(work)/'gpu_lab'
        with zipfile.ZipFile(OUT/"raw.zip") as z:
            z.extractall(work)
        for key in ["study/analyze.py","lifetime/check_runs.py","lifetime/summarize.py"]:
            p=lab/key
            shutil.copyfile(ROOT/"gpu_lab"/key,p)
            subprocess.run([sys.executable,str(p)],check=True,cwd=p.parent)
        check(lab)

if __name__=="__main__":
    main()

