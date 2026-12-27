import numpy as np, shapely, common as K
from terrain3 import build as B, corridors as C, verdict as V
from terrain3.spikes import records as R
import run as RUN
t="62_64"; r={}
for m in (100,150):
    tb=[R.tile_box(*map(int,t.split("_")),RUN.index())]; h=RUN.whole(tb,m); box=[int(np.floor(h[0])),int(np.floor(h[1])),int(np.ceil(h[2])),int(np.ceil(h[3]))]
    data=B.restrict(R.read_box(box,chosen=R.picked(RUN.whole(tb,m+2))),box); V.attach(data,str(V.VERDICT/f"store-{V.store_key()[0]}"),box); w=B.Work(data,tb,max(m-90,6),None); B.evidence(w)
    r[m]=dict(closed=w.over.buffer(4).buffer(-4),over=w.over,aloft=w.aloft,roofs=w.roofs,al=C.aloft(w.data),decked=C.under_decks(w.data),dk=C.decked(data),ways={x["id"]:x for x in w.data["ways"]},areas={a["id"]:a for a in w.data["areas"]})
q=shapely.box(-1845,3120,-1832,3132)
for k in ("closed","over","aloft","roofs","al","decked"): print(k,r[100][k].intersection(q).symmetric_difference(r[150][k].intersection(q)).area)
for k in set(r[100]["dk"])|set(r[150]["dk"]):
    g,h=(r[m]["dk"].get(k,shapely.Polygon()) for m in(100,150)); d=g.intersection(q).symmetric_difference(h.intersection(q)).area
    if d>.01 or (k.split("~")[0] and g.intersects(q)): print(k,d,g.area,h.area,[ (m,r[m]["ways"][x]["pts"][[0,-1]].round(1).tolist(),r[m]["ways"][x]["tags"]) for m in(100,150) for x in r[m]["ways"] if x.split("~")[0]==str(k).split("~")[0]])
for i in set(r[100]["areas"])|set(r[150]["areas"]):
    a,b=(r[m]["areas"].get(i) for m in(100,150))
    if a and b and a["level"]!=b["level"]: print("area level",i,a["kind"],a["level"],b["level"])
