import pickle,sys,numpy as np,tile as T
from terrain3.oracle import Mesh
d,t=T.records('60_62')
for w in d['ways']:
    if w['id'].startswith(('OSM/w431095424','OSM/w1358530447')): print(w['id'],w['tags'],np.round(w['pts'][[0,-1],:2],1).tolist(),len(w['pts']))
for n,p in (('U','u1-gate/runs/U'),('F','p1/runs/F')):
    R=[pickle.load(open(T.N/p/f'regions/mesh/{k}.pkl','rb'))['r'] for k in ('60_62','60_63')]
    r=R[0]; print(n,[ (k,v) for k,v in r.ledger.items() if '431095424' in k or '1358530447' in k])
    for q in r.walks:
        for v in ([q] if q.steps else q.parts):
            if '431095424' in v.id or '1358530447' in v.id: print(n,v.id,np.round(v.z,2).tolist()[:40])
    m=[Mesh(np.asarray(x.mesh.t,float),list(x.mesh.owner)) for x in R]; y=2680.67
    print(n,'border over 0.3 m:',[(round(float(x),1),round(a,2),round(b,2)) for x in np.arange(-2313,-2064,.5) for a,b in [[max([v for v,_ in q.heights(x,y+s)] or [np.nan]) for q,s in zip(m,(-.06,.06))]] if abs(a-b)>.3])
