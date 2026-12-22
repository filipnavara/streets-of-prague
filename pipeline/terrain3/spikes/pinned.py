"""Spike (b) of docs/terrain-v3-city.md, Phase S: pinned transport.

Tile A of a 2 x 2 block is solved first; the coefficients it owns (the seam rule: anchor at
station (c - 1) h, b = 60 m) are frozen, and its neighbours B and C are solved with them
eliminated (`fit.solve(fixed=)`). The block is also solved as one window, and the two are
compared: on the tile edges, along every profile, and in the decisions made after the solve.

The atlas does not exist yet, so global stations come from chains of a record read once
round both blocks: each window's corridor is put on the chain it lies on, and its knots on
that chain's stations.

    python -m terrain3.spikes.pinned solve KEY [--full]   # one window: A, B1, ..., J1, J2
    python -m terrain3.spikes.pinned run [--full] [--jobs 4]
    python -m terrain3.spikes.pinned report
"""
import argparse
import json
import pickle
import sys
import time
import traceback
from pathlib import Path

import numpy as np
import shapely

from . import records as R
from .. import corridors as C
from ..sources import OUT

HERE = OUT / "spikes" / "pinned"
FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "terrain3_spikes.json"
TILE, B, MARGIN = 250.0, 60.0, 300.0
ORIGIN = (17313.84, 13069.33)   # tile metres = map metres + this


def stage(i, j):
    """A if i and j are both even, B if exactly one is odd, C if both are odd."""
    return "ABC"[i % 2 + j % 2]


def spec():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))["pinned"]


def tile_box(i, j):
    return [i * TILE - ORIGIN[0], j * TILE - ORIGIN[1], (i + 1) * TILE - ORIGIN[0], (j + 1) * TILE - ORIGIN[1]]


def around(box, m):
    """A window round a box, on whole metres (so the LiDAR is sliced on its own grid)."""
    return [int(np.floor(box[0] - m)), int(np.floor(box[1] - m)), int(np.ceil(box[2] + m)), int(np.ceil(box[3] + m))]


def owner(xy, tiles=None):
    """The tile that owns a coefficient anchored at a point: the earliest stage whose square
    expanded by b holds it (ties within a stage can't happen: 2b < 250)."""
    X, Y = xy[0] + ORIGIN[0], xy[1] + ORIGIN[1]
    best = None
    for i in range(int(np.floor((X - B) / TILE)), int(np.floor((X + B) / TILE)) + 1):
        for j in range(int(np.floor((Y - B) / TILE)), int(np.floor((Y + B) / TILE)) + 1):
            if i * TILE - B <= X <= (i + 1) * TILE + B and j * TILE - B <= Y <= (j + 1) * TILE + B:
                if best is None or stage(i, j) < stage(*best):
                    best = (i, j)
    return best


# ---------------------------------------------------------------- the stand-in atlas
def union_record():
    path = HERE / "union.pkl"
    if path.exists():
        return pickle.loads(path.read_bytes())
    tiles = [(i, j) for b in spec()["blocks"].values() for i, j in b["tiles"]]
    box = [min(tile_box(*t)[0] for t in tiles), min(tile_box(*t)[1] for t in tiles), max(tile_box(*t)[2] for t in tiles), max(tile_box(*t)[3] for t in tiles)]
    box = around(box, MARGIN + 50)
    t0 = time.perf_counter()
    d = R.read_box(box)
    d["box"] = box
    HERE.mkdir(parents=True, exist_ok=True)
    path.write_bytes(pickle.dumps(d, protocol=5))
    print("read", box, round(time.perf_counter() - t0, 1), "s")
    return d


def chains(d):
    """The block's routes as the atlas would have them: [(mode, line, members)]."""
    path = HERE / "chains.pkl"
    if path.exists():
        return pickle.loads(path.read_bytes())
    from ..build import restrict
    found, _ = C.routes(restrict(d, d["box"]))
    out = [(c.mode, c.line, [m.split("~")[0] for m in c.sources]) for c in found]
    path.write_bytes(pickle.dumps(out, protocol=5))
    return out


