"""syn.py: places by hand, solved by the tree's code. Low ground 200 m, roof 206 m, hall x 50..100."""
import numpy as np,sys,traceback
import test_terrain3_build as T
from terrain3.build import solve_window
from terrain3.oracle import Mesh
LOW,HIGH=200.,206.
Z=lambda x,y:np.where(x<50,LOW,215.)
hall=('building',0,[(50,0),(100,0),(100,100),(50,100)])
low=('pavement',0,[(30,0),(50,0),(50,100),(30,100)])
R=lambda x0,y0,x1,y1:[(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
E=lambda lv,x0,y0,x1,y1,h=HIGH,h2=None:('transport edge','2',lv,(x0,y0,x1,y1,h,h if h2 is None else h2))
def ring(lv,x0,y0,x1,y1,h=HIGH): return [E(lv,x0,y0,x1,y0,h),E(lv,x1,y0,x1,y1,h),E(lv,x1,y1,x0,y1,h),E(lv,x0,y1,x0,y0,h)]
def run(name,ways,areas,lines,pts,lidar=Z):
    try:
        r=solve_window(T.town(lidar,ways,areas,lines),T.BOX,T.quiet); m=Mesh(np.array(r.mesh.t),list(r.mesh.owner))
        print(name); 
        for lab,x,y in pts: print('    %-42s'%lab,[round(float(h),2) for h in m.heights(x+.013,y+.017)[0]])
        if r.unheighted: print('    told:',[(u['way'],u['why'][:60]) for u in r.unheighted])
    except Exception: print(name,'FAILED',traceback.format_exc()[-400:])
# 1 a planting strip 1.6 m wide between two squares on the roof, all surveyed at 206
a=[hall,low,('pavement',1,R(50,0,70,100)),('green',1,R(70,0,71.6,100)),('pavement',1,R(71.6,0,100,100))]
run('1 strip 1.6 m wide (green, level 1) in a flat roof',[],a,ring(1,50,0,70,100)+ring(1,70,0,71.6,100)+ring(1,71.6,0,100,100)+[E(0,50,0,50,100)],[('square',60,50),('strip',70.8,50),('strip',70.8,20),('square',85,50),('low',40,50)])
# 1b the same strip surveyed as bare building (a parapet / skylight gap)
a=[hall,low,('pavement',1,R(50,0,70,100)),('pavement',1,R(71.6,0,100,100))]
run('1b gap 1.6 m wide with no surface of its own',[],a,ring(1,50,0,70,100)+ring(1,71.6,0,100,100)+[E(0,50,0,50,100)],[('square',60,50),('gap',70.8,50),('square',85,50),('low',40,50)])
# 1c the roof surface stops 1.5 m inside the hall's front
a=[hall,low,('pavement',1,R(51.5,0,100,100))]
run('1c square set back 1.5 m from the front',[],a,ring(1,51.5,0,100,100)+[('building edge',None,1,(50,0,50,100,HIGH)),('building edge',None,0,(50,0,50,100,HIGH))],[('square',60,50),('rim',50.7,50),('low',48,50),('low',40,50)])
# 2 a terrace (level 2, 209) over a square (level 1, 206), both on the building
a=[hall,low,('pavement',1,R(50,0,100,100)),('pavement',2,R(70,30,100,70))]
run('2 level 2 terrace over the level 1 square',[],a,ring(1,50,0,100,100)+ring(2,70,30,100,70,209.)+[E(0,50,0,50,100)],[('square',60,50),('terrace',85,50),('terrace rim',72,50),('square beside it',85,15)])
# 3 an arcade: pavement at level 0 under the square, no mapped way
a=[hall,low,('pavement',1,R(50,0,100,100)),('pavement',0,R(50,0,54,100))]
run('3 arcade with pavement under the square, no way mapped',[],a,ring(1,50,0,100,100)+[E(0,50,0,50,100,LOW),E(0,54,0,54,100,LOW)],[('arcade',52,50),('square',60,50),('low',45,50)])
# 4 steps mapped from the low paving up on to the square
for tg in ({'highway':'steps','incline':'up'},):
    run('4 steps from the paving to the square, over the edge',[('st',tg,[(42,50),(52,50)]),('p1',{'highway':'footway'},[(20,50),(42,50)]),('p2',{'highway':'footway'},[(52,50),(90,50)])],[hall,low,('pavement',1,R(50,0,100,100))],ring(1,50,0,100,100)+[E(0,50,0,50,100)],[(f'x={x}',x,50) for x in (40,43,45,47,49,49.8,50.4,51,53,60)])
# 5 a ramp within the building's outline: road level 1, 206 at the back, 200 at the front
a=[hall,low,('pavement',1,R(50,0,100,40)),('road',1,R(50,40,80,48)),('pavement',1,R(50,48,100,100)),('road',1,R(80,40,100,48))]
l=ring(1,50,0,100,40)+ring(1,50,48,100,100)+[E(1,50,40.01,80,40.01,LOW,HIGH),E(1,50,47.99,80,47.99,LOW,HIGH),E(0,50,40,50,48,LOW)]
run('5 ramp on the building, from the front at 200 up to 206',[('ramp',{'highway':'service','layer':'1'},[(30,44),(50,44),(80,44),(100,44)])],a,l,[(f'x={x}',x,44) for x in (45,49,51,55,60,65,70,75,79,85)])
run('5b as 5, but the way with no layer',[('ramp',{'highway':'service'},[(30,44),(50,44),(80,44),(100,44)])],a,l,[(f'x={x}',x,44) for x in (45,49,51,55,60,65,70,75,79,85)])
# 6 one vertex of the far edge wrong by 5 m
e=[E(1,50,0,50,100),E(1,50,0,100,0),E(1,50,100,100,100),('transport edge','2',1,(100,0,100,50,HIGH,HIGH+5)),('transport edge','2',1,(100,50,100,100,HIGH+5,HIGH))]
run('6 one surveyed vertex 5 m too high',[],[hall,low,('pavement',1,R(50,0,100,100))],e+[E(0,50,0,50,100)],[('square',60,50),('square',80,50),('square',95,50),('square',80,25)])
# 7 edges of level 1 surveyed at the ground, as on a sunken court: building drawn over a lower yard
a=[hall,low,('pavement',1,R(50,0,100,100))]
run('7 street tunnel mapped below ground under the square',[('t',{'highway':'service','tunnel':'yes','layer':'-1'},[(30,50),(50,50),(100,50)])],a,ring(1,50,0,100,100)+[E(0,50,0,50,100)],[('over it',60,50),('over it',80,50),('beside',60,70),('low',45,50)])
# 8 a stair down from the square into the hall
run('8 steps down from the square to a subway in the hall',[('dn',{'highway':'steps','incline':'down','layer':'-1','tunnel':'yes'},[(70,50),(80,50)]),('sub',{'highway':'footway','tunnel':'yes','layer':'-1'},[(80,50),(50,50),(40,50)])],a,ring(1,50,0,100,100)+[E(0,50,0,50,100)],[(f'x={x}',x,50) for x in (45,49,51,55,60,70,72,75,78,85)])
