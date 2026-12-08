"""Checks between a build's stages, against an earlier build, before the mesh pass (council
#16): what the terrain stage changed should be what the code change meant to change, and
the meshes take two hours to find out otherwise.

    .venv/bin/python check_build.py terrain NEW_DATA BASE_DATA [--log NEW_LOG --base-log BASE_LOG] [--tiles a_b,c_d]
                                    [--layer NEW_TERRAIN_JSON --base-layer BASE_TERRAIN_JSON]
    .venv/bin/python check_build.py targets NEW_TARGETS [--base BASE_TARGETS] [--tiles a_b,c_d]

`terrain` (after ipr_terrain.py and layers.py; DATA is a map's public/data):
- the terrain stage's counts (its log's "survey: {...}" line and its tunnels and pieces):
  any that moved more than COUNT_SHIFT, with the count before and after;
- the height lattice at every seam between two tiles: the two tiles share their edge's
  points, so their heights there should agree within EDGE (and so should whether a point is
  plain ground or a terrace); seams that don't, against the earlier build's;
- the bridges and tunnels: each tile's kinds of level (bridge or tunnel, over or under the
  ground), and of the levels both builds have, the heights that moved more than SHIFT;
  with both terrain layers (pipeline/.cache/layers/<area>/terrain.json, December 2026 on),
  the tunnel ways left on the ground by id, and the ways whose level changed sides.

`targets` (after tin-target.mjs): the targets' heights where two of them share an edge.

Prints what it found; exits 1 where something moved that the build didn't mean to move
(unless --waive), 0 otherwise.
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np

COUNT_SHIFT = 0.02  # a terrain count moved more than this share of itself
COUNTS = ("retaining_walls", "wall_tops", "retaining_metres", "wall_points", "bank_points", "floor_points", "portal_faces",
          "cuttings", "street_points", "two_levels", "water_points", "valley_points")
EDGE = 0.05  # m: two tiles' heights at a shared edge point further apart than this
SHIFT = 0.5  # m: a bridge's or tunnel's height moved further than this
TARGET_EDGE = 0.1  # m: the same for the targets


def terrain_counts(log: Path) -> dict:
    """The counts a terrain stage's log gives: its "survey: {...}" dict, the tunnel ways
    it left on the ground, its bridge and tunnel pieces and their levels, its step lines."""
    out = {}
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if line.startswith("survey: {") and line.endswith("}"):
            out.update({k: v for k, v in eval(line[len("survey: "):], {"__builtins__": {}}).items()  # noqa: S307 (our own log)
                        if isinstance(v, (int, float))})
        elif m := re.match(r"(\d+) tunnel ways never go", line):
            out["shallow_tunnels"] = int(m[1])
        elif m := re.match(r"(\d+) bridge and tunnel pieces on up to (\d+) levels", line):
            out["structure_pieces"], out["structure_levels"] = int(m[1]), int(m[2])
        elif m := re.match(r"(\d+) step lines", line):
            out["step_lines"] = int(m[1])
    return out


def compare_counts(new: dict, base: dict) -> list[str]:
    bad = []
    for k in sorted(set(new) & set(base)):
        if k not in COUNTS and k not in ("shallow_tunnels", "structure_pieces", "structure_levels", "step_lines"):
            continue
        a, b = base[k], new[k]
        if a == b:
            continue
        if abs(b - a) > COUNT_SHIFT * max(abs(a), 1) or k in ("shallow_tunnels", "structure_levels"):
            bad.append(f"  {k}: {a} -> {b} ({(b - a) / max(abs(a), 1):+.1%})")
    return bad


class Map:
    """A map's terrain tiles (DATA/<area>_now/tiles)."""

    def __init__(self, data: Path, area="praha"):
        self.dir = data / f"{area}_now"
        self.index = json.loads((self.dir / "index.json").read_text(encoding="utf-8"))
        t = self.index["terrain"]
        self.n, self.unit = t["n"], t.get("unit", 0.1)
        self.with_levels = set(t.get("structures", []))
        self.keys = sorted(p.name[:-len(".height.bin.gz")] for p in (self.dir / "tiles").glob("*.height.bin.gz"))
        self._tiles = {}

    def lattice(self, k):
        """(heights in m, labels) or None."""
        p = self.dir / "tiles" / f"{k}.height.bin.gz"
        if not p.exists():
            return None
        raw = gzip.decompress(p.read_bytes())
        n = self.n
        h = np.frombuffer(raw, "<u2", n * n).reshape(n, n) * self.unit
        lab = np.frombuffer(raw, np.uint8, n * n, offset=2 * n * n).reshape(n, n) if len(raw) >= 3 * n * n else np.zeros((n, n), np.uint8)
        return h, lab

    def tile(self, k):
        if k not in self._tiles:
            p = self.dir / "tiles" / f"{k}.json"
            self._tiles[k] = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        return self._tiles[k]

    def levels(self, k):
        """[(kind, level, heights in m, NaN off it)] for the tile's bridges and tunnels."""
        st = self.tile(k).get("structures") or []
        p = self.dir / "tiles" / f"{k}.levels.bin.gz"
        if not st or not p.exists():
            return []
        n = self.n
        raw = np.frombuffer(gzip.decompress(p.read_bytes()), "<u2").reshape(len(st), n, n)
        return [(s.get("kind"), int(s.get("level", 0)), np.where(r > 0, r / 100 + 100, np.nan)) for s, r in zip(st, raw)]


