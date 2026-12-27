"""What the first tests of seams.py, measures.py and gate.py let through: faults that both tiles of
an edge share, runs that are not what they say, land that is worse though no tile's sum is, and rules nothing held."""
import copy
import json
import pickle
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import shapely

import test_terrain3_gate as T
import test_terrain3_seams as X
from terrain3_compare import gate as G, measures as M, seams as S

A, B, EDGE = X.A, X.B, X.EDGE
R1 = ("regions", "1_1")


def moved(m, f):
    return S.TileMesh(m.i, m.j, f(m.t.copy()), m.owner, m.kind, [int(l) if o else None for o, l in zip(m.floor, m.level)])


# ---------------------------------------------------------------- blocking: the seam checker
class BothTiles(unittest.TestCase):
    def test_both_tiles_stop_short_of_their_edge(self):
        """A gap 2 cm (or 2 m) wide along the whole edge: neither tile has a floor on it."""
        for reach in (0.01, 1.0):
            for stack in (X.land(), X.street_and_deck()):
                t = X.joint(stack)
                def back(v, d):
                    v[:, :, 0] = np.where(np.abs(v[:, :, 0] - 250) < 1e-6, 250 + d, v[:, :, 0])
                    return v
                gap = {A: moved(t[A], lambda v: back(v, -reach)), B: moved(t[B], lambda v: back(v, reach))}
                for shell in (None, t):
                    r = X.one(gap, shell=shell)
                    self.assertIn("b", r["failed"])
                    self.assertEqual(r["b"]["no floor m"], 250)

    def test_nothing_to_check_is_no_pass(self):
        t = X.joint(X.land())
        with self.assertRaises(ValueError):
            S.check({A: t[A]})

    def test_a_missing_record_is_no_pass(self):
        t = X.joint(X.land())
        with self.assertRaises(ValueError):
            S.check(t, records={"8_8|9_8": S.record_of(t[A], S.Edge(A, B), "0_0")})


class RecordsEnds(unittest.TestCase):
    def test_a_floor_that_crosses_the_records_in_the_middle_of_a_piece(self):
        """As high in the middle, 0.3 m off at either end: (a) looks at both ends."""
        t = X.joint(X.land())
        rec = S.record_of(t[A], S.Edge(A, B), "0_0")
        def tilt(v):
            on = np.abs(v[:, :, 0] - 250) < 1e-6
            v[:, :, 2] += np.where(on, 0.3 * (-1.0) ** np.round(v[:, :, 1] / X.CELL), 0)
            return v
        r = X.one({A: t[A], B: moved(t[B], tilt)}, records={EDGE: rec})["a"]
        self.assertFalse(r["ok"])
        self.assertEqual({f["what"] for f in r["b"]["faults"]}, {"open against the record"})


# ---------------------------------------------------------------- blocking: the driver
class Driver(T.Runs):
    def test_where_f2_failed_nothing_is_noise(self):
        """A street 6 m off in F1 in a tile that F2 did not solve."""
        def bad(r):
            r["reports"]["census"]["1_1"] = T.report("rail", r["reports"]["census"]["1_1"]["problems"] + T.line("OSM/w500", "street", 1020, 2020, 60, 6.0), [T.FELL])
        def crashed(r):
            r["reports"]["census"]["1_1"] = {"stratum": "rail", "status": "crashed", "why": "x"}
            r["off"].pop(("census", "1_1"))
        v = G.grid(self.run_(), self.run_(bad), self.run_(crashed))
        self.assertEqual(v.head["verdict"], "fail")
        self.assertIn("OSM/w500", self.names(v, "census: new clusters over 0.5 m in both")[0])

    def test_measures_of_another_solve(self):
        def signed(folder, rep, m):
            for part, sha in (("regions/gate-regions/reports", rep), ("measures/regions", m)):
                p = folder / part / "1_1.json"
                p.write_text(json.dumps({**json.loads(p.read_text(encoding="utf-8")), "mesh sha": sha}), encoding="utf-8")
            return G.Run(folder)
        a, b, c = (T.written(self.at / n, T.base()) for n in "abc")
        self.assertEqual(G.same(signed(a, "one", "one"), signed(b, "two", "two")).head["verdict"], "pass")
        with self.assertRaisesRegex(SystemExit, "not of one solve"):
            G.same(G.Run(a), signed(c, "two", "one"))

    def test_land_that_lost_its_floor(self):
        def hole(r):
            r["what"][R1][100:150, 100:150] = M.HOLE
            r["off"][R1][100:150, 100:150] = np.nan
        v, failed, _ = self.same(hole)
        self.assertEqual(failed, ["regions: open land over 1 m off LiDAR"])
        self.assertIn("2500 m2 with no floor at all", self.names(v, failed[0])[0])

    def test_one_deep_pit_among_many_small_gains(self):
        """600 m2 go from 1.05 to 0.95 m off, and 500 m2 are 8 m down: the tile's sum is better."""
        def before(r):
            r["off"][R1][150:180, 150:170] = 1.05
        def after(r):
            r["off"][R1][150:180, 150:170] = 0.95
            r["off"][R1][50:75, 50:70] = -8.0
        v = G.same(self.run_(before), self.run_(after))
        self.assertEqual(v.head["verdict"], "fail")
        self.assertIn("500 m2, up to -8.00", self.names(v, "regions: open land over 1 m off LiDAR")[0])

    def test_land_that_was_off_and_is_much_worse(self):
        def off(z):
            return lambda r: r["off"][R1].__setitem__((slice(150, 180), slice(150, 170)), z)
        self.assertEqual(G.same(self.run_(off(1.05)), self.run_(off(-12.0))).head["verdict"], "fail")
        self.assertEqual(G.same(self.run_(off(1.05)), self.run_(off(1.5))).head["verdict"], "pass")


