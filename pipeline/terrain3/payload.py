"""A solved window as the game loads it: tiles/<k>.solved.bin.gz, one for each map tile.

Four bytes with the header's length, the header (JSON), then what it lists: triangles to
draw, by look (float32 positions, x, y, height, and int8 normals), and the floors of each
level (float32), which are the heights and the collision alike.
"""
import gzip
import json
import struct

import numpy as np
import shapely

from .afoot import TREAD, levels
from .corridors import DRIVEN, JOIN, MODES, WALKED
from .oracle import Mesh

FORMAT = 1
# (What the game draws each surface with.)
LOOK = {"ballast": ("#99948a", "gravel"), "bed": ("#5d5750", "gravel"), "asphalt": ("#7a797a", "asphalt"), "paving": ("#92908c", "slabs"), "grass": ("#6e8a4e", "grass"), "earth": ("#a39a80", "gravel"),
        "tread": ("#9c9a95", "concrete"), "riser": ("#76736d", "concrete"),
        "wall": ("#a19c90", "concrete"), "lining": ("#a59f93", "concrete"), "soffit": ("#8e8b84", "concrete"), "kerb": ("#aba79e", "flat"),
        "sleeper": ("#918577", "flat"), "web": ("#695447", "flat"), "head": ("#c4beb1", "railHead"), "railing": ("#6d716f", "flat")}
GAUGE = 0.755      # m: the rails' middles from the track's
TRACK = {"web": (0.045, 0.2), "head": 0.2}  # m over the bed
STATION, TIES = 1.0, 0.6  # m along a track: its cross-sections, its sleepers
BED = 0.04          # m: the ballast round the sleepers, over the formation
RAILING = 1.1      # m high
FALL = 0.6         # m: a drop with a railing
FLOORS = ("ballast", "asphalt", "paving", "grass", "earth", "stairs")  # ("stairs": walked on as a slope, drawn as steps)


def quad(a, b, c, d):
    return [np.array([a, b, c]), np.array([a, c, d])]


def ribbon(p, left, a, b, za, zb):
    """A strip along points between two offsets to the left, at two heights over them."""
    A = np.column_stack([p[:, :2] + left * a, p[:, 2] + za])
    B = np.column_stack([p[:, :2] + left * b, p[:, 2] + zb])
    out = []
    for k in range(len(p) - 1):
        out += quad(A[k], B[k], B[k + 1], A[k + 1])
    return out


def stretches(line, lines):
    """[(from, to)] of an axis between the tiles' edges: cut exactly where it crosses one, so
    that the track of two tiles meets there. `lines`: the edges' (x's, y's)."""
    p = shapely.get_coordinates(line)
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    cuts = [0.0, s[-1]]
    for v, edges in zip(p.T, lines):
        for e in edges:
            k = np.flatnonzero((v[:-1] < e) != (v[1:] < e))
            cuts += (s[k] + (e - v[k]) / (v[k + 1] - v[k]) * (s[k + 1] - s[k])).tolist()
    cuts = np.unique(cuts)
    return [(a, b) for a, b in zip(cuts[:-1], cuts[1:]) if b - a > 1e-6]


