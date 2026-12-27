"""rules.py: each checker rule as an edit of the tree before it. Writes variants/{expect,area}_NAME.py cumulatively. The order is the order of the patches."""
import sys, shutil
from pathlib import Path
from ed import Ed
X=Path(__file__).resolve().parents[1]; V=X/"variants"

def A(e,a):
    """A deep walk is told once."""
    e.sub('''import collections

''','''import collections
import re

''')
    e.sub('''def climb(w):
''','''def absent(t):
    """Whether a mapped walk is one the build draws nothing for: two storeys down or more (afoot.subways
    leaves it out). It is told once, with its metres, and counted (`judge`: "absent"); it is not ridden on
    whatever floor is over it, blames nothing that crosses it, and lends no other way its height. (But
    `reached`.)"""
    return t.get("highway") in WALKS and t.get("bridge", "no") == "no" and storey(t) <= -2


def storey(t):
    """The lowest floor a walk is on, as the build reads it (afoot.levels): by its level, else by its layer
    if it is under something."""
    try:
        return min(float(k) for k in str(t["level"]).replace(",", ";").split(";"))
    except (KeyError, ValueError):
        pass
    n = int(float(t.get("layer", 0))) if re.fullmatch(r"-?[0-9.]+", str(t.get("layer", 0))) else 0
    if n < 0 and all(t.get(k, "no") == "no" for k in ("tunnel", "covered", "indoor")):
        n = 0  # (in the open, under a bridge)
    return min(n, -1) if t.get("tunnel") == "yes" or n < 0 else 0


def reached(data):
    """The walks two storeys down or more that a path in the open leads onto without a step: the map counts
    the floors from a street far above, and the ground itself may be their floor. Where it is, they are
    judged on it as any other (`judge`)."""
    at, todo, got = collections.defaultdict(list), [], set()
    for w in data["ways"]:
        t = w["tags"]
        if len(w["pts"]) < 2 or t.get("highway") not in WALKS - {"steps"} or t.get("bridge", "no") != "no":
            continue
        if absent(t):
            for p in {tuple(p) for p in np.round(w["pts"][:, :2], 1)}:
                at[p].append(w)
        elif floors(t) == (0, 0) and layer(t) == 0 and not any(t.get(k, "no") != "no" for k in ("tunnel", "covered", "indoor")):
            todo += [(tuple(np.round(w["pts"][k][:2], 1)), None) for k in (0, -1)]
    while todo:
        p, on = todo.pop()
        for w in at.get(p, ()):
            # (From one floor to another there is a lift, or a point that is only one in plan.)
            if w["id"] not in got and on in (None, floors(w["tags"])):
                got.add(w["id"])
                todo += [(tuple(q), floors(w["tags"])) for q in np.round(w["pts"][:, :2], 1)]
    return got


def climb(w):
''')
    e.sub('''(w["tags"].get("highway") in ROADS or w["tags"].get("highway") in WALKS)]
    spans''','''(w["tags"].get("highway") in ROADS or w["tags"].get("highway") in WALKS) and (w["id"] in level_ or not absent(w["tags"]))]
    spans''')
    e.sub('''        if len(w["pts"]) > 1 and (kind in ROADS or kind in WALKS):
            if w["id"] in along and kind in WALKS and floors''','''        if len(w["pts"]) > 1 and (kind in ROADS or kind in WALKS) and (w["id"] in level_ or not absent(w["tags"])):
            if w["id"] in along and kind in WALKS and floors''')
    e.sub('''    streets = [w for w in data["ways"] if len(w["pts"]) > 1 and (w["tags"].get("highway") in ROADS''','''    level_ = reached(data)
    streets = [w for w in data["ways"] if len(w["pts"]) > 1 and (w["tags"].get("highway") in ROADS''')
    e.sub('''    problems += joints(ridden, {''','''    # A walk mapped far down that opens onto the ground lies on it where its ride is clean; where it is
    # not, the ground is not its floor, and it has none.
    deep = {w["id"] for w in data["ways"] if absent(w["tags"])}
    lying = {i for i in reached(data) if any(rid.split("#")[0] == i for rid in ridden)}
    off = collections.defaultdict(list)
    for p in problems:
        off[p.route.split("#")[0]].append(p.detail)
    lying -= off.keys()
    kept = lambda rid: rid.split("#")[0] not in deep or rid.split("#")[0] in lying
    problems, made = [p for p in problems if kept(p.route)], [m for m in made if kept(m.id)]
    ridden, notes = ({k: v for k, v in q.items() if kept(k)} for q in (ridden, notes))
    routes = [q for q in routes if kept(q[0])]
    problems += joints(ridden, {''')
    e.sub('''    result["order"], result["joins"] = expect.order, expect.joins
''','''    result["order"], result["joins"] = expect.order, expect.joins
    # What is mapped and not drawn at all: {way: (metres inside, where, why)}. (A way cut by the records' edge
    # is one way.)
    gone = collections.defaultdict(list)
    for w in data["ways"]:
        if len(w["pts"]) > 1 and absent(w["tags"]) and w["id"] not in lying:
            g = shapely.LineString(w["pts"][:, :2]).intersection(out)
            if g.length > 0:
                gone[w["id"].split("~")[0]].append((g, storey(w["tags"])))
    result["absent"] = {i: (round(sum(g.length for g, _ in v), 1), np.round(max(v, key=lambda q: q[0].length)[0].interpolate(0.5, normalized=True).coords[0][:2], 1).tolist(),
                            f"not drawn: {-min(k for _, k in v):g} storeys down" + (f"; what is there is not its floor: {off[i][0]}" if off.get(i) else "")) for i, v in sorted(gone.items())}
''')
    a.sub('''    # What is below a deck with nothing to give its height, or solved as high as the deck,
''','''    # What is mapped and not drawn at all (`expect.absent`: a walk two storeys down or more) is a missing
    # floor: a fault of its kind, one cluster for each way, with its metres.
    missing = judged.get("absent", {})
    for rid, (m, at, why) in missing.items():
        k = kind(rid, streets)
        others.append({"route": rid, "kind": k, "status": "absent", "length": m, "inside": m, "why": why, "at": at,
                       "clusters": [{"checks": {"absent": 1}, "n": 1, "worst": None, "detail": why, "at": at, "station": None, "span": 0.0}]})
        count[k] += 1
        routed["absent"]["routes"] += 1
        routed["absent"]["m"] = round(routed["absent"]["m"] + m, 1)
    # What is below a deck with nothing to give its height, or solved as high as the deck,
''')
    a.sub('''        k = kind(u["way"].split("@")[0].split("+")[0], streets)
        f = {''','''        if u["way"].split("~")[0] in missing:
            continue  # (told already, with all its metres)
        k = kind(u["way"].split("@")[0].split("+")[0], streets)
        f = {''')

