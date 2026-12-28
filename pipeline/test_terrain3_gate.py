"""terrain3_compare/measures.py and gate.py: what is measured of a run, and one run judged against
another. Made-up tiles, reports and photo figures: a run against itself passes with nothing changed,
and each thing that gets worse fails the item that is for it, and only that."""
import collections
import contextlib
import io
import json
import os
import pickle
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import shapely
from scipy.spatial import cKDTree

from terrain3_compare import gate as G, measures as M, seams

BOX = [1000.0, 2000.0, 1250.0, 2250.0]


# ---------------------------------------------------------------- a made-up mesh
def quad(x0, y0, x1, y1, z):
    a, b, c, d = (x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)
    return [(a, b, c), (a, c, d)]


def mesh(*parts):
    """`parts`: (box in the tile, height, owner, kind, level)"""
    t, owner, kind, level = [], [], [], []
    for (x0, y0, x1, y1), z, o, k, l in parts:
        t += quad(BOX[0] + x0, BOX[1] + y0, BOX[0] + x1, BOX[1] + y1, z)
        owner += [o] * 2
        kind += [k] * 2
        level += [l] * 2
    return types.SimpleNamespace(t=np.array(t, float), owner=owner, kind=kind, level=level)


def scan(at=lambda x, y: np.full(x.shape, 200.0), holes=()):
    x, y = np.meshgrid(np.arange(990.0, 1261), np.arange(1990.0, 2261))
    z = at(x, y)
    for i, j in holes:
        z[int(j - 1990), int(i - 990)] = np.nan
    return {"x0": 990, "y0": 1990, "z": z}


def house(x0, y0, x1, y1, kind="building"):
    return {"kind": kind, "level": 0, "rings": [np.array(shapely.box(BOX[0] + x0, BOX[1] + y0, BOX[0] + x1, BOX[1] + y1).exterior.coords)]}


ALL = (0, 0, 250, 250)


class Land(unittest.TestCase):
    def of(self, m, lidar=None, areas=()):
        return M.land(m, {"lidar": lidar or scan(), "areas": list(areas)}, BOX)

    def test_metres_off_lidar(self):
        got, what, off = self.of(mesh(((0, 0, 200, 250), 200.0, "land/1", "earth", 0), ((200, 0, 230, 250), 200.7, "land/1", "earth", 0),
                                      ((230, 0, 240, 250), 198.5, "land/2", "earth", 0), ((240, 0, 250, 250), 210.0, "road/1", "asphalt", 0)))
        self.assertEqual((got["m2"], got["over 0.5 m"], got["over 1 m"], got["over 2 m"], got["max"], got["no land m2"]), (240 * 250, 40 * 250, 10 * 250, 0, 1.5, 2500))
        self.assertAlmostEqual(off.reshape(250, 250)[100, 235], -1.5, places=5)
        self.assertEqual((what == M.NONE).sum(), 2500)

    def test_none_is_judged_under_a_floor_or_a_roof(self):
        """LiDAR has the deck there: 8 m of a street in a cutting under it is no fault of the land."""
        low = ((0, 0, 100, 250), 192.0, "land/1", "earth", 0)
        rest = ((100, 0, 250, 250), 200.0, "land/1", "earth", 0)
        self.assertEqual(self.of(mesh(low, rest))[0]["over 1 m"], 25000)
        for cover in (((0, 0, 100, 250), 200.0, "road/9", "asphalt", 1), ((0, 0, 100, 250), 199.0, "deck/road/9", "soffit", None)):
            got = self.of(mesh(low, rest, cover))[0]
            self.assertEqual((got["over 1 m"], got["under a floor m2"], got["under a floor, over 1 m"], got["m2"]), (0, 25000, 25000, 37500))
        # (A subway under the land hides nothing of it.)
        self.assertEqual(self.of(mesh(low, rest, ((0, 0, 100, 250), 188.0, "walk/subway", "asphalt", 0)))[0]["over 1 m"], 25000)

    def test_not_at_a_house_nor_where_lidar_is_steep_or_has_nothing(self):
        flat = mesh((ALL, 198.0, "land/1", "earth", 0))
        self.assertEqual(self.of(flat)[0]["m2"], 62500)
        self.assertEqual(self.of(flat, areas=[house(50, 50, 60, 60)])[0]["m2"], 62500 - 14 * 14 + 4)  # (2 m round it, its corners round)
        self.assertEqual(self.of(flat, areas=[house(50, 50, 60, 60, "green")])[0]["m2"], 62500)
        cliff = scan(lambda x, y: np.where(x < 1100, 200.0, 203.0))
        self.assertEqual(self.of(flat, cliff)[0]["m2"], 62500 - 3 * 250)
        self.assertLess(self.of(flat, scan(holes=[(1100, 2100)]))[0]["m2"], 62500)

    def test_only_land_and_only_at_level_nought(self):
        self.assertEqual(self.of(mesh((ALL, 195.0, "road/1", "asphalt", 0)))[0]["m2"], 0)
        self.assertEqual(self.of(mesh((ALL, 195.0, "land/1", "earth", 1)))[0]["m2"], 0)


