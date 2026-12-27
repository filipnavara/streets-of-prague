import time,numpy as np,common as K,cProfile,pstats
W=K.walls()
for t in ("60_62","54_57","52_66"):
    d=K.load(t,100); 
    p=cProfile.Profile() if t=="54_57" else None
    t0=time.time()
    if p: p.enable()
    w=W.Walls(d["data"],d["lidar"],d["box"],d["over"])
    if p: p.disable(); pstats.Stats(p).sort_stats("cumtime").print_stats(18)
    L=w.before+w.after; print(t,round(time.time()-t0,2),"s; lack",w.lack,"stations",len(w.p),"m",round(L.sum()),"wall",round(w.geometry().length),"spans",round((w.spans()[2]-w.spans()[1]).sum()),"kinds",[round(L[w.kind==k].sum()) for k in range(5)],"gentle",round(L[w.gentle].sum()))
