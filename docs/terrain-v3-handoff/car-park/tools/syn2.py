exec(open(__file__.replace('syn2.py','syn.py'),encoding='utf-8').read().split('# 1 a planting')[0].replace("m.heights(x+.013,y+.017)[0]]","m.heights(x+.013,y+.017)[0][:1]]"))
X=lambda *xs:[(f'x={x}',x,50) for x in xs]
g=[E(0,50,0,50,100)]
a=[hall,low,('pavement',1,R(50,0,70,100)),('green',1,R(70,0,71.6,100)),('pavement',1,R(71.6,0,100,100))]
two=ring(1,50,0,70,100)+[E(1,71.6,0,71.6,100),E(1,71.6,0,100,0),E(1,71.6,100,100,100),E(1,100,0,100,100)]
run('1 strip 1.6 m wide (green, level 1) in a flat roof',[],a,two+g,X(40,60,69.5,70.4,70.8,71.2,72,85))
for w in (0.6,1.5,3.0):
    run(f'1c the square is set back {w} m from the front',[],[hall,low,('pavement',1,R(50+w,0,100,100))],ring(1,50+w,0,100,100)+[('building edge',None,1,(50,0,50,100,HIGH)),('building edge',None,0,(50,0,50,100,HIGH))],X(40,44,46,47,48,49,49.8,50.3,51,52,53.5,60))
    run(f'1d the same, the front line surveyed at its foot',[],[hall,low,('pavement',1,R(50+w,0,100,100))],ring(1,50+w,0,100,100)+[('building edge',None,1,(50,0,50,100,HIGH)),('building edge',None,0,(50,0,50,100,LOW))],X(40,44,46,47,48,49,49.8,50.3,51,52,53.5,60))
st=[('st',{'highway':'steps','incline':'up'},[(42,50),(52,50)]),('p1',{'highway':'footway'},[(20,50),(42,50)]),('p2',{'highway':'footway'},[(52,50),(88,50)])]
xs=X(40,43,45,47,48,49,49.8,50.4,51,53,60)
run('4 steps up on to the square on the hall',st,[hall,low,('pavement',1,R(50,0,100,100))],ring(1,50,0,100,100)+g,xs)
run('4b the same steps and wall in the open, no building, LiDAR 206 on top',st,[low,('pavement',0,R(50,0,100,100))],g,xs,lidar=lambda x,y:np.where(x<50,LOW,HIGH))
st2=[('st',{'highway':'steps','incline':'up'},[(42,50),(50,50)]),('p1',{'highway':'footway'},[(20,50),(42,50)]),('p2',{'highway':'footway'},[(50,50),(88,50)])]
run('4c steps ending on the edge line',st2,[hall,low,('pavement',1,R(50,0,100,100))],ring(1,50,0,100,100)+g,xs)
run('2 level 2 terrace over the level 1 square',[],[hall,low,('pavement',1,R(50,0,100,100)),('pavement',2,R(65,30,85,70))],ring(1,50,0,100,100)+ring(2,65,30,85,70,209.)+g,[('square',60,50),('terrace',75,50),('square beside',75,15)])
run('2b terrace where the square is cut out under it',[],[hall,low,('pavement',1,R(50,0,65,100)),('pavement',1,R(85,0,100,100)),('pavement',2,R(65,0,85,100))],ring(1,50,0,65,100)+ring(1,85,0,100,100)+ring(2,65,0,85,100,209.)+g,X(55,64,66,75,84,86))
sl=lambda x,y:np.where(x<50,LOW,np.where((np.abs(y-44)<4)&(x<80),LOW+(x-50)*.2,HIGH))
a=[hall,low,('pavement',1,R(50,0,100,40)),('road',1,R(50,40,80,48)),('pavement',1,R(50,48,100,100)),('road',1,R(80,40,100,48))]
l=[E(1,50,0,50,40),E(1,50,48,50,100),E(1,50,0,100,0),E(1,50,100,100,100),E(1,100,0,100,100),E(1,50,39.95,80,39.95),E(1,50,48.05,80,48.05),E(1,50,40.01,80,40.01,LOW,HIGH),E(1,50,47.99,80,47.99,LOW,HIGH),E(0,50,40,50,48,LOW)]
for n,t in (('layer 1',{'highway':'service','layer':'1'}),('no way',None)):
    run('5 ramp on the hall, 200 at the front to 206, '+n,[('ramp',t,[(30,44),(50,44),(80,44),(88,44)])] if t else [],a,l,[(f'x={x}',x,44) for x in (45,49,51,55,60,65,70,75,79,85)]+[('beside',60,30)],lidar=sl)