class Folds(unittest.TestCase):
    """Two pieces of ground 19 m apart in height, parted by a strip nobody sees."""
    def faces(self, of, high=219.0, slope=0.0):
        atoms = [shapely.box(1000, 2000, 1050, 2100), shapely.box(1050, 2000, 1050.5, 2100), shapely.box(1050.5, 2000, 1100, 2100)]
        g = lambda x0, x1, z: (lambda p: (p, z + slope * (p[:, 0] - 1050)))(np.stack(np.meshgrid(np.arange(x0, x1, 1.0), np.arange(2001, 2100, 1.0)), -1).reshape(-1, 2))
        pts = {0: g(1001, 1049, 200.0), 2: g(1052, 1099, high)}
        seen = []
        for r in range(max(of) + 1):
            have = [pts[k] for k in (0, 2) if of[k] == r]
            seen.append((cKDTree(np.vstack([p for p, _ in have])), np.concatenate([z for _, z in have])) if have else None)
        return types.SimpleNamespace(tree=shapely.STRtree(atoms), of=np.array(of), seen=seen)

    def test_one_patch_of_two_levels(self):
        f, = M.folds(self.faces([0, 0, 0]), [BOX])
        self.assertEqual((f["step"], f["m"], f["gap"], f["touching"]), (19.0, 102.0, 0.5, False))

    def test_two_patches(self):
        self.assertEqual(M.folds(self.faces([0, 0, 1]), [BOX]), [])

    def test_a_small_step_and_a_steady_slope(self):
        self.assertEqual(M.folds(self.faces([0, 0, 0], high=200.6), [BOX]), [])
        self.assertEqual(len(M.folds(self.faces([0, 0, 0], high=200.8), [BOX])), 1)
        self.assertEqual(M.folds(self.faces([0, 0, 0], high=200.0, slope=0.5), [BOX]), [])

    def test_each_is_told_in_the_tile_it_lies_in(self):
        self.assertEqual(M.folds(self.faces([0, 0, 0]), [[1100, 2000, 1350, 2250]]), [])


class Part(unittest.TestCase):
    def test_a_blocks_tile_has_its_own_mesh_and_its_own_metres(self):
        from terrain3.corridors import Corridor
        ox, oy = seams.ORIGIN
        at = lambda *p: np.array(p, float) - [ox, oy]
        box = lambda i, j: [250 * i - ox, 250 * j - oy, 250 * i + 250 - ox, 250 * j + 250 - oy]
        q = np.array(quad(0, 0, 500, 250, 200.0), float) - [ox, oy, 0]
        fell = Corridor("OSM/wa+OSM/wb@1", "road", shapely.LineString(at((150, 100), (450, 100))), ["OSM/wa", "OSM/wb"], {}, status="fallback", why="told")
        r = types.SimpleNamespace(mesh=types.SimpleNamespace(t=list(q), owner=["land/1"] * 2, kind=["earth"] * 2, level=[0, 0]), found=[fell], absent={},
                                  status={"OSM/wc": {"status": "blind", "mode": "road", "kind": "street", "why": "none", "sources": ["OSM/wc"], "length": 80.0, "inside": 80.0, "at": [0, 0]}})
        data = {"ways": [{"id": "OSM/wc", "pts": at((230, 50), (310, 50))}], "rails": []}
        parts = {k: M.part(r, k, box(*k), data) for k in ((0, 0), (1, 0))}
        self.assertEqual([round(p.status["OSM/wa+OSM/wb"]["inside"]) for p in parts.values()], [100, 200])
        self.assertEqual([p.blind[0][3] for p in parts.values()], [20, 60])
        for k, p in parts.items():
            m = p.mesh
            self.assertEqual((m.t[:, :, 0].min() + ox, m.t[:, :, 0].max() + ox), (250 * k[0], 250 * k[0] + 250))
            self.assertEqual((set(m.level), set(m.owner)), ({0}, {"land/1"}))


# ---------------------------------------------------------------- made-up runs
def point(route, kind, check, x, y, value, detail=None):
    detail = detail or {"clearance": f"{value} m above the running line, 4.20 m needed"}.get(check, "no floor at all" if value is None else f"{value:+.2f} m from the surveyed height")
    return [route, kind, check, x, y, 200.0, value, detail, "collision"]


def line(route, kind, x, y, n, value, check="evidence"):
    """A fault along n half metres from (x, y) east."""
    return [point(route, kind, check, x + 0.5 * k, y, value) for k in range(n)]


def report(stratum, problems=(), others=(), **more):
    by = collections.defaultdict(list)
    for p in problems:
        by[p[0], p[1]].append(types.SimpleNamespace(at=p[3:-3], check=p[2]))
    count = collections.Counter()
    features = []
    for (route, kind), ps in by.items():
        n = len(G.area.clusters(ps))
        count[kind] += n
        features.append({"route": route, "kind": kind, "status": "faults", "clusters": [{}] * n})
    for o in others:
        o = {"kind": "street", "mode": "road", "length": o.get("inside", 0), "at": [0, 0], **o}
        if o["status"] in ("fallback", "blind") and o["inside"] > 0:
            o["clusters"] = [{"checks": {o["status"]: 1}, "n": 1, "worst": None, "detail": "why", "at": o["at"]}]
            count[o["kind"]] += 1
        features.append(o)
    return {"stratum": stratum, "status": "faults" if count else "clean", "problems": list(problems), "features": features, "clusters": dict(count), "km": {}, "checker": "one", **more}


FELL = {"route": "OSM/w1+OSM/w2", "status": "fallback", "inside": 40.0, "at": [5.0, 5.0]}


