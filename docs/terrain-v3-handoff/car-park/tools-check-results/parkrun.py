import pickle,park,tile as T
d,_=T.records('60_63'); z=park.zones(d)
for n,p in (('HEAD (run U)','u1-gate/runs/U'),('patched, my run','p1-check-results/runs/F')):
    park.table(park.top(pickle.load(open(T.N/p/'regions/mesh/60_63.pkl','rb'))['r']),z,n)
