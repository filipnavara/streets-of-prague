"""The railway's tunnels: OSM's railway=rail ways tagged tunnel=yes, as tunnel levels with
their tracks on the floor (structures.build).

The tiles lay no track in a railway tunnel (osm_area.py leaves those ways out of their
rails), and until December 2026 the terrain didn't know of one either: at Vysočany two
tracks leave a railway deck at 206 m through tunnels under the main line's embankment
(212-213 m), come out into a cutting at 205.5 m and run 30 m onto a bridge at 206 m, and
the game drew nothing between the two decks, so both ended in mid-air.

The ways come from the extract of OSM's tracks that di_tracks keeps (`di_tracks.SOURCE`),
with their nodes moved as di_tracks moves them, so a tunnel's ends are the very points
where the tiles' rails stop. A tunnel's end is a portal where a railway out of the tunnel
meets it (`grade`). Its height (`end_height`) is that of the track it runs on into, read
along that track (`OUT` metres of it, to where it goes onto a bridge): on a railway
bridge's deck (a piece with tracks: structures.pieces), the deck's height there; on the
ground, the cutting's floor, where the ground along the track first comes within `FLOOR`
of the lowest it is (the terrain model's slope over a mouth reaches several metres out of
it, and the lowest ground round the portal, as a road tunnel's is read, was the street
under Vysočany's deck, 2-7 m under it). Between its ends a tunnel runs evenly, joined up
where its tracks meet inside (`profiles`).
"""
import subprocess

import numpy as np
import shapely
import shapely.ops
from pyproj import Transformer
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from shapely import STRtree
from shapely.geometry import LineString

# m: a bore's floor. One track is drawn along each way, whatever its tracks=* says (37136403
# at Vysočany says 2, and runs 5 m from its neighbour's bore at the north portal).
WIDTH = 5.0
OUT = 40.0  # m along the track out of a portal that its height is read from
FLOOR = 0.5  # m: the portal is at the first ground along the track this near the cutting's floor
BACK = 1.0  # m: ground coming back up to this near the portal's after the lowest is a dip (floor_at)
GRADE = 0.035  # the steepest a railway climbs: a portal is within this of a deck further on
AT = 1.5  # m: a railway's end this close to a portal runs on out of it
ON_DECK = 1.0  # m: a point this close to a stretch of track on a bridge is on it
DECK_JOIN = 10.0  # m: a tunnel carried out to this near a deck runs on to the deck (extend)
DECK_ALONG = 4.0  # m: on a deck this far along is on it, not passing under a bridge
DECK_NEAR = 6.0  # m: a deck this near the portal along the track is what the tunnel comes out onto
MOUTH = 8.0  # m: portals this close are one mouth, at one height (one_mouth)
LOOK = 40.0  # m out of a portal that the cutting's floor is looked for (extend)
DEEP = 2.0  # m: the ground at the portal over that floor, for the tunnel to be carried out to it
FLOOR_OUT = 1.0  # m: carried out to where the ground comes within this of the floor


def _opl(path):
    return subprocess.run(["osmium", "cat", "-f", "opl,add_metadata=false", str(path)],
                          check=True, capture_output=True, text=True, encoding="utf-8").stdout


def parse(opl, kind="rail", retained=()):
    """The requested railway ways in an OPL dump: ({node: (lon, lat)}, [(way id, tags, nodes)])."""
    nodes, ways = {}, []
    for line in opl.splitlines():
        head, *fields = line.split(" ")
        f = {x[0]: x[1:] for x in fields if x}
        if head[0] == "n":
            nodes[int(head[1:])] = (float(f["x"]), float(f["y"]))
        elif head[0] == "w":
            tags = dict(t.split("=", 1) for t in f.get("T", "").split(",") if "=" in t)
            if tags.get("railway") != kind and not (kind == "rail" and int(head[1:]) in retained):
                continue
            ways.append((int(head[1:]), tags, [int(n[1:]) for n in f.get("N", "").split(",") if n]))
    return nodes, ways


def is_tunnel(tags):
    """A railway in a tunnel: tunnel=yes (not a passage through a station's hall or a roof
    over the track, building_passage and covered, which are on the ground)."""
    return tags.get("tunnel") == "yes"