def B(e,a):
    """A covered walk rides the covered floor."""
    e.sub('''def ride(mesh, line, z_at, over, reach, parts=True):
    """A route's points on the floor, [problem], and how far it lies from the evidence."""
''','''def ride(mesh, line, z_at, over, reach, parts=True, below=None):
    """A route's points on the floor, [problem], and how far it lies from the evidence. `below`: the map has
    the way under something ("steps": a flight, which may come out of there): where there is a floor with
    another over it by ROOFED or more, it is on that one, not on the one LiDAR sees."""
''')
    e.sub('''        # The first floor by the evidence, each next by the last;''','''        if below:
            roofed = [h for h in found if h < at_xy[0][0] - ROOFED]
            if roofed and not (below == "steps" and last is not None and any(abs(h - last) <= JUMP for h in found)):
                found = roofed
        # The first floor by the evidence, each next by the last;''')
    e.sub('''def joints(ridden''','''def bare(mesh, pts):
    """[problem] where a walk in a tunnel lies on a street in the open for over MEETS: there is no floor of its
    own there, however near the street is to the height it should have. (Not at a mouth, and not beside a
    street in the street's own tunnel, which has something over it.)"""
    on = []
    for (x, y, z), found in zip(pts, mesh.heights_many(pts[:, :2])):
        h, k = found[0] if found else (np.inf, -1)
        on.append(str(mesh.owners[k]) if abs(h - z) < 0.01 and str(mesh.owners[k]).startswith("road/") else "")
    out, start = [], 0
    for i in range(1, len(on) + 1):
        if i == len(on) or bool(on[i]) != bool(on[start]):
            if on[start] and (i - 1 - start) * STEP > MEETS:
                out += [("support", pts[k, :2], pts[k, 2], "no floor of its own: it lies on the street, in the open") for k in range(start, i)]
            start = i
    return out


def joints(ridden''')
    e.sub('''        problems += [Problem(c, rid, (*xy, h), t, mesh="collision") for c, xy, h, t in bad]
''','''        if rid.split("#")[0] in tunnels and not any(t == UNTOLD for *_, t in bad):
            bad += bare(collision, pts)
        problems += [Problem(c, rid, (*xy, h), t, mesh="collision") for c, xy, h, t in bad]
''')
    e.sub('''STEP_RISE, STAIR_SLOPE = 0.16''','''ROOFED = 1.8         # m: a floor with another this far over it, or further, is under cover (a walk there, however low)
STEP_RISE, STAIR_SLOPE = 0.16''')
    e.sub('''def absent(t):
''','''def below(t):
    """Whether the map has a walk below the ground ("steps": a flight): in a tunnel, or on a floor
    below it as the build reads it (`storey`: a lower layer in the open is a walk under a bridge). (A passage
    through a house is on the ground, whatever tunnel there may be under the house.)"""
    under = t.get("highway") in WALKS and t.get("bridge", "no") == "no" and (t.get("tunnel", "no") not in ("no", "building_passage") or storey(t) < 0)
    return ("steps" if t["highway"] == "steps" else "flat") if under else None


def absent(t):
''')
    e.sub('''    # (Nothing taller than the signs''','''    covered = {w["id"]: below(w["tags"]) for w in data["ways"]}
    tunnels = {i for i, k in covered.items() if k == "flat"} & {w["id"] for w in data["ways"] if w["tags"].get("tunnel", "no") not in ("no", "building_passage")}
    # (Nothing taller than the signs''')
    e.sub('''over, reach, mode != "rail")
''','''over, reach, mode != "rail", covered.get(rid.split("#")[0]))
''')

