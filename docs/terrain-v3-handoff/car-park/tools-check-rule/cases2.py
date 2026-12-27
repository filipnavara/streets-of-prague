import sys,numpy as np
from cases import *
import cases
C2={}
def c2(f): C2[f.__name__]=f; return f
@c2
def arcade_depths():
    "points every 5 m as the records have them; the path this far behind the front"
    for dd in (2,4,5,6,8):
        x=50+dd
        d=restrict(T.town(half,[("arcade",{"highway":"footway","covered":"yes","layer":"-1"},[(x,20),(x,50),(x,80)]),("out",{"highway":"footway"},[(x,50),(40,50)])],base+[("pavement",0,R(50,x+3))],blines),[0,0,100,100])
        r=solve_window(d,BOX,T.quiet); print('   depth',dd,'floor of the subway',[np.round(q.z,2).tolist()[0] for p in r.walks for q in p.parts if q.id.startswith('OSM/arcade')])
@c2
def arcade_near_vertex():
    "2 m deep, but the way out has a vertex 1 m from its start"
    d=T.town(half,[("arcade",{"highway":"footway","covered":"yes","layer":"-1"},[(52,20),(52,50),(52,80)]),("out",{"highway":"footway"},[(52,50),(51,50),(40,50)])],base+[("pavement",0,R(50,54))],blines)
    r=solve_window(d,BOX,T.quiet); print('   floor',[np.round(q.z,2).tolist()[0] for p in r.walks for q in p.parts if q.id=='OSM/arcade'])
@c2
def deck_over_subway():
    "test_terrain3_roofdeck's street on a roof, with a foot tunnel through at the lower ground's height"
    import test_terrain3_roofdeck as D
    for t in ({"highway":"footway","tunnel":"yes","layer":"-1"},{"highway":"footway","tunnel":"yes"},{"highway":"steps","layer":"-1"}):
        d=D.roof(("sub",t,[(0,50),(100,50)])); print('  ',t); low_high(d,pts={'y=50':X(range(44,99,5))})
@c2
def viaduct_shop():
    "a mapped bridge over a valley, a small survey building under part of it, a sunk footway beside and through it"
    for house in (0,1):
        d=T.town(lambda x,y:np.where((x>30)&(x<80),200.,206.),[("a",{"highway":"service"},[(0,50),(30,50)]),("b",{"highway":"service","bridge":"yes","layer":"1"},[(30,50),(80,50)]),("c",{"highway":"service"},[(80,50),(100,50)]),("sub",{"highway":"footway","tunnel":"yes","layer":"-1"},[(55,0),(55,100)])],[("road",1,R(30,80,46,54)),("road",0,R(0,30,46,54)),("road",0,R(80,100,46,54))]+([("building",0,R(50,60,46,54))] if house else []),[E(1,30,y,80,y,206.) for y in (46,54)])
        low_high(d,pts={f'house={house} y=50':X(range(24,90,4))})
@c2
def green_roof():
    "an ordinary house with a roof garden at +20 m (level 5), its edges surveyed"
    d=T.town(half,[],[("building",0,R(50,100)),("green",5,R(55,95,10,90)),("pavement",0,R(30,50))],rim(5,55,95,10,90,220.))
    low_high(d,pts={'y=50':X(range(40,89,4))})
@c2
def order():
    "two_storeys with level 1 first and last, as areas are listed"
    cases.two_storeys()
@c2
def own_and_stair_edge():
    "square whose own west edge runs down a stair for 10 m (filed at level 1: 206 to 200)"
    d=T.town(half,[],base,[*rim(1,50,100,0,100,HIGH,('w',)),E(1,50,0,50,45,HIGH),E(1,50,45,50,55,HIGH,LOW),E(1,50,55,50,100,HIGH)])
    low_high(d,pts={'y=52':X(range(40,89,4),52),'y=20':X(range(40,89,4),20)})
@c2
def square_past_building():
    "level 1 square half on a hall, half a deck on columns past it"
    d=T.town(lambda x,y:np.where(x<50,LOW,215.),[],[("building",0,R(70,100)),("pavement",1,R(50,100)),("pavement",0,R(30,50))],blines)
    low_high(d,pts={'y=50':X(range(40,89,4))})
if __name__=="__main__":
    for n in (sys.argv[1:] or C2):
        print('##',n,'-',C2[n].__doc__ or '')
        try: C2[n]()
        except Exception as e: print('   EXC',type(e).__name__,str(e)[:300])
