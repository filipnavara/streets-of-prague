"""The checker where survey and LiDAR disagree on an open street (terrain3/by_photo.py): by the survey, by either of them, or by the photo mesh."""
import ast
import os
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from terrain3 import by_photo as P
from terrain3.expect import judge
from terrain3.oracle import Mesh
from test_terrain3_build import BOX, avenue, overpass, quiet, solve_window

HERE = Path(__file__).resolve().parent
SURVEY, LIDAR = 200.6, 200.0


def street(z, box=(0, 40, 100, 60)):
    """A flat floor at z."""
    x0, y0, x1, y1 = box
    return Mesh(np.array([[[x0, y0, z], [x1, y0, z], [x1, y1, z]], [[x0, y0, z], [x1, y1, z], [x0, y1, z]]], float), ["road/s"] * 2)


def above(f):
    """In place of the mesh: the height f(x, y) at every cell."""
    def seen(box, crs):
        x = np.arange(box[0] + P.CELL / 2, box[2], P.CELL)
        y = np.arange(box[1] + P.CELL / 2, box[3], P.CELL)
        return np.asarray(f(*np.meshgrid(x, y)), float)
    return seen


flat = lambda z: above(lambda x, y: np.full_like(x, z))


def by(setting):
    """With the switch at a setting (None: not set)."""
    env = {k: v for k, v in os.environ.items() if k != P.SWITCH} | ({} if setting is None else {P.SWITCH: setting})
    return mock.patch.dict(os.environ, env, clear=True)


class ByMesh(unittest.TestCase):
    """What is said below of the mesh is said with the switch at "photo"."""

    def setUp(self):
        p = by("photo")
        p.start()
        self.addCleanup(p.stop)


def told(floor, seen, data=None, crs="EPSG:3857"):
    """({x: what is told of the street there}, its notes) with a flat floor, by the mesh `seen`."""
    data = data or avenue(SURVEY, SURVEY, LIDAR)
    data["manifest"] = {"crs": crs}
    m = street(floor)
    with mock.patch.object(P, "seen", seen):
        r = judge(data, BOX, m, m)
    return {round(float(p.at[0]), 1): p.detail for p in r["problems"] if p.route == "OSM/s" and p.check == "evidence"}, r["routes"]["OSM/s"]


