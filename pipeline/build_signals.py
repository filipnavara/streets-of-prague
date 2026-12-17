"""Traffic lights at junctions, from the technical map's surveyed poles (ipr_utility.py, run
first), matched to the car network of the streets layer (build_tiles.py first).

    uv run build_signals.py praha     # → public/data/praha_now/signals.json

Every surveyed pole is a light, standing where the map has it. One that isn't a crossing's
(below) belongs to the street into a junction whose centre line it is nearest to (within POLE_REACH, on the right of it, up to
POLE_BEFORE before the junction) and faces the traffic coming along that street; the cars
stop at the nearest pole of the street, or, where it stands on the junction itself, short of
the streets crossing there. Poles no street claims are left out, and so are junctions with
too few poles (below). A street into such a junction with no pole of its own has no light
(the survey has none there), unless a crossing with lights runs over it just before the
junction: the pole on its right at that crossing carries the cars' light too (Lípová into
Ječná, a single pole by the zebra for both). OSM's traffic_signals nodes are not used:
they are not reliable.

The map gives a pole's place only, not what kind of light it is or which way it faces.
A pole at an end of a zebra crossing (the ground layer's crossings, met with the streets'
centre lines; beside it along the street, at its kerb) is the pedestrians' light, facing
across to the crossing's other end; the cars' lights stand further back, before the stop
line. A node where a two-way street only parts into its two one-way carriageways is no
junction: a pole on the carriageway beyond it belongs to the junction that one runs into
(Vinohradská: the light, its cyclists' box and its zebra are 20 m on, at Legerova), and
the cars stop there. A crossing's light belongs to the junction within WALK_NEAR of it and is green
while the street it crosses has red; the cars stop before it. Crossings with lights and
no such junction (a crossing of their own) are left out. A junction has lights with
MIN_POLES poles, at least one a car's, or with lights at crossings over two of its
streets.

Junction nodes whose lights are close together (a crossing of two dual carriageways
is four nodes) are one junction with one cycle. Its streets get the green in two
phases by the way they run: along the most important street, and across it. Where
all of them run the same way, the second phase is the pedestrians'.

signals.json: {"junctions": [[green0, green1, offset], ...] (seconds; a cycle runs
green0, amber, all red, green1, amber, all red from its offset), "edges": {edge id:
[metres before the edge's end where cars stop, junction, phase, then the x and y of each of
its surveyed poles]}, "walk": {edge id: [junction, phase, x, y, the way it faces in
degrees anticlockwise from east, then the same for the next light] for the crossings'
lights over that edge}, "boxes": {edge id: metres}}: where the street has a cyclists' box
(OSM's `cycleway=asl`, from traffic-signs.json: run build_traffic_signs.py first) within
BOX_NEAR of where its cars stop, heading its way, they stop BOX m further back and the
box lies between (src/laneArrows.ts paints it), or where it's mapped, where that's more than
BOX_MOVE further on (not on a crossing); not where that would put the cars' stop
off the street's own stretch. src/signals.ts reads it.
"""

import json
import math
import random
import sys

from shapely import STRtree
from shapely.geometry import LineString, Point

import layers
from osm_area import OUT

ALONG = math.radians(35)  # a street within this of another at a junction carries it on
FIT = 2.0  # how far from a piece's start its stop may stand (m)
POLE_REACH = 14.0  # how far off a street's centre line a light's surveyed pole may be (m)
POLE_BEFORE = 40.0  # how far before its junction (m)
MIN_POLES = 2  # the fewest poles at a junction for it to have lights
# A pole at an end of a zebra crossing (as far along the street from its middle, as far
# in from the kerb towards the centre line, as far out over the pavement) is its light.
WALK_ALONG, WALK_IN, WALK_OUT = 2.5, 2.5, 4.0
ZEBRA = 3.0  # how far before a crossing's middle line cars stop (m)
BOX = 4.0  # how deep a cyclists' box is (m)
BOX_NEAR = 12.0  # how far from where the cars stop the box's mapped point may be (m)
BOX_MOVE = 5.0  # how far on from there it may be before the box is put where it's mapped (m)
WALK_NEAR = 30.0  # how far from a junction a crossing with lights is that junction's (m)
CLUSTER = 40.0  # junction nodes with lights this close work together (m)
RANK = ["motorway", "trunk", "primary", "secondary", "tertiary", "motorway_link", "trunk_link", "primary_link",
        "secondary_link", "tertiary_link", "unclassified", "residential", "living_street", "service"]