def tunnel_ways(nodes, ways, to_local, bbox=None, moves=None):
    """The railway tunnels as structure ways ({id, kind, layer, hw, w, pts, nodes, grade,
    on_ground, rail}, as structures.structure_ways gives the streets'), `grade` true at a
    node an open railway shares. `to_local(lon, lat)`: into the area's metres; `bbox`:
    (west, south, east, north), the ways touching it; `moves`: di_tracks.moved()."""
    import di_tracks
    moves = moves or {}
    open_nodes = {n for _, tags, nds in ways if not is_tunnel(tags) for n in nds}
    out = []
    for wid, tags, nds in ways:
        if not is_tunnel(tags):
            continue
        nds = [n for n in nds if n in nodes]
        if len(nds) < 2:
            continue
        lonlat = [moves.get(di_tracks.key(*nodes[n]), nodes[n]) for n in nds]
        if bbox is not None:
            w, s, e, n_ = bbox
            if not any(w <= lo <= e and s <= la <= n_ for lo, la in lonlat):
                continue
        xs, ys = to_local(*np.array(lonlat).T)
        try:
            layer = int(float(tags.get("layer", "")))
            mapped_layer = layer
        except ValueError:
            layer, mapped_layer = -1, None
        out.append({
            "id": wid, "kind": "tunnel", "layer": layer, "mapped_layer": mapped_layer, "hw": "rail", "rail": True,
            "w": WIDTH,
            "pts": [[round(float(x), 2), round(float(y), 2)] for x, y in zip(xs, ys)], "nodes": nds,
            "grade": [n in open_nodes for n in nds], "on_ground": [n in open_nodes for n in nds],
            **({"name": tags["name"].replace("%20%", " ")} if tags.get("name") else {}),
        })
    return out


def bridge_lines(nodes, ways, to_local, bbox=None, moves=None):
    """The railway's own bridges (railway=rail ways tagged bridge=*), as LineStrings in the
    area's metres: where a track out of a portal runs onto a deck (extend)."""
    import di_tracks
    moves = moves or {}
    out = []
    for _, tags, nds in ways:
        if tags.get("bridge") in (None, "no") or is_tunnel(tags):
            continue
        lonlat = [moves.get(di_tracks.key(*nodes[n]), nodes[n]) for n in nds if n in nodes]
        if len(lonlat) < 2:
            continue
        if bbox is not None and not any(bbox[0] <= lo <= bbox[2] and bbox[1] <= la <= bbox[3] for lo, la in lonlat):
            continue
        xs, ys = to_local(*np.array(lonlat).T)
        out.append(LineString(np.column_stack([xs, ys])))
    return out


def load(crs, bbox=None, bridges=False, kind="rail"):
    """tunnel_ways from di_tracks' extract, in the local metres of `crs`; [] without it.
    With `bridges`, (tunnel ways, bridge_lines)."""
    import di_tracks
    if not di_tracks.SOURCE.exists():
        return ([], []) if bridges else []
    nodes, ways = parse(_opl(di_tracks.SOURCE), kind, di_tracks.retained() if kind == "rail" else ())
    to_local = Transformer.from_crs(4326, crs, always_xy=True).transform
    moves = di_tracks.moved()
    tunnels = tunnel_ways(nodes, ways, to_local, bbox, moves)
    return (tunnels, bridge_lines(nodes, ways, to_local, bbox, moves)) if bridges else tunnels


def source_paths():
    import di_tracks
    return [p for p in (di_tracks.SOURCE, di_tracks.MOVES) if p.exists()]


def outward(lines, tree, x, y):
    """The open railway running on out of a portal at (x, y): a LineString starting there,
    or None. `lines`: the railway's lines, joined up; `tree`: their STRtree."""
    if tree is None:
        return None
    p = shapely.Point(x, y)
    best = None
    for k in tree.query(p, predicate="dwithin", distance=AT):
        line = lines[k]
        for start in (True, False):
            end = line.coords[0] if start else line.coords[-1]
            d = np.hypot(end[0] - x, end[1] - y)
            if d <= AT and (best is None or d < best[0]):
                best = (d, line if start else LineString(line.coords[::-1]))
        if best is None:
            # (Through the portal's point: the railway there runs on past it both ways.)
            s = line.project(p)
            if line.distance(p) <= AT and 0 < s < line.length:
                best = (line.distance(p), shapely.ops.substring(line, s, line.length))
    return None if best is None else best[1]