class Judge(ByMesh):
    def test_a_street_the_mesh_has_at_lidars_height_is_measured_against_lidar(self):
        bad, notes = told(LIDAR, flat(LIDAR + 0.04))
        self.assertEqual(bad, {})
        self.assertGreater(notes[P.LIDAR], 70)
        self.assertEqual((notes[P.SURVEY], notes[P.OPEN]), (0.0, 0.0))

    def test_and_one_built_at_the_surveys_height_there_is_told(self):
        bad, _ = told(SURVEY, flat(LIDAR))
        self.assertGreater(len(bad), 140)
        self.assertEqual(set(bad.values()), {"+0.60" + P.SAID})

    def test_a_street_the_mesh_has_at_the_surveys_height_is_measured_against_the_survey(self):
        bad, notes = told(LIDAR, flat(SURVEY - 0.04))
        self.assertGreater(len(bad), 140)
        self.assertEqual(set(bad.values()), {"-0.60 m from the surveyed height"})
        self.assertGreater(notes[P.SURVEY], 70)
        self.assertEqual(told(SURVEY, flat(SURVEY))[0], {})

    def test_with_no_mesh_there_all_stays_and_is_told_as_undecided(self):
        for seen, crs in ((flat(-np.inf), "EPSG:3857"), (flat(LIDAR), None)):
            bad, notes = told(LIDAR, seen, crs=crs)
            self.assertEqual(set(bad.values()), {"-0.60 m from the surveyed height"})
            self.assertGreater(notes[P.OPEN], 70)
            self.assertEqual((notes[P.SURVEY], notes[P.LIDAR]), (0.0, 0.0))
            self.assertEqual(told(SURVEY, seen, crs=crs)[0], {})

    def test_a_height_near_neither_or_between_them_decides_nothing(self):
        for z in (LIDAR + 1.6, LIDAR - 0.5, LIDAR - 0.2, SURVEY + 0.2, (LIDAR + SURVEY) / 2):
            self.assertGreater(told(LIDAR, flat(z))[1][P.OPEN], 70, z)

    def test_only_a_point_of_open_ground_with_one_height_is_asked_about(self):
        """Not one under cover or by LiDAR alone (`how` 0), nor one whose height is only known within a span (`slack`)."""
        import shapely
        def z(p):
            return SURVEY, 0.5 if 20 <= p[0] < 40 else 0.0
        z.how = lambda p: 0 if 60 <= p[0] < 80 else 1
        line = shapely.LineString([(0, 50), (100, 50)])
        lidar = {"x0": 0.0, "y0": 0.0, "z": np.full((101, 101), LIDAR)}
        along = lambda g: np.array([g.interpolate(d).coords[0] for d in np.arange(0.25, 100, 0.5)])
        (n, p, want, low), = P.contested({"lidar": lidar}, [("s", "road", line, z, 0)], along)
        self.assertEqual(len(p), 120)
        self.assertFalse((((p[:, 0] >= 20) & (p[:, 0] < 40)) | ((p[:, 0] >= 60) & (p[:, 0] < 80))).any())

    def test_a_planted_fault_is_told_whichever_the_mesh_has(self):
        for right in (LIDAR, SURVEY):
            for off in (0.6, 0.9, 1.6, -0.6, -0.9, -1.6):
                bad, _ = told(right + off, flat(right))
                self.assertGreater(len(bad), 140, (right, off))

    def test_the_mesh_is_not_asked_where_the_two_agree(self):
        never = mock.Mock(side_effect=AssertionError("asked"))
        data = avenue(LIDAR + 0.3, LIDAR + 0.3, LIDAR)
        self.assertNotIn(P.LIDAR, told(LIDAR, never, data)[1])

    def test_nor_under_a_bridge(self):
        never = mock.Mock(side_effect=AssertionError("asked"))
        data = overpass()
        data["manifest"] = {"crs": "EPSG:3857"}
        data["lidar"]["z"] = data["lidar"]["z"] + 3.0
        from terrain3.expect import evidence, points
        import shapely
        for n, p, _, _ in P.contested(data, routes := evidence(data, shapely.box(*BOX[0])), points):
            if routes[n][0].startswith("OSM/under"):
                deck = shapely.union_all([shapely.Polygon(a["rings"][0]) for a in data["areas"] if a["level"] > 0])
                self.assertGreater(shapely.distance(deck, shapely.points(p)).min(), 1.5)

    def test_a_walk_beside_the_street_keeps_its_evidence(self):
        ways = [("s", {"highway": "residential"}, [(0, 50), (100, 50)]), ("f", {"highway": "footway"}, [(0, 45), (100, 45)])]
        data = avenue(SURVEY, SURVEY, LIDAR, ways=ways)
        data["manifest"] = {"crs": "EPSG:3857"}
        with mock.patch.object(P, "seen", flat(LIDAR)):
            r = judge(data, BOX, street(LIDAR - 0.2), street(LIDAR - 0.2))
        self.assertNotIn(P.LIDAR, r["routes"]["OSM/f"])
        self.assertIn("-0.80 m from the surveyed height", {p.detail for p in r["problems"] if p.route == "OSM/f"})

    def test_the_report_carries_the_metres(self):
        from terrain3_compare.area import JUDGED
        self.assertLessEqual({P.LIDAR, P.SURVEY, P.OPEN, P.AT_SURVEY, P.AT_LIDAR, P.AT_NEITHER}, set(JUDGED))


def profile(z, y0=40, y1=60):
    """A floor of the height z(x) all along the street, in pieces of a quarter of a metre."""
    x = np.arange(0, 100.01, 0.25)
    h = np.array([z(v) for v in x], float)
    t = [[[a, y0, p], [b, y0, q], [b, y1, q]] for a, b, p, q in zip(x[:-1], x[1:], h[:-1], h[1:])]
    t += [[[a, y0, p], [b, y1, q], [a, y1, p]] for a, b, p, q in zip(x[:-1], x[1:], h[:-1], h[1:])]
    return Mesh(np.array(t, float), ["road/s"] * len(t))