def seams(m: Map, only=None) -> dict:
    """{(a, b): (max height apart, points whose plain ground or terrace differs)} at every
    seam where two tiles' lattices disagree (with `only`, between two of those tiles)."""
    out, keys = {}, set(m.keys) & (only or set(m.keys))
    for k in sorted(keys):
        i, j = map(int, k.split("_"))
        here = None
        for nk, mine, theirs in ((f"{i + 1}_{j}", (slice(None), -1), (slice(None), 0)), (f"{i}_{j + 1}", (-1, slice(None)), (0, slice(None)))):
            if nk not in keys:
                continue
            here = here or m.lattice(k)
            there = m.lattice(nk)
            if here is None or there is None:
                continue
            d = float(np.max(np.abs(here[0][mine] - there[0][theirs])))
            labs = int(np.sum((here[1][mine] > 1) != (there[1][theirs] > 1)))
            if d > EDGE or labs:
                out[(k, nk)] = (round(d, 2), labs)
    return out


def level_changes(new: Map, base: Map, only=None):
    """Tiles whose kinds of level (bridge or tunnel, over or under) differ, those of them
    that only gained a railway's bridge (more `bridgeTracks` than before: the map's
    railway bridges as decks, osm_area.track_decks, November 2026), and levels both have
    whose heights moved more than SHIFT: three lists of (tile, what)."""
    kinds, rails, moved = [], [], []
    name = lambda c: ", ".join(f"{n} {kind} {'over' if sg > 0 else 'under'}" for (kind, sg), n in sorted(c.items())) or "none"  # noqa: E731
    for k in sorted((new.with_levels | base.with_levels) & (only or new.with_levels | base.with_levels)):
        a = new.levels(k) if k in new.with_levels else []
        b = base.levels(k) if k in base.with_levels else []
        ca = Counter((kind, int(np.sign(lv))) for kind, lv, _ in a)
        cb = Counter((kind, int(np.sign(lv))) for kind, lv, _ in b)
        if ca != cb:
            what = (k, f"{name(cb)} -> {name(ca)}")
            gained = ca - cb
            railway = (not cb - ca and set(gained) == {("bridge", 1)}
                       and len(new.tile(k).get("bridgeTracks") or []) > len(base.tile(k).get("bridgeTracks") or []))
            (rails if railway else kinds).append(what)
        for kind, lv, h in a:
            # Its match: the level of the same number, else of the same kind and side that
            # shares the most points with it, the nearest in height of those (tunnels under
            # one another share them all: 76_38).
            best = None
            for kind2, lv2, h2 in b:
                if kind2 != kind or np.sign(lv2) != np.sign(lv):
                    continue
                both = np.isfinite(h) & np.isfinite(h2)
                if not both.sum():
                    continue
                d = np.abs(h[both] - h2[both])
                score = (lv2 == lv, int(both.sum()), -float(np.median(d)))
                if best is None or score > best[0]:
                    best = (score, int(both.sum()), float(np.max(d)))
            if best and best[2] > SHIFT:
                moved.append((k, f"{kind} level {lv}: {best[2]:.2f} m over {best[1]} points"))
    return kinds, rails, moved


def layer_changes(new_layer: Path, base_layer: Path) -> list[str]:
    a = json.loads(new_layer.read_text(encoding="utf-8"))
    b = json.loads(base_layer.read_text(encoding="utf-8"))
    out = []
    if "shallow" in a and "shallow" in b:
        gone, back = set(a["shallow"]) - set(b["shallow"]), set(b["shallow"]) - set(a["shallow"])
        out += [f"  tunnel way {w} left on the ground (was a tunnel)" for w in sorted(gone, key=str)]
        out += [f"  tunnel way {w} a tunnel again (was left on the ground)" for w in sorted(back, key=str)]
    wa = {w["id"]: w for w in a.get("ways", []) if "id" in w}
    wb = {w["id"]: w for w in b.get("ways", []) if "id" in w}
    if wa and wb:
        for i in sorted(set(wa) & set(wb), key=str):
            if np.sign(wa[i]["level"]) != np.sign(wb[i]["level"]):
                out.append(f"  way {i} ({wa[i]['kind']}): level {wb[i]['level']} -> {wa[i]['level']}")
        out += [f"  way {i} ({wa[i]['kind']}) new" for i in sorted(set(wa) - set(wb), key=str)]
        out += [f"  way {i} ({wb[i]['kind']}) gone" for i in sorted(set(wb) - set(wa), key=str)]
    return out