def C(e,a):
    """Neighbouring tracks outvote an impossible record."""
    e.sub('''        its neighbours outvote."""''','''        its neighbours outvote: those within 1.2 m of its own heights about there, or, where its own heights
        make a step no rail has (over RAIL_STEP and RAIL_GRADE of the way), whatever their height."""''')
    e.sub('''        line = shapely.LineString(own[:, :2])
        keep = []
''','''        line = shapely.LineString(own[:, :2])
        keep = []
        torn = bool((np.abs(np.diff(own[:, 2])) > RAIL_STEP + RAIL_GRADE * np.hypot(*np.diff(own[:, :2], axis=0).T)).any())
''')
    e.sub('''(d < 14) & (np.abs(rail[:, 2] - np.median(around)) < 1.2), 2]''','''(d < 14) & (torn | (np.abs(rail[:, 2] - np.median(around)) < 1.2)), 2]''')
    e.sub('''WAIST = (1.17, 1.6)''','''RAIL_STEP, RAIL_GRADE = 0.35, 0.045  # m, and a metre of the way: a surveyed track that climbs more between two of its points is misread
WAIST = (1.17, 1.6)''')

def F(e,a):
    """No LiDAR under cover."""
    e.sub('''or str(tags.get("level", "")).startswith("-") or id(tags) in landings
''','''or str(tags.get("level", "")).startswith("-") or id(tags) in landings or below(tags) is not None
''')
    e.sub('''    below = {tuple(p) for w in streets if w["tags"]["highway"] in WALKS and floors(w["tags"])[0] < 0 for p in np.round(w["pts"][:, :2], 1)}
    # (Stairs that nothing is said of, up from a floor below: LiDAR has their top.)
    landings |= {id(w["tags"]) for w in streets if w["tags"]["highway"] == "steps" and "level" not in w["tags"] and any(tuple(np.round(w["pts"][k][:2], 1)) in below for k in (0, -1))}
''','''    # (A flight that joins a floor below, whatever floors are said of it, comes up through an opening:
    # LiDAR has what is round it, and at its foot the roof.)
    lower = {tuple(p) for w in streets if w["tags"]["highway"] in WALKS and below(w["tags"]) for p in np.round(w["pts"][:, :2], 1)}
    landings |= {id(w["tags"]) for w in streets if w["tags"]["highway"] == "steps" and any(tuple(np.round(w["pts"][k][:2], 1)) in lower for k in (0, -1))}
''')