def ridden(z, setting="either", data=None, check="evidence"):
    """({x: what is told of the street there}, its notes, the report's list, all problems) with a floor of the height z(x)."""
    data = data or avenue(SURVEY, SURVEY, LIDAR)
    m = profile(z if callable(z) else lambda x: z)
    with by(setting), mock.patch.object(P, "seen", side_effect=AssertionError("the mesh was asked")):
        r = judge(data, BOX, m, m)
    return {round(float(p.at[0]), 1): p.detail for p in r["problems"] if p.route == "OSM/s" and p.check == check}, r["routes"]["OSM/s"], r["disputed"], r["problems"]


class Either(unittest.TestCase):
    """The survey has the street at 200.6 and LiDAR at 200.0: it may be 0.35 m from one of them."""

    def test_a_street_at_either_height_passes_and_the_metres_are_told_apart(self):
        bad, notes, told_, _ = ridden(LIDAR)
        self.assertEqual(bad, {})
        self.assertGreater(notes[P.AT_LIDAR], 70)
        self.assertEqual((notes[P.AT_SURVEY], notes[P.AT_NEITHER]), (0.0, 0.0))
        self.assertEqual((told_["by"], told_["m"][P.AT_LIDAR], list(told_["ways"])), ("either", notes[P.AT_LIDAR], ["OSM/s"]))
        bad, notes, *_ = ridden(SURVEY)
        self.assertEqual(bad, {})
        self.assertGreater(notes[P.AT_SURVEY], 70)
        self.assertEqual((notes[P.AT_LIDAR], notes[P.AT_NEITHER]), (0.0, 0.0))

    def test_by_the_survey_all_is_as_it_was_and_the_same_metres_are_told(self):
        bad, notes, told_, _ = ridden(LIDAR, "survey")
        self.assertGreater(len(bad), 140)
        self.assertEqual(set(bad.values()), {"-0.60 m from the surveyed height"})
        self.assertEqual((told_["by"], notes[P.AT_LIDAR]), ("survey", ridden(LIDAR)[1][P.AT_LIDAR]))

    def test_one_between_the_two_and_near_neither_is_told(self):
        data = avenue(LIDAR + 1.0, LIDAR + 1.0, LIDAR)
        bad, notes, *_ = ridden(LIDAR + 0.5, data=data)
        self.assertGreater(len(bad), 140)
        self.assertEqual(set(bad.values()), {"-0.50 m from the surveyed height, +0.50 m from LiDAR's"})
        self.assertGreater(notes[P.AT_NEITHER], 70)
        self.assertEqual((notes[P.AT_SURVEY], notes[P.AT_LIDAR]), (0.0, 0.0))

    def test_the_limit_is_the_streets_own_for_both(self):
        for z, wrong in ((LIDAR - 0.34, False), (LIDAR - 0.36, True), (SURVEY + 0.34, False), (SURVEY + 0.36, True)):
            self.assertEqual(bool(ridden(z)[0]), wrong, z)

    def test_a_planted_fault_off_both_is_told(self):
        for z in (LIDAR - 0.6, LIDAR - 0.9, LIDAR - 1.6, SURVEY + 0.6, SURVEY + 0.9, SURVEY + 1.6):
            self.assertGreater(len(ridden(z)[0]), 140, z)

    def test_a_street_that_steps_from_one_to_the_other_is_told_where_it_does(self):
        """By 0.5 m within 1 m: no two points of it half a metre apart are over JUMP apart, and every one is near one of the two."""
        step = lambda x: np.interp(x, [50, 51], [200.55, 200.05])
        bad, notes, told_, _ = ridden(step)
        self.assertEqual(ridden(step, check="step")[0], {})
        self.assertTrue(bad)
        self.assertTrue(all(49.9 < x < 54 and t.endswith("from LiDAR's, which it steps to") for x, t in bad.items()), bad)
        change, = told_["ways"]["OSM/s"]["changes"]
        self.assertTrue(change["steep"] and abs(change["at"][0] - 51) < 1.1, change)
        self.assertEqual(told_["changes of source"], 1)
        # (From LiDAR's to the survey's height as well.)
        self.assertTrue(ridden(lambda x: step(100 - x))[0])

    def test_one_that_goes_over_gently_passes_and_is_listed(self):
        bad, _, told_, _ = ridden(lambda x: np.interp(x, [40, 60], [SURVEY, LIDAR]))
        self.assertEqual(bad, {})
        change, = told_["ways"]["OSM/s"]["changes"]
        self.assertFalse(change["steep"])
        self.assertGreater(change["over"], 2)

    def test_a_step_that_a_source_has_too_is_that_sources(self):
        """The ground falls by 0.7 m in 1.75 m, steeper than a street does, and the street with it, all at LiDAR's height."""
        z = lambda x: np.interp(x, [50, 51.75], [200.7, 200.0])
        data = avenue(SURVEY + 0.9, SURVEY + 0.9, LIDAR)
        y, x = np.mgrid[0:101, 0:101].astype(float)
        data["lidar"]["z"] = np.vectorize(z)(x)
        self.assertEqual(ridden(z, data=data)[0], {})

    def test_a_rise_that_the_survey_has_too_is_no_step(self):
        """A floor near flat LiDAR that rises by 0.6 m in 1.5 m just as the survey does; and one where the survey is level."""
        import types
        xy = np.column_stack([np.arange(0, 6, 0.5), np.zeros(12)])
        up = lambda x: np.interp(x, [2, 3.5], [0, 0.6])
        for survey, steps in ((lambda q: (201 + up(q[0]), 0.0), False), (lambda q: (201.0, 0.0), True)):
            z = types.SimpleNamespace(survey=survey, lidar=lambda q: np.full(len(q), 200.0), how=lambda q: 1)
            self.assertEqual(P.stepped(z, xy, 199.7 + up(xy[:, 0]), np.ones(12, bool)).any(), steps)

    def test_lidar_under_a_bridge_does_not_excuse_a_step_beside_it(self):
        """The street is at LiDAR's height up to a bridge and falls by 0.5 m within 1 m at its edge. LiDAR has just that
        under the bridge, where it is not read; the survey is level."""
        over = [(40, 30), (60, 30), (60, 70), (40, 70)]
        data = avenue(SURVEY, SURVEY, LIDAR, areas=[("road", 0, [(0, 44), (100, 44), (100, 56), (0, 56)]), ("bridge", 1, over), ("road", 1, over)])
        data["lidar"]["z"][:, 39:62] = LIDAR - 0.5
        bad, *_ = ridden(lambda x: np.interp(x, [37.75, 38.75], [LIDAR, LIDAR - 0.5]), data=data)
        self.assertTrue(any(35 < x < 38.6 and t.endswith("from LiDAR's, which it steps to") for x, t in bad.items()), bad)

    def test_every_other_fault_is_as_by_the_survey(self):
        """A step of 0.6 m from one height to the other in no length at all: the step is told, whatever the setting."""
        step = lambda x: SURVEY if x < 50.1 else LIDAR
        rest = lambda s: [str(p) for p in ridden(step, s)[3] if p.check != "evidence"]
        self.assertTrue(any(t.startswith("step: ") for t in rest("either")))
        self.assertEqual(rest("either"), rest("survey"))

    def test_lidar_is_not_believed_where_it_is_not_steady(self):
        data = avenue(SURVEY, SURVEY, LIDAR)
        data["lidar"]["z"][:, 51::3] += 1.9
        data["lidar"]["z"][:, 50] = LIDAR
        bad, notes, *_ = ridden(LIDAR, data=data)
        self.assertTrue(any(x > 52 for x in bad))
        self.assertTrue(all(t.endswith(", where LiDAR is not steady") for x, t in bad.items() if 55 < x), bad)
        self.assertFalse(any(x < 48 for x in bad))
        self.assertGreater(notes[P.AT_NEITHER], 5)

    def test_no_floor_at_all_is_told_and_is_at_neither(self):
        data = avenue(SURVEY, SURVEY, LIDAR)
        m = profile(lambda x: LIDAR)
        m = Mesh(m.t[(m.t[:, :, 0].max(1) <= 40) | (m.t[:, :, 0].min(1) >= 60)], ["road/s"] * int(((m.t[:, :, 0].max(1) <= 40) | (m.t[:, :, 0].min(1) >= 60)).sum()))
        with by("either"):
            r = judge(data, BOX, m, m)
        self.assertGreater(sum(p.check == "support" and p.detail == "no floor at all" for p in r["problems"]), 30)
        self.assertGreater(r["routes"]["OSM/s"][P.AT_NEITHER], 17)

    def test_where_the_two_agree_or_nothing_is_surveyed_nothing_changes(self):
        for data in (avenue(LIDAR + 0.3, LIDAR + 0.3, LIDAR), avenue(None, None, LIDAR)):
            bad, notes, told_, _ = ridden(LIDAR - 0.5, data=data)
            self.assertGreater(len(bad), 140)
            self.assertEqual(told_["ways"], {})
            self.assertNotIn(P.AT_LIDAR, notes)

    def test_a_walk_keeps_its_evidence(self):
        ways = [("s", {"highway": "residential"}, [(0, 50), (100, 50)]), ("f", {"highway": "footway"}, [(0, 45), (100, 45)])]
        *_, told_, problems = ridden(LIDAR - 0.2, data=avenue(SURVEY, SURVEY, LIDAR, ways=ways))
        self.assertEqual(list(told_["ways"]), ["OSM/s"])
        self.assertIn("-0.80 m from the surveyed height", {p.detail for p in problems if p.route == "OSM/f"})

    def test_a_street_under_a_bridge_is_not_asked_about(self):
        """The street is surveyed 2 m over LiDAR all along: in dispute, but not under the bridge, where LiDAR is not read."""
        import shapely
        from terrain3.expect import evidence, points
        over = [(40, 30), (60, 30), (60, 70), (40, 70)]
        data = avenue(LIDAR + 2, LIDAR + 2, LIDAR, areas=[("road", 0, [(0, 44), (100, 44), (100, 56), (0, 56)]), ("bridge", 1, over), ("road", 1, over)])
        with by("either"):
            routes, _ = P.settle(data, evidence(data, shapely.box(*BOX[0])), points)
        x = np.array([q[0] for q in next(z for rid, _, _, z, _ in routes if rid == "OSM/s").disputed])
        self.assertGreater(((x < 38) | (x > 62)).sum(), 90)
        self.assertFalse(((x > 38.6) & (x < 61.4)).any())