def base():
    """{"reports": {set: {tile: report}}, "off": {(set, tile): land against LiDAR}, "folds": ..., "photo": ...}"""
    two = lambda s: {"1_1": report(s[0], line("OSM/w7", "footpath", 1010, 2010, 20, 0.7) + line("OSM/w8", "street", 1100, 2100, 9, -0.4) + [point("OSM/w9", "street", "clearance", 1200, 2200, 3.9)], [FELL]),
                     "2_1": report(s[1], line("DI/5/0", "track", 1300, 2010, 9, 0.8), [{"route": "OSM/w3 (not drawn)", "status": "not drawn", "inside": 12.0, "kind": "track"}])}
    off = np.zeros((250, 250))
    off[10:14, 10:15] = 1.8  # (20 m2 off, in every tile)
    photo = {r: {"tiles": 64, "classes": {c: {"p95 |d|": 0.2, "over 0.5 m": 0.02, "meets the open-floor bar": None if c == "decks" else True} for c in ("decks", "open streets", "rail beds")}} for r in ("R1", "R2")}
    sets = {"census": two(("rail", "suburban")), "regions": two(("R1", "R2")), "squares": {"1_1": report("station")}}
    here = [(s, u) for s in ("census", "regions") for u in ("1_1", "2_1")]
    return {"reports": sets, "off": {k: off.copy() for k in here}, "what": {k: np.full((250, 250), M.LAND) for k in here},
            "folds": {k: [{"step": 1.2, "m": 6.0, "at": [1050.0, 2050.0]}] for k in here}, "photo": photo, "refused": set(), "floors": {"1_1": np.full((1000, 1000), 200.0)}}


def written(folder, run, ruler=M.RULER):
    where = {"census": "census/gate-300/reports", "regions": "regions/gate-regions/reports", "squares": "squares/reports"}
    put = lambda p, v: (p.parent.mkdir(parents=True, exist_ok=True), p.write_text(json.dumps(v), encoding="utf-8"))
    for s, reps in run["reports"].items():
        for u, r in reps.items():
            put(folder / where[s] / f"{u}.json", {"unit": u, **r})
    for (s, u), off in run["off"].items():
        f = run["folds"][s, u]
        put(folder / "measures" / s / f"{u}.json", {"unit": u, "ruler": ruler, "status": "refused" if (s, u) in run["refused"] else "ok", "box": BOX, "land": {}, "folds": {"pairs": len(f), "m": sum(x["m"] for x in f), "list": f},
                                                    **{k: v for k, v in run["reports"].get(s, {}).get(u, {}).items() if k == "mesh sha"}})
        np.savez(folder / "measures" / s / f"{u}.npz", what=run["what"][s, u].ravel(), off=off.ravel())
    for r, p in run["photo"].items():
        put(folder / "photo" / f"photo-v4-{r}.json", p)
    (folder / "photo" / "floors").mkdir(parents=True, exist_ok=True)
    for u, z in run["floors"].items():
        np.save(folder / "photo" / "floors" / f"{u}.npy", z.astype(np.float32))
    return folder