def tracks(profiles, out, lines=((), ())):
    """[(kind, triangle)] of the rails and sleepers in the built area, the tracks' axes in it,
    and for each triangle the point of its axis that says which tile draws it. `lines`: the
    x's and y's of the tiles' edges."""
    made, axes, home = [], [], []
    shapely.prepare(out)
    x0, y0, x1, y1 = shapely.bounds(out)
    lines = [sorted({*edges, *ends}) for edges, ends in zip(lines, ((x0, x1), (y0, y1)))]
    for p in profiles:
        # (A track shorter than two of JOIN is a point where axes meet: it has no rails.)
        if p.c.mode not in ("rail", "tram") or p.c.line.length < 2 * JOIN:
            continue
        for a, b in stretches(p.c.line, lines):
            middle = p.c.at(np.array([(a + b) / 2]))[0]
            if not shapely.intersects_xy(out, *middle):
                continue
            # (To the very ends: a station short of them left up to a metre without rails.)
            s = np.arange(np.floor(a / STATION) + 1, np.ceil(b / STATION)) * STATION
            s = np.r_[a, s[(s > a + 0.01) & (s < b - 0.01)], b]

            def across(s):
                """The axis' direction, from both sides of a station: the same in both tiles."""
                t = p.c.at(np.minimum(s + STATION / 2, p.c.line.length)) - p.c.at(np.maximum(s - STATION / 2, 0))
                return t / np.maximum(np.hypot(*t.T), 1e-9)[:, None]
            t = across(s)
            left = np.column_stack([-t[:, 1], t[:, 0]])
            q = np.column_stack([p.c.at(s), p.running(s) - p.bed])
            axes.append((p.c.mode, q))
            if p.c.mode == "tram":
                continue  # The game's own grooved rails are laid on the solved street.
            for r in (-GAUGE, GAUGE):
                made += [("head", x) for x in ribbon(q, left, r - 0.0375, r + 0.0375, TRACK["head"], TRACK["head"])]
                for e in (-0.0375, 0.0375):
                    made += [("web", x) for x in ribbon(q, left, r + e, r + e, *TRACK["web"])]
            made += [("bed", x) for x in ribbon(q, left, -1.6, 1.6, BED, BED)]
            # (Half a space from either end, so the sleepers go on past it evenly.)
            n = int(round((b - a) / TIES))
            d = a + (np.arange(n) + 0.5) * (b - a) / max(n, 1)
            for m, u, z in zip(p.c.at(d), across(d), p.running(d) - p.bed) if n else ():
                v = np.array([-u[1], u[0]])
                c = lambda along, across, up: np.array([*(m + u * along + v * across), z + up])
                made += [("sleeper", x) for x in quad(c(-.13, -1.3, .09), c(.13, -1.3, .09), c(.13, 1.3, .09), c(-.13, 1.3, .09))]
                for e in (-.13, .13):
                    made += [("sleeper", x) for x in quad(c(e, -1.3, 0), c(e, 1.3, 0), c(e, 1.3, .09), c(e, -1.3, .09))]
            home += [middle] * (len(made) - len(home))
    return made, axes, np.array(home).reshape(-1, 2)


def steps(mesh):
    """[(kind, triangle)] of the treads and risers over the slopes that stairs are walked on
    as: each floor triangle cut where its flight has climbed another step."""
    flights, made = {}, []
    for t, owner, kind in zip(mesh.t, mesh.owner, mesh.kind):
        if kind == "stairs":
            flights.setdefault(owner, []).append(np.asarray(t))
    for tris in flights.values():
        # (A straight flight is one plane, but for rounding: the steps are then as straight.)
        p = np.array(tris).reshape(-1, 3)
        q = np.column_stack([p[:, :2] - p[:, :2].mean(0), np.ones(len(p))])
        was = {tuple(np.round(v[:2], 3)): v[2] for v in p}
        level = q @ np.linalg.lstsq(q, p[:, 2], rcond=None)[0]
        if np.abs(level - p[:, 2]).max() < 0.15:
            tris = list(np.column_stack([p[:, :2], level]).reshape(-1, 3, 3))
        z = np.array(tris)[:, :, 2]
        low, count = z.min(), max(int(round(np.ptp(z) / TREAD)), 1)
        high = max(np.ptp(z) / count, 1e-6)
        rim = {}
        for t in tris:
            for a, b in ((0, 1), (1, 2), (2, 0)):
                e = tuple(sorted((tuple(np.round(t[a], 3)), tuple(np.round(t[b], 3)))))
                rim[e] = rim.get(e, 0) + 1

        def cut(poly, n):
            """What of a polygon is on step n, and where it goes on to the next."""
            for sign, at in ((1, low + n * high), (-1, low + (n + 1) * high)):
                new, d = [], [sign * (p[2] - at) for p in poly]
                for i, p in enumerate(poly):
                    q, e = poly[(i + 1) % len(poly)], d[(i + 1) % len(poly)]
                    if d[i] >= 0:
                        new.append(p)
                    if d[i] * e < 0:
                        new.append(p + (q - p) * d[i] / (d[i] - e))
                poly = new
            return poly
        on = lambda p, up: np.array([p[0], p[1], up])
        for t in tris:
            for n in range(max(int((t[:, 2].min() - low) / high - 1e-6), 0), min(int((t[:, 2].max() - low) / high + 1e-6), count - 1) + 1):
                p, top = cut(list(t), n), low + (n + 0.5) * high
                made += [("tread", np.array([on(p[0], top), on(p[i], top), on(p[i + 1], top)])) for i in range(1, len(p) - 1)]
                edge = [q for q in p if abs(q[2] - low - (n + 1) * high) < 1e-6]
                if n + 1 < count and len(edge) == 2:
                    made += [("riser", x) for x in quad(on(edge[0], top), on(edge[1], top), on(edge[1], top + high), on(edge[0], top + high))]
        # (Beside a step the wall begins at the slope: down to the step it is the step's.)
        for (a, b), uses in rim.items():
            if uses == 1:
                a, b = np.array(a), np.array(b)
                for n in range(max(int((min(a[2], b[2]) - low) / high - 1e-6), 0), min(int((max(a[2], b[2]) - low) / high + 1e-6), count - 1) + 1):
                    p, top = cut([a, b], n), low + (n + 0.5) * high
                    if len(p) >= 2:
                        # (To the floor beside it, as that was before the rounding was taken out.)
                        way = [np.hypot(*(v - a)[:2]) / max(np.hypot(*(b - a)[:2]), 1e-9) for v in p[:2]]
                        za, zb = was[tuple(np.round(a[:2], 3))], was[tuple(np.round(b[:2], 3))]
                        p = [on(v, za + (zb - za) * f) for v, f in zip(p[:2], way)]
                        # (Seen from either side: the tread is over the slope, or under it.)
                        made += [("riser", x) for x in (*quad(on(p[0], top), on(p[1], top), p[1], p[0]), *quad(p[0], p[1], on(p[1], top), on(p[0], top)))]
    return made