class Switch(unittest.TestCase):
    def test_either_is_what_is_done_when_nothing_is_said(self):
        with by(None):
            self.assertEqual(P.setting(), "either")
            self.assertEqual(ridden(LIDAR, None)[0], {})

    def test_a_name_that_is_no_setting_stops_the_run(self):
        with by("lidar"), self.assertRaises(ValueError):
            P.setting()

    def test_the_mesh_is_read_with_photo_only(self):
        m = street(LIDAR)
        data = avenue(SURVEY, SURVEY, LIDAR)
        data["manifest"] = {"crs": "EPSG:3857"}
        for s, asked in (("survey", False), ("either", False), ("photo", True)):
            with by(s), mock.patch.object(P, "seen", side_effect=flat(LIDAR)) as seen:
                judge(data, BOX, m, m)
            self.assertEqual(seen.called, asked, s)

    def test_the_report_says_the_setting_and_the_ways(self):
        import types
        from terrain3_compare import area
        data, m = avenue(SURVEY, SURVEY, LIDAR), profile(lambda x: LIDAR)
        for s in ("survey", "either"):
            with by(s):
                rep = area.report(data, BOX, types.SimpleNamespace(mesh=m), judge(data, BOX, m, m), [])
                self.assertEqual(rep["checker"], area.checker())
            self.assertTrue(rep["checker"].endswith("-" + s))
            self.assertEqual((rep["disputed"]["by"], list(rep["disputed"]["ways"])), (s, ["OSM/s"]))
            self.assertGreater(rep["judged"]["OSM/s"][P.AT_LIDAR], 70)
            self.assertGreater(area.judged_m([rep])["judged m"]["road"][P.AT_LIDAR], 70)


