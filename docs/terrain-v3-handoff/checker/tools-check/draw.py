import json,kit,numpy as np
G=json.load(open(kit.X/"out/gone.json")); s=set(); U=[]
for g in G:
    i=(g[1],g[2]["route"],str(g[2]["at"]))
    if i not in s: s.add(i); U.append(g)
o=[g for g in U if set(g[2]["checks"])=={"order"}]; e=[g for g in U if set(g[2]["checks"])!={"order"}]; r=np.random.default_rng(4711)
D=[o[i] for i in r.permutation(len(o))[:8]]+[e[i] for i in r.permutation(len(e))[:17]]; print(len(U),len(o),len(e))
json.dump(D,open(kit.X/"out/sample.json","w"))
for n,g in enumerate(D,1): print(n,g[0],g[1],g[2]["kind"],g[2]["route"],g[2]["checks"],g[2]["worst"],g[2]["span"],g[2]["at"],g[2]["detail"][:100])
