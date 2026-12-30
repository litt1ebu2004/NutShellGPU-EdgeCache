import csv,statistics
rows=list(csv.DictReader(open('device.csv')))
assert len(rows)==930
with open('medians.csv','w',newline='') as f:
    w=csv.writer(f)
    keys=list(rows[0])[3:]
    w.writerow(['nodes','block']+keys)
    for n,b in sorted({(int(r['nodes']),int(r['block'])) for r in rows}):
        group=[r for r in rows if int(r['nodes'])==n and int(r['block'])==b]
        assert len(group)==31
        w.writerow([n,b]+[statistics.median(float(r[k]) for r in group) for k in keys])
print('Verified 930 trials')