def brinks(r, mesh):
    """Lines round the openings of stairs and ramps, at the floor beside them, where it is a fall."""
    open_ = [shapely.Polygon(np.asarray(t)[:, :2]) for t, o, l in zip(r.mesh.t, r.mesh.owner, r.mesh.level) if l == 0 and str(o).startswith("walk/")]
    out = []
    for part in shapely.get_parts(shapely.union_all(open_, grid_size=0.01)) if open_ else ():
        for ring in (part.exterior, *part.interiors) if part.geom_type == "Polygon" and part.area > 1 else ():
            c = shapely.get_coordinates(shapely.line_interpolate_point(ring, np.linspace(0, ring.length, max(int(ring.length / 0.5), 4))))
            z = np.full(len(c), np.nan)
            for k, xy in enumerate(c):
                t = c[min(k + 1, len(c) - 1)] - c[max(k - 1, 0)]
                n = np.array([-t[1], t[0]]) / max(np.hypot(*t), 1e-9) * 0.3
                beside = [max((v for v, _ in mesh.heights(*(xy + s * n))), default=np.nan) for s in (-1, 1)]
                if abs(beside[0] - beside[1]) > FALL:
                    z[k] = max(beside)
            cut = np.flatnonzero(np.diff(np.r_[False, np.isfinite(z), False].astype(int)))
            out += [np.column_stack([c, z])[a:b] for a, b in zip(cut[::2], cut[1::2]) if b - a > 1]
    return out


def railings(r, data, out, axes):
    """Thin railings along surveyed ones, and along every edge of a deck with a fall."""
    mesh = Mesh([t for t, k in zip(r.mesh.t, r.mesh.kind) if k in FLOORS], [0] * sum(k in FLOORS for k in r.mesh.kind))
    paths = []
    for l in data["lines"]:
        p = l["pts"]
        if l["kind"] == "railing" and np.isfinite(p[:, 2]).sum() > 1:
            g = shapely.LineString(p[np.isfinite(p[:, 2])])
            paths.append(shapely.get_coordinates(shapely.line_interpolate_point(g, np.arange(0, g.length, 1.0)), include_z=True))
    for d, shape in r.decks:
        for part in (p for p in shapely.get_parts(shape) if p.geom_type == "Polygon"):
            for ring in (part.exterior, *part.interiors):
                c = shapely.get_coordinates(shapely.line_interpolate_point(ring, np.linspace(0, ring.length, max(int(ring.length), 3))))
                z = d.at(c)
                keep = np.zeros(len(c), bool)
                for k, (xy, h) in enumerate(zip(c, z)):
                    t = c[min(k + 1, len(c) - 1)] - c[max(k - 1, 0)]
                    n = np.array([-t[1], t[0]]) / max(np.hypot(*t), 1e-9)
                    beside = [[v for v, _ in mesh.heights(*(xy + n * o))] for o in (-0.5, 0.5)]
                    keep[k] = sum(any(abs(v - h) < 1 for v in b) for b in beside) == 1
                run = np.flatnonzero(np.diff(np.r_[False, keep, False].astype(int)))
                paths += [np.column_stack([c, z])[a:b] for a, b in zip(run[::2], run[1::2]) if b - a > 1]
    paths += brinks(r, mesh)
    q = np.vstack([np.empty((0, 3)), *(a for _, a in axes)])
    # (Where a path on that floor goes through there is a gap.)
    gaps = shapely.union_all([shapely.LineString(w["pts"][:, :2]) for w in data["ways"] if len(w["pts"]) > 1 and w["tags"].get("highway") in WALKED | DRIVEN and levels(w["tags"]) == (0, 0)])
    shapely.prepare(gaps)
    made = []
    for p in paths:
        ok = shapely.contains_xy(out, *p[:, :2].T)
        for k in range(len(p) - 1):
            a, b = p[k].copy(), p[k + 1].copy()
            if not (ok[k] and ok[k + 1]) or np.hypot(*(b - a)[:2]) > 3:
                continue
            for e in (a, b):  # on the floor it was surveyed on
                f = [v for v, _ in mesh.heights(*e[:2]) if abs(v - e[2]) < 0.6]
                e[2] = min(f, key=lambda v: abs(v - e[2])) if f else e[2]
            m = (a + b) / 2
            near = np.hypot(*(q[:, :2] - m[:2]).T) < MODES["rail"]["half"] + 0.5
            if (near & (np.abs(q[:, 2] - m[2]) < 4)).any():
                continue  # never in a track's way, whatever the record says
            if not gaps.is_empty and shapely.dwithin(gaps, shapely.LineString([a[:2], b[:2]]), 0.6):
                continue
            up = np.array([0, 0, 1.0])
            for lo, hi in ((RAILING - 0.07, RAILING), (0.5, 0.55), (0.0, 0.08)):
                made += [("railing", x) for x in quad(a + up * lo, b + up * lo, b + up * hi, a + up * hi)]
            made += [("railing", x) for x in quad(a, a + (b - a) * 0.05, a + (b - a) * 0.05 + up * RAILING, a + up * RAILING)]
    return made


