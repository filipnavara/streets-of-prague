"""Raised surfaces over level-0 pavement: floors at the lower pavement's height, before (run U) and after (run F); and every mapped walk there."""
import pickle,numpy as np,shapely,tile as T
from terrain3 import corridors as C
from terrain3.oracle import Mesh
N=T.N
for k in ('60_62','60_63'):
    d,t=T.records(k); win=shapely.box(*t); rs=C.raised(d); pavs=[(a,C.polygon(a)) for a in d['areas'] if a['level']==0 and a['kind'] in('pavement','cycleway')]
    low=[l['pts'][np.isfinite(l['pts'][:,2])] for l in d['lines'] if l['level']==0]
    M={}
    for n,p in (('U','u1-gate/runs/U'),('F','p1/runs/F')):
        r=pickle.load(open(N/p/'regions/mesh'/f'{k}.pkl','rb'))['r']; M[n]=Mesh(np.asarray(r.mesh.t,float),list(r.mesh.owner))
    for g,h in rs:
        for a,p in pavs:
            q=g.intersection(p).intersection(win)
            if q.area<4: continue
            rim=p.boundary.buffer(.15); z=np.concatenate([v[shapely.intersects_xy(rim,*v[:,:2].T),2] for v in low if len(v)] or [[]]); 
            zl=np.median(z) if len(z) else np.nan
            x0,y0,x1,y1=q.bounds; X,Y=np.meshgrid(np.arange(x0,x1,1.),np.arange(y0,y1,1.)); P=np.c_[X.ravel()+.013,Y.ravel()+.017]; P=P[shapely.contains_xy(q,*P.T)]
            top=h(P); out=[]
            for n in M:
                H=[[v for v,_ in M[n].heights(*c)] for c in P]
                out.append(f"{n}: lowest median {np.median([min(v) if v else np.nan for v in H]):.2f}, top median {np.median([max(v) if v else np.nan for v in H]):.2f}, a floor over 2 m under the raised height on {np.mean([bool(v) and min(v)<tt-2 for v,tt in zip(H,top)]):.0%}")
            print(k,'at',np.round(shapely.get_coordinates(q.representative_point())[0],1),'m2',round(q.area),'raised',round(float(np.nanmedian(top)),2),'pavement edges',np.round(np.percentile(z,[5,50,95]),2) if len(z) else None,'|',' | '.join(out))
    G=shapely.union_all([g for g,_ in rs]); pv=shapely.union_all([p for _,p in pavs])
    for w in d['ways']:
        if w['tags'].get('highway') in C.WALKED and len(w['pts'])>1:
            l=shapely.LineString(w['pts'][:,:2]).intersection(G).intersection(pv).intersection(win)
            if l.length>1.5:
                c=[shapely.get_coordinates(shapely.line_interpolate_point(q,s))[0] for q in shapely.get_parts(l) if q.geom_type=='LineString' for s in np.arange(.3,q.length,2.)]
                print('  walk',w['id'],{a:b for a,b in w['tags'].items() if a in('highway','layer','level','covered','tunnel','indoor')},round(l.length,1),[(np.round(q,1).tolist(),{n:[round(float(v),2) for v,_ in M[n].heights(*q)] for n in M}) for q in c][:7])
