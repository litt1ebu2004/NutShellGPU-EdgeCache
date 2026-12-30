"""Check the archived stage logs. Never launches OpenROAD."""
from pathlib import Path
import csv
import re
import sys

root = Path(__file__).resolve().parent
d = root/'runs'
modes = ['original','cpu','gpu','original','gpu','cpu','off','cpu','gpu','auto']
def seconds(h,m,s):
    return int(h)*3600+int(m)*60+int(s)

def csvout(path, records):
    with path.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)

def analyze(partial=False):
    runs=[]
    times=[]
    n=9 if partial else 10
    if not partial:
        digests=(d/'hashes.txt').read_text().strip().splitlines()
        assert len(digests)==n and len(set(digests))==1
        assert digests[0]==(root/'auto/def.sha256').read_text().split()[0]
        results=list(csv.DictReader((root/'auto/summary.csv').open()))
        assert [v["mode"] for v in results]==modes[6:]
    for i,mode in enumerate(modes[:n],1):
        log=(d/f'{i}.log').read_text()
        time=(d/f'{i}.txt').read_text().strip()
        if i<=6:
            sec=float(re.search(r'elapsed_s=([\d.]+)',time)[1])
            rss=int(re.search(r'peak_(?:rss_)?kb=(\d+)',time)[1])
            assert re.search(r'exit(?:_code)?=0',time)
        else:
            sec,rss=time.split(',')
            sec,rss=float(sec),int(rss)
            if not partial:
                v=results[i-7]
                assert sec==float(v['elapsed_s']) and rss==int(v['peak_kib'])
                assert v['def_sha256']==digests[i-1]
        assert '==== detail route done ====' in log
        assert 'CUDA unavailable' not in log
        cuda='CUDA edge masks active' in log
        assert cuda==(mode in ('gpu','auto'))
        parts=re.split(r'\[INFO DRT-0195\] Start \d+\w+ optimization iteration\.',log)
        assert len(parts)==22
        for j,part in enumerate(parts[1:]):
            violations=int(re.search(r'Number of violations = (\d+)',part)[1])
            wall=seconds(*re.search(r'DRT-0267.+elapsed time = (\d+):(\d+):(\d+)',part).groups())
            length=int(re.findall(r'Total wire length = (\d+)',part)[-1])
            vias=int(re.findall(r'Total number of vias = (\d+)',part)[-1])
            times.append(dict(run=i,mode=mode,iteration=j,elapsed_s=wall,
                              violations=violations,wire_um=length,vias=vias))
        assert (violations,length,vias)==(0,1416912,254213)
        runs.append(dict(run=i,mode=mode,elapsed_s=sec,peak_kib=rss,cuda_active=cuda,
                         final_violations=violations,wire_um=length,vias=vias,
                         def_sha256='' if partial else digests[i-1]))
    agree=[]
    for key in ('violations','wire_um','vias'):
        match=sum(len(set(row[key] for row in times if row['iteration']==j))==1 for j in range(21))
        print(f'{key} matches across all {n} runs in {match}/21 iterations')
        agree.append(match)
    assert agree[0]==21
    if not partial:
        csvout(root/'stage_times.csv',runs)
        csvout(root/'iterations.csv',times)
        print('Auto time',runs[-1]['elapsed_s'],'s')
        for r in runs[6:9]:
            t=r['elapsed_s']
            a=runs[-1]['elapsed_s']
            print('Auto vs',r['mode'],'difference s',round(a-t,2),'reduction %',round(100*(1-a/t),3))
    return runs,times

if __name__=='__main__':
    analyze('--first-nine' in sys.argv)