def extend(ways, lines, ground, bridges=()):
    """Each railway tunnel way carried out of its portals over the terrain model's slope, in
    place (the rule: DEEP), with `out` ({0, -1: the open track on out of that end, as
    coordinates}) for end_height. `lines`: the railway's open lines; `ground(xs, ys)`: the
    terrain; `bridges`: the railway's bridges (bridge_lines), where a track out of a portal
    is on a deck. Not any bridge's outline: the magistrála's viaduct over Hlavní nádraží's
    throat stopped the tunnels there at their portals, with the hill over their mouths
    reaching 10 m out, and the station's tracks were carried 12 m up to it."""
    import shapely.ops
    lines = [LineString(g) if not isinstance(g, LineString) else g for g in lines]
    merged = shapely.line_merge(shapely.union_all(lines)) if lines else None
    lines = [g for g in shapely.get_parts(merged) if g.geom_type == "LineString"] if merged is not None else []
    tree = STRtree(lines) if lines else None
    decks = [b.buffer(ON_DECK) for b in bridges if not b.is_empty]
    deck_tree = STRtree(decks) if decks else None
    longer = 0.0
    for w in ways:
        w["out"] = {}
        for end in (0, -1):
            if not w["grade"][end]:
                continue
            track = outward(lines, tree, *w["pts"][end])
            if track is None:
                continue
            # (Straight onto a deck: dtm_heights' face there can't read the track's height
            # off the ground in front, which is the street under the bridge.)
            if deck_tree is not None:
                near = shapely.line_interpolate_point(track, np.arange(0.0, min(DECK_NEAR, track.length) + 0.25, 1.0))
                if len(deck_tree.query(near, predicate="within")[0]):
                    w.setdefault("deck_end", {})[end] = True
            cut = buried(track, ground, deck_tree)
            # Onto a deck a few metres on: the tunnel runs to the deck. Libeň's longer
            # bore, carried out 20 m to its cutting, stopped 8 m short of its bridge over Na Žertvách, the
            # next line's abutment 7 m over the track beside it: the lattice has no room
            # for an open track that short, and it ran through the bank to the deck.
            # (A deck the track stays on, not a bridge crossing over it.)
            if deck_tree is not None and cut > 0:
                fine = np.arange(0.0, min(cut + DECK_JOIN + DECK_ALONG, track.length) + 0.1, 0.25)
                on = np.zeros(len(fine), dtype=bool)
                on[deck_tree.query(shapely.line_interpolate_point(track, fine), predicate="within")[0]] = True
                first = int(np.argmax(on)) if on.any() else None
                if first is not None and cut <= fine[first] <= cut + DECK_JOIN and on[first:first + int(DECK_ALONG / 0.25)].all() \
                        and len(on) >= first + int(DECK_ALONG / 0.25):
                    cut = float(fine[first])
                    w.setdefault("deck_end", {})[end] = True
            if cut > 0:
                part = shapely.ops.substring(track, 0.0, cut)
                new = [[round(x, 2), round(y, 2)] for x, y in list(part.coords)[1:]]
                ids = [-(abs(w["id"]) * 1000 + (1 if end == 0 else 500) + k) for k in range(len(new))]
                if end == 0:
                    w["pts"] = new[::-1] + w["pts"]
                    w["nodes"] = ids[::-1] + w["nodes"]
                    w["grade"] = [True] + [False] * len(new) + w["grade"][1:]
                else:
                    w["pts"] = w["pts"] + new
                    w["nodes"] = w["nodes"] + ids
                    w["grade"] = w["grade"][:-1] + [False] * len(new) + [True]
                w["on_ground"] = list(w["grade"])
                w.setdefault("carried_out", {})[end] = round(cut, 1)
                track = shapely.ops.substring(track, cut, track.length)
                longer += cut
            if track.length > 0:
                w["out"][end] = [list(c) for c in track.coords]
    return longer


def floor_at(z):
    """The cutting's floor along a track out of a portal (`z`, the ground a metre apart): the
    lowest point, unless the ground comes back up to within BACK of the portal's after it,
    a dip and not a cutting (a street passing under the line, 30 m out of the Vítkov
    tunnels' west portals: their floor came out 3 m under the track), where it's the
    portal's own. An index into `z`, or None."""
    if not np.isfinite(z).any() or not np.isfinite(z[0]):
        return None
    low = int(np.nanargmin(z))
    if low > 0 and np.nanmax(z[low:]) >= z[0] - BACK:
        return 0
    return low


