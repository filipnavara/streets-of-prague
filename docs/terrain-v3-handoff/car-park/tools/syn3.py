exec(open(__file__.replace('syn3.py','syn.py'),encoding='utf-8').read().split('# 1 a planting')[0].replace("m.heights(x+.013,y+.017)[0]]","[v[0] for v in m.heights(x+.013,y+.017)]]"))
w=[('top',{'highway':'service','layer':'1'},[(56,0),(56,100)])]
for nm,b in (('6 surveyed paving under a street deck, survey building at level 1 between them',1),('6b the same, building at level 0',0)):
    a=[('building',b,R(50,0,62,100)),('road',2,R(50,0,62,100)),('pavement',0,R(30,0,86,100))]
    l=[E(2,50,0,50,100),E(2,62,0,62,100),E(2,50,0,62,0),E(2,50,100,62,100),E(0,30,0,30,100,LOW),E(0,86,0,86,100,LOW)]
    run(nm,w,a,l,[(f'x={x}',x,y) for x,y in ((40,50),(49,50),(51,50),(56,50),(61,50),(63,50),(70,50))],lidar=lambda x,y:np.where((x>50)&(x<62),HIGH,LOW))
print('--- with bridge=yes')
w=[('top',{'highway':'service','layer':'1','bridge':'yes'},[(56,0),(56,100)])]
for nm,b,k in (('7 a mapped bridge, survey building at level 1',1,'road'),('7b building at level 0',0,'road'),('7c footbridge paving, building at level 1',1,'pavement')):
    a=[('building',b,R(50,0,62,100)),(k,2,R(50,0,62,100)),('pavement',0,R(30,0,86,100))]
    ww=w if k=='road' else [('top',{'highway':'footway','layer':'1','bridge':'yes'},[(56,0),(56,100)])]
    run(nm,ww,a,l,[(f'x={x}',x,y) for x,y in ((40,50),(46,50),(49,50),(51,50),(56,50),(61,50),(63,50),(70,50))],lidar=lambda x,y:np.where((x>50)&(x<62),HIGH,LOW))