class Pin:
    """What `solve_window(fixed=)` asks: global knots for each strip, and frozen values."""

    def __init__(self, atlas, known=None, owners=()):
        self.atlas = atlas
        self.by = {}
        for g, (_, _, members) in enumerate(atlas):
            for m in members:
                self.by.setdefault(m, []).append(g)
        self.known, self.owners = known or {}, set(owners)
        self.frames, self.keys, self.report = {}, {}, {"no chain": [], "bent": [], "twice": [], "missing": [], "part": 0}

    def frame(self, c):
        """(chain, o, sense): global station = o + sense * station, or None."""
        if c.id in self.frames:
            return self.frames[c.id]
        s = np.linspace(0, c.line.length, max(int(c.line.length / 2), 2) + 1)
        xy = c.at(s)
        best = None
        for g in sorted({g for m in c.sources for g in self.by.get(m.split("~")[0], ())}):
            line = self.atlas[g][1]
            on = shapely.distance(line, shapely.points(xy)) < 0.05
            if on.sum() >= 2 and (best is None or on.sum() > best[1].sum()):
                best = (g, on)
        if best is None:
            self.report["no chain"].append(c.id)
            self.frames[c.id] = None
            return None
        g, on = best
        line = self.atlas[g][1]
        q = shapely.line_locate_point(line, shapely.points(xy[on]))
        if line.is_ring:  # (a loop has no free end: unwrap where its stations start again)
            L = line.length
            q = q[0] + np.r_[0, np.cumsum((np.diff(q) + L / 2) % L - L / 2)]
        sense = 1.0 if np.polyfit(s[on], q, 1)[0] > 0 else -1.0
        o = float(np.median(q - sense * s[on]))
        if line.is_ring:
            o %= line.length
            q = q + np.round((o + sense * s[on] - q) / line.length) * line.length
        off = np.abs(q - (o + sense * s[on])).max()
        if off > 0.05:
            self.report["bent"].append((c.id, round(float(off), 3)))
        self.frames[c.id] = (g, o, sense)
        return self.frames[c.id]

    def shifts(self, c, shape):
        f = self.frame(c)
        if f is None:
            return {}
        _, o, sense = f
        step, cross, _ = shape
        phase = lambda h: float((o if sense > 0 else -o) % h)
        return {"shift": phase(step), "cshift": phase(cross) if cross else 0.0}

    def key_of(self, c, strip):
        """{unknown: (chain, part, "h" or "x", knot, cut)} of a strip. `cut`: the global
        station of the piece's own cut nearest the anchor (None if never cut), so that two
        pieces of one chain either side of a short bridge keep their knots apart."""
        f = self.frame(c)
        if f is None:
            return {}
        g, o, sense = f
        cuts = [o + sense * v for v in c.cuts]
        middle = o + sense * c.line.length / 2
        out = {}
        for k, s, kind in strip.anchors():
            h = strip.step if kind == "h" else strip.cross
            at = o + sense * s
            cut = min(cuts, key=lambda v: abs(v - at)) if cuts else None
            side = None if cut is None else "+" if middle > cut else "-"
            out[k] = (g, c.part, kind, int(round(at / h)), None if cut is None else round(cut * 2) / 2, side)
        return out

    def anchor(self, key):
        g, _, kind, q = key[:4]
        line = self.atlas[g][1]
        at = q * (SHAPE_STEP[self.atlas[g][0]][0 if kind == "h" else 1])
        if line.is_ring:
            at %= line.length
        if 0 <= at <= line.length:
            return shapely.get_coordinates(line.interpolate(at))[0]
        end = 0.0 if at < 0 else line.length
        a = shapely.get_coordinates(line.interpolate(end))[0]
        b = shapely.get_coordinates(line.interpolate(min(max(end + (1 if at < 0 else -1), 0), line.length)))[0]
        u = (a - b) / max(np.hypot(*(a - b)), 1e-9)
        return a + u * abs(at - end)

    def lookup(self, key):
        """The owner's value for a key: the same piece, else the one piece of the chain that
        has that knot (a route cut in one window and whole in the other), else None."""
        if key in self.known:
            return self.known[key]
        if not hasattr(self, "_index"):
            self._index = {}
            for k, v in self.known.items():
                self._index.setdefault(k[:1] + k[2:4], []).append((k, v))
        g, part, kind, q, cut, side = key
        can = [(k, v) for k, v in self._index.get((g, kind, q), ()) if k[1] == part or not k[1] or not part]
        if len(can) > 1:
            can = [(k, v) for k, v in can if k[4:] == (cut, side)] or can
        if len(can) > 1 and side is not None:
            # (Cut in both, a little apart: the piece on the same side of it.)
            can = [(k, v) for k, v in can if k[5] == side and abs(k[4] - cut) < 3]
        elif len(can) > 1:
            # (Whole here and cut there: the piece on the anchor's side of its cut.)
            at = q * SHAPE_STEP[self.atlas[g][0]][0 if kind == "h" else 1]
            can = [(k, v) for k, v in can if k[4] is None or k[5] == ("+" if at >= k[4] else "-")]
        if len(can) == 1:
            self.report["part"] += 1
            return can[0][1]
        if can:
            self.report.setdefault("ambiguous", []).append(str(key))
        return None

    def values(self, found, strips):
        seen, keys = {}, {}
        for c, st in zip(found, strips):
            for k, key in self.key_of(c, st).items():
                keys[k] = key
                seen.setdefault(key, []).append(k)
        self.keys = keys
        twice = {key for key, ks in seen.items() if len(ks) > 1}
        self.report["twice"] = sorted(map(str, twice))[:50]
        out = {}
        for k, key in keys.items():
            if not self.owners or key in twice:
                continue
            who = owner(self.anchor(key))
            if who not in self.owners:
                continue
            hit = self.lookup(key)
            if hit is None:
                self.report["missing"].append((str(key), who))
                continue
            out[k] = hit
        self.report["fixed"] = len(out)
        return out


