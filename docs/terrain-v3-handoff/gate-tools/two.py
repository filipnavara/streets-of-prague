import json,pickle,numpy as np,shapely,collections
from pathlib import Path
from terrain3.oracle import Mesh; from terrain3.spikes import records as R; from terrain3 import sources as S; from terrain3_compare import photo as P
N=Path(__file__).resolve().parents[2]; ix=json.loads(Path('B:/streets-of-prague/public/data/praha_now/index.json').read_text(encoding='utf-8')); box=R.tile_box(60,63,ix); ph=P.photo(box,S.Frame(R.BBOX).crs)[0]
def at(p):
    i,j=int((p[1]-box[1])/P.CELL),int((p[0]-box[0])/P.CELL); return float(ph[i,j]) if 0<=i<ph.shape[0] and 0<=j<ph.shape[1] else np.nan
F={'G':N/'s3/runs/G/regions','U':N/'u1-gate/runs/U/regions'}; K={}
for v,f in F.items():
    r=pickle.load(open(f/'mesh/60_63.pkl','rb'))['r']; K[v]=(r,Mesh(np.array(r.mesh.t),list(r.mesh.owner))); rep=json.loads((f/'reports/60_63.json').read_text(encoding='utf-8'))
    for w in('OSM/w1393474699','OSM/w1393474695','OSM/w133626208','OSM/w202220819'):
        q=[p for p in rep['problems'] if p[0]==w]; print('##',v,w,collections.Counter(p[2] for p in q))
        if w.endswith(('695','699')):
            for p in sorted(q,key=lambda p:(p[2],-abs(p[6] or 0)))[::max(len(q)//22,1)]: print('   ',p[2],p[3],p[4],p[5],p[6],p[7][:80],'photo %.1f'%at(p[3:5]))
print('sheets along w1393474695')
for v in F:
    for p in K[v][0].profiles:
        if any('1393474695' in s for s in p.c.sources):
            s=np.arange(0,p.c.line.length,2.); xy=p.c.at(s); print(v,p.c.id[-30:],p.c.status)
            for a,q,z in zip(s,xy,p.running(s)):
                if -2194<q[0]<-2168 and 2706<q[1]<2758: print('  ',q.round(1),'run %.2f'%z,'sheets',sorted((round(float(h),2),K[v][1].owner[t] if hasattr(K[v][1],'owner') and not isinstance(t,str) else str(t)) for h,t in K[v][1].heights(*q)),'photo %.1f'%at(q))
