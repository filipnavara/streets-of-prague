"""The stages `build.solve_window` is made of (evidence.py, plan.py, fill.py), called one by one,
the reach of the window (`past`), and `fill.shell` for a part of what was planned.

    .venv/bin/python -m unittest test_terrain3_stages
"""
import copy
import json
import re
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import shapely

import test_terrain3_build as T
from terrain3 import build as B
from terrain3.evidence import BEYOND, PAST, Work
from terrain3.solid import Surface
from terrain3_compare.area import digest

STAGES = ("evidence", "plan", "transport", "surfaces", "land", "afoot", "outlines")
WIDE = [[80, 5, 120, 95]]  # (in the 200 m long scene of `T.cambered_deck`: room on both sides)


def staged(data, output, upto="outlines", **k):
    """A `Work` with the stages run as far as `upto`."""
    w = Work(data, output, **k)
    for name in STAGES[:STAGES.index(upto) + 1]:
        getattr(B, name)(w)
    return w


def told(r):
    """All a Result tells that is counted or drawn for its output, as JSON; its times left out."""
    return json.dumps([digest(r), r.status, list(r.ledger.items()), r.conflicts, r.short, r.blind, r.assumed, r.underdeck, r.levels, r.crossings,
                       r.unwalked, r.flights, r.unheighted, [shapely.to_wkb(g, hex=True) for g in r.cells]], default=str)


def hall():
    """`crossing`, and a street that is blind: under a building, with no height at either end."""
    data = T.crossing()
    data["areas"].append(T.house(15, 35, 12, 30))
    data["ways"].append({"id": "OSM/hall", "tags": {"highway": "residential", "covered": "yes"}, "pts": np.array([[18.0, 20], [32, 20]])})
    return data


SCENES = {"crossing": (T.crossing, T.BOX), "overpass": (T.overpass, T.BOX), "avenue": (T.avenue, T.BOX), "overbridge": (T.overbridge, T.BOX), "plank": (T.plank, T.BOX),
          "yard": (T.yard, T.BOX), "hall": (hall, T.BOX), "cambered deck": (lambda: T.cambered_deck()[0], [[5, 5, 195, 95]])}


class Stages(unittest.TestCase):
    # What each stage sets, as its docstring says: on `w`, and on the Result so far.
    SETS = {"evidence": ("found blind lidar areas match cover over aloft roofs unseen by_deck hide", "ledger roofs touch absent blind roofed misread traced"),
            "plan": ("here group ties names faces dark bare owned wider shared", "faces assumed"),
            "transport": ("limits", "z fit strips found rows group crossings profiles"),
            "surfaces": ("ground decks covered beside own raised vague two paved outside", "surfaces platforms"),
            "land": ("regions land underneath decked slabs face_tree ground_tree region_tree", "beneath underdeck unheighted"),
            "afoot": ("flights", "walks unwalked flights"),
            "outlines": ("lines looks paving wells lanes standing", "piers dropped_piers levels")}

    def test_each_stage_sets_what_it_says_and_no_later_one_is_needed_for_it(self):
        w = Work(T.overpass(), T.BOX)
        have, had = set(vars(w)), set(vars(w.r))
        for name in STAGES:
            getattr(B, name)(w)
            on_w, on_r = (set(v.split()) for v in self.SETS[name])
            self.assertEqual(set(vars(w)) - have, on_w, name)
            # (`r.unwalked` is begun with the platforms and gone on with in `afoot`.)
            self.assertEqual((set(vars(w.r)) - had) - {"unwalked"}, on_r - {"unwalked"}, name)
            have, had = set(vars(w)), set(vars(w.r))

    def test_the_stages_one_by_one_are_solve_window(self):
        for name, (scene, box) in SCENES.items():
            with self.subTest(name):
                r = B.solve_window(scene(), box, T.quiet)
                w = staged(scene(), box)
                self.assertEqual(told(B.shell(w, w.out)), told(r))
                self.assertEqual(list(r.ms), ["evidence", "plan", "transport", "land", "surfaces"])

    def test_a_deck_with_a_line_along_the_windows_edge_is_cut_out_all_the_same(self):
        """Cut by the window, an outline may come with a line or a point where it only touches it. Shapely
        has no boundary for such a shape, and the deck's rim followed the plan's 2.5 m grid instead."""
        w = staged(T.cambered_deck()[0], WIDE)
        drawn = lambda: [round(l.length, 3) for l in w.lines if l is not None]
        whole, stray = drawn(), shapely.LineString([(100, 1), (100, 3)])
        with_it = lambda g: shapely.GeometryCollection([*shapely.get_parts(g), stray])
        self.assertTrue(w.decks and all(h.area > 10 for _, _, h in w.underneath))
        self.assertIsNone(with_it(w.decks[0][1]).boundary)
        w.decks = [(s, with_it(p)) for s, p in w.decks]
        w.underneath = [(s, solid, with_it(h)) for s, solid, h in w.underneath]
        B.outlines(w)
        self.assertEqual(drawn(), whole)

    def test_transport_only_stops_after_the_third(self):
        r = B.solve_window(T.crossing(), T.BOX, T.quiet, transport_only=True)
        self.assertEqual((hasattr(r, "surfaces"), r.status), (False, {}))
        self.assertEqual(r.z.tobytes(), B.solve_window(T.crossing(), T.BOX, T.quiet).z.tobytes())

    def test_what_the_code_and_the_docs_call_build_something_is_there(self):
        here = Path(B.__file__).parent
        names = {n for f in [*here.rglob("*.py"), *here.parent.joinpath("terrain3_compare").glob("*.py"), here.parent / "terrain3_reference.py"]
                 for n in re.findall(r"`build\.([A-Za-z_]+)`|\(build\.([A-Za-z_]+)\)", f.read_text(encoding="utf-8"))}
        names = {a or b for a, b in names} - {"py", "NAME"}
        self.assertIn("beneath", names)
        self.assertEqual([n for n in sorted(names) if not hasattr(B, n)], [])


