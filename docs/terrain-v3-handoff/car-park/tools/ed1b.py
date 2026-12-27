import re
from pathlib import Path
f=Path(__file__).parent/'ed1.py'; s=f.read_text()
a=s.index("sub('corridors.py','from shapely"); b=s.index("\n",a)
s=s[:a]+"""sub('corridors.py','from scipy.ndimage import distance_transform_edt, map_coordinates\\nfrom shapely import STRtree\\nfrom scipy.spatial import cKDTree\\n','from scipy.interpolate import LinearNDInterpolator\\nfrom scipy.ndimage import distance_transform_edt, map_coordinates\\nfrom shapely import STRtree\\nfrom scipy.spatial import QhullError, cKDTree\\n')"""+s[b:]
s+="""sub('afoot.py','def subways(data, tracks, ground, window, lidar=None, blind=None):','def subways(data, tracks, ground, window, lidar=None, blind=None, front=None):')
sub('afoot.py','railway; `ground(xy)`: the floor in the open, NaN where there is none.','railway; `ground(xy)`: the floor in the open, NaN where there is none. `front`: (what one
    stands on over a building, the walls at its edge): a way that goes out from under it through
    such a wall comes out in front of the wall, not on top.')
sub('afoot.py','''                    if long_ > 0.05:
                        out.append(w["pts"][k, :2] + u * min(1.5 / long_, 1))
''','''                    if long_ > 0.05:
                        step, p = 1.5, w["pts"][k, :2]
                        if front is not None and w["tags"]["highway"] != "steps" and shapely.intersects_xy(front[0], *p):
                            x = shapely.get_coordinates(front[1].intersection(shapely.LineString([p, p + u])))
                            step += float(np.hypot(*(x - p).T).max()) if len(x) else 0.0
                        out.append(p + u * min(step / long_, 1))
''')
sub('fill.py','lambda xy: open_floor(w, xy), window, w.lidar, w.unseen)\\n','lambda xy: open_floor(w, xy), window, w.lidar, w.unseen,
                             (shapely.union_all([g for g, _ in data["raised"]]), w.faces.brinks) if data.get("raised") else None)\\n')
"""
s=s.replace("sub('afoot.py','railway; `ground(xy)`: the floor in the open, NaN where there is none. `front`: (what one\n","sub('afoot.py','railway; `ground(xy)`: the floor in the open, NaN where there is none.','''railway; `ground(xy)`: the floor in the open, NaN where there is none. `front`: (what one\n") 
s=s.replace("sub('afoot.py','railway; `ground(xy)`: the floor in the open, NaN where there is none.','railway;","sub('afoot.py','railway; `ground(xy)`: the floor in the open, NaN where there is none.','''railway;").replace("in front of the wall, not on top.')","in front of the wall, not on top.''')")
s=s.replace("w.unseen)\\n','lambda xy: open_floor","w.unseen)\\n','''lambda xy: open_floor").replace("else None)\\n')","else None)\\n''')")
f.write_text(s)
