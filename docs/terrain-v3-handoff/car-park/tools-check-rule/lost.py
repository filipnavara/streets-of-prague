import pickle,numpy as np,shapely,tile as T
from terrain3 import corridors as C
from terrain3.oracle import Mesh
N=T.N
for k in ('60_62','60_63'):
    d,t=T.records(k); win=shapely.box(*t); rs=C.raised(d); M={}
    for n,p in (('U','u1-gate/runs/U'),('F','p1/runs/F')):
        r=pickle.load(open(N/p/'regions/mesh'/f'{k}.pkl','rb'))['r']; M[n]=Mesh(np.asarray(r.mesh.t,float),list(r.mesh.owner))
    G=shapely.union_all([g for g,_ in rs]).buffer(2)
    print('##',k)
    for a in d['areas']:
        if a['level']==0 and a['kind']=='pavement' and C.polygon(a).intersects(G):
            p=C.polygon(a); 
            if p.intersection(G).area>8: print('  pavement',a['id'],'m2',round(p.area),'under raised',round(p.intersection(G).area),'in a survey building',round(p.intersection(shapely.union_all([C.polygon(b) for b in d['areas'] if b['kind']=='building'])).area),'bounds',np.round(p.bounds).tolist())
    for w in d['ways']:
        if w['tags'].get('highway') in C.WALKED and len(w['pts'])>1:
            l=shapely.LineString(w['pts'][:,:2]).intersection(G).intersection(win); lost=[];n=0
            for q in shapely.get_parts(l):
                if q.geom_type!='LineString': continue
                for s in np.arange(.5,q.length,1.):
                    c=shapely.get_coordinates(shapely.line_interpolate_point(q,s))[0]; n+=1
                    hu=[v for v,_ in M['U'].heights(*c)]; hf=[v for v,_ in M['F'].heights(*c)]
                    if hu and hf and min(hf)-min(hu)>1.5: lost.append((np.round(c,1).tolist(),np.round(sorted(hu),2).tolist(),np.round(sorted(hf),2).tolist()))
            if len(lost)>1: print('  walk',w['id'],{a:b for a,b in w['tags'].items() if a in('highway','layer','level','covered','tunnel','indoor','incline')},f'{len(lost)} m of {n} lost the lower floor',lost[::max(1,len(lost)//3)][:4])
