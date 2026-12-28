"""The owner's rule in two parts for a change that moves floors (terrain3_compare/gate.py --rule floors), and the
judge it takes, terrain3_compare/photo_nearer.py: made-up floors under a made-up photo mesh, and made-up runs.

    .venv/bin/python -m unittest test_terrain3_gate_floors
"""
import json
import types
import unittest
from unittest import mock

import numpy as np
import shapely

import test_terrain3_gate as T
from terrain3_compare import area, gate as G, photo_nearer as N
from test_terrain3_gate_labels import tile

SEEN = 200.0
grid = lambda v=SEEN, n=40: np.full((n, n), float(v))
LAND = lambda k: np.full(len(k), N.CLASSES.index("land"))


def said(old, new, seen=SEEN):
    """What the mesh says of one cell in the middle of a flat place."""
    f = [grid(v) for v in (old, new, seen)]
    return N.SAID[N.judge(*f, N.usable(*f))[20, 20]]


class Cells(unittest.TestCase):
    CASES = (("the new one on the mesh, the old one 0.5 m under it", 199.5, 200.0, "new nearer"), ("both within 0.3 m, 0.1 m apart in error", 200.2, 200.1, "new nearer"),
             ("both within 0.3 m, as well as each other", 199.9, 200.12, "even"), ("both off", 201.0, 200.5, "both off"), ("the other has no floor", np.nan, 200.1, "new nearer"),
             ("no floor, and one that is off", np.nan, 201.0, "both off"), ("both far under it: a roof, or both too low", 195.0, 199.1, "not judged"))
    SWAPPED = {"new nearer": "old nearer", "old nearer": "new nearer"}

    def test_each_answer_and_the_same_when_swapped(self):
        for name, old, new, want in self.CASES:
            self.assertEqual(said(old, new), want, name)
            self.assertEqual(said(new, old), self.SWAPPED.get(want, want), name)

    def test_where_the_mesh_cannot_judge(self):
        old, new = grid(199.0), grid(200.0)
        seen = grid()
        seen[:, 20:] = 200.4                # (a kerb, or a wall: not flat on either side of it)
        seen[5, 5] = np.nan                 # (a hole in it: nor beside it)
        ok = N.usable(old, new, seen)
        self.assertFalse(ok[:, 19:21].any() or ok[4:7, 4:7].any())
        self.assertTrue(ok[10, 18] and ok[10, 21] and ok[7, 7])
        self.assertTrue(N.usable(old, new, grid(200.75)).all())   # (a street 0.75 m too low is still seen)
        self.assertFalse(N.usable(old, new, grid(200.85)).any())  # (a car's roof)
        self.assertTrue(N.usable(old, new, grid(190.0)).all())    # (a floor over the mesh always is)

    def test_which_cells_moved(self):
        f = np.array([200.0, 200.0, np.nan, np.nan]), np.array([200.09, 200.11, 200.0, np.nan])
        self.assertEqual(N.moved(*f).tolist(), [False, True, True, False])
        self.assertEqual([N.APART[k] for k in N.apart(np.array([0, 0, 0, 0, 0, np.nan]), np.array([0.2, 0.4, 0.9, 2.0, 7.0, 1.0]))], list(N.APART))