class NotDrawn(unittest.TestCase):
    def test_a_blocks_tile_keeps_what_the_build_did_not_draw(self):
        """The build keeps service track in a hall with its blind routes, not in `found`: 60 m of it lie in
        the tile, whole (known by its way) or in part (by its pieces)."""
        ox, oy = S.ORIGIN
        at = lambda *p: np.array(p, float) - [ox, oy]
        q = np.array(T.quad(0, 0, 500, 250, 200.0), float) - [ox, oy, 0]
        told = {"status": "not drawn", "mode": "rail", "kind": "track", "why": "in a hall", "length": 100.0, "inside": 100.0, "at": [0, 0]}
        r = types.SimpleNamespace(mesh=types.SimpleNamespace(t=list(q), owner=["land/1"] * 2, kind=["earth"] * 2, level=[0, 0]), found=[], absent={},
                                  status={"DI/1/0": {**told, "sources": ["DI/1/0"]}, "DI/2/0 (not drawn)": {**told, "sources": ["DI/2/0"], "pieces": [at((190, 90), (290, 90)).tolist()]}})
        data = {"ways": [], "rails": [{"id": "DI/1/0", "pts": at((190, 50), (290, 50))}, {"id": "DI/2/0", "pts": at((0, 90), (500, 90))}]}
        p = M.part(r, (0, 0), [-ox, -oy, 250 - ox, 250 - oy], data)
        self.assertEqual({k: (v["status"], v["inside"]) for k, v in p.status.items()}, {"DI/1/0": ("not drawn", 60.0), "DI/2/0 (not drawn)": ("not drawn", 60.0)})

    def test_a_hole_is_told_from_anothers_floor(self):
        m = T.mesh(((0, 0, 200, 250), 200.0, "land/1", "earth", 0), ((200, 0, 230, 250), 200.0, "road/1", "asphalt", 0))
        got, what, _ = M.land(m, {"lidar": T.scan(), "areas": []}, T.BOX)
        self.assertEqual((got["no land m2"], got["no floor at all m2"]), (30 * 250, 20 * 250))


# ---------------------------------------------------------------- gaps: rules that were right and nothing held
class SeamRules(unittest.TestCase):
    def test_three_millimetres_are_a_mismatch(self):
        self.assertEqual(X.one(X.alone({A: X.land(), B: X.land(0.003)}))["b"]["mismatch m"], 250)

    def test_a_shell_of_other_levels_or_of_another_far_side(self):
        t = X.joint(X.Shell.ends)
        up = {k: S.TileMesh(m.i, m.j, m.t, m.owner, m.kind, [int(l) + (l > 0) if f else None for f, l in zip(m.floor, m.level)]) for k, m in t.items()}
        self.assertFalse(X.one(t, shell=up)["b"]["ok"])
        # The shell's b has the deck too: only b's side differs, by its floors.
        both = X.joint(X.street_and_deck())
        self.assertFalse(X.one(t, shell={A: t[A], B: both[B]})["b"]["ok"])

    def test_a_shell_with_no_floor_on_one_side_excuses_none(self):
        t = X.joint(X.land())
        t = {A: t[A], B: X.without(t[B], (t[B].t[:, :, 0].min(1) <= 250) & (t[B].t[:, :, 1].max(1) <= 25))}
        self.assertFalse(X.one(t, shell=t)["b"]["ok"])

    def test_a_wall_a_centimetre_higher_than_the_shells(self):
        self.assertFalse(X.one(X.joint(X.terrace(0.21)), shell=X.joint(X.terrace(0.2)))["g"]["ok"])

    def test_a_corner_that_is_no_number(self):
        t = X.joint(X.land())[A]
        with self.assertRaises(ValueError):
            moved(t, lambda v: np.where(np.arange(v.size).reshape(v.shape) == 5, np.nan, v))

    def test_steps_on_a_tile_edge_count_there_in_the_maps_grid_too(self):
        self.assertEqual(X.Steps.told(self, X.joint(X.terrace()), phase=S.MAP_PHASE)[0], 250)


