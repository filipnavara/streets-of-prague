"""real.py keys: what the raised surfaces of real tiles rest on (records only, no solve)."""
import sys,json,numpy as np,shapely,tile as T
from concurrent.futures import ProcessPoolExecutor
from terrain3 import corridors as C
from terrain3.spikes import records as R
def one(k):
    d,t=T.records(k); rs=C.raised(d); out={"k":k,"n":len(rs)}
    if not rs: return out
    win=shapely.box(*t); L=[]
    pav=shapely.union_all([C.polygon(a) for a in d['areas'] if a['level']==0 and a['kind'] in('pavement','cycleway')])
    walks=[w for w in d['ways'] if len(w['pts'])>1 and w['tags'].get('highway') in C.WALKED and not C.roofed(w['tags']) and C.layer(w['tags'])<1 and not C.below(w['tags']) and w['tags'].get('level','0')=='0']
    tops=[a for a in d['areas'] if a['level']>0 and a['kind'] not in('building','rail','bridge')]
    lines=[(l['level'],l['kind'],l['id'],l['pts'][np.isfinite(l['pts'][:,2])]) for l in d['lines'] if l['level']>0 and l['kind'] in C.EDGES]
    for i,(g,h) in enumerate(rs):
        if not g.intersects(win): continue
        q=g.intersection(pav); 
        a=max((a for a in tops),key=lambda a:C.polygon(a).intersection(g).area)
        r=dict(id=a['id'],level=a['level'],kind=a['kind'],area=round(g.area),at=np.round(shapely.get_coordinates(g.representative_point())[0],1).tolist(),over_pav=round(q.area),)
        ws=[(w['id'],round(shapely.LineString(w['pts'][:,:2]).intersection(q).length,1)) for w in walks]
        r['walks on pav under']=[w for w in ws if w[1]>2]
        rim=C.polygon(a).boundary.buffer(.1); pts=[]
        for lv,kd,id_,p in lines:
            if len(p)<2 or not shapely.LineString(p[:,:2]).intersects(rim): continue
            at=np.r_[0,np.cumsum(np.hypot(*np.diff(p[:,:2],axis=0).T))]; s=np.unique(np.r_[at,np.arange(0,at[-1],1.)]); v=np.column_stack([np.interp(s,at,p[:,c]) for c in range(3)])
            v=v[shapely.intersects_xy(rim,*v[:,:2].T)]; pts+=[(*x,lv,kd) for x in v]
        if pts:
            P=np.array([p[:3] for p in pts]); lv=np.array([p[3] for p in pts])==a['level']
            r['own']=int(lv.sum()); r['others']=int((~lv).sum())
            use=P[lv] if lv.any() else P
            r['z']=[round(float(x),2) for x in np.percentile(use[:,2],[0,25,50,75,100])]
            from scipy.spatial import cKDTree
            pr=cKDTree(use[:,:2]).query_pairs(.6,output_type='ndarray')
            r['clash>1m']=int((np.abs(use[pr[:,0],2]-use[pr[:,1],2])>1).sum()) if len(pr) else 0
            r['kinds']=sorted({p[4] for p in pts})
        ov=[(j,round(g.intersection(o).area)) for j,(o,_) in enumerate(rs) if j!=i and g.intersection(o).area>1]
        r['overlaps']=[]
        for j,ar in ov:
            c=shapely.get_coordinates(g.intersection(rs[j][0]).representative_point()); r['overlaps'].append((j,ar,round(float(h(c)[0]-rs[j][1](c)[0]),2)))
        r['i']=i; L.append(r)
    out['s']=L; return out
if __name__=="__main__":
    ks=sorted(T.TUNING) if sys.argv[1]=='all' else sys.argv[1].split(',')
    res=[]
    with ProcessPoolExecutor(5) as ex:
        for o in ex.map(one,ks):
            res.append(o)
            if o.get('s'):
                print('##',o['k'],o['n'],flush=True)
                for r in o['s']: print('  ',json.dumps(r,ensure_ascii=False),flush=True)
    json.dump(res,open(T.N/'p1-check-rule/out/real.json','w'))
