"""Offline paint reconstruction. Run from the game checkout with the pipeline interpreter."""
import csv, json, math, hashlib, collections
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage as nd
from shapely import contains_xy
from shapely.geometry import LineString,Polygon,Point,box
from shapely.ops import transform,unary_union,substring
from shapely.affinity import rotate,translate,scale
from pyproj import Transformer

HERE=Path(__file__).parent
ROOT=HERE.parents[1]/'.cache/marking-replay'
MAP=HERE.parents[2]/'public/data/praha_now/tiles'
LOCAL='+proj=tmerc +lat_0=50.05965 +lon_0=14.4656 +datum=WGS84 +units=m'
to_game=Transformer.from_crs(5514,LOCAL,always_xy=True).transform
to_photo=Transformer.from_crs(LOCAL,5514,always_xy=True).transform
to_ll=Transformer.from_crs(LOCAL,4326,always_xy=True).transform
SCALE=20
KINDS={'l':{'lane','edge','island','cycle','stop'},'p':{'straight','straight_left','straight_right','left','right','chevron','bike','bus','stop_text'}}
def parts(g,kind='Polygon'):
    if g.is_empty:return
    if g.geom_type==kind: yield g
    for v in getattr(g,'geoms',[]):yield from parts(v,kind)
def points(q,step=2):
    return np.array([q.interpolate(s).coords[0] for s in np.linspace(0,q.length,max(2,1+round(q.length/step)))])
def unit(d):
    return d/max(1e-6,np.linalg.norm(d))
def normal(d):
    return d[...,::-1]*[1,-1]
def templates(kind):
    if kind=='chevron':return unary_union([LineString([(x-5,-6),(x+5,0),(x-5,6)]).buffer(1.7,cap_style=2,join_style=2) for x in [-5.5,5.5]])
    if kind=='bike':
        paths=[[(-5,3),(-2,-3),(0,3),(-5,3)],[(0,3),(4,-3),(-2,-3)],[(5,3),(3.5,-5),(6,-5)],[(-2,-3),(-2.8,-5)],[(-4.3,-5),(-1.5,-5)]]
        return unary_union([Point(x,3).buffer(4,quad_segs=5).difference(Point(x,3).buffer(2.5,quad_segs=5)) for x in [-5,5]]+[LineString(path).buffer(.8,quad_segs=2) for path in paths])
def validate(k,r):
    if not isinstance(r,list) or len(r)!=(7 if k=='z' else 5):return False
    if k in KINDS and r[0] not in KINDS[k]:return False
    if k=='z' and (r[-1] not in ['w','y'] or not 3<=r[4]<=60 or not 18<=r[5]<=170):return False
    if k=='l' and (not 1<=r[1]<=14 or min(r[2:4])<0 or max(r[2:4])>300 or bool(r[2])!=bool(r[3])):return False
    if k=='h' and not 10<=r[1]<=65:return False
    if k in 'lh' and (not isinstance(r[-1],list) or len(r[-1])%2 or len(r[-1])<(4 if k=='l' else 6)):return False
    nums={'z':r[:-1],'p':r[1:],'l':r[1:4],'h':r[:4]}[k]
    if k in 'lh':nums=nums+r[-1]
    return all(isinstance(x,(int,float)) and math.isfinite(x) and abs(x)<2000 for x in nums)