def buried(track, ground, deck_tree=None):
    """How far a railway out of a portal (a LineString starting there) lies on the terrain
    model's slope over the tunnel's mouth: to where the ground comes within FLOOR_OUT of the
    cutting's floor (floor_at), if the ground at the portal stands DEEP or more over that,
    within LOOK of the portal and not onto a bridge. 0 where the track comes out onto the
    cutting's floor."""
    s = np.arange(0.0, min(LOOK, track.length) + 0.25, 1.0)
    xy = shapely.get_coordinates(shapely.line_interpolate_point(track, s))
    if deck_tree is not None:
        hit = np.zeros(len(s), dtype=bool)
        k, _ = deck_tree.query(shapely.points(xy), predicate="within")
        hit[k] = True
        if hit.any():
            xy, s = xy[:int(np.argmax(hit))], s[:int(np.argmax(hit))]
    if len(s) < 3:
        return 0.0
    z = np.asarray(ground(xy[:, 0], xy[:, 1]), dtype=float)
    if not np.isfinite(z[0]):
        return 0.0
    low = floor_at(z)
    if not low or z[0] - z[low] < DEEP:
        return 0.0
    # (Past the last point on the way to the floor still over it: the lattice at a cutting's
    # end is uneven, and a dip before a hump left the track's end on it.)
    over = np.flatnonzero(z[:low + 1] > z[low] + FLOOR_OUT)
    return float(s[over[-1] + 1]) if len(over) else 0.0


def end_height(track, ground, deck_at=None):
    """A portal's height from the track running on out of it (outward's LineString, or
    None): (height, how it was found) or (None, None) where nothing says. `ground(xs, ys)`:
    the terrain; `deck_at(xs, ys)`: the height of a railway bridge's deck carrying the track
    at each point, NaN off them. On a deck within DECK_NEAR, the deck's height; else the
    cutting's floor (floor_at), within GRADE of a deck the track runs onto further on."""
    if track is None or track.length < 1:
        return None, None
    s = np.arange(0.0, min(OUT, track.length) + 0.25, 1.0)
    xy = shapely.get_coordinates(shapely.line_interpolate_point(track, s))
    deck = None
    if deck_at is not None:
        on = deck_at(xy[:, 0], xy[:, 1])
        hit = np.flatnonzero(np.isfinite(on))
        if len(hit) and s[hit[0]] <= DECK_NEAR:
            return float(on[hit[0]]), "deck"
        if len(hit):
            deck = (float(s[hit[0]]), float(on[hit[0]]))
            xy, s = xy[:hit[0]], s[:hit[0]]
    if not len(s):
        return None, None
    z = np.asarray(ground(xy[:, 0], xy[:, 1]), dtype=float)
    low = floor_at(z)
    if low is None:
        return (deck[1], "deck") if deck else (None, None)
    # (The first ground near the floor: a track going on down the valley from the portal at
    # 2 % has its lowest point 40 m on.)
    h = float(z[int(np.flatnonzero(z[:low + 1] <= z[low] + FLOOR)[0])])
    if deck is not None:
        h = float(np.clip(h, deck[1] - GRADE * deck[0], deck[1] + GRADE * deck[0]))
    return h, "ground"


def one_mouth(found, at):
    """The portals' heights ({node: height}) from end_height's ({node: (height, how)}), the
    portals within MOUTH of each other (`at`: {node: (x, y)}) at one height: the tracks
    through one bore come out of one mouth. Two tracks 4 m apart in a Vítkov tunnel took
    portals 2 m apart in height, and the level's 4 m lattice, which can't hold them apart,
    laid each in a saw-tooth. A deck's height if one of them comes out onto a deck, else
    their middle."""
    nodes = [n for n in found if n in at]
    parent = {n: n for n in nodes}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for i, a in enumerate(nodes):
        for b in nodes[i + 1:]:
            if np.hypot(at[a][0] - at[b][0], at[a][1] - at[b][1]) <= MOUTH:
                parent[find(a)] = find(b)
    groups = {}
    for n in nodes:
        groups.setdefault(find(n), []).append(n)
    out = {n: h for n, (h, _) in found.items()}
    for members in groups.values():
        decks = [found[n][0] for n in members if found[n][1] == "deck"]
        h = float(np.mean(decks)) if decks else float(np.median([found[n][0] for n in members]))
        out.update({n: h for n in members})
    return out


