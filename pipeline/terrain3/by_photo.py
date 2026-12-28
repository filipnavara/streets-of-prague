"""The checker where the survey and LiDAR disagree about an open street: which of them it is measured against.

One switch, `setting()`: the environment's TERRAIN3_DISPUTED, so that every worker process has it.
  survey  the survey's height, as `evidence` gives it.
  either  (the default; owner, 28 December 2026) the street passes at a point where it is as near as a street has to
          be to one of the two. One between them and near neither stays a fault.
  photo   (kept as an option: owner, 27 and 28 December 2026) IPR's photo mesh decides which of the two it is.
It is part of the checker's name (`terrain3_compare.area.checker`), so that gate.py compares no two runs judged
differently, and every report says it. Whatever it is, a report lists the ways with a dispute and their metres:
at the survey's height, at LiDAR's, at neither (`listed`).

A point is in dispute where a street's height is the survey's, on open ground (`evidence` marks those: `how`), and
LiDAR's is over DISAGREE from it. What is under cover is never asked about.

EITHER. The street is ridden by the survey's heights as ever: its floors, its steps and every other fault are the same
as with "survey", and only an "evidence" fault at a point in dispute can go, where the floor is at LiDAR's height.
LiDAR is believed there only where `evidence` itself would read it: where it is STEADY. And a street may not
hide a step by going from one source to the other: where the floor beside such a point rises or falls by more than
a street does (the survey verdict's own STEEP and SLACK) and neither source does, the point stays a fault. Every
place where a street goes from the one to the other is listed, steep or not.

PHOTO. The survey's height stays, except at a point where the mesh has the ground at
LiDAR's. The choice is made point by point from the records and the mesh, never from the solved
floor, so it can clear a street and it can as well tell of one that nothing was said of. In the checker only:
nothing the solver runs imports this file or reads the mesh (a test holds it to that).

The mesh is the top of everything, and is wrong in places, so it is asked only for flat ground:
a plane through the cells within REACH of the point must have ENOUGH of them within ROUGH of it.
A car, a van or a lorry (2.55 m wide at most) covers under ENOUGH of such a disc or leaves its
edges in it, a crown is rough, and a roof or a load is near neither height. Where the mesh does not
have the ground, or is near neither or both, or is not in the cache, the point keeps the height it
had, and its metres are told as undecided.

Only what is in the cache is read; nothing is downloaded. A report says how many metres the mesh was
asked about and what it said, because a machine without the cache decides nothing.
"""
import os

import numpy as np

from .verdict import SLACK, STEEP as CLIMB

SWITCH, SETTINGS, DEFAULT = "TERRAIN3_DISPUTED", ("survey", "either", "photo"), "either"

DISAGREE = 0.35  # m: the survey and LiDAR are one height up to here (what a street may be off its evidence)
FIT = 0.15       # m: the mesh has the ground at a height
CLEAR = 0.2      # m: and the other height is this much further from it
CELL = 0.25      # m, as terrain3_compare.photo.CELL
REACH = 2.5      # m: the disc is wider than any vehicle
ROUGH = 0.12     # m
ENOUGH = 0.75    # of the disc's cells (the widest vehicle, along the middle of it, leaves 0.36 of it free)
STEEP = 0.25     # no street is steeper
BLOCK = 64       # m: the mesh is read in squares of this size
STEP = 0.5       # m of street a point stands for, as expect.STEP
LIDAR, SURVEY, OPEN = "metres the photo mesh has at LiDAR's height", "metres the photo mesh has at the survey's height", "metres the photo mesh leaves undecided"
# (What a report says of the floor on the metres in dispute, whatever the setting.)
AT_SURVEY, AT_LIDAR, AT_NEITHER = "disputed metres at the survey's height", "disputed metres at LiDAR's height", "disputed metres at neither"
UNSTEADY = 0.8   # m: LiDAR's nine cells round a point differ by less where `evidence` reads it
BESIDE = 6       # points either way along the street (3 m) that a floor is looked at for a step at a change of source
SAID = " m from LiDAR, where the photo mesh has the street too (the survey is elsewhere)"


