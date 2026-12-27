import pickle,json,numpy as np,shapely
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from terrain3.spikes import records as R; from terrain3 import sources as S,corridors as C; from terrain3_compare import photo as P; from terrain3.oracle import Mesh; from terrain3.build import restrict
N=Path(__file__).resolve().parents[2]; O=N/'look/park'; ix=json.loads(Path('B:/streets-of-prague/public/data/praha_now/index.json').read_text(encoding='utf-8')); box=R.tile_box(60,63,ix); ph=P.photo(box,S.Frame(R.BBOX).crs)[0]
bb=[int(np.floor(box[0]-90)),int(np.floor(box[1]-90)),int(np.ceil(box[2]+90)),int(np.ceil(box[3]+90))]; d=restrict(R.read_box(bb,chosen=R.picked(bb)),bb)
r=pickle.load(open(N/'u1-gate/runs/U/regions/mesh/60_63.pkl','rb'))['r']; m=Mesh(np.array(r.mesh.t),list(r.mesh.owner)); ow=list(r.mesh.owner)
A=(-2265,2690,-2165,2775); st=.5; X,Y=np.meshgrid(np.arange(A[0],A[2],st)+.011,np.arange(A[1],A[3],st)+.013); q=np.c_[X.ravel(),Y.ravel()]
h=[sorted(m.heights(*p)) for p in q]; top=np.array([v[-1][0] if v else np.nan for v in h]).reshape(X.shape); low=np.array([v[0][0] if v else np.nan for v in h]).reshape(X.shape)
i=((Y-box[1])/P.CELL).astype(int); j=((X-box[0])/P.CELL).astype(int); ok=(i>=0)&(j>=0)&(i<ph.shape[0])&(j<ph.shape[1]); pz=np.full(X.shape,np.nan); pz[ok]=ph[i[ok],j[ok]]
lid=C.Lidar(d['lidar']); lz=np.asarray(lid.at(q)).reshape(X.shape)
f=lambda n:ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',n); K=8; W,H=int((A[2]-A[0])*K),int((A[3]-A[1])*K)
def col(z,lo=203,hi=213):
    t=np.clip((z-lo)/(hi-lo),0,1); w=np.stack([np.interp(t,[0,.25,.5,.75,1],c) for c in((40,60,120,240,250),(60,150,200,200,90),(160,170,90,60,50))],-1); band=(np.abs(z*2-np.round(z*2))<.07)[...,None]; w=np.where(band,w*.6,w); return np.where(np.isfinite(z)[...,None],w,60)
im=Image.new('RGB',(2*W+30,2*H+90),'white'); D=ImageDraw.Draw(im)
T=lambda p,k:((p[0]-A[0])*K+(k%2)*(W+30),H-(p[1]-A[1])*K+30+(k//2)*(H+45)); sq=shapely.box(*A)
for k,(n,z) in enumerate((('photo mesh',pz),('V3 patched, top floor',top),('LiDAR',lz),('V3 lowest floor',low))):
    im.paste(Image.fromarray(col(z).astype(np.uint8)[::-1]).resize((W,H),0),(int(T((A[0],A[3]),k)[0]),int(T((A[0],A[3]),k)[1]))); D.text((T((A[0],A[3]),k)[0]+5,T((A[0],A[3]),k)[1]-28),n+' (203 blue .. 213 red, dark lines each 0.5 m)',fill='black',font=f(20))
    for a in d['areas']:
        g=C.polygon(a).intersection(sq)
        for x in shapely.get_parts(g):
            if x.geom_type=='Polygon' : D.line([T(p,k) for p in x.exterior.coords],fill=(200,0,200) if a.get('level',0)>0 else (255,255,255),width=2 if a.get('level',0)>0 else 1)
    for w in d['ways']:
        if w['tags'].get('highway') and len(w['pts'])>1:
            for x in shapely.get_parts(shapely.LineString(w['pts'][:,:2]).intersection(sq)):
                if x.geom_type=='LineString': D.line([T(p,k) for p in x.coords],fill=(0,0,0),width=1)
im.save(O/'park.png')
B={}
for a in d['areas']:
    g=C.polygon(a)
    if g.intersects(sq): print(a['kind'],a.get('level'),a.get('id'),{k:v for k,v in a.items() if k not in('pts','rings','kind','level','id','holes')} if len(str(a))<600 else '',round(g.area),g.centroid.coords[0][0].__round__(),round(g.centroid.coords[0][1]))
np.savez(O/'g.npz',X=X,Y=Y,top=top,low=low,pz=pz,lz=lz)
