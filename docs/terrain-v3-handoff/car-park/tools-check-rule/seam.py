import pickle,numpy as np,shapely,tile as T
from terrain3 import corridors as C
from terrain3.oracle import Mesh
for k in ('60_62','60_63'):
    d,t=T.records(k); p=shapely.Point(-2132,2680.67); print('##',k)
    for a in d['areas']:
        g=C.polygon(a)
        if g.distance(p)<3 : print('  ',a['id'],a['kind'],a['level'],round(g.area),[round(float(v),1) for v in g.bounds])
    for g,h in C.raised(d):
        if g.distance(p)<25: print('  raised',round(g.area),'dist',round(g.distance(p),1),h(np.array(shapely.get_coordinates(g.representative_point()))))
    for n,q in (('U','u1-gate/runs/U'),('F','p1/runs/F')):
        r=pickle.load(open(T.N/q/f'regions/mesh/{k}.pkl','rb'))['r']; m=Mesh(np.asarray(r.mesh.t,float),list(r.mesh.owner)); ys=(2660,2665,2670,2675,2679,2680.6) if k=='60_62' else (2680.8,2683,2687,2692,2700)
        print('  ',n,'x=-2132',[(y,[(round(float(v),2),str(o)[:24]) for v,o in m.heights(-2132,y)]) for y in ys])