def setting():
    """Which rule it is. A name that is none of them stops the run: it would be judged by another rule than was asked for."""
    s = os.environ.get(SWITCH) or DEFAULT
    if s not in SETTINGS:
        raise ValueError(f"{SWITCH}={s}: it is one of {', '.join(SETTINGS)}")
    return s


def seen(box, crs):
    """The top of the cached mesh over a box, a height for each CELL (not finite: nothing there)."""
    from terrain3_compare.photo import photo
    return photo(box, crs)[0]


def ground(top, box, p):
    """The mesh's height at each point where it is flat ground there; NaN elsewhere. `top`: the
    mesh over `box`, which reaches REACH past every point."""
    n = int(REACH / CELL) + 1
    di, dj = (v.ravel() for v in np.mgrid[-n:n + 1, -n:n + 1])
    k = np.hypot(di, dj) * CELL <= REACH
    i, j = (np.floor((p[:, a] - box[a]) / CELL).astype(int)[:, None] + d[k] for a, d in ((1, di), (0, dj)))
    inside = (i >= 0) & (j >= 0) & (i < top.shape[0]) & (j < top.shape[1])
    z = np.where(inside, top[np.clip(i, 0, top.shape[0] - 1), np.clip(j, 0, top.shape[1] - 1)], np.nan).astype(float)
    there = np.isfinite(z)
    z = np.where(there, z, 0.0)
    at = np.stack([np.ones(z.shape), (j + 0.5) * CELL + box[0] - p[:, :1], (i + 0.5) * CELL + box[1] - p[:, 1:2]], -1)
    # (The plane of what most cells agree on: from those within a metre of the middle one, closer each time.)
    middle = np.array([np.median(v[t]) if t.any() else 0.0 for v, t in zip(z, there)])
    use = there & (np.abs(z - middle[:, None]) < 1.0)
    for near in (0.5, 0.3, 0.2, *[ROUGH] * 5):
        c = np.linalg.solve(np.einsum("nki,nk,nkj->nij", at, use * 1.0, at) + 1e-6 * np.eye(3), np.einsum("nki,nk->ni", at, z * use)[..., None])[..., 0]
        off = np.abs(z - np.einsum("nki,ni->nk", at, c))
        use = there & (off < near)
    flat = ((there & (off <= ROUGH)).mean(1) >= ENOUGH) & (np.hypot(c[:, 1], c[:, 2]) <= STEEP)
    return np.where(flat, c[:, 0], np.nan)


def heights(p, crs):
    """The mesh's ground at each of the points (NaN: it does not have it), read in squares on whole metres."""
    z = np.full(len(p), np.nan)
    if crs is None or not len(p):
        return z
    of = np.floor(p / BLOCK).astype(int)
    for q in np.unique(of, axis=0):
        k = np.flatnonzero((of == q).all(1))
        box = [*np.floor(p[k].min(0) - REACH - 1), *np.ceil(p[k].max(0) + REACH + 1)]
        z[k] = ground(seen(box, crs), box, p[k])
    return z


def side(survey, lidar, mesh):
    """Which of the two heights the mesh has: 1 LiDAR's, -1 the survey's, 0 it doesn't say."""
    a, b = np.abs(survey - mesh), np.abs(lidar - mesh)
    with np.errstate(invalid="ignore"):
        return np.where((b <= FIT) & (a - b >= CLEAR), 1, np.where((a <= FIT) & (b - a >= CLEAR), -1, 0))


