import sys
from pathlib import Path
P=Path(sys.argv[1])/'pipeline/terrain3'
def sub(f,a,b,n=1):
    s=(P/f).read_bytes().decode().replace('\r\n','\n'); assert s.count(a)==n,(f,a[:60],s.count(a)); (P/f).write_bytes(s.replace(a,b).replace('\n','\r\n').encode())
sub('corridors.py','from scipy.ndimage import distance_transform_edt, map_coordinates\nfrom shapely import STRtree\nfrom scipy.spatial import cKDTree\n','from scipy.interpolate import LinearNDInterpolator\nfrom scipy.ndimage import distance_transform_edt, map_coordinates\nfrom shapely import STRtree\nfrom scipy.spatial import QhullError, cKDTree\n')
sub('corridors.py','''def grounded(data, lidar=None):
''','''def raised(data):
    """[(outline, height(xy))]: the survey's surfaces one stands on over a building (a square, a
    street, a green on a survey building), each at the heights of its own surveyed edges, straight
    between them (NaN past them). LiDAR is not read there (`unread`): this is read in its place,
    by Faces (is there a wall at the edge?) and by the land. Only an edge of its own level counts,
    or, where it has none, of another level over the ground. From the survey and the map, never LiDAR.
    Not where something goes through the building under it at the ground's level (a survey road or
    track, a mapped street or track, a way under cover: `floored`): the ground there is the floor
    below. (A pavement of the survey's under it that the map has no such way on is an arcade's:
    a wall stands at its front, and a subway in it has a floor of its own, `afoot.subways`.)"""
    tops = [(a, polygon(a)) for a in data["areas"] if a["level"] > 0 and a["kind"] not in ("building", "rail", "bridge")]
    houses = shapely.union_all([polygon(a) for a in data["areas"] if a["kind"] == "building"])
    lines = [(l["level"], l["pts"][np.isfinite(l["pts"][:, 2])]) for l in data["lines"] if l["level"] > 0 and l["kind"] in EDGES]
    lines = [(v, p) for v, p in lines if len(p) > 1]
    if not lines or not any(g.intersects(houses) for _, g in tops):
        return []
    ways = [(shapely.LineString(w["pts"][:, :2]), w["tags"]) for w in data["ways"] if len(w["pts"]) > 1 and
            (w["tags"].get("highway") or w["tags"].get("railway")) in DRIVEN | {"rail", "tram"} and w["tags"].get("area") != "yes"]
    lower = shapely.union_all([polygon(a) for a in data["areas"] if a["level"] == 0 and a["kind"] in ("road", "tram", "rail")] +
                              [g.intersection(houses).buffer(FOOTPRINT) for g, t in ways if not sunk(t) and layer(t) < 1 and g.intersects(houses)] + [floored(data)])
    tree, out = STRtree([shapely.LineString(p[:, :2]) for _, p in lines]), []
    for a, whole in tops:
        g = whole.intersection(houses).difference(lower).buffer(-1.0).buffer(1.0).intersection(whole)
        g = shapely.union_all([r for r in shapely.get_parts(g) if r.geom_type == "Polygon" and r.area > 4])
        if g.is_empty:
            continue
        rim, own, others = whole.boundary.buffer(0.1), [np.empty((0, 3))], [np.empty((0, 3))]
        for k in tree.query(rim, predicate="intersects"):
            level, p = lines[k]
            at = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]
            s = np.unique(np.r_[at, np.arange(0, at[-1], 1.0)])
            q = np.column_stack([np.interp(s, at, p[:, c]) for c in range(3)])
            (own if level == a["level"] else others).append(q[shapely.intersects_xy(rim, *q[:, :2].T)])
        own, others = np.vstack(own), np.vstack(others)
        if len(own) and len(others):
            others = others[~shapely.dwithin(shapely.multipoints(own[:, :2]), shapely.points(others[:, :2]), 0.5)]
        p = np.vstack([own, others])
        try:
            out.append((g, LinearNDInterpolator(p[:, :2] - p[0, :2], p[:, 2]) if len(p) > 2 else None, p[:1, :2]))
        except QhullError:
            pass  # (All on one line: they say nothing of what is beside it.)
    return [(g, lambda xy, f=f, o=o: f(np.asarray(xy, float) - o)) for g, f, o in out if f is not None]


def grounded(data, lidar=None):
''')
sub('corridors.py','data = {**data, "aloft": aloft(data), "decked": decked(data), "lows": lows(data)}','data = {**data, "aloft": aloft(data), "decked": decked(data), "lows": lows(data), "raised": raised(data)}')
sub('corridors.py','UNDER_DECK = (','EDGES = ("transport edge", "wall", "building edge")  # the survey\'s lines that are a surface\'s edge (faces.LINES)\nUNDER_DECK = (')
sub('faces.py','''        z = lidar.at(xy)
''','''        z = lidar.at(xy)
        # (What one stands on over a building is read from the survey's own edges of it
        # (`corridors.raised`). Unread, the ground beside it went on into it, bent up to the top
        # of its own wall, and there was no wall.)
        every, tops = np.column_stack([x.ravel(), y.ravel()]), data.get("raised", ())
        for shape, height in tops:
            p = every[shapely.contains_xy(shape, *every.T)]
            h = height(p) if len(p) else np.zeros(0)
            xy, z = np.vstack([xy, p[np.isfinite(h)]]), np.r_[z, h[np.isfinite(h)]]
''')
sub('faces.py','''        shapely.prepare(self.walls)
''','''        shapely.prepare(self.walls)
        # (The walls at the edge of such a surface. A line there is their top or their foot,
        # and the ground on each side is told: it is never both sides' height, `Land`.)
        self.brinks = self.walls.intersection(shapely.union_all([s for s, _ in tops]).buffer(1.0)) if tops else shapely.LineString()
''')
sub('fill.py','over, (np.vstack(edge), np.concatenate(height)), [(p, lambda xy, s=s: s.at(xy) - s.depth) for s, p in decks], faces.walls, dark, [',
 'over, (np.vstack(edge), np.concatenate(height)), [(p, lambda xy, s=s: s.at(xy) - s.depth) for s, p in decks], faces.walls, dark.difference(faces.brinks.buffer(0.3)), [')
