import re,sys
B=sys.argv[1]+'/pipeline/terrain3/'
def ed(f,*subs):
    s=open(B+f,encoding='utf-8',newline='').read(); crlf='\r\n' in s; s=s.replace('\r\n','\n')
    for a,b in subs:
        assert s.count(a)==1,(f,s.count(a),a[:80]); s=s.replace(a,b)
    open(B+f,'w',encoding='utf-8',newline='').write(s.replace('\n','\r\n') if crlf else s)
s=open(B+'corridors.py',encoding='utf-8',newline='').read(); crlf='\r\n' in s; s=s.replace('\r\n','\n')
i=s.index('def raised(data):'); j=s.index('def grounded(data, lidar=None):')
new='''def edged(a, whole, lines, tree):
    """height(xy) of a surface the survey has over the ground, from its surveyed edges, straight
    between them (NaN past them), or None where they do not span an area. The edges of its own
    level first, and of a surface's own kind; a wall's or a building's, or another level's (a
    parapet, a taller house at its side, the foot of its wall), only past what those reach."""
    rim, tiers = whole.boundary.buffer(0.1), ([], [], [])
    for k in tree.query(rim, predicate="intersects"):
        level, kind, p = lines[k]
        at = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]
        s = np.unique(np.r_[at, np.arange(0, at[-1], 1.0)])
        q = np.column_stack([np.interp(s, at, p[:, c]) for c in range(3)])
        tiers[2 if level != a["level"] else 0 if kind == "transport edge" else 1].append(q[shapely.intersects_xy(rim, *q[:, :2].T)])
    p = np.empty((0, 3))
    for more in tiers:
        more = np.vstack([np.empty((0, 3)), *more])
        p = np.vstack([p, more[~shapely.intersects_xy(shapely.multipoints(p[:, :2]).convex_hull.buffer(0.5), *more[:, :2].T)] if len(p) else more])
    if len(p) < 3:
        return None
    try:
        f, o = LinearNDInterpolator(p[:, :2] - p[0, :2], p[:, 2]), p[:1, :2]
    except QhullError:
        return None  # (All on one line: they say nothing of what is beside it.)
    return lambda xy: f(np.asarray(xy, float) - o)


def raised(data):
    """What the survey has one stands on over a building (a square, a street, a green on a survey
    building), each at the heights of its own surveyed edges (`edged`). LiDAR is not read there
    (`unread`): this is read in its place, by Faces (is there a wall at its edge?) and by the
    land. From the survey and the map, never LiDAR. Two lists:
    - [(outline, height(xy))]: where the ground is solid up to it. Not where something goes
      through the building under it at the ground's level (a survey road or track, a mapped street
      or track, a way under cover: `floored`): the ground there is the floor below.
    - [(outline, height(xy), kind)]: where the survey has a pavement or a cycleway on the ground
      under it (an arcade, a passage): both are floors (owner's E1), so it is a roof over that
      one, and the ground there is the floor below.
    The highest where there are more over each other. A part of it narrower than 2 m counts only
    with what is wider beside it."""
    tops = sorted(((a, polygon(a)) for a in data["areas"] if a["level"] > 0 and a["kind"] not in ("building", "rail", "bridge")), key=lambda q: -q[0]["level"])
    houses = shapely.union_all([polygon(a) for a in data["areas"] if a["kind"] == "building"])
    lines = [(l["level"], l["kind"], l["pts"][np.isfinite(l["pts"][:, 2])]) for l in data["lines"] if l["level"] > 0 and l["kind"] in EDGES]
    lines = [q for q in lines if len(q[2]) > 1]
    if not lines or not any(g.intersects(houses) for _, g in tops):
        return [], []
    ways = [(shapely.LineString(w["pts"][:, :2]), w["tags"]) for w in data["ways"] if len(w["pts"]) > 1 and
            (w["tags"].get("highway") or w["tags"].get("railway")) in DRIVEN | {"rail", "tram"} and w["tags"].get("area") != "yes"]
    lower = shapely.union_all([polygon(a) for a in data["areas"] if a["level"] == 0 and a["kind"] in ("road", "tram", "rail")] +
                              [g.intersection(houses).buffer(FOOTPRINT) for g, t in ways if not sunk(t) and layer(t) < 1 and g.intersects(houses)] + [floored(data)])
    paved = shapely.union_all([polygon(a) for a in data["areas"] if a["level"] == 0 and a["kind"] in ("pavement", "cycleway")]).buffer(-0.5).buffer(0.5)
    parts = lambda g, least: [r for r in shapely.get_parts(g) if r.geom_type == "Polygon" and r.area > least]
    tree, found, higher = STRtree([shapely.LineString(p[:, :2]) for *_, p in lines]), [], shapely.Polygon()
    for a, whole in tops:
        g = whole.intersection(houses).difference(shapely.union(lower, higher))
        height = edged(a, whole, lines, tree) if g.area > 0.05 else None
        if height is not None:
            higher = higher.union(whole)
            found.append((a, g, height))
    all_ = shapely.union_all([g.difference(paved) for _, g, _ in found], grid_size=0.001)
    wide = shapely.union_all(parts(all_.buffer(-1.0).buffer(1.0), 4))
    keep = shapely.union_all([r for r in parts(all_, 4) if r.intersection(wide).area > 1])
    shapely.prepare(keep)
    solid = [(shapely.union_all(p), f) for _, g, f in found for p in [parts(g.difference(paved).intersection(keep), 0.05)] if p]
    roofs = [(shapely.union_all(p), f, a["kind"]) for a, g, f in found for p in [parts(g.intersection(paved), 1)] if p]
    return solid, roofs


'''
s=s[:i]+new+s[j:]
a='"lows": lows(data), "raised": raised(data)}'
assert s.count(a)==1
s=s.replace('    data = {**data, "aloft": aloft(data), "decked": decked(data), '+a,'''    solid, slabs = raised(data)
    data = {**data, "aloft": aloft(data), "decked": decked(data), "lows": lows(data), "raised": solid, "slabs": slabs}''')