def lidar_at(lidar, p):
    """LiDAR's cell at each point, as `evidence` reads it; NaN outside."""
    i, j = np.round(p[:, 1] - lidar["y0"]).astype(int), np.round(p[:, 0] - lidar["x0"]).astype(int)
    z = lidar["z"]
    ok = (i >= 0) & (j >= 0) & (i < z.shape[0]) & (j < z.shape[1])
    return np.where(ok, z[np.clip(i, 0, z.shape[0] - 1), np.clip(j, 0, z.shape[1] - 1)], np.nan)


def steady(lidar, p):
    """Whether LiDAR is read at each point by `evidence`'s own test of it: its nine cells there within UNSTEADY."""
    c = [lidar_at(lidar, p + (a, b)) for a in (-1, 0, 1) for b in (-1, 0, 1)]
    return np.max(c, 0) - np.min(c, 0) < UNSTEADY


def contested(data, routes, points):
    """[(route's number, points, survey's height, LiDAR's)]: where each open street's evidence is the survey's and LiDAR disagrees."""
    out = []
    for n, (rid, mode, line, z, _) in enumerate(routes):
        if mode != "road" or not hasattr(z, "how"):
            continue
        p = points(line)
        want, slack = np.array([z(q) for q in p], float).T
        low = lidar_at(data["lidar"], p)
        # (`how` over nought: a point of open ground whose height is a surveyed edge's.)
        k = np.flatnonzero((slack == 0) & (np.abs(want - low) > DISAGREE) & np.array([z.how(q) > 0 for q in p]))
        if len(k):
            out.append((n, p[k], want[k], low[k]))
    return out


def settle(data, routes, points):
    """`routes` (`expect.evidence`), each open street that is in dispute anywhere with its points in dispute
    (`ridden`), and {route: what is told of it}. With "photo" such a street is measured at every point against
    what the mesh has, and {LIDAR, SURVEY, OPEN: metres} are told."""
    asked, told, routes = contested(data, routes, points), {}, list(routes)
    for n, p, want, low in asked:
        rid, mode, line, z, level = routes[n]
        ok = steady(data["lidar"], p)
        told[rid] = {}
        routes[n] = rid, mode, line, instead(z, {}, disputed={tuple(q): (float(a), float(b) if k else np.nan) for q, a, b, k in zip(p, want, low, ok)},
                                             survey=z, lidar=lambda q: lidar_at(data["lidar"], q)), level
    if not asked or setting() != "photo":
        return routes, told
    mesh = heights(np.vstack([p for _, p, _, _ in asked]), data.get("manifest", {}).get("crs"))
    start = 0
    for n, p, want, low in asked:
        says = side(want, low, mesh[start:start + len(p)])
        start += len(p)
        rid, mode, line, z, level = routes[n]
        told[rid] |= {name: round(float((says == v).sum()) * STEP, 1) for name, v in ((LIDAR, 1), (SURVEY, -1), (OPEN, 0))}
        routes[n] = rid, mode, line, instead(z, {tuple(q): float(h) for q, h in zip(p[says == 1], low[says == 1])}), level
    return routes, told


def instead(z, swap, **more):
    """A route's height function with LiDAR's height at the points in `swap`."""
    def at(p):
        h = swap.get(tuple(p))
        return z(p) if h is None else (h, 0.0)
    at.__dict__.update(z.__dict__, by_lidar=swap, **more)
    return at