class Scene:
    def __init__(self,site):
        self.site=site
        X,Y=site['center']
        self.game=lambda x,y:to_game(X+(x-480)/SCALE,Y+(480-y)/SCALE)
        def photo(x,y):
            a,b=to_photo(x,y)
            return (a-X)*SCALE+480,(Y-b)*SCALE+480
        self.photo=photo
        pad=max(max(abs(c['dx']),abs(c['dy'])) for c in site['crops'])
        self.pad=pad
        size=960+pad*2
        image=np.zeros((size,size,3),dtype=np.uint8)
        weights=np.zeros((size,size))
        self.logs=[];self.accepted=[];self.raw=[]
        yy,xx=np.indices((960,960))
        weight=np.minimum.reduce([xx,yy,959-xx,959-yy])+1
        for c in sorted(site['crops'],key=lambda c:(c['dx'],c['dy'])):
            dx,dy=c['dx'],c['dy']
            f=ROOT/c['image']
            assert hashlib.sha256(f.read_bytes()).hexdigest()==c['hash']
            rgb=np.asarray(Image.open(f).convert('RGB'))
            sl=np.s_[dy+pad:dy+pad+960,dx+pad:dx+pad+960]
            best=weight>weights[sl]
            image[sl][best]=rgb[best];weights[sl][best]=weight[best]
            data=c['paint']
            assert set(data)==set('zhlp')
            for k,rows in data.items():
                for j,r in enumerate(rows):
                    item=dict(key=f'{dx},{dy}/{k}{j}',group=k,kind=r[0] if k in 'lp' else k,status='pending')
                    self.logs.append(item)
                    if not validate(k,r):item['status']='schema';continue
                    if k in 'lh':g=np.asarray(r[-1]).reshape(-1,2)+[dx,dy]
                    elif k=='z':g=np.asarray(r[:4]).reshape(2,2)+[dx,dy]
                    else:g=np.asarray(r[1:3])+[dx,dy]
                    # Prefer observations with context on every side of their midpoint.
                    local_mid=g.reshape(-1,2).mean(0)-[dx,dy]
                    item['margin']=round(float(min(*local_mid,*(959-local_mid)))) if pad else 0
                    self.raw.append((item,r,g))
        self.raw.sort(key=lambda row:-row[0]["margin"])
        assert np.min(weights)>0
        self.rgb=image
        grey=np.asarray(Image.fromarray(image).convert('L'),dtype=np.float32)
        background=nd.gaussian_filter(grey,7)
        self.contrast=nd.gaussian_filter(grey,.85)-background
        self.gain=np.clip(145/np.maximum(background,35),1,3.8)
        self.frame=box(3-pad,3-pad,956+pad,956+pad)
        self.tiles=[]
        i,j=site['tile']
        for u in range(i-1,i+2):
            for v in range(j-1,j+2):
                path=MAP/f'{u}_{v}.json'
                if not path.exists():continue
                t=json.loads(path.read_bytes())
                if transform(photo,box(*t['box'])).intersects(self.frame):self.tiles.append(t)
        def polys(p):return unary_union([transform(photo,Polygon(g[0],g[1:]).buffer(0)) for g in p])
        self.road=polys(g for t in self.tiles for k in ['road','sett','trambed'] for g in t['roads'].get(k,[])).intersection(self.frame)
        self.parking=polys(g for t in self.tiles for s in t.get('sections',[]) for g in s.get('bays',[]))
        self.rails=unary_union([transform(photo,LineString(r['pts'])) for t in self.tiles for r in t['rails'] if r['kind']=='tram'])
        self.cross=[transform(photo,LineString(p)) for t in self.tiles for p in t['crossings'] if len(p)>=2]
        self.cross=[g for g in self.cross if g.intersects(self.frame)]
    def val(self,p):
        return nd.map_coordinates(self.contrast,[p[...,1]+self.pad,p[...,0]+self.pad],order=1,mode='constant',cval=0)
    def keep(self,item,shape,axis=None,**meta):
        if shape.is_empty or shape.area<4:item['status']='tiny';return
        item.update(status='verified',**meta)
        self.accepted.append((item,shape,axis))
    def zebras(self):
        for item,r,g in self.raw:
            if item['group']!='z':continue

            a,b=g;mid=g.mean(0);d=unit(b-a);length=np.linalg.norm(b-a)
            if length<32:item['status']='short';continue
            mapped=[m for m in self.cross if abs(unit(np.diff(np.array(m.coords)[[0,-1]],axis=0)[0])@d)>.80 and m.distance(Point(mid))<45]
            item.update(mapped=bool(mapped),color=r[6])
            if any(k['group']=='z' and s.distance(Point(mid))<18 for k,s,_ in self.accepted):item['status']='duplicate';continue
            # Find a stripe comb over the observed axis, allowing skew and a small pitch correction.
            best=(-1e9,None)
            for da in np.deg2rad([-8,-4,0,4,8]):
                u=d*np.cos(da)+normal(d)*np.sin(da);v=normal(u)
                pos=np.arange(-length/2-36,length/2+37)
                p=mid+pos[:,None]*u+np.linspace(-.37,.37,15)[:,None,None]*r[5]*v
                gain=nd.map_coordinates(self.gain,[p[...,1]+self.pad,p[...,0]+self.pad],order=1,mode='nearest')
                profile=np.clip(self.val(p)*gain,-24,24).mean(0)
                for pitch in [19,19.5,20,20.5,21]:
                    ph=np.exp(2j*np.pi*pos/pitch)
                    mag=np.mean(ph*profile*(abs(pos)<length/2+7))
                    score=abs(mag)-.18*abs(pitch-20)-abs(da)
                    if score>best[0]:best=score,(u,v,pitch,np.angle(mag)*pitch/(2*np.pi),profile,pos)
            u,v,pitch,phase,profile,pos=best[1]
            centers=np.arange(-40,41)*pitch+phase
            centers=centers[abs(centers)<=length/2+23]
            def strength(x):
                return np.interp(x,pos,profile)-.5*(np.interp(x-pitch/2,pos,profile)+np.interp(x+pitch/2,pos,profile))
            hits=strength(centers)>6
            if best[0]<1.05 or hits.sum()<3 or hits.mean()<.4:item['status']='weak crossing pattern';continue
            if not mapped and (best[0]<2.6 or hits.sum()<4 or hits.mean()<.60):
                item['status']='unconfirmed crossing';continue
            if r[6]=='y':
                probe=mid+centers[hits,None]*u+np.linspace(-.32,.32,13)[:,None,None]*r[5]*v
                rgb=self.rgb[tuple(np.clip(np.rint(probe[...,::-1]+self.pad).astype(int),0,len(self.rgb)-1).transpose(2,0,1))].astype(float)
                if np.median(rgb[...,0]-rgb[...,2])<24:item['status']='colour review';continue
            centers=centers[np.where(hits)[0][0]:np.where(hits)[0][-1]+1]
            bars=[];used=[]
            for x in centers:
                p=mid+x*u
                bar=LineString([p-v*r[5]/2,p+v*r[5]/2]).buffer(5,cap_style=2)
                visible=bar.intersection(self.road)
                if visible.area>=bar.area*.58:bars.append(visible);used.append(p)
            if len(bars)<3 or len(bars)<.72*r[4] or len(bars)>1.4*r[4]+1:
                item['status']='incomplete crossing';continue
            if any(np.linalg.norm(x-y)>pitch*1.6 for x,y in zip(used,used[1:])):
                item['status']='split crossing';continue
            if not mapped:
                item['review']='pedestrian network'
            self.keep(item,unary_union(bars),LineString(used),bars=len(bars),pitch=round(pitch/20,3),score=round(float(best[0]),2))
    def hatches(self):
        for item,r,g in self.raw:
            if item['group']!='h':continue
            poly=Polygon(g).buffer(0)
            if poly.area<520 or poly.intersection(self.road).area<poly.area*.68:
                item['status']='small or off road';continue
            if any(k['group']=='h' and p.convex_hull.intersection(poly).area>poly.area*.23 for k,p,_ in self.accepted):
                item['status']='duplicate';continue
            poly=poly.intersection(self.road).difference(self.parking)
            lo,top,hi,bottom=poly.bounds if not poly.is_empty else (0,0,0,0)
            yy,xx=np.mgrid[top:bottom:2,lo:hi:2]
            ok=contains_xy(poly,xx,yy);pts=np.stack([xx[ok],yy[ok]],axis=1)
            if len(pts)<100:item['status']='masked';continue
            origin=pts.mean(0);c=np.clip(self.val(pts),-20,20)
            best=(-1e9,None)
            for ang in [r[0],-r[0]]:
                for adj in [-5,0,5]:
                    d=np.array([math.cos(math.radians(ang+adj)),math.sin(math.radians(ang+adj))]);v=normal(d)
                    s=(pts-origin)@v
                    for pitch in sorted(set([r[1],20,r[1]-1,r[1]+1])):
                        m=np.mean(c*np.exp(2j*np.pi*s/pitch))
                        if abs(m)>best[0]:best=abs(m),(d,v,pitch,np.angle(m)*pitch/(2*np.pi),s)
            d,v,pitch,phase,s=best[1]
            if best[0]<2.8 or np.ptp(s)<2.3*pitch:item['status']='weak hatch pattern';continue
            bars=[]
            for l in np.arange(-math.ceil(np.ptp(s)/pitch),math.ceil(np.ptp(s)/pitch)+1)*pitch+phase:
                p=origin+l*v
                bars.append(LineString([p-1800*d,p+1800*d]).buffer(min(5,pitch*.23),cap_style=2).intersection(poly))
            self.keep(item,unary_union(bars),score=round(float(best[0]),2),pitch=float(pitch)/20)
    def fit(self,line):
        p=points(line,4)
        dirs=np.gradient(p,axis=0)
        n=normal(dirs/np.maximum(np.linalg.norm(dirs,axis=1,keepdims=True),.001))
        offsets=np.arange(-9,10)
        values=self.val(p[:,None,:]+offsets[None,:,None]*n[:,None,:])
        scores=nd.gaussian_filter1d(np.clip(values,-14,32),1.2,axis=0)-.09*offsets**2
        w=np.clip(scores.max(1)/20,.05,1)
        obs=p+offsets[scores.argmax(1)][:,None]*n
        origin=p.mean(0);d=unit(p[-1]-p[0]);v=normal(d);t=(p-origin)@d;y=(obs-origin)@v
        if np.all(np.diff(t)>0) and len(p)>4:
            def model(degree):
                weights=w.copy()
                for _ in range(5):
                    pred=np.polyval(np.polyfit(t,y,degree,w=np.sqrt(weights)),t)
                    weights=w/np.maximum(1,abs(pred-y)/2)
                return pred,np.average(np.minimum(abs(pred-y),9),weights=w)
            pred,loss=model(1)
            if len(p)>16:
                alt,err=model(2)
                if loss-err>.55 and max(abs(pred-alt))>3:pred=alt
            if np.quantile(abs(pred-(p-origin)@v),.92)<8:
                return LineString(origin+t[:,None]*d+pred[:,None]*v).simplify(.12)
        return LineString(p+nd.gaussian_filter1d(obs-p,2,axis=0)).simplify(.55)
    def join(self,runs,block):
        # Merge only compatible end tangents. Do it in mosaic space before dash phasing.
        i=0
        while i<len(runs):
            item,r,a=runs[i]
            if r[2]:
                for j,(other,u,b) in enumerate(runs[:i]):
                    if u[0]!=r[0] or not u[2] or abs(sum(r[2:4])-sum(u[2:4]))>12 or a.distance(b)>34:continue
                    p,q=points(a,5),points(b,5)
                    if Point(p[0]).distance(b)<Point(p[-1]).distance(b):p=p[::-1]
                    if Point(q[-1]).distance(a)<Point(q[0]).distance(a):q=q[::-1]
                    gap=q[0]-p[-1];d=unit(p[-1]-p[-min(9,len(p))]);e=unit(q[min(8,len(q)-1)]-q[0])
                    if d@e<.985 or gap@d<0 or max(abs(gap@normal(d)),abs(gap@normal(e)))>5:continue
                    if np.linalg.norm(gap)>34 or LineString([p[-1],q[0]]).intersects(block):continue
                    runs[j]=(other,u,LineString(np.vstack([p,q])));runs.pop(i)
                    item.update(status='joined',parent=other['key']);break
                else:i+=1
            else:i+=1
        return runs
    def lines(self):
        zones=[s.convex_hull.buffer(3) for k,s,_ in self.accepted if k['group'] in 'zhp']
        rails=self.rails.buffer(19).difference(self.rails.buffer(9))
        block=unary_union(zones+[self.parking.buffer(6),rails])
        allowed=self.road.buffer(-1).difference(block)
        runs=[];taken=[]
        for item,r,g in sorted(self.raw,key=lambda a:-LineString(a[2]).length if a[0]['group']=='l' else 0):
            if item['group']!='l':continue
            k,w,on,off,_=r
            if k=='island':item['status']='use hatch footprint';continue
            line=LineString(g)
            if line.length<16:item['status']='short';continue
            if line.intersection(rails).length>.45*line.length:item['status']='rail';continue
            line=self.fit(line)
            for prev in taken:
                if prev.distance(line)<9:line=line.difference(prev.buffer(9))
            fragments=list(parts(line.intersection(allowed),'LineString'))
            if not fragments:item['status']='duplicate or blocked';continue
            # One proposal can split at an island. Each part must stand on its own.
            for j,q in enumerate(sorted(fragments,key=lambda p:-p.length)):
                if q.length<max(28,.7*(on+off)):
                    if j==0:item['status']='short after clipping'
                    break
                p=points(q,1)
                if (self.val(p)>5).mean()<.16:
                    if j==0:item['status']='low contrast'
                    continue
                if j:
                    extra=dict(item,key=item['key']+'.'+str(j),status='pending')
                    self.logs.append(extra)
                else:extra=item
                runs.append((extra,r,q));taken.append(q)
        for item,r,q in self.join(runs,block):
            k,w,on,off,_=r
            if on:q=self.fit(q)
            p=points(q,1);s=np.linspace(0,q.length,len(p));v=np.gradient(p,axis=0)
            n=normal(v/np.maximum(np.linalg.norm(v,axis=1,keepdims=True),.001))
            light=self.val(p);delta=light-(self.val(p-n*(w/2+3))+self.val(p+n*(w/2+3)))/2
            supported=(light>4)&(delta>5)
            if not on:
                if supported.mean()<.55:item['status']='weak solid';continue
                if k=='stop' and not (26<q.length<200 and w>=5):item['status']='stop review';continue
                shape=q.buffer(w/2,cap_style=2).intersection(allowed)
                self.keep(item,shape,q,width=w/20,dash=[0,0],score=round(float(supported.mean()),2));continue
            signal=np.clip(delta,-8,24);signal-=signal.mean()
            def match(a,b):
                pitch=a+b
                # Circular correlation of evidence with one complete dash period.
                hist=np.bincount(np.floor(s%pitch).astype(int),weights=signal,minlength=pitch)
                corr=np.convolve(np.tile(hist,2),np.ones(a),'valid')[:pitch]
                return float(corr.max()/len(p)/math.sqrt(a*b/pitch**2)-.035*abs(pitch-on-off)),a,b,int(corr.argmax())
            opts=[(10,10),(20,20),(25,25),(30,30),(40,40),(60,30),(60,120),(30,60),(10,30)]
            opts=[pair for pair in opts if q.length>=1.55*sum(pair) and .55<=sum(pair)/(on+off)<=1.65]
            if not opts:item['status']='too few repeats';continue
            score,a,b,phase=max(match(*o) for o in opts)
            mask=(s-phase)%(a+b)<a
            if score<1.6 or supported[mask].mean()<.47 or supported[mask].mean()-supported[~mask].mean()<.21:
                item['status']='weak dash pattern';continue
            # Finish a partial dash only with paint evidence beyond the predicted end.
            v0=unit(p[0]-p[min(20,len(p)-1)]);v1=unit(p[-1]-p[-min(21,len(p))])
            ext=LineString([p[0]+a*v0,*q.coords,p[-1]+a*v1])
            bars=[]
            for start in range(phase-a-b,math.ceil(q.length),a+b):
                if start+a<=0:continue
                seg=substring(ext,start+a,start+2*a)
                if start<0 or start+a>q.length:
                    if (self.val(points(seg))>5).mean()<.55:continue
                if not allowed.covers(seg):continue
                if any(other is not None and meta['group']=='l' and other.intersection(seg.buffer(8)).length>6 for meta,_,other in self.accepted):continue
                bars.append(seg.buffer(w/2,cap_style=2))
            if len(bars)<2:item['status']='incomplete dashes';continue
            self.keep(item,unary_union(bars).intersection(allowed),q,width=w/20,dash=[a/20,b/20],phase=phase/20,score=round(score,2),count=len(bars))
    def symbols(self):
        for item,r,g in self.raw:
            if item['group']!='p':continue
            k,x,y,angle,length=r
            if k not in ('bike','chevron'):
                item['status']='retain game arrows or review text';continue
            if not 9<=length<=45 or not self.road.contains(Point(g)) or self.parking.distance(Point(g))<7:
                item['status']='size or position';continue
            if any(s.distance(Point(g))<10 for _,s,_ in self.accepted):item['status']='conflicting paint';continue
            t=scale(templates(k),xfact=length/(18 if k=='bike' else 23),yfact=length/(18 if k=='bike' else 23),origin=(0,0))
            t=rotate(t,angle,origin=(0,0))
            lo,top,hi,bottom=t.bounds
            yy,xx=np.mgrid[math.floor(top)-3:math.ceil(bottom)+4,math.floor(lo)-3:math.ceil(hi)+4]
            mask=contains_xy(t,xx,yy)
            xy=np.stack([xx.ravel(),yy.ravel()],1)
            best=(-1e9,None)
            for i in range(-5,6,2):
                for j in range(-5,6,2):
                    v=np.clip(self.val(xy+g+[i,j]),-14,35).reshape(mask.shape)
                    diff=v[mask].mean()-v[~mask].mean()
                    if diff>best[0]:best=diff,g+[i,j]
            diff,center=best
            shape=translate(t,*center)
            if diff<7 or not self.road.covers(shape) or any(shape.intersects(s) for _,s,_ in self.accepted):
                item['status']='symbol review';continue
            self.keep(item,shape,score=round(float(diff),2),heading=angle)
    def run(self):
        self.zebras();self.hatches();self.symbols()
        if not self.pad:self.lines()
        else:
            # Score complete observations independently, then remove overlapping paint.
            reserved=unary_union([g.convex_hull.buffer(3) for _,g,_ in self.accepted])
            candidates=[]
            proposals={it['key']:it for it,_,_ in self.raw}
            for c in sorted(self.site['crops'],key=lambda t:(t['dx'],t['dy'])):
                x,y=c['dx'],c['dy']
                local=Scene(dict(self.site,crops=[dict(c,dx=0,dy=0)],center=[self.site['center'][0]+x/20,self.site['center'][1]-y/20])).run()
                prefix=f'{x},{y}/'
                for it in local.logs:
                    if it['group']!='l':continue
                    key=prefix+it['key'].split('/')[1]
                    if key not in proposals:
                        proposals[key]=dict(it,key=key);self.logs.append(proposals[key])
                    proposals[key].update(it,key=key)
                    if 'parent' in it:proposals[key]['parent']=prefix+it['parent'].split('/')[1]
                for it,g,q in local.accepted:
                    if it['group']!='l':continue
                    item=proposals[prefix+it['key'].split('/')[1]]
                    u,v=q.centroid.coords[0]
                    candidates.append((min(u,v,959-u,959-v),item,translate(g,x,y),translate(q,x,y)))
            occupied=Polygon()
            for _,it,g,q in sorted(candidates,key=lambda z:-z[0]):
                allowed=self.road.difference(reserved).difference(occupied)
                segs=[p for p in parts(q.intersection(allowed),'LineString') if p.length>=28]
                kept=[]
                for l in segs:
                    shape=g.intersection(allowed).intersection(l.buffer(10))
                    if shape.area<25:continue
                    if it['dash'][0]:
                        bars=[b for b in parts(shape) if b.area>=.75*it['width']*it['dash'][0]*400]
                        if not bars:continue
                        shape=unary_union(bars)
                    k=it if not kept else dict(it,key=it['key']+'#'+str(len(kept)))
                    if kept:self.logs.append(k)
                    if it['dash'][0]:k['count']=len(bars)
                    self.accepted.append((k,shape,l));kept.append(l)
                if kept:occupied=occupied.union(unary_union(kept).buffer(9))
                else:it['status']='duplicate or blocked'
        assert not any(i['status']=='pending' for i in self.logs)
        return self
