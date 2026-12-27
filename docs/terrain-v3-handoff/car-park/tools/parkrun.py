import pickle,park,sys,tile as T
d,_=T.records('60_63'); z=park.zones(d)
for p in sys.argv[1:]: park.table(park.top(pickle.load(open(T.N/p/'regions/mesh/60_63.pkl','rb'))['r']),z,p.split('/')[-1])
