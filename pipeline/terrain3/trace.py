"""Heights along the stretches of a street no single source gives: ramps on bridges the survey
draws no deck for (a mapped deck, never read as an embankment), and streets in tunnels.

Such a stretch joins streets whose heights are known. Between them it can only climb and fall
as a street does, and here and there the survey has an edge at its level, among those of what
is over and under it. So of all the ways from one end to the other the one is taken that the
most of the evidence lies on. Where nothing lies on it the way is the straightest, and `traced`
says for how many metres.
"""
import numpy as np
import shapely

from .corridors import APART, CLOSE, RISE, SAME, SMEARED, STEEPEST, VERTEX, fall, reaches, span, way

MOUTH = 5                   # m: how much sooner than mapped a tunnel may end in the open
KNOWN = 12                  # m past a stretch's end in which its height is known
NEAR = 6.0                  # m: edges this near a street's axis can be its own


def reachable(k, z, n, ends):
    """Whether a street can be at height `z` at station `k` of a stretch `n` m long between its
    ends' heights (None where unknown): no steeper than a street climbs (STEEPEST steps of RISE
    a metre) from either end, and no more than SAME over the straight way between them (a bore
    does not climb over its own portals). From the survey and the map alone."""
    grade = STEEPEST * RISE
    known = [(at, e) for at, e in ((0, ends[0]), (n, ends[1])) if e is not None]
    if not known:
        return False
    if any(abs(z - e) > grade * abs(k - at) + CLOSE for at, e in known):
        return False
    top = np.interp(k, [at for at, _ in known], [e for _, e in known]) if len(known) == 2 else known[0][1]
    return z <= top + SAME


