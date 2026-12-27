"""real.py: where the hand cases occur: steps/paths/streets over a brink, raised surfaces over each other, arcades under them, set-back fronts, steep raised surfaces."""
import sys,pickle,json,numpy as np,shapely,tile as T
from terrain3 import corridors as C
from terrain3.build import Work,evidence,plan
from terrain3.spikes import records as R
for k in sys.argv[1].split(','):
    d,t=T.records(k); w=T.work(d,t,'plan'); box=shapely.box(*t); br=w.faces.brinks.intersection(box); rs=w.data['raised']; u=shapely.union_all([g for g,_ in rs]); z=np.load(T.N/f'p1-check-results/out/mv-{k}.npz')
    top=lambda q,p:float(q[min(int((p[1]-z['box'][1])*4),q.shape[0]-1),min(int((p[0]-z['box'][0])*4),q.shape[1]-1)])
    print('##',k,'brink m %.1f'%br.length,flush=True)
    for v in d['ways']:
        if len(v['pts'])<2: continue
        l=shapely.LineString(v['pts'][:,:2]); x=l.intersection(br); t_=v['tags']
        if x.is_empty or not (t_.get('highway') or t_.get('railway')): continue
        for p in shapely.get_coordinates(x)[:2]:
            s=l.project(shapely.Point(p)); a=[l.interpolate(np.clip(s+q,0,l.length)).coords[0] for q in(-6,-4,-2,-.5,.5,2,4,6)]
            ok=[q for q in a if z['box'][0]<=q[0]<z['box'][2] and z['box'][1]<=q[1]<z['box'][3]]
            if len(ok)<8: continue
            print('  over the brink',v['id'],{q:t_[q] for q in t_ if q in('highway','layer','level','tunnel','covered','incline','railway','bridge')},np.round(p,1).tolist(),'before',[round(top(z['a'],q),1) for q in a],'after',[round(top(z['b'],q),1) for q in a],'photo',[round(top(z['ph'],q),1) for q in a])
    for i in range(len(rs)):
        for j in range(i):
            o=rs[i][0].intersection(rs[j][0]).intersection(box)
            if o.area>2:
                p=np.array(shapely.get_coordinates(o.representative_point())); h=[float(f(p)[0]) for f in(rs[i][1],rs[j][1])]
                print('  two raised surfaces over each other %.1f m2 at %s heights %.2f %.2f before %.2f after %.2f photo %.2f'%(o.area,p[0].round(1).tolist(),*h,top(z['a'],p[0]),top(z['b'],p[0]),top(z['ph'],p[0])))
    low=shapely.union_all([C.polygon(a) for a in d['areas'] if a['level']==0 and a['kind'] in('pavement','cycleway')]).intersection(u).intersection(box)
    print('  paving on the ground under a raised surface: %.1f m2'%low.area,[(round(g.area,1),np.round(g.representative_point().coords[0],1).tolist()) for g in sorted(shapely.get_parts(low),key=lambda g:-g.area)[:6] if g.area>4])
    ho=shapely.union_all([C.polygon(a) for a in d['areas'] if a['kind']=='building'])
    f=ho.boundary.intersection(u.buffer(3)).difference(u.buffer(.15)).intersection(box); print('  building front within 3 m of a raised surface, not at its edge: %.1f m; of it open lower ground beside (LiDAR >1 m lower):'%f.length,end=' ')
    L=C.Lidar(d['lidar']); un=C.unread(d); n=0; bad=[]
    for g in shapely.get_parts(shapely.line_merge(f) if f.geom_type=='MultiLineString' else f):
        for s in np.arange(.5,g.length,1.):
            p=np.array(g.interpolate(s).coords[0]); q=np.array(g.interpolate(min(s+.1,g.length)).coords[0])-np.array(g.interpolate(s-.1).coords[0]); m=np.array([-q[1],q[0]])/np.hypot(*q)
            for e in(1,-1):
                o=p+e*m*1.0; inn=shapely.ops.nearest_points(u,shapely.Point(p))[0]
                if un.intersects(shapely.Point(o)) or not (z['box'][0]<=o[0]<z['box'][2] and z['box'][1]<=o[1]<z['box'][3]): continue
                h=[float(f_(np.array([inn.coords[0]]))[0]) for g_,f_ in rs if g_.distance(inn)<.01]; l=float(L.at(o[None])[0])
                if h and np.nanmax(h)-l>1: n+=1; bad.append((o.round(1).tolist(),round(np.nanmax(h),1),round(l,1),round(top(z['a'],o),1),round(top(z['b'],o),1),round(top(z['ph'],o),1)))
    print(n,'m'); 
    for q in bad: 
        if q[4]>q[2]+.5: print('      at',q[0],'roof %.1f lidar %.1f before %.1f after %.1f photo %.1f'%q[1:])