def normals(t, owner):
    """Each corner's normal: smooth over one owner's floor, flat across an edge of 30°."""
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    unit = n / np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    _, own = np.unique(owner, return_inverse=True)
    key = np.column_stack([np.repeat(own, 3), np.round(t.reshape(-1, 3) * 100).astype(int)])
    _, at = np.unique(key, axis=0, return_inverse=True)
    at = at.ravel()
    total = np.zeros((at.max() + 1, 3))
    np.add.at(total, at, np.repeat(n, 3, axis=0))
    smooth = total[at]
    smooth /= np.maximum(np.linalg.norm(smooth, axis=1), 1e-12)[:, None]
    flat = np.repeat(unit, 3, axis=0)
    return np.where(((smooth * flat).sum(1) > 0.866)[:, None], smooth, flat)


def ground_floor(mesh):
    """The triangles one stands on at the ground's level (as the game has them): those of
    level 0, and the decks that are the ground where they are (`solid.Build.ground`)."""
    level = np.array([-99 if l is None else l for l in mesh.level])
    ground = np.array(getattr(mesh, "ground", [False] * len(level)), bool)[:len(level)]
    return np.asarray(mesh.t, float)[:len(level)][(level == 0) | ground]


def read(blob):
    """(header, [(kind, triangles drawn)], [(level, triangles stood on)]) of a tile's file, as the
    game reads it (`SolvedTile`)."""
    blob = gzip.decompress(blob)
    size = struct.unpack("<I", blob[:4])[0]
    head, at, drawn, stood = json.loads(blob[4:4 + size]), 4 + size, [], []
    for d in head["draw"]:
        drawn.append((d["kind"], np.frombuffer(blob, "<f4", d["triangles"] * 9, at).reshape(-1, 3, 3)))
        at += d["triangles"] * 48
    for f in head["floors"]:
        stood.append((f["level"], np.frombuffer(blob, "<f4", f["triangles"] * 9, at).reshape(-1, 3, 3)))
        at += f["triangles"] * 36
    return head, drawn, stood


def loaded(blobs, t, owner):
    """What the game has of a window, read back from its tiles' files: {"render", "collision":
    (triangles, their owners)}. The two are not the same: stairs are drawn as steps and walked on
    as a slope, a wall is drawn and stops nobody. (A floor that two tiles have, or two levels,
    once.) `t`, `owner`: `write`'s, for the names."""
    names = {x.tobytes(): o for x, o in zip(np.asarray(t, "<f4"), owner)}
    out = {"render": {}, "collision": {}}
    for blob in blobs:
        _, drawn, stood = read(blob)
        for name, parts in (("render", drawn), ("collision", stood)):
            out[name].update({x.tobytes(): x for _, ts in parts for x in ts})
    return {name: (np.array(list(have.values()), float).reshape(-1, 3, 3), [names[k] for k in have]) for name, have in out.items()}


