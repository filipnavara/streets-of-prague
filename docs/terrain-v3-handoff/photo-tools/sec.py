import pickle,json,numpy as np,shapely
from pathlib import Path
from terrain3.spikes import records as R; from terrain3 import corridors as C; from terrain3.oracle import Mesh; from terrain3.build import restrict
N=Path(__file__).resolve().parents[2]; ix=json.loads(Path('B:/streets-of-prague/public/data/praha_now/index.json').read_text(encoding='utf-8')); box=R.tile_box(60,63,ix)
bb=[int(np.floor(box[0]-90)),int(np.floor(box[1]-90)),int(np.ceil(box[2]+90)),int(np.ceil(box[3]+90))]; d=restrict(R.read_box(bb,chosen=R.picked(bb)),bb); lid=C.Lidar(d['lidar'])
k=pickle.load(open(N/'u1-gate/runs/U/regions/mesh/60_63.pkl','rb')); r=k['r']; print(type(r),[a for a in dir(r) if a[0]!='_'],k['extra'].keys() if hasattr(k['extra'],'keys') else type(k['extra']))
m=Mesh(np.array(r.mesh.t),list(r.mesh.owner)); print({a:type(getattr(r.mesh,a)).__name__ for a in dir(r.mesh) if a[0]!='_'})
def hit(p):
    pt=shapely.Point(p); return [(a['kind'][:5],a.get('level'),a['id'].split('/')[1][-5:]) for a in d['areas'] if C.polygon(a).covers(pt)]
for name,a,b in(('across the wall',(-2219,2733),(-2232,2700)),('further east',(-2203,2724),(-2215,2694))):
    a,b=np.array(a,float),np.array(b,float); L=np.hypot(*(b-a)); print('##',name)
    for s in np.arange(0,L,1.5):
        p=a+(b-a)*s/L; print('%5.1f'%s,p.round(1),'lidar %.2f'%float(np.asarray(lid.at(p[None]))[0]),[(round(float(z[0]),2),str(z[1] if not isinstance(z[1],(int,np.integer)) else r.mesh.owner[int(z[1])])) for z in m.heights(*p)],hit(p))
w=shapely.LineString([(-2240,2722),(-2196,2703)]).buffer(6); print('## lines')
for l in d['lines']:
    g=shapely.LineString(np.asarray(l['pts'])[:,:2])
    if g.intersects(w): z=np.asarray(l['pts'])[:,2] if np.asarray(l['pts']).shape[1]>2 else [0]; print({q:v for q,v in l.items() if q!='pts'},round(g.length,1),'z',np.round(np.min(z),2),np.round(np.max(z),2),'inside',round(g.intersection(w).length,1),np.round(g.coords[0],0),np.round(g.coords[-1],0))