def drive_edges(area: str, meta: dict):
    edges = {}
    for ci, cj in layers.chunks(meta):
        for t in layers.read_chunk(area, "streets", ci, cj)["tiles"].values():
            for e in t["drive"]:
                edges.setdefault(e["id"], e)
    return list(edges.values())


def crossing_ends(area: str, meta: dict, edges: list, lines: list):
    """Where the zebra crossings (the ground layer's, OSM's lines) cross the car network's
    centre lines: the point, the street's way there and its kerbs, right and left
    (surveyed, or half its width), the edge, and how far along it from each end."""
    pieces = []
    for ci, cj in layers.chunks(meta):
        for t in layers.read_chunk(area, "ground", ci, cj)["tiles"].values():
            pieces += [LineString(c) for c in t.get("crossings", []) if len(c) > 1]
    ok = [k for k, e in enumerate(edges) if not e.get("tunnel") and not e.get("bridge")]
    tree = STRtree([lines[k] for k in ok])
    out, seen = [], set()
    for piece in pieces:
        for j in tree.query(piece, predicate="intersects"):
            k = ok[j]
            x = piece.intersection(lines[k])
            for p in getattr(x, "geoms", [x]):
                key = (k, round(p.x / 2), round(p.y / 2))  # (a crossing cut by a tile's edge)
                if p.geom_type != "Point" or key in seen:
                    continue
                seen.add(key)
                line, e = lines[k], edges[k]
                s = line.project(p)
                h = heading(line, min(line.length, s + 1.5))
                kerb = e.get("kerb") or [e["width"] / 2] * 2
                out.append({"at": (p.x, p.y), "r": (math.cos(h), math.sin(h)), "kerb": kerb, "k": k,
                            "to_u": s, "to_v": line.length - s})
    return out


def heading(line: LineString, s: float):
    a, b = line.interpolate(max(0.0, s - 4)), line.interpolate(min(line.length, s + 1))
    return math.atan2(b.y - a.y, b.x - a.x)