open(B+'corridors.py','w',encoding='utf-8',newline='').write(s.replace('\n','\r\n') if crlf else s)
ed('faces.py',
('''        cuts = [c.intersection(window) for c in cuts if''','''        # (And along what one stands on over a building, whatever lines are there: the ground
        # that is not on it, a building's front or what is past the building, is not its.)
        tops = data.get("raised", ())
        cuts += [s.boundary for s, _ in tops]
        cuts = [c.intersection(window) for c in cuts if'''),
('''        every, tops = np.column_stack([x.ravel(), y.ravel()]), data.get("raised", ())
''','''        every = np.column_stack([x.ravel(), y.ravel()])
'''),
('''        apart, join, unsure, blind = {}, [], [], []
        trees = [cKDTree(s[0]) if s else None for s in seen]
        for a, b, edge in pairs:
            if seen[a] is None or seen[b] is None:
                unsure.append((a, b, edge.length))
                continue
            steps = []
''','''        apart, join, unsure, blind = {}, [], [], []
        trees = [cKDTree(s[0]) if s else None for s in seen]
        # (What nobody sees and is not the inside of a building, or is a floor under what is on
        # one, is the open ground's that goes on into it, not of the roof beside it: `under`.)
        thin = [seen[k] is None and shapely.is_empty(shapely.buffer(atoms[k], -THIN)) for k in range(len(atoms))]
        roof, below = shapely.union_all([s for s, _ in tops]), shapely.union_all([s for s, *_ in data.get("slabs", ())])
        at_ = [g.representative_point() for g in atoms]
        up = shapely.intersects(roof, at_)
        low = ~up & [s is None for s in seen] & ~np.array(thin, bool) & (~shapely.intersects(houses, at_) | shapely.intersects(below, at_))
        under = []

        def differ(a, b, edge):
            """How much two patches differ, every 2 m along the line between them."""
            steps = []
'''),
)
s=open(B+'faces.py',encoding='utf-8',newline='').read(); s=s.replace('\r\n','\n')
a=s.index('            for part in shapely.get_parts(shapely.line_merge(edge)'); b=s.index('            # (Under a deck nobody saw a wall'); body=s[a:b].rstrip('\n')
s=s[:a]+body.replace('trees[k].query_ball_point(p, NEAR)','a_[0].query_ball_point(p, NEAR)').replace('for k in (a, b):','for a_ in (a, b):').replace('plane(seen[k][0][i], seen[k][1][i], p)','plane(a_[1][0][i], a_[1][1][i], p)')+'''
            return np.abs(steps)
        wall = lambda steps, edge: (steps > STEP).sum() * 2.0 >= min(2.0, edge.length) and (steps > STEP).mean() > 0.1
        for a, b, edge in pairs:
            if up[a] and low[b] or up[b] and low[a]:
                under.append((a, b, edge) if up[a] else (b, a, edge))
                apart.setdefault(a, set()).add(b), apart.setdefault(b, set()).add(a)
                continue
            if seen[a] is None or seen[b] is None:
                unsure.append((a, b, edge.length))
                continue
            steps = differ((trees[a], seen[a]), (trees[b], seen[b]), edge)
'''+s[b:]
s=s.replace('''            if not steps:
                blind.append((a, b))
                continue
            steps = np.abs(steps)
            if (steps > STEP).sum() * 2.0 >= min(2.0, edge.length) and (steps > STEP).mean() > 0.1:
''','''            if not len(steps):
                blind.append((a, b))
                continue
            if wall(steps, edge):
''')
q='''        thin = [seen[k] is None and shapely.is_empty(shapely.buffer(atoms[k], -THIN)) for k in range(len(atoms))]
'''
assert s.count(q)==2
k=s.rindex(q); s=s[:k]+s[k+len(q):]
q='''        for a, b in blind:
            merge(a, b)
'''
assert s.count(q)==1
s=s.replace(q,q+'''        # (That ground is one with the roof beside it after all where it is as high there, or
        # where nothing at all says how high it is: neither what it goes on from, nor a line of
        # its own that is lower.)
        for a, b, _ in under:
            apart[a].discard(b), apart[b].discard(a)
        lines = np.vstack([np.empty((0, 3)), *(l["pts"] for l in data["lines"] if l["level"] == 0 and l["kind"] in LINES)])
        for a, b, edge in under:
            have = [seen[m] for m in members[find(b)] if seen[m]]
            if have:
                have = np.vstack([p for p, _ in have]), np.concatenate([h for _, h in have])
                steps = differ((trees[a], seen[a]), (cKDTree(have[0]), have), edge) if seen[a] else ()
                same = len(steps) and not wall(steps, edge)
            else:
                p = lines[shapely.intersects_xy(atoms[b].buffer(0.1), *lines[:, :2].T) & np.isfinite(lines[:, 2])]
                same = not len(p) or not seen[a] or np.median(p[:, 2]) > np.median(seen[a][1]) - STEP
            if not same:
                apart.setdefault(a, set()).add(b), apart.setdefault(b, set()).add(a)
            else:
                merge(a, b)
''')
open(B+'faces.py','w',encoding='utf-8',newline='').write(s.replace('\n','\r\n'))
ed('ground.py',
('houses=None, pins=(), sheer=None, benches=None):','houses=None, pins=(), sheer=None, benches=None, brinks=None):'),
('''        self.sheer = sheer if benches is None''','''        self.brinks = brinks if brinks is not None else shapely.LineString()
        self.sheer = sheer if benches is None'''),
('''the land there is no face."""''','''the land there is no face. `brinks`: the walls at the edge of what one stands on over a
        building (`corridors.raised`), where both sides' heights are told (`patches`)."""'''),
('''        if walls is not None and not walls.is_empty:
            clear = good''','''        if patch and len(lines) and not self.brinks.is_empty:
            # (A line there is the wall's top or its foot: never both sides' height.)
            k = np.flatnonzero(shapely.dwithin(self.brinks, shapely.points(lines[:, :2]), 0.3))
            lines = np.delete(lines, k[np.abs(patch(lines[k, :2]) - lines[k, 2]) > 1.0], axis=0)
        if walls is not None and not walls.is_empty:
            clear = good'''))