class RecordRules(unittest.TestCase):
    def of(self, tiles, rec):
        return X.one(tiles, records={EDGE: rec})["a"]

    def test_a_later_tile_with_no_floor_there(self):
        t = X.joint(X.land())
        gone = X.without(t[B], (t[B].t[:, :, 0].min(1) < 251) & (t[B].t[:, :, 1].max(1) <= 25))
        r = self.of({A: t[A], B: gone}, S.record_of(t[A], S.Edge(A, B), "0_0"))
        self.assertEqual(r["b"]["faults"][0]["what"], "open against the record")

    def test_another_floor_a_millimetre_off_is_no_shared_one(self):
        """Another surface may lie a millimetre from the record's: half a sliver, no fault of (a)."""
        t = X.alone({A: X.land(), B: X.land(0.001, "land/9")})
        self.assertEqual(self.of(t, S.record_of(t[A], S.Edge(A, B), "0_0"))["b"]["faults"], [])

    def test_a_record_with_no_writer_holds_both(self):
        t = X.joint(X.terrace())
        r = self.of(t, S.record_of(t[A], S.Edge(A, B)))
        self.assertEqual((r["ok"], r["b"]["faults"][0]["what"]), (False, "not as recorded"))


class DriverRules(T.Runs):
    def told(self, *others):
        return lambda r: r["reports"]["regions"].update({"1_1": T.report("R1", r["reports"]["regions"]["1_1"]["problems"], others)})

    def test_another_route_that_falls_back_is_a_new_fault(self):
        """As many metres as before, on another street: only its name tells."""
        v, failed, _ = self.same(self.told({**T.FELL, "route": "OSM/w77"}))
        self.assertEqual(failed, ["regions: new clusters over 0.5 m"])
        self.assertRegex(self.names(v, failed[0])[0], r"OSM/w77 fallback .*\[new\]")

    def test_a_route_that_is_blind_now_and_fell_back_before(self):
        v, failed, _ = self.same(self.told({**T.FELL, "status": "blind"}))
        self.assertEqual(failed, ["regions: new clusters over 0.5 m"])
        self.assertIn("no measure", self.names(v, failed[0])[0])

    def test_solid_under_a_deck_is_told_by_place(self):
        f = lambda x: G.Fault("u", "street", "OSM/w1", ("under deck",), np.array([[x, 0, np.inf]]), (x, 0.0), frozenset({"OSM/w1"}), True)
        self.assertEqual([len(p) for p in G.matched([f(0)], [f(4)])], [1, 0, 0])
        self.assertEqual([len(p) for p in G.matched([f(0)], [f(40)])], [0, 1, 1])
        self.assertEqual(G.fresh(f(40), [f(0)]), np.inf)

    def test_the_worst_point_is_told(self):
        def change(r):
            p = T.line("OSM/w20", "street", 1150, 2020, 2, 0.6) + T.line("OSM/w20", "street", 1151, 2020, 2, 7.0)
            r["reports"]["regions"]["1_1"] = T.report("R1", r["reports"]["regions"]["1_1"]["problems"] + p, [T.FELL])
        self.assertIn("street, 7.00 m", self.names(self.same(change)[0], "regions: new clusters over 0.5 m")[0])

    def test_what_is_not_land_is_not_judged(self):
        def under(r):
            r["what"][R1][100:110, 100:110] = M.UNDER
            r["off"][R1][100:110, 100:110] = -8.0
        self.assertEqual(self.same(under)[1], [])

    def test_f2_without_one_tile_of_a_set(self):
        def no_census(r):
            r["reports"].pop("census")
        v = G.grid(self.run_(), self.run_(), self.run_(no_census))
        self.assertEqual([i["item"] for i in v.items if i["state"] == "open"][0].split(":")[0], "census")

    def test_acceptance_needs_a_name(self):
        with self.assertRaises(SystemExit):
            self.same(None, [{"key": "x", "why": "it is right", "by": ""}])