sub('fill.py','''for s, solid, _ in underneath if not solid.is_empty]
    # Where''','''for s, solid, _ in underneath if not solid.is_empty]
    pins_ += [(g, f, False) for g, f in data.get("raised", ())]  # (as LiDAR is read in the open)
    # Where''')
sub('afoot.py','def subways(data, tracks, ground, window, lidar=None, blind=None):','def subways(data, tracks, ground, window, lidar=None, blind=None, front=None):')
sub('afoot.py','railway; `ground(xy)`: the floor in the open, NaN where there is none.','''railway; `ground(xy)`: the floor in the open, NaN where there is none. `front`: (what one
    stands on over a building, the walls at its edge): a way that goes out from under it through
    such a wall comes out in front of the wall, not on top.''')
sub('afoot.py','''                    if long_ > 0.05:
                        out.append(w["pts"][k, :2] + u * min(1.5 / long_, 1))
''','''                    if long_ > 0.05:
                        step, p = 1.5, w["pts"][k, :2]
                        if front is not None and w["tags"]["highway"] != "steps" and shapely.intersects_xy(front[0], *p):
                            x = shapely.get_coordinates(front[1].intersection(shapely.LineString([p, p + u])))
                            step += float(np.hypot(*(x - p).T).max()) if len(x) else 0.0
                        out.append(p + u * min(step / long_, 1))
''')
sub('fill.py','lambda xy: open_floor(w, xy), window, w.lidar, w.unseen)\n','''lambda xy: open_floor(w, xy), window, w.lidar, w.unseen,
                             (shapely.union_all([g for g, _ in data["raised"]]), w.faces.brinks) if data.get("raised") else None)\n''')
