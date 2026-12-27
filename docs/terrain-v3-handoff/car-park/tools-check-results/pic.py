"""pic.py RUN key x0 y0 x1 y1 lo hi: photo mesh, U, RUN side by side"""
import sys,numpy as np,tile as T
from PIL import Image,ImageDraw,ImageFont
from terrain3 import corridors as C; import shapely
run,k=sys.argv[1:3]; A=list(map(float,sys.argv[3:7])); lo,hi=map(float,sys.argv[7:9])
z=np.load(T.N/f'p1-check-results/out/near-{run}-{k}.npz'); box=z['box']; d,t=T.records(k); i0,i1=int((A[1]-box[1])*4),int((A[3]-box[1])*4); j0,j1=int((A[0]-box[0])*4),int((A[2]-box[0])*4)
K=max(1,int(900/(j1-j0))); W,H=(j1-j0)*K,(i1-i0)*K; f=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',18)
def col(z):
    t=np.clip((z-lo)/(hi-lo),0,1); w=np.stack([np.interp(t,[0,.25,.5,.75,1],c) for c in((40,60,120,240,250),(60,150,200,200,90),(160,170,90,60,50))],-1); band=(np.abs(z*2-np.round(z*2))<.07)[...,None]; w=np.where(band,w*.6,w); return np.where(np.isfinite(z)[...,None],w,60)
im=Image.new('RGB',(3*W+40,H+30),'white'); D=ImageDraw.Draw(im); sq=shapely.box(*A)
for n,(name,q) in enumerate((('photo mesh',z['ph']),('before (HEAD), top floor',z['a']),('after, top floor',z['b']))):
    ox=n*(W+20); im.paste(Image.fromarray(col(q[i0:i1,j0:j1]).astype(np.uint8)[::-1]).resize((W,H),0),(ox,30)); D.text((ox+5,3),f'{name} ({lo:g} blue .. {hi:g} red, dark lines each 0.5 m)',fill='black',font=f)
    P=lambda p:(ox+(p[0]-A[0])*4*K,30+H-(p[1]-A[1])*4*K)
    for a in d['areas']:
        for x in shapely.get_parts(C.polygon(a).boundary.intersection(sq)):
            if x.geom_type=='LineString': D.line([P(p) for p in x.coords],fill=(200,0,200) if a['level']>0 else (255,255,255),width=2 if a['level']>0 else 1)
im.save(T.N/f'p1-check-results/pics/{run}-{k}-{int(A[0])}_{int(A[1])}.png'); print(im.size)
