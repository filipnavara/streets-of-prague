"""lid.py key x y [r]: around a place: records, raised surfaces with their edge heights, and before/after/LiDAR/photo on a grid."""
import sys,numpy as np,shapely,tile as T
from terrain3 import corridors as C, sources as S
from terrain3.spikes import records as R
k=sys.argv[1]; x,y=map(float,sys.argv[2:4]); r=float(sys.argv[4]) if len(sys.argv)>4 else 12; st=float(sys.argv[5]) if len(sys.argv)>5 else 2
d,t=T.records(k); z=np.load(T.N/f'p1-check-results/out/mv-{k}.npz'); box=z['box']; B=shapely.box(x-r,y-r,x+r,y+r)
L=C.Lidar(d['lidar']); UN=C.unread(d)

print('AREAS'); 
for a in d['areas']:
    g=C.polygon(a)
    if g.intersects(B): print('  ',a['id'],a['kind'],'level',a['level'],'m2',round(g.area,1),'in view',round(g.intersection(B).area,1))
print('LINES')
for l in d['lines']:
    g=shapely.LineString(l['pts'][:,:2]) if len(l['pts'])>1 else None
    if g is not None and g.intersects(B):
        m=shapely.intersects_xy(B.buffer(2),*l['pts'][:,:2].T); print('  ',l['id'],l['kind'],'level',l['level'],' '.join('(%.1f,%.1f,%.2f)'%tuple(p) for p in l['pts'][m])[:260])
print('WAYS')
for w in d['ways']:
    if len(w['pts'])>1 and shapely.LineString(w['pts'][:,:2]).intersects(B): print('  ',w['id'],{a:b for a,b in w['tags'].items() if a in('highway','railway','layer','level','tunnel','covered','bridge','indoor','location','incline','name','footway')})
print('RAISED')
for g,h in C.raised(d):
    if g.intersects(B):
        p=np.array([q for q in shapely.get_coordinates(shapely.segmentize(g.boundary,1.0))]); v=h(p); print('  ',round(g.area,1),'bounds',np.round(g.bounds,1).tolist(),'heights %.2f..%.2f nan %.2f'%(np.nanmin(v),np.nanmax(v),np.isnan(v).mean()))
xs=np.arange(x-r,x+r+.1,st); ys=np.arange(y+r,y-r-.1,-st)
def at(q,X,Y):
    i,j=int((Y-box[1])*4),int((X-box[0])*4); return q[i,j] if 0<=i<q.shape[0] and 0<=j<q.shape[1] else np.nan
gr=shapely.union_all([g for g,_ in C.raised(d)]); ho=shapely.union_all([C.polygon(a) for a in d['areas'] if a['kind']=='building'])
for n in ('a','b','ph','lidar'):
    print({'a':'BEFORE','b':'AFTER','ph':'PHOTO','lidar':'LIDAR'}[n],'(* raised, h in a building); x from %.1f'%xs[0])
    for Y in ys:
        row=[]
        for X in xs:
            v=at(z[n],X,Y) if n!='lidar' else (float(L.at(np.array([[X,Y]]))[0]) if L is not None else np.nan)
            row.append(('%7.2f'%v)+('*' if gr.intersects(shapely.Point(X,Y)) else 'h' if ho.intersects(shapely.Point(X,Y)) else 'u' if UN.intersects(shapely.Point(X,Y)) else ' '))
        print('%8.1f'%Y,' '.join(row))