from ..build import SHAPE as SHAPE_STEP  # noqa: E402  (knot steps by mode)


# ---------------------------------------------------------------- one window
def jobs():
    """{key: (window box, output boxes, tiles it is pinned to)} in the order they can run."""
    out = {}
    for name, b in spec()["blocks"].items():
        tiles = [tuple(t) for t in b["tiles"]]
        a = next(t for t in tiles if stage(*t) == "A")
        out[f"A_{a[0]}_{a[1]}"] = (a, [], [])
        for t in sorted(tiles, key=lambda t: stage(*t)):
            if stage(*t) == "B":
                out[f"B_{t[0]}_{t[1]}"] = (t, [a], [f"A_{a[0]}_{a[1]}"])
        for t in tiles:
            if stage(*t) == "C":
                bs = [u for u in tiles if stage(*u) == "B"]
                out[f"C_{t[0]}_{t[1]}"] = (t, [a, *bs], [f"A_{a[0]}_{a[1]}", *(f"B_{u[0]}_{u[1]}" for u in bs)])
        out[f"J_{name}"] = (tiles, [], [])
        for t in tiles:  # (each tile alone, nothing pinned: what its window does without the seam rule)
            if stage(*t) != "A":
                out[f"F_{t[0]}_{t[1]}"] = (t, [], [])
    return out


