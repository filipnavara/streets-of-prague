"""tile.solve(key, before=None): one tuning tile solved as run.py does, with its Work kept."""
import json,sys,numpy as np
from pathlib import Path
import cache as C
from terrain3 import sources as S, verdict as V, build as B
from terrain3.spikes import records as R
N=Path(__file__).resolve().parents[2]
TUNING=set(json.loads((N/"tiles.json").read_text(encoding="utf-8"))["tuning"])
U={u[1]:(s,u) for s,w in (("census","300"),("regions","regions")) for u in C.units(w)}
def records(key):
    assert key in TUNING,key
    s,u=U[key]; tile,m=u[3]
    box=[int(np.floor(tile[0]-m)),int(np.floor(tile[1]-m)),int(np.ceil(tile[2]+m)),int(np.ceil(tile[3]+m))]
    data=B.restrict(R.read_box(box,chosen=R.picked(C.pick_of(u))),box); V.attach(data,V.VERDICT/f"store-{V.store_key()[0]}",box)
    return data,tile
def work(data,tile,upto="shell"):
    w=B.Work(data,[tile],B.PAST,None)
    for f in ("evidence","plan","transport","surfaces","land","afoot","outlines"):
        getattr(B,f)(w)
        if f==upto: return w
    w.result=B.shell(w,w.out); return w
