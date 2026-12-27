"""what.py TREEKEY RUN x,y ...: areas, raised, faces and floors at points of a tile."""
import sys,pickle,tile as T,shapely,numpy as np
from terrain3 import corridors as C
from terrain3.oracle import Mesh
k=sys.argv[1]; d,t=T.records(k); s,l=C.raised(d); pts=[tuple(map(float,q.split(','))) for q in sys.argv[3:]]
w=T.work(d,t,'land')
ms={n:pickle.load(open(T.N/n/T.U[k][0]/'mesh'/f'{k}.pkl','rb'))['r'] for n in ('u1-gate/runs/U',sys.argv[2])}; M={n:Mesh(np.array(r.mesh.t),list(r.mesh.owner)) for n,r in ms.items()}
for q in pts:
    P=shapely.Point(q); print('##',q)
    for a in d['areas']:
        if C.polygon(a).contains(P): print('   area',a['id'],a['kind'],a['level'],round(C.polygon(a).area,1))
    for a in w.data['areas']:
        if '^' in a['id'] and C.polygon(a).contains(P): print('   grounded',a['id'],a['kind'],a['level'])
    print('   raised',[(round(g.area),f(np.array([q])).round(2)) for g,f in s if g.contains(P)],'slab',[(round(g.area),f(np.array([q])).round(2)) for g,f,_ in l if g.contains(P)],'deck',[s_.name for s_,g in w.decks if g.contains(P)],'ground',[s_.name for s_,g in w.ground if g.contains(P)])
    for n,g in enumerate(w.faces.shapes):
        if g.contains(P): print('   face',n,round(g.area),'height',w.faces.height(n,np.array([q])).round(2))
    print('   hide',shapely.contains(w.unseen,P),'lidar',w.lidar.at(np.array([q])).round(2),'region',[(n,round(g.area),w.land.at(n,np.array([q])).round(2).tolist()) for n,g in enumerate(w.regions) if g.contains(P)])
    for n,m in M.items(): print('   ',n,[(round(float(z),2),o if isinstance(o,str) else m.owners[o]) for z,o in m.heights(*q)])