class Past(unittest.TestCase):
    """How far past the output Faces and the land reach. (A change of the reach of the corridors
    alone cancels out of it: that made a run with a "wider window" one with today's.)"""

    def test_six_metres_is_what_it_was(self):
        self.assertEqual(PAST, 6.0)
        w = Work(T.crossing(), T.BOX)
        # (To the last bit: the corridors within 20 m, and 14 m less of that.)
        near = shapely.union_all([shapely.box(*b) for b in T.BOX]).buffer(20.0)
        self.assertEqual(shapely.to_wkb(w.near), shapely.to_wkb(near))
        self.assertEqual(shapely.to_wkb(w.window), shapely.to_wkb(near.buffer(-20.0 + 6)))
        for name, (scene, box) in SCENES.items():
            with self.subTest(name):
                self.assertEqual(told(B.solve_window(scene(), box, T.quiet, past=6)), told(B.solve_window(scene(), box, T.quiet)))

    def test_more_widens_the_window_faces_and_the_land(self):
        x0, _, x1, _ = WIDE[0]
        for past in (6.0, 20.0, 60.0):
            with self.subTest(past):
                r = B.solve_window(T.cambered_deck()[0], WIDE, T.quiet, past=past)
                w = Work(T.cambered_deck()[0], WIDE, past=past)
                reach = lambda b: (x0 - b[0], b[2] - x1)
                np.testing.assert_allclose(reach(w.window.bounds), past, atol=1e-6)
                np.testing.assert_allclose(reach(w.near.bounds), past + BEYOND, atol=1e-6)
                np.testing.assert_allclose(reach(shapely.union_all(r.faces.shapes).bounds), past, atol=0.02)
                np.testing.assert_allclose(reach(shapely.union_all(r.regions).bounds), past, atol=0.02)
                # (What is drawn is the output, whatever was looked at.)
                np.testing.assert_allclose(reach(shapely.union_all(r.cells).bounds), 0, atol=1e-6)

    def test_every_corridor_in_a_wider_window_counts(self):
        """A street 40 m past the output, so in the window at 60 m, has its surface there."""
        data = T.cambered_deck()[0]
        data["ways"].append({"id": "OSM/far", "tags": {"highway": "residential"}, "pts": np.array([[160.0, 0], [160, 30]])})
        def here(past):
            w = staged(copy.deepcopy(data), WIDE, "plan", past=past)
            mine = {w.group[i] for i in w.here if "OSM/far" in w.found[i].sources}
            return any(g in mine and p.area > 50 for g, p in w.owned["ground"])
        self.assertEqual((here(6.0), here(60.0)), (False, True))