def ST(e,a):
    """Step counts only of stairs that can be."""
    e.sub('''def climb(w):
''','''def counted(w):
    """How many steps a flight has, or None: not counted, or not believably (a tread outside TREADS: two
    flights counted as one; or a flight with long landings)."""
    n = w["tags"].get("step_count", "")
    return int(n) if n.isdigit() and int(n) and TREADS[0] <= shapely.LineString(w["pts"][:, :2]).length / int(n) <= TREADS[1] else None


def climb(w):
''')
    e.sub('''    up = int(t["step_count"]) * STEP_RISE if t.get("step_count", "").isdigit() else shapely.LineString(w["pts"][:, :2]).length * STAIR_SLOPE
''','''    # (A flight with few steps for its length has landings or a ramp, and climbs no more than they do, as a
    # guess; a count of too many steps says nothing.)
    n, slope = t.get("step_count", ""), shapely.LineString(w["pts"][:, :2]).length * STAIR_SLOPE
    up = counted(w) * STEP_RISE if counted(w) else min(slope, int(n) * STEP_RISE) if n.isdigit() and int(n) else slope
''')
    e.sub('''STEP_RISE, STAIR_SLOPE = 0.16, 0.5  # m a step; a flight's rise over its length where its steps are not counted
''','''STEP_RISE, STAIR_SLOPE = 0.16, 0.5  # m a step; a flight's rise over its length where its steps are not counted
TREADS = (0.24, 0.6)  # m: how deep a step may be, landings shared out, for a count of steps to be believed
''')
    e.sub('''            stiff = 0.1 if up is not None else''','''            # (One whose steps are not counted gives way before one whose are.)
            told_ = mode == "way" and counted({"tags": tags, "pts": pts})
            stiff = (0.1 if told_ else 0.5) if up is not None else''')
    e.sub('''            doubt = (STEPS_DOUBT if tags.get("step_count", "").isdigit() else FLIGHT_DOUBT)''','''            doubt = (STEPS_DOUBT if told_ else FLIGHT_DOUBT)''')

def LL(e,a):
    """The survey's floor edges below ground."""
    e.sub('''        high, side = by_edges(near1, deck_edges, p, False)
        if near1 is not None:
''','''        # A floor below: a surveyed edge of a pavement on that floor beside the walk is as high as it is.
        deep, deepz = np.zeros(len(p), bool), np.zeros(len(p))
        if mode == "way" and tags.get("highway") in WALKS and tags["highway"] != "steps" and "level" in tags and floors(tags)[0] == floors(tags)[1] < 0 and not absent(tags):
            q_ = once(("floor", floors(tags)[0]), lambda: np.vstack([np.empty((0, 3)), *(l["pts"][np.isfinite(l["pts"][:, 2])] for l in data["lines"] if l["level"] == floors(tags)[0] and l["kind"] == "transport edge" and str(l.get("sort")) in FLOOR_EDGES)]))
            if len(q_):
                d_, k_ = cKDTree(q_[:, :2]).query(p)
                deep, deepz = d_ <= FLOOR_REACH, q_[k_, 2]
        high, side = by_edges(near1, deck_edges, p, False)
        if near1 is not None:
''')
    e.sub('''        up = np.isfinite(stand) & ~inside
        how[up] = 0
''','''        up = np.isfinite(stand) & ~inside
        how[up] = 0
        z, z0, sure, before = np.where(deep, deepz, z), np.where(deep, deepz, z0), sure | deep, before | deep
''')
    e.sub('''DI_REACH = 10.0 ''','''FLOOR_EDGES, FLOOR_REACH = ("2", "15"), 3.0  # sorts of a surveyed edge below the ground that are a floor's (a pavement's, a platform's), and m from a walk on that floor
DI_REACH = 10.0 ''')

def XX(e,a):
    """An absent way blames nothing that crosses it."""
    e.sub('''def judge(data, output, render, collision):
''','''def crossed(problems, ridden):
    """The "order" faults, each told of the way that is not where it should be. The checker rides a way with no
    floor of its own on what is there, often the very street over it, and then the two are not a storey apart:
    that is not the street's fault. Where the lower way is off its own evidence, or has no floor, at the crossing,
    and the upper one is on its own, it is the lower one's."""
    def off(rid, xy):
        return any(c in ("evidence", "support", "step") and np.hypot(*(np.asarray(w)[:2] - xy)) <= CROSSED for c, w, _, _ in ridden[rid][2]) if rid in ridden else False
    out = []
    for p in problems:
        low = p.detail.split(" from ")[1].split(",")[0] if p.check == "order" and len(p.at) == 3 and " from " in p.detail else None
        if low and off(low, np.asarray(p.at[:2])) and not off(p.route, np.asarray(p.at[:2])):
            p = Problem("order", low, p.at, f"{p.detail.split(' m from ')[0]} m from {p.route} over it, which is where it should be")
        out.append(p)
    return out


def judge(data, output, render, collision):
''')
    e.sub('''MEETS = 2.0 ''','''CROSSED = 1.0  # m from where two ways cross that a fault of one of them is there
MEETS = 2.0 ''')
    e.sub('''    result["problems"] = problems + result["problems"]
''','''    result["problems"] = problems + crossed(result["problems"], ridden)
''')

