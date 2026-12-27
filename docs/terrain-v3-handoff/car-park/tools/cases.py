"""Synthetic places against the raised rule. python cases.py [names]: prints floors on both trees (run it on H and P)."""
import sys, numpy as np, shapely, traceback
import test_terrain3_build as T
from terrain3 import corridors as C
from terrain3.build import solve_window, restrict
from terrain3.oracle import Mesh
BOX=T.BOX; LOW,HIGH=200.,206.
R=lambda x0,x1,y0=0,y1=100:[(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
E=lambda lv,*p,kind="transport edge":(kind,"2" if kind=="transport edge" else None,lv,p)
def rim(lv,x0,x1,y0,y1,z,skip=()):
    s={'w':(x0,y0,x0,y1,z),'e':(x1,y0,x1,y1,z),'s':(x0,y0,x1,y0,z),'n':(x0,y1,x1,y1,z)}
    return [E(lv,*v) for k,v in s.items() if k not in skip]
half=lambda x,y:np.where(x<50,LOW,215.)
base=[("building",0,R(50,100)),("pavement",1,R(50,100)),("pavement",0,R(30,50))]
blines=[*rim(1,50,100,0,100,HIGH),E(0,50,0,50,100,HIGH)]
def low_high(data,box=BOX,pts=None,name="",judge=True):
    r=solve_window(data,box,T.quiet); m=Mesh(np.array(r.mesh.t),list(r.mesh.owner))
    for lab,P in pts.items():
        v=[m.heights(x+.013,y+.017) for x,y in P]
        print(f"   {lab:34s}",' '.join('/'.join(f'{h:.2f}' for h,_ in q) if q else 'none' for q in v))
    pr=[(p.check if hasattr(p,'check') else p) for p in T.judged(data,r,box)["problems"]] if judge else []
    import collections; print('   problems',dict(collections.Counter(map(str,pr))),'unwalked',r.unwalked,'unheighted',[(u['way'],u['m']) for u in r.unheighted],'walks',[(q.id,np.round(q.z,2).tolist()) for p in r.walks for q in ([p] if p.steps else p.parts)])
    return r
X=lambda xs,y=50:[(x,y) for x in xs]
C_={}
def case(f): C_[f.__name__]=f; return f
A=lambda *a:list(a)
@case
def passage_surveyed_unmapped():
    "pavement at the ground under the building (survey only), a passage 6 m wide right through"
    d=T.town(half,[],base+[("pavement",0,R(50,100,47,53))],blines+[E(0,50,47,100,47,LOW),E(0,50,53,100,53,LOW)])
    low_high(d,pts={'along the passage y=50':X(range(40,89,6)),'square y=20':X(range(40,89,6),20)})
@case
def passage_footway_untagged():
    "the same, with a mapped footway through it that says nothing of cover"
    d=T.town(half,[("foot",{"highway":"footway"},[(0,50),(100,50)])],base+[("pavement",0,R(50,100,47,53))],blines+[E(0,50,47,100,47,LOW),E(0,50,53,100,53,LOW)])
    low_high(d,pts={'along the passage y=50':X(range(40,89,6)),'square y=20':X(range(40,89,6),20)})
@case
def cycleway_passage():
    d=T.town(half,[("cyc",{"highway":"cycleway"},[(0,50),(100,50)])],base+[("cycleway",0,R(50,100,47,53))],blines+[E(0,50,47,100,47,LOW),E(0,50,53,100,53,LOW)])
    low_high(d,pts={'along the passage y=50':X(range(40,89,6)),'square y=20':X(range(40,89,6),20)})
@case
def street_tunnel_yes():
    "a street through under the square mapped tunnel=yes layer=-1, at the ground's level"
    d=T.town(half,[("st",{"highway":"service","tunnel":"yes","layer":"-1"},[(50,50),(100,50)]),("in",{"highway":"service"},[(0,50),(50,50)])],base+[("road",0,R(0,50,46,54))],blines+[E(0,30,46,50,46,LOW),E(0,30,54,50,54,LOW)])
    low_high(d,pts={'along the street y=50':X(range(40,89,6)),'square y=20':X(range(40,89,6),20)})
@case
def arcade_deep():
    "the builder's arcade, but the path runs 9 m behind the front"
    for dense in (False,True):
        d=T.town(half,[("arcade",{"highway":"footway","covered":"yes","layer":"-1"},[(59,20),(59,50),(59,80)]),("out",{"highway":"footway"},[(59,50),(40,50)])],base+[("pavement",0,R(50,62))],blines)
        if dense: d=restrict(d,[0,0,100,100])
        print('  as read (a point every 5 m)' if dense else '  one segment'); low_high(d,pts={'y=50':X(range(40,89,6))})
@case
def two_storeys():
    "level 1 square with a level 2 terrace over part of it, in both orders"
    t=("pavement",2,R(70,100))
    for o in (0,1):
        b=base[:]; b.insert(3 if o else 1,t)
        d=T.town(half,[],b,blines+rim(2,70,100,0,100,210.))
        low_high(d,pts={f'order {o} y=50':X(range(40,89,4))})
@case
def two_roofs_side_by_side():
    "level 1 at 206 and level 1 at 210 that share the line x=70, both lines filed; then the top only"
    for both in (1,0):
        ar=[("building",0,R(50,100)),("pavement",1,R(50,70)),("pavement",1,R(70,100)),("pavement",0,R(30,50))]
        d=T.town(half,[],ar,rim(1,50,70,0,100,206.,() if both else ('e',))+rim(1,70,100,0,100,210.)+[E(0,50,0,50,100,HIGH)])
        low_high(d,pts={f'both={both} y=50':X(range(40,89,4))})
@case
def foot_filed_level1():
    "a level 2 square at 210; its west side has only a level 1 line at the wall's foot"
    ar=[("building",0,R(50,100)),("pavement",2,R(50,100)),("pavement",0,R(30,50))]
    d=T.town(half,[],ar,rim(2,50,100,0,100,210.,('w',))+[E(1,50,0,50,100,LOW)])
    low_high(d,pts={'y=50':X(range(40,89,4))})
@case
def building_edge_on_rim():
    "own level lines at 206; along the east a taller building whose edge (level 1) is at its eaves"
    d=T.town(half,[],base,[*rim(1,50,100,0,100,HIGH,('e',)),E(0,50,0,50,100,HIGH),E(1,100,0,100,100,218.,kind="building edge")])
    low_high(d,pts={'y=50':X(range(40,89,4))})
@case
def parapet():
    "square at 206 with a parapet wall line at 207.1 beside its own edge"
    d=T.town(half,[],base,blines+[E(1,50,0,50,100,207.1,kind="wall")])
    low_high(d,pts={'y=50':X(range(40,89,4))})
@case
def one_edge():
    d=T.town(half,[],base,[E(1,50,0,50,100,HIGH),E(0,50,0,50,100,HIGH)])
    low_high(d,pts={'straight y=50':X(range(40,89,4))})
    d=T.town(half,[],base,[E(1,50,0,50.05,50,HIGH),E(1,50.05,50,50,100,HIGH),E(0,50,0,50,100,HIGH)])
    low_high(d,pts={'5 cm bent y=50':X(range(40,89,4))})
@case
def stairs_up():
    "open stairs beside the wall and up to the terrace's edge, mapped"
    sl=lambda x:LOW+6*np.clip((x-38)/12,0,1)
    d=T.town(lambda x,y:np.where(x>=50,215.,np.where(abs(y-50)<3,sl(x),LOW)),[("s",{"highway":"steps","incline":"up"},[(38,50),(50,50)]),("a",{"highway":"footway"},[(0,50),(38,50)]),("b",{"highway":"footway"},[(50,50),(100,50)])],base+[("pavement",0,R(38,50,47,53))],blines+[E(0,38,y,50,y,LOW,HIGH) for y in (47,53)])
    low_high(d,pts={'stairs y=50':X(range(36,70,2)),'beside y=20':X(range(40,60,2),20)})
@case
def stairs_side_only():
    "stairs along the wall (parallel), landing on the terrace at the north end"
    sl=lambda y:LOW+6*np.clip((y-30)/20,0,1)
    d=T.town(lambda x,y:np.where(x>=50,215.,np.where((x>46)&(y>30)&(y<54),sl(y),LOW)),[("s",{"highway":"steps","incline":"up"},[(48,30),(48,50)]),("t",{"highway":"footway"},[(48,50),(48,52),(70,52)])],base+[("pavement",0,R(46,50,30,54))],blines)
    low_high(d,pts={'x=48 up':[(48,y) for y in range(28,54,3)],'across the top y=52':X([47,48,49,51,53,60],52),'across the middle y=40':X([43,47,49,51,53,60],40)})
@case
def sunken_yard():
    "open yard 4 m under the street in the middle of the roof (no building in it)"
    ar=[("building",0,R(50,100,0,40)),("building",0,R(50,100,60,100)),("building",0,R(70,100,40,60)),("pavement",1,R(50,100,0,40)),("pavement",1,R(50,100,60,100)),("pavement",1,R(70,100,40,60)),("pavement",0,R(50,70,40,60)),("pavement",0,R(30,50))]
    d=T.town(lambda x,y:np.where(x<50,LOW,np.where((x<70)&(abs(y-50)<10),202.,215.)),[],ar,[*rim(1,50,100,0,40,HIGH),*rim(1,50,100,60,100,HIGH),*rim(1,70,100,40,60,HIGH),E(0,50,0,50,100,HIGH)])
    low_high(d,pts={'y=50':X(range(40,89,4)),'y=20':X(range(40,89,6),20)})
@case
def loading_ramp():
    "ramp down into the hall under the square; the street goes on inside, covered"
    sl=lambda x:LOW-3*np.clip((x-30)/20,0,1)
    d=T.town(lambda x,y:np.where(x>=50,215.,np.where(abs(y-50)<4,sl(x),LOW)),[("r",{"highway":"service"},[(0,50),(50,50)]),("in",{"highway":"service","tunnel":"building_passage"},[(50,50),(100,50)])],base+[("road",0,R(0,50,46,54))],blines+[E(0,30,y,50,y,LOW,LOW-3) for y in (46,54)])
    low_high(d,pts={'y=50':X(range(28,89,6)),'y=20':X(range(28,89,6),20)})
@case
def on_a_slope():
    "ground beside rises from 200 to 210 past a flat roof at 206"
    d=T.town(lambda x,y:np.where(x<50,200+.1*y,215.),[],base,blines[:4])
    low_high(d,pts={'x=48':[(48,y) for y in range(12,90,8)],'x=52':[(52,y) for y in range(12,90,8)]})
@case
def missing_lidar():
    d=T.town(lambda x,y:np.where(x<50,LOW,215.),[],base,blines); d['lidar']['z'][:,30:]=np.nan
    low_high(d,pts={'y=50':X(range(16,89,6))})
@case
def cut_by_box():
    "a square on a slope 200 m long: the records' box ends inside it, from two sides"
    pts=lambda x0,x1,y,z:T.line(x0,y,x1,y,z(x0),z(x1),step=2.0)
    z=lambda x:HIGH
    for name,tilt in (('flat edges',0.),):
        pass
@case
def coping_level0():
    "a retaining wall in the open with a coping line 1 m over the upper ground; a square on a roof beside"
    d=T.town(lambda x,y:np.where(x<50,LOW,np.where(x<60,205.,215.)),[],[("building",0,R(60,100)),("pavement",1,R(60,100)),("pavement",0,R(50,60)),("pavement",0,R(30,50))],[*rim(1,60,100,0,100,205.1),E(0,50,0,50,100,206.,kind="wall")])
    low_high(d,pts={'y=50':X(range(40,89,3))})
@case
def small_step():
    "roof edge 0.8 m over the ground beside (kerb + slope): a wall, or a ramp?"
    for h in (200.6,200.8,201.2):
        d=T.town(half,[("f",{"highway":"footway"},[(0,50),(100,50)])],base,[*rim(1,50,100,0,100,h),E(0,50,0,50,100,h)])
        low_high(d,pts={f'{h} y=50':X([44,47,49,49.8,50.2,51,53,60])})
@case
def platform_():
    d=T.town(half,[("p",{"railway":"platform","highway":"platform"},[(55,10),(60,10),(60,90),(55,90),(55,10)])],base,blines)
    low_high(d,pts={'y=50':X(range(40,89,4))})
@case
def wrong_edge():
    "one surveyed edge on the roof 4 m too low (a line of the floor below filed at level 1), in the middle of the rim's north side"
    d=T.town(half,[],base,[*rim(1,50,100,0,100,HIGH,('n',)),E(1,50,100,100,100,202.),E(0,50,0,50,100,HIGH)])
    low_high(d,pts={'x=70':[(70,y) for y in range(12,90,8)]})
if __name__=="__main__":
    for n in (sys.argv[1:] or C_):
        f=C_[n]; print('##',n,'-',f.__doc__ or '')
        try: f()
        except Exception as e: print('   EXC',type(e).__name__,str(e)[:300])