class Shell(unittest.TestCase):
    """`shell(w, out)` for a part of the output: as if it were the only one."""
    S, N = shapely.box(10, 10, 90, 40), shapely.box(10, 40, 90, 90)

    def test_a_part_does_not_depend_on_what_was_shelled_before(self):
        for name, (scene, box) in SCENES.items():
            with self.subTest(name):
                x0, y0, x1, y1 = box[0]
                parts = [shapely.box(x0, y0, x1, 40), shapely.box(x0, 40, x1, y1)]
                alone = [told(B.shell(staged(scene(), box), p)) for p in parts]
                w = staged(scene(), box)
                whole = told(B.shell(w, w.out))
                self.assertEqual([told(B.shell(w, p)) for p in parts], alone)
                self.assertEqual([told(B.shell(w, p)) for p in parts[::-1]], alone[::-1])
                self.assertEqual(told(B.shell(w, w.out)), whole)

    def test_the_results_are_apart(self):
        w = staged(T.overpass(), T.BOX)
        before = (dict(w.r.ledger), set(vars(w.r)))
        a = B.shell(w, self.S)
        was = told(a)
        b = B.shell(w, self.N)
        self.assertEqual(told(a), was)
        self.assertEqual((w.r.ledger, set(vars(w.r))), before)
        self.assertEqual(w.land.known, {})
        self.assertIsNot(a.land.known, b.land.known)
        for r, part in ((a, self.S), (b, self.N)):
            self.assertAlmostEqual(shapely.union_all(r.cells).symmetric_difference(part).area, 0, delta=0.01)

    def test_what_is_counted_is_counted_in_the_part(self):
        """Statuses, blind routes, made-up widths and the metres of decks, each in its own part."""
        w = staged(hall(), T.BOX)
        whole, south, north = (B.shell(w, p) for p in (w.out, self.S, self.N))
        inside = lambda r: r.status["OSM/hall"]["inside"]
        self.assertEqual(whole.status["OSM/hall"]["status"], "blind")
        self.assertEqual((inside(whole), inside(south), inside(north)), (14.0, 14.0, 0.0))
        self.assertEqual([[b[3] for b in r.blind] for r in (whole, south, north)], [[14.0], [14.0], [0.0]])
        w = staged(T.plank(), T.BOX)
        parts = (shapely.box(10, 10, 50, 90), shapely.box(50, 10, 90, 90))
        whole, west, east = (B.shell(w, p) for p in (w.out, *parts))
        metres = lambda r: sum(u["bridge m"] + u["embankment m"] for u in r.underdeck)
        self.assertGreater(min(metres(west), metres(east)), 5)
        self.assertAlmostEqual(metres(west) + metres(east), metres(whole), delta=1.0)
        made = lambda r: sum(a["metres"] for a in r.assumed)
        self.assertGreater(made(whole), 0)
        self.assertAlmostEqual(made(west) + made(east), made(whole), delta=0.3)
        for r in (whole, west, east):
            self.assertTrue(all(a["metres"] > 0 for a in r.assumed))

    def test_too_little_room_in_one_part_is_no_fault_of_the_other(self):
        """The track passes under the formation in the north part only. With more room asked for than there
        is, its route falls back there, and in the south part, shelled after it, it does not."""
        w = staged(T.crossing(), T.BOX)
        high = Surface.high
        with mock.patch.object(Surface, "high", lambda self, xy: high(self, xy) + 6.0):
            north, south = B.shell(w, self.N), B.shell(w, self.S)
            again = B.shell(w, self.N)
        self.assertTrue(north.conflicts)
        self.assertEqual(north.status["DI/low"]["status"], "fallback")
        self.assertIn("no room under", north.status["DI/low"]["why"])
        self.assertTrue(any(v.startswith("FALLBACK") for v in north.ledger.values()))
        self.assertEqual((south.conflicts, south.status), ([], {}))
        self.assertFalse(any(v.startswith("FALLBACK") for v in south.ledger.values()))
        self.assertEqual(told(again), told(north))

    def test_only_what_was_planned_can_be_shelled(self):
        w = staged(T.crossing(), T.BOX)
        with self.assertRaises(ValueError):
            B.shell(w, shapely.box(10, 10, 100, 90))


if __name__ == "__main__":
    unittest.main()