def trace(found, data, lidar, over, decks, paved, cover=None):
    """Sets `rough` and `traced` of the corridors with `gaps` [(from, to, "deck", "covered" or
    "under" a deck)], from their ends inwards. A gap neither end of which is known makes its
    corridor `unknown`, unless the corridor has a height further along: then that is its end,
    as a fallback (`fall`). `cover`: where LiDAR has a roof and not the way (`Cover`), LiDAR
    tells nothing: no height of a stretch's end, nor which edges are the
    stretch's own or what carries it. There the survey and the map do (`reachable`, the
    survey's decks, the map's cover). Told: [{route, from, to, ...}]."""
    lines = [l for l in data["lines"] if l["level"] >= 0 and l["kind"] in ("transport edge", "building edge")]
    tree = shapely.STRtree([shapely.LineString(l["pts"][:, :2]) for l in lines])
    if cover is not None:
        cover.lidar = cover.lidar or lidar
    streets = [c for c in found if c.mode != "rail"]
    for c in streets:
        c.traced, c.blank = np.zeros(len(c.s), bool), np.zeros(len(c.s), bool)
        for a, b, _ in c.gaps:
            c.traced |= span(c, a, b)
        xy = c.at(c.s)
        # (Nor under a roof: a survey building, a covered or tunnel way, a deck.)
        c.sure = ~c.traced & ((cover.spread(c, xy) if cover is not None else lidar.at(xy, lidar.range)) < SMEARED) & ~shapely.contains_xy(over, *xy.T)

    def beside(c, s):
        """The height of another street that passes this station, where it is known."""
        p = c.at(np.array([s]))
        for o in streets:
            if o is c or not o.sure.any() or o.line.distance(shapely.Point(p[0])) > 1:
                continue
            at = o.locate(p)[0][0]
            k = np.abs(np.where(o.sure, o.s, np.inf) - at).argmin()
            if abs(o.s[k] - at) < 8:
                # (Not LiDAR's under this street's own roof: there it is the roof's.)
                z = float(cover.rough(o, [o.s[k]], c, p)[0]) if cover is not None else float(o.rough[k])
                return z if np.isfinite(z) else None
        return None
    for c in streets:
        # (One after another they are one stretch.)
        joined = []
        for a, b, kind in sorted(c.gaps):
            if joined and joined[-1][2] == kind and a - joined[-1][1] < 1:
                joined[-1] = (joined[-1][0], max(b, joined[-1][1]), kind)
            else:
                joined.append((a, b, kind))
        c.gaps = joined
    def ends_of(c, a, b, far=False):
        """The heights at a stretch's two ends, or None. `far`: the nearest the corridor has on
        each side, however far from the stretch."""
        ends = [None, None]
        for n, (s, side) in enumerate(((a, -1), (b, 1))):
            out = c.sure & ((c.s - s) * side > 0) & ((c.s - s) * side < (np.inf if far else KNOWN))
            k = np.flatnonzero(out)[::side]
            # (The nearest that the street beyond agrees with: right at a roof's edge
            # LiDAR can be down beside it.)
            k = k[np.abs(c.rough[k] - np.median(c.rough[k[:KNOWN] if far else k])) < SAME] if len(k) else k
            ends[n] = float(c.rough[k[0]]) if len(k) else None if far else beside(c, s)
        return ends
    # (A tunnel out of the window's scope is not traced: nothing here gives it a height.)
    for c in streets:
        if c.aside:
            c.unknown = c.unknown or c.aside
    left = [(c, g) for c in streets if not c.aside for g in c.gaps]
    told = []
    while left:
        ready = [(sum(e is None for e in ends), c, g, ends) for c, g in left for ends in [ends_of(c, *g[:2])]]
        missing, c, gap, ends = min(ready, key=lambda r: r[0])
        if missing == 2:
            ready = [(sum(e is None for e in ends), c, g, ends) for c, g in left for ends in [ends_of(c, *g[:2], far=True)]]
            missing, c, gap, ends = min(ready, key=lambda r: r[0])
            if missing == 2:
                for _, o, *_ in ready:
                    o.unknown = "a stretch with no height at either end"
                break
            fall(c, f"no height within {KNOWN} m of either end of a {gap[2]} stretch: the nearest it has further along", [gap[:2]])
        left = [(o, g) for o, g in left if not (o is c and g == gap)]
        a, b, kind = gap
        k = np.flatnonzero(span(c, a, b))
        if len(k) < 2:
            continue
        i, j = k[0], k[-1]
        xy = c.at(c.s[i:j + 1])
        beyond = [np.flatnonzero(c.sure & (c.s < a) & (c.s > a - KNOWN)), np.flatnonzero(c.sure & (c.s > b) & (c.s < b + KNOWN))]
        # (Known on both sides, over long enough to say how steep it comes: more than half of KNOWN.
        # Not where a building is over it: there the survey may have anything.)
        tells = kind == "under" and None not in ends and min(len(q) for q in beyond) > KNOWN / 2 and reaches(c.s[beyond[1][0]] - c.s[beyond[0][-1]]) and not (
            cover is not None and shapely.intersects_xy(cover.houses, *xy.T).any())
        # (LiDAR, but not under the corridor's cover: NaN there.)
        ground = cover.heights(c, xy) if cover is not None else lidar.at(xy)
        clear = (cover.spread(c, xy) if cover is not None else lidar.at(xy, lidar.range)) < SMEARED
        roofed = ~np.isfinite(ground)
        evidence = [(n, e, 50.0) for n, e in ((0, ends[0]), (j - i, ends[1])) if e is not None]
        # (On a deck its own surveyed axis's heights are evidence, the strongest after its ends,
        # and the survey's lines there tell a height only within VERTEX of their own vertices, as
        # `corridors.measured` has it: not all along a chord between two of them 245 m apart
        # (Palackého most). Not under a roof: a covered stretch is the roof's lines' to tell.)
        own = [o for o in c.seen if str(o[4]).startswith("DI/") and a <= o[0] <= b and np.isfinite(o[2])] if kind == "under" else []
        for o in own:
            evidence.append((int(np.clip(np.searchsorted(c.s, o[0]) - i, 0, j - i)), float(o[2]), 5.0))
        upper = []  # (where an edge of a surface over the ground lies, of the evidence: [(station, height)])
        # (A mapped bridge is a deck along its whole mapped length, whatever the survey has of
        # it: no LiDAR is read on it or under it, not even as an embankment (owner, 23 December:
        # E1). Its height is from the survey's edges, the map and its ends.)
        piece = shapely.LineString(xy)
        others = [o for o in streets if o is not c and o.sure.any() and o.line.distance(piece) < NEAR + 8]

        def taken(p):
            """Whether an edge is another street's."""
            for o in others:
                s, _, d = o.locate(p[None, :2])
                k = min(int(round(s[0] / o.line.length * (len(o.s) - 1))), len(o.s) - 1)
                if d[0] < 8 and o.sure[k] and abs(o.rough[k] - p[2]) < 0.5:
                    return True
            return False
        for n in tree.query(piece.buffer(NEAR)):
            p = lines[n]["pts"]
            p = p[np.isfinite(p[:, 2])]
            if len(p) < 2:
                continue
            level = np.abs(np.diff(p[:, 2])) < 0.05 + 0.2 * np.hypot(*np.diff(p[:, :2], axis=0).T)
            for q, r in zip(p[:-1][level], p[1:][level]):
                m = np.linspace(q, r, max(int(np.hypot(*(r - q)[:2])), 1) + 1)
                if own:
                    m = m[(np.hypot(*(m[:, :2] - q[:2]).T) <= VERTEX) | (np.hypot(*(m[:, :2] - r[:2]).T) <= VERTEX)]
                    if not len(m):
                        continue
                d = shapely.distance(piece, shapely.points(m[:, :2]))
                at = np.round(shapely.line_locate_point(piece, shapely.points(m[:, :2])) / piece.length * (j - i)).astype(int)
                for k, z, e in zip(at, m[:, 2], d):
                    # (Over a tunnel the same edges are drawn a storey up. Under its roof LiDAR
                    # can't say which: the edges a street could reach from its ends are its own.)
                    if e < NEAR and 0 < k < j - i and (kind != "covered" or (reachable(k, z, j - i, ends) if roofed[k] else z < ground[k] - APART or not clear[k])):
                        evidence.append((int(k), float(z), (0.7 if e < 4 else 0.4) * (0.5 if kind == "deck" and not lines[n]["level"] else 1) * (0.2 if taken(np.array([*m[0, :2], z])) else 1)))
                        if lines[n]["level"] > 0:
                            upper.append((int(k), float(z)))
        z = way(evidence, j - i + 1)
        c.rough[i:j + 1] = z
        if c.bare is not None:
            c.bare[i:j + 1] = False
        c.sure[i:j + 1] = True
        on = np.zeros(j - i + 1, bool)
        for k, h, w in evidence:
            if w <= 1 and abs(h - z[k]) < CLOSE:
                on[max(k - 1, 0):k + 2] = True
        # (Under a deck, or on one the map does not call a bridge: on it where it lies on the
        # edges of one the survey has over the ground, never by LiDAR (it has the deck's top,
        # the ground or something between); and under its own cover where the map has it.)
        held = np.zeros(j - i + 1, bool)
        for k, h in upper:
            held[k] |= abs(h - z[k]) < CLOSE
        c.support[i:j + 1] = "deck" if kind == "deck" else np.where(held & shapely.contains_xy(decks, *xy.T), "deck", "ground") if kind == "under" else np.where(
            roofed | (ground - z > SAME) | (np.minimum(np.arange(j - i + 1), np.arange(j - i, -1, -1)) > MOUTH), "covered", "ground")
        if kind == "covered":
            # (Its height is traced there, but nothing shows a roof over it: `corridors.lows`.)
            for u, v in c.bared:
                c.support[i:j + 1][span(c, u, v)[i:j + 1]] = "ground"
        if kind == "under":
            # (Its own edges are still read, see observe: only LiDAR is no use there.)
            c.blank[i:j + 1] = c.support[i:j + 1] == "ground"
            c.held = np.zeros(len(c.s), bool) if c.held is None else c.held
            c.held[i:j + 1] = tells & c.blank[i:j + 1]
            c.traced[i:j + 1] &= ~c.blank[i:j + 1]
        c.on = np.zeros(len(c.s), bool) if c.on is None else c.on
        c.on[i:j + 1] = on
        told.append({"route": c.id, "from": round(float(a), 1), "to": round(float(b), 1), "kind": kind, "metres": j - i, "on evidence": int(on.sum()),
                     "heights": [round(float(v), 2) for v in (z[0], z.min(), z.max(), z[-1])]})
    return told