class Ground(unittest.TestCase):
    """Where the mesh has the ground, and where something stands on it."""

    def at(self, f, *p):
        with mock.patch.object(P, "seen", above(f)):
            return P.heights(np.array(p, float), "crs")

    def test_a_vehicle_is_never_the_ground(self):
        # A car, a van and a bus along the street, the bus's roof just at LiDAR's height, and one across it.
        for long, wide, high in ((4.5, 1.8, 1.45), (6.0, 2.1, 2.6), (12.0, 2.55, 3.0), (18.0, 2.55, 0.6)):
            for turn in (False, True):
                f = lambda x, y: 200 + high * ((np.abs((y if turn else x) - 50) <= long / 2) & (np.abs((x if turn else y) - 50) <= wide / 2))
                z = self.at(f, *[(50 + dx, 50 + dy) for dx in np.arange(-10, 10.1, 0.5) for dy in np.arange(-3, 3.1, 0.5)])
                self.assertLess(np.nanmax(np.r_[z, 0]), 200.1, (long, wide, high, turn))
                self.assertTrue(np.isnan(self.at(f, (50, 50))[0]))

    def test_a_crown_is_not(self):
        rough = lambda x, y: 200.6 + 0.5 * np.sin(5 * x) * np.cos(4 * y)
        self.assertTrue(np.isnan(self.at(rough, (50, 50), (53, 47))).all())

    def test_a_kerb_a_slope_and_a_car_at_the_side_leave_it(self):
        slope = lambda x, y: 200 + 0.1 * x + 0.03 * y
        kerbed = lambda x, y: slope(x, y) + 0.1 * (y > 52)
        parked = lambda x, y: slope(x, y) + 1.4 * ((np.abs(y - 52.4) < 0.9) & (np.abs(x - 50) < 2.2))
        for f in (slope, kerbed, parked):
            self.assertAlmostEqual(self.at(f, (50, 50))[0], slope(50, 50), delta=0.03)

    def test_a_steep_face_and_a_hole_are_not_ground(self):
        self.assertTrue(np.isnan(self.at(lambda x, y: 200 + 0.5 * x, (50, 50))[0]))
        self.assertTrue(np.isnan(self.at(lambda x, y: np.where(np.abs(x - 50) < 1.2, -np.inf, 200.0), (50, 50))[0]))

    def test_a_point_gets_the_same_height_whatever_else_is_asked(self):
        f = lambda x, y: 200 + 0.05 * x + 0.02 * np.sin(7 * x + 3 * y)
        alone = self.at(f, (63.9, 50.2))
        self.assertEqual(alone[0], self.at(f, (3.0, 41.0), (63.9, 50.2), (64.1, 50.2))[1])


