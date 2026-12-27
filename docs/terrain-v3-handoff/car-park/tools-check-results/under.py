"""Paving the survey has on the ground (level 0) under a raised surface: where one can stand at least 2 m under the top floor, before and after. And what the photo mesh has under the deck there."""
import pickle,json,numpy as np,shapely,tile as T
from terrain3 import corridors as C, sources as S
from terrain3.oracle import Mesh
from terrain3.spikes import records as R
from terrain3_compare import photo as P
IX=json.load(open('B:/streets-of-prague/public/data/praha_now/index.json',encoding='utf-8')); CRS=S.Frame(R.BBOX).crs
for k in ('60_62','60_63'):
    i,j=map(int,k.split('_')); b=R.tile_box(i,j,IX); d,t=T.records(k); u=shapely.union_all([g for g,_ in C.raised(d)]); tri,_=P.mesh(b,CRS)
    ms=[Mesh(np.array((r:=pickle.load(open(T.N/n/'regions/mesh'/f'{k}.pkl','rb'))['r']).mesh.t),list(r.mesh.owner)) for n in('u1-gate/runs/U','p1-check-results/runs/F')]
    walks=shapely.union_all([shapely.LineString(w['pts'][:,:2]).buffer(2) for w in d['ways'] if len(w['pts'])>1 and w['tags'].get('highway') in C.WALKED])
    for a in d['areas']:
        if a['level']!=0 or a['kind'] not in C.UNDER_DECK: continue
        g=C.polygon(a).intersection(u).intersection(shapely.box(*b))
        if g.area<4: continue
        x0,y0,x1,y1=g.bounds; X,Y=np.meshgrid(np.arange(x0,x1,.5)+.01,np.arange(y0,y1,.5)+.02); xy=np.c_[X.ravel(),Y.ravel()]; xy=xy[shapely.contains_xy(g,*xy.T)]
        o=[]
        for m in ms:
            h=[[v[0] for v in q] for q in m.heights_many(xy)]; o.append(np.array([len(q)>1 and any(q[0]-v>2 for v in q[1:]) for q in h])); 
        near=shapely.contains_xy(walks,*xy.T)
        # photo mesh: any near-level face more than 2 m under the top at the point
        e1,e2=tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]; nn=np.cross(e1,e2); up=np.abs(nn[:,2])/np.maximum(np.linalg.norm(nn,axis=1),1e-9)>.7
        c=tri[up]; sel=(c[:,:,0].max(1)>x0)&(c[:,:,0].min(1)<x1)&(c[:,:,1].max(1)>y0)&(c[:,:,1].min(1)<y1); c=c[sel]
        low=np.zeros(len(xy),bool); zz=[]
        for q,p in enumerate(xy):
            m_=(c[:,:,0].min(1)<=p[0])&(c[:,:,0].max(1)>=p[0])&(c[:,:,1].min(1)<=p[1])&(c[:,:,1].max(1)>=p[1]); hs=[]
            for tr in c[m_]:
                M=np.c_[tr[1,:2]-tr[0,:2],tr[2,:2]-tr[0,:2]]
                if abs(np.linalg.det(M))<1e-9: continue
                s_,t_=np.linalg.solve(M,p-tr[0,:2])
                if s_>=0 and t_>=0 and s_+t_<=1: hs.append(tr[0,2]+s_*(tr[1,2]-tr[0,2])+t_*(tr[2,2]-tr[0,2]))
            if hs and max(hs)-min(hs)>2: low[q]=True; zz.append(min(hs))
        print(k,a['id'],a['kind'],'at',np.round(g.representative_point().coords[0],1).tolist(),'m2 %.0f | floor under it: before %.0f after %.0f m2 | lost %.0f, of which over 2 m from any mapped path %.0f | photo mesh has a floor under the top on %.0f m2 (median %.2f)'%(g.area,o[0].sum()/4,o[1].sum()/4,(o[0]&~o[1]).sum()/4,(o[0]&~o[1]&~near).sum()/4,low.sum()/4,np.median(zz) if zz else np.nan),flush=True)
        if 'bounds' and g.area>50: print('     lost and seen by the photo mesh as open %.1f m2'%((o[0]&~o[1]&low).sum()/4),'e.g.',xy[o[0]&~o[1]&low][:6].round(1).tolist())