def solve(key, full=False):
    from ..build import restrict, solve_window
    from ..corridors import Unresolved
    from ..fit import Infeasible
    target, pinned_to, deps = jobs()[key]
    tiles = target if isinstance(target, list) else [target]
    boxes = [tile_box(*t) for t in tiles]
    plan = spec().get("plan", 0)
    if plan:
        # (Today the plan is cut to the output: the owner must see every limit on what it owns.)
        boxes = [around([min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)], plan)]
    window = around([min(tile_box(*t)[0] for t in tiles), min(tile_box(*t)[1] for t in tiles), max(tile_box(*t)[2] for t in tiles), max(tile_box(*t)[3] for t in tiles)], spec()["margin"])
    d = union_record()
    atlas = chains(d)
    known = {}
    rec = {"key": key, "tiles": tiles, "window": window, "plan": boxes, "pinned to": pinned_to, "full": full}
    for dep in deps:
        before = pickle.loads((HERE / f"{dep}.{'full' if full else 'transport'}.pkl").read_bytes())
        if "owned" not in before:
            rec.update(status="skipped", why=f"{dep} was not solved")
            _write(key, full, rec)
            return rec
        known.update(before["owned"])
    pin = Pin(atlas, known, pinned_to)
    calls = []
    if full:
        from .. import solid
        original = solid.Surface.on_side

        def logged(self, xy, centre, seen=np.nan, here=None):
            z = original(self, xy, centre, seen, here)
            feet = []
            for m in self.members:
                s, _, far = m.c.locate(np.asarray(centre, float)[None])
                foot = m.c.at(s)[0]
                feet.append(((pin.frames.get(m.c.id) or (None,))[0], m.c.part, foot.tolist(), bool(here(foot)) if here else True))
            calls.append({"surface": self.name, "xy": np.asarray(xy).tolist(), "centre": np.asarray(centre).tolist(), "seen": float(seen), "z": z.tolist(), "feet": feet})
            return z
        solid.Surface.on_side = logged
    t0 = time.perf_counter()
    try:
        data = restrict(d, window)
        rec["read s"] = round(time.perf_counter() - t0, 1)
        r = solve_window(data, boxes, log=lambda *a: None, transport_only=not full, fixed=pin)
    except (Unresolved, Infeasible) as e:
        rec.update(status="refused", cls=type(e).__name__, why=str(e)[:2000], witnesses=getattr(e, "witnesses", None), pin=pin.report)
        rec["solve s"] = round(time.perf_counter() - t0, 1)
        _write(key, full, rec)
        return rec
    except Exception as e:
        rec.update(status="crash", cls=type(e).__name__, why=str(e)[:2000], where=traceback.format_exc()[-3000:], pin=pin.report)
        _write(key, full, rec)
        return rec
    rec["solve s"] = round(time.perf_counter() - t0, 1)
    rec["ms"], rec["status"], rec["pin"] = r.ms, "solved", pin.report
    rec["fit"] = {k: r.fit[k] for k in ("unknowns", "fixed", "observations", "turns")} | {"active": len(r.fit["active"])}
    owned, profiles = {}, []
    for c, st, p in zip(r.found, r.strips, r.profiles):
        keys = pin.key_of(c, st)
        for k, kk in keys.items():
            if tuple(owner(pin.anchor(kk))) in [tuple(t) for t in tiles]:
                owned[kk] = float(r.z[k])
        profiles.append({"id": c.id, "mode": c.mode, "part": c.part, "line": shapely.get_coordinates(c.line), "frame": pin.frames.get(c.id),
                         "step": st.step, "cross": st.cross, "shift": st.shift, "cshift": st.cshift, "h": p.h, "f": p.f,
                         "keys": {k - st.base: v for k, v in keys.items()}, "sheet": c.need["sheet"], "half": c.need["half"]})
    rec["owned"], rec["profiles"] = owned, profiles
    rec["crossings"] = r.crossings
    if full:
        rec["decisions"] = decisions(r, pin, boxes)
        rec["calls"] = calls
    _write(key, full, rec)
    return rec


