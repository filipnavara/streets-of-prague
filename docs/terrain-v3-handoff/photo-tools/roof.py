import json,numpy as np,shapely
from pathlib import Path
from terrain3.spikes import records as R; from terrain3 import corridors as C; from terrain3.build import restrict
N=Path(__file__).resolve().parents[2]; ix=json.loads(Path('B:/streets-of-prague/public/data/praha_now/index.json').read_text(encoding='utf-8')); box=R.tile_box(60,63,ix)
bb=[int(np.floor(box[0]-90)),int(np.floor(box[1]-90)),int(np.ceil(box[2]+90)),int(np.ceil(box[3]+90))]; d=restrict(R.read_box(bb,chosen=R.picked(bb)),bb)
import inspect; f=[v for k,v in vars(C).items() if inspect.isfunction(v) and 'put on the ground' in (v.__doc__ or '')][0]; print(f.__name__,inspect.signature(f)); o=f(d); data=o[0] if isinstance(o,tuple) else o; print(o[1:] if isinstance(o,tuple) else '')
for p in((-2228,2711),(-2215,2700),(-2223,2720),(-2218,2718),(-2209,2706)):
    pt=shapely.Point(p); g=lambda q:[(a['kind'],a['level'],a['id'][-7:]) for a in q['areas'] if C.polygon(a).covers(pt)]; print(p,g(d),'->',g(data),'aloft',C.aloft(d).covers(pt))
