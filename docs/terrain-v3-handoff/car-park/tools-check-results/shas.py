import pickle,sys,tile as T,json
def sh(r,s,k):
    f=T.N/r/s/'mesh'/f'{k}.pkl'; return pickle.load(open(f,'rb'))['extra']['mesh sha'] if f.exists() else None
def rep(r,s,k):
    b=(T.N/r/s/'reports'/f'{k}.json').read_bytes()
    try: return json.loads(b.decode('utf-8'))
    except Exception as e: print('BAD FILE',r,s,k,e,len(b)); return None
n=0;dB=[];mv=[];jd=[];tot={}
for k in sorted(T.TUNING):
    for s in('census','regions'):
        a,b,u=[sh(r,s,k) for r in('p1-check-results/runs/F','p1/runs/F','u1-gate/runs/U')]
        if a is None: continue
        n+=1; dB+=[k] if a!=b else []; mv+=[k] if a!=u else []
        x,y,z=[rep(r,s,k) for r in('p1-check-results/runs/F','p1/runs/F','u1-gate/runs/U')]
        if x and y and x.get('problems')!=y.get('problems'): jd.append(k)
        for nm,q in(('F',x),('U',z)):
            for c,v in ((q or {}).get('clusters') or {}).items(): tot[nm,c]=tot.get((nm,c),0)+(v if isinstance(v,(int,float)) else len(v))
        h=sh('p1-check-results/runs/H',s,k)
        if h: print('fresh HEAD',k,'same as U' if h==u else 'DIFFERS')
print(n,'solves; differ from the builder',dB,'reports differ',jd,'moved from U',mv,tot)
