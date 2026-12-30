"""Reproduce lifetime and construction tables from instrumented workers only."""
from pathlib import Path
import csv
from statistics import median,quantiles
import sys

ROOT=Path(__file__).resolve().parent
def records(path):
    with path.open() as f:
        return [{k:int(v) for k,v in row.items()} for row in csv.DictReader(f)]
def ns(data, field, flag, n):
    vals=[r['ns'] for r in data if r[field]==flag]
    assert len(vals)==n and min(vals)>0
    return median(vals)
def quartiles(values):
    a=list(values)
    return [round(v,3) for v in quantiles(a,n=4,method="inclusive")] if len(a)>1 else a

def analyze(root=ROOT, verbose=True):
    d=root/'data'
    starts={int(p.stem.split('-')[1]) for p in d.glob('start-*.csv')}
    done={int(p.stem.split('-')[1]) for p in d.glob('done-*.csv')}
    assert done and done<=starts and len(starts-done)<=2,(len(starts),len(done))
    rows=[]
    for i in sorted(done):
        [r]=records(d/f'done-{i}.csv')
        assert r['id']==i and r['iteration']==0
        assert [r[k] for k in ('iteration','x','y')]==list(map(int,(d/f'start-{i}.csv').read_text().split(',')))
        r['nodes']=r['nx']*r['ny']*r['nz']
        r['Q_per_node']=r['cached']/r['nodes']
        r['B_ns']=r['pack_ns']+r['cpu_ns']
        r['required_ns_per_expansion']=r['B_ns']/r['cached'] if r['cached'] else float('inf')
        if r['cached']>=8192:
            t=records(d/f'trace-{i}.csv')
            assert len(t)==12 and len({a['checksum'] for a in t})==1
            r['direct_ns']=ns(t,'cached',0,6)/8192
            r['mask_ns']=ns(t,'cached',1,6)/8192
            diff=r['delta_ns']=r['direct_ns']-r['mask_ns']
            r['model_cpu_saving_ns']=r['cached']*diff-r['B_ns']
            r['break_even_Q']=r['B_ns']/diff if diff>0 else float('inf')
        if i<32:
            a=records(d/f'init-{i}.csv')
            assert len(a)==8 and sum(r0['fused'] for r0 in a)==4
            r['separate_ns']=ns(a,'fused',0,4)
            r['fused_ns']=ns(a,'fused',1,4)
            b=[x for x in records(d/f'build-{i}.csv') if x['trial']>=0]
            assert len(b)==18
            for j,k in enumerate(['cpu','gpu','onepass']):
                r[k+'_warm_ns']=ns(b,'mode',j,6)
                if 'delta_ns' in r:
                    r[k+'_warm_saving_ns']=r['cached']*r['delta_ns']-r[k+'_warm_ns']
        rows.append(r)
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with (root/'workers.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)
    if verbose:
        print('Started',len(starts),'completed',len(done),'censored IDs',sorted(starts-done))
        print('Total cached and fallback',sum(r['cached'] for r in rows),sum(r['fallback'] for r in rows),
              'zero-use grids',sum(r['cached']==0 for r in rows))
        for k in ('nodes','cached','Q_per_node','B_ns','required_ns_per_expansion','delta_ns',
                  'break_even_Q','model_cpu_saving_ns','separate_ns','fused_ns',
                  'cpu_warm_ns','gpu_warm_ns','onepass_warm_ns'):
            a=[r[k] for r in rows if k in r]
            print(k,len(a),quartiles(a))
        for k in ('model_cpu','cpu_warm','gpu_warm','onepass_warm'):
            a=[r[k+'_saving_ns'] for r in rows if k+'_saving_ns' in r]
            print(k,'above model crossover',sum(x>0 for x in a),'of',len(a))
        for s in [4.5,9,18]:
            print('Sensitivity',s,'ns/expansion:',sum(s*r['cached']>r['B_ns'] for r in rows),'of',len(rows))
        for a,b in [('separate','fused'),('cpu_warm','gpu_warm'),('cpu_warm','onepass_warm'),('gpu_warm','onepass_warm')]:
            ratios=[r[b+'_ns']/r[a+'_ns'] for r in rows if a+'_ns' in r]
            print(b,'vs',a,'wins',sum(v<1 for v in ratios),'of',len(ratios),
                  'paired median reduction (%)',round(100*(1-median(ratios)),3))
        for small in [True,False]:
            z=[r for r in rows if (r['nodes']<334152)==small]
            print('small' if small else 'large',len(z),'grid Q quartiles',quartiles(v['cached'] for v in z),
                  'above 9 ns model',sum(9*v['cached']>v['B_ns'] for v in z))
            if z:
                cost=sum(r['B_ns'] for r in z)
                q=sum(r['cached'] for r in z)
                req=[r['required_ns_per_expansion'] for r in z]
                print('Required ns per expansion (min,max)',min(req),max(req))
                print('Total Q',q,'total CPU construction ms',cost/1e6,
                      'modeled worker ms saved by skipping at 9 ns',(cost-9*q)/1e6)
    return rows

if __name__=='__main__':
    analyze(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT)