class Apart(unittest.TestCase):
    """The mesh is the checker's: the solver never reads it."""

    def test_no_file_of_the_solver_imports_it(self):
        """By every import statement, at the top of a file or in a function."""
        def imported(f):
            out = set()
            for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
                if isinstance(n, ast.Import):
                    out |= {p for a in n.names for p in a.name.split(".")}
                elif isinstance(n, ast.ImportFrom):
                    out |= {*(n.module or "").split("."), *(a.name for a in n.names)}
            return out
        checkers = {"by_photo.py", "expect.py", "verify.py"}
        solver = {f.name: imported(f) for f in (HERE / "terrain3").glob("*.py") if f.name not in checkers}
        self.assertIn("corridors.py", solver)
        for name, of in solver.items():
            self.assertFalse(of & {"by_photo", "expect", "photo", "photomesh", "terrain3_compare"}, name)
        # (The same reading finds it where it is.)
        self.assertIn("by_photo", imported(HERE / "terrain3" / "expect.py"))
        self.assertIn("photo", imported(HERE / "terrain3" / "by_photo.py"))

    def test_a_solve_asks_nothing_of_it(self):
        import photomesh
        from terrain3_compare.area import digest
        never = mock.Mock(side_effect=AssertionError("the solver read the mesh"))
        data = avenue(SURVEY, SURVEY, LIDAR)
        data["manifest"] = {"crs": "EPSG:3857"}
        first = digest(solve_window(data, BOX, quiet))
        with mock.patch.object(P, "seen", never), mock.patch.object(photomesh, "fetch", never), mock.patch.object(photomesh, "nodes_over", never):
            self.assertEqual(digest(solve_window(data, BOX, quiet)), first)


if __name__ == "__main__":
    unittest.main()