def decisions(r, pin, boxes):
    """What the solve decided after the heights, in a form free of the window: by chain."""
    from ..build import MODES as _M
    out = {}
    keyed = lambda p: ((pin.frames.get(p.c.id) or (None,))[0], p.c.part)
    surf = []
    for g, s in r.surfaces.items():
        two = any(a.c.line.distance(b.c.line) < 2 * _M["road"]["sheet"] and abs(np.median(a.running(a.c.s)) - np.median(b.running(b.c.s))) > 0.5 for a in s.members for b in s.members)
        surf.append({"name": s.name, "kind": s.kind, "extra": s.extra, "two": bool(two), "members": sorted({keyed(m) for m in s.members}, key=str),
                     "lines": [shapely.get_coordinates(m.c.line) for m in s.members], "member keys": [keyed(m) for m in s.members]})
    out["surfaces"] = surf
    out["decks"] = [(s.name, shapely.to_wkb(p)) for s, p in r.decks]
    out["ground"] = [(s.name, shapely.to_wkb(p)) for s, p in r.ground]
    out["levels"] = dict(getattr(r, "levels", {}) or {})
    out["flights"] = r.flights
    out["dropped piers"] = r.dropped_piers
    out["piers"] = [shapely.to_wkb(p) for p in r.piers]
    out["platforms"] = [(p.name, p.told, round(p.over, 3)) for p in r.platforms]
    land = []
    for k, p in enumerate(r.land.pieces):
        if p["xy"] is not None and p.get("z") is not None and np.ndim(p["z"]):
            land.append((k, np.asarray(p["xy"]), np.asarray(p["z"])))
    out["land"] = land
    out["regions"] = [shapely.to_wkb(g) for g in r.regions]
    level = np.array([l is not None for l in r.mesh.level[:len(r.mesh.t)]] + [False] * (len(r.mesh.t) - len(r.mesh.level)))
    t = np.array(r.mesh.t)
    out["floors"] = (t[level], [r.mesh.owner[k] for k in np.flatnonzero(level)], [r.mesh.level[k] for k in np.flatnonzero(level)])
    return out


def _write(key, full, rec):
    HERE.mkdir(parents=True, exist_ok=True)
    (HERE / f"{key}.{'full' if full else 'transport'}.pkl").write_bytes(pickle.dumps(rec, protocol=5))
    short = {k: v for k, v in rec.items() if k not in ("owned", "profiles", "decisions", "calls", "crossings")}
    print(json.dumps(short, default=str)[:3000], flush=True)


def run(full=False, jobs_=4):
    """Every window in an order that has each one's dependencies done before it."""
    import subprocess
    from concurrent.futures import ThreadPoolExecutor
    union_record(), chains(union_record())
    order = jobs()
    done, pending = set(), {k: v for k, v in order.items() if not k.startswith("F_")}  # (F_: diagnosis only, solved by key)

    def go(key):
        cmd = [sys.executable, "-m", "terrain3.spikes.pinned", "solve", key] + (["--full"] if full else [])
        with open(HERE / f"{key}.{'full' if full else 'transport'}.log", "w", encoding="utf-8") as log:
            subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT)
        return key
    with ThreadPoolExecutor(jobs_) as ex:
        running = {}
        while pending or running:
            for key in [k for k, (_, _, deps) in pending.items() if set(deps) <= done][:max(jobs_ - len(running), 0)]:
                running[key] = ex.submit(go, key)
                del pending[key]
            finished = next(iter(f for f in running.values() if f.done()), None) or None
            if finished is None:
                import concurrent.futures as cf
                cf.wait(list(running.values()), return_when=cf.FIRST_COMPLETED)
                continue
            key = finished.result()
            done.add(key)
            del running[key]
            print("done", key, flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["solve", "run", "report", "prepare"])
    ap.add_argument("key", nargs="?")
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    if a.what == "prepare":
        print(len(chains(union_record())), "chains")
    elif a.what == "solve":
        solve(a.key, a.full)
    elif a.what == "run":
        run(a.full, a.jobs)
    else:
        from .pinned_report import report
        report()
