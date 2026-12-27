"""cmp.py A B [only]: the judge's problems of run A's tiles against B's (paths of runs): new, gone, grown; clusters by class."""
import json,sys,collections,re
from pathlib import Path
A,B=map(Path,sys.argv[1:3]); only=set(sys.argv[3].split(',')) if len(sys.argv)>3 else None
key=lambda p:(p[0],p[2],round(p[3]/3) if p[3] is not None else None,round(p[4]/3) if p[4] is not None else None)
tot=collections.Counter()
for s in ('census','regions'):
    for f in sorted((B/s/'reports').glob('*.json')):
        if only and f.stem not in only: continue
        a=json.loads((A/s/'reports'/f.name).read_text(encoding='utf-8')); b=json.loads(f.read_text(encoding='utf-8'))
        if a.get('problems')==b.get('problems') and a.get('clusters')==b.get('clusters') and a['status']==b['status']: tot['same']+=1; continue
        print('##',s,f.stem,a['status'],'->',b['status'],'clusters',a.get('clusters'),'->',b.get('clusters'))
        def near(p,Q): return [q for q in Q if q[0]==p[0] and q[2]==p[2] and q[3] is not None and p[3] is not None and abs(q[3]-p[3])<4 and abs(q[4]-p[4])<4]
        pa,pb=a.get('problems') or [],b.get('problems') or []
        for tag,X,Y in (('NEW',pb,pa),('gone',pa,pb)):
            g=collections.defaultdict(list)
            for p in X:
                q=near(p,Y); 
                if not q: g[p[0],p[2]].append(p)
                elif tag=='NEW' and max(abs(p[6] or 0),0)>max(abs(v[6] or 0) for v in q)+.05: g[p[0],p[2]+' GROWN from %.2f'%max(abs(v[6] or 0) for v in q)].append(p)
            for (w,k),v in g.items():
                m=max(v,key=lambda p:abs(p[6] or 0)); tot[tag,k.split(' GROWN')[0]]+=len(v); print('  ',tag,w,k,len(v),'worst',m[5],m[6],'at',m[3:5],str(m[7])[:110])
print(dict(tot))