def build(area: str):
    meta = layers.read_meta(area)
    if not meta:
        raise SystemExit(f"{area}: run build_tiles.py {area} first")
    edges = drive_edges(area, meta)
    lines = [LineString(e["pts"]) for e in edges]
    # Junctions: nodes where three or more streets meet.
    near = {}
    for e in edges:
        near.setdefault(e["u"], set()).add(e["v"])
        near.setdefault(e["v"], set()).add(e["u"])
    into, out_of = {}, {}
    for k, e in enumerate(edges):
        into.setdefault(e["v"], []).append(k)
        out_of.setdefault(e["u"], []).append(k)

    def split(n):
        """Whether node n is where a two-way street parts into its two one-way carriageways
        (Vinohradská at its node 524680898, short of Legerova): one street both ways, one
        only in, one only out, nothing else. That's no junction: the junction is further on."""
        if len(near[n]) != 3:
            return False
        ins = {edges[k]["u"] for k in into.get(n, [])}
        outs = {edges[k]["v"] for k in out_of.get(n, [])}
        if not (len(ins & outs) == 1 and len(ins - outs) == 1 and len(outs - ins) == 1):
            return False
        # Both carriageways go on the same way, away from the two-way street (a one-way
        # street with a two-way one into its side is a junction: in and out run on opposite).
        both, = ins & outs
        lead = lambda w: next(heading(lines[k], 0.0) for k in out_of[n] if edges[k]["v"] == w)
        back = next(heading(lines[k], lines[k].length) + math.pi for k in into[n] if edges[k]["u"] in ins - outs)
        gap = lambda a, b: abs(math.remainder(a - b, 2 * math.pi))
        out, street = lead(next(iter(outs - ins))), lead(both)
        return gap(out, back) < 1.2 and gap(out, street) > 2.0 and gap(back, street) > 2.0

    def junction(n):
        return len(near[n]) >= 3 and not split(n)

    def onward(k):
        """The one edge a car on edge k drives on along its street where its end is no
        junction (the street parts there, or just goes on), or None."""
        v = edges[k]["v"]
        if junction(v):
            return None
        h = heading(lines[k], lines[k].length)
        nxt = [m for m in out_of.get(v, []) if edges[m]["v"] != edges[k]["u"]
               and abs(math.remainder(heading(lines[m], 0.0) - h, 2 * math.pi)) < 1.0]
        return nxt[0] if len(nxt) == 1 else None

    def ahead(k):
        """The junction edge k runs into, along its street, and how far beyond k's end it
        is: (node, metres, the edges after k up to it); None beyond POLE_BEFORE, and where
        the way there doesn't run through a place the street parts (k's start, for one of
        the carriageways): elsewhere a node that just joins two edges ends a street that
        has no junction there, and a light by it is the junction's behind."""
        rest, chain, m = 0.0, [], k
        parted = split(edges[k]["u"]) and bool(edges[k].get("oneway"))
        while not junction(edges[m]["v"]):
            parted = parted or split(edges[m]["v"])
            m = onward(m)
            if m is None or m == k or len(chain) > 6 or not parted:
                return None
            chain.append(m)
            rest += lines[m].length
            if rest > POLE_BEFORE:
                return None
        return edges[m]["v"], rest, chain

    beyond = {}  # edge index → where its stop should be, past its start (see clearance)

    def clearance(k):
        """How far short of its end a car on edge k stops for a light on the junction:
        clear of the streets crossing there and the zebra before them. Each crossing
        street's kerb on this street's side, as the survey has it (kerbs.py), reached
        along this street at the angle the two meet; OSM's width from the lanes alone
        stopped cars on a street with parking along it (most of them) a car's length or
        so inside the junction. Streets carrying on within ALONG of this one don't cross.
        A kerb figure holds for a whole piece of street, widening further along and all, so
        where a street goes on across the junction the narrower of its two pieces counts
        (Sokolská at I. P. Pavlova: 10 m on its piece south, 7 m north)."""
        e, line = edges[k], lines[k]
        v, h = e["v"], heading(line, line.length)
        dx, dy = math.cos(h), math.sin(h)
        back = line.interpolate(max(0.0, line.length - 10))
        vx, vy = line.coords[-1]
        near = []  # (heading away from v, the kerb's reach along this street)
        for m in into.get(v, []) + out_of.get(v, []):
            em = edges[m]
            if m == k or {em["u"], em["v"]} == {e["u"], v}:
                continue
            t = heading(lines[m], lines[m].length) if em["v"] == v else heading(lines[m], 5.0)
            tx, ty = math.cos(t), math.sin(t)
            across = abs(dx * ty - dy * tx)
            if across < math.sin(ALONG):
                continue
            right = (back.x - vx) * ty - (back.y - vy) * tx > 0  # this street on m's right
            kerb = em.get("kerb") or [em["width"] / 2] * 2
            near.append((t + math.pi if em["v"] == v else t, (kerb[0] if right else kerb[1]) / across))
        turn = lambda a, b: abs((a - b + math.pi) % (2 * math.pi) - math.pi)
        reach = max((min([r] + [r2 for t2, r2 in near if turn(t2, t + math.pi) < ALONG]) for t, r in near), default=None)
        other = [edges[m]["width"] for m in into[v] if edges[m]["u"] != e["u"] and m != k]
        lanes = max(other, default=6.0) / 2
        # (Where the kerbs put the stop within FIT of the piece's start or past it, the real
        # one stands on the piece before (Ječná at I. P. Pavlova, 20 m out on a 13 m piece):
        # this piece keeps the figure from the lanes, and `beyond` says how far the stop
        # should be, for it to move back there.)
        if reach is not None and reach + 3 > line.length - FIT:
            beyond[k] = min(20.0, reach + 3)
            reach = None
        if reach is None:
            reach = lanes
        return min(20.0, max(5.0, reach + 3))

    # The surveyed poles are where the lights stand. One at an end of a zebra crossing is
    # the pedestrians' light, facing across to the other end: the car network's lights
    # stand before the crossing, back along the street (see crossing_ends).
    poles = [Point(*p) for p in (layers.read_layer(area, "utility") or {}).get("signals", [])]
    ends = crossing_ends(area, meta, edges, lines)
    etree = STRtree([Point(*c["at"]) for c in ends]) if ends else None
    walk_of = {}  # pole index → (index in ends, which side of the street: + right)
    if etree is not None:
        for m, pt in enumerate(poles):
            best = None
            for i in etree.query(pt.buffer(WALK_ALONG + 12)):
                c = ends[i]
                dx, dy = pt.x - c["at"][0], pt.y - c["at"][1]
                along = dx * c["r"][0] + dy * c["r"][1]
                side = dx * c["r"][1] - dy * c["r"][0]  # + right of the street's way
                out = abs(side) - (c["kerb"][0] if side > 0 else c["kerb"][1])
                if abs(along) <= WALK_ALONG and -WALK_IN <= out <= WALK_OUT:
                    score = abs(along) + abs(out - 1)
                    if best is None or score < best[0]:
                        best = (score, i, side)
            if best:
                walk_of[m] = (best[1], best[2])

    # The rest each belong to the street into a junction whose centre line they are nearest
    # to, on its right-hand side, and face the traffic coming along it. Poles that no street
    # claims (a tram's, a crossing's far from any junction) are left out.
    ltree = STRtree(lines)
    claims = {}  # edge index → [(metres before its end, pole index)]
    jn = {}  # a claiming edge's junction (its end, or further on along its street)
    for m, pt in enumerate(poles):
        if m in walk_of:
            continue
        best = None
        for k in ltree.query(pt.buffer(POLE_REACH)):
            line = lines[k]
            along = line.project(pt)
            before, d = line.length - along, line.distance(pt)
            h, q = heading(line, along), line.interpolate(along)
            side = (pt.x - q.x) * math.sin(h) - (pt.y - q.y) * math.cos(h)
            # (Not past the end of a street that goes on beyond it: that's the next edge's. On
            # one of the carriageways just after the street parts, on the island on its left too.)
            e = edges[k]
            past = before < 0.5 and not junction(e["v"])
            island = split(e["u"]) and e.get("oneway")
            left = -((e.get("kerb") or [0, e["width"] / 2])[1] + 1.0) if island else -1.0
            got = ahead(k) if d <= POLE_REACH and side > left and not past else None
            if got and before + got[1] <= POLE_BEFORE:
                if best is None or d < best[0]:
                    best = (d, k, before)
        if best:
            claims.setdefault(best[1], []).append((best[2], m))
            jn[best[1]] = ahead(best[1])[0]
    # The crossings' lights by the junction they're at: a crossing on a street into or out
    # of it, within WALK_NEAR of it.
    walk_at = {}  # junction node → [pole index]
    for m, (i, _) in walk_of.items():
        c = ends[i]
        for n, d in ((edges[c["k"]]["v"], c["to_v"]), (edges[c["k"]]["u"], c["to_u"])):
            if junction(n) and d <= WALK_NEAR:
                walk_at.setdefault(n, []).append(m)
                break
    # A junction has lights where it has at least MIN_POLES of them, a car's among them, or
    # crossings with lights over two of its streets or more. A lone pole is a crossing's;
    # a crossing's pair on its own may be a crossing with lights of its own nearby.
    count, cars, over = {}, {}, {}
    for k, c in claims.items():
        count[jn[k]] = count.get(jn[k], 0) + len(c)
        cars[jn[k]] = cars.get(jn[k], 0) + len(c)
    for n, ms in walk_at.items():
        count[n] = count.get(n, 0) + len(ms)
        over[n] = {frozenset((edges[ends[walk_of[m][0]]["k"]][x] for x in "uv")) for m in ms}
    lit = {n for n in count if (count[n] >= MIN_POLES and cars.get(n, 0)) or len(over.get(n, ())) >= 2}
    stop = {}  # edge index → metres before its end
    pole_of = {}
    on_way = set()  # the edges after a street's stop on its way into the junction
    for k, c in claims.items():
        if jn[k] in lit:
            pole_of[k] = [m for _, m in sorted(c)]
            # (Short of a junction further on, at the pole: the streets crossing are ahead.)
            stop[k] = max(min(b for b, _ in c), clearance(k) if edges[k]["v"] == jn[k] else 1.0)
            on_way.update(ahead(k)[2])

    # A junction with lights has phases for all its streets, those with no pole of their own
    # too; they just get no light (the survey has none there).
    phantom = set()
    for v in lit:
        for k in into.get(v, []):
            if k not in stop and k not in on_way and lines[k].length > 5:
                stop[k] = clearance(k)
                phantom.add(k)
    # And the cars stop before a crossing with lights on their way in, not on it.
    short = {}  # edge index → the least the cars stop short of its end, before a crossing
    lit_crossings = {(frozenset((edges[ends[i]["k"]][x] for x in "uv")), round(ends[i]["at"][0]), round(ends[i]["at"][1]))
                     for i, _ in walk_of.values()}
    for c in ends:
        k = c["k"]
        key = (frozenset((edges[k][x] for x in "uv")), round(c["at"][0]), round(c["at"][1]))
        if k in stop and c["to_v"] <= WALK_NEAR and key in lit_crossings:
            stop[k] = max(stop[k], c["to_v"] + ZEBRA)
            short[k] = max(short.get(k, 0.0), c["to_v"] + ZEBRA)

    # A street whose only light is on the pole of a crossing over it just before the
    # junction, on its right, has the cars' light on that pole too (Lípová into Ječná: one
    # pole by the zebra carries both).
    for k in sorted(phantom):
        e, line = edges[k], lines[k]
        best = None
        for m, (i, _) in walk_of.items():
            c = ends[i]
            if {edges[c["k"]]["u"], edges[c["k"]]["v"]} != {e["u"], e["v"]}:
                continue
            pt = poles[m]
            along = line.project(pt)
            if line.length - along > WALK_NEAR:
                continue
            h, q = heading(line, along), line.interpolate(along)
            side = (pt.x - q.x) * math.sin(h) - (pt.y - q.y) * math.cos(h)
            if side > 0 and (best is None or line.length - along < best[0]):
                best = (line.length - along, m)
        if best:
            phantom.discard(k)
            pole_of[k] = [best[1]]

    # Where a street's stop belongs past the start of its last piece (a short one, after a
    # node that only splits the street, often at the zebra), it moves to the piece before,
    # as for a light that stands there: before the kerbs of the streets crossing, and before
    # a zebra with lights at the end of that piece (Ječná at I. P. Pavlova, the line 20 m out
    # before the zebra, on a 13 m piece).
    def before(k):
        u = edges[k]["u"]
        if junction(u):
            return None
        h = heading(lines[k], 0.0)
        prev = [m for m in into.get(u, []) if edges[m]["u"] != edges[k]["v"]
                and abs(math.remainder(heading(lines[m], lines[m].length) - h, 2 * math.pi)) < 1.0]
        return prev[0] if len(prev) == 1 else None

    zebra_at = {}  # edge index → metres before its end of a crossing with lights near it
    for c in ends:
        key = (frozenset((edges[c["k"]][x] for x in "uv")), round(c["at"][0]), round(c["at"][1]))
        if key in lit_crossings and c["to_v"] <= 6.0:
            zebra_at[c["k"]] = max(zebra_at.get(c["k"], 0.0), c["to_v"])
    moved = 0
    for k in sorted(stop):
        if edges[k]["v"] != jn.get(k, edges[k]["v"]):
            continue
        p = before(k)
        if p is None or p in stop or p in on_way:
            continue
        # (A stop already pushed back past the start, behind a zebra at it, goes too.)
        want = max(beyond.get(k, 0.0), lines[k].length + zebra_at[p] + ZEBRA if p in zebra_at else 0.0,
                   stop[k] if stop[k] > lines[k].length - FIT else 0.0)
        rest = want - lines[k].length
        if want <= lines[k].length - FIT or rest > lines[p].length - FIT:
            continue
        stop[p] = max(rest, 1.0)
        jn[p] = edges[k]["v"]
        if k in pole_of:
            pole_of[p] = pole_of.pop(k)
        if k in phantom:
            phantom.discard(k)
            phantom.add(p)
        if k in short:
            short[p] = max(0.0, short.pop(k) - lines[k].length)
        del stop[k]
        on_way.add(k)
        moved += 1

    # The cyclists' boxes: the cars stop behind them.
    signs = OUT / f"{area}_now" / "traffic-signs.json"
    marks = json.loads(signs.read_text(encoding="utf-8")).get("boxes", []) if signs.exists() else []
    boxed = {}
    if marks:
        btree = STRtree([Point(x, y) for x, y, _ in marks])
        for k in sorted(stop):
            line = lines[k]
            at = line.interpolate(max(0.0, line.length - stop[k]))
            h = heading(line, line.length - stop[k])
            for i in btree.query(at.buffer(BOX_NEAR)):
                x, y, deg = marks[i]
                if (abs(math.remainder(math.radians(deg) - h, 2 * math.pi)) < math.pi / 4 and line.distance(Point(x, y)) < 4
                        and stop[k] + BOX < line.length - 2):
                    boxed[k] = BOX
                    stop[k] += BOX
                    # Where the box is mapped well on from the pole (Vinohradská's, 10 m on, by
                    # the zebra before Legerova), it lies there: the cars stop behind it.
                    mapped = line.length - line.project(Point(x, y))
                    if stop[k] - BOX / 2 - mapped > BOX_MOVE:
                        clear = clearance(k) if junction(edges[k]["v"]) else 1.0
                        stop[k] = min(stop[k], max(mapped + BOX / 2, short.get(k, clear) + BOX, clear + BOX))
                    break

    # Junction nodes whose lights work together.
    nodes = sorted({edges[k]["v"] for k in stop})
    pos = {n: edges[into[n][0]]["pts"][-1] for n in nodes}
    parent = {n: n for n in nodes}

    def root(n):
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n
    ntree = STRtree([Point(*pos[n]) for n in nodes])
    for i, n in enumerate(nodes):
        for j in ntree.query(Point(*pos[n]).buffer(CLUSTER)):
            a, b = root(n), root(nodes[j])
            if a != b:
                parent[max(a, b)] = min(a, b)
    groups = {}
    for k in stop:
        groups.setdefault(root(edges[k]["v"]), []).append(k)

    rank = lambda k: RANK.index(edges[k]["hw"]) if edges[k]["hw"] in RANK else len(RANK)
    junctions, out, axes, boxes = [], {}, [], {}
    for key in sorted(groups):
        ks = sorted(groups[key], key=lambda k: (rank(k), -lines[k].length, edges[k]["id"]))
        axis = heading(lines[ks[0]], lines[ks[0]].length - stop[ks[0]])
        phase = {}
        for k in ks:
            turn = abs(math.remainder(heading(lines[k], lines[k].length - stop[k]) - axis, math.pi))
            phase[k] = 0 if turn < math.pi / 4 else 1
        across = [rank(k) for k in ks if phase[k] == 1]
        # The main street's green is longer when it's the more important one; with nobody
        # across, the pedestrians get a short green of their own.
        g0, g1 = (20, 20) if across and min(across) <= rank(ks[0]) else (24, 16) if across else (26, 10)
        rnd = random.Random(key)
        junctions.append([g0, g1, round(rnd.uniform(0, g0 + g1 + 10), 1)])
        axes.append(axis)
        for k in ks:
            if k in phantom:
                continue
            out[edges[k]["id"]] = [round(stop[k], 1), len(junctions) - 1, phase[k]]
            if k in boxed:
                boxes[edges[k]["id"]] = boxed[k]
            for m in pole_of.get(k, []):
                out[edges[k]["id"]] += [round(poles[m].x, 1), round(poles[m].y, 1)]

    # The crossings' lights: the junction's whose street they cross (or, where that street
    # meets it at a node of its own, the nearest junction node with lights), green while
    # the street's traffic has red; facing across to the crossing's other end.
    jof = {key: n for n, key in enumerate(sorted(groups))}
    walk, unlit = {}, 0
    for m, (i, side) in sorted(walk_of.items()):
        c = ends[i]
        e = edges[c["k"]]
        n = next((n for n, d in ((e["v"], c["to_v"]), (e["u"], c["to_u"])) if n in parent and d <= WALK_NEAR), None)
        if n is None:
            got = [nodes[j] for j in ntree.query(Point(*c["at"]).buffer(WALK_NEAR))]
            n = min(got, key=lambda n: math.dist(pos[n], c["at"]), default=None)
        if n is None:
            unlit += 1
            continue
        j = jof[root(n)]
        turn = abs(math.remainder(math.atan2(c["r"][1], c["r"][0]) - axes[j], math.pi))
        rx, ry = c["r"]
        face = math.atan2(rx, -ry) if side > 0 else math.atan2(-rx, ry)
        walk.setdefault(e["id"], []).extend([j, 1 if turn < math.pi / 4 else 0, round(poles[m].x, 1), round(poles[m].y, 1),
                                             round(math.degrees(face)) % 360])
    dest = OUT / f"{area}_now" / "signals.json"
    layers.write(dest, layers.dumps({"junctions": junctions, "edges": out, "walk": walk, "boxes": boxes}))
    cars = sum(map(len, pole_of.values()))
    print(f"{area}: {moved} stops moved back to the piece before")
    print(f"{area}: {len(boxes)} streets with a cyclists' box of {len(marks)} mapped")
    print(f"{area}: {len(out)} streets into {len(junctions)} junctions; of {len(poles)} surveyed poles {cars} cars' lights, "
          f"{len(walk_of) - unlit} crossings' ({unlit} more at crossings without a junction with lights), "
          f"{len(poles) - cars - len(walk_of)} left out → {dest}")


if __name__ == "__main__":
    for a in sys.argv[1:] or ["centrum"]:
        build(a)