class Tile(unittest.TestCase):
    def test_square_metres_by_class_and_size(self):
        old, new = grid(), grid()
        old[:8, :8] = 199.0      # 4 m2 mended by 1 m
        new[20:24, 0:8] = 199.8  # 2 m2 made 0.2 m worse
        new[30:34, 30:34] = np.nan  # 1 m2 lost
        cls = lambda k: np.where(k // 40 < 25, N.CLASSES.index("footpath"), N.CLASSES.index("land"))
        got, places, _ = N.of_tile(old, new, grid(), cls)
        f, l = got["footpath"], got["land"]
        self.assertEqual((f["differs"], f["new nearer"], f["old nearer"], f["not judged"]), (6, 4, 2, 0))
        self.assertEqual(f["by size"], {"to 0.25 m": [0, 2, 0, 0, 0], "to 1 m": [4, 0, 0, 0, 0]})
        self.assertEqual((l["old nearer"], l["by size"], l["over 1 m"]), (1, {"one has no floor": [0, 1, 0, 0, 0]}, [0, 1]))
        self.assertEqual(places, [{"class": "land", "m2": 1.0, "at": [7.6, 7.6], "off before": 0.0, "off now": None}])

    def test_the_area_over_a_metre_off_is_of_all_cells(self):
        """0.95 to 1.03 m: no cell counts as moved, and 100 m2 are newly over a metre off."""
        got, places, _ = N.of_tile(grid(SEEN + 0.95), grid(SEEN + 1.03), grid(), LAND)
        n = got["land"]
        self.assertEqual((n["differs"], n["over 1 m"], n["over 1 m, where they differ"], n["newly over 1 m"], n["newly over 1 m, by under 0.1 m"], places), (0, [0, 100], [0, 0], 100, 100, []))
        n = N.of_tile(grid(SEEN + 0.5), grid(SEEN + 1.5), grid(), LAND)[0]["land"]
        self.assertEqual((n["newly over 1 m"], n["newly over 1 m, by under 0.1 m"]), (100, 0))
        n = N.of_tile(grid(SEEN + 1.5), grid(SEEN + 1.5), grid(), LAND)[0]["land"]  # (what is off in both counts in both)
        self.assertEqual((n["over 1 m"], n["newly over 1 m"]), ([100, 100], 0))

    def test_a_small_place_is_not_listed(self):
        new = grid()
        new[10:12, 10:17] = 199.0
        self.assertEqual(N.of_tile(grid(), new, grid(), LAND)[1], [])
        new[12, 10:12] = 199.0
        self.assertEqual([(p["m2"], p["off before"], p["off now"]) for p in N.of_tile(grid(), new, grid(), LAND)[1]], [(1.0, 0.0, 1.0)])

    def test_no_area_is_over_a_metre_where_the_mesh_cannot_judge(self):
        got = N.of_tile(grid(), grid(195.0), grid(SEEN + 5), LAND)[0]["land"]  # (a tree over both)
        self.assertEqual((got["not judged"], got["over 1 m"], got["newly over 1 m"]), (100, [0, 0], 0))

    def test_places_where_the_mesh_cannot_judge(self):
        old, new, seen = grid(), grid(), grid(SEEN + 5)
        new[:8, :8], new[20:24, 20:23], new[30:34, 30:34], new[10:14, 20:24] = 194.0, 194.0, np.nan, 199.6  # (4 m2; under 1 m2; lost; 0.4 m)
        cls = lambda c: lambda k: np.full(len(k), N.CLASSES.index(c))
        for c in ("deck", "street", "track"):
            _, places, unseen = N.of_tile(old, new, seen, cls(c))
            self.assertEqual((places, unseen), ([], [{"class": c, "m2": 4.0, "at": [0.1, 0.1], "up": -6.0}, {"class": c, "m2": 1.0, "at": [7.6, 7.6], "up": None}]))
        self.assertEqual(N.of_tile(old, new, seen, cls("land"))[2], [])
        self.assertEqual(N.of_tile(old, new, grid(), cls("deck"))[2], [])  # (where it can judge they are places)

    def test_sums(self):
        t = [{"classes": N.of_tile(grid(199.0), grid(), grid(), LAND)[0]}, {"classes": N.of_tile(grid(), grid(199.5), grid(), LAND)[0]}, {"classes": {}}]
        n = N.summed(t)["land"]
        self.assertEqual((n["differs"], n["new nearer"], n["old nearer"], n["by size"]), (200, 100, 100, {"to 1 m": [100, 0, 0, 0, 0], "to 0.5 m": [0, 100, 0, 0, 0]}))


class Drawn(unittest.TestCase):
    def tiles(self, wins, solved):
        return {f"t{k}": {"solved": s, "classes": {"land": dict(zip(N.SAID, (*w, 0, 0, 0)))}} for k, (w, s) in enumerate(zip(wins, solved))}

    def test_what_was_solved_together_in_either_run_is_drawn_together(self):
        t = self.tiles([(1, 0)] * 5, [("t0", "A"), ("t1", "A"), ("B", "t2"), ("B", "t3"), ("t4", "t4")])
        self.assertEqual(N.units(t), [["t0", "t1"], ["t2", "t3"], ["t4"]])

    def test_the_range(self):
        """Eight tiles, half won by each: as eight solves a half, about; as two blocks all or nothing."""
        wins = [(10, 0), (0, 10)] * 4
        lo, hi = N.spread(self.tiles(wins, [(f"t{k}",) * 2 for k in range(8)]), ("land",))
        self.assertTrue(0.1 < lo < 0.3 and 0.7 < hi < 0.9, (lo, hi))
        self.assertEqual(N.spread(self.tiles(wins, [(f"t{k}", "AB"[k % 2]) for k in range(8)]), ("land",)), (0, 1))
        self.assertIsNone(N.spread(self.tiles(wins, [(f"t{k}", "A") for k in range(8)]), ("land",)))
        self.assertIsNone(N.spread(self.tiles(wins, [(f"t{k}",) * 2 for k in range(8)]), ("footpath",)))


class Classes(unittest.TestCase):
    ring = staticmethod(lambda *b: [np.array(shapely.box(*b).exterior.coords)])

    def records(self):
        a = lambda kind, level, *b: {"kind": kind, "level": level, "rings": self.ring(*b)}
        rail = lambda y, z, mode="rail": {"mode": mode, "pts": np.array([[0.0, y, z], [100, y, z]])}
        return {"areas": [a("building", 0, 0, 0, 10, 10), a("road", 1, 5, 0, 20, 10), a("road", 0, 0, 0, 100, 20), a("pavement", 0, 0, 20, 100, 25), a("pavement", 1, 50, 20, 60, 25)],
                "rails": [rail(5, 200.0), rail(15, 185.0), rail(18, np.nan, "tram"), rail(18.5, np.nan)],
                "ways": [{"tags": {"highway": "footway"}, "pts": np.array([[0.0, 60, 0], [100, 60, 0]])}, {"tags": {"highway": "service"}, "pts": np.array([[0.0, 70, 0], [100, 70, 0]])}]}

    def test_the_first_that_holds_a_cell(self):
        d, floors = self.records(), (grid(200, 400), grid(195, 400))
        rails = N.rails_at_the_top(d, (0.0, 0.0, 100.0, 100.0), floors)
        self.assertEqual(sorted(set(rails[:, 1])), [5, 18])  # (the bore 15 m down makes no street a track; a rail with no height neither)
        self.assertEqual(sorted(set(N.rails_at_the_top(d, (0.0, 0.0, 100.0, 100.0), (floors[0], grid(186, 400)))[:, 1])), [5, 15, 18])  # (near the floor of either run)
        at = {"building": (7, 5), "deck": (15, 5), "track": (50, 6), "street": (50, 12), "footpath": (30, 22), "land": (50, 40)}
        got = N.class_of(N.shapes(d, rails), np.array(list(at.values()), float))
        self.assertEqual([N.CLASSES[k] for k in got], list(at))
        got = N.class_of(N.shapes(d, rails), np.array([(55.0, 22), (50, 60.5), (50, 70), (50, 18.2)]))
        self.assertEqual([N.CLASSES[k] for k in got], ["deck", "footpath", "land", "track"])

    def test_a_tile(self):
        with T.tempfile.TemporaryDirectory() as f:
            f = T.Path(f)
            old, new = grid(199.0, 1000), grid(200.0, 1000)
            for n, z in (("a", old), ("b", new)):
                np.save(f / f"{n}.npy", z.astype(np.float32))
            (f / "index.json").write_text("{}", encoding="utf-8")
            box = (0.0, 0.0, 250.0, 250.0)
            seen = grid(200.0, 1000)
            with mock.patch("terrain3.spikes.records.MAP", f), mock.patch("terrain3_compare.measures.records", lambda *k: (self.records(), box)), mock.patch("terrain3.sources.Frame", lambda b: types.SimpleNamespace(crs=None)), \
                    mock.patch("terrain3_compare.photo.photo", lambda *k: (seen, 3)):
                key, rec = N.one(("1_1", f / "a.npy", f / "b.npy"))
                self.assertEqual((key, rec["status"], rec["missing photo nodes"]), ("1_1", "judged", 3))
                self.assertAlmostEqual(sum(c["new nearer"] for c in rec["classes"].values()), 62500)
                self.assertAlmostEqual(rec["classes"]["building"]["differs"], 100, delta=1)
                self.assertEqual(N.one(("1_1", f / "a.npy", f / "a.npy"))[1]["status"], "same floors")
                np.save(f / "c.npy", old.astype(np.float32) + np.float32(0.4))  # (moved by under half a metre: judged)
                self.assertEqual(N.one(("1_1", f / "a.npy", f / "c.npy"))[1]["status"], "judged")
                seen[:] = -np.inf
                rec = N.one(("1_1", f / "a.npy", f / "b.npy"))[1]
                self.assertEqual((rec["status"], sum(c["not judged"] for c in rec["classes"].values())), ("no photo mesh", 62500))


class Here:
    """An executor that does its work here."""
    def __init__(self, *_): pass
    def __enter__(self): return self
    def __exit__(self, *_): pass
    map = staticmethod(map)


class DrawnFrom(T.Runs):
    """The floors a run is judged by are its own: `draw` says of which mesh they are, and the judge asks."""
    def solve(self, name, z, tiles=((4, 8),), **extra):
        m = T.mesh(((0, 0, 250, 250), z, "land/1", "earth", 0), ((0, 0, 10, 10), z - 5, "walk/subway", "asphalt", 0))
        kept = {"r": types.SimpleNamespace(mesh=m), "extra": extra}
        (self.at / "solves").mkdir(exist_ok=True)
        (self.at / "solves" / f"{name}.pkl").write_bytes(T.pickle.dumps({**kept, "tiles": tiles} if len(tiles) > 1 else kept))
        return area.digest(kept["r"])

    def drawn(self, out):
        (self.at / "index.json").write_text("{}", encoding="utf-8")
        with mock.patch("terrain3.spikes.records.MAP", self.at), mock.patch("terrain3.spikes.records.tile_box", lambda i, j, ix: T.BOX), mock.patch.object(N, "ProcessPoolExecutor", Here), \
                mock.patch.object(T.sys, "argv", ["photo_nearer", "draw", str(self.at / "solves"), str(self.at / out)]), T.contextlib.redirect_stdout(T.io.StringIO()):
            N.main()
        return self.at / out

    def nearer(self, before, after):
        out = self.at / "near.json"
        with mock.patch.object(N, "ProcessPoolExecutor", Here), mock.patch.object(T.sys, "argv", ["photo_nearer", str(before), str(after), str(out)]), T.contextlib.redirect_stdout(T.io.StringIO()), \
                mock.patch("terrain3.spikes.records.MAP", self.at), mock.patch("terrain3_compare.measures.records", lambda *k: ({"areas": [], "ways": [], "rails": []}, (0.0, 0.0, 250.0, 250.0))), \
                mock.patch("terrain3.sources.Frame", lambda b: types.SimpleNamespace(crs=None)), mock.patch("terrain3_compare.photo.photo", lambda *k: (grid(200.0, 1000), 0)):
            N.main()
        return json.loads(out.read_text(encoding="utf-8"))

    def run_of(self, name, sha, floors):
        rep = {"regions": {"4_8": {**T.report("R1"), "mesh sha": sha}}}
        r = T.base()
        r.update(reports=rep, off={}, what={}, folds={}, floors={})
        at = T.written(self.at / name, r)
        f = self.at / f"{name}.json"
        f.write_text(json.dumps({"name": name, "sets": {"regions": {"reports": str(at / "regions/gate-regions/reports")}}, "floors": str(floors)}), encoding="utf-8")
        return f

    def test_the_floors_and_what_they_are_of(self):
        sha = self.solve("4_8", 199.0)
        out = self.drawn("floors")
        z = np.load(out / "4_8.npy")
        self.assertEqual((z.shape, z.dtype, float(z.min()), float(z.max())), ((1000, 1000), np.float32, 199, 199))
        self.assertEqual(N.drawn_from(out / "4_8.npy", z), sha)
        self.assertIsNone(N.drawn_from(out / "4_8.npy", z + 1))   # (changed since)
        self.assertIsNone(N.drawn_from(out / "5_8.npy", z))       # (says nothing)
        both = self.solve("4_8", 198.0, ((4, 8), (5, 8)))         # (a block's tiles are of the block's mesh)
        out = self.drawn("floors")
        self.assertEqual([N.drawn_from(out / f"{t}.npy", np.load(out / f"{t}.npy")) for t in ("4_8", "5_8")], [both] * 2)
        (self.at / "solves/4_8.pkl").write_bytes(T.pickle.dumps({"error": "no room", "tiles": ((4, 8), (5, 8))}))
        self.assertEqual(list(self.drawn("floors").iterdir()), [])  # (a refused solve leaves none of an older one)
        self.solve("4_8", 199.0, **{"mesh sha": "another"})
        with self.assertRaisesRegex(SystemExit, "holds"):
            self.drawn("floors")

    def test_the_judge_reads_each_runs_own(self):
        a = self.solve("4_8", 199.0)
        fa = self.drawn("fa")
        b = self.solve("4_8", 200.0)
        fb = self.drawn("fb")
        old, new = self.run_of("old", a, fa), self.run_of("new", b, fb)
        rec = self.nearer(old, new)["sets"]["regions"]["4_8"]
        self.assertEqual((rec["mesh sha"], rec["drawn from"], rec["classes"]["land"]["new nearer"]), ([a, b], [a, b], 62500))
        self.assertEqual(self.nearer(new, old)["sets"]["regions"]["4_8"]["classes"]["land"]["old nearer"], 62500)
        for bad in (self.run_of("stale", b, fa), self.run_of("none", None, fb)):  # (the later run's reports beside the earlier one's drawings)
            with self.assertRaisesRegex(SystemExit, "were drawn from"):
                self.nearer(old, bad)
        (fb / "4_8.json").unlink()
        with self.assertRaisesRegex(SystemExit, "do not say of which mesh"):
            self.nearer(old, new)


# ---------------------------------------------------------------- the rule
def numbers(nearer=0.0, further=0.0, far=(0.0, 0.0), hidden=0.0):
    return {"differs": nearer + further + hidden, "new nearer": nearer, "old nearer": further, "even": 0.0, "both off": 0.0, "not judged": hidden, "by size": {}, "over 1 m": list(far),
            "over 1 m, where they differ": list(far), "newly over 1 m": max(far[1] - far[0], 0.0), "newly over 1 m, by under 0.1 m": 0.0}


GOOD = {"footpath": numbers(10, 2), "land": numbers(10, 2)}
ALL = (f"regions: {G.FAULTS}", f"regions: {G.FELL}", f"regions: {G.WALKS}", f"regions: {G.GREW}", f"regions: {G.OTHERS}")
CREPT, EDGES, UNASKED = f"regions: {G.CREPT}", f"regions: {G.EDGES}", "regions: footpath faults over 0.5 m, new or grown, that the rule does not ask for by name"


class Rule(T.Runs):
    """Tile 1_1 of the regions is solved anew; nothing else is."""
    def judge(self, change=None, classes=GOOD, places=(), unseen=(), accepted=(), moved=True, judged=None, before=None, sets=None):
        def shas(r, tag):
            for s, us in r["reports"].items():
                for u, rep in us.items():
                    rep["mesh sha"] = tag if (s, u) == ("regions", "1_1") and moved else "same"
        a, b = T.base(), T.base()
        for r, f in ((a, before), (b, change)):
            if f:
                f(r)
        shas(a, "a"), shas(b, "b")
        self.n += 1
        runs = [G.Run(T.written(self.at / f"r{self.n}{n}", r), sets) for n, r in (("a", a), ("b", b))]
        at = N.sha(np.load(runs[1].floors / "1_1.npy")) if (runs[1].floors / "1_1.npy").exists() else None
        j = {"limits": N.LIMITS, "sets": {"regions": {"1_1": {"status": "judged", "mesh sha": ["a", "b"], "floors": [at, at], "drawn from": ["a", "b"], "solved": ["1_1", "1_1"], "classes": classes, "places": list(places), "unseen": list(unseen)}}}}
        if judged:
            judged(j)
        v = G.floors(*runs, j, accepted, self.at)
        return v, [i["item"] for i in v.items if i["state"] == "fail"], [i["item"] for i in v.items if i["state"] == "open"]

    def more(self, *problems, others=()):
        def change(r):
            old = r["reports"]["regions"]["1_1"]
            tile(r, "regions", "1_1", old["problems"] + [p for q in problems for p in q], [T.FELL, *others])
        return change

    def picture(self):
        (self.at / "a.png").write_bytes(b"\x89PNG\r\n\x1a\nx")
        return {"why": "the survey is right", "by": "the owner", "picture": "a.png"}

    def test_a_change_with_nothing_worse(self):
        v, failed, open_ = self.judge()
        self.assertEqual((v.head["verdict"], failed, open_), ("pass", [], []))
        v, failed, open_ = self.judge(moved=False, judged=lambda j: j["sets"].clear())  # (a mesh that is the same is judged by nothing)
        self.assertEqual((v.head["verdict"], failed, open_), ("pass", [], []))

    def test_track_and_streets_are_strict(self):
        for kind in ("track", "street"):
            bad = self.more(T.line("OSM/w20", kind, 1150, 2020, 3, 0.6))
            v, failed, open_ = self.judge(bad)
            self.assertEqual((failed, open_), ([ALL[0]], []))
            self.assertIn("OSM/w20", self.names(v, ALL[0])[0])
            self.assertEqual(self.judge(self.more(T.line("OSM/w20", kind, 1150, 2020, 3, 0.5)))[1], [])
        grown = lambda r: tile(r, "regions", "1_1", [p if p[0] != "OSM/w8" else [*p[:6], -0.9, *p[7:]] for p in r["reports"]["regions"]["1_1"]["problems"]])
        v, failed, _ = self.judge(grown)
        self.assertEqual(failed, [ALL[0]])
        self.assertIn("[grown] street, 0.90 m", self.names(v, ALL[0])[0])

    def test_a_fault_that_grew_by_less_than_half_a_metre_is_named(self):
        """The owner's words are "every new or grown measured fault over 0.5 m": 2.92 to 3.41 m is one."""
        at = lambda s, x=1150, kind="track": self.more(T.line("DI/6/0", kind, x, 2020, 3, s))
        for old, new, fails, opens in ((2.92, 3.41, 1, 0), (0.6, 1.09, 1, 0), (4.0, 4.06, 1, 0), (4.0, 4.05, 0, 1), (4.0, 4.01, 0, 1), (4.0, 4.0, 0, 0), (4.0, 3.5, 0, 0), (0.48, 0.52, 0, 1), (0.4, 0.5, 0, 0), (0.44, 0.52, 1, 0)):
            for kind in ("track", "street"):
                v, failed, open_ = self.judge(at(new, kind=kind), before=at(old, kind=kind))
                self.assertEqual((failed, open_), ([ALL[0]] * fails, [CREPT] * opens), (old, new))
                for item, n in ((ALL[0], fails), (CREPT, opens)):
                    self.assertEqual(["DI/6/0" in x and "[grown]" in x for x in self.names(v, item)], [True] * n)
        v, failed, _ = self.judge(at(1.09, 1152), before=at(0.6))  # (and where it moved by 2 m as well)
        self.assertEqual(failed, [ALL[0]])

    def test_a_fault_that_only_moved_is_told(self):
        item = "regions: faults over 0.5 m that moved within 5 m, no further off than what was there"
        at = lambda x, n=1: self.more(T.line("DI/6/0", "track", x, 2020, n, 0.8))
        told = lambda v: [x.split()[1] for i in v.items if i["item"] == item for x in i["listed"]]
        for x, n, want in ((1150, 1, []), (1150.5, 1, []), (1152, 1, ["DI/6/0"]), (1150, 8, ["DI/6/0"])):  # (along, or spread)
            v, failed, open_ = self.judge(at(x, n), before=at(1150))
            self.assertEqual((failed, open_, told(v)), ([], [], want), (x, n))
        self.assertEqual(self.judge(at(1156), before=at(1150))[1], [ALL[0]])

    def test_platform_edges_are_open(self):
        edge = lambda s: self.more(T.line("OSM/w40", "platform edge", 1150, 2020, 3, s))
        for old, new, want in ((None, 3.0, [EDGES]), (0.6, 0.9, [EDGES]), (0.6, 0.6, []), (None, 0.4, [])):
            v, failed, open_ = self.judge(edge(new), before=edge(old) if old else None)
            self.assertEqual((failed, open_), ([], want), (old, new))
        self.assertEqual(self.judge(None, before=edge(3.0))[1:], ([], []))

    def test_a_street_no_longer_told_of_is_open(self):
        item = "regions: tracks and streets the report no longer tells of"
        def tells(*fs):
            return lambda r: r["reports"]["regions"]["1_1"]["features"].extend(fs)
        f = lambda route, **k: {"route": route, "kind": "street", "status": "clean", "length": 141.0, "clusters": [], **k}
        self.assertEqual(self.judge(before=tells(f("OSM/w60")))[1:], ([], [item]))
        self.assertEqual(self.judge(tells(f("OSM/w60+OSM/w61")), before=tells(f("OSM/w60"), f("OSM/w61@2")))[1:], ([], []))  # (the same ways, told as one)
        for g in (f("OSM/w60", kind="footpath"), f("OSM/w60", status="unsurveyed", inside=30.0)):  # (one the checker did not judge is listed)
            self.assertEqual(self.judge(before=tells(g))[1:], ([], []))

    def test_nothing_gone_pays_for_a_new_one(self):
        old = self.more(*(T.line(f"OSM/w{k}", "street", 1150, 2020 + 9 * k, 9, 3.0) for k in range(8)))
        v, failed, _ = self.judge(self.more(T.line("OSM/w50", "street", 1050, 2050, 3, 0.6)), before=old)
        self.assertEqual((failed, len(self.names(v, ALL[0]))), ([ALL[0]], 1))
        self.assertIn("1 new, 8 gone", next(i["told"] for i in v.items if i["item"] == ALL[0]))

    def test_a_name_on_track_or_street_needs_a_picture(self):
        bad = self.more(T.line("OSM/w20", "street", 1150, 2020, 3, 0.6))
        key = "regions/1_1 OSM/w20 evidence @1150.0,2020.0"
        self.assertEqual(self.judge(bad, accepted=[{"key": key, "size": [0.6, 3], **self.picture()}])[1], [])
        (self.at / "empty.png").write_bytes(b""), (self.at / "text.png").write_bytes(b"a picture of a street")
        for e in ({}, *({"picture": p} for p in ("none.png", "empty.png", "text.png", "."))):
            with self.assertRaisesRegex(SystemExit, "without a picture"):
                self.judge(bad, accepted=[{"key": key, "size": [0.6, 3], "why": "right", "by": "the owner", **e}])

    def test_a_stretch_that_fell_back(self):
        f = lambda route, a, b, kind="street": {**T.FELL, "route": route, "kind": kind, "inside": float(b - a), "stretches": [[[1000.0 + a, 2005.0], [1000.0 + b, 2005.0]]]}
        def fell(*of):
            def change(r):
                for s in ("census", "regions"):
                    tile(r, s, "1_1", others=list(of) if s == "regions" else [f("OSM/w1", 0, 10)])
            return change
        old = fell(f("OSM/w1", 0, 10))
        self.assertEqual(self.judge(fell(f("OSM/w1", 0, 10)), before=old)[1:], ([], []))
        for now in (fell(f("OSM/w1", 0, 10), f("OSM/w70", 50, 60)), fell(f("OSM/w1", 0, 14)), fell(f("OSM/w1", 0, 10), f("OSM/w70", 50, 60, "track"))):
            v, failed, open_ = self.judge(now, before=old)
            self.assertEqual((failed, open_, len(self.names(v, ALL[1]))), ([ALL[1]], [], 1))
        self.assertEqual(self.judge(fell(f("OSM/w1", 0, 10), f("OSM/w70", 50, 60, "footpath")), before=old)[1:], ([], [ALL[4]]))
        self.assertEqual(self.judge(fell(f("OSM/w1", 0, 10.5)), before=old)[1], [ALL[1]])
        now = fell(f("OSM/w1", 0, 14))
        key = self.names(self.judge(now, before=old)[0], ALL[1])[0].split(" [")[0]
        self.assertEqual(self.judge(now, before=old, accepted=[{"key": key, "size": [14.0], **self.picture()}])[1:], ([], []))
        self.assertEqual(self.judge(now, before=old, accepted=[{"key": key, "size": [13.0], **self.picture()}])[1], [ALL[1]])
        with self.assertRaisesRegex(SystemExit, "without a picture"):
            self.judge(now, before=old, accepted=[{"key": key, "size": [14.0], "why": "no room", "by": "the owner"}])

    def test_footpath_faults(self):
        new = lambda s: self.more(T.line("OSM/w20", "footpath", 1150, 2020, 3, s))
        self.assertEqual(self.judge(new(1.2))[1:], ([ALL[2]], []))
        v, failed, open_ = self.judge(new(0.9))
        self.assertEqual((failed, open_), ([], []))
        self.assertIn("OSM/w20", next(i["listed"][0] for i in v.items if i["item"] == UNASKED))
        key = "regions/1_1 OSM/w20 evidence @1150.0,2020.0"
        self.assertEqual(self.judge(new(1.2), accepted=[{"key": key, "size": [1.2, 3], "why": "right", "by": "the owner"}])[1:], ([], []))
        self.assertEqual(self.judge(self.more(T.line("OSM/w20", "footpath", 1150, 2020, 3, None, "support")))[1:], ([ALL[2]], []))
        deeper = lambda s: lambda r: tile(r, "regions", "1_1", [p if p[0] != "OSM/w7" else [*p[:6], s, *p[7:]] for p in r["reports"]["regions"]["1_1"]["problems"]])
        self.assertEqual(self.judge(deeper(1.2))[1:], ([], [ALL[3]]))  # (0.7 to 1.2 m: grown, and the decision says "new")
        self.assertEqual(self.judge(deeper(0.98))[1:], ([], []))
        at = lambda s: self.more(T.line("OSM/w20", "footpath", 1150, 2020, 3, s))
        for was, now in ((1.1, 1.55), (0.97, 1.01)):  # (not asked for, and told)
            v, failed, open_ = self.judge(at(now), before=at(was))
            self.assertEqual((failed, open_), ([], []))
            self.assertIn("OSM/w20", next(i["listed"][0] for i in v.items if i["item"] == UNASKED))
        two = self.more(T.line("OSM/w20", "footpath", 1150, 2020, 3, 1.2), T.line("OSM/w20", "footpath", 1159, 2020, 3, 1.2))
        v, failed, open_ = self.judge(two, before=self.more(T.line("OSM/w20", "footpath", 1150, 2020, 21, None, "support")))  # (two faults where 10 m had no floor at all: one is new)
        self.assertEqual((failed, open_), ([ALL[2]], [ALL[3]]))
        self.assertIn("[new, without a measure before]", self.names(v, ALL[2])[0])

    def test_each_of_footpaths_and_land_is_nearer_over_more(self):
        item = lambda c: f"regions: {c}, nearer the photo mesh over more area than further"
        for c in ("footpath", "land"):
            for n, state in ((numbers(5, 6), "fail"), (numbers(5, 5), "fail"), (numbers(5, 4.9375), None), (numbers(0, 0, hidden=9), "open"), (numbers(0, 0), None)):
                _, failed, open_ = self.judge(classes={**GOOD, c: n})
                self.assertEqual((failed, open_), ([item(c)] if state == "fail" else [], [item(c)] if state == "open" else []), (c, n))
        _, failed, _ = self.judge(classes={"footpath": numbers(5, 6), "land": numbers(1000, 1), "deck": numbers(1000, 0), "street": numbers(1000, 0)})
        self.assertEqual(failed, [item("footpath")])

    def test_the_area_over_a_metre_off_does_not_grow(self):
        for c in ("footpath", "land"):
            item = f"regions: {c}, area over 1 m off the photo mesh"
            self.assertEqual(self.judge(classes={**GOOD, c: numbers(10, 2, (4.0, 4.0625))})[1], [item])  # (one cell)
            self.assertEqual(self.judge(classes={**GOOD, c: numbers(10, 2, (4.0, 4.0))})[1], [])
            still = {**numbers(10, 2, (4.0, 5.0)), "over 1 m, where they differ": [4.0, 4.0]}  # (of all cells, not of those that moved)
            self.assertEqual(self.judge(classes={**GOOD, c: still})[1], [item])

    def test_decks_streets_and_tracks_are_told_by_place(self):
        v, failed, open_ = self.judge(classes={**GOOD, "deck": numbers(1, 50, (0, 50))})
        self.assertEqual((failed, open_), ([], []))
        item = "regions: places of decks, streets and tracks over 0.5 m worse by the photo mesh"
        place = lambda c, now=None: {"class": c, "m2": 20.7, "at": [1100.1, 2100.1], "off before": 0.09, "off now": now}
        for c in ("deck", "street", "track"):
            v, failed, open_ = self.judge(places=[place(c)])
            self.assertEqual((failed, open_), ([], [item]))
            self.assertEqual(self.names(v, item), [f"photo regions/1_1 {c} @1100.1,2100.1: 20.7 m2, 0.09 m off before, no floor now"])
            e = {"key": f"photo regions/1_1 {c} @1100.1,2100.1", "size": [20.7, "none"], **self.picture()}
            self.assertEqual(self.judge(places=[place(c)], accepted=[e])[1:], ([], []))
            with self.assertRaisesRegex(SystemExit, "without a picture"):
                self.judge(places=[place(c)], accepted=[{k: v for k, v in e.items() if k != "picture"}])
            for size, want in (([20.7, 4.0], []), ([20.7, 3.9], [item]), ([20.6, 4.0], [item])):
                self.assertEqual(self.judge(places=[place(c, 4.0)], accepted=[{**e, "size": size}])[2], want)
        self.assertEqual(self.judge(places=[place("land"), place("building")])[1:], ([], []))

    def test_a_deck_that_moved_where_the_mesh_cannot_judge_is_told(self):
        v, failed, open_ = self.judge(unseen=[{"class": "deck", "m2": 35.0, "at": [1100.1, 2100.1], "up": -6.0}, {"class": "track", "m2": 2.0, "at": [1.0, 2.0], "up": None}])
        self.assertEqual((failed, open_), ([], []))
        self.assertEqual(next(i for i in v.items if "cannot judge" in i["item"])["listed"], ["regions/1_1 deck @1100.1,2100.1: 35.0 m2, -6.00 m", "regions/1_1 track @1.0,2.0: 2.0 m2, a floor in one run only"])

    def test_what_cannot_be_judged_is_open(self):
        item = "regions: tiles whose mesh moved, judged by the photo mesh"
        for how in (lambda j: j["sets"].clear(), lambda j: j["sets"]["regions"]["1_1"].update(status="no photo mesh")):
            v, failed, open_ = self.judge(judged=how)
            self.assertEqual((v.head["verdict"], failed, open_, self.names(v, item)), ("open", [], [item], ["regions/1_1"]))

    def test_what_was_judged_is_these_two_runs(self):
        with self.assertRaisesRegex(SystemExit, "other solves"):
            self.judge(judged=lambda j: j["sets"]["regions"]["1_1"].update({"mesh sha": ["a", "c"]}))
        for drawn in (["a", "a"], ["b", "a"], [None, "b"]):
            with self.assertRaisesRegex(SystemExit, "were drawn from"):
                self.judge(judged=lambda j: j["sets"]["regions"]["1_1"].update({"drawn from": drawn}))
        with self.assertRaisesRegex(SystemExit, "were drawn from"):
            self.judge(judged=lambda j: j["sets"]["regions"]["1_1"].pop("drawn from"))
        v = self.judge(judged=lambda j: j["sets"]["regions"]["1_1"].update(status="same floors", classes={}))[0]
        self.assertIn("1 of 1; 1 of them have the same top floors", v.text())
        with self.assertRaisesRegex(SystemExit, "no longer there"):
            self.judge(judged=lambda j: [(self.at / f"r{self.n}{k}/photo/floors/1_1.npy").unlink() for k in "ab"])
        with self.assertRaisesRegex(SystemExit, "drawn again"):
            self.judge(judged=lambda j: j["sets"]["regions"]["1_1"]["floors"].reverse() or j["sets"]["regions"]["1_1"].update(floors=["x", "y"]))
        with self.assertRaisesRegex(SystemExit, "other limits"):
            self.judge(judged=lambda j: j.update(limits={**N.LIMITS, "fit": 9.0}))

    def test_land_off_lidar_is_a_sum(self):
        item = "regions: open land over 1 m off LiDAR, all tiles"
        off = lambda u, n: lambda r: r["off"]["regions", u].__setitem__((50, slice(50, 50 + n)), 3.0)
        self.assertEqual(self.judge(off("1_1", 1))[1], [item])
        both = lambda r: (r["off"]["regions", "2_1"].__setitem__(slice(None), 0), off("1_1", 20)(r))  # (20 m2 mended in one tile, 20 spoilt in the next)
        v, failed, _ = self.judge(both)
        self.assertEqual(failed, [])
        self.assertIn("20 m2, up to +3.00 m", str(next(i["listed"] for i in v.items if i["item"] == item)))
        hole = lambda r: r["what"]["regions", "1_1"].__setitem__((slice(60, 63), slice(60, 63)), T.M.HOLE)
        item = "regions: places with no floor at all that had one"
        v, failed, _ = self.judge(hole)
        self.assertEqual(failed, [item])
        e = {"key": self.names(v, item)[0].split(": ")[0], "why": "a pond", "by": "the owner"}
        for size, want in (([9], []), ([8], [item])):
            self.assertEqual(self.judge(hole, accepted=[{**e, "size": size}])[1], want)

    def test_what_is_only_told(self):
        def change(r):
            tile(r, "regions", "1_1", r["reports"]["regions"]["1_1"]["problems"] + T.line("OSM/w20", "street", 1150, 2020, 3, 0.4))
            r["photo"]["R1"]["classes"]["decks"]["p95 |d|"] += 0.3
            r["folds"]["regions", "1_1"].append({"step": 19.0, "m": 40.0, "at": [1200.0, 2200.0]})
        v, failed, open_ = self.judge(change)
        self.assertEqual((failed, open_), ([], []))
        text = v.text()
        for part in ("R1: street 3 -> 4", "worse: R1 decks: p95 |d| 0.200 -> 0.500", "19.0 m over 40 m"):
            self.assertIn(part, text)

    def test_what_stays_as_it_was(self):
        self.assertEqual(self.judge(lambda r: r["photo"]["R1"]["classes"]["open streets"].update({"meets the open-floor bar": False}))[1], ["photo mesh, R1: open streets meet the bar"])
        crash = lambda r: (r["reports"]["regions"].update({"1_1": {"stratum": "R1", "status": "crashed", "why": "a wall"}}), r["refused"].add(("regions", "1_1")))
        self.assertEqual(self.judge(crash)[1], ["regions: tiles solved"])

    def test_a_track_no_longer_drawn_is_open(self):
        item = "regions: track and streets not solved as surveyed, metres inside each tile"
        for kind, want in (("track", [item]), ("street", [item]), ("footpath", [])):
            gone = self.more(others=[{"route": "OSM/w90 (not drawn)", "status": "not drawn", "inside": 30.0, "kind": kind}])
            self.assertEqual(self.judge(gone)[1:], ([], want), kind)

    def test_the_command(self):
        call = lambda *k: T.CommandLine.call(self, *k)
        a = T.written(self.at / "a", T.base())
        j = self.at / "j.json"
        j.write_text(json.dumps({"limits": N.LIMITS, "sets": {}}), encoding="utf-8")
        with T.contextlib.redirect_stderr(T.io.StringIO()):
            for bad in ((a, a), (a, a, "--rule", "floors"), (a, a, "--rule", "same", "--nearer", j)):
                with self.assertRaises(SystemExit):
                    call(*bad)
        code, said_ = call(a, a, "--rule", "floors", "--nearer", j)
        self.assertEqual(code, 2)  # (reports without a mesh's sum: nothing says that no floor moved)
        self.assertIn('rule "floors"', said_)


if __name__ == "__main__":
    unittest.main()