def profiles(ways, fixed):
    """Heights along each way (structures' profiles: cumulative metres along it, heights at
    its points), even along the tracks between the known ends `fixed` ({node: height}) and
    continuous where tracks meet; a set of ways with one known end is level at it. A way
    whose tracks reach no known end gets None."""
    index, xy = {}, []
    for w in ways:
        for n, p in zip(w["nodes"], w["pts"]):
            if n not in index:
                index[n] = len(xy)
                xy.append(p)
    n = len(xy)
    rows, cols, vals = [], [], []
    for w in ways:
        for a, b, pa, pb in zip(w["nodes"], w["nodes"][1:], w["pts"], w["pts"][1:]):
            i, j = index[a], index[b]
            if i == j:
                continue
            g = 1.0 / max(np.hypot(pb[0] - pa[0], pb[1] - pa[1]), 0.05)
            rows += [i, j, i, j]
            cols += [j, i, i, j]
            vals += [-g, -g, g, g]
    L = coo_matrix((vals, (rows, cols)), shape=(n, n)).tocsr()
    known = np.zeros(n, dtype=bool)
    h = np.full(n, np.nan)
    for node, height in fixed.items():
        if node in index and height is not None and np.isfinite(height):
            known[index[node]] = True
            h[index[node]] = height
    # Which nodes reach a known one (the components of the tracks' graph).
    from scipy.sparse.csgraph import connected_components
    _, comp = connected_components(L != 0, directed=False)
    reached = set(comp[known])
    free = np.array([not known[i] and comp[i] in reached for i in range(n)])
    if free.any():
        A = L[free][:, free]
        b = -L[free][:, known] @ h[known]
        h[free] = spsolve(A.tocsc(), b) if A.shape[0] > 1 else b / A.toarray()[0, 0]
    out = []
    for w in ways:
        hs = np.array([h[index[n]] for n in w["nodes"]])
        if not np.isfinite(hs).all():
            out.append(None)
            continue
        pts = np.asarray(w["pts"], dtype=float)
        s = np.r_[0.0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
        out.append((s, hs))
    return out


def tram_passages(ways, pieces, ground):
    """Match portal-to-portal trams omitted from the ground layer by osm_area.
    Where just one of two parallel tracks is also a highway, give both its bore.
    Elsewhere require a deck over a continuous street before laying surface rails.
    """
    axes = {w["id"]: (w, LineString(w["pts"])) for w in ways if w["grade"][0] and w["grade"][-1]}
    if not axes:
        return []
    bores = {i: p for p in pieces if p.kind == "tunnel" for i in p.members if i in axes}
    result = []
    used = set()
    for wid, piece in bores.items():
        w, line = axes[wid]
        for j, (v, other) in axes.items():
            if j in bores or j in used or v["layer"] != w["layer"] or line.hausdorff_distance(other) > WIDTH:
                continue
            if line.project(shapely.Point(other.coords[0])) > line.length / 2:
                other = other.reverse()
            if shared_tram_floor(piece, line, other, ground):
                result.extend([(w, piece), (v, piece)])
                used.add(j)
                break

    decks = [p for p in pieces if p.kind == "bridge"]
    tree = STRtree([p.shape for p in decks])
    for wid, (w, line) in axes.items():
        if wid in bores or wid in used or not line.length:
            continue
        s = np.linspace(0, line.length, 1 + int(np.ceil(line.length / 2)))
        xy = shapely.get_coordinates(shapely.line_interpolate_point(line, s))
        h = ground(*xy.T)
        # Allow survey noise at the abutments, but never follow a rise onto the roof.
        if not np.isfinite(h).all() or np.max(abs(h - np.interp(s, [0, line.length], h[[0, -1]]))) > 2:
            continue
        for i in tree.query(line, predicate="intersects"):
            deck = decks[i]
            on = shapely.contains_xy(deck.shape, *xy.T)
            if on.mean() >= .5 and np.all(deck.height(*xy[on].T) > h[on] + 3.5):
                result.append((w, None))
                break
    return result


def shared_tram_floor(piece, line, other, ground):
    """One curved floor, wide enough for both tracks, meeting the open street
    at each end. Limit the descent to the solved mid-bore height to 7%."""
    u = np.linspace(0, 1, 1 + 2 * max(1, int(np.ceil(line.length / 8))))
    a, b = [shapely.get_coordinates(shapely.line_interpolate_point(axis, u, normalized=True))
            for axis in (line, other)]
    if np.max(np.linalg.norm(a - b, axis=1)) > WIDTH:
        return False
    centre = LineString((a + b) / 2)
    ends = ground(*np.array([centre.coords[0], centre.coords[-1]]).T)
    mid = piece.height(*a[[len(u) // 2]].T)[0]
    if not np.isfinite([*ends, mid]).all() or abs(ends[1] - ends[0]) > .07 * centre.length:
        return False
    half = centre.length / 2
    floor = max(mid, max(ends) - .07 * half)
    piece.shape = shapely.union_all([axis.buffer(WIDTH / 2, cap_style="flat") for axis in (line, other)])
    piece.height = lambda x, y: np.interp(shapely.line_locate_point(centre, shapely.points(x, y)),
                                          [0, half, centre.length], [ends[0], floor, ends[1]])
    return True