def ridden(rid, z, pts, bad, reach, told):
    """The problems of a street's ride (`expect.ride`) that are left by the setting, and in `told` where its floor
    is on the points in dispute. `reach`: how far a street may be from its evidence."""
    disputed = getattr(z, "disputed", None)
    if not disputed or not len(pts):
        return bad
    xy, h = pts[:, :2], pts[:, 2].copy()
    bare = {tuple(at) for c, at, *_ in bad if c == "support"}
    h[[tuple(q) in bare for q in xy]] = np.nan  # (no floor there, whatever height it was given)
    a, b = np.array([disputed.get(tuple(q), (np.nan, np.nan)) for q in xy]).T
    here = np.isfinite(a)
    by_survey = here & (np.abs(h - a) <= reach)
    by_lidar = here & (np.abs(h - b) <= reach)
    only = by_lidar & ~by_survey
    steep = stepped(z, xy, h, only)
    # (Where it goes from the one to the other: between two points that are at one of them only.)
    one = np.flatnonzero(only | by_survey & ~by_lidar)
    changes = [(i, j) for i, j in zip(one[:-1], one[1:]) if only[i] != only[j]]
    metres = lambda k: round(float(k.sum()) * STEP, 1)
    told[rid] |= {AT_SURVEY: metres(by_survey), AT_LIDAR: metres(only), AT_NEITHER: metres(here & ~by_survey & ~only),
                  "at": np.round(xy[here][here.sum() // 2], 1).tolist(),
                  "changes": [{"at": np.round(xy[j], 1).tolist(), "over": round(float(j - i) * STEP, 1), "steep": bool(steep[i:j + 1].any())} for i, j in changes]}
    if setting() != "either":
        return bad
    point, left = {tuple(q): i for i, q in enumerate(xy)}, []
    for c, at, z_, text in bad:
        i = point.get(tuple(at), -1)
        if c == "evidence" and here[i] and i >= 0:
            if only[i] and not steep[i]:
                continue
            text += f", {h[i] - b[i]:+.2f} m from LiDAR's" + (", which it steps to" if only[i] else "") if np.isfinite(b[i]) else ", where LiDAR is not steady"
        left.append((c, at, z_, text))
    return left


def stepped(z, xy, h, only):
    """At which of the points `only` at LiDAR's height the floor steps: it rises or falls from there to a point of the
    street BESIDE it by more than a street does, and neither the survey nor LiDAR does so between the two."""
    out = np.zeros(len(xy), bool)
    if not only.any():
        return out
    near = np.zeros(len(xy), bool)
    for i in np.flatnonzero(only):
        near[max(i - BESIDE, 0):i + BESIDE + 1] = True
    a, b = np.full(len(xy), np.nan), np.full(len(xy), np.nan)
    # (Both only where a surveyed edge gives the height of open ground. Elsewhere the evidence is LiDAR's or a line between
    # ends, so that it steps itself where it changes source, and under a deck LiDAR is not read.)
    near[near] = [z.how(q) > 0 for q in xy[near]]
    a[near], b[near] = [z.survey(q)[0] for q in xy[near]], z.lidar(xy[near])
    for i in np.flatnonzero(only):
        for j in range(max(i - BESIDE, 0), min(i + BESIDE + 1, len(xy))):
            most = CLIMB * np.hypot(*(xy[i] - xy[j])) + SLACK
            rise = h[i] - h[j]
            # (A source with no height there does not say that it steps too.)
            if abs(rise) > most and not abs(rise - (a[i] - a[j])) <= most and not abs(rise - (b[i] - b[j])) <= most:
                out[i] = True
    return out


def listed(told):
    """What a report has of the disputed metres: {by, m: {name: metres}, ways: {route: what is told of it}}."""
    m = {}
    for v in told.values():
        for k, x in v.items():
            if isinstance(x, float):
                m[k] = round(m.get(k, 0.0) + x, 1)
    return {"by": setting(), "m": m, "changes of source": sum(len(v.get("changes", ())) for v in told.values()), "ways": told}


def tell(problems, notes, told, routes):
    """Adds the metres (`settle`'s) to the routes' notes, and says of each problem measured against LiDAR that it is."""
    for rid, v in told.items():
        if rid in notes:
            notes[rid] |= {k: x for k, x in v.items() if isinstance(x, float)}
    swap = {rid: z.by_lidar for rid, _, _, z, _ in routes if hasattr(z, "by_lidar")}
    for p in problems:
        if p.check == "evidence" and tuple(p.at[:2]) in swap.get(p.route, {}):
            p.detail = p.detail.replace(" m from the surveyed height", SAID)
