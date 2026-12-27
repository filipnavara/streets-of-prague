import sys,numpy as np,tile as T,park
from terrain3 import corridors as C
d,t=T.records('60_63'); w=T.work(d,t); r=w.result if hasattr(w.result,'mesh') else w.r; park.table(park.top(r),park.zones(d),sys.argv[1])
