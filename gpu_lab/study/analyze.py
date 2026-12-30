from pathlib import Path
import csv,statistics as st,collections
med=st.median
base=Path(__file__).resolve().parent
d=base/'data'
samples=collections.defaultdict(list)
for f in sorted(d.glob('trial-*.csv')):
    _,r,t=f.stem.split('-')
    for row in csv.DictReader(f.open()):
        samples[row['grid'],int(r),int(t),row['method']].append(float(row['us']))
rows=[]
for line in (d/'sizes.txt').read_text().splitlines():
    g,size=line.split()
    idx=g[5:-4]
    v={'grid':idx,'nodes':int(size)-12}
    for n,rr in [(1,[1,4,5]),(2,[2,3,6])]:
        for m in ['cpu','gpu','copy','resident']:
            vals=[]
            for r in rr:
                for t in range(n):
                    a=samples[g,r,t,m]
                    assert len(a)==9
                    vals.append(med(a))
            v[m+str(n)]=med(vals)
        v['ratio'+str(n)]=v['cpu'+str(n)]/v['gpu'+str(n)]
    if not idx.startswith('window'):
        v['pack']=float((d/('pack-'+idx)).read_text())/1000
        v['packed_ratio']=(v['cpu1']+v['pack'])/(v['gpu1']+v['pack'])
        f=d/('trace-'+idx)
        if f.exists():
            lines=[l.split() for l in f.read_text().splitlines()]
            assert len(lines)==12 and len(set(l[2] for l in lines))==1
            for k,m in enumerate(['direct','mask']):
                v[m]=med([int(ns) for flag,ns,h in lines if int(flag)==k])/8192
            v['lookup']=v['direct']/v['mask']
            for m in ['cpu','gpu']:
                delta=v['direct']-v['mask']
                v['cross_'+m]=(v[m+'1']+v['pack'])*1000/delta if delta>0 else float('inf')
    rows.append(v)
with (base/'grid_summary.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(max(rows,key=len)))
    w.writeheader()
    w.writerows(sorted(rows,key=lambda v:v['nodes']))
live=[v for v in rows if 'pack' in v]
for label,group in [('all',live),('small',[v for v in live if v['nodes']<334152]),('large',[v for v in live if v['nodes']>=334152])]:
    print(label,len(group))
    if not group: continue
    for k in ['nodes','cpu1','gpu1','copy1','resident1','ratio1','cpu2','gpu2','copy2','resident2','ratio2','pack','packed_ratio','direct','mask','lookup','cross_cpu','cross_gpu']:
        a=[v[k] for v in group if k in v]
        if a: print(k,round(med(a),3), '(win count '+str(sum(x>1 for x in a))+')' if k in ('ratio1','ratio2','lookup') else '')
    print('copy/gpu',*[round(med(v['copy'+n]/v['gpu'+n] for v in group),3) for n in '12'])
for v in sorted(rows,key=lambda v:v['nodes']):
    print(v['grid'],v['nodes'],*[round(v[k],2) for k in ('ratio1','ratio2')])
print("packing included, two callers",med((v['pack']+v['cpu2'])/(v['pack']+v['gpu2']) for v in live))
batch=list(csv.DictReader((d/'batch.csv').open()))
series={m:[float(x['ms']) for x in sorted(batch,key=lambda x:int(x['round'])) if x['mode']==m] for m in ['cpu','gpu','auto']}
for m,l in series.items():
    assert len(l)==30
    print(m,'quartiles ms',st.quantiles(l,n=4,method='inclusive'),
          'auto wins',sum(x<y for x,y in zip(series['auto'],l)),
          'auto saving %',100*(1-med(series['auto'])/med(l)))