def reached(low, high, origin, tile, least=0.01):
    """(first, past the last) of the tiles along an axis that a span goes over by `least` m or more."""
    return int(np.floor((low + origin + least) / tile)), int(np.ceil((high + origin - least) / tile))


def write(folder, r, data, output, tile, index):
    """{path: bytes}. `tile`: metres a side; `index`: the map's origin."""
    out = shapely.union_all([shapely.box(*b) for b in output])
    west, south, east, north = shapely.bounds(out)
    grid = [np.arange(np.floor((a + o) / tile), np.ceil((b + o) / tile) + 1) * tile - o for a, b, o in ((west, east, index["origin"][0]), (south, north, index["origin"][1]))]
    track, axes, home = tracks(r.profiles, out, grid)
    extra = track + steps(r.mesh) + railings(r, data, out, axes)
    t = np.concatenate([np.array(r.mesh.t), np.array([x for _, x in extra]).reshape(-1, 3, 3)])
    kind = np.array(r.mesh.kind + [k for k, _ in extra], object)
    owner = np.array(r.mesh.owner + [k for k, _ in extra], object)
    level = np.array([-99 if l is None else l for l in r.mesh.level] + [-99] * len(extra))
    ground = np.r_[np.array(getattr(r.mesh, "ground", [False] * len(r.mesh.level)), bool), np.zeros(len(extra), bool)]
    n = normals(t, owner)
    # (A track is its axis' tile's, with what of its sleepers and rails lies over the edge.)
    middle = t.mean(1)
    middle[len(r.mesh.t):len(r.mesh.t) + len(home), :2] = home
    i, j = (np.floor((middle[:, k] + index["origin"][k]) / tile).astype(int) for k in (0, 1))
    files = {}
    # (And those the output goes over with no triangle's middle in them: a strip past an edge,
    # where the ground is the solved one too. Not for the rounding of an edge.)
    over = {(a, b) for x0, y0, x1, y1 in output for a in range(*reached(x0, x1, index["origin"][0], tile)) for b in range(*reached(y0, y1, index["origin"][1], tile))}
    for a, b in sorted({*zip(i.tolist(), j.tolist())} | over):
        here = (i == a) & (j == b)
        box = [a * tile - index["origin"][0], b * tile - index["origin"][1], (a + 1) * tile - index["origin"][0], (b + 1) * tile - index["origin"][1]]
        rects = [[max(q[0], box[0]), max(q[1], box[1]), min(q[2], box[2]), min(q[3], box[3])] for q in output]
        head, body = {"format": FORMAT, "rects": [q for q in rects if q[0] < q[2] and q[1] < q[3]], "draw": [], "floors": []}, []
        for k in LOOK:
            m = np.flatnonzero(here & (kind == k))
            if len(m):
                head["draw"].append({"kind": k, "color": LOOK[k][0], "pattern": LOOK[k][1], "triangles": len(m)})
                body.append(t[m].astype("<f4").tobytes())
                pad = np.zeros((len(m) * 3, 4), "i1")
                pad[:, :3] = np.round(n.reshape(-1, 3, 3)[m].reshape(-1, 3) * 127)
                body.append(pad.tobytes())
        # (Drawn once, by the tile a triangle's middle is in; stood on from both sides of a
        # border, so each tile has the floors of all that reach into it.)
        reach = (t[:, :, 0].max(1) >= box[0]) & (t[:, :, 0].min(1) <= box[2]) & (t[:, :, 1].max(1) >= box[1]) & (t[:, :, 1].min(1) <= box[3])
        if not here.any() and not (reach & ((level > -99) | ground)).any():
            continue  # (nothing of it: the tile's own ground stays)
        for l in sorted({*level[reach].tolist(), *([0] if (reach & ground).any() else [])} - {-99}):
            # (The ground's level has the decks that are the ground too: an embankment's top.)
            m = np.flatnonzero(reach & ((level == l) | (ground if l == 0 else False)))
            head["floors"].append({"level": int(l), "triangles": len(m)})
            body.append(t[m].astype("<f4").tobytes())
        h = json.dumps(head, separators=(",", ":")).encode()
        h += b" " * (-(len(h) + 4) % 4)
        files[f"{a}_{b}"] = gzip.compress(struct.pack("<I", len(h)) + h + b"".join(body), 6, mtime=0)
    for k, blob in files.items():
        (folder / "tiles").mkdir(parents=True, exist_ok=True)
        (folder / "tiles" / f"{k}.solved.bin.gz").write_bytes(blob)
    return {k: len(v) for k, v in files.items()}, (t, owner, kind)