class MeasureRules(unittest.TestCase):
    def test_lidar_that_drops_a_metre_and_a_bit_is_steep(self):
        flat = T.mesh((T.ALL, 198.0, "land/1", "earth", 0))
        cliff = T.scan(lambda x, y: np.where(x < 1100, 200.0, 201.2))
        self.assertEqual(M.land(flat, {"lidar": cliff, "areas": []}, T.BOX)[0]["m2"], 62500 - 250)

    def test_a_low_roof_hides_the_land_too(self):
        m = T.mesh((T.ALL, 200.0, "land/1", "earth", 0), ((0, 0, 10, 250), 200.5, "road/9", "asphalt", 1))
        self.assertEqual(M.land(m, {"lidar": T.scan(), "areas": []}, T.BOX)[0]["under a floor m2"], 2500)

    def test_a_step_along_part_of_a_border(self):
        """Level for 70 m, then 3 m apart for 30: a fold."""
        f = T.Folds.faces(None, [0, 0, 0], high=200.0)
        p, z = f.seen[0][0].data, f.seen[0][1].copy()
        z[(p[:, 0] > 1050) & (p[:, 1] > 2070)] += 3.0
        f.seen[0] = (f.seen[0][0], z)
        self.assertEqual(len(M.folds(f, [T.BOX])), 1)

    def one(self, kept, **k):
        """`measures.one` on a kept solve, its records and rulers made up: what each was called with."""
        said = {}
        with tempfile.TemporaryDirectory() as f:
            f = Path(f)
            (f / "index.json").write_text("{}")
            (f / "1_1.pkl").write_bytes(pickle.dumps(kept))
            fold = [{"step": 3.0, "m": 8.0, "at": [0, 0]}]
            with mock.patch("terrain3.spikes.records.MAP", f), mock.patch.object(M, "records", lambda key, index, verdict=None: (said.update(verdict=verdict), ({}, T.BOX))[1]), \
                    mock.patch.object(M, "part", lambda r, *a: (said.update(part=True), r)[1]), mock.patch.object(M, "folds", lambda *a: fold), \
                    mock.patch.object(M, "land", lambda *a: ({"over 1 m": 0}, np.zeros(4, np.uint8), np.zeros(4))), mock.patch.object(M, "judge", lambda *a: {"status": "clean"}):
                M.one((str(f / "1_1.pkl"), str(f), None, str(f / "."), "THE VERDICT", {}))
            return said, json.loads((f / "1_1.json").read_text(encoding="utf-8"))

    def test_a_blocks_tile_is_parted_judged_with_the_verdict_and_its_folds_are_counted(self):
        r = types.SimpleNamespace(mesh=types.SimpleNamespace(t=[1]), faces=None)
        said, _ = self.one({"r": r, "extra": {"mesh sha": "s"}, "tiles": [[1, 1]]})
        self.assertEqual(said, {"verdict": "THE VERDICT", "part": True})
        said, rec = self.one({"r": r, "extra": {"mesh sha": "s"}})
        self.assertNotIn("part", said)
        self.assertEqual(rec["folds"]["pairs"], 1)

    def main(self, *more, names=("1_1",)):
        class Now:
            def __init__(self, *a): pass
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def submit(self, f, job): return types.SimpleNamespace(result=lambda: [("1_1", "ok", 0, 0)])
        import contextlib, io, sys
        with tempfile.TemporaryDirectory() as f:
            for n in names:
                (Path(f) / f"{n}.pkl").write_bytes(b"")
            with mock.patch.object(M, "ProcessPoolExecutor", Now), mock.patch.object(M, "as_completed", list), mock.patch.object(sys, "argv", ["measures", f, f"{f}/out", *more]), contextlib.redirect_stdout(io.StringIO()):
                M.main()

    def test_one_tile_in_two_solves_and_a_tile_in_none(self):
        self.main()
        with self.assertRaisesRegex(SystemExit, "two of the kept"):
            self.main(names=("1_1", "block-a"))
        with self.assertRaisesRegex(SystemExit, "not in"):
            self.main("--tiles", "1_1,7_7")


if __name__ == "__main__":
    unittest.main()