def check_terrain(args) -> bool:
    ok = True
    if args.log and args.base_log:
        bad = compare_counts(terrain_counts(args.log), terrain_counts(args.base_log))
        print(f"Terrain counts moved more than {COUNT_SHIFT:.0%}: {len(bad)}")
        print("\n".join(bad))
        ok &= not bad
    new, base = Map(args.new), Map(args.base)
    only = set(args.tiles.split(",")) if args.tiles else None
    sn, sb = seams(new, only), seams(base, only)
    worse = {p: v for p, v in sn.items() if p not in sb or v[0] > sb[p][0] + EDGE or v[1] > sb[p][1]}
    print(f"Seams where the two tiles' lattices disagree: {len(sn)} (before {len(sb)}), new or worse {len(worse)}")
    for p, v in sorted(worse.items(), key=lambda kv: -kv[1][0])[:args.list]:
        print(f"  {p[0]} / {p[1]}: {v[0]} m apart, {v[1]} points plain on one side and a terrace on the other (was {sb.get(p, '-')})")
    ok &= not worse
    kinds, rails, moved = level_changes(new, base, only)
    print(f"Tiles whose bridges and tunnels changed kind: {len(kinds)} (and {len(rails)} that only gained a railway's bridge); "
          f"levels whose heights moved over {SHIFT} m: {len(moved)}")
    for k, what in (kinds + moved)[:args.list]:
        print(f"  {k}: {what}")
    ok &= not kinds and not moved
    if args.layer and args.base_layer:
        out = layer_changes(args.layer, args.base_layer)
        print(f"Bridge and tunnel ways that changed (by OSM id): {len(out)}")
        print("\n".join(out[:args.list]))
        ok &= not out
    return ok


def check_targets(args) -> bool:
    import tin_tiles
    tdir = args.new
    keys = sorted(p.name[:-len(".json")] for p in tdir.glob("*.json"))
    want = set(args.tiles.split(",")) if args.tiles else None
    cache = {}

    def target(d, k):
        # (Only a tile's edges are kept: the whole city's targets, twice, ran a Mac out of
        # memory and its disk out of room for the swap, 8 December 2026.)
        if (d, k) not in cache:
            t = tin_tiles.read_target(d, k)
            cache[(d, k)] = None if t is None else {"h": t["h"][[0, -1], :].copy(), "cols": t["h"][:, [0, -1]].copy(), "shape": t["h"].shape}
        return cache[(d, k)]

    def edges(d, ks):
        out = {}
        for k in ks:
            i, j = map(int, k.split("_"))
            for nk, mine, theirs in ((f"{i + 1}_{j}", ("cols", 1), ("cols", 0)), (f"{i}_{j + 1}", ("h", 1), ("h", 0))):
                if want is not None and k not in want and nk not in want:
                    continue
                a, b = target(d, k), target(d, nk)
                if a is None or b is None or a["shape"] != b["shape"]:
                    continue
                with np.errstate(invalid="ignore"):
                    ea = a[mine[0]][:, mine[1]] if mine[0] == "cols" else a[mine[0]][mine[1]]
                    eb = b[theirs[0]][:, theirs[1]] if theirs[0] == "cols" else b[theirs[0]][theirs[1]]
                    diff = np.abs(ea - eb)
                d_max = float(np.nanmax(diff)) if np.isfinite(diff).any() else 0.0
                if d_max > TARGET_EDGE:
                    out[(k, nk)] = round(d_max, 2)
        return out

    new = edges(tdir, keys)
    base = edges(args.base, keys) if args.base else {}
    worse = {p: v for p, v in new.items() if p not in base or v > base[p] + TARGET_EDGE}
    print(f"Target seams over {TARGET_EDGE} m: {len(new)}" + (f" (before {len(base)}), new or worse {len(worse)}" if args.base else ""))
    for p, v in sorted(worse.items(), key=lambda kv: -kv[1])[:args.list]:
        print(f"  {p[0]} / {p[1]}: {v} m (was {base.get(p, '-')})")
    return not worse


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="what", required=True)
    t = sub.add_parser("terrain")
    t.add_argument("new", type=Path)
    t.add_argument("base", type=Path)
    t.add_argument("--log", type=Path)
    t.add_argument("--base-log", type=Path)
    t.add_argument("--layer", type=Path)
    t.add_argument("--base-layer", type=Path)
    t.add_argument("--tiles", help="only these tiles (and the seams between two of them): a window's")
    g = sub.add_parser("targets")
    g.add_argument("new", type=Path)
    g.add_argument("--base", type=Path)
    g.add_argument("--tiles")
    for p in (t, g):
        p.add_argument("--list", type=int, default=30)
        p.add_argument("--waive", action="store_true", help="report, but exit 0 whatever moved")
    args = ap.parse_args()
    ok = check_terrain(args) if args.what == "terrain" else check_targets(args)
    print("OK: nothing moved that shouldn't" if ok else "STOP: something moved; explain it before the meshes")
    sys.exit(0 if ok or args.waive else 1)


if __name__ == "__main__":
    main()