def U(e,a):
    """The underpass solve is asked before "no height"."""
    a.sub('''        if u["way"].split("~")[0] in missing:
            continue  # (told already, with all its metres)
''','''        if u["way"].split("~")[0] in missing:
            continue  # (told already, with all its metres)
        if walked(r, u["way"]):
            continue  # (it has a floor, and is judged on it: what it meets says whether that is as high as it should be)
''')
    a.sub('''def kind(route, streets):
''','''def walked(r, way):
    """Whether the build has given a mapped walk a floor a storey down (`afoot.subways`). What is under a deck
    is asked for its height before that is known, so "nothing gives its height" is not the last word on it."""
    return any(way == q.id for p in getattr(r, "walks", ()) for q in ([p] if p.steps else p.parts))


def kind(route, streets):
''')

def H(e,a):
    """A tram's own way is asked for a tram's room."""
    e.sub('''def judge(data, output, render, collision):
''','''def trams_only(data):
    """The mapped streets that only trams run on: no vehicle may, and a tram's track lies along it. They are
    asked for a tram's room, not a lorry's."""
    tracks = [shapely.LineString(w["pts"][:, :2]) for w in data["ways"] if len(w["pts"]) > 1 and w["tags"].get("railway") == "tram"]
    tracks = shapely.union_all(tracks + [shapely.LineString(r["pts"][:, :2]) for r in data["rails"] if r["mode"] == "tram" and len(r["pts"]) > 1]).buffer(TRAM_LANE)
    out = set()
    for w in data["ways"]:
        t = w["tags"]
        if t.get("highway") in ROADS and len(w["pts"]) > 1 and SHUT & {t.get("motor_vehicle", t.get("vehicle", t.get("access")))} and not any(t.get(k, "no") not in SHUT for k in ("bus", "psv", "goods", "hgv", "delivery", "emergency")):
            g = shapely.LineString(w["pts"][:, :2])
            if g.intersection(tracks).length > 0.9 * g.length:
                out.add(w["id"])
    return out


def judge(data, output, render, collision):
''')
    e.sub('''MEETS = 2.0 ''','''TRAM_LANE, SHUT = 2.0, {"no"}  # m from a tram's track that a street's middle is on it; and what a tag says where nobody may
MEETS = 2.0 ''')
    e.sub('''        half, low, high, wheel, over, reach, source = VEHICLE[mode]
        high = min(high, signs''','''        half, low, high, wheel, over, reach, source = VEHICLE[mode]
        if mode == "road" and rid.split("#")[0] in railed:
            half, low, high, source = *VEHICLE["tram"][:3], VEHICLE["tram"][6]
        high = min(high, signs''')
    e.sub('''    covered = {w["id"]: below(w["tags"]) for w in data["ways"]}
''','''    covered, railed = {w["id"]: below(w["tags"]) for w in data["ways"]}, trams_only(data)
''')
RULES=[("A",A),("B",B),("C",C),("F",F),("ST",ST),("L",LL),("X",XX),("U",U),("H",H)]
if __name__=="__main__":
    old="M"
    for n,f in RULES:
        for k in("expect","area"): shutil.copy(V/f"{k}_{old}.py",V/f"{k}_{n}.py")
        e,a=Ed(V/f"expect_{n}.py"),Ed(V/f"area_{n}.py"); f(e,a); e.save(); a.save(); compile(e.t,n,"exec"); compile(a.t,n,"exec"); old=n
    print("ok")
    old="M"  # (the series as it is handed over: C last, on its own)
    for n,f in [q for q in RULES if q[0]!="C"]+[("C",C)]:
        for k in("expect","area"): shutil.copy(V/f"{k}_{old}.py",V/f"{k}_2{n}.py")
        e,a=Ed(V/f"expect_2{n}.py"),Ed(V/f"area_2{n}.py"); f(e,a); e.save(); a.save(); compile(e.t,n,"exec"); old="2"+n
