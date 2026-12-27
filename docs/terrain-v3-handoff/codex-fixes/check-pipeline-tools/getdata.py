from common import *
import numpy as np
R = setup("new")
from terrain3.build import restrict
from terrain3.verdict import attach
(C / "data").mkdir(exist_ok=True)
ix = index()
for k in TILES:
    f = C / "data" / f"{k}.pkl"
    if f.exists(): continue
    t = R.tile_box(*map(int, k.split("_")), ix); m = 90
    box = [int(np.floor(t[0]-m)), int(np.floor(t[1]-m)), int(np.ceil(t[2]+m)), int(np.ceil(t[3]+m))]
    d = restrict(R.read_box(box, chosen=R.picked([t[0]-m-2, t[1]-m-2, t[2]+m+2, t[3]+m+2])), box)
    attach(d, W / "pipeline/.cache/terrain3/verdict/store-282d9b112cc1ac8f", box)
    f.write_bytes(pickle.dumps({"data": d, "tile": t, "box": box})); print(k, t, flush=True)