ed('fill.py',
('dark.difference(faces.brinks.buffer(0.3))','dark'),
("w.data[\"ways\"]","w.data[\"ways\"]") if False else ('if v["tags"].get("highway") in C.WALKED and len(v["pts"]) > 1]))\n    w.face_tree','if v["tags"].get("highway") in C.WALKED and len(v["pts"]) > 1]), brinks=faces.brinks)\n    w.face_tree'),
('''    over = shapely.union_all([shapely.union_all([p for _, p in decks]).buffer(1.5), aloft])  # (all of them, drawn or not)
''','''    built = shapely.union_all([p for _, p in decks])
    over = shapely.union_all([built.buffer(1.5), aloft])  # (all of them, drawn or not)
    # (The roof one stands on over an arcade or a passage, but where a street's deck is.)
    w.slabs = [(Slab(f"slab/{k}", f, kind), q) for k, (g, f, kind) in enumerate(data.get("slabs", ())) for q in [g.difference(built).intersection(window)] if q.area > 0.05]
'''),
('for s, p in decks], faces.walls','for s, p in decks + w.slabs], faces.walls'),
('''def land(w):
    """The fifth''','''class Slab:
    """What one stands on over a building with a floor of the survey's under it
    (`corridors.raised`), at the heights of its own surveyed edges; past them as at the nearest
    point that has one."""
    depth = CRUST

    def __init__(self, name, height, kind):
        self.name, self.height, self.kind = name, height, "asphalt" if kind == "road" else "grass" if kind == "green" else "paving"

    def at(self, xy):
        xy = np.asarray(xy, float)
        z = self.height(xy)
        k = ~np.isfinite(z)
        if k.any():
            p = self.height.edge
            z[k] = p[cKDTree(p[:, :2]).query(xy[k])[1], 2]
        return z


def land(w):
    """The fifth'''),
('''    w.regions, w.underneath, w.decked = regions, underneath, over
''','''    w.regions, w.underneath, w.decked = regions, underneath, over
    # (What one stands on over a building is no deck to a path that climbs to it.)
    if data.get("raised"):
        w.decked = built.buffer(1.5).union(aloft.difference(shapely.union_all([g for g, _ in data["raised"]])))
'''),
('for _, p in ground + decks + covered + beside + own] +','for _, p in ground + decks + covered + beside + own + w.slabs] +'),
('**layers(decks)}\n','**layers(decks), **{s.name: 1 for s, _ in w.slabs}}\n'),
('''    on_ground, on_deck, in_cover, by_track, in_lane = owners(ground), owners(decks),''','''    slab = owners(w.slabs)
    on_ground, on_deck, in_cover, by_track, in_lane = owners(ground), owners(decks),'''),
('''        spaces.append((lo, tag, None, ""))
        return spaces
''','''        if slab[k]:
            # (The survey has both floors, this one and the one under it. One with no room to
            # stand in is none: solid; and a street that is up here already is what is here.)
            d = slab[k][0]
            top = d.at(xy)
            if (top - d.depth - lo).min() >= F.HEAD:
                spaces.append((lo, tag, top - d.depth, f"deck/{d.name}"))
                lo, tag = top, (d.name, d.kind, r.levels[d.name])
            elif s is None:
                lo, tag = np.maximum(lo, top), (tag[0], d.kind, tag[2])
        spaces.append((lo, tag, None, ""))
        return spaces
'''))
ed('afoot.py',('''                        step, p = 1.5, w["pts"][k, :2]
                        if front is not None and w["tags"]["highway"] != "steps" and shapely.intersects_xy(front[0], *p):
                            x = shapely.get_coordinates(front[1].intersection(shapely.LineString([p, p + u])))
                            step += float(np.hypot(*(x - p).T).max()) if len(x) else 0.0
                        out.append(p + u * min(step / long_, 1))
''','''                        p = w["pts"][k, :2]
                        far = p + u * min(1.5 / long_, 1)
                        if front is not None and w["tags"]["highway"] != "steps" and shapely.intersects_xy(front[0], *p):
                            # (However far behind the wall it sets off: along all of it.)
                            line = shapely.LineString(w["pts"][k:, :2] if k2 > k else w["pts"][k::-1, :2])
                            x = shapely.line_locate_point(line, shapely.points(shapely.get_coordinates(front[1].intersection(line))))
                            if len(x):
                                far = shapely.get_coordinates(shapely.line_interpolate_point(line, x.min() + 1.5))[0]
                        out.append(far)
'''))
ed('fill.py',('for g, _ in data["raised"]]), w.faces.brinks) if data.get("raised")','for g, _ in data["raised"]]), w.faces.brinks) if data.get("raised")'))