class Runs(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.at, self.n = Path(t.name), 0

    def run_(self, change=None, **k):
        r = base()
        if change:
            change(r)
        self.n += 1
        return G.Run(written(self.at / f"r{self.n}", r, **k))

    def same(self, change, accepted=(), **k):
        v = G.same(self.run_(), self.run_(change), accepted, **k)
        return v, sorted(i["item"] for i in v.items if i["state"] == "fail"), sorted(i["item"] for i in v.items if i["state"] == "open")

    def names(self, v, item):
        return next(i for i in v.items if i["item"] == item)["names"]


class Undrawn(Runs):
    """What stays undrawn for now is in no count: every rule names one whose floor fitted it and does no longer."""

    def run_with(self, there):
        f = {"route": "OSM/w5", "kind": "footpath", "class": "deep walk", "status": "undrawn", "inside": 18.0, "at": [5.0, 5.0], "why": "not drawn: 2 storeys down", "there": there}
        return self.run_(lambda r: r["reports"]["census"]["1_1"]["features"].append(f))

    def test_every_rule_asks(self):
        fits, not_ = self.run_with("on the ground"), self.run_with("absent")
        item, key = "census: what stays undrawn for now, in no count", "undrawn census/1_1 OSM/w5"
        for rule in (lambda a, b, ok: G.same(a, b, ok), lambda a, b, ok: G.grid(a, b, b, ok), lambda a, b, ok: G.floors(a, b, {"limits": G.N.LIMITS, "sets": {}, "tiles": {}}, ok)):
            said = lambda a, b, ok=(): next((i["state"], len(i["names"])) for i in rule(a, b, ok).items if i["item"] == item)
            self.assertEqual(said(fits, not_), ("fail", 1))
            self.assertEqual((said(fits, fits), said(not_, fits)), (("pass", 0), ("pass", 0)))
            self.assertEqual(said(fits, not_, [{"key": key, "why": "x", "by": "y", "size": [18.0]}]), ("pass", 0))


class Checkers(Runs):
    """What a run says is new must be the solve's, so both runs are judged by one checker."""

    def refused(self, change, first=None):
        for judge in (lambda a, b: G.same(a, b), lambda a, b: G.grid(a, b, b), lambda a, b: G.grid(a, a, b), lambda a, b: G.floors(a, b, {"limits": G.N.LIMITS})):
            with self.assertRaises(SystemExit) as e:
                judge(self.run_(first), self.run_(change))
            self.assertIn("not judged by one checker", str(e.exception))
        return str(e.exception)

    def test_runs_of_two_checkers_are_refused(self):
        said = self.refused(lambda r: [rep.update(checker="two") for reps in r["reports"].values() for rep in reps.values()])
        self.assertIn("one (5 reports)", said)
        self.assertIn("two (5 reports)", said)
        self.assertIn("--reports", said)

    def test_a_run_with_one_tile_judged_by_another_is_refused(self):
        self.refused(lambda r: r["reports"]["census"]["2_1"].update(checker="two"))

    def test_a_run_that_does_not_say_is_refused_even_beside_another(self):
        old = lambda r: [rep.pop("checker") for reps in r["reports"].values() for rep in reps.values()]
        self.assertIn("does not say", self.refused(None, old))
        self.refused(old, old)

    def test_a_tile_that_was_refused_has_no_checker_to_say(self):
        change = lambda r: r["reports"]["census"].update({"2_1": {"stratum": "suburban", "status": "refused", "why": "x"}})
        self.assertIsNone(G.same_checker(self.run_(), self.run_(change)))

    def test_the_name_is_the_codes_and_not_its_line_ends(self):
        f, g = self.at / "a" / "expect.py", self.at / "b" / "expect.py"
        for p, text in ((f, b"x = 1\ny = 2\n"), (g, b"x = 1\r\ny = 2\r\n")):
            p.parent.mkdir()
            p.write_bytes(text)
        self.assertEqual(G.area.checker((f,)), G.area.checker((g,)))
        g.write_bytes(b"x = 1\ny = 3\n")
        G.area.code_name.cache_clear()
        self.assertNotEqual(G.area.checker((f,)), G.area.checker((g,)))
        self.assertEqual([p.name for p in G.area.CHECKER], ["expect.py", "oracle.py", "verdict.py", "sources.py", "area.py", "by_photo.py", "photo.py", "photomesh.py"])

    def test_the_name_says_how_a_disputed_street_is_judged(self):
        """The same code with the switch (`by_photo.setting`) at another place is another checker."""
        names = []
        for s in G.area.by_photo.SETTINGS:
            with mock.patch.dict(os.environ, {G.area.by_photo.SWITCH: s}):
                names.append(G.area.checker())
        self.assertEqual([n.split("-")[1] for n in names], ["survey", "either", "photo"])
        self.assertEqual(len({n.split("-")[0] for n in names}), 1)
        self.refused(lambda r: [rep.update(checker=names[0]) for reps in r["reports"].values() for rep in reps.values()],
                     lambda r: [rep.update(checker=names[1]) for reps in r["reports"].values() for rep in reps.values()])

    def test_every_report_says_its_checker(self):
        r = types.SimpleNamespace(mesh=types.SimpleNamespace(t=np.zeros((1, 3, 3))))
        self.assertEqual(G.area.report({"ways": [], "rails": []}, [[0, 0, 250, 250]], r, {"routes": {}}, [])["checker"], G.area.checker())


class Same(Runs):
    def test_a_run_against_itself(self):
        v, failed, open_ = self.same(None)
        self.assertEqual((v.head["verdict"], failed, open_), ("pass", [], []))
        self.assertEqual({(i["state"], i["item"]) for i in v.items if i["state"] != "pass"}, {("told", "top floors that moved over 5 cm")})
        self.assertTrue(all(not i.get("names") for i in v.items))
        self.assertIn("VERDICT: PASS", v.text())
        self.assertIn("0 new, 0 gone", v.text())

    def test_one_more_cluster_in_a_stratum(self):
        def change(r):
            r["reports"]["census"]["1_1"] = report("rail", r["reports"]["census"]["1_1"]["problems"] + line("OSM/w20", "street", 1150, 2020, 3, 0.4), [FELL])
        v, failed, _ = self.same(change)
        self.assertEqual(failed, ["census: no stratum worse"])
        self.assertEqual(self.names(v, "census: no stratum worse"), ["rail: street 3 -> 4"])
        self.assertIn("1 (up to 0.5 m", next(i for i in v.items if i["item"] == "census: smaller new clusters")["told"])

    def test_a_net_count_hides_nothing(self):
        """One cluster gone and one new, over 0.5 m: no stratum is worse, and the new one is named."""
        def change(r):
            r["reports"]["regions"]["1_1"] = report("R1", line("OSM/w21", "footpath", 1010, 2010, 20, 5.4) + r["reports"]["regions"]["1_1"]["problems"][20:], [FELL])
        v, failed, _ = self.same(change)
        self.assertEqual(failed, ["regions: new clusters over 0.5 m"])
        self.assertIn("5.40 m, 20 points", self.names(v, "regions: new clusters over 0.5 m")[0])
        key = "regions/1_1 OSM/w21 evidence @1010.0,2010.0"
        self.assertTrue(self.names(v, "regions: new clusters over 0.5 m")[0].startswith(key))
        ok, failed, _ = self.same(change, [{"key": key, "why": "the survey is right", "by": "the owner", "size": [5.4, 20]}])
        self.assertEqual((ok.head["verdict"], failed), ("pass", []))
        self.assertIn("accepted: 1", ok.text())

    def test_a_fault_that_grew_is_a_new_one(self):
        """w7's 10 m at 0.7 m become 10 m at 5.4 m (one cluster still), or 100 m at 0.7 m; w8 passes 0.5 m."""
        first = lambda r: r["reports"]["regions"]["1_1"]["problems"]
        for name, change, want in (("deeper", lambda p: line("OSM/w7", "footpath", 1010, 2010, 20, 5.4) + p[20:], ["OSM/w7"]),
                                   ("longer", lambda p: line("OSM/w7", "footpath", 1010, 2010, 200, 0.7) + p[20:], ["OSM/w7"]),
                                   ("past the limit", lambda p: p[:20] + line("OSM/w8", "street", 1100, 2100, 9, -0.6) + p[29:], ["OSM/w8"]),
                                   ("a little", lambda p: line("OSM/w7", "footpath", 1011, 2012, 24, 0.9) + p[20:], []),
                                   ("no floor at all", lambda p: line("OSM/w7", "footpath", 1010, 2010, 20, None, "support") + p[20:], ["OSM/w7"]),
                                   ("less headroom", lambda p: p[:29] + [point("OSM/w9", "street", "clearance", 1200, 2200, 3.5)], ["OSM/w9"]),
                                   ("a little less", lambda p: p[:29] + [point("OSM/w9", "street", "clearance", 1200, 2200, 3.75)], [])):
            with self.subTest(name):
                v, failed, _ = self.same(lambda r: r["reports"]["regions"].update({"1_1": report("R1", change(first(r)), [FELL])}))
                self.assertEqual(failed, ["regions: new clusters over 0.5 m"] if want else [])
                self.assertEqual([n.split()[1] for n in self.names(v, "regions: new clusters over 0.5 m")], want)
                self.assertTrue(all("[grown]" in n for n in self.names(v, "regions: new clusters over 0.5 m")))

    def test_a_cluster_that_parts_in_two_is_no_new_fault(self):
        def change(r):
            p = r["reports"]["regions"]["1_1"]["problems"]
            r["reports"]["regions"]["1_1"] = report("R1", p[:4] + p[16:], [FELL])
        v, failed, _ = self.same(change)
        self.assertEqual(failed, ["regions: no stratum worse"])
        self.assertIn("parted", next(i for i in v.items if i["item"] == "regions: smaller new clusters")["told"])

    def test_a_tile_that_crashed_is_not_a_clean_one(self):
        v, failed, _ = self.same(lambda r: (r["reports"]["census"].update({"1_1": {"stratum": "rail", "status": "crashed", "why": "a wall"}}), r["refused"].add(("census", "1_1"))))
        self.assertEqual(failed, ["census: tiles solved"])

    def test_land(self):
        k = ("regions", "1_1")
        def dig(r):
            r["off"][k][100:103, 200:202] = -5.0
        v, failed, _ = self.same(dig)
        self.assertEqual(failed, ["regions: open land over 1 m off LiDAR"])
        self.assertEqual(self.names(v, "regions: open land over 1 m off LiDAR"), ["land regions/1_1 @1200.5,2100.5: 6 m2, up to -5.00 m off LiDAR; before: land within a metre"])
        v, failed, _ = self.same(dig, [{"key": "land regions/1_1 @1200.5,2100.5", "why": "a pit", "by": "the owner", "size": [6, 5.0]}])
        self.assertEqual(failed, [])

        def swap(n):  # (as many metres mended as spoilt: no gain, and named all the same but where it is small)
            return lambda r: (r["off"][k].__setitem__(slice(None), 0), r["off"][k].__setitem__((50, slice(50, 50 + n)), 3.0))
        v, failed, _ = self.same(swap(20))
        self.assertEqual(failed, ["regions: open land over 1 m off LiDAR"])
        self.assertIn("20 m2, up to +3.00", v.text())
        v, failed, _ = self.same(swap(3))
        self.assertEqual(failed, [])
        self.assertIn("3 m2, up to +3.00", v.text())

        def hide(r):  # (a deck over it: not judged any more, and said so)
            r["what"][k][10:14, 10:15] = M.UNDER
        v, failed, _ = self.same(hide)
        self.assertEqual(failed, [])
        self.assertIn("land that was over 1 m off and is judged no more: 20 m2", v.text())
        self.assertEqual(self.same(lambda r: r["off"][k].__setitem__((slice(0, 9), slice(0, 9)), 0.99))[1], [])

    def test_two_rulers(self):
        with self.assertRaises(SystemExit):
            G.same(self.run_(), self.run_(ruler=M.RULER + 1))

    def test_two_frames(self):
        def moved(r):
            for p in r["reports"]["census"]["1_1"]["problems"]:
                p[3] += seams.ORIGIN[0]
        with self.assertRaisesRegex(SystemExit, "different frames"):
            self.same(moved)
        with mock.patch(f"{__name__}.BOX", [v + 17313.84 for v in BOX]):
            other = self.run_()
        with self.assertRaisesRegex(SystemExit, "two boxes"):
            G.same(self.run_(), other)

    def test_routes(self):
        def more(status, m, route="OSM/w1+OSM/w2+OSM/w30"):
            return lambda r: r["reports"]["regions"].update({"1_1": report("R1", r["reports"]["regions"]["1_1"]["problems"], [{**FELL, "status": status, "inside": m, "route": route}])})
        item = "regions: route status, metres inside each tile"
        v, failed, _ = self.same(more("fallback", 55.0))
        self.assertEqual((failed, self.names(v, item)), ([item], ["regions/1_1 fallback: 40.0 -> 55.0 m; newly: OSM/w30"]))
        self.assertEqual(self.same(more("fallback", 40.1, "OSM/w1+OSM/w2"))[1], [])  # (rounding)
        self.assertEqual(self.same(more("not drawn", 3.0))[1], [item])
        v, failed, _ = self.same(more("blind", 60.0))  # (told, though its cluster is new and has no measure)
        self.assertNotIn(item, failed)
        self.assertIn("blind 0.0 -> 60.0", v.text())

    def test_a_chain_told_from_another_middle_is_the_same_fault(self):
        v, failed, _ = self.same(lambda r: r["reports"]["regions"].update({"1_1": report("R1", r["reports"]["regions"]["1_1"]["problems"], [{**FELL, "route": "OSM/w2+OSM/w40", "at": [90.0, 90.0]}])}))
        self.assertEqual(failed, [])

    def test_photo_mesh(self):
        def off(c, k, d, r="R2"):
            return lambda x: x["photo"][r]["classes"][c].update({k: x["photo"][r]["classes"][c][k] + d})
        for c in ("decks", "open streets", "rail beds"):
            for k, d in (("p95 |d|", 0.001), ("over 0.5 m", 0.0001)):
                self.assertEqual(self.same(off(c, k, d))[1], ["photo mesh, R2"])
                self.assertEqual(self.same(off(c, k, -d))[1], [])
        self.assertEqual(self.same(lambda x: x["photo"]["R1"]["classes"]["open streets"].update({"meets the open-floor bar": False}))[1], ["photo mesh, R1"])
        self.assertEqual(self.same(lambda x: x["photo"]["R1"].update({"tiles": 63}))[1], ["photo mesh, R1"])
        self.assertEqual(self.same(lambda x: x["photo"]["R1"]["classes"].pop("decks"))[1], ["photo mesh, R1"])

    def test_folds(self):
        more = lambda r: r["folds"]["census", "2_1"].append({"step": 19.0, "m": 40.0, "at": [1200.0, 2200.0]})
        v, failed, _ = self.same(more)
        self.assertEqual(failed, ["census: two levels in one patch"])
        self.assertIn("19.0 m over 40 m @1200.0,2200.0", self.names(v, "census: two levels in one patch")[0])
        self.assertEqual(self.same(more, tell_folds=True)[1], [])

    def test_floors_that_moved(self):
        def lift(r):
            r["floors"]["1_1"][400:420, 400:420] += 0.4   # (5 m square, 100 m in)
            r["floors"]["1_1"][0:40, 400:420] += 0.06     # (10 by 5 m at the edge)
            r["floors"]["1_1"][600:640, 600:640] += 0.04
        self.assertIn("50 m2 within 60 m of a tile's edge and 25 m2 further in", self.same(lift)[0].text())

    def test_what_was_not_run_leaves_it_open(self):
        for name, change in (("no photo", lambda r: r["photo"].clear()), ("no squares", lambda r: r["reports"].pop("squares")), ("a tile", lambda r: r["reports"]["census"].pop("1_1")),
                             ("a tile's measures", lambda r: r["off"].pop(("regions", "1_1"))), ("no region", lambda r: r["photo"].pop("R1"))):
            with self.subTest(name):
                v, failed, open_ = self.same(change)
                self.assertEqual((v.head["verdict"], failed, len(open_)), ("open", [], 1))

    def test_acceptance_needs_a_reason_and_a_match(self):
        with self.assertRaises(SystemExit):
            self.same(None, [{"key": "x", "why": "", "by": "me"}])
        v, _, _ = self.same(None, [{"key": "regions: no stratum worse", "why": "y", "by": "me"}])
        self.assertIn("1 match nothing in this run", v.text())

    def test_an_acceptance_holds_for_the_size_it_was_given(self):
        change = lambda v: lambda r: r["reports"]["regions"].update({"1_1": report("R1", line("OSM/w21", "footpath", 1010, 2010, 20, v) + r["reports"]["regions"]["1_1"]["problems"][20:], [FELL])})
        item = "regions: new clusters over 0.5 m"
        e = {"key": "regions/1_1 OSM/w21 evidence @1010.0,2010.0", "why": "right", "by": "the owner"}
        for size, now, want in (([0.6, 20], 0.6, []), ([0.6, 20], 0.65, []), ([0.6, 20], 0.66, [item]), ([0.6, 20], 7.0, [item]), ([0.6, 19], 0.6, [item]), (["none", 20], 0.6, [item])):
            v, failed, _ = self.same(change(now), [{**e, "size": size}])
            self.assertEqual(failed, want, (size, now))
            self.assertEqual("larger now" in v.text(), bool(want))
        for bad in ({}, {"size": 0.6}, {"size": [0.6]}, {"size": ["much", 20]}, {"size": [float("nan"), 20]}, {"size": [True, 20]}):
            with self.assertRaisesRegex(SystemExit, r'without the size it has.*"size": \[0.6, 20\]'):
                self.same(change(0.6), [{**e, **bad}])

    def test_an_accepted_patch_of_land_grows_no_deeper_nor_wider(self):
        deep = lambda n, z: lambda r: r["off"]["regions", "1_1"].__setitem__((50, slice(50, 50 + n)), z)
        e = {"key": "land regions/1_1 @1050.5,2050.5", "why": "right", "by": "the owner", "size": [5, 3.0]}
        for n, z, want in ((5, 3.0, []), (6, 3.0, 1), (5, 3.1, 1)):
            self.assertEqual(self.same(deep(n, z), [e])[1], ["regions: open land over 1 m off LiDAR"] if want else [], (n, z))

    def test_what_neither_run_has_is_open(self):
        cut = lambda part, u: lambda r: r["reports"]["regions"].pop(u) if part == "reports" else [r[k].pop(("regions", u)) for k in ("off", "what", "folds")]
        for part in ("reports", "measures"):
            v = G.same(self.run_(cut(part, "2_1")), self.run_(cut(part, "2_1")))
            self.assertEqual((v.head["verdict"], self.names(v, f"{part} of regions")), ("open", ["2_1"]))
        no = lambda r: r["photo"].pop("R2")
        v = G.same(self.run_(no), self.run_(no))
        self.assertEqual([i["item"] for i in v.items if i["state"] == "open"], ["photo mesh, R2"])

    def test_a_report_whose_count_its_faults_do_not_make(self):
        r = base()["reports"]["census"]["1_1"]
        r["clusters"]["street"] += 1
        with self.assertRaises(ValueError):
            G.faults_of("1_1", r)

    def test_faults_five_metres_apart_to_the_rounding(self):
        p = [point("OSM/w1", "street", "evidence", x, 0.0, 0.6) for x in (0.0, 5.0)]  # (the unrounded ones were just over)
        r = report("rail", p)
        self.assertEqual(len(G.faults_of("a", r)), 1)
        r["clusters"], r["features"][0]["clusters"] = {"street": 2}, [{}, {}]
        self.assertEqual(len(G.faults_of("a", r)), 2)


class Sizes(unittest.TestCase):
    def test_metres_off(self):
        self.assertAlmostEqual(G.size_of("clearance", 3.54, "3.54 m above the running line, 4.20 m needed"), 0.66)
        self.assertEqual(G.size_of("evidence", -1.56, "-1.56 m from the height between its ends"), 1.56)
        self.assertEqual(G.size_of("support", None, "no floor at all"), np.inf)
        self.assertEqual(G.size_of("missing", 160.2, "160.2 m of 162.0 m delivered"), np.inf)
        self.assertEqual(G.size_of("order", 0.2, "+0.20 m from x, which it should pass over"), np.inf)

    def test_ways(self):
        self.assertEqual(G.ways_of("OSM/w1+OSM/w2@3"), {"OSM/w1", "OSM/w2"})
        self.assertEqual(G.ways_of("DI/100/0 (not drawn)"), {"DI/100/0"})

    def test_pairs_are_as_many_as_can_be(self):
        """Two old and two new side by side, the first new nearest to both old: both are paired."""
        f = lambda *x: [G.Fault("u", "street", "r", ("evidence",), np.array([[v, 0, 1.0]]), (v, 0.0), frozenset({"r"})) for v in x]
        pairs, gone, new = G.matched(f(0, 4), f(3, 8))
        self.assertEqual((len(pairs), gone, new), (2, [], []))
        pairs, gone, new = G.matched(f(0), f(1, 2))
        self.assertEqual((pairs[0][1].at[0], len(gone), len(new)), (1, 0, 1))
        self.assertEqual(len(G.matched(f(0), f(5.1))[1]), 1)


class Grid(Runs):
    """The rule for the run that moves the grid (F1), with F2 for the noise."""
    def grid(self, f1=None, f2=None, accepted=()):
        v = G.grid(self.run_(), self.run_(f1), self.run_(f2), accepted)
        return v, sorted(i["item"] for i in v.items if i["state"] == "fail"), sorted(i["item"] for i in v.items if i["state"] == "open")

    def add(self, n, value=0.4, y=2020, first=0, kind="footpath"):
        def change(r):
            p = r["reports"]["census"]["1_1"]["problems"]
            r["reports"]["census"]["1_1"] = report("rail", p + [q for k in range(n) for q in line(f"OSM/w{100 + first + k}", kind, 1020, y + k, 3, value)], [FELL])
        return change

    def test_no_change(self):
        v, failed, open_ = self.grid()
        self.assertEqual((v.head["verdict"], failed, open_), ("pass", [], []))

    def test_the_limit(self):
        self.assertEqual((G.chance(0, 0), G.chance(4, 0), G.chance(50, 50)), (0, 4, 20))
        both = lambda n: self.grid(self.add(n), self.add(n))
        self.assertEqual(both(4)[1], [])       # 4 new, none gone: 4 at most
        v, failed, _ = both(5)                 # 5 new, none gone: 4.5 at most
        self.assertEqual(failed, [f"census: clusters, {v.head['after'].split(',')[0]} against {v.head['before']}"])
        self.assertIn("footpath +5 -0 (at most 4.5 more) TOO MANY", v.text())

    def test_f2_against_f1(self):
        v, failed, _ = self.grid(None, self.add(5))
        self.assertEqual(failed, ["census: clusters, r3 against r2"])

    def test_a_new_fault_in_both_is_real(self):
        big = self.add(1, 0.9)
        v, failed, _ = self.grid(big, self.add(1, 0.8, y=2023))
        self.assertEqual(failed, ["census: new clusters over 0.5 m in both"])
        key = "census/1_1 OSM/w100 evidence @1020.0,2020.0"
        self.assertEqual(self.grid(big, big, [{"key": key, "why": "real", "by": "the owner", "size": [0.9, 3]}])[1], [])
        v, failed, _ = self.grid(big)
        self.assertEqual(failed, [])
        self.assertIn("over 0.5 m in r2 only: 1, noise".replace("r2", v.head["after"].split(",")[0]), v.text())
        self.assertIn("only: 1, noise", self.grid(None, big)[0].text())

    def test_where_f2_did_not_run_nothing_is_noise(self):
        def without(r):
            for part in (r["reports"]["census"], r["reports"]["regions"]):
                part.pop("1_1")
            for part in (r["off"],):
                part.pop(("census", "1_1")), part.pop(("regions", "1_1"))
            r["photo"].pop("R1")
        v, failed, _ = self.grid(self.add(1, 0.9), without)
        self.assertEqual(failed, ["census: new clusters over 0.5 m in both"])
        worse = lambda r: r["photo"]["R1"]["classes"]["decks"].update({"p95 |d|": 0.21})
        v, failed, open_ = self.grid(worse, without)
        self.assertEqual((failed, open_), ([], ["photo mesh, R1"]))
        dig = lambda r: r["off"]["regions", "1_1"].__setitem__((slice(100, 103), slice(200, 202)), 5.0)
        v, failed, open_ = self.grid(dig, without)
        self.assertEqual((failed, open_), ([], [f"R1: open land over 1 m off LiDAR, where {v.head['after'].split('with ')[1].split(' ')[0]} did not run", "photo mesh, R1"]))

    def test_without_f2s_photo_report_the_bar_is_open_and_f1s_own_miss_fails(self):
        """Both runs have to meet the open streets' bar: F1 no worse than before says nothing of
        F2, and what F1 itself misses is no less missed for want of F2's report."""
        gone = lambda r: r["photo"].pop("R1")
        self.assertEqual(self.grid(None, gone)[1:], ([], ["photo mesh, R1"]))
        better = lambda r: r["photo"]["R1"]["classes"]["open streets"].update({"p95 |d|": 0.1})
        self.assertEqual(self.grid(better, gone)[1:], ([], ["photo mesh, R1"]))
        bar = lambda r: r["photo"]["R1"]["classes"]["open streets"].update({"meets the open-floor bar": False})
        self.assertEqual(self.grid(bar, gone)[1:], (["photo mesh, R1"], []))

    def test_land_and_photo_may_lose_what_f1_and_f2_differ_by(self):
        dig = lambda n: lambda r: r["off"]["census", "2_1"].__setitem__((slice(100, 100 + n), slice(200, 202)), 5.0)
        item = "census: open land over 1 m off LiDAR"
        self.assertEqual(self.grid(dig(3), dig(3))[1], [item])
        self.assertEqual(self.grid(dig(3), dig(5))[1], [item])      # (6 m2 worse, 4 apart)
        self.assertEqual(self.grid(dig(3), dig(6))[1], [])
        self.assertEqual(self.grid(dig(3), None)[1], [])
        p = lambda d: lambda r: r["photo"]["R2"]["classes"]["open streets"].update({"p95 |d|": 0.2 + d})
        self.assertEqual(self.grid(p(0.01), p(0.01))[1], ["photo mesh, R2"])
        self.assertEqual(self.grid(p(0.01), p(0.02))[1], [])
        bar = lambda r: r["photo"]["R2"]["classes"]["open streets"].update({"meets the open-floor bar": False})
        self.assertEqual(self.grid(None, bar)[1], ["photo mesh, R2"])

    def test_a_route_that_falls_back_in_both(self):
        fell = lambda way: lambda r: r["reports"]["census"].update({"2_1": report("suburban", r["reports"]["census"]["2_1"]["problems"], [{**FELL, "status": "not drawn", "route": way}])})
        item = "census: routes newly fallback or not drawn in both"
        self.assertEqual(self.grid(fell("OSM/w50+OSM/w51"), fell("OSM/w51+OSM/w52"))[1], [item])
        self.assertEqual(self.grid(fell("OSM/w50"), fell("OSM/w52"))[1], [])


class CommandLine(Runs):
    def call(self, *argv):
        with mock.patch.object(sys, "argv", ["gate", *map(str, argv)]), contextlib.redirect_stdout(io.StringIO()) as said:
            return G.main(), said.getvalue()

    def test_exit_codes_sets_and_json(self):
        a = written(self.at / "a", base())
        r = base()
        r["reports"].pop("squares")
        b = written(self.at / "b", r)
        self.assertEqual(self.call(a, a, "--rule", "same")[0], 0)
        self.assertEqual(self.call(a, b, "--rule", "same")[0], 2)
        code, said = self.call(a, b, "--rule", "same", "--sets", "census,regions", "--json", self.at / "v.json")
        self.assertEqual((code, json.loads((self.at / "v.json").read_text(encoding="utf-8"))["verdict"]), (0, "pass"))
        self.assertIn("on census, regions", said)
        r["folds"]["census", "2_1"].append({"step": 19.0, "m": 40.0, "at": [1200.0, 2200.0]})
        self.assertEqual(self.call(a, written(self.at / "c", r), "--rule", "same", "--sets", "census")[0], 1)
        self.assertEqual(self.call(a, a, "--rule", "grid", "--second", a, "--sets", "census,regions")[0], 0)
        with self.assertRaises(SystemExit):
            self.call(a, b, "--rule", "same", "--sets", "squares")

    def test_a_run_told_by_a_file_and_a_block_of_its_own(self):
        a = written(self.at / "a", base())
        for n in "xy":
            (self.at / f"{n}.json").write_text(json.dumps({"name": n, "sets": {"block": {"reports": "a/regions/gate-regions/reports", "measures": "a/measures/regions", "units": ["2_1"]}}, "photo": "a/photo"}), encoding="utf-8")
        code, said = self.call(self.at / "x.json", self.at / "y.json", "--rule", "same")
        self.assertEqual(code, 0)
        self.assertIn("block: tiles solved: 1 -> 1 of 1", said)


class Measured(unittest.TestCase):
    def test_a_solve_with_no_mesh_is_not_measured(self):
        """Route status is told of whole solves: one stopped after its transport misses what falls back later."""
        with tempfile.TemporaryDirectory() as f:
            p = Path(f) / "1_1.pkl"
            p.write_bytes(pickle.dumps({"r": types.SimpleNamespace(status={})}))
            with mock.patch("terrain3.spikes.records.MAP", Path(f)):
                (Path(f) / "index.json").write_text("{}", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "only a full solve"):
                    M.one((str(p), f, None, None, None, {}))

    def test_a_refused_tile_is_told(self):
        with tempfile.TemporaryDirectory() as f:
            p = Path(f) / "1_1.pkl"
            p.write_bytes(pickle.dumps({"error": "no", "cls": "Infeasible"}))
            with mock.patch("terrain3.spikes.records.MAP", Path(f)):
                (Path(f) / "index.json").write_text("{}", encoding="utf-8")
                self.assertEqual(M.one((str(p), f, None, f, None, {"1_1": "R1"})), [("1_1", "refused", None, None)])
            self.assertEqual(json.loads((Path(f) / "1_1.json").read_text(encoding="utf-8"))["ruler"], M.RULER)


if __name__ == "__main__":
    unittest.main()
