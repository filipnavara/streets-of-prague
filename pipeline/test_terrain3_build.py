"""The transport-first builder, on a made-up crossing (no data needed) and on the real sites
(skipped without the records: python -m terrain3.sources).

    .venv/bin/python test_terrain3_build.py
"""
import copy
import gzip
import json
import struct
import tempfile
import unittest
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np
import shapely

from terrain3.build import restrict, solve_window
from terrain3.corridors import Unresolved, Lidar, misread
from terrain3.expect import judge
from terrain3.fit import Infeasible
from terrain3.oracle import Mesh
from terrain3.payload import steps, write
from terrain3.sources import OUT, SITES, load

ALLOWED = {"numpy", "scipy", "shapely", "pyproj", "shutil", "sqlite3", "argparse", "base64", "collections", "concurrent", "dataclasses", "functools", "gzip", "hashlib", "heapq", "io", "json", "math", "os", "pathlib", "pickle", "re", "struct", "subprocess", "sys", "time", "zipfile", "itertools", "tempfile", "xml", "fiona", "pyogrio", "PIL", "csv", "random"}
BOX = [[10, 10, 90, 90]]
quiet = lambda *a: None


def line(x0, y0, x1, y1, z0, z1=None, step=10.0):
    n = int(np.hypot(x1 - x0, y1 - y0) / step) + 1
    return np.column_stack([np.linspace(x0, x1, n), np.linspace(y0, y1, n), np.linspace(z0, z0 if z1 is None else z1, n)])


def crossing(upper=209.0, lower=200.0, cap=False):
    """A track in a cutting, north-south, under a formation 12 m wide that goes across it.
    `cap`: the LiDAR ground closes the cutting, as it does over a portal it can't see."""
    ring = lambda x0, y0, x1, y1: [np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]], float)]
    y, x = np.mgrid[0:101, 0:101].astype(float)
    z = np.full_like(x, upper - 0.2)
    if not cap:
        z[np.abs(x - 50) < 4] = lower - 0.2
        z[np.abs(y - 50) < 6] = upper - 0.2
    rails = [{"id": "DI/low", "mode": "rail", "pts": line(50, 0, 50, 100, lower)}, {"id": "DI/up", "mode": "rail", "pts": line(0, 50, 100, 50, upper)}]
    areas = [{"kind": "rail", "level": 0, "rings": ring(46, 0, 54, 44)}, {"kind": "rail", "level": 0, "rings": ring(46, 56, 54, 100)}, {"kind": "rail", "level": 0, "rings": ring(0, 44, 100, 56)}]
    ways = [{"id": "way/low", "tags": {"railway": "rail"}, "pts": np.array([[50.0, 0], [50, 44]])},
            {"id": "way/bore", "tags": {"railway": "rail", "tunnel": "yes", "layer": "-1"}, "pts": np.array([[50.0, 44], [50, 56]])},
            {"id": "way/low2", "tags": {"railway": "rail"}, "pts": np.array([[50.0, 56], [50, 100]])},
            {"id": "way/up", "tags": {"railway": "rail"}, "pts": np.array([[0.0, 50], [100, 50]])}]
    return {"rails": rails, "lines": [], "areas": areas, "ways": ways, "lidar": {"x0": 0, "y0": 0, "z": z}, "manifest": {}}


def overpass():
    """A street over another, down onto its abutment at x = 72. As the survey has it, the
    street below and the one on the abutment are one polygon (they meet round the corner)."""
    ring = lambda *p: [np.array([*p, p[0]], float)]
    y, x = np.mgrid[0:101, 0:101].astype(float)
    edge = lambda level, *p: {"sort": "1", "id": f"edge/{p}", "kind": "transport edge", "level": level, "pts": line(*p, step=2.0)}
    lines = [edge(1, 0, 44, 72, 44, 209), edge(1, 0, 56, 72, 56, 209), edge(0, 72, 44, 100, 44, 209), edge(0, 72, 56, 100, 56, 209),
             edge(0, 10, 0, 10, 100, 200), edge(0, 60, 0, 60, 100, 200)]
    areas = [{"kind": k, "level": 1, "rings": ring((0, 44), (72, 44), (72, 56), (0, 56))} for k in ("road", "bridge")]
    areas.append({"kind": "road", "level": 0, "rings": ring((10, 0), (60, 0), (60, 90), (72, 90), (72, 44), (100, 44), (100, 56), (80, 56), (80, 100), (10, 100))})
    ways = [{"id": "OSM/under", "tags": {"highway": "secondary"}, "pts": np.array([[35.0, 0], [35, 100]])},
            {"id": "OSM/deck", "tags": {"highway": "secondary", "bridge": "yes", "layer": "1"}, "pts": np.array([[0.0, 50], [72, 50]])},
            {"id": "OSM/abutment", "tags": {"highway": "secondary"}, "pts": np.array([[72.0, 50], [100, 50]])}]
    return {"rails": [], "lines": lines, "areas": areas, "ways": ways, "lidar": {"x0": 0, "y0": 0, "z": np.where(x < 72, 200.0, 209.0)}, "manifest": {}}


def judged(data, r, box, hurt=None):
    t, owner = np.array(r.mesh.t), list(r.mesh.owner)
    if hurt:
        t, owner = hurt(t, owner)
    m = Mesh(t, owner)
    return judge(data, box, m, m)


def running(r, rid, s):
    p = next(p for p in r.profiles if rid in p.c.sources)
    return p.running(np.asarray(s, float))


class MadeUp(unittest.TestCase):
    def faults(self, data, **k):
        r = solve_window(data, BOX, quiet)
        return r, {p.check for p in judged(data, r, BOX, **k)["problems"]}

    def test_a_crossing_is_clear(self):
        r, faults = self.faults(crossing())
        self.assertEqual(faults, set())
        self.assertAlmostEqual(float(running(r, "DI/low", 50)), 200, 2)

    def test_ground_that_closes_an_opening_cannot_close_it(self):
        """What sealed the portal by Výstavní: ground laid over an opening it can't see."""
        r, faults = self.faults(crossing(cap=True))
        self.assertEqual(faults, set())
        self.assertAlmostEqual(float(running(r, "DI/low", 50)), 200, 2)

    def test_a_bridge_comes_down_onto_the_whole_street(self):
        """Both parts of one street polygon: that under the deck must not outvote that at its end."""
        r, faults = self.faults(overpass())
        self.assertEqual(faults, set())
        m = Mesh(r.mesh.t, r.mesh.owner)
        for x in (72.2, 73, 80, 88):
            for y in (45, 50, 55):
                self.assertLess(min(abs(h - 209) for h, _ in m.heights(x, y)), 0.1, (x, y))

    def test_a_deck_that_stops_short_of_its_approach_has_no_slot(self):
        """The two outlines of the survey seldom quite meet: here they are 0.4 to 0.8 m apart."""
        data = overpass()
        for a in data["areas"]:
            if a["level"] == 1:
                a["rings"] = [np.array([[0, 44], [71.6, 44], [71.2, 56], [0, 56], [0, 44]], float)]
        r, faults = self.faults(data)
        self.assertEqual(faults, set())
        m = Mesh(r.mesh.t, r.mesh.owner)
        for y in (45, 50, 55):
            self.assertLess(min(abs(h - 209) for h, _ in m.heights(71.8, y)), 0.1, y)

    def test_a_deck_drawn_only_as_the_street_on_it_is_a_deck(self):
        data = overpass()
        data["areas"] = [a for a in data["areas"] if a["kind"] != "bridge"]
        r, faults = self.faults(data)
        self.assertEqual(faults, set())
        self.assertTrue(r.decks)

    def yard(self, wrong, tunnel=False):
        """Six tracks side by side at 200 m; one has five heights `wrong` metres out."""
        track = lambda y: {"id": f"DI/{y}/0", "mode": "rail", "pts": line(-20, y, 120, y, 200.0, step=10.0), "name": None, "accuracy": []}
        data = {"rails": [track(35 + 5 * k) for k in range(6)], "lines": [], "ways": [], "manifest": {},
                "areas": [{"kind": "rail", "level": 0, "rings": [np.array([[-20, 30], [120, 30], [120, 65], [-20, 65], [-20, 30]], float)]}],
                "lidar": {"x0": -30, "y0": -10, "z": np.full((121, 161), 200.0)}}
        data["rails"][2]["pts"][5:10, 2] += wrong
        if tunnel:
            data["ways"] = [{"id": "OSM/bore", "tags": {"railway": "rail", "tunnel": "yes"}, "pts": np.array([[20.0, 45], [80, 45]])}]
        return data

    def test_a_height_its_neighbours_and_the_ground_deny_is_replaced_and_told(self):
        """The solver still replaces the five by LiDAR (corridors.misread, until step 5 part 3).
        The checker no longer does (part 2): the survey verdict sets aside only the run's two
        ends, off their own axis and the axes beside it; the three between agree with their own
        axis and stay evidence, so the floor there is a told fault, on that track only."""
        data = self.yard(-4.0)
        r = solve_window(data, BOX, quiet)
        problems = judged(data, r, BOX)["problems"]
        self.assertEqual({(p.check, p.route) for p in problems}, {("evidence", "DI/45/0")})
        self.assertTrue(all(20 < p.at[0] < 80 for p in problems))
        self.assertEqual(len(r.misread), 5)
        self.assertLess(np.abs(running(r, "DI/45/0", [60, 80, 100]) - 200).max(), 0.02)

    def test_a_height_under_a_mapped_tunnel_is_believed(self):
        data = self.yard(-8.0, tunnel=True)
        self.assertEqual(misread(data, Lidar(data["lidar"])), [])

    def test_a_track_cut_between_two_surveyed_points_keeps_its_height(self):
        data = self.yard(0.0)
        for t in data["rails"]:
            t["pts"] = t["pts"][[0, -1]]  # 140 m apart
        cut = restrict(data, [0, -10, 100, 110])
        self.assertTrue(all(np.isfinite(t["pts"][:, 2]).sum() >= 2 for t in cut["rails"]))
        self.assertEqual(judged(cut, solve_window(cut, BOX, quiet), BOX)["problems"], [])

    def test_a_tile_has_the_floor_right_up_to_its_border(self):
        r = solve_window(crossing(), BOX, quiet)
        with tempfile.TemporaryDirectory() as to:
            write(Path(to), r, crossing(), BOX, 100, {"origin": [46.67, 46.67]})  # borders at 53.33
            tiles = {p.name.split(".")[0]: gzip.decompress(p.read_bytes()) for p in Path(to).glob("tiles/*")}
        self.assertEqual(len(tiles), 4)
        for blob in tiles.values():
            size = struct.unpack("<I", blob[:4])[0]
            head = json.loads(blob[4:4 + size])
            at, floors = 4 + size + sum(d["triangles"] * 48 for d in head["draw"]), []
            for f in head["floors"]:
                floors.append(np.frombuffer(blob, "<f4", f["triangles"] * 9, at).reshape(-1, 3, 3).astype(float))
                at += f["triangles"] * 36
            m = Mesh(np.concatenate(floors), ["floor"] * sum(map(len, floors)))
            x0, y0, x1, y1 = head["rects"][0]
            for k in np.linspace(0.01, 0.99, 25):
                for x, y in ((x0 + 0.02, y0 + k * (y1 - y0)), (x1 - 0.02, y0 + k * (y1 - y0)), (x0 + k * (x1 - x0), y0 + 0.02), (x0 + k * (x1 - x0), y1 - 0.02)):
                    self.assertTrue(m.heights(x, y), (head["rects"][0], x, y))

    def test_carriageways_apart_in_height_are_not_averaged(self):
        """9 m apart, 1.7 m in height, and one street where they part."""
        way = lambda i, *p: {"id": f"OSM/{i}", "tags": {"highway": "tertiary"}, "pts": np.array(p, float)}
        ring = np.array([[0, 40], [100, 40], [100, 48], [40, 48], [40, 52], [100, 52], [100, 60], [0, 60], [0, 40]], float)
        y, x = np.mgrid[0:101, 0:101].astype(float)
        z = 200 + np.where(y > 50, 1.7 * np.clip((x - 10) / 50, 0, 1), 0)
        data = {"rails": [], "lines": [], "areas": [{"kind": "road", "level": 0, "rings": [ring]}], "manifest": {}, "lidar": {"x0": 0, "y0": 0, "z": z},
                "ways": [way("low", [0, 50], [20, 45.5], [100, 45.5]), way("high", [0, 50], [20, 54.5], [100, 54.5])]}
        r, faults = self.faults(data)
        self.assertEqual(faults, set())
        m = Mesh(r.mesh.t, r.mesh.owner)
        for x in (70, 80):
            self.assertLess(max(abs(m.heights(x, y)[0][0] - 200) for y in (44, 45.5, 47)), 0.12)

    def test_the_top_of_a_wall_is_not_the_edge_of_the_street(self):
        """The survey files it as one: here 2 m up, along half of the street."""
        ring = np.array([[0, 46], [100, 46], [100, 54], [0, 54], [0, 46]], float)
        edge = lambda i, y, z, x0=0: {"sort": "1", "id": i, "kind": "transport edge", "level": 0, "pts": line(x0, y, 100, y, z, step=2.0)}
        z = np.full((101, 101), 200.0)
        z[55:] = 202.0
        data = {"rails": [], "lines": [edge("kerb", 46, 200), edge("top", 54, 202, 50)], "manifest": {}, "lidar": {"x0": 0, "y0": 0, "z": z},
                "areas": [{"kind": "road", "level": 0, "rings": [ring]}], "ways": [{"id": "OSM/street", "tags": {"highway": "residential"}, "pts": np.array([[0.0, 50], [100, 50]])}]}
        r = solve_window(data, BOX, quiet)
        self.assertLess(np.abs(running(r, "OSM/street", [30, 60, 80]) - 200).max(), 0.05)

    def test_a_kerb_surveyed_only_at_its_ends_does_not_flatten_a_crest(self):
        """Two kerbs with a vertex at each end only, 100 m apart, over a street 0.5 m higher
        in the middle: between them the survey has a chord, not a height."""
        ring = np.array([[0, 46], [100, 46], [100, 54], [0, 54], [0, 46]], float)
        kerb = lambda i, y: {"sort": "1", "id": i, "kind": "transport edge", "level": 0, "pts": np.array([[0, y, 200.0], [100, y, 200.0]])}
        y, x = np.mgrid[0:101, 0:101].astype(float)
        data = {"rails": [], "lines": [kerb("left", 54), kerb("right", 46)], "manifest": {}, "lidar": {"x0": 0, "y0": 0, "z": 200 + 0.5 * (1 - ((x - 50) / 50) ** 2)},
                "areas": [{"kind": "road", "level": 0, "rings": [ring]}], "ways": [{"id": "OSM/street", "tags": {"highway": "residential"}, "pts": np.array([[0.0, 50], [100, 50]])}]}
        r, faults = self.faults(data)
        self.assertLess(abs(float(running(r, "OSM/street", 50)) - 200.5), 0.1)
        self.assertEqual(faults, set())

    def test_too_little_room_is_shared_and_reported(self):
        r, faults = self.faults(crossing(upper=205.7))  # 5.7 m; 4.75 + 0.9 + 0.2 needed
        self.assertEqual(faults, set())
        c = r.crossings[0]
        self.assertAlmostEqual(c["spare"], 0, 2)
        self.assertGreater(float(running(r, "DI/up", 50) - running(r, "DI/low", 50)), 5.84)

    def test_the_judge_sees_a_wall_across_a_track(self):
        wall = np.array([[[46, 50, 209], [54, 50, 209], [54, 50, 210.5]]], float)
        _, faults = self.faults(crossing(), hurt=lambda t, o: (np.concatenate([t, wall + [0, 0, 0]]), o + ["parapet"]))
        self.assertIn("clearance", faults)

    def test_the_judge_sees_a_cap_over_an_opening(self):
        cap = np.array([[[46, 20, 203], [54, 20, 203], [54, 40, 203]], [[46, 20, 203], [54, 40, 203], [46, 40, 203]]], float)
        _, faults = self.faults(crossing(), hurt=lambda t, o: (np.concatenate([t, cap]), o + ["cap"] * 2))
        self.assertIn("clearance", faults)

    def test_the_judge_sees_a_missing_floor(self):
        def hole(t, o):
            keep = ~((np.abs(t[:, :, 0].mean(1) - 50) < 4) & (np.abs(t[:, :, 1].mean(1) - 25) < 3) & (t[:, :, 2].max(1) < 201))
            return t[keep], [v for v, k in zip(o, keep) if k]
        _, faults = self.faults(crossing(), hurt=hole)
        self.assertIn("support", faults)

    def test_the_judge_sees_a_surface_on_the_wrong_level(self):
        r = solve_window(crossing(), BOX, quiet)
        name = next(s.name for s in r.surfaces.values() if any("DI/low" in m.c.sources for m in s.members))

        def lift(t, o):
            t = t.copy()
            t[np.array([v == name for v in o]), :, 2] += 3
            return t, o
        self.assertTrue({"step", "support", "evidence"} & {p.check for p in judged(crossing(), r, BOX, hurt=lift)["problems"]})


def town(z, ways, areas=(), lines=(), rails=()):
    """Streets by hand on a ground given as a function of (x, y)."""
    ring = lambda p: [np.array([*p, p[0]], float)]
    y, x = np.mgrid[0:101, 0:101].astype(float)
    return {"rails": list(rails), "manifest": {}, "lidar": {"x0": 0, "y0": 0, "z": z(x, y) + 0.0},
            "ways": [{"id": f"OSM/{i}", "tags": t, "pts": np.array(p, float)} for i, t, p in ways],
            "areas": [{"kind": k, "level": v, "id": f"area/{n}", "rings": ring(p)} for n, (k, v, p) in enumerate(areas)],
            "lines": [{"sort": o, "id": f"edge/{n}", "kind": k, "level": v, "pts": line(*p, step=2.0)} for n, (k, o, v, p) in enumerate(lines)]}


BOXED = lambda x0, x1, y0=46, y1=54: [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def bored(kind="service"):
    """A street in a trench, then under 7 m of roof from x = 35 to 65. LiDAR has the roof."""
    way = lambda i, a, b, **t: (i, {"highway": kind, **t}, [(a, 50), (b, 50)])
    floor = lambda x: 200 - 0.02 * x
    z = lambda x, y: np.where((np.abs(y - 50) < 5) & ((x < 35) | (x > 65)), floor(x), 207.0)
    return town(z, [way("in", 0, 35), way("bore", 35, 65, tunnel="yes", layer="-1"), way("out", 65, 100)],
                [("road", 0, BOXED(0, 35)), ("road", 0, BOXED(65, 100))])


def ramp(lines=(), lower=()):
    """A ramp the survey draws no deck for, from 200 up to 206 on a terrace. LiDAR has what is
    under it."""
    way = lambda i, a, b, **t: (i, {"highway": "service", **t}, [(a, 50), (b, 50)])
    return town(lambda x, y: np.where(x < 80, 200.0, 206.0), [way("foot", 0, 20), way("ramp", 20, 80, bridge="yes", layer="1"), way("top", 80, 100), *lower],
                [("road", 0, BOXED(0, 20)), ("road", 0, BOXED(80, 100))], lines)


class Overlaps(unittest.TestCase):
    """What two routes' ground share, where one is over the other in one place and beside it in
    another."""
    def test_every_piece_is_judged_on_its_own(self):
        from terrain3.plan import over_under
        a, b, c, dust = shapely.box(0, 0, 40, 2), shapely.box(60, 0, 68, 12), shapely.box(80, 0, 84, 4), shapely.box(90, 0, 90.1, 0.1)
        both = shapely.union_all([a, b, c, dust])
        ours = lambda p: np.where(p[:, 0] < 50, 206.0, np.where(p[:, 0] < 70, 206.0, 200.0))
        theirs = lambda p: np.where(p[:, 0] < 50, 206.4, np.where(p[:, 0] < 70, 200.0, 206.0))
        got = dict(over_under(both, ours, theirs))
        self.assertEqual({k: round(v.area, 2) for k, v in got.items()}, {0: 80.0, 1: 96.01, -1: 16.0})  # (the dust goes with the largest)
        self.assertTrue(got[0].equals(a) and got[-1].equals(c))
        self.assertAlmostEqual(shapely.union_all(list(got.values())).symmetric_difference(both).area, 0)

    def test_pieces_that_agree_stay_the_one_shape_they_were(self):
        from terrain3.plan import over_under
        both = shapely.union_all([shapely.box(0, 0, 40, 2), shapely.box(60, 0, 68, 12), shapely.box(90, 0, 90.1, 0.1)])
        for up, side in ((206.0, 1), (194.0, -1), (201.0, 0), (199.0, 0)):
            got, = over_under(both, lambda p: np.full(len(p), up), lambda p: np.full(len(p), 200.0))
            self.assertEqual(got[0], side)
            self.assertIs(got[1], both)
        # (And where every piece is too small to judge, all are judged at one point, as ever.)
        dust = shapely.union_all([shapely.box(x, 0, x + 0.2, 0.2) for x in range(3)])
        self.assertEqual([(s, g is dust) for s, g in over_under(dust, lambda p: np.full(len(p), 206.0), lambda p: np.full(len(p), 200.0))], [(1, True)])

    TRACK = 206.0

    def lapping(self, street=200.0):
        """One street: beside a railway and as high from x = 150 on, then round a bend, down (or up) to
        `street`, and across it at x = 40. The two outlines of the survey lap over each other at both
        places, the longer lap where they are on one level."""
        track = self.TRACK
        path = [(200, 57), (150, 57), (130, 78), (60, 78), (40, 70), (40, 0)]
        ax = shapely.LineString(path)
        y, x = np.mgrid[0:121, 0:201].astype(float)
        at = lambda px, py: np.interp(shapely.line_locate_point(ax, shapely.points(px, py)), [0, 50, 140, ax.length], [track, track, street, street])
        z = np.full_like(x, track)
        near = shapely.distance(ax, shapely.points(x, y)) < 5.5
        z[near] = at(x[near], y[near])
        z[(np.abs(y - 50) < 6) & (np.abs(x - 40) > 6)] = track  # (LiDAR has the ground under the bridge, not the bridge)
        bend = [p for p in ax.buffer(4.5, cap_style="flat", join_style="mitre").exterior.coords[:-1]]
        ring = lambda p: [np.array([*p, p[0]], float)]
        return {"rails": [{"id": "DI/up/0", "mode": "rail", "pts": line(0, 50, 200, 50, track)}], "manifest": {}, "lines": [],
                "lidar": {"x0": 0, "y0": 0, "z": z},
                "ways": [{"id": "OSM/street", "tags": {"highway": "service"}, "pts": np.array(path, float)}, {"id": "OSM/up", "tags": {"railway": "rail"}, "pts": np.array([[0.0, 50], [200, 50]])}],
                "areas": [{"kind": "rail", "level": 0, "id": "area/0", "rings": ring([(0, 44), (200, 44), (200, 56), (0, 56)])},
                          {"kind": "road", "level": 0, "id": "area/1", "rings": ring(bend)}]}

    BOX = [[10, 10, 190, 110]]

    def test_a_railway_keeps_its_bridge_though_the_street_under_it_runs_beside_it_further_on(self):
        data, track, street = self.lapping(), self.TRACK, 200.0
        r = solve_window(data, self.BOX, quiet)
        m = Mesh(r.mesh.t, r.mesh.owner)
        tops = [max(h for h, _ in m.heights(x + 0.3, 50.3)) for x in (20, 40, 60, 170)]
        self.assertLess(np.abs(np.array(tops) - (track - 0.2)).max(), 0.1, tops)
        self.assertLess(abs(min(h for h, _ in m.heights(40.3, 50.3)) - street), 0.1)  # (and the street goes on below)
        self.assertEqual([p for p in judged(data, r, self.BOX)["problems"] if p.check in ("support", "clearance", "order")], [])

    def test_a_deck_lies_over_the_other_ground_only_where_it_is_over_it(self):
        """Whichever of the two is the higher: it is the deck at the crossing alone, and beside
        the railway each has the half nearer to it, with one level to it."""
        from terrain3 import build as B
        for street, over in ((200.0, "DI/up/0"), (212.0, "OSM/street")):
            w = B.Work(self.lapping(street), self.BOX)
            B.evidence(w), B.plan(w)
            of = lambda name: [(w.found[g].id, p) for g, p in w.owned[name]]
            (who, deck), = of("decks")
            self.assertEqual((who, [round(v, 1) for v in deck.bounds]), (over, [35.5, 45.5, 44.5, 54.5]))
            ground = dict(of("ground"))
            self.assertLess(ground["DI/up/0"].intersection(ground["OSM/street"]).area, 0.01)
            crossing, beside = shapely.box(35.5, 45.5, 44.5, 54.5), shapely.box(152, 52.5, 188, 54.5)
            low = "OSM/street" if over == "DI/up/0" else "DI/up/0"
            self.assertEqual([round(ground[k].intersection(crossing).area) for k in (over, low)], [0, 81])
            self.assertAlmostEqual(sum(g.intersection(beside).area for g in ground.values()), beside.area, places=3)
            self.assertGreater(min(g.intersection(beside).area for g in ground.values()), 0.3 * beside.area)


class Hidden(unittest.TestCase):
    """What LiDAR can't see: tunnels, ramps and streets under decks."""
    def solved(self, data):
        r = solve_window(data, BOX, quiet)
        return r, judged(data, r, BOX)["problems"]

    def test_a_street_in_a_tunnel_runs_between_its_ends(self):
        r, problems = self.solved(bored())
        self.assertEqual(problems, [])
        self.assertAlmostEqual(float(running(r, "OSM/bore", 50 if "OSM/in" in next(p for p in r.profiles if "OSM/bore" in p.c.sources).c.sources else 15)), 199, 1)
        m = Mesh(r.mesh.t, r.mesh.owner)
        floors = sorted(h for h, k in m.heights(50.3, 50.3) if not m.under[k])
        self.assertAlmostEqual(floors[0], 199, 1)
        self.assertAlmostEqual(floors[-1], 207, 1)

    def test_a_tram_in_a_tunnel_runs_between_its_ends(self):
        data = bored()
        track = line(0, 50, 100, 50, np.nan, step=5.0)
        data["rails"] = [{"id": "DI/tram/0", "mode": "tram", "name": None, "accuracy": [], "pts": track}]
        data["ways"] = [{"id": "OSM/tram", "tags": {"railway": "tram", "tunnel": "yes", "layer": "-1"}, "pts": np.array([[35.0, 50], [65, 50]])}]
        r, problems = self.solved(data)
        self.assertEqual(problems, [])
        self.assertLess(np.abs(running(r, "DI/tram/0", [30, 50, 70]) - [199.4, 199, 198.6]).max(), 0.15)

    def test_a_ramp_with_no_surveyed_deck_climbs_from_end_to_end(self):
        r, problems = self.solved(ramp(lower=[("below", {"highway": "service"}, [(72, 0), (72, 100)])]))
        self.assertEqual(problems, [])
        m = Mesh(r.mesh.t, r.mesh.owner)
        tops = [max(h for h, _ in m.heights(x + 0.3, 50.3)) for x in (30, 50, 65)]
        self.assertLess(np.abs(np.array(tops) - [201, 203, 204.8]).max(), 0.6)
        self.assertLess(min(abs(h - 200) for h, _ in m.heights(72.3, 30.3)), 0.1)
        self.assertLess(min(h for h, _ in m.heights(72.3, 50.3)), 200.3)  # and below it goes on

    def test_railway_land_is_a_running_surface_only_on_its_tracks_beds(self):
        """A yard's polygon goes on over a street 3 m lower beside it (y = 20); the track is
        at y = 50. The street is not under the yard."""
        z = lambda x, y: np.where(y > 32, 200.0, np.where(y < 26, 197.0, 197 + (y - 26) / 2))
        rails = [{"id": "DI/yard/0", "mode": "rail", "pts": line(0, 50, 100, 50, 200.0)}]
        data = town(z, [("street", {"highway": "secondary"}, [(0, 20), (100, 20)])],
                    [("rail", 0, BOXED(0, 100, 15, 70)), ("road", 0, BOXED(0, 100, 15, 25))], rails=rails)
        r, problems = self.solved(data)
        self.assertEqual(problems, [])
        self.assertFalse([v for v in r.status.values() if v["status"] != "clean"])
        m = Mesh(r.mesh.t, r.mesh.owner)
        self.assertEqual([round(h, 1) for h, _ in m.heights(50.3, 20.3)], [197.0])
        for y in (46, 50, 54):  # (and the track is on its bed, 0.2 m under the rail)
            self.assertAlmostEqual(max(h for h, _ in m.heights(50.3, y + 0.3)), 199.8, delta=0.05)
        self.assertLess(max(h for h, _ in m.heights(50.3, 28.3)), 198.5)  # (the bank between is land)

    def test_a_spur_below_a_yards_track_is_on_its_own_bed(self):
        """A spur the survey has no axis for, 3 m under the yard's track and 6 m from it: the
        track's bed stops halfway, not over the spur."""
        z = lambda x, y: np.where(y > 47, 200.0, 197.0)
        rails = [{"id": "DI/yard/0", "mode": "rail", "pts": line(0, 50, 100, 50, 200.0)}]
        data = town(z, [("spur", {"railway": "rail", "service": "spur"}, [(0, 44), (100, 44)])],
                    [("rail", 0, BOXED(0, 100, 30, 70))], rails=rails)
        r, problems = self.solved(data)
        self.assertFalse([v for v in r.status.values() if v["status"] not in ("clean", "unsurveyed")])
        m = Mesh(r.mesh.t, r.mesh.owner)
        self.assertLess(max(h for h, _ in m.heights(50.3, 44.3)), 197.5)
        self.assertAlmostEqual(max(h for h, _ in m.heights(50.3, 50.3)), 199.8, delta=0.05)

    def test_a_mapped_bridge_longer_than_the_structure_is_drawn_on_the_surveys_ground(self):
        """The map's bridge starts at x = 20; the survey has the street on the ground to
        x = 32, beside the street it comes from. There the route is on that ground, with its
        share of it, and drawn on it: not under or over a neighbour's surface that knows
        nothing of it."""
        way = lambda i, a, b, **t: (i, {"highway": "service", **t}, [(a, 50), (b, 50)])
        data = town(lambda x, y: np.where(x < 80, 200.0, 206.0), [way("foot", 0, 20), way("ramp", 20, 80, bridge="yes", layer="1"), way("top", 80, 100)],
                    [("road", 0, BOXED(0, 32)), ("road", 0, BOXED(80, 100))])
        r, problems = self.solved(data)
        self.assertEqual(problems, [])
        import shapely
        m = Mesh(r.mesh.t, r.mesh.owner)
        for x in (22, 26, 30):
            p = next(p for p in r.profiles if p.c.line.distance(shapely.Point(x, 50)) < 0.01)
            s = p.c.locate(np.array([[x, 50.0]]))[0]
            self.assertEqual(p.c.support[int(round(s[0]))], "ground", x)
            self.assertLess(min(abs(h - float(p.running(s)[0])) for h, _ in m.heights(x + 0.3, 50.3)), 0.05, x)
        # (But where a mapped way crosses under it, the deck is a structure there, whatever
        # the survey has round it: it stays a deck, from a little before the way on.)
        data["areas"][0]["rings"] = [np.array([*BOXED(0, 40), BOXED(0, 40)[0]], float)]
        data["ways"].append({"id": "OSM/path", "tags": {"highway": "footway"}, "pts": np.array([[36.0, 30], [36, 70]])})
        r = solve_window(data, BOX, quiet)
        p = next(p for p in r.profiles if "OSM/ramp" in p.c.sources and p.c.line.distance(shapely.Point(36, 50)) < 0.01)
        on = lambda x: p.c.support[int(round(p.c.locate(np.array([[x, 50.0]]))[0][0]))]
        self.assertEqual([on(x) for x in (24, 30, 36, 38)], ["ground", "ground", "deck", "deck"])

    def test_a_surveyed_edge_beside_a_ramp_says_more_than_the_ground_under_it(self):
        """Level at 204 for 14 m halfway up: the survey has its two edges, LiDAR has 200."""
        edges = [("transport edge", "1", 1, (50, y, 64, y, 204)) for y in (47.5, 52.5)]
        r, problems = self.solved(ramp(edges))
        self.assertEqual([p for p in problems if p.check != "evidence"], [])
        m = Mesh(r.mesh.t, r.mesh.owner)
        for x in (52, 57, 62):
            self.assertLess(abs(max(h for h, _ in m.heights(x + 0.3, 50.3)) - 204), 0.5, x)

    def test_a_street_under_a_deck_does_not_take_what_lidar_has_there(self):
        """Something between the deck and the street, as filtered LiDAR often has."""
        data = overpass()
        data["lines"] = [l for l in data["lines"] if l["level"]]
        data["lidar"]["z"][44:57, :72] = 204.5
        r, problems = self.solved(data)
        self.assertEqual(problems, [])
        self.assertLess(np.abs(running(r, "OSM/under", [35, 50, 65]) - 200).max(), 0.1)

    def test_lidar_never_puts_an_upper_surface_on_the_ground(self):
        """The survey calls a street surface upper, out of any building: it stays a deck, as
        high as LiDAR lies or not. The survey decides (owner, 23 December: D1)."""
        from terrain3.corridors import grounded
        edges = [("transport edge", "1", 1, (0, y, 100, y, 206)) for y in (46, 54)]
        for ground in (206.0, 200.0):
            data = town(lambda x, y: np.full_like(x, ground), [], [("road", 1, BOXED(0, 100))], edges)
            out, _ = grounded(data, Lidar(data["lidar"]))
            self.assertEqual({a["level"] for a in out["areas"] if a}, {1}, ground)
            self.assertFalse([l for l in out["lines"] if l["level"] == 0], ground)

    def test_posted_height_is_the_room_that_is_kept(self):
        """3.6 m between a lane and the street over it: enough only for what may drive there."""
        def data(**sign):
            d = overpass()
            for l in d["lines"]:
                l["pts"][:, 2] = np.where(l["pts"][:, 2] > 205, 203.6, 200)
            d["lidar"]["z"] = np.where(d["lidar"]["z"] > 205, 203.6, 200.0)
            d["ways"][0]["tags"] = {"highway": "service", **sign}
            return d
        free = {}
        for sign in ({}, {"maxheight": "2.2"}):
            r = solve_window(data(**sign), BOX, quiet)
            free[bool(sign)] = float(running(r, "OSM/deck", 35)) - float(running(r, "OSM/under", 50))
        self.assertAlmostEqual(free[True], 3.6, 1)
        self.assertGreater(free[False], 4.2)

    def test_what_a_lane_must_clear_is_what_can_get_to_it(self):
        from terrain3.sources import tallest
        way = lambda i, kind, a, b, **t: {"id": i, "tags": {"highway": kind, **t}, "pts": np.array([a, b], float)}
        streets = [way("street", "residential", (0, 0), (10, 0)), way("gate", "service", (10, 0), (20, 0), maxheight="2.6"),
                   way("inside", "service", (20, 0), (30, 0)), way("lower", "service", (30, 0), (40, 0), maxheight="1.9")]
        self.assertEqual(tallest(streets), {"gate": 2.6, "inside": 2.6, "lower": 1.9})
        # Another way in, with no sign: only what has a sign is low.
        self.assertEqual(tallest([*streets, way("open", "service", (0, 0), (30, 0))]), {"gate": 2.6, "lower": 1.9})

    def test_no_street_leans_like_a_roof(self):
        """A lane 6 m beside the street it leaves, 2 m below it, with only LiDAR to go by."""
        ring = [(0, 40), (100, 40), (100, 60), (0, 60)]
        data = town(lambda x, y: 200 + 2.2 * np.clip((y - 50.5) / 2, 0, 1) * np.clip((x - 5) / 25, 0, 1),
                    [("lane", {"highway": "service"}, [(0, 52), (25, 49), (100, 49)]), ("street", {"highway": "tertiary"}, [(0, 52), (25, 55), (100, 55)])], [("road", 0, ring)])
        r = solve_window(data, BOX, quiet)
        for p in r.profiles:
            s = np.arange(0, p.c.line.length, 2.0)
            self.assertLess(np.abs(p.running(s, np.ones(len(s))) - p.running(s)).max(), 0.105, p.c.id)

    def test_a_column_does_not_stand_in_a_street(self):
        """The map and the survey differ by a metre: a column on a mapped lane is beside it."""
        around = np.linspace(0, 2 * np.pi, 13)
        data = overpass()
        for n, x in enumerate((35.4, 50)):
            pts = np.column_stack([x + 0.6 * np.cos(around), 50 + 0.6 * np.sin(around), np.full(13, 200.0)])
            pts[-1] = pts[0]
            data["lines"].append({"sort": None, "id": f"column/{n}", "kind": "building edge", "level": 0, "pts": pts})
        r, problems = self.solved(data)
        self.assertEqual(problems, [])
        self.assertEqual(len(r.dropped_piers), 1)

    def test_the_judge_takes_no_soffit_for_a_floor(self):
        """A slab over a street, whose own floor is gone: the slab's underside is not one."""
        up = lambda z, back=False: [[a, b, c][::-1] if back else [a, b, c] for a, b, c in (((0, 0, z), (9, 0, z), (9, 9, z)), ((0, 0, z), (9, 9, z), (0, 9, z)))]
        m = Mesh(np.array([*up(200), *up(205, True), *up(206)], float), ["street"] * 2 + ["soffit"] * 2 + ["deck"] * 2)
        self.assertEqual([round(h) for h, k in sorted(m.heights(4, 3)) if not m.under[k]], [200, 206])

    def test_the_judge_follows_a_ramp_off_the_ground(self):
        """Where they part both are one step away: only the evidence says which is the ramp."""
        from terrain3.expect import ride
        import shapely
        up = lambda x0, x1, z0, z1: [[(x0, 48, z0), (x1, 48, z1), (x1, 52, z1)], [(x0, 48, z0), (x1, 52, z1), (x0, 52, z0)]]
        m = Mesh(np.array([*up(0, 40, 200, 200), *up(10, 40, 200.02, 203)], float), ["ground"] * 2 + ["ramp"] * 2)
        way, problems, *_ = ride(m, shapely.LineString([(1, 50), (39, 50)]), lambda p: (200 + max(p[0] - 10, 0) * 0.1, 0.0), 0.0, 0.5)
        self.assertEqual(problems, [])
        self.assertGreater(way[-1][2], 202.7)

    def test_the_judge_is_not_misled_by_a_lower_deck_beside_a_bridge(self):
        """Only the edges of the ramp below are filed as a street's; the bridge's own as a building's."""
        from terrain3.expect import evidence
        import shapely
        street = lambda i, a, b, **t: (i, {"highway": "primary", **t}, [(a, 50), (b, 50)])
        data = town(lambda x, y: np.where((x > 20) & (x < 80), 198.0, 209.0),
                    [street("west", 0, 20), street("bridge", 20, 80, bridge="yes", layer="2"), street("east", 80, 100)],
                    [("road", 1, BOXED(20, 80, 46, 54)), ("road", 1, BOXED(30, 70, 36, 43))],
                    [("transport edge", "1", 1, (30, 43, 70, 43, 203)), ("building edge", None, 1, (20, 46, 80, 46, 209)), ("building edge", None, 1, (20, 54, 80, 54, 209))])
        z = next(r[3] for r in evidence(data, shapely.box(*BOX[0])) if r[0].startswith("OSM/bridge"))
        for x in (30, 50, 70):
            self.assertLess(abs(z((x, 50))[0] - 209), 0.5, x)


class Walls(unittest.TestCase):
    """The ground between two levels: sheer where the survey has a line, and nowhere else."""
    solved = Hidden.solved

    def floors(self, r, x, y):
        m = Mesh(r.mesh.t, r.mesh.owner)
        return sorted(h for h, k in m.heights(x + 0.013, y + 0.017) if not m.under[k])

    def court(self, ways=(), high=206.0):
        """A court at 200 beside a terrace. Only the terrace's edge is surveyed, at its top,
        and it runs askew to the LiDAR squares, which have a mix of both levels along it."""
        edge = lambda x: 58.3 + 0.13 * x
        z = lambda x, y: 200 + (high - 200) * np.clip((y - edge(x)) / 2 + 0.5, 0, 1)
        return town(z, [("lane", {"highway": "service"}, [(0, 30), (100, 30)]), *ways], [("road", 0, BOXED(0, 100, 26, 34))],
                    [("wall", "1", 0, (0, edge(0), 100, edge(100), high))]), edge

    def test_a_wall_is_sheer_and_runs_along_the_surveyed_line(self):
        data, edge = self.court()
        r, problems = self.solved(data)
        self.assertEqual(problems, [])
        for x in range(15, 86, 5):
            self.assertAlmostEqual(self.floors(r, x, edge(x) - 0.4)[-1], 200, delta=0.3, msg=x)
            self.assertAlmostEqual(self.floors(r, x, edge(x) + 0.4)[-1], 206, delta=0.3, msg=x)

    def test_a_path_over_a_wall_has_steps(self):
        data, edge = self.court([("path", {"highway": "footway"}, [(50, 30), (50, 90)])], high=202.0)
        r, _ = self.solved(data)
        z = np.array([self.floors(r, 50, y)[-1] for y in np.arange(55, 76, 0.5)])
        self.assertLess(np.abs(np.diff(z)).max(), 0.35)
        self.assertAlmostEqual(z[0], 200, delta=0.1)
        self.assertAlmostEqual(z[-1], 202, delta=0.1)

    def test_a_path_a_storey_up_gets_no_steps_down(self):
        data, edge = self.court([("path", {"highway": "footway"}, [(50, 30), (50, 90)])])
        r, _ = self.solved(data)
        self.assertAlmostEqual(self.floors(r, 50, edge(50) - 0.4)[-1], 200, delta=0.3)

    def test_a_kerb_in_a_tunnel_does_not_dent_the_land_over_it(self):
        """Under a deck LiDAR sees nothing and lines are all there is; but not one that a street
        in a tunnel under the land has."""
        import shapely
        from terrain3.ground import Land
        box, none, deck, wall = shapely.box(20, 20, 60, 60), shapely.Polygon(), shapely.box(26, 34, 54, 46), shapely.LineString([(20, 20), (20, 60)])
        kerb = [{"kind": "transport edge", "level": 0, "pts": line(28, y, 52, y, 199.2, step=2.0)} for y in range(35, 46, 2)]
        flat = Lidar({"x0": 0, "y0": 0, "z": np.full((101, 101), 207.0)})
        for tubes, dented in ((shapely.box(26, 34, 54, 46), False), (none, True)):
            land = Land([box], flat, kerb, deck, (np.empty((0, 2)), np.empty(0)), (), wall, deck, [lambda xy: np.full(len(xy), 207.0)], tubes)
            z = land.at(0, np.array([[36.0, 40.5], [40.0, 40.0], [44.0, 39.5]]))
            self.assertEqual(bool((np.abs(z - 207) > 0.3).any()), dented, z)

    def test_land_solid_up_to_a_deck_is_never_outweighed(self):
        """E1 (51_17): where the ground is solid up to a deck by rule, a hard pin, it is at the
        deck's own height at every point the land is solved at, even where the deck's height
        steps (a surface of two levels) and bending the land would cost less. The robust
        reweighting never weighs a pin down."""
        import shapely
        from terrain3.ground import Land
        box, wall = shapely.box(20, 20, 60, 60), shapely.LineString([(20, 20), (20, 60)])
        flat = Lidar({"x0": 0, "y0": 0, "z": np.full((101, 101), 200.0)})
        deck = lambda xy: np.where(xy[:, 0] < 40, 203.0, 206.0)
        land = Land([box], flat, [], box, (np.empty((0, 2)), np.empty(0)), (), wall, box, None, None, pins=[(box, deck)])
        x, y = np.meshgrid(np.arange(21, 59, 1.0), np.arange(21, 59, 1.0))  # (the points it is solved at)
        xy = np.column_stack([x.ravel(), y.ravel()])
        self.assertLess(np.abs(land.at(0, xy) - deck(xy)).max(), 0.05)

    def test_a_cliff_with_no_wall_is_ground_and_a_walls_smear_is_not(self):
        """48_87: LiDAR steeper than STEEP is a wall's smear only within REACH of a line a wall
        can stand on. A rock face that rises from the edge of a transport surface (the only line
        there) is read as ground beyond REACH, so the land comes down it instead of carrying the
        hilltop out over the drop; beside a surveyed wall the mixed LiDAR is still not read."""
        import shapely
        from terrain3.ground import REACH, Land, smeared
        edges = (np.empty((0, 2)), np.empty(0))
        y, x = np.mgrid[0:101, 0:101].astype(float)
        # A face rising 3 m a metre from the corridor's edge at x = 40 to a hilltop at 230.
        cliff = Lidar({"x0": 0, "y0": 0, "z": 200 + 3 * np.clip(x - 40, 0, 10)})
        region, edge = shapely.box(40, 5, 95, 95), shapely.LineString([(40, 0), (40, 100)])
        land = Land([region], cliff, [], shapely.Polygon(), edges, sheer=edge)
        for at in (44.0, 46.0, 48.0):
            self.assertLess(abs(float(land.at(0, np.array([[at, 50.0]]))[0]) - cliff.at(np.array([[at, 50.0]]))[0]), 1.0, at)
        self.assertFalse(smeared(np.array([[40 + REACH + 0.5, 50.0]]), cliff, edge)[0])
        # A surveyed wall at x = 51: the LiDAR square on it a mix of 200 and 205.
        z = np.where(x < 51, 200.0, np.where(x < 52, 202.5, 205.0))
        wall, step = Lidar({"x0": 0, "y0": 0, "z": z}), shapely.LineString([(51, 0), (51, 100)])
        land = Land([shapely.box(51, 5, 95, 95)], wall, [], shapely.Polygon(), edges, sheer=step)
        self.assertGreater(float(land.at(0, np.array([[51.0, 50.0]]))[0]), 204.5)
        self.assertTrue(smeared(np.array([[51.0, 50.0], [52.0, 50.0]]), wall, step).all())
        # A step no line has is as narrow as a wall's smear: still not ground. A face as wide
        # as a rock's is, with no line anywhere.
        self.assertTrue(smeared(np.array([[51.0, 50.0]]), wall, shapely.LineString()).all())
        self.assertFalse(smeared(np.array([[45.0, 50.0]]), cliff, shapely.LineString()).any())

    def test_the_land_holds_the_top_of_a_cliff_beside_a_line_along_its_edge(self):
        """-2170_2360: a path surveyed along the top of a face. Its line's smear is not read,
        but the land neither bends over the edge there nor lets the level ground behind it sag
        (as a stiff fit round the knee, reweighted, did): it stays at the top up to the line,
        and comes down the face beyond REACH of it."""
        import shapely
        from terrain3.ground import Land
        y, x = np.mgrid[0:101, 0:101].astype(float)
        lidar = Lidar({"x0": 0, "y0": 0, "z": 230 - 3 * np.clip(x - 50, 0, 10)})
        edge = shapely.LineString([(50.5, 0), (50.5, 100)])
        top = [{"kind": "transport edge", "level": 0, "pts": np.array([[50.5, v, 230.0] for v in np.arange(0, 101, 2.0)])}]
        land = Land([shapely.box(5, 5, 95, 95)], lidar, top, shapely.Polygon(), (np.empty((0, 2)), np.empty(0)), sheer=edge)
        p = np.array([[a, 50.0] for a in (46.0, 48.0, 49.0, 55.0, 57.0)])
        self.assertLess(np.abs(land.at(0, p) - lidar.at(p)).max(), 0.5, land.at(0, p))

    def test_a_path_across_a_face_is_a_bench_not_a_face(self):
        """55_54, 55_55 (R2): a mapped path cut into a steep slope is a bench with a step at its
        side. Within REACH of it the face's LiDAR is not read (the step's smear) and the land
        keeps its stiffness there, as before the face rule, so it does not climb over the path;
        the rest of the face is still read as ground."""
        import shapely
        from terrain3.ground import Land, REACH, smeared
        y, x = np.mgrid[0:101, 0:101].astype(float)
        lidar = Lidar({"x0": 0, "y0": 0, "z": 200 + 3 * np.clip(x - 30, 0, 40)})  # (a face 40 m wide)
        path = shapely.LineString([(50, 0), (50, 100)])
        edges = (np.empty((0, 2)), np.empty(0))
        free = Land([shapely.box(5, 5, 95, 95)], lidar, [], shapely.Polygon(), edges, sheer=shapely.LineString())
        bench = Land([shapely.box(5, 5, 95, 95)], lidar, [], shapely.Polygon(), edges, sheer=shapely.LineString(), benches=path)
        near, far = np.array([[50.0 + REACH - 0.5, 50.0], [50.0, 50.0]]), np.array([[40.0, 50.0], [62.0, 50.0]])
        self.assertTrue(smeared(near, lidar, bench.sheer).all())
        self.assertFalse(smeared(near, lidar, free.sheer).any())
        self.assertFalse(smeared(far, lidar, bench.sheer).any())
        self.assertLess(np.abs(bench.at(0, far) - lidar.at(far)).max(), 1.0)

    def test_the_land_comes_down_a_cliff_to_a_street_at_its_foot(self):
        """The same through the whole solve (48_87): a road at 200 along the foot of a rock face
        that rises 3 m a metre to 230, with no wall surveyed. The street's outline is no wall line
        (no line the survey drew runs along it), so the land follows the face right down to it;
        also where, further along, a low terrace beside the road makes its outline a step between
        two patches (`faces.walls`), as the rail area's is at 48_87."""
        import shapely
        for terrace in (False, True):
            def z(x, y):
                face = 200 + 3 * np.clip(x - 40, 0, 10)
                return np.where((y < 30) & (x > 40), 202.0, face) if terrace else face
            data = town(z, [("lane", {"highway": "service"}, [(35, 0), (35, 100)])], [("road", 0, [(30, 0), (40, 0), (40, 100), (30, 100)])])
            r, _ = self.solved(data)
            # (The land's own heights: past CLEAR of the patches' wall, every square up the face.)
            p = np.array([[a, 70.0] for a in np.arange(42.0, 48.0)])
            k = next(k for k, g in enumerate(r.regions) if g.contains(shapely.Point(44.5, 70.5)))
            self.assertLess(np.abs(r.land.at(k, p) - z(p[:, 0], p[:, 1])).max(), 0.5, (terrace, r.land.at(k, p)))

    def test_no_steps_smear_is_as_deep_as_a_face(self):
        """DEEP from REACH: all of a step's smear is nearer than REACH to the step, so steep
        squares nearer than REACH to a straight line, at any angle and offset to the grid, are no
        face (a step no line has: still a smear), while a band a square wider each side is one."""
        import shapely
        from terrain3.ground import REACH, faces_of, smeared
        y, x = np.mgrid[0:61, 0:61].astype(float)
        for deg in np.arange(0, 90.1, 2.5):
            a = np.radians(deg)
            for s in (0.1, 0.35, 0.6, 0.85):  # (no square exactly REACH from the line)
                d = (x - 30) * np.cos(a) + (y - 30) * np.sin(a) - s
                for wide, face in ((REACH, False), (REACH + 1, True)):
                    lidar = Lidar({"x0": 0, "y0": 0, "z": np.full((61, 61), 200.0)})
                    lidar.range = np.where((np.abs(d) < wide) & (np.hypot(x - 30, y - 30) < 22), 5.0, 0.0)
                    self.assertEqual(bool(faces_of(lidar)[20:41, 20:41].any()), face, (deg, s, wide))
                    self.assertEqual(bool(smeared(np.array([[30.0, 30.0]]), lidar, shapely.LineString())[0]), not face, (deg, s, wide))

    def test_steep_squares_touching_a_face_at_a_corner_are_on_it(self):
        """A face is one piece of steep ground in the sense its depth is measured in (the plane,
        where squares a corner apart touch) and its steepness (`range`, over the 3 x 3 squares
        round each): a knob of the face's own ground joined to it at a corner is the face's, read
        as ground, not a step no line has."""
        import shapely
        from terrain3.ground import faces_of, smeared
        lidar = Lidar({"x0": 0, "y0": 0, "z": np.full((61, 61), 200.0)})
        steep = np.zeros((61, 61), bool)
        steep[20:41, 10:30] = True   # (the face: deep)
        steep[41:44, 30:33] = True   # (a knob, three squares across, at its corner)
        lidar.range = np.where(steep, 5.0, 0.0)
        self.assertTrue(faces_of(lidar)[41:44, 30:33].all())
        self.assertFalse(smeared(np.array([[31.0, 42.0]]), lidar, shapely.LineString())[0])

    def test_a_walls_smear_at_the_foot_of_a_face_is_not_read_two_metres_from_its_line(self):
        """A surveyed wall at x = 50, 6 m high, at the foot of a face. The ground model smears the
        step over the two squares before it (where the wall hides its foot); that smear is steep and
        joins the face, but it is the wall's: within REACH of its line (2 m along the grid, more
        across it), so the land below the wall is not read up it."""
        import shapely
        from terrain3.ground import Land, smeared
        y, x = np.mgrid[0:101, 0:101].astype(float)
        z = np.where(x <= 47, 200.0, np.where(x < 50, 200 + 2 * (x - 47), 206 + 3 * np.clip(x - 50, 0, 10)))
        lidar, wall = Lidar({"x0": 0, "y0": 0, "z": z}), shapely.LineString([(50, 0), (50, 100)])
        land = Land([shapely.box(5, 5, 50, 95)], lidar, [], shapely.Polygon(), (np.empty((0, 2)), np.empty(0)), sheer=wall)
        p = np.array([[48.0, 50.0], [49.0, 50.0]])
        self.assertTrue(smeared(p, lidar, wall).all())
        self.assertLess(np.abs(land.at(0, p) - 200).max(), 0.3, land.at(0, p))

    @unittest.expectedFailure
    def test_the_land_follows_a_path_along_the_top_of_a_face(self):
        """-2170_2360 (squares footpath w1031507399, still open): a mapped path along the edge of
        a face. The land under it should be its LiDAR, and down the face beside it the face,
        neither sagging at the path nor bulging over the edge. Today the path is a bench: steep
        LiDAR within REACH of it is not read and the land there keeps its stiffness, so between the
        top and the face read beyond REACH it sags 2.2-2.7 m at the path. (Reading the path's own
        line and leaving the bench's land unstiffened passes this, but made R1 and R2 footpaths
        worse: not taken.)"""
        import shapely
        from terrain3.ground import Land
        y, x = np.mgrid[0:101, 0:101].astype(float)
        for edge in (50.0, 50.3, 50.5):
            lidar = Lidar({"x0": 0, "y0": 0, "z": 230 - 3 * np.clip(x - edge, 0, 8)})
            path = shapely.LineString([(edge, 0), (edge, 100)])
            land = Land([shapely.box(5, 5, 95, 95)], lidar, [], shapely.Polygon(), (np.empty((0, 2)), np.empty(0)), sheer=shapely.LineString(), benches=path)
            p = np.array([[edge, v] for v in (30.0, 50.0, 70.0)] + [[a, 50.0] for a in range(45, 57)])
            self.assertLess(np.abs(land.at(0, p) - lidar.at(p)).max(), 0.5, (edge, np.round(land.at(0, p) - lidar.at(p), 2)))

    def test_the_land_reads_nothing_under_a_house_or_a_deck_not_even_whether_it_is_a_face(self):
        """No LiDAR is read under a roof or a deck, as a height or to tell anything by (owner,
        23 December): a house and a deck over the top of a face, whose LiDAR (a roof, a deck) is
        steep in one case and flat in the other, leave the land where it is, under them and round
        them, exactly the same. (The same LiDAR round them, two squares in from their outlines.)"""
        import shapely
        from terrain3.ground import Land
        y, x = np.mgrid[0:101, 0:101].astype(float)
        hill = 230 - 3 * np.clip(x - 50, 0, 10)
        inside = (x >= 46) & (x <= 54) & (y >= 32) & (y <= 68)
        roofs = (np.where(inside, 240 + 4 * ((x + y) % 2), hill), np.where(inside, 240.0, hill))
        house, edges = shapely.box(44, 30, 56, 70), (np.empty((0, 2)), np.empty(0))
        gx, gy = np.meshgrid(np.arange(6, 95, 1.0), np.arange(6, 95, 1.0))
        p = np.column_stack([gx.ravel(), gy.ravel()])
        for how in ({"houses": house}, {"over": house}):
            z = [Land([shapely.box(5, 5, 95, 95)], Lidar({"x0": 0, "y0": 0, "z": r}), [], how.get("over", shapely.Polygon()), edges,
                      houses=how.get("houses"), sheer=shapely.LineString()).at(0, p) for r in roofs]
            self.assertLess(np.abs(z[0] - z[1]).max(), 1e-6, how)

    def test_the_walls_the_land_knows_are_the_lines_the_survey_drew(self):
        """Through the whole solve, on a face (LiDAR 1.5 m a metre up the x axis, everything along
        y): steep LiDAR is a wall's smear beside a level-0 line the survey drew, a house, a deck
        and a mapped path (a bench), and is read as ground beside a street's edge that no line
        runs along (48_87: a rail area's outline) and beside a line of an upper level."""
        import shapely
        from terrain3.corridors import unread
        from terrain3.ground import smeared
        z = lambda x, y: 200 + 1.5 * (x - np.clip(x, 14, 26))
        data = town(z, [("lane", {"highway": "service"}, [(20, 0), (20, 100)]), ("path", {"highway": "footway"}, [(80, 0), (80, 100)])],
                    [("road", 0, [(14, 0), (26, 0), (26, 100), (14, 100)]), ("building", 0, [(60, 30), (70, 30), (70, 70), (60, 70)]),
                     ("road", 1, [(88, 0), (94, 0), (94, 100), (88, 100)])],
                    [("wall", "1", 0, (35, 0, 35, 100, 213.5)), ("transport edge", "1", 1, (48, 0, 48, 100, 240))])
        r = solve_window(data, BOX, quiet)
        lidar = Lidar(data["lidar"], hide=unread(data))
        sheer = r.land.sheer
        probe = {"the wall line": ([33.5, 36.5], True), "the house": ([58.0], True), "the deck": ([86.0], True), "the path": ([78.5, 81.5], True),
                 "the street's edge": ([27.5, 28.0], False), "the upper line": ([46.0, 50.0], False)}
        for what, (xs, smear) in probe.items():
            p = np.array([[a, 50.0] for a in xs])
            self.assertTrue((lidar.at(p, lidar.range) >= 2.2).all(), what)
            self.assertEqual(smeared(p, lidar, sheer).tolist(), [smear] * len(xs), what)

    def test_paving_far_from_the_street_lies_on_its_own_ground(self):
        """A street that leans: 10 m off, the paving is as high as it is seen, not as the lean has it."""
        z = lambda x, y: 200 + 0.08 * np.clip(y - 50, -4, 4)
        kerbs = [("transport edge", "1", 0, (0, 50 + d, 100, 50 + d, 200 + 0.08 * d)) for d in (-4, 4)]
        r, _ = self.solved(town(z, [("street", {"highway": "residential"}, [(0, 50), (100, 50)])], [("road", 0, BOXED(0, 100, 46, 80))], kerbs))
        for x in (30, 50, 70):
            self.assertAlmostEqual(self.floors(r, x, 53)[-1], 200.24, delta=0.05, msg=x)
            for y in (60, 74):
                self.assertAlmostEqual(self.floors(r, x, y)[-1], 200.32, delta=0.05, msg=(x, y))

    def test_no_slot_between_a_deck_and_a_roof_with_another_street_on_it(self):
        """The deck's outline ends 0.4 m short of the roof's edge, a storey over a yard."""
        z = lambda x, y: np.where((x < 20) | (x > 60.4), 206.0, 200.0)
        r, _ = self.solved(town(z, [("west", {"highway": "service"}, [(0, 50), (20, 50)]), ("deck", {"highway": "service", "bridge": "yes", "layer": "1"}, [(20, 50), (60, 50)]),
                                    ("roof", {"highway": "service"}, [(80, 0), (80, 100)]), ("yard", {"highway": "service"}, [(40, 0), (40, 100)])],
                                [("road", 0, BOXED(0, 20)), ("road", 1, BOXED(20, 60)), ("road", 0, BOXED(60.4, 100, 0, 100)), ("road", 0, BOXED(36, 44, 0, 100))],
                                [("wall", "1", 0, (60.4, 0, 60.4, 100, 206)), ("wall", "1", 0, (20, 0, 20, 100, 206)),
                                 *(("transport edge", "1", 1, (20, y, 60, y, 206)) for y in (46, 54))]))
        for x in np.arange(58, 63, 0.1):
            self.assertAlmostEqual(self.floors(r, x, 50)[-1], 206, delta=0.2, msg=x)

    def test_a_ramp_is_paved_as_a_street(self):
        data = ramp()
        r, _ = self.solved(data)
        t = np.array(r.mesh.t).reshape(-1, 3, 3)
        c = t.mean(1)
        up = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])[:, 2] > 1e-6
        on = up & (c[:, 0] > 35) & (c[:, 0] < 65) & (np.abs(c[:, 1] - 50) < 1.5) & (c[:, 2] > 201)
        self.assertTrue(on.any())
        self.assertEqual({r.mesh.kind[k] for k in np.flatnonzero(on)}, {"asphalt"})


class Afoot(unittest.TestCase):
    """A station: two tracks, a platform between them, a subway under both and stairs up."""
    solved = Hidden.solved
    floors = Walls.floors
    RAIL = 200.5

    def station(self, seen=None, ways=(), without=(), rooms=(), swap={}):
        """`seen`: how high over the rail LiDAR has the platform (None: it has the track bed)."""
        on = lambda x, y: (x > 10) & (x < 90) & (np.abs(y - 50) < 4.3)
        z = lambda x, y: np.where(on(x, y) & (seen is not None), self.RAIL + (seen or 0), self.RAIL - 0.2)
        way = {"platform": ({"railway": "platform"}, [(10, 45.5), (90, 45.5), (90, 54.5), (10, 54.5), (10, 45.5)]),
               "subway": ({"highway": "footway", "tunnel": "yes", "layer": "-1", "level": "-1"}, [(50, 20), (50, 50), (50, 80)]),
               "stairs": ({"highway": "steps", "level": "-1;0", "incline": "up", "step_count": "30"}, [(50, 50), (62, 50)]),
               "path": ({"highway": "footway", "level": "0"}, [(62, 50), (85, 50)]),
               "exit": ({"highway": "steps", "level": "-1;0", "incline": "up"}, [(50, 20), (40, 20)]),
               "out": ({"highway": "footway"}, [(40, 20), (15, 20)])}
        way = {k: swap.get(k, v) for k, v in way.items() if k not in without}
        track = lambda y: {"id": f"DI/{y}/0", "mode": "rail", "pts": line(0, y, 100, y, self.RAIL)}
        data = town(z, [*((k, *v) for k, v in way.items()), *ways], [("rail", 0, BOXED(0, 100, 38, 62))], rails=[track(44), track(56)])
        data["rooms"] = [{"id": f"OSM/room{n}", "tags": t, "pts": np.array(p, float)} for n, (t, p) in enumerate(rooms)]
        return data

    def test_a_platform_is_as_high_as_it_is_seen_over_its_track(self):
        for seen, over in ((0.35, 0.35), (None, 0.55)):  # (as built, where nothing shows it)
            r, problems = self.solved(self.station(seen))
            self.assertEqual(problems, [], seen)
            for x, y in ((20, 50), (80, 53), (30, 46.2)):
                self.assertAlmostEqual(self.floors(r, x, y)[-1], self.RAIL + over, delta=0.03)
            self.assertAlmostEqual(self.floors(r, 20, 45.3)[-1], self.RAIL - 0.2, delta=0.03)  # (its side is sheer)

    def test_a_subway_is_as_deep_as_its_stairs_are_high(self):
        r, problems = self.solved(self.station())
        self.assertEqual(problems, [])
        top = self.RAIL + 0.55
        for y in (30, 44, 50, 56, 70):
            low, high = self.floors(r, 50, y)
            self.assertAlmostEqual(low, top - 30 * 0.16, delta=0.1)
            self.assertAlmostEqual(high, top if abs(y - 50) < 4 else self.RAIL - 0.2, delta=0.05)
        z = [self.floors(r, x, 50)[0] for x in np.arange(49, 66, 0.5)]
        self.assertLess(np.abs(np.diff(z)).max(), 0.35)
        self.assertAlmostEqual(z[-1], top, delta=0.05)

    def test_stairs_are_open_where_they_are_mapped_to_be(self):
        """Else only where there is no headroom."""
        well = ({"stairwell": "yes", "level": "-1;0"}, [(53, 48), (62, 48), (62, 52), (53, 52), (53, 48)])
        without, with_ = (self.solved(self.station(rooms=rooms)) for rooms in ((), (well,)))
        self.assertEqual(without[1] + with_[1], [])
        self.assertEqual([len(self.floors(r, 54, 50)) for r, _ in (without, with_)], [2, 1])
        self.assertEqual([len(self.floors(r, 60, 50)) for r, _ in (without, with_)], [1, 1])

    def test_a_platform_ramps_down_to_a_street_at_its_end(self):
        data = self.station(ways=[("lane", {"highway": "service"}, [(2, 30), (4, 50), (10, 50)])])
        r, problems = self.solved(data)
        self.assertEqual(problems, [])
        z = [self.floors(r, x, 50)[-1] - self.RAIL for x in np.arange(10.5, 30, 0.5)]
        self.assertLess(np.abs(np.diff(z)).max(), 0.12)
        self.assertAlmostEqual(z[-1], 0.55, delta=0.03)

    def test_a_ramp_between_walls_is_where_it_is_walked(self):
        """An open ramp 3 m wide, up from a subway: LiDAR is steep all over it."""
        data = self.station(without=("exit", "out"), ways=[("ramp", {"highway": "footway", "incline": "up"}, [(50, 20), (12, 20)])])
        y, x = np.mgrid[0:101, 0:101]
        in_ = (np.abs(y - 20) < 1.6) & (x > 11) & (x < 50)
        low = self.RAIL + 0.55 - 4.8
        data["lidar"]["z"][in_] = np.interp(x, [12, 50], [self.RAIL - 0.2, low])[in_]
        r, problems = self.solved(data)
        self.assertEqual([p for p in problems if p.check == "step"], [])
        for x in (20, 30, 40):
            self.assertAlmostEqual(self.floors(r, x, 20)[-1], np.interp(x, [12, 50], [self.RAIL - 0.2, low]), delta=0.25)

    def test_a_path_under_a_bridge_is_no_subway(self):
        r, problems = self.solved(self.station(ways=[("under", {"highway": "footway", "layer": "-1"}, [(10, 85), (90, 85)])]))
        self.assertEqual(problems, [])
        self.assertEqual(len(self.floors(r, 50, 85)), 1)

    def test_a_lift_is_no_slope(self):
        """A subway mapped to share a point with a path on the platform stays where it is."""
        r, problems = self.solved(self.station(ways=[("lift", {"highway": "footway", "level": "0"}, [(50, 50), (45, 50), (30, 50)])]))
        self.assertEqual(problems, [])
        self.assertAlmostEqual(self.floors(r, 50, 50)[0], self.RAIL + 0.55 - 4.8, delta=0.1)

    def test_one_floor_read_wrong_does_not_move_a_subway(self):
        more = [(f"up{n}", {"highway": "steps", "level": "-1;0", "incline": "up", "step_count": "25"}, [(50, y), (62, y)]) for n, y in enumerate((70, 80))]
        more += [(f"on{n}", {"highway": "footway"}, [(62, y), (85, y)]) for n, y in enumerate((70, 80))]
        data = self.station(ways=more, swap={"exit": ({"highway": "steps", "level": "-1;0", "incline": "up", "step_count": "25"}, [(50, 20), (40, 20)])})
        r, _ = self.solved(data)
        before = self.floors(r, 50, 30)[0]
        data["lidar"]["z"][15:26, 10:41] += 6
        r, _ = self.solved(data)
        self.assertAlmostEqual(self.floors(r, 50, 30)[0], before, delta=0.3)
        self.assertTrue([why for what, why in r.unwalked if what.startswith(("the ground at", "the steps of OSM/exit"))])

    def test_a_subway_of_unknown_depth_is_told_and_not_made_up(self):
        r, problems = self.solved(self.station(without=("stairs", "path", "exit", "out")))
        self.assertIn(("OSM/subway", "nothing says how deep it is"), r.unwalked)
        self.assertTrue(r.ledger["OSM/subway"].startswith("UNRESOLVED"))
        self.assertEqual(len(self.floors(r, 50, 50)), 1)

    def test_the_judge_sees_a_platform_at_the_height_of_the_track_bed(self):
        data = self.station()
        r = solve_window({**data, "ways": [w for w in data["ways"] if w["id"] != "OSM/platform"]}, BOX, quiet)
        found = {(p.check, p.route.split("/")[-1][:4]) for p in judged(data, r, BOX)["problems"]}
        self.assertIn(("evidence", "edge"), found)

    def test_the_judge_sees_a_platform_in_a_trains_way(self):
        data = self.station()
        r = solve_window(data, BOX, quiet)

        def nearer(t, o):
            t = t.copy()
            mine = np.array(["platform" in v for v in o])
            t[mine, :, 1] = np.where(np.abs(t[mine, :, 1] - 45.68) < 0.02, 45.4, t[mine, :, 1])
            return t, o
        self.assertEqual(judged(data, r, BOX)["problems"], [])
        self.assertIn(("clearance", "DI/44/0"), {(p.check, p.route) for p in judged(data, r, BOX, hurt=nearer)["problems"]})

    def test_stairs_are_drawn_as_steps(self):
        r, _ = self.solved(self.station())
        made = steps(r.mesh)
        near = [t for k, t in made if k == "tread" and abs(t[:, 1].mean() - 50) < 3]
        z = np.unique(np.round([t[:, 2].mean() for t in near], 2))
        self.assertEqual(len(z), 30)
        self.assertTrue(np.allclose(np.diff(z), 0.16, atol=0.02))
        plan = lambda t: abs(np.linalg.det((np.asarray(t)[1:] - np.asarray(t)[0])[:, :2]))
        slope = sum(plan(t) for t, k in zip(r.mesh.t, r.mesh.kind) if k == "stairs")
        self.assertAlmostEqual(sum(plan(t) for k, t in made if k == "tread"), slope, delta=0.02 * slope)


def yard(spur=None, axis=True):
    """A main line along y = 30, surveyed, climbing 1 %; the ground rises 2 % north of it. A
    track leaves it to the north-east, tagged `spur`, with no axis of its own."""
    y, x = np.mgrid[0:101, 0:101].astype(float)
    ground = 200 + 0.01 * x + 0.02 * np.maximum(y - 30, 0)
    ways = [{"id": "OSM/main", "tags": {"railway": "rail"}, "pts": np.array([[0.0, 30], [100, 30]])}]
    if spur is not None:
        ways.append({"id": "OSM/spur", "tags": {"railway": "rail", **spur}, "pts": np.array([[20.0, 30], [40, 34], [100, 60]])})
    rails = [{"id": "DI/main", "mode": "rail", "pts": line(0, 30, 100, 30, 200, 201)}] if axis else []
    return {"rails": rails, "lines": [], "areas": [], "ways": ways, "lidar": {"x0": 0, "y0": 0, "z": ground}, "manifest": {}}


class Routes(unittest.TestCase):
    """A route that can't be solved as surveyed is refused or falls back on its own, never its
    window, and nothing is left out without a word."""

    def test_neither_one_level_nor_two_falls_back(self):
        r = solve_window(crossing(upper=202.0), BOX, quiet)
        self.assertEqual(r.status["DI/low"]["status"], "fallback")
        self.assertIn("neither one level nor two", r.status["DI/low"]["why"])
        self.assertGreater(r.status["DI/low"]["inside"], 0)

    def test_two_routes_on_the_ground_are_never_neither_one_level_nor_two(self):
        """A street beside a railway on a bank 1.6 m over it, the railway's ground reaching
        over the street's edge: they are side by side, so no room limit is asked and the
        street does not fall back. Over a deck, at the same rise, it still does."""
        import shapely
        from terrain3.build import SHAPE, limits_of
        from terrain3.corridors import Corridor
        from terrain3.fit import Strip, place

        def case(support):
            low = Corridor("OSM/street", "road", shapely.LineString([(0, 43), (100, 43)]), ["OSM/street"])
            up = Corridor("DI/rail", "rail", shapely.LineString([(0, 50), (100, 50)]), ["DI/rail"])
            low.rough, up.rough = np.full(len(low.s), 200.0), np.full(len(up.s), 201.6)
            low.support, up.support = np.full(len(low.s), "ground", object), np.full(len(up.s), support, object)
            found = [low, up]
            strips = [Strip(c.id, c.line.length, *SHAPE[c.mode]) for c in found]
            place(strips)
            told = []
            out, _ = limits_of(found, strips, [0, 1], [(1, shapely.box(0, 44, 100, 56))], fallback=lambda c, why, on: told.append((c.id, why)))
            under = [a for _, _, a in out if a.get("over")]
            return told, under
        told, under = case("ground")
        self.assertEqual(told, [])
        self.assertEqual(under, [])
        told, under = case("deck")
        self.assertIn("neither one level nor two", told[0][1])
        self.assertEqual({c for c, _ in told}, {"OSM/street"})

    def test_an_end_on_another_route_is_a_contact_whatever_else_runs_beside_it(self):
        """A ramp leaves a street at its level and climbs away beside it: where it runs beside
        the street they are not level, but where it starts on the street they are. That is a
        contact, whichever of the two comes first."""
        import shapely
        from terrain3.corridors import Corridor, touching
        street = Corridor("OSM/street", "road", shapely.LineString([(0, 0), (100, 0)]), ["OSM/street"])
        ramp = Corridor("OSM/ramp", "road", shapely.LineString([(50, 0.5), (50, 8), (90, 8)]), ["OSM/ramp"])
        street.rough = np.full(len(street.s), 200.0)
        ramp.rough = np.interp(ramp.s, [0, 7.5, ramp.line.length], [200.0, 205.0, 205.0])
        for found in ([street, ramp], [ramp, street]):
            touch = touching(found)
            self.assertEqual(len(touch), 1, [c.id for c in found])
            i, si, j, sj, d = touch[0]
            at = found[i].at(si)
            self.assertTrue((np.hypot(at[:, 0] - 50, at[:, 1] - 0.25) < 1.0).any())

    def test_service_track_is_fitted_to_open_ground_and_pinned_to_its_line(self):
        r = solve_window(yard({"service": "siding"}), BOX, quiet)
        self.assertEqual(r.status["OSM/spur"]["status"], "unsurveyed")
        self.assertTrue(r.ledger["OSM/spur"].startswith("unsurveyed"))
        self.assertEqual(r.ledger["OSM/main"], "solved on its surveyed axis")
        p = next(p for p in r.profiles if p.c.id == "OSM/spur")
        start = p.c.at(np.array([0.0]))[0]
        self.assertLess(abs(float(p.running(0.0)) - (200 + 0.01 * start[0])), 0.05)  # (the main line's height where it leaves)
        end = p.c.at(np.array([p.c.line.length]))[0]
        self.assertLess(abs(float(p.running(p.c.line.length)) - (200 + 0.01 * end[0] + 0.02 * (end[1] - 30))), 0.1)
        grade = np.abs(np.diff(p.running(p.c.s)) / np.diff(p.c.s))
        self.assertLessEqual(grade.max(), 0.04 + 1e-3)

    def test_covered_track_and_track_in_a_building_are_not_drawn(self):
        r = solve_window(yard({"service": "yard", "covered": "yes"}), BOX, quiet)
        self.assertEqual(r.status["OSM/spur"]["status"], "not drawn")
        self.assertFalse([p for p in r.profiles if "OSM/spur" in p.c.sources])
        # (Told in metres: what of it is not drawn, and how much of that is in the box.)
        self.assertGreater(r.status["OSM/spur"]["length"], 60)
        self.assertGreater(r.status["OSM/spur"]["inside"], 40)
        self.assertLessEqual(r.status["OSM/spur"]["inside"], r.status["OSM/spur"]["length"])
        data = yard({"service": "yard"})
        data["areas"] = [{"kind": "building", "level": 0, "id": "area/hall", "rings": [np.array([[50.0, 30], [101, 30], [101, 101], [50, 101], [50, 30]])]}]
        r = solve_window(data, BOX, quiet)
        self.assertIn("in a surveyed building", r.status["OSM/spur"]["why"])
        drawn = next(p for p in r.profiles if "OSM/spur" in p.c.sources)
        self.assertLess(drawn.c.at(np.array([drawn.c.line.length]))[0][0], 50.5)

    def test_running_track_off_its_axis_falls_back_on_the_axis_heights(self):
        data = yard()
        data["ways"].append({"id": "OSM/moved", "tags": {"railway": "rail"}, "pts": np.array([[0.0, 38], [100, 38]])})
        data["lidar"]["z"][33:44] += 3  # (the ground there is no witness: the survey is)
        r = solve_window(data, BOX, quiet)
        self.assertEqual(r.status["OSM/moved"]["status"], "fallback")
        self.assertIn("8.0 m off its surveyed axis", r.status["OSM/moved"]["why"])
        self.assertTrue(r.ledger["OSM/moved"].startswith("FALLBACK"))
        self.assertLess(np.abs(running(r, "OSM/moved", [20, 50, 80]) - [200.2, 200.5, 200.8]).max(), 0.05)

    def test_running_track_in_a_tunnel_or_a_building_is_drawn_under_cover_as_a_fallback(self):
        """Only service track is left out under cover; running track is drawn, from its pins
        alone (LiDAR is never read under cover), and told as a fault."""
        for tags, hall in (({"tunnel": "yes", "layer": "-1"}, False), ({"covered": "yes"}, False), ({}, True)):
            data = yard(tags)
            data["lidar"]["z"] = data["lidar"]["z"] + 4 * (np.mgrid[0:101, 0:101][0] > 40)  # (what LiDAR has over it: no witness)
            if hall:
                data["areas"] = [{"kind": "building", "level": 0, "id": "area/hall", "rings": [np.array([[50.0, 30], [101, 30], [101, 101], [50, 101], [50, 30]])]}]
            r = solve_window(data, BOX, quiet)
            v = r.status["OSM/spur"]
            self.assertEqual(v["status"], "fallback", tags)
            self.assertIn("under cover", v["why"])
            self.assertTrue(r.ledger["OSM/spur"].startswith("FALLBACK"))
            drawn = [p.c for p in r.profiles if "OSM/spur" in p.c.sources]
            self.assertGreater(sum(c.line.length for c in drawn), 60)  # (all it has off the axis)
            self.assertTrue(any((c.support == "covered").any() for c in drawn))
            self.assertFalse(any(o[4] == "ipr_lidar" and c.support[np.argmin(np.abs(c.s - o[0]))] == "covered" for c in drawn for o in c.seen))

    def test_running_track_under_cover_that_nothing_tells_the_height_of_is_refused(self):
        data = yard({"tunnel": "yes", "layer": "-1"}, axis=False)
        data["ways"] = data["ways"][1:]
        blind_alone(self, data, "OSM/spur")
        # (A refusal is per route: out of the box it is told too, and its window solved.)
        data["ways"][0]["pts"] = np.array([[0.0, 4], [100, 4]])
        r = solve_window(data, BOX, quiet)
        self.assertEqual(r.status["OSM/spur"]["status"], "blind")
        self.assertTrue(r.ledger["OSM/spur"].startswith("UNRESOLVED"))

    def test_a_cut_route_is_told_as_the_worst_of_its_pieces(self):
        """A fallback on any piece of a route cut in two is a fallback, whatever the first was."""
        import shapely
        from terrain3.build import status
        from terrain3.corridors import Corridor
        piece = lambda n, x0, st: Corridor(f"OSM/spur@{n}", "rail", shapely.LineString([(x0, 50), (x0 + 30, 50)]), ["OSM/spur"], status=st, why=f"why {st}")
        out = shapely.box(*BOX[0])
        for order in ((0, 1), (1, 0)):
            pieces = [[piece(0, 0, "unsurveyed"), piece(1, 30, "fallback")][k] for k in order]
            v = status(pieces, [], {}, out)["OSM/spur"]
            self.assertEqual((v["status"], v["length"], v["inside"]), ("fallback", 60.0, 50.0))
            self.assertIn("why fallback", v["why"])
        blind = piece(2, 60, "fallback")
        self.assertEqual(status([piece(0, 0, "unsurveyed"), piece(1, 30, "fallback")], [blind], {}, out)["OSM/spur"]["status"], "blind")

    def test_a_route_that_falls_back_on_one_piece_is_told_once(self):
        data = yard()
        data["ways"] += [{"id": f"OSM/moved{k}", "tags": {"railway": "rail"}, "pts": np.array([[0.0, y], [100, y]])} for k, y in enumerate((40, 52))]
        r = solve_window(copy.deepcopy(data), BOX, quiet)
        n = sum(v["status"] == "fallback" and v["inside"] > 0 for v in r.status.values())
        self.assertEqual(n, 2)

    def test_any_number_of_fallbacks_is_refused_per_route_never_the_window(self):
        """E5 (owner, 23 December): each fallback is a fault, told with its route; the window
        solves the rest, however many there are."""
        data = yard()
        data["ways"] += [{"id": f"OSM/moved{k}", "tags": {"railway": "rail"}, "pts": np.array([[0.0, y], [100, y]])} for k, y in enumerate((40, 52, 64, 76))]
        r = solve_window(data, BOX, quiet)
        falls = sorted(k for k, v in r.status.items() if v["status"] == "fallback" and v["inside"] > 0)
        self.assertEqual(falls, [f"OSM/moved{k}" for k in range(4)])
        self.assertTrue(all(r.ledger[k].startswith("FALLBACK") for k in falls))
        self.assertTrue([p for p in r.profiles if "DI/main" in p.c.sources])

    def tram_bore(self, z):
        """A tram axis in a tunnel the whole way: LiDAR has the street over it."""
        y, x = np.mgrid[0:101, 0:101].astype(float)
        track = line(0, 50, 100, 50, z, step=10.0)
        return {"rails": [{"id": "DI/tram/0", "mode": "tram", "pts": track}], "lines": [], "areas": [], "manifest": {}, "lidar": {"x0": 0, "y0": 0, "z": np.full_like(x, 207.0)},
                "ways": [{"id": "OSM/tram", "tags": {"railway": "tram", "tunnel": "yes", "layer": "-1"}, "pts": np.array([[0.0, 50], [100, 50]])}]}

    def test_a_blind_tram_axis_is_solved_on_its_own_heights(self):
        r = solve_window(self.tram_bore(195.0), BOX, quiet)
        self.assertEqual(r.status["DI/tram/0"]["status"], "fallback")
        self.assertIn("own surveyed heights", r.status["DI/tram/0"]["why"])
        self.assertTrue(r.ledger["OSM/tram"].startswith("FALLBACK"))
        self.assertLess(np.abs(running(r, "DI/tram/0", [20, 50, 80]) - 195).max(), 0.05)

    def test_a_blind_tram_axis_is_never_dropped_without_a_word(self):
        blind_alone(self, self.tram_bore(np.nan), "DI/tram/0")
        data = self.tram_bore(np.nan)
        for w in data["rails"] + data["ways"]:
            w["pts"] = w["pts"] - [0, 45, 0][:w["pts"].shape[1]]  # (in the margin, out of the box)
        r = solve_window(data, BOX, quiet)
        self.assertEqual(r.status["DI/tram/0"]["status"], "blind")
        self.assertEqual(r.blind[0][3], 0)
        self.assertTrue(r.ledger["OSM/tram"].startswith("UNRESOLVED"))

    def test_a_blind_axis_in_a_hall_is_left_out_only_if_it_is_service_track(self):
        """A depot hall's track is not drawn; a running line under a roof is refused (or falls back)."""
        hall = [{"kind": "building", "level": 0, "id": "area/hall", "rings": [np.array([[-5.0, 40], [105, 40], [105, 60], [-5, 60], [-5, 40]])]}]
        data = self.tram_bore(np.nan)
        data["areas"] = hall
        data["ways"][0]["tags"]["service"] = "yard"
        r = solve_window(data, BOX, quiet)
        self.assertEqual(r.status["DI/tram/0"]["status"], "not drawn")
        self.assertIn("depot hall", r.status["DI/tram/0"]["why"])
        data = self.tram_bore(np.nan)
        data["areas"] = hall
        blind_alone(self, data, "DI/tram/0")
        data = self.tram_bore(195.0)
        data["areas"] = hall
        r = solve_window(data, BOX, quiet)
        self.assertEqual(r.status["DI/tram/0"]["status"], "fallback")
        self.assertIn("running track under a roof", r.status["DI/tram/0"]["why"])

    def test_a_traced_stretch_is_the_stretch_its_support_is_set_on(self):
        """A bridge's end a hair short of a station: tracing and support take the same stations."""
        from terrain3.corridors import Corridor
        from terrain3.trace import trace
        import shapely
        c = Corridor("OSM/ramp", "road", shapely.LineString([(0, 50), (35, 50)]), ["OSM/ramp"])
        c.gaps = [(0.0, float(c.s[20]) - 5e-7, "deck")]
        lidar = Lidar({"x0": 0, "y0": 0, "z": np.full((101, 101), 200.0)})
        c.rough, c.support = lidar.at(c.at(c.s)), np.full(len(c.s), "ground", object)
        trace([c], {"lines": []}, lidar, shapely.Polygon(), shapely.Polygon(), shapely.Polygon())
        self.assertFalse(((c.support == "deck") & ~c.traced).any())
        self.assertTrue(c.traced[20])

    def test_service_track_that_loses_a_limit_is_a_fallback(self):
        """"unsurveyed" is no fault only while it keeps its grade and its room."""
        from terrain3.corridors import Corridor, fall
        import shapely
        c = Corridor("OSM/spur", "rail", shapely.LineString([(0, 0), (50, 0)]), ["OSM/spur"], status="unsurveyed", why="service track")
        fall(c, "no room under DI/main")
        self.assertEqual((c.status, c.why), ("fallback", "service track; no room under DI/main"))

    def test_the_report_counts_a_fallback_as_a_fault(self):
        from types import SimpleNamespace
        from terrain3_compare.area import report, totals
        at = {"length": 50.0, "at": [10.0, 50.0], "sources": []}
        r = SimpleNamespace(blind=[], mesh=SimpleNamespace(t=[]), status={
            "DI/low": {"status": "fallback", "mode": "rail", "kind": "track", "why": "no room", "inside": 40.0, **at},
            "DI/away": {"status": "fallback", "mode": "rail", "kind": "track", "why": "no room", "inside": 0.0, **at},
            "OSM/spur": {"status": "unsurveyed", "mode": "rail", "kind": "track", "why": "service track", "inside": 30.0, **at},
            "OSM/hall": {"status": "not drawn", "mode": None, "kind": "track", "why": "covered", "inside": 12.0, "length": 20.0, "at": [5.0, 5.0], "sources": []},
            "DI/gone": {"status": "blind", "mode": "tram", "kind": "track", "why": "too few heights", "inside": 5.0, **at}})
        rep = report({"ways": [], "rails": []}, [[0, 0, 100, 100]], r, {"routes": {}}, [])
        self.assertEqual((rep["status"], rep["clusters"]), ("faults", {"track": 1}))
        self.assertEqual(rep["routes"], {"fallback": {"routes": 2, "m": 40.0}, "unsurveyed": {"routes": 1, "m": 30.0}, "not drawn": {"routes": 1, "m": 12.0}})
        self.assertNotIn("DI/gone", {f["route"] for f in rep["features"]})  # (r.blind tells of it)
        self.assertEqual(totals([rep, rep])["routes"]["fallback"], {"routes": 4, "m": 80.0})

    HALL = [{"kind": "building", "level": 0, "id": "area/hall", "rings": [np.array([[-5.0, 40], [105, 40], [105, 60], [-5, 60], [-5, 40]])]}]

    def test_the_track_on_a_hall_axis_decides_not_the_sidings_beside_it(self):
        """Two service sidings 3.5 m either side of a running line don't make it a yard's."""
        for z in (np.nan, 195.0):
            data = self.tram_bore(z)
            data["areas"] = self.HALL
            data["ways"] += [{"id": f"OSM/siding{k}", "tags": {"railway": "tram", "service": "yard"}, "pts": np.array([[0.0, y], [100, y]])} for k, y in enumerate((46.5, 53.5))]
            if np.isnan(z):
                blind_alone(self, data, "DI/tram/0")  # (running track: never left undrawn without a word)
                continue
            r = solve_window(data, BOX, quiet)
            self.assertEqual(r.status["DI/tram/0"]["status"], "fallback")
            self.assertIn("running track under a roof", r.status["DI/tram/0"]["why"])
            for k in (0, 1):  # (the sidings: in the hall, not drawn, and told in metres)
                self.assertEqual(r.status[f"OSM/siding{k}"]["status"], "not drawn")
                self.assertGreater(r.status[f"OSM/siding{k}"]["length"], 90)

    def test_each_axis_carries_one_mapped_track(self):
        from terrain3.corridors import matched
        data = yard({"service": "siding"})
        data["rails"].append({"id": "DI/up", "mode": "rail", "pts": line(0, 34, 100, 34, 200, 201)})
        data["ways"].append({"id": "OSM/up", "tags": {"railway": "rail"}, "pts": np.array([[0.0, 34.4], [100, 34.4]])})
        m = matched(data)
        self.assertEqual(set(m["axes"]["DI/main"]), {"OSM/main"})
        self.assertEqual(set(m["axes"]["DI/up"]), {"OSM/up"})
        self.assertTrue(m["ways"]["OSM/main"][1].all() and m["ways"]["OSM/up"][1].all())
        # (A turnout: on the main line's axis while within its half width, then off it.)
        s, on = matched(yard({"service": "siding"}))["ways"]["OSM/spur"]
        self.assertTrue(on[:5].all())
        self.assertFalse(on[15:].any())

    def test_a_running_track_beside_a_surveyed_neighbour_is_not_solved_on_its_axis(self):
        """Double track 4 m apart, the second without an axis: off its axis, a fallback with the
        neighbour as its parallel witness, and told."""
        data = yard()
        data["ways"].append({"id": "OSM/second", "tags": {"railway": "rail"}, "pts": np.array([[0.0, 34], [100, 34]])})
        data["lidar"]["z"][31:38] += 3  # (no witness: the survey is)
        r = solve_window(data, BOX, quiet)
        self.assertEqual(r.ledger["OSM/main"], "solved on its surveyed axis")
        self.assertTrue(r.ledger["OSM/second"].startswith("FALLBACK"))
        self.assertIn("beside another track's axis", r.ledger["OSM/second"])
        self.assertEqual(r.status["OSM/second"]["status"], "fallback")
        self.assertIn("beside another track's axis", r.status["OSM/second"]["why"])
        self.assertLess(np.abs(running(r, "OSM/second", [20, 50, 80]) - [200.2, 200.5, 200.8]).max(), 0.05)

    def test_no_lidar_is_read_under_a_roof_at_any_length(self):
        """A surveyed tram axis, a street and running track off its axis, each partly in a
        survey building (the street and the track for less than SHORT): no LiDAR there."""
        import shapely
        def into(data, x0, x1, y0, y1):
            data["areas"] = list(data["areas"]) + [{"kind": "building", "level": 0, "id": f"area/b{len(data['areas'])}", "rings": [np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]], float)]}]
            return shapely.box(x0, y0, x1, y1)

        def under(r, rid, g):
            p = next(p for p in r.profiles if rid in p.c.sources)
            return [o for o in p.c.seen if o[4] == "ipr_lidar" and g.contains(shapely.Point(p.c.at(np.array([o[0]]))[0]))]
        y, x = np.mgrid[0:101, 0:101].astype(float)
        data = self.tram_bore(200.0)
        data["ways"][0]["tags"] = {"railway": "tram"}
        data["lidar"]["z"] = 200.0 + 0 * x
        data["ways"].append({"id": "OSM/street", "tags": {"highway": "residential"}, "pts": np.array([[0.0, 80], [100, 80]])})
        roof, passage = into(data, 40, 60, 45, 55), into(data, 48, 52, 75, 85)
        r = solve_window(data, BOX, quiet)
        self.assertFalse(under(r, "DI/tram/0", roof))
        self.assertFalse(under(r, "OSM/street", passage))
        self.assertTrue([o for p in r.profiles if "OSM/street" in p.c.sources for o in p.c.seen if o[4] == "ipr_lidar"])  # (and in the open it is)
        data = yard()
        data["ways"].append({"id": "OSM/moved", "tags": {"railway": "rail"}, "pts": np.array([[0.0, 38], [100, 38]])})
        data["rails"] = []  # (no axis: open ground tells, but not in the shed)
        shed = into(data, 48, 52, 35, 41)
        r = solve_window(data, BOX, quiet)
        self.assertEqual(r.status["OSM/moved"]["status"], "fallback")
        self.assertFalse(under(r, "OSM/moved", shed))

    def test_a_track_under_a_roof_with_no_height_of_its_own_there_is_told(self):
        """A surveyed tram axis with no heights, 40 m of it in a hall: LiDAR in the open tells
        the rest, nothing the hall's. A fallback, straight across it; not a quiet guess."""
        y, x = np.mgrid[0:101, 0:101].astype(float)
        data = self.tram_bore(np.nan)
        data["ways"][0]["tags"] = {"railway": "tram"}
        data["lidar"]["z"] = np.where((x > 30) & (x < 70), 203.0, 200.0)  # (what LiDAR has in the hall: no witness)
        data["areas"] = [{"kind": "building", "level": 0, "id": "area/hall", "rings": [np.array([[30.0, 40], [70, 40], [70, 60], [30, 60], [30, 40]])]}]
        r = solve_window(data, BOX, quiet)
        self.assertEqual(r.status["DI/tram/0"]["status"], "fallback")
        self.assertIn("under a roof", r.status["DI/tram/0"]["why"])
        self.assertLess(np.abs(running(r, "DI/tram/0", [40, 50, 60]) - 200).max(), 0.05)
        # (A depot's track, less than half of it in the hall: drawn the same way, told, no fault.)
        data["ways"][0]["tags"]["service"] = "yard"
        r = solve_window(data, BOX, quiet)
        self.assertEqual(r.status["DI/tram/0"]["status"], "unsurveyed")
        self.assertIn("under a roof", r.status["DI/tram/0"]["why"])

    def test_what_of_a_drawn_way_is_not_drawn_is_counted(self):
        import shapely
        from terrain3.build import status
        from terrain3.corridors import Corridor
        out = shapely.box(*BOX[0])
        c = Corridor("OSM/spur", "rail", shapely.LineString([(0, 50), (40, 50)]), ["OSM/spur"], status="unsurveyed", why="service track")
        v = status([c], [], {"OSM/spur": ("not drawn: service track, 30 m in a surveyed building", shapely.LineString([(40, 50), (70, 50)]))}, out)
        self.assertEqual(v["OSM/spur"]["status"], "unsurveyed")
        self.assertIn("in a surveyed building", v["OSM/spur"]["why"])
        self.assertEqual((v["OSM/spur (not drawn)"]["status"], v["OSM/spur (not drawn)"]["length"], v["OSM/spur (not drawn)"]["inside"]), ("not drawn", 30.0, 30.0))
        data = yard({"service": "yard"})
        data["areas"] = [{"kind": "building", "level": 0, "id": "area/hall", "rings": [np.array([[50.0, 30], [101, 30], [101, 101], [50, 101], [50, 30]])]}]
        r = solve_window(data, BOX, quiet)
        self.assertEqual(r.status["OSM/spur"]["status"], "unsurveyed")
        self.assertGreater(r.status["OSM/spur (not drawn)"]["length"], 50)

    def test_only_the_heightless_pieces_of_a_way_are_not_drawn(self):
        """A siding drawn in the open, then past a shed under a deck with no pin: only that
        piece (and the shed's) is not drawn."""
        import shapely
        from terrain3.corridors import Areas, classify, routes, unsurveyed
        data = yard({"service": "siding"})
        data["areas"] = [{"kind": "building", "level": 0, "id": "area/shed", "rings": [np.array([[55.0, 0], [65, 0], [65, 101], [55, 101], [55, 0]])]}]
        lidar, areas = Lidar(data["lidar"]), Areas(data)
        found, _ = routes(data)
        classify(found, data, lidar, areas)
        more, ledger, absent, lost = unsurveyed(found, data, lidar, shapely.box(64, 0, 101, 101), areas)
        self.assertEqual(len(more), 1)
        self.assertLess(more[0].line.bounds[2], 55.5)
        gone = absent["OSM/spur"][1]
        self.assertGreater(gone.bounds[0], 54.5)  # (not the piece that is drawn)
        self.assertTrue(ledger["OSM/spur"].startswith("unsurveyed"))
        self.assertIn("not drawn", ledger["OSM/spur"])

    def test_no_lidar_is_read_under_a_covered_street_of_any_class(self):
        """A street through a building passage or under its own cover, with no survey building
        there: LiDAR has the roof, and is not read."""
        import shapely
        for tags in ({"tunnel": "building_passage"}, {"covered": "yes"}, {"tunnel": "yes", "layer": "-1"}):
            z = lambda x, y: np.where((x > 45) & (x < 55) & (np.abs(y - 80) < 6), 203.0, 200.0)
            data = town(z, [("a", {"highway": "residential"}, [(0, 80), (45, 80)]), ("p", {"highway": "residential", **tags}, [(45, 80), (55, 80)]),
                            ("b", {"highway": "residential"}, [(55, 80), (100, 80)])])
            r = solve_window(data, BOX, quiet)
            p = next(p for p in r.profiles if "OSM/p" in p.c.sources)
            roof = shapely.box(45, 74, 55, 86)
            self.assertFalse([o for o in p.c.seen if o[4] == "ipr_lidar" and roof.contains(shapely.Point(p.c.at(np.array([o[0]]))[0]))], tags)
            self.assertTrue([o for o in p.c.seen if o[4] == "ipr_lidar"], tags)  # (and in the open it is)

    def test_no_lidar_is_read_under_mapped_track_cover_of_any_class_off_its_axis(self):
        """The mapped track 3 m off its surveyed axis, through a passage, a covered stretch or a
        tunnel: LiDAR there has the roof, and is not read, whatever the class."""
        import shapely
        for tags in ({"tunnel": "building_passage"}, {"tunnel": "covered"}, {"tunnel": "yes", "layer": "-1"}, {"covered": "yes"}):
            data = self.tram_bore(200.0)
            y, x = np.mgrid[0:101, 0:101].astype(float)
            data["lidar"]["z"] = np.where((x > 40) & (x < 60) & (np.abs(y - 51.5) < 6), 203.0, 200.0)
            data["ways"] = [{"id": "OSM/w", "tags": {"railway": "tram"}, "pts": np.array([[0.0, 50], [40, 50]])},
                            {"id": "OSM/c", "tags": {"railway": "tram", **tags}, "pts": np.array([[40.0, 53], [60, 53]])},
                            {"id": "OSM/e", "tags": {"railway": "tram"}, "pts": np.array([[60.0, 50], [100, 50]])}]
            r = solve_window(data, BOX, quiet)
            p = next(p for p in r.profiles if "DI/tram/0" in p.c.sources)
            roof = shapely.box(41, 40, 59, 60)
            self.assertFalse([o for o in p.c.seen if o[4] == "ipr_lidar" and roof.contains(shapely.Point(p.c.at(np.array([o[0]]))[0]))], tags)
            self.assertTrue([o for o in p.c.seen if o[4] == "ipr_lidar"], tags)
            self.assertLess(np.abs(running(r, "DI/tram/0", [45, 50, 55]) - 200).max(), 0.05, tags)

    def test_another_ways_tunnel_is_no_roof(self):
        """A road tunnel a metre beside a street's axis and a railway tunnel a metre beside a
        tram's, both a level down: LiDAR is the street's and the tram's own, and is read."""
        import shapely
        y, x = np.mgrid[0:101, 0:101].astype(float)
        data = self.tram_bore(200.0)
        data["ways"][0]["tags"] = {"railway": "tram"}
        data["lidar"]["z"] = 200.0 + 0 * x
        data["ways"] += [{"id": "OSM/street", "tags": {"highway": "residential"}, "pts": np.array([[0.0, 80], [100, 80]])},
                         {"id": "OSM/in", "tags": {"highway": "primary"}, "pts": np.array([[0.0, 95], [20, 81]])},
                         {"id": "OSM/deep", "tags": {"highway": "primary", "tunnel": "yes", "layer": "-1"}, "pts": np.array([[20.0, 81], [80, 81]])},
                         {"id": "OSM/out", "tags": {"highway": "primary"}, "pts": np.array([[80.0, 81], [100, 95]])},
                         {"id": "OSM/bore", "tags": {"railway": "rail", "tunnel": "yes", "layer": "-1"}, "pts": np.array([[0.0, 51], [100, 51]])}]
        data["rails"].append({"id": "DI/rail", "mode": "rail", "pts": line(0, 51, 100, 51, 192.0)})
        r = solve_window(data, BOX, quiet)
        for rid, y0 in (("OSM/street", 80), ("DI/tram/0", 50)):
            p = next(p for p in r.profiles if rid in p.c.sources)
            over = shapely.box(25, y0 - 3, 75, y0 + 3)
            self.assertTrue([o for o in p.c.seen if o[4] == "ipr_lidar" and over.contains(shapely.Point(p.c.at(np.array([o[0]]))[0]))], rid)

    def test_cover_ends_where_its_way_ends(self):
        """A tram axis without heights of its own through a mapped tunnel: past the portals is
        the open, read as such; no stretch of it is a roof no height tells."""
        data = self.tram_bore(np.nan)
        y, x = np.mgrid[0:101, 0:101].astype(float)
        data["lidar"]["z"] = np.where((x > 40) & (x < 60), 207.0, 200.0)
        data["ways"] = [{"id": "OSM/w", "tags": {"railway": "tram"}, "pts": np.array([[0.0, 50], [40, 50]])},
                        {"id": "OSM/bore", "tags": {"railway": "tram", "tunnel": "yes", "layer": "-1"}, "pts": np.array([[40.0, 50], [60, 50]])},
                        {"id": "OSM/e", "tags": {"railway": "tram"}, "pts": np.array([[60.0, 50], [100, 50]])}]
        r = solve_window(data, BOX, quiet)
        self.assertNotEqual(r.status.get("DI/tram/0", {}).get("status"), "fallback", r.status.get("DI/tram/0"))
        self.assertLess(np.abs(running(r, "DI/tram/0", [30, 50, 70]) - 200).max(), 0.05)

    def test_the_ends_of_a_tunnel_take_no_height_under_a_roof(self):
        """A street into a tunnel through 8 m of survey building, where LiDAR has the roof 3 m
        up: the bore's end is the street's height outside, not the roof's."""
        z = lambda x, y: np.where(np.abs(y - 50) < 5, np.where((x > 35) & (x < 65), 207.0, np.where((x > 27) & (x <= 35), 203.0, 200.0)), 200.0)
        way = lambda i, a, b, **t: (i, {"highway": "service", **t}, [(a, 50), (b, 50)])
        data = town(z, [way("in", 0, 35), way("bore", 35, 65, tunnel="yes", layer="-1"), way("out", 65, 100)],
                    [("road", 0, BOXED(0, 35)), ("road", 0, BOXED(65, 100)), ("building", 0, BOXED(27, 35, 44, 56))])
        r = solve_window(data, BOX, quiet)
        p = next(p for p in r.profiles if "OSM/bore" in p.c.sources)
        s = p.c.locate(np.array([[36.0, 50], [50, 50], [64, 50]]))[0]
        self.assertLess(np.abs(p.running(s) - 200).max(), 0.1)

    def test_a_fault_of_traces_is_not_made_no_fault_by_the_roof_rule(self):
        """A depot's surveyed track partly in a hall is drawn straight across it as no fault,
        unless it is a fallback already (here, as trace.py makes one): then it stays one."""
        from unittest import mock
        import terrain3.evidence as B  # (the stage that calls trace)
        from terrain3.corridors import fall
        y, x = np.mgrid[0:101, 0:101].astype(float)
        data = self.tram_bore(np.nan)
        data["ways"][0]["tags"] = {"railway": "tram", "service": "yard"}
        data["lidar"]["z"] = np.where((x > 30) & (x < 70), 203.0, 200.0)
        data["areas"] = [{"kind": "building", "level": 0, "id": "area/hall", "rings": [np.array([[30.0, 40], [70, 40], [70, 60], [30, 60], [30, 40]])]}]
        real = B.trace

        def faulty(found, *a, **k):
            told = real(found, *a, **k)
            for c in found:
                if c.id == "DI/tram/0":
                    fall(c, "a fault of trace's")
            return told
        with mock.patch.object(B, "trace", faulty):
            r = solve_window(data, BOX, quiet)
        v = r.status["DI/tram/0"]
        self.assertEqual(v["status"], "fallback")
        self.assertIn("a fault of trace's", v["why"])
        self.assertIn("under a roof", v["why"])
        self.assertEqual(solve_window(data, BOX, quiet).status["DI/tram/0"]["status"], "unsurveyed")  # (without it: no fault)

    def test_service_track_through_a_short_shed_is_told_where_it_is_not_drawn(self):
        """A siding through a 4 m shed, and through two sheds 3 m apart: what is in the sheds,
        and the open piece too short to draw between them, is told as not drawn, in metres."""
        import shapely
        from terrain3.corridors import Areas, classify, routes, unsurveyed
        shed = lambda x0, x1: {"kind": "building", "level": 0, "id": f"area/shed{x0}", "rings": [np.array([[x0, 0], [x1, 0], [x1, 101], [x0, 101], [x0, 0]], float)]}
        spur = shapely.LineString([(40, 34), (100, 60)])
        k = spur.length / 60  # (metres of the spur a metre east)
        for sheds, inside, between in (([(70, 74)], 4 * k, 0.0), ([(60, 64), (67, 71)], 8 * k, 3 * k)):
            data = yard({"service": "siding"})
            data["areas"] = [shed(*s) for s in sheds]
            lidar, areas = Lidar(data["lidar"]), Areas(data)
            found, _ = routes(data)
            classify(found, data, lidar, areas)
            more, ledger, absent, lost = unsurveyed(found, data, lidar, shapely.Polygon(), areas)
            why, gone = absent["OSM/spur"]
            self.assertIn(f"{inside:.0f} m in a surveyed building", why)
            self.assertAlmostEqual(gone.length, inside + between, delta=0.1)
            if between:
                self.assertIn(f"{between:.0f} m in the open between", why)
            self.assertIn("not drawn", ledger["OSM/spur"])
            r = solve_window(data, BOX, quiet)
            self.assertEqual(r.status["OSM/spur"]["status"], "unsurveyed")
            self.assertAlmostEqual(r.status["OSM/spur (not drawn)"]["length"], inside + between, delta=0.2)

    def branch(self, z):
        """Railway axes (0, 30)-(40, 30) and (60, 40)-(100, 40) with heights, joined by one
        that turns off both, its heights `z`."""
        y, x = np.mgrid[0:101, 0:101].astype(float)
        rails = [{"id": "DI/a", "mode": "rail", "pts": line(0, 30, 40, 30, 200, 200.4)}, {"id": "DI/b", "mode": "rail", "pts": line(40, 30, 60, 40, z, step=5.0)},
                 {"id": "DI/c", "mode": "rail", "pts": line(60, 40, 100, 40, 200.6, 201)}]
        return {"rails": rails, "lines": [], "areas": [], "ways": [], "lidar": {"x0": 0, "y0": 0, "z": 200 + 0.01 * x}, "manifest": {}}

    def test_a_railway_axis_without_heights_is_refused_on_its_own(self):
        r = solve_window(self.branch(np.nan), BOX, quiet)
        self.assertEqual(r.status["DI/b"]["status"], "fallback")
        self.assertIn("a railway without surveyed heights", r.status["DI/b"]["why"])
        self.assertLess(np.abs(running(r, "DI/b", [0.0, 22.36]) - [200.4, 200.6]).max(), 0.05)
        data = self.branch(np.nan)
        data["rails"] = [data["rails"][1]]  # (nothing it meets tells: blind)
        blind_alone(self, copy.deepcopy(data), "DI/b")
        data["rails"][0]["pts"] = data["rails"][0]["pts"] - [0, 36, 0]  # (out of the box: told, its window solved)
        r = solve_window(data, BOX, quiet)
        self.assertEqual(r.status["DI/b"]["status"], "blind")

    def test_a_bore_end_takes_no_height_from_a_line_over_it(self):
        """A running track in a tunnel that ends 3 m from an open surface line it doesn't
        leave: not pinned to it (refused here, nothing else tells), while one that leaves the
        line at grade is (test_running_track_in_a_tunnel_..._as_a_fallback)."""
        data = yard()
        data["ways"].append({"id": "OSM/bore", "tags": {"railway": "rail", "tunnel": "yes", "layer": "-1"}, "pts": np.array([[50.0, 33], [50, 95]])})
        blind_alone(self, data, "OSM/bore")


def blind_alone(test, data, rid):
    """A route the build cannot place is refused on its own, track or street (owner, 23
    December: D7): told blind, with its metres inside, a fault in the report, and the window
    solved without it."""
    from terrain3_compare.area import report
    r = solve_window(data, BOX, quiet)
    test.assertEqual(r.status[rid]["status"], "blind", rid)
    test.assertGreater(r.status[rid]["inside"], 0, rid)
    test.assertTrue(any(b[0] == rid for b in r.blind), rid)
    test.assertFalse([p for p in r.profiles if p.c.id.split("@")[0] == rid])
    m = Mesh(r.mesh.t, r.mesh.owner)
    j = judge(data, BOX, m, m)
    rep = report(data, BOX, r, j, [p for p in j["problems"] if p.mesh != "render"])
    test.assertEqual(rep["status"], "faults", rid)
    test.assertGreater(rep["blind"]["m"], 0, rid)
    # (Where the checker has no height for it either, that is told once, and it is not ridden
    # at nought: no floor is "280 m from the running line".)
    mine = [p for p in j["problems"] if p.route.split("#")[0] == rid]
    test.assertFalse([p for p in mine if abs(p.at[2] if len(p.at) > 2 else 0) < 1 and p.check != "evidence"], rid)
    return r


def evidence(data):
    """The evidence stage of `solve_window`, on its own: (corridors, blind, the unsurveyed
    ledger, what is not drawn, refused tracks, the cover)."""
    import shapely
    import terrain3.corridors as C
    from terrain3.trace import trace
    lidar, areas = Lidar(data["lidar"]), C.Areas(data)
    data, _ = C.grounded(dict(data), lidar)
    areas = C.Areas(data)
    found, _ = C.routes(data)
    match = C.matched(data)
    cover = C.Cover(data, areas, match, lidar)
    C.classify(found, data, lidar, areas, cover)
    over = shapely.union_all([areas.union("aloft", 1), areas.union("rail", 1)]).buffer(1.5)
    C.hidden(found, lidar, over, cover)
    trace(found, data, lidar, over, areas.union("aloft", 1), areas.union("road", 0), cover)
    blind = C.observe(found, data, lidar, areas, match, cover)
    more, ledger, absent, lost = C.unsurveyed(found, data, lidar, over, areas, match, cover)
    return found + more, blind, ledger, absent, lost, cover


def house(x0, x1, y0, y1, n=0):
    return {"kind": "building", "level": 0, "id": f"area/house{n}", "rings": [np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]], float)]}


class Cover(unittest.TestCase):
    """LiDAR is never read as a height under a roof: not as an observation, nor as an end, a
    pin, a witness, a stretch's evidence or the height a straight stretch starts from."""

    def under(self, found, cover, heights=("ipr_lidar",)):
        """The observations of LiDAR's own heights that lie under their corridor's cover."""
        out = []
        for c in found:
            for o in c.seen:
                if o[4] in heights and cover.at(c, c.at(np.array([o[0]])))[0]:
                    out.append((c.id, o))
        return out

    def test_a_street_takes_no_end_from_a_neighbour_under_a_roof(self):
        """A short street that only a crossing street can tell, where they meet in a building
        whose roof LiDAR has: the end is not the roof's. Its other end, in the open on another
        street, is."""
        roof = lambda x, y: np.where((x > 40) & (x < 60) & (y > 44) & (y < 56), 203.0, 200.0)
        for far, told in ((55, False), (60, True)):
            data = town(roof, [("a", {"highway": "residential"}, [(0, 50), (100, 50)]), ("b", {"highway": "residential"}, [(50, 50), (50, far)]),
                               ("c", {"highway": "residential"}, [(0, 60), (100, 60)])])
            data["areas"] = [house(40, 60, 44, 56)]
            found, blind, *_ = evidence(data)
            b = next(c for c in found + blind if "OSM/b" in c.sources)
            self.assertFalse([o for o in b.seen if o[2] > 201], b.seen)
            self.assertEqual(any(c is b for c in blind), not told)
            if told:
                self.assertTrue([o for o in b.seen if o[4] == "end on " + next(c.id for c in found if "OSM/c" in c.sources)])

    def test_three_covered_aisles_that_meet_under_one_canopy_read_no_lidar_there(self):
        """Three covered streets meet at one point under one canopy, each going on into the
        open at its other end: the canopy is over where they meet, ends and edges included."""
        canopy = lambda x, y: np.where(((np.abs(y - 50) <= 3) & (x >= 19) & (x <= 81)) | ((np.abs(x - 50) <= 3) & (y >= 50) & (y <= 81)), 203.0, 200.0)
        covered = {"highway": "service", "covered": "yes"}
        data = town(canopy, [("w", covered, [(20, 50), (50, 50)]), ("e", covered, [(50, 50), (80, 50)]), ("n", covered, [(50, 80), (50, 50)]),
                             ("ow", {"highway": "service"}, [(0, 50), (20, 50)]), ("oe", {"highway": "service"}, [(80, 50), (100, 50)]),
                             ("on", {"highway": "service"}, [(50, 80), (50, 100)])])
        found, blind, *_, cover = evidence(data)
        self.assertFalse(self.under(found + blind, cover))
        self.assertFalse([(c.id, o) for c in found + blind for o in c.seen if o[4] == "ipr_lidar" and o[2] > 200.01])
        # (Where they meet is under the canopy for each of them, and the open ways' ends are portals.)
        for c in found:
            if set(c.sources) & {"OSM/w", "OSM/e", "OSM/n"}:
                self.assertTrue(cover.at(c, [[50.0, 50.0]])[0], c.id)
            if set(c.sources) & {"OSM/ow", "OSM/oe", "OSM/on"}:
                self.assertTrue([o for o in c.seen if o[4] == "ipr_lidar"], c.id)

    def test_a_covered_way_with_no_open_way_beyond_its_end_is_covered_past_it(self):
        """A covered street that stops under its roof: its end is under it, as LiDAR there is
        the roof's. Where an open street goes on from its end, that end is a portal."""
        import shapely
        import terrain3.corridors as C
        for beyond, shut in ((False, True), (True, False)):
            ways = [("in", {"highway": "service"}, [(0, 50), (40, 50)]), ("hall", {"highway": "service", "covered": "yes"}, [(40, 50), (60, 50)])]
            if beyond:
                ways.append(("out", {"highway": "service"}, [(60, 50), (100, 50)]))
            data = town(lambda x, y: 200.0 + 0 * x, ways)
            cover = C.Cover(data, C.Areas(data), C.matched(data))
            c = C.Corridor("x", "road", shapely.LineString([(0, 50), (100, 50)]), ["OSM/hall"])
            self.assertEqual(bool(cover.at(c, [[61.0, 50.0]])[0]), shut, beyond)
            self.assertTrue(cover.at(c, [[60.0, 50.0]])[0], beyond)  # (on its edge is under it)
            self.assertFalse(cover.at(c, [[39.0, 50.0]])[0], beyond)

    def test_a_covered_way_ending_on_a_street_ends_at_a_portal_only_at_one_of_its_nodes(self):
        """A covered passage, open at neither end of its own, ends on a street: where the street
        has a node there it goes on from the passage (a portal), and the passage's end is as high
        as the street. Where the street only passes by, the end is under the passage's roof, and
        the street's LiDAR there is no height of the passage's: nothing tells it (blind)."""
        roof = lambda x, y: np.where((np.abs(x - 50) < 3) & (y > 50.5) & (y < 81), 203.0, 200.0)
        for node, told in (([(0, 50), (50, 50), (100, 50)], True), ([(0, 50), (100, 50)], False)):
            data = town(roof, [("a", {"highway": "residential"}, node), ("p", {"highway": "service", "covered": "yes"}, [(50, 50), (50, 80)])])
            found, blind, *_ = evidence(data)
            p = next(c for c in found + blind if "OSM/p" in c.sources)
            self.assertFalse([o for o in p.seen if o[2] > 200.01], p.seen)
            self.assertEqual(any(c is p for c in blind), not told, p.seen)
            if told:
                self.assertTrue([o for o in p.seen if o[4] == "end on OSM/a" and abs(o[2] - 200) < 0.01], p.seen)

    def test_short_mapped_tracks_with_no_axis_are_never_solved_on_one(self):
        """Two whole sidings of 4 m and 4.5 m, one after the other, no axis near: chained, drawn
        as service track. One of 3 m on its own: not drawn, told in metres. Running track of
        3 m: a fallback. None is told solved on its surveyed axis."""
        data = yard()
        data["ways"] += [{"id": "OSM/s1", "tags": {"railway": "rail", "service": "siding"}, "pts": np.array([[60.0, 70], [64, 70]])},
                         {"id": "OSM/s2", "tags": {"railway": "rail", "service": "siding"}, "pts": np.array([[64.0, 70], [68.5, 70]])},
                         {"id": "OSM/lone", "tags": {"railway": "rail", "service": "siding"}, "pts": np.array([[20.0, 80], [23, 80]])},
                         {"id": "OSM/run", "tags": {"railway": "rail"}, "pts": np.array([[80.0, 85], [83, 85]])}]
        found, blind, ledger, absent, lost, cover = evidence(data)
        for w in ("OSM/s1", "OSM/s2", "OSM/lone", "OSM/run"):
            self.assertFalse(ledger[w].startswith("solved"), (w, ledger[w]))
        drawn = [c for c in found if {"OSM/s1", "OSM/s2"} & set(c.sources)]
        self.assertAlmostEqual(sum(c.line.length for c in drawn), 8.5, delta=0.1)
        self.assertTrue(all(c.status == "unsurveyed" for c in drawn))
        self.assertIn("not drawn", absent["OSM/lone"][0])
        self.assertAlmostEqual(absent["OSM/lone"][1].length, 3.0, delta=0.05)
        self.assertTrue(ledger["OSM/lone"].startswith("not drawn"))
        self.assertFalse([c for c in found if "OSM/lone" in c.sources])
        run = [c for c in found + lost if "OSM/run" in c.sources]
        self.assertTrue(run and all(c.status == "fallback" for c in run))
        self.assertTrue(ledger["OSM/run"].startswith("FALLBACK"))
        r = solve_window(data, BOX, quiet)
        self.assertEqual(r.status["OSM/lone"]["status"], "not drawn")
        self.assertAlmostEqual(r.status["OSM/lone"]["length"], 3.0, delta=0.05)
        self.assertEqual(r.status["OSM/run"]["status"], "fallback")

    def test_a_short_spur_beside_a_covered_way_reads_nothing_under_the_hall(self):
        """A covered yard track with no axis, a 3 m siding and a long one in the open beside it,
        within OFF: the hall covers them as it covers surveyed track there. The hall's track
        and the short siding are not drawn, in metres; the long one reads only open ground."""
        hall = lambda x, y: np.where((x > 38) & (x < 92) & (y > 56) & (y < 64), 203.0, 200.0)
        y, x = np.mgrid[0:101, 0:101].astype(float)
        data = yard()
        data["lidar"]["z"] = hall(x, y)
        data["ways"] += [{"id": "OSM/hall", "tags": {"railway": "rail", "service": "yard", "covered": "yes"}, "pts": np.array([[40.0, 60], [90, 60]])},
                         {"id": "OSM/spur", "tags": {"railway": "rail", "service": "siding"}, "pts": np.array([[60.0, 63], [63, 63]])},
                         {"id": "OSM/long", "tags": {"railway": "rail", "service": "siding"}, "pts": np.array([[0.0, 64], [100, 64]])}]
        found, blind, ledger, absent, lost, cover = evidence(data)
        self.assertFalse(self.under(found + lost, cover))
        self.assertFalse([(c.id, o) for c in found + lost for o in c.seen if o[4] == "ipr_lidar" and o[2] > 200.01])
        for w, metres in (("OSM/hall", 50.0), ("OSM/spur", 3.0)):
            self.assertTrue(ledger[w].startswith("not drawn"), (w, ledger[w]))
            self.assertAlmostEqual(absent[w][1].length, metres, delta=0.05)
        long_ = [c for c in found if "OSM/long" in c.sources]
        self.assertTrue([o for c in long_ for o in c.seen if o[4] == "ipr_lidar"])

    def test_track_with_no_axis_takes_no_pin_or_witness_from_an_axis_under_a_roof(self):
        """A surveyed tram axis through a building whose roof LiDAR has; running track 8 m beside
        it, and a siding that leaves it in the building: neither takes the roof as the axis's
        height (the axis's height before the fit is LiDAR's there)."""
        roof = lambda x, y: np.where((x > 40) & (x < 60) & (y > 44) & (y < 56), 203.0, 200.0)
        y, x = np.mgrid[0:101, 0:101].astype(float)
        data = {"rails": [{"id": "DI/tram/0", "mode": "tram", "pts": line(0, 50, 100, 50, 200.0)}], "lines": [], "manifest": {},
                "areas": [house(40, 60, 44, 56)], "lidar": {"x0": 0, "y0": 0, "z": roof(x, y)},
                "ways": [{"id": "OSM/on", "tags": {"railway": "tram"}, "pts": np.array([[0.0, 50], [100, 50]])},
                         {"id": "OSM/moved", "tags": {"railway": "tram"}, "pts": np.array([[0.0, 58], [100, 58]])},
                         {"id": "OSM/spur", "tags": {"railway": "tram", "service": "siding"}, "pts": np.array([[50.0, 51.5], [52, 54], [60, 90]])}]}
        found, blind, ledger, absent, lost, cover = evidence(data)
        taken = [(c.id, o) for c in found + lost if c.sources[0].startswith("OSM/") for o in c.seen if o[2] > 200.01]
        self.assertFalse(taken)
        self.assertTrue([o for c in found if "OSM/moved" in c.sources for o in c.seen if o[4] == "DI/tram/0"])  # (in the open it is)

    def test_a_ramp_takes_no_embankment_in_a_building(self):
        """A ramp with no surveyed deck climbs from 200 to 206; under its first 20 m is a
        building whose roof rises as an embankment would. The ramp is not the roof; nor, in
        the open, is it the bare earth that rises as an embankment would: a mapped bridge is a
        deck along its whole length (owner, 23 December: E1). A bridge is a deck, never a roof
        street (D4)."""
        ground = lambda x, y: np.where(x < 80, np.where((x > 21) & (x < 40), 200 + 0.15 * (x - 20), 200.0), 206.0)
        data = ramp()
        del data["ways"][1]["tags"]["layer"]
        y, x = np.mgrid[0:101, 0:101].astype(float)
        data["lidar"]["z"] = ground(x, y)
        bare = solve_window(copy.deepcopy(data), BOX, quiet)
        data["areas"].append(house(21, 40, 44, 56, 9))
        r = solve_window(copy.deepcopy(data), BOX, quiet)
        import shapely
        at = lambda r: next(p.running(p.c.locate(np.array([[35.0, 50]]))[0])[0] for p in r.profiles if p.c.line.distance(shapely.Point(35, 50)) < 0.1)
        self.assertGreater(abs(float(at(bare)) - 202.25), 0.3)  # (in the open: no embankment either)
        self.assertGreater(abs(float(at(r)) - 202.25), 0.3)
        data["ways"][1]["tags"]["layer"] = "1"
        self.assertGreater(abs(float(at(solve_window(copy.deepcopy(data), BOX, quiet))) - 202.25), 0.3)  # (a bridge at layer 1)

    def test_a_deck_no_edge_tells_starts_from_no_roof(self):
        """A bridge whose surveyed deck has no edges, beside a building over the street whose
        roof LiDAR has: straight across it from the heights off it, not the roof's."""
        roof = lambda x, y: np.where((x > 37) & (x < 45) & (np.abs(y - 50) < 6), 200.6, 200.0)  # (a low roof: no step LiDAR smears)
        data = town(roof, [("in", {"highway": "residential"}, [(0, 50), (45, 50)]), ("deck", {"highway": "residential", "bridge": "yes", "layer": "1"}, [(45, 50), (55, 50)]),
                           ("out", {"highway": "residential"}, [(55, 50), (100, 50)])],
                    [("road", 1, BOXED(45, 55, 46, 54))])
        data["areas"].append(house(37, 45, 44, 56))
        found, blind, *_ = evidence(data)
        c = next(c for c in found if "OSM/deck" in c.sources)
        self.assertIn("straight between the heights it has off it", c.why)
        self.assertFalse([o for o in c.seen if o[2] > 200.01], c.seen)
        self.assertLess(np.abs(c.rough[c.support == "deck"] - 200).max(), 0.01)



def raised(data, box, dz):
    """`data` with LiDAR moved by `dz` inside `box` (x0, x1, y0, y1)."""
    data = copy.deepcopy(data)
    y, x = np.mgrid[0:data["lidar"]["z"].shape[0], 0:data["lidar"]["z"].shape[1]].astype(float)
    x0, x1, y0, y1 = box
    data["lidar"]["z"] = np.where((x > x0) & (x < x1) & (y > y0) & (y < y1), data["lidar"]["z"] + dz, data["lidar"]["z"])
    return data


def lidar_seen(r, rid, g):
    """A route's observations of LiDAR's own heights inside `g`."""
    import shapely
    return [o for p in r.profiles if rid in p.c.sources for o in p.c.seen if o[4] == "ipr_lidar" and g.intersects(shapely.Point(p.c.at(np.array([o[0]]))[0]))]


class Classifiers(unittest.TestCase):
    """LiDAR under cover tells nothing: not a height, nor what carries a route, which edges are
    its own, whether a surface is the ground's, or whether two routes are one surface. The
    survey and the map do. (Owner, 23 December.)"""

    def same(self, a, b, tol=1e-6):
        """Two solves of a window give the same running heights everywhere."""
        A, B = ({p.c.id: p for p in r.profiles} for r in (a, b))
        self.assertEqual(set(A), set(B))
        for k in A:
            self.assertLess(np.abs(A[k].running(A[k].c.s) - B[k].running(A[k].c.s)).max(initial=0), tol, k)

    def test_which_edges_in_a_bore_are_its_own_is_not_told_by_lidar(self):
        """A street in a tunnel whose floor the survey has (at 199) and the surface over it (at
        207): the floor's edges are its own, whatever LiDAR has over the bore."""
        edges = [("transport edge", "1", 0, (38, y, 62, y, 199.24, 198.76)) for y in (48.5, 51.5)] + [("transport edge", "1", 0, (38, y, 62, y, 207.0)) for y in (46, 54)]
        data = bored()
        data["lines"] = town(lambda x, y: 0 * x, [], lines=edges)["lines"]
        base = solve_window(copy.deepcopy(data), BOX, quiet)
        self.assertLess(np.abs(running(base, "OSM/bore", [45, 50, 55]) - [199.1, 199, 198.9]).max(), 0.15)
        for dz in (0.3, -6.0):
            self.same(base, solve_window(raised(data, (37, 63, 46, 54), dz), BOX, quiet))

    def test_a_tunnels_mouth_is_where_the_map_has_it_not_where_lidar_has_a_roof(self):
        """The stations of a bore that LiDAR saw no roof over near its mouth are still in it."""
        from terrain3.corridors import routes
        data = bored()
        y, x = np.mgrid[0:101, 0:101].astype(float)
        data["lidar"]["z"] = np.where((np.abs(y - 50) < 5) & ((x < 38) | (x > 62)), 200 - 0.02 * x, 207.0)  # (the roof seen 3 m short)
        found, *_ = evidence(data)
        c = next(c for c in found if "OSM/bore" in c.sources)
        s = c.locate(np.array([[36.0, 50], [64, 50]]))[0]
        self.assertTrue((c.support[np.round(s).astype(int)] == "covered").all())

    def test_a_railway_in_a_building_is_on_the_floor_and_in_its_tunnel_covered_whatever_lidar_has(self):
        """A surveyed railway through a survey building and then its own mapped tunnel: on the
        floor in the one and covered in the other, whatever LiDAR has there (the roof, or the
        floor); covered in the building too where the survey has a surface over it."""
        from terrain3.corridors import Areas, Cover, classify, matched, routes
        for roof in (200.0, 203.0, 210.0):
            data = yard()
            y, x = np.mgrid[0:101, 0:101].astype(float)
            data["areas"] = [house(40, 60, 24, 36)]
            data["ways"][0]["pts"] = np.array([[0.0, 30], [75, 30]])
            data["ways"] += [{"id": "OSM/bore", "tags": {"railway": "rail", "tunnel": "yes"}, "pts": np.array([[75.0, 30], [90, 30]])},
                             {"id": "OSM/after", "tags": {"railway": "rail"}, "pts": np.array([[90.0, 30], [100, 30]])}]
            data["lidar"]["z"] = np.where(((x > 40) & (x < 60) | (x > 75) & (x < 90)) & (np.abs(y - 30) < 6), roof, data["lidar"]["z"])
            lidar, areas = Lidar(data["lidar"]), Areas(data)
            found, _ = routes(data)
            classify(found, data, lidar, areas, Cover(data, areas, matched(data), lidar))
            c = found[0]
            self.assertTrue((c.support[41:60] == "ground").all(), roof)
            self.assertTrue((c.support[76:90] == "covered").all(), roof)
            self.assertTrue((c.support[5:35] == "ground").all(), roof)
            data["areas"].append({"id": "area/over", "kind": "road", "level": 1, "rings": [np.array([[44.0, 20], [56, 20], [56, 40], [44, 40]])]})
            found, _ = routes(data)
            areas = Areas(data)
            classify(found, data, lidar, areas, Cover(data, areas, matched(data), lidar))
            self.assertTrue((found[0].support[45:56] == "covered").all(), roof)
            self.assertTrue((found[0].support[41:43] == "ground").all(), roof)

    def test_an_upper_surface_over_a_building_is_its_roof_unless_the_survey_has_traffic_under_it(self):
        """A level-1 road surface over a building: LiDAR has the roof there, and says nothing.
        The survey does: the roof is the ground's level for what is on it, unless a surface for
        traffic lies under it, or the map has a street under cover through it, which makes it a
        deck. A street mapped on the roof (layer 1) reads the roof's LiDAR as its own (O2), but
        LiDAR never says whether the surface is ground (owner, 23 December: D1)."""
        from terrain3.corridors import grounded
        edges = [("transport edge", "1", 1, (0, y, 100, y, 206)) for y in (46, 54)]
        top = lambda out: {a["level"] for a in out["areas"] if a["id"].startswith("area/0")}
        for lidar_z in (206.0, 200.0):
            for under, level in (([], {0}), ([("road", 0, BOXED(0, 100, 47, 53))], {1})):
                data = town(lambda x, y: np.full_like(x, lidar_z), [], [("road", 1, BOXED(0, 100)), ("building", 0, BOXED(-1, 101, 40, 60)), *under], edges)
                self.assertEqual(top(grounded(data, Lidar(data["lidar"]))[0]), level, (lidar_z, under))
        # (A street mapped on the roof: still the survey's call, whatever LiDAR has.)
        for lidar_z in (206.0, 200.0):
            data = town(lambda x, y: np.full_like(x, lidar_z), [("top", {"highway": "service", "layer": "1"}, [(0, 50), (100, 50)])],
                        [("road", 1, BOXED(0, 100)), ("building", 0, BOXED(-1, 101, 40, 60)), ("road", 0, BOXED(0, 100, 47, 53))], edges)
            self.assertEqual(top(grounded(data, Lidar(data["lidar"]))[0]), {1}, lidar_z)
        # (A street the map has under cover through the building, under the surface: a deck.)
        for lidar_z in (206.0, 200.0):
            data = town(lambda x, y: np.full_like(x, lidar_z), [("hall", {"highway": "service", "covered": "yes"}, [(0, 50), (100, 50)])],
                        [("road", 1, BOXED(0, 100)), ("building", 0, BOXED(-1, 101, 40, 60))], edges)
            self.assertEqual(top(grounded(data, Lidar(data["lidar"]))[0]), {1}, lidar_z)
        # (Nor only covered: a street the map has through the building at the ground's level,
        # with no roof street on it, is the building's own traffic under the surface. A deck.)
        for street in ({"highway": "service", "service": "parking_aisle", "level": "0"}, {"highway": "service"}):
            data = town(lambda x, y: np.full_like(x, 206.0), [("aisle", street, [(0, 50), (100, 50)])],
                        [("road", 1, BOXED(0, 100)), ("building", 0, BOXED(-1, 101, 40, 60))], edges)
            self.assertEqual(top(grounded(data, Lidar(data["lidar"]))[0]), {1}, street)

    def test_streets_beside_each_other_in_a_building_are_told_apart_without_lidar(self):
        """Two streets 3 m apart through a building, with LiDAR on the roof: what they are to
        each other (one surface or not, which is over the other) and how high they run are the
        same whatever the roof is, over both or over one."""
        a = lambda i, y, z0: (i, {"highway": "service"}, [(0, y), (100, y)])
        ground = lambda x, y: np.where(y < 50, 200.0, 200.2)
        data = town(ground, [a("a", 48.5, 200), a("b", 51.5, 200.4)], [("building", 0, BOXED(30, 70, 40, 60))])
        base = solve_window(copy.deepcopy(data), BOX, quiet)
        for box, dz in (((31.5, 68.5, 41.5, 58.5), 0.3), ((31.5, 68.5, 41.5, 58.5), 3.0), ((31.5, 68.5, 50.5, 58.5), 3.0), ((31.5, 68.5, 41.5, 49.5), -1.0)):
            self.same(base, solve_window(raised(data, box, dz), BOX, quiet))

    def test_a_street_on_a_roof_reads_its_lidar_and_no_other_street_there_does(self):
        """A street mapped at layer 1 across a building (not under cover): LiDAR there is its
        own surface. A street at layer 0 through the same building reads none there."""
        import shapely
        data = town(lambda x, y: np.where((x > 30) & (x < 70) & (y > 30) & (y < 70), 206.0, 200.0),
                    [("roof", {"highway": "service", "layer": "1"}, [(30, 60), (70, 60)]), ("in", {"highway": "service"}, [(0, 40), (100, 40)])],
                    [("building", 0, BOXED(30, 70, 30, 70))])
        found, blind, *_, cover = evidence(data)
        hall = shapely.box(31, 31, 69, 69)
        roof = next(c for c in found if "OSM/roof" in c.sources)
        inside = next(c for c in found if "OSM/in" in c.sources)
        self.assertTrue([o for o in roof.seen if o[4] == "ipr_lidar" and abs(o[2] - 206) < 0.01])
        self.assertFalse([o for o in inside.seen if o[4] == "ipr_lidar" and hall.contains(shapely.Point(inside.at(np.array([o[0]]))[0]))])
        self.assertFalse(cover.at(roof, [[50.0, 60.0]])[0])
        self.assertTrue(cover.at(inside, [[50.0, 60.0]])[0])

    def test_a_street_beside_or_joining_a_covered_street_at_its_layer_is_under_its_roof(self):
        """A covered street (a canopy, LiDAR has it): a street 1.5 m beside it and one that
        joins it half way are under it there. Past its portal they are not. At layer 1 over
        it a street is a deck: no LiDAR on it either (owner, 23 December: E3)."""
        import shapely
        canopy = lambda x, y: np.where((x > 29) & (x < 71) & (np.abs(y - 50) < 3.5), 203.0, 200.0)
        for level, under in (("0", True), ("1", True)):
            data = town(canopy, [("w", {"highway": "service"}, [(0, 50), (30, 50)]), ("c", {"highway": "service", "covered": "yes"}, [(30, 50), (70, 50)]),
                                 ("e", {"highway": "service"}, [(70, 50), (100, 50)]),
                                 ("beside", {"highway": "service", "layer": level}, [(0, 51.5), (100, 51.5)]),
                                 ("joins", {"highway": "service"}, [(50, 50), (50, 100)])])
            found, blind, *_, cover = evidence(data)
            roof = shapely.box(31, 46.6, 69, 53.4)
            c = next(c for c in found + blind if "OSM/beside" in c.sources)
            self.assertEqual(bool(cover.at(c, [[50.0, 51.5]])[0]), under, level)
            self.assertEqual(not [o for o in c.seen if o[4] == "ipr_lidar" and roof.contains(shapely.Point(c.at(np.array([o[0]]))[0]))], under, level)
            j = next(c for c in found + blind if "OSM/joins" in c.sources)
            self.assertTrue(cover.at(j, [[50.0, 52.0]])[0])
            self.assertFalse(cover.at(j, [[50.0, 58.0]])[0])  # (past the roof, and past the deck at layer 1)
            w = next(c for c in found + blind if "OSM/w" in c.sources)
            self.assertEqual(bool(cover.at(w, [[29.0, 50.0]])[0]), level == "1")  # (past its portal: but under the deck at layer 1)

    def test_a_driven_way_mapped_below_ground_is_under_cover_without_a_tunnel_tag(self):
        import shapely
        roof = lambda x, y: np.where((x > 30) & (x < 70) & (np.abs(y - 50) < 5), 207.0, 200.0)
        for tags in ({"layer": "-1"}, {"level": "-1"}, {"level": "-1;0"}):
            data = town(roof, [("in", {"highway": "trunk_link"}, [(0, 50), (30, 50)]), ("low", {"highway": "trunk_link", **tags}, [(30, 50), (70, 50)]),
                               ("out", {"highway": "trunk_link"}, [(70, 50), (100, 50)])])
            r = solve_window(data, BOX, quiet)
            self.assertFalse(lidar_seen(r, "OSM/low", shapely.box(30, 44, 70, 56)), tags)
            self.assertLess(np.abs(running(r, "OSM/low", [40, 50, 60]) - 200).max(), 0.1, tags)

    def test_service_track_in_a_tunnel_of_any_value_is_left_undrawn_and_told_in_metres(self):
        import shapely
        for tunnel in ("yes", "building_passage", "culvert"):
            data = yard({"service": "siding", "tunnel": tunnel})
            r = solve_window(data, BOX, quiet)
            v = r.status["OSM/spur"]
            self.assertEqual(v["status"], "not drawn", tunnel)
            self.assertIn("service track in a tunnel", v["why"])
            off = shapely.LineString(data["ways"][1]["pts"]).length
            self.assertGreater(v["length"], 0.5 * off)
            self.assertIn(f"{v['length']:.0f} m", r.ledger["OSM/spur"])
            self.assertFalse([p for p in r.profiles if "OSM/spur" in p.c.sources])
        # (A surveyed service track in a tunnel, with no heights of its own: the same.)
        data = Routes.tram_bore(None, np.nan)
        data["ways"][0]["tags"]["service"] = "yard"
        r = solve_window(data, BOX, quiet)
        self.assertEqual(r.status["DI/tram/0"]["status"], "not drawn")
        self.assertIn("service track in a tunnel", r.status["DI/tram/0"]["why"])
        self.assertIn("100 m", r.status["DI/tram/0"]["why"])

    def test_a_blind_street_is_refused_on_its_own(self):
        """A covered street that nothing tells the height of (no open street goes on from it):
        refused and told, the window solved without it."""
        data = town(lambda x, y: np.where((x > 30) & (x < 70) & (np.abs(y - 50) < 5), 203.0, 200.0),
                    [("hall", {"highway": "service", "covered": "yes"}, [(30, 50), (70, 50)]), ("open", {"highway": "residential"}, [(0, 80), (100, 80)])])
        r = solve_window(data, BOX, quiet)
        self.assertEqual(r.status["OSM/hall"]["status"], "blind")
        self.assertGreater(r.status["OSM/hall"]["inside"], 30)
        self.assertTrue(r.ledger["OSM/hall"].startswith("UNRESOLVED"))
        self.assertTrue([p for p in r.profiles if "OSM/open" in p.c.sources])
        self.assertFalse([p for p in r.profiles if "OSM/hall" in p.c.sources])
        self.assertTrue(any(b[0] == "OSM/hall" for b in r.blind))

    def test_a_road_tunnel_with_no_portal_in_the_window_is_out_of_scope_and_told(self):
        """Scope is said before a route is solved: a road tunnel that no way in the open reaches
        in the window (whatever its layer) is not drawn and told with its metres, not solved
        into a blind route. A street passing over it in plan is no portal; a ramp that comes in
        from the open and meets it at a node is, and keeps it in scope."""
        ground = lambda x, y: np.full_like(x, 200.0)
        bore = {"highway": "trunk", "tunnel": "yes", "layer": "-1"}
        data = town(ground, [("bore", bore, [(0, 30), (100, 30)]), ("over", {"highway": "residential"}, [(50, 0), (50, 100)])])
        r = solve_window(data, BOX, quiet)
        v = r.status["OSM/bore"]
        self.assertEqual(v["status"], "not drawn")
        self.assertIn("no portal in the window", v["why"])
        self.assertIn("100 m", v["why"])
        self.assertTrue(r.ledger["OSM/bore"].startswith("not drawn"))
        self.assertFalse(any(b[0] == "OSM/bore" for b in r.blind))
        self.assertFalse([p for p in r.profiles if "OSM/bore" in p.c.sources])
        self.assertTrue([p for p in r.profiles if "OSM/over" in p.c.sources])
        # (One bore at two layers is one tunnel: the layer says nothing of its scope.)
        data = town(ground, [("west", {**bore, "layer": "-2"}, [(0, 30), (50, 30)]), ("east", bore, [(50, 30), (100, 30)])])
        r = solve_window(data, BOX, quiet)
        self.assertEqual({r.status[k]["status"] for k in r.status if "OSM/west" in k or "OSM/east" in k}, {"not drawn"})
        # A ramp from the open that meets the bore: in scope, solved or refused on its own.
        data = town(ground, [("west", bore, [(0, 30), (50, 30)]), ("east", bore, [(50, 30), (100, 30)]),
                             ("ramp", {"highway": "trunk_link", "tunnel": "yes", "layer": "-1"}, [(50, 30), (50, 60)]),
                             ("street", {"highway": "trunk_link"}, [(50, 60), (50, 100)])])
        r = solve_window(data, BOX, quiet)
        self.assertFalse([k for k, v in r.status.items() if v["status"] == "not drawn"])
        self.assertFalse([w for w, s in r.ledger.items() if "out of scope" in s])
        # So is a tunnel that ends on a street's node at a T: its portal is there.
        data = town(ground, [("bore", bore, [(50, 60), (50, 0)]), ("street", {"highway": "residential"}, [(0, 60), (50, 60), (100, 60)])])
        r = solve_window(data, BOX, quiet)
        self.assertNotEqual(r.status.get("OSM/bore", {}).get("status"), "not drawn")
        self.assertNotIn("out of scope", r.ledger["OSM/bore"])

    def test_land_in_a_building_takes_no_height_from_its_roof(self):
        """A subway or a passage in a survey building is on the land there: LiDAR has the roof."""
        import shapely
        from terrain3.faces import Faces
        from terrain3.ground import Land
        y, x = np.mgrid[0:101, 0:101].astype(float)
        hall = shapely.box(30, 30, 70, 70)
        lidar = Lidar({"x0": 0, "y0": 0, "z": np.where((x > 30) & (x < 70) & (y > 30) & (y < 70), 206.0, 200.0)})
        region = shapely.box(5, 5, 95, 95)
        edges = (np.empty((0, 2)), np.empty(0))
        for houses, z in ((None, 206.0), (hall, 200.0)):
            land = Land([region], lidar, [], shapely.Polygon(), edges, houses=houses)
            self.assertLess(abs(float(land.at(0, np.array([[50.0, 50.0]]))[0]) - z), 0.3, houses)
        data = {"lines": [], "areas": [{"kind": "building", "level": 0, "id": "area/h", "rings": [np.array(hall.exterior.coords)]}]}
        faces = Faces(data, lidar, region, shapely.Polygon())
        f = faces.tree.query(shapely.Point(50, 50), predicate="within")
        self.assertTrue(all(abs(v - 200) < 0.3 for s in faces.seen if s for v in s[1]))

    def test_a_culverts_course_is_no_edge_of_the_ground(self):
        """The survey's culvert course (010000019502, Průběh propustku) is where a culvert runs,
        not an edge of the ground: no cut, so no wall, even along a step LiDAR has. A surveyed
        wall on the same line is one."""
        import shapely
        from terrain3.faces import Faces
        from terrain3.sources import LINES
        y, x = np.mgrid[0:101, 0:101].astype(float)
        lidar = Lidar({"x0": 0, "y0": 0, "z": np.where(x < 50, 200.0, 201.5)})
        region = shapely.box(5, 5, 95, 95)
        for kind, walled in ((LINES["010000019502"], False), (LINES["010000016802"], True)):
            data = {"areas": [], "lines": [{"kind": kind, "sort": None, "level": 0, "id": "line/1", "pts": line(50, 0, 50, 100, 200.7, step=2.0)}]}
            faces = Faces(data, lidar, region, shapely.Polygon())
            self.assertEqual(not faces.walls.is_empty, walled, kind)
            self.assertEqual(len(faces.shapes), 2 if walled else 1, kind)


def walks_z(r):
    return {p.id: np.round(np.asarray(p.z, float), 6).tolist() for w in r.walks for p in ([w] if w.steps else w.parts)}


def mesh_in(r, g):
    """{(x, y): sorted heights} of the mesh's vertices inside `g`."""
    import shapely
    out = {}
    for tri in np.asarray(r.mesh.t):
        for x, y, z in tri:
            if g.contains(shapely.Point(x, y)):
                out.setdefault((round(float(x), 3), round(float(y), 3)), set()).add(round(float(z), 4))
    return out


class Decks(unittest.TestCase):
    """Every surface the survey has over the ground that is not a building is a deck: LiDAR is
    never read on it or under it, as a height or to tell anything by, by any reader (owner, 23
    December: D1, D2). Nor under a roof of any class at the ground's level."""
    RAIL = Afoot.RAIL
    station = Afoot.station
    same = Classifiers.same

    def test_nothing_on_or_under_an_upper_surface_of_any_kind_reads_lidar(self):
        """A street under a footbridge (or a raised tram, cycleway, green): its heights, what
        carries it, and every vertex under the bridge are the same however LiDAR lies there."""
        import shapely
        for kind in ("pavement", "tram", "cycleway", "green"):
            data = town(lambda x, y: 200 + 0.01 * x, [("under", {"highway": "residential"}, [(0, 50), (100, 50)])],
                        [("road", 0, BOXED(0, 100)), (kind, 1, BOXED(44, 56, 0, 100))])
            base = solve_window(copy.deepcopy(data), BOX, quiet)
            inner = shapely.box(46.5, 12, 53.5, 88)
            for dz in (0.3, 3.0):
                r = solve_window(raised(data, (46, 54, 2, 98), dz), BOX, quiet)
                self.same(base, r)
                a, b = (next(p for p in x.profiles if "OSM/under" in p.c.sources).c.support for x in (base, r))
                self.assertEqual(list(a), list(b), (kind, dz))
                self.assertEqual(mesh_in(base, inner), mesh_in(r, inner), (kind, dz))

    def test_a_railway_on_or_under_a_deck_is_told_by_the_map_and_the_survey(self):
        """Under a road deck a railway is on the ground under it whatever LiDAR has there; on a
        bridge the map has (a bridge outline, no track surface of its own) it is on a deck; and
        a tramway the map has on a bridge is on a deck: never by LiDAR's height."""
        from terrain3.corridors import Areas, Cover, classify, matched, routes
        y, x = np.mgrid[0:101, 0:101].astype(float)

        def support(data, at):
            found, _ = routes(data)
            areas = Areas(data)
            classify(found, data, Lidar(data["lidar"]), areas, Cover(data, areas, matched(data), Lidar(data["lidar"])))
            return set(found[0].support[at])
        for dz in (0.0, 3.0, -6.0):
            data = yard()
            data["areas"] = [{"id": f"area/{k}", "kind": k, "level": 1, "rings": [np.array([[45.0, 0], [55, 0], [55, 100], [45, 100]])]} for k in ("road", "bridge")]
            data["lidar"]["z"] = np.where((np.abs(x - 50) < 5) & (np.abs(y - 30) < 10), data["lidar"]["z"] + dz, data["lidar"]["z"])
            self.assertEqual(support(data, slice(46, 55)), {"ground"}, dz)
        for valley in (190.0, 200.5):
            data = yard()
            data["ways"][0]["pts"] = np.array([[0.0, 30], [40, 30]])
            data["ways"] += [{"id": "OSM/bridge", "tags": {"railway": "rail", "bridge": "yes", "layer": "1"}, "pts": np.array([[40.0, 30], [60, 30]])},
                             {"id": "OSM/on", "tags": {"railway": "rail"}, "pts": np.array([[60.0, 30], [100, 30]])}]
            data["areas"] = [{"id": "area/b", "kind": "bridge", "level": 1, "rings": [np.array([[40.0, 26], [60, 26], [60, 34], [40, 34]])]}]
            data["lidar"]["z"] = np.where((x > 40) & (x < 60), valley, data["lidar"]["z"])
            self.assertEqual(support(data, slice(42, 59)), {"deck"}, valley)
            data["rails"][0]["mode"] = "tram"
            for w in data["ways"]:
                w["tags"]["railway"] = "tram"
            self.assertEqual(support(data, slice(42, 59)), {"deck"}, ("tram", valley))

    def test_no_track_height_is_judged_wrong_by_lidar_under_a_deck(self):
        """Three tracks side by side, one with a vertex 3 m off: in the open LiDAR and the tracks
        beside it deny it; under a deck LiDAR says nothing, so the survey's height stands."""
        y, x = np.mgrid[0:101, 0:101].astype(float)
        for deck, told in (([], 1), ([("pavement", 1, BOXED(40, 60, 30, 70))], 0)):
            rails = []
            for k, yy in enumerate((46.0, 50.0, 54.0)):
                p = line(0, yy, 100, yy, 200.0)
                if yy == 50:
                    p[5, 2] = 203.0
                rails.append({"id": f"DI/{k}", "mode": "rail", "pts": p})
            data = town(lambda x, y: np.full_like(x, 200.0), [], deck, rails=rails)
            self.assertEqual(len(misread(data, Lidar(data["lidar"]))), told, deck)

    def test_the_floor_a_subway_comes_up_to_under_a_roof_reads_no_lidar(self):
        """A subway's stairs come up into a covered passage at the ground's level (not in a
        survey building): how deep the subway is does not follow LiDAR there."""
        data = self.station(swap={"out": ({"highway": "footway", "covered": "yes"}, [(40, 20), (15, 20)])})
        base = solve_window(copy.deepcopy(data), BOX, quiet)
        for dz in (0.3, 2.0):
            self.assertEqual(walks_z(base), walks_z(solve_window(raised(data, (14, 39, 18.5, 21.5), dz), BOX, quiet)), dz)

    def test_a_platform_reads_no_lidar_under_a_deck_or_a_roof(self):
        """A footbridge over most of a platform: it is as high as the open rest of it is seen.
        A platform the map has under a roof (covered) is as platforms are built."""
        from terrain3.afoot import USUAL
        data = self.station(0.35)
        data["areas"].append({"id": "area/foot", "kind": "pavement", "level": 1, "rings": [np.array([[12.0, 40], [78, 40], [78, 60], [12, 60]])]})
        for dz in (0.0, 0.3):
            r = solve_window(raised(data, (12, 78, 40, 60), dz), BOX, quiet)
            self.assertAlmostEqual(r.platforms[0].over, 0.35, delta=0.03, msg=dz)
        data = self.station(0.35)
        next(w for w in data["ways"] if w["id"] == "OSM/platform")["tags"]["covered"] = "yes"
        r = solve_window(data, BOX, quiet)
        self.assertFalse(r.platforms[0].told)
        self.assertEqual(r.platforms[0].over, USUAL)

    def test_a_platform_ramps_down_to_a_street_under_a_deck_by_the_street_not_lidar(self):
        data = self.station(ways=[("lane", {"highway": "service"}, [(2, 30), (4, 50), (10, 50)])])
        data["areas"].append({"id": "area/foot", "kind": "pavement", "level": 1, "rings": [np.array([[0.0, 44], [14, 44], [14, 56], [0, 56]])]})
        base = solve_window(copy.deepcopy(data), BOX, quiet)
        self.assertTrue(base.platforms[0].ends)
        for dz in (0.3, -0.3):
            r = solve_window(raised(data, (0, 14, 44, 56), dz), BOX, quiet)
            self.assertEqual([round(e[2], 6) for e in base.platforms[0].ends], [round(e[2], 6) for e in r.platforms[0].ends], dz)

    def test_a_cutting_is_not_read_under_a_deck(self):
        """An open ramp up from a subway, a footbridge over half of it: the ramp is the same
        however LiDAR lies under the footbridge."""
        data = self.station(without=("exit", "out"), ways=[("ramp", {"highway": "footway", "incline": "up"}, [(50, 20), (12, 20)])])
        y, x = np.mgrid[0:101, 0:101]
        in_ = (np.abs(y - 20) < 1.6) & (x > 11) & (x < 50)
        data["lidar"]["z"][in_] = np.interp(x, [12, 50], [self.RAIL - 0.2, self.RAIL + 0.55 - 4.8])[in_]
        data["areas"].append({"id": "area/foot", "kind": "pavement", "level": 1, "rings": [np.array([[14.0, 10], [30, 10], [30, 30], [14, 30]])]})
        base = solve_window(copy.deepcopy(data), BOX, quiet)
        for dz in (0.3, -0.5):
            self.assertEqual(walks_z(base), walks_z(solve_window(raised(data, (14, 30, 10, 30), dz), BOX, quiet)), dz)

    def test_a_bridge_is_no_roof_street_and_a_roof_street_reads_only_over_its_building(self):
        """D4: a way mapped as a bridge is a deck, not a street on a roof. A street on a roof
        reads LiDAR over the building only: on an upper surface beside it, none."""
        import shapely
        from terrain3.corridors import on_roof
        self.assertTrue(on_roof({"highway": "service", "layer": "1"}))
        self.assertFalse(on_roof({"highway": "service", "layer": "1", "bridge": "yes"}))
        data = town(lambda x, y: np.full_like(x, 206.0), [("top", {"highway": "service", "layer": "1"}, [(0, 50), (100, 50)])],
                    [("building", 0, BOXED(30, 70, 40, 60)), ("road", 1, BOXED(70, 100, 46, 54))])
        found, blind, *_, cover = evidence(data)
        c = next(c for c in found + blind if "OSM/top" in c.sources)
        self.assertFalse(cover.at(c, [[50.0, 50.0]])[0])
        self.assertTrue(cover.at(c, [[85.0, 50.0]])[0])

    def test_routes_not_drawn_are_not_scored_but_listed(self):
        """D5: service track the build leaves undrawn (in a tunnel) is no fault of the report,
        and is told with its metres."""
        from terrain3_compare.area import report, scored
        data = Routes.tram_bore(None, 199.0)
        data["ways"][0]["tags"]["service"] = "yard"
        data["rails"][0]["pts"][:, 2] = np.nan
        r = solve_window(data, BOX, quiet)
        self.assertEqual(r.status["DI/tram/0"]["status"], "not drawn")
        m = Mesh(r.mesh.t, r.mesh.owner)
        j = judge(data, BOX, m, m)
        found = scored([p for p in j["problems"] if p.mesh != "render"], r)
        self.assertFalse([p for p in found if p.route.split("#")[0] == "DI/tram/0"])
        rep = report(data, BOX, r, j, found)
        mine = [f for f in rep["features"] if f["route"] == "DI/tram/0"]
        self.assertEqual([f["status"] for f in mine], ["not drawn"])
        self.assertGreater(mine[0]["length"], 90)
        self.assertNotIn("track", rep["clusters"])

    def test_the_checker_rides_no_track_it_has_no_height_for_at_nought(self):
        """A track whose survey heights the checker sets aside, every one, is one fault
        (nothing says how high it is), not a floor some 200 m off a running line at nought."""
        from terrain3.expect import UNTOLD
        data = Routes.branch(None, np.nan)
        data["rails"] = [data["rails"][1]]
        r = solve_window(copy.deepcopy(data), BOX, quiet)
        m = Mesh(r.mesh.t, r.mesh.owner)
        j = judge(data, BOX, m, m)
        mine = [p for p in j["problems"] if p.route.split("#")[0] == "DI/b"]
        self.assertEqual([(p.check, p.detail) for p in mine], [("evidence", UNTOLD)])
        self.assertEqual(j["routes"]["DI/b"]["mode"], "rail")

    def test_gate_g1_counts_a_unit_with_a_blind_route_as_refused_too(self):
        from terrain3_compare.area import gate
        reps = [{"status": "clean", "blind": {"corridors": 0}}, {"status": "faults", "blind": {"corridors": 1, "m": 12.0}}, {"status": "refused"}, {"status": "crashed"}]
        g = gate(reps)
        self.assertEqual((g["refused"], g["with blind"], g["refused or blind"]), (2, 1, 3))
        self.assertAlmostEqual(g["refused or blind rate"], 0.75)

    def test_the_stamp_hashes_the_solvers_own_code(self):
        import hashlib
        from terrain3 import sources
        from terrain3_compare import area
        files = area.code_files()
        names = {f.name for f in files}
        self.assertTrue({"build.py", "corridors.py", "expect.py", "area.py"} <= names)
        self.assertTrue(all(f.exists() for f in files))
        self.assertIn((sources.HERE / "build.py").resolve(), [f.resolve() for f in files])
        code = hashlib.sha1()
        for f in files:
            code.update(f.read_bytes())
        self.assertEqual(area.stamp([])["code"], code.hexdigest()[:12])
        self.assertNotEqual(area.stamp([])["code"], hashlib.sha1(Path(area.__file__).read_bytes()).hexdigest()[:12])


class Overhead(unittest.TestCase):
    """What the map has over the ground, whatever the survey has of it (owner, 23 December):
    a mapped bridge is a deck along its whole mapped length (E1); a covered area, and any way
    of any kind under a roof, cover everything under them (E2); a way at layer 1 or more over a
    covered way is a deck (E3). LiDAR is never read on them or under them, by any reader."""
    same = Classifiers.same
    floors = Walls.floors

    def profiles_same(self, a, b, rid):
        pa, pb = (next(p for p in x.profiles if rid in p.c.sources) for x in (a, b))
        self.assertLess(np.abs(pa.running(pa.c.s) - pb.running(pa.c.s)).max(), 1e-6, rid)
        self.assertEqual(list(pa.c.support), list(pb.c.support), rid)

    def test_a_mapped_bridge_with_no_survey_surface_reads_no_lidar_on_or_under_it(self):
        """E1: a ramp mapped as a bridge the survey has no deck for, over a street: neither the
        ramp, nor the street under it, nor the land under it moves however LiDAR lies there."""
        import shapely
        data = ramp(lower=[("under", {"highway": "residential"}, [(50, 0), (50, 100)])])
        data["areas"].append({"kind": "road", "level": 0, "id": "area/under", "rings": [np.array([[46.0, 0], [54, 0], [54, 100], [46, 100], [46, 0]])]})
        base = solve_window(copy.deepcopy(data), BOX, quiet)
        inner = shapely.box(22.5, 47.5, 77.5, 52.5)  # (well inside the deck's footprint: 3.5 m each side)
        for dz in (0.3, 2.0):
            r = solve_window(raised(data, (21.5, 78.5, 47.5, 52.5), dz), BOX, quiet)  # (a metre inside it: LiDAR is read between its cells)
            self.same(base, r)
            for rid in ("OSM/ramp", "OSM/under"):
                self.profiles_same(base, r, rid)
            self.assertEqual(mesh_in(base, inner), mesh_in(r, inner), dz)

    def embanked(self):
        """Shaped like the tram over U Kina (51_27): a street mapped as a bridge for 50 m, at
        200 m between its ends, over a 3 m subway at x = 45; the survey's upper surface is only
        over the subway (39-51). LiDAR has open ground at 196 on both sides and under it (the
        embankment's own top is not read)."""
        ways = [("in", {"highway": "service"}, [(0, 50), (20, 50)]), ("bridge", {"highway": "service", "bridge": "yes", "layer": "1"}, [(20, 50), (70, 50)]),
                ("out", {"highway": "service"}, [(70, 50), (100, 50)]),
                ("subway", {"highway": "footway", "tunnel": "yes", "layer": "-1"}, [(45, 30), (45, 70)])]
        return town(lambda x, y: np.where((x <= 20) | (x >= 70), 200.0, 196.0), ways,
                    [("road", 0, BOXED(0, 20)), ("road", 0, BOXED(70, 100)), ("road", 1, BOXED(39, 51, 47, 53))])

    def lowest(self, r, x, y=50.0):
        """The lowest of the mesh's flat faces (not walls) over (x, y)."""
        t = np.asarray(r.mesh.t, float)
        a, b, c = t[:, 0], t[:, 1], t[:, 2]
        det = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
        ok = np.abs(det) > 1e-9
        u = ((x - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (y - a[:, 1])) / np.where(ok, det, 1)
        v = ((b[:, 0] - a[:, 0]) * (y - a[:, 1]) - (x - a[:, 0]) * (b[:, 1] - a[:, 1])) / np.where(ok, det, 1)
        k = ok & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9)
        return float((a[k, 2] + u[k] * (b[k, 2] - a[k, 2]) + v[k] * (c[k, 2] - a[k, 2])).min())

    def test_under_a_deck_the_ground_is_solid_but_where_something_is_below(self):
        """E1 (owner, 23 December): under a mapped bridge the ground stays at the deck (an
        embankment), and is open only over what is below it: the subway, as wide as it is."""
        import shapely
        r = solve_window(self.embanked(), BOX, quiet)
        p = next(p for p in r.profiles if "OSM/bridge" in p.c.sources)
        top = lambda x: float(p.running(p.c.locate(np.array([[x, 50.0]]))[0])[0])
        for x in (26, 30, 34, 56, 60, 64):
            self.assertLess(abs(self.lowest(r, x) - top(x)), 0.1, x)  # (solid, at the deck)
        self.assertGreater(top(45) - self.lowest(r, 45), 2.0)  # (open over the subway)
        told = {d["deck"]: d for d in r.underdeck}
        self.assertTrue(told)
        d = max(told.values(), key=lambda d: d["embankment m"])
        self.assertGreater(d["embankment m"], 30)
        self.assertGreater(d["bridge m"], 2)
        self.assertLess(d["bridge m"], 10)
        # (The route itself is as before: only what is under it changed.)
        self.assertLess(abs(top(45) - 200.0), 0.3)
        # Where the survey has the bridge's own outline (its structure: water or a valley is
        # under it, which the records have no outline of) the deck is open under it all.
        data = self.embanked()
        data["areas"].append({"kind": "bridge", "level": 1, "id": "area/structure", "rings": [np.array([*BOXED(24, 66, 47, 53), (24, 47)], float)]})
        r = solve_window(data, BOX, quiet)
        for x in (30, 60):
            self.assertGreater(top(x) - self.lowest(r, x), 2.0, x)
        self.assertLess(abs(self.lowest(r, 22) - top(22)), 0.1)  # (past the structure, solid again)

    def test_on_an_embankment_the_ground_the_game_stands_on_is_the_deck(self):
        """E1 (owner, 23 December; 51_27): solid up to a deck, the ground's level of the payload
        (what the game stands on at level 0) is the deck itself, within 0.05 m, at every station
        of it; nowhere is there no ground (the game would take another's, as V1's) or ground
        over the deck."""
        r = solve_window(self.embanked(), BOX, quiet)
        p = next(p for p in r.profiles if "OSM/bridge" in p.c.sources)
        with tempfile.TemporaryDirectory() as to:
            write(Path(to), r, self.embanked(), BOX, 100, {"origin": [0.0, 0.0]})
            blob = gzip.decompress(next(Path(to).glob("tiles/*")).read_bytes())
        size = struct.unpack("<I", blob[:4])[0]
        head = json.loads(blob[4:4 + size])
        at, level = 4 + size + sum(d["triangles"] * 48 for d in head["draw"]), {}
        for f in head["floors"]:
            level[f["level"]] = np.frombuffer(blob, "<f4", f["triangles"] * 9, at).reshape(-1, 3, 3).astype(float)
            at += f["triangles"] * 36
        self.assertIn(0, level)
        for x in (24, 28, 32, 36, 54, 58, 62, 66):
            for y in (48.5, 50.0, 51.5):
                deck = float(p.running(p.c.locate(np.array([[x, y]]))[0])[0]) - p.bed
                ground = floors(level[0], x + 0.013, y + 0.017)
                self.assertTrue(len(ground), (x, y))
                self.assertLess(abs(ground.max() - deck), 0.05, (x, y))

    def test_the_whole_solid_area_under_a_deck_is_measured_not_only_its_routes(self):
        """E1 (51_17): `embanked` measures the ground against the deck over all of each deck's
        solid area, not only at its routes' stations: here all of it is at the deck; and where
        the ground leaves the deck off any route, that is counted and placed."""
        import shapely
        from terrain3.build import solid_gap
        from terrain3.build import embanked as measured
        from terrain3.payload import ground_floor
        r = solve_window(self.embanked(), BOX, quiet)
        told = measured(r, shapely.box(*BOX[0]))
        self.assertGreater(told["solid m2"], 150, told)
        self.assertEqual((told["solid off m2"], told["solid missing m2"]), (0.0, 0.0), told)
        self.assertLessEqual(told["solid max"], 0.05, told)
        # (The same ground 2 m lower in a corner of the solid area no route passes over.)
        s, solid, _ = next(b for b in r.beneath if not b[1].is_empty)
        x0, y0, x1, y1 = solid.bounds
        corner = shapely.box(x0, y0, x0 + 3, y0 + 1)
        t = np.array(ground_floor(r.mesh))
        k = shapely.intersects(shapely.polygons(t[:, :, :2]), corner)
        t[k, :, 2] -= 2.0
        gap = solid_gap(r.beneath, t, shapely.box(*BOX[0]))
        self.assertGreater(gap["solid off m2"], 0, gap)
        self.assertAlmostEqual(gap["solid max"], 2.0, delta=0.05)
        self.assertTrue(corner.buffer(1.0).contains(shapely.Point(gap["solid at"])), gap)

    def test_a_surface_under_a_deck_is_what_is_below_it_however_wide(self):
        """E1 (74_71, 72_48): a street bridge over a surveyed yard far wider than the street that
        runs through it. Where the yard is under the bridge, beyond the street's own reach, the
        build stacks the two: the ground there is the yard, not the deck, and nowhere on the
        bridge's embankment does the ground the game stands on leave the deck."""
        ways = [("in", {"highway": "service"}, [(0, 50), (20, 50)]), ("bridge", {"highway": "service", "bridge": "yes", "layer": "1"}, [(20, 50), (70, 50)]),
                ("out", {"highway": "service"}, [(70, 50), (100, 50)]), ("yard", {"highway": "service"}, [(45, 0), (45, 100)])]
        data = town(lambda x, y: np.where((x <= 20) | (x >= 70), 200.0, 196.0), ways,
                    [("road", 0, BOXED(0, 20)), ("road", 0, BOXED(70, 100)), ("road", 0, [(28, 0), (62, 0), (62, 100), (28, 100)])])
        r = solve_window(data, BOX, quiet)
        import shapely
        from terrain3.build import embanked as measured
        told = measured(r, shapely.box(*BOX[0]))
        self.assertLessEqual(told["max"], 0.05, told)
        for x in (38, 45, 52):
            self.assertLess(self.lowest(r, x), 197.0, x)

    def test_a_decks_own_track_by_any_id_is_not_what_is_below_it(self):
        """E1 (60_76): a surveyed track on a survey upper surface, with nothing below it; the
        map's own ways on its axis (one not a bridge, at layer 0) are the deck's own track, not
        a way under it: the deck stays solid, however they are tagged."""
        for mode in ("rail", "tram"):
            for tags in ({}, {"bridge": "yes", "layer": "1"}):
                ways = [("a", {"railway": mode}, [(0, 50), (30, 50)]), ("b", {"railway": mode, **tags}, [(30, 50), (70, 50)]), ("c", {"railway": mode}, [(70, 50), (100, 50)])]
                data = town(lambda x, y: np.where((x <= 30) | (x >= 70), 200.0, 196.0), ways, [(mode, 0, BOXED(0, 30)), (mode, 0, BOXED(70, 100)), (mode, 1, BOXED(30, 70))],
                            rails=[{"id": "DI/t", "mode": mode, "pts": line(0, 50, 100, 50, 200.0)}])
                r = solve_window(data, BOX, quiet)
                p = next(p for p in r.profiles if "DI/t" in p.c.sources)
                self.assertEqual(sum(d["bridge m"] for d in r.underdeck), 0.0, (mode, tags, r.underdeck))
                for x in (36, 44, 50, 56, 64):
                    top = float(p.running(p.c.locate(np.array([[x, 50.0]]))[0])[0]) - p.bed
                    self.assertLess(abs(self.lowest(r, x) - top), 0.1, (mode, tags, x))

    def test_a_path_under_a_deck_takes_its_height_from_what_it_joins_or_is_told(self):
        """E1 (13_73): a footpath with no profile of its own passes under a street mapped as a
        bridge, 4 m over the ground. Its height under the deck is from the streets it joins on
        each side (never LiDAR, which is not read under the deck), and the deck is open over
        it. With nothing to give it (no street, no surveyed edge, and no open ground past the
        deck: it is covered all its length), the deck stays solid over it and that is told, in
        the ledger and as a fault, never dropped."""
        def data(joined):
            ways = [("in", {"highway": "service"}, [(0, 50), (20, 50)]), ("bridge", {"highway": "service", "bridge": "yes", "layer": "1"}, [(20, 50), (70, 50)]),
                    ("out", {"highway": "service"}, [(70, 50), (100, 50)]), ("path", {"highway": "footway", **({} if joined else {"covered": "yes"})}, [(45, 25 if joined else 42), (45, 75 if joined else 58)])]
            areas = [("road", 0, BOXED(0, 20)), ("road", 0, BOXED(70, 100))]
            if joined:
                ways += [("south", {"highway": "service"}, [(20, 25), (80, 25)]), ("north", {"highway": "service"}, [(20, 75), (80, 75)])]
                areas += [("road", 0, BOXED(20, 80, 21, 29)), ("road", 0, BOXED(20, 80, 71, 79))]
            return town(lambda x, y: np.where((x <= 20) | (x >= 70), 200.0, 196.0), ways, areas)
        r = solve_window(data(False), BOX, quiet)
        p = next(p for p in r.profiles if "OSM/bridge" in p.c.sources)
        top = float(p.running(p.c.locate(np.array([[45.0, 50.0]]))[0])[0]) - p.bed
        self.assertLess(abs(self.lowest(r, 45.0) - top), 0.3)  # (solid, as nothing is known below)
        self.assertEqual([u["way"] for u in r.unheighted], ["OSM/path"])
        self.assertIn("UNRESOLVED", r.ledger.get("OSM/path", ""))
        from terrain3_compare import area
        rep = area.report(data(False), BOX, r, {"routes": {}}, [])
        self.assertEqual(rep["status"], "faults")
        self.assertEqual(rep["clusters"].get("footpath"), 1)
        r = solve_window(data(True), BOX, quiet)
        self.assertLess(abs(self.lowest(r, 45.0) - 196.0), 0.3)  # (as low as the streets it joins)
        self.assertGreater(top - self.lowest(r, 45.0), 3.0)
        self.assertLess(abs(self.lowest(r, 30.0) - top), 0.1)  # (solid beside it)
        self.assertEqual(r.unheighted, [])

    def test_a_covered_area_covers_all_of_it(self):
        """E2: a covered pedestrian area (a polygon, not a line): LiDAR is read nowhere in it,
        not only along its outline: the land in it, and a street that runs into it, keep their
        heights however LiDAR lies under its roof."""
        import shapely
        import terrain3.corridors as C
        hall = [(30.0, 30), (70, 30), (70, 70), (30, 70), (30, 30)]
        data = town(lambda x, y: 200 + 0.01 * x, [("area", {"highway": "pedestrian", "area": "yes", "covered": "yes"}, hall),
                                                   ("lane", {"highway": "service"}, [(0, 50), (45, 50)])])
        base = solve_window(copy.deepcopy(data), BOX, quiet)
        cover = C.Cover(data, C.Areas(data), C.matched(data))
        lane = C.Corridor("x", "road", shapely.LineString([(0, 50), (45, 50)]), ["OSM/lane"])
        self.assertTrue(cover.at(lane, [[40.0, 50.0]])[0])
        self.assertTrue(C.floored(data).contains(shapely.Point(50, 50)))
        inner = shapely.box(31, 31, 69, 69)
        for dz in (0.3, 2.0):
            r = solve_window(raised(data, (30.5, 69.5, 30.5, 69.5), dz), BOX, quiet)
            self.profiles_same(base, r, "OSM/lane")
            self.assertEqual(mesh_in(base, inner), mesh_in(r, inner), dz)

    def test_a_covered_footway_over_a_street_is_cover_for_the_street(self):
        """E2: a covered crossing (a canopy over a footway) across a street at its own level:
        the street reads no LiDAR under the canopy, and does not move however it lies there."""
        import shapely
        ways = [("street", {"highway": "service"}, [(0, 50), (100, 50)]),
                ("cross", {"highway": "footway", "footway": "crossing", "covered": "yes"}, [(50, 42), (50, 58)]),
                ("n", {"highway": "footway"}, [(50, 58), (50, 100)]), ("s", {"highway": "footway"}, [(50, 0), (50, 42)])]
        data = town(lambda x, y: 200 + 0.01 * x, ways, [("road", 0, BOXED(0, 100, 46, 54))])
        found, blind, *_, cover = evidence(data)
        c = next(c for c in found if "OSM/street" in c.sources)
        self.assertTrue(cover.at(c, [[50.0, 50.0], [51.5, 50.0]]).all())
        self.assertFalse(cover.at(c, [[53.0, 50.0]])[0])
        self.assertFalse([o for o in c.seen if o[4] == "ipr_lidar" and abs(c.at(np.array([o[0]]))[0][0] - 50) < 2])
        base = solve_window(copy.deepcopy(data), BOX, quiet)
        for dz in (0.3, 2.0):
            self.profiles_same(base, solve_window(raised(data, (48.6, 51.4, 44, 56), dz), BOX, quiet), "OSM/street")

    def test_a_way_at_layer_one_over_a_covered_way_is_a_deck(self):
        """E3: parking aisles at layer 1 over a covered aisle at the ground's level, with no
        survey building or surface there: a deck, reading no LiDAR on it or under it."""
        import shapely
        ways = [("in", {"highway": "service"}, [(0, 50), (30, 50)]), ("low", {"highway": "service", "service": "parking_aisle", "covered": "yes"}, [(30, 50), (70, 50)]),
                ("out", {"highway": "service"}, [(70, 50), (100, 50)]),
                ("west", {"highway": "service"}, [(0, 55), (35, 55)]), ("top", {"highway": "service", "service": "parking_aisle", "layer": "1"}, [(35, 55), (35, 51), (65, 51), (65, 55)]),
                ("east", {"highway": "service"}, [(65, 55), (100, 55)])]
        data = town(lambda x, y: 200 + 0.01 * x, ways)
        found, blind, *_, cover = evidence(data)
        top = next(c for c in found + blind if "OSM/top" in c.sources)
        self.assertTrue(top.bridges)
        self.assertTrue(cover.at(top, [[50.0, 51.0]])[0])
        self.assertFalse([o for o in top.seen if o[4] == "ipr_lidar" and 36 < top.at(np.array([o[0]]))[0][0] < 64])
        base = solve_window(copy.deepcopy(data), BOX, quiet)
        for dz in (0.3, 2.0):
            r = solve_window(raised(data, (36, 64, 47, 54), dz), BOX, quiet)
            self.same(base, r)

    def test_a_roof_street_reads_no_lidar_over_a_covered_way_under_it(self):
        """E3: a street on a roof reads its LiDAR over the survey building, but not where the
        map has a covered way under it: then the way is a deck, whole."""
        import shapely
        import terrain3.corridors as C
        ways = [("top", {"highway": "service", "layer": "1"}, [(0, 50), (100, 50)])]
        for under, told in (([], False), ([("low", {"highway": "service", "covered": "yes"}, [(50, 30), (50, 70)])], True)):
            data = town(lambda x, y: np.full_like(x, 206.0), ways + under, [("building", 0, BOXED(30, 70, 40, 60))])
            cover = C.Cover(data, C.Areas(data), C.matched(data))
            c = C.Corridor("x", "road", shapely.LineString([(0, 50), (100, 50)]), ["OSM/top"])
            self.assertEqual(bool(cover.at(c, [[50.0, 50.0]])[0]), told)
            self.assertEqual(bool(cover.at(c, [[40.0, 50.0]])[0]), told)  # (the whole way is the deck)

    def test_the_open_part_of_a_mostly_covered_service_axis_is_drawn_and_judged(self):
        """E4: a depot's surveyed service axis, 70 m in its hall and 30 m in the open, with no
        heights of its own: the 70 m in the hall is not drawn and told in metres; the 30 m in
        the open is drawn, and judged; faults only on the part not drawn are not scored."""
        from types import SimpleNamespace
        from terrain3_compare.area import scored
        y, x = np.mgrid[0:101, 0:101].astype(float)
        data = {"rails": [{"id": "DI/tram/0", "mode": "tram", "pts": line(0, 50, 100, 50, np.nan)}], "lines": [], "areas": [], "manifest": {},
                "lidar": {"x0": 0, "y0": 0, "z": np.where((x < 70) & (np.abs(y - 50) < 8), 207.0, 200.0)},
                "ways": [{"id": "OSM/hall", "tags": {"railway": "tram", "service": "yard", "covered": "yes"}, "pts": np.array([[0.0, 50], [70, 50]])},
                         {"id": "OSM/yard", "tags": {"railway": "tram", "service": "yard"}, "pts": np.array([[70.0, 50], [100, 50]])}]}
        r = solve_window(data, BOX, quiet)
        gone = r.status["DI/tram/0 (not drawn)"]
        self.assertEqual(gone["status"], "not drawn")
        self.assertGreater(gone["length"], 60)
        self.assertLess(gone["length"], 80)  # (the hall covers its doors too)
        self.assertIn(f"{gone['length']:.0f} m", gone["why"])
        drawn = [p for p in r.profiles if "DI/tram/0" in p.c.sources]
        self.assertTrue(drawn)
        self.assertGreater(sum(p.c.line.length for p in drawn), 20)
        self.assertLess(np.abs(running(r, "DI/tram/0", [10, 20]) - 200).max(), 0.1)
        fake = lambda x_: SimpleNamespace(route="DI/tram/0", at=(x_, 50.0, 200.0), check="floor")
        self.assertEqual([p.at[0] for p in scored([fake(30.0), fake(90.0)], r)], [90.0])

    def test_an_axis_not_drawn_in_two_pieces_tells_the_metres_of_both(self):
        """E4 (87_73): a service axis in two halls with the yard between: what is not drawn is
        told with the metres of both pieces, not of the first."""
        y, x = np.mgrid[0:101, 0:101].astype(float)
        data = {"rails": [{"id": "DI/tram/0", "mode": "tram", "pts": line(0, 50, 100, 50, np.nan)}], "lines": [], "areas": [], "manifest": {},
                "lidar": {"x0": 0, "y0": 0, "z": np.where(((x < 35) | (x > 60)) & (np.abs(y - 50) < 8), 207.0, 200.0)},
                "ways": [{"id": "OSM/hall", "tags": {"railway": "tram", "service": "yard", "covered": "yes"}, "pts": np.array([[0.0, 50], [35, 50]])},
                         {"id": "OSM/yard", "tags": {"railway": "tram", "service": "yard"}, "pts": np.array([[35.0, 50], [60, 50]])},
                         {"id": "OSM/shed", "tags": {"railway": "tram", "service": "yard", "covered": "yes"}, "pts": np.array([[60.0, 50], [100, 50]])}]}
        r = solve_window(data, BOX, quiet)
        gone = r.status["DI/tram/0 (not drawn)"]
        self.assertEqual(len(gone["pieces"]), 2)
        self.assertIn(f"{gone['length']} m", gone["why"])

    def test_a_platforms_note_never_takes_a_drawn_streets_place(self):
        """Gap 6: a platform with no ramp down to a street at its end (nothing tells that
        street's height there) is told of the platform; the street's own entry stays as it is."""
        import shapely
        from terrain3 import afoot as F
        data = Afoot.station(Afoot(), ways=[("lane", {"highway": "service"}, [(2, 30), (4, 50), (10, 50)])])
        r = solve_window(copy.deepcopy(data), BOX, quiet)
        self.assertTrue(r.ledger["OSM/lane"].startswith("solved"), r.ledger["OSM/lane"])
        rails = [p for p in r.profiles if p.c.mode == "rail"]
        _, left = F.platforms(data, rails, Lidar(data["lidar"]), shapely.box(0, 0, 100, 100), shapely.box(0, 40, 14, 60))
        self.assertTrue(left)
        self.assertEqual({w for w, _ in left}, {"OSM/platform"})
        self.assertTrue(all("OSM/lane" in why for _, why in left))

    def test_no_lidar_is_read_inside_a_bore(self):
        """E6 (no change, pinned): a street in a tunnel takes no LiDAR inside its bore, and a
        subway's depth does not follow the ground over it away from where it comes out."""
        import shapely
        r = solve_window(bored(), BOX, quiet)
        self.assertFalse(lidar_seen(r, "OSM/bore", shapely.box(36, 40, 64, 60)))
        station = Afoot.station(Afoot())
        base = solve_window(copy.deepcopy(station), BOX, quiet)
        for dz in (0.3, 2.0):
            r = walks_z(solve_window(raised(station, (47, 53, 26, 44), dz), BOX, quiet))
            self.assertEqual(walks_z(base)["OSM/subway"], r["OSM/subway"], dz)
            for k, z in walks_z(base).items():  # (what comes out on the land may follow it, by a hair here)
                self.assertLess(np.abs(np.subtract(z, r[k])).max(), 1e-3, k)


def siding(ground=lambda x, y: np.full_like(x, 199.8), lift=None, street=None):
    """A surveyed main line along y = 30 at 200 m (its floor 0.2 m lower), and a siding the
    survey hasn't, leaving it north at x = 30; the floor as `ground(x, y)` has it on a 0.5 m
    grid, and a slab `lift` = (y0, y1, z) over the siding. `street`: a mapped street across
    it at that y. (data, {route: (mode, plan)}, Mesh)"""
    ways = [{"id": "OSM/main", "tags": {"railway": "rail"}, "pts": np.array([[0.0, 30], [100, 30]])},
            {"id": "OSM/siding", "tags": {"railway": "rail", "service": "siding"}, "pts": np.array([[30.0, 30], [30, 100]])}]
    if street is not None:
        ways.append({"id": "OSM/street", "tags": {"highway": "service"}, "pts": np.array([[0.0, street], [100, street]])})
    y, x = np.mgrid[0:101, 0:101].astype(float)
    data = {"rails": [{"id": "DI/main", "mode": "rail", "pts": line(0, 30, 100, 30, 200)}], "lines": [], "areas": [], "ways": ways,
            "lidar": {"x0": 0, "y0": 0, "z": ground(x, y)}, "manifest": {}}
    gy, gx = np.mgrid[20:100.5:0.5, 20:40.5:0.5]
    z = ground(gx, gy)
    tri, owner = [], []
    for i in range(gx.shape[0] - 1):
        for j in range(gx.shape[1] - 1):
            a, b, c, d = ((gx[k, l], gy[k, l], z[k, l]) for k, l in ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)))
            tri += [[a, b, c], [a, c, d]]
            owner += ["land", "land"]
    if lift:
        y0, y1, h = lift
        tri += [[(25, y0, h), (35, y0, h), (35, y1, h)], [(25, y0, h), (35, y1, h), (25, y1, h)]]
        owner += ["slab", "slab"]
    return data, {"OSM/siding": ("rail", [[30.0, 34], [30, 100]])}, Mesh(np.array(tri), owner)


class Unsurveyed(unittest.TestCase):
    """Service track the survey never draws is no fault (owner), but it is judged all the same,
    and told apart: its grade, its kinks, its ends on the surveyed lines it leaves, and nothing
    in its way (a track under the ground)."""

    def checks(self, *a, **k):
        from terrain3.expect import unsurveyed
        data, tracks, mesh = siding(*a, **k)
        out = unsurveyed(data, BOX, mesh, tracks)
        self.assertEqual(set(out["routes"]), {"OSM/siding"})
        return out, {p.check for p in out["findings"]}

    def test_a_siding_within_its_limits_is_told_clean(self):
        out, found = self.checks()
        self.assertEqual(found, set())
        self.assertEqual(out["routes"]["OSM/siding"]["height from"], "pinned to DI/main")
        self.assertEqual(out["routes"]["OSM/siding"]["ends met"], ["DI/main"])
        bend = lambda y: np.clip(y - 50, 0, 30)
        out, found = self.checks(lambda x, y: 199.8 + 0.0005 * bend(y) ** 2 + 0.03 * np.maximum(y - 80, 0))
        self.assertEqual(found, set())  # (up to 3 % on a vertical curve of 1000 m: within a siding's limits)

    def test_a_siding_too_steep_or_kinked_is_told(self):
        out, found = self.checks(lambda x, y: 199.8 + 0.06 * np.maximum(y - 50, 0))
        self.assertEqual(found, {"grade", "kink"})
        kink = [p for p in out["findings"] if p.check == "kink"]
        self.assertLess(np.hypot(*(np.array([p.at[:2] for p in kink]) - [30, 50]).T).max(), CHORD_TOLD)

    def test_a_siding_off_the_line_it_leaves_is_told_at_that_end(self):
        out, found = self.checks(lambda x, y: np.where(y < 32, 199.8, 200.3))
        self.assertEqual(found, {"end"})
        (p,) = [p for p in out["findings"] if p.check == "end"]
        self.assertIn("+0.50 m from DI/main", p.detail)
        self.assertLess(abs(p.at[1] - 34), 0.1)

    def test_a_siding_under_the_ground_is_told(self):
        out, found = self.checks(lift=(60, 70, 201.5))
        self.assertEqual(found, {"clearance"})

    def test_a_level_crossing_is_no_kink(self):
        """A street across it at its level is as high as the rail's head, not its bed."""
        out, found = self.checks(lambda x, y: np.where(np.abs(y - 60) < 3, 200.0, 199.8), street=60)
        self.assertEqual(found, set())

    def test_it_is_told_apart_from_the_faults(self):
        from types import SimpleNamespace
        from terrain3.expect import unsurveyed
        from terrain3_compare.area import report, totals
        data, tracks, mesh = siding(lambda x, y: 199.8 + 0.06 * np.maximum(y - 50, 0))
        served = unsurveyed(data, BOX, mesh, tracks)
        r = SimpleNamespace(blind=[], mesh=SimpleNamespace(t=[]), status={})
        rep = report({"ways": [], "rails": []}, BOX, r, {"routes": {}}, [], served)
        self.assertEqual((rep["status"], rep["clusters"]), ("clean", {}))
        told = rep["unsurveyed track"]
        self.assertEqual((told["routes"], told["checks"]), (1, {"grade": 1, "kink": 1}))
        self.assertGreater(told["clusters"], 0)
        self.assertEqual(totals([rep, rep])["unsurveyed track"]["routes"], 2)

    def test_lidar_is_never_open_inside_a_covered_area(self):
        """A way under cover mapped as an area (a canopy, a covered platform) shuts LiDAR over
        the whole of it, not only within reach of its outline; an area in the open shuts none."""
        import shapely
        from terrain3.expect import lidar_open
        ring = np.array([[0.0, 0], [40, 0], [40, 40], [0, 40], [0, 0]])
        shut = lambda tags: bool(shapely.intersects_xy(lidar_open({"areas": [], "ways": [{"id": "OSM/a", "tags": tags, "pts": ring}]}), 20.0, 20.0))
        self.assertTrue(shut({"highway": "pedestrian", "area": "yes", "covered": "yes"}))
        self.assertTrue(shut({"railway": "platform", "covered": "yes"}))
        self.assertFalse(shut({"highway": "pedestrian", "area": "yes"}))
        self.assertFalse(shut({"highway": "service", "covered": "yes"}))  # (a closed way that is a line: a loop under a roof of its own width)


CHORD_TOLD = 12.0  # m: a kink is told within a chord and a bit of where the grade changes


class HiddenLidar(unittest.TestCase):
    def test_nothing_beside_a_deck_reads_the_lidar_under_it(self):
        """E1: LiDAR under a deck is never read: not as a height beside it (bilinear reads reach
        a cell in), nor in the spread (a cell's neighbours) that tells open ground."""
        import shapely
        z = np.full((40, 40), 200.0)
        deck = shapely.box(15, -1, 25, 41)
        raised = z.copy()
        raised[:, 16:25] += 5.0
        a = Lidar({"x0": 0.0, "y0": 0.0, "z": z}, hide=deck)
        b = Lidar({"x0": 0.0, "y0": 0.0, "z": raised}, hide=deck)
        xy = np.array([[14.2, 10.0], [13.5, 20.0], [25.6, 30.0], [27.0, 5.0], [20.0, 20.0]])
        self.assertLess(np.abs(a.at(xy) - b.at(xy)).max(), 1e-9)
        self.assertLess(np.abs(a.at(xy, a.range) - b.at(xy, b.range)).max(), 1e-9)


class Crests(unittest.TestCase):
    """Wall or kerb by the surveyed line a step stands on, not by its rise (the plan's step 4:
    steps of 0.32-0.46 m flipped between the two against a 0.35 m threshold)."""

    def drawn(self, lines, high, low=200.0):
        """Two cells side by side, the floor at `low` for x < 0 and `high` beyond: what the
        step between is drawn as, and what it stands on."""
        import shapely
        from terrain3.build import crest
        from terrain3.solid import compile_
        made = [shapely.box(-4, 0, 0, 10), shapely.box(0, 0, 4, 10)]
        m = compile_(made, lambda k, xy: [(np.full(len(xy), [low, high][k]), (f"f{k}", "asphalt", 0), None, "")], crest(lines))
        kinds = {k for k in m.kind if k not in ("asphalt",)}
        return kinds, {s[0] for s in m.steps}

    @staticmethod
    def line(kind, z, x=0.0):
        return {"id": kind, "kind": kind, "sort": "2" if kind == "transport edge" else None, "level": 0, "pts": np.array([[x, -1, z], [x, 11, z]])}

    def test_a_step_is_a_wall_or_a_kerb_by_the_surveyed_line_it_stands_on(self):
        self.assertEqual(self.drawn([self.line("transport edge", 200.5)], 200.5), ({"kerb"}, {"kerb"}))  # (was a wall: 0.5 >= 0.35)
        self.assertEqual(self.drawn([self.line("wall", 200.25)], 200.25), ({"wall"}, {"wall"}))  # (was a kerb)
        self.assertEqual(self.drawn([self.line("building edge", 200.0)], 200.2), ({"wall"}, {"wall"}))
        self.assertEqual(self.drawn([self.line("transport edge", 200.4), self.line("wall", 200.4)], 200.4), ({"wall"}, {"wall"}))  # (a wall where both run)
        # On a transport edge a wall's rise is a wall: the edge of a pavement along a bank's top.
        self.assertEqual(self.drawn([self.line("transport edge", 203.0)], 203.0), ({"wall"}, {"kerb"}))

    def test_a_step_on_no_line_is_drawn_by_its_rise_and_told(self):
        self.assertEqual(self.drawn([], 200.2), ({"kerb"}, {None}))
        self.assertEqual(self.drawn([], 200.5), ({"wall"}, {None}))
        # A line 0.4 m off in plan, a culvert's course, and a deck's edge 6 m over the step are not its line.
        self.assertEqual(self.drawn([self.line("transport edge", 200.5, x=0.4)], 200.5), ({"wall"}, {None}))
        self.assertEqual(self.drawn([self.line("culvert course", 200.5)], 200.5), ({"wall"}, {None}))
        self.assertEqual(self.drawn([self.line("transport edge", 206.5)], 200.5), ({"wall"}, {None}))

    def test_steps_are_counted_by_what_they_stand_on(self):
        import shapely
        from types import SimpleNamespace
        from terrain3.build import crests
        mesh = SimpleNamespace(steps=[("wall", "wall", 2.0, 0.3, (1, 1)), ("kerb", "kerb", 3.0, 0.15, (1, 2)), ("kerb", "wall", 1.0, 2.0, (1, 3)),
                                      (None, "wall", 4.0, 0.5, (2, 2)), (None, "kerb", 5.0, 0.1, (2, 3)), (None, "wall", 9.0, 1.0, (50, 50))])
        told = crests(SimpleNamespace(mesh=mesh), shapely.box(0, 0, 10, 10))
        self.assertEqual(told, {"wall m": 2.0, "kerb m": 3.0, "kerb line wall m": 1.0, "none m": 9.0, "none 0.2-0.7 m": 4.0, "none at": [2.0, 2.0]})


class Abutment(unittest.TestCase):
    """Where a deck meets the land that comes up to it (an abutment), the cell has open space
    under the deck at one end and none at the other. A triangle with no space under the deck
    has no floor on the ground's level: the deck's own floor is the ground there, triangle by
    triangle, or the game has no ground under it and takes another's (51_17: owner, 23
    December, E1)."""

    def test_a_triangle_with_no_space_under_the_deck_has_the_deck_as_its_ground(self):
        import shapely
        from terrain3.solid import compile_
        cell = shapely.Polygon([(0, 0), (4, 0), (4, 2), (2, 2), (0, 2)])

        def stack(k, xy):
            deck = np.full(len(xy), 10.0)
            land = np.where(xy[:, 0] <= 2, 10.0, 6.0)  # (the land is at the deck up to x = 2)
            return [(np.minimum(land, deck), ("land/0", "earth", 0), np.maximum(deck - 1.0, np.minimum(land, deck)), "deck/d"), (deck, ("d", "asphalt", 1), None, "")]
        m = compile_([cell], stack)
        t, level, ground = np.asarray(m.t, float), m.level, m.ground
        decks = [k for k, l in enumerate(level) if l == 1]
        self.assertTrue(len(decks) >= 2)
        without = 0
        for k in decks:
            x, y = t[k][:, 0].mean(), t[k][:, 1].mean()
            under = [j for j, l in enumerate(level) if l == 0 and len(floors(t[j][None], x, y))]
            self.assertTrue(under or ground[k], (x, y))  # (a ground under it, or it is the ground)
            self.assertFalse(under and ground[k], (x, y))  # (never both)
            without += not under
        self.assertGreater(without, 0)


class Geometry(unittest.TestCase):
    def test_a_surface_shared_out_where_geos_gives_a_crossed_cell(self):
        """53_71: points along streets lie nearly on one circle, GEOS's Voronoi gives a cell
        that crosses itself, and the union of a street's cells threw (TopologyException). The
        surface is still shared out whole, each part valid."""
        import shapely
        from terrain3.build import voronoi
        at = [("7", (-4059.023740213833, 4926.794619970495)), ("7", (-4057.594930160375, 4927.251239977871)),
              ("7", (-4050.27960774125, 4931.949134207289)), ("7", (-4049.2699769883334, 4933.058478943052)),
              ("23", (-4069.8500000000004, 4769.838304204973))]
        area = shapely.box(-4069.84, 4674.67, -3807.84, 4936.67)
        out = voronoi(area, [(n, shapely.LineString([p, (p[0] + 1e-3, p[1])])) for n, p in at])
        self.assertEqual(set(out), {"7", "23"})
        self.assertTrue(all(g.is_valid for g in out.values()))
        self.assertAlmostEqual(sum(g.area for g in out.values()), area.area, 3)
        self.assertAlmostEqual(shapely.union_all(list(out.values())).area, area.area, 3)


class Outlines(unittest.TestCase):
    """No LiDAR is read in a survey building (but by a street on its roof: O2), on or under a
    survey surface over the ground, or under ground-level cover, at their exact outlines: not
    by a bilinear read from just outside, nor by the spread (owner, 23 December)."""
    same = Classifiers.same

    def test_no_read_beside_a_building_a_surface_or_a_cover_reaches_in_but_a_roof_streets(self):
        """A synthetic building, a level 1 survey surface, a covered footway and a covered area,
        at non-integer outlines: LiDAR raised at their exact outlines changes no height read
        outside them (bilinear, a cell in) nor the spread there; nor does the roof of a second
        building, with a street mapped on it (O2): that street alone still reads its roof."""
        import shapely
        from terrain3 import corridors as C
        from terrain3.corridors import unread
        house_ = shapely.Polygon([(20.4, 54.6), (40.4, 54.6), (40.4, 80.3), (20.4, 80.3)])
        roofed_ = shapely.Polygon([(60.6, 10.6), (90.6, 10.6), (90.6, 30.4), (60.6, 30.4)])
        surface = shapely.Polygon([(66.3, 54.7), (88.6, 54.7), (88.6, 70.2), (66.3, 70.2)])
        canopy = [(5.3, 30.0), (5.3, 46.4)]
        hall = [(45.3, 85.3), (55.7, 85.3), (55.7, 95.6), (45.3, 95.6), (45.3, 85.3)]
        data = town(lambda x, y: 200 + 0 * x, [("walk", {"highway": "footway", "covered": "yes"}, canopy), ("hall", {"highway": "pedestrian", "area": "yes", "covered": "yes"}, hall),
                                              ("top", {"highway": "service", "layer": "1"}, [(62.0, 20.0), (89.0, 20.0)])],
                    [("pavement", 1, [tuple(c) for c in surface.exterior.coords[:-1]])])
        for n, g in enumerate((house_, roofed_)):
            data["areas"].append({"kind": "building", "level": 0, "id": f"area/house{n}", "rings": [np.array(g.exterior.coords, float)]})
        hide = unread(data)
        y, x = np.mgrid[0:101, 0:101].astype(float)
        for g in (house_, roofed_, surface, shapely.LineString(canopy).buffer(2.0), shapely.Polygon(hall)):
            raised_ = np.where(shapely.contains_xy(g, x, y), data["lidar"]["z"] + 0.3, data["lidar"]["z"])
            a = Lidar(data["lidar"], hide=hide)
            b = Lidar({**data["lidar"], "z": raised_}, hide=hide)
            ring = g.buffer(1.5).difference(g.buffer(0.01))
            pts = shapely.get_coordinates(shapely.line_interpolate_point(ring.exterior, np.arange(0, ring.exterior.length, 0.37)))
            pts = np.vstack([pts, shapely.get_coordinates(shapely.line_interpolate_point(g.buffer(0.05).exterior, np.arange(0, g.buffer(0.05).exterior.length, 0.37)))])
            self.assertLess(np.abs(a.at(pts) - b.at(pts)).max(), 1e-9, g.bounds)
            self.assertLess(np.abs(a.at(pts, a.range) - b.at(pts, b.range)).max(), 1e-9, g.bounds)
        # (O2: the roof street's own LiDAR, over its building, is still read.)
        raised_ = np.where(shapely.contains_xy(roofed_, x, y), data["lidar"]["z"] + 0.3, data["lidar"]["z"])
        a, b = Lidar(data["lidar"], hide=hide), Lidar({**data["lidar"], "z": raised_}, hide=hide)
        on, top = np.array([[70.0, 20.0], [80.0, 20.5]]), C.Corridor("top", "road", shapely.LineString([(62, 20), (89, 20)]), ["OSM/top"])
        a, b = (C.Cover(data, C.Areas(data), C.matched(data), v).heights(top, on) for v in (a, b))
        self.assertGreater(np.abs(b - a).min(), 0.29)


class Sources(unittest.TestCase):
    def test_nothing_of_v2_is_used(self):
        """No module of the solver may import the pipeline's, or read what it made."""
        for f in Path(__file__).parent.joinpath("terrain3").glob("*.py"):
            text = f.read_text(encoding="utf-8")
            for name in ("terrain_fields", "dtm_heights", "rail_tunnels", "praha_now", "public/data", "ipr_terrain"):
                self.assertNotIn(name, text, f.name)
            for line in text.splitlines():
                if line.startswith(("import ", "from ")) and not line.startswith("from ."):
                    self.assertIn(line.split()[1].split(".")[0], ALLOWED, f"{f.name}: {line}")

    def test_no_place_is_named_in_the_solver(self):
        """Coordinates and ids belong in fixtures."""
        import re
        site = json.loads(SITES.read_text(encoding="utf-8"))["prague"]
        for f in Path(__file__).parent.joinpath("terrain3").glob("*.py"):
            text = f.read_text(encoding="utf-8")
            self.assertEqual(re.findall(r"\b(?:1000\d{9}|w\d{7,}|50\.10\d+|14\.48\d+)\b", text), [], f.name)
        self.assertIn("output", site)

    def test_only_running_track_counts_as_unread(self):
        """Service, covered and tunnel track have no axis to be read; a run of running track
        with none is told in metres, not refused (each route of it falls back)."""
        import shapely
        from terrain3.sources import unread
        track = lambda i, y, **t: {"id": i, "tags": {"railway": "rail", **t}, "pts": np.array([[0.0, y], [100, y]])}
        ways = [track("main", 0), track("siding", 20, service="siding"), track("hall", 40, covered="yes"), track("bore", 60, tunnel="yes")]
        rails = [{"mode": "rail", "pts": np.array([[0.0, 0, 200], [100, 0, 201]])}]
        self.assertEqual(unread(rails, ways, shapely.box(0, -10, 100, 100))["rail"], [100.0, 0.0])
        self.assertEqual(unread(rails, ways + [track("moved", 8)], shapely.box(0, -10, 100, 100))["rail"], [200.0, 100.0])


class ReaderOutlines(unittest.TestCase):
    """Outlines are polygons, and only polygons, from the reader on (docs/terrain-v3-city.md,
    Phase 0 step 3)."""

    def area(self, ring, holes=(), id_="ZPS/1/0"):
        return {"id": id_, "kind": "pavement", "level": 0, "rings": [np.array(ring, float), *(np.array(h, float) for h in holes)]}

    def test_an_outline_that_folds_back_keeps_its_polygon(self):
        import shapely
        from terrain3.sources import mended
        # (A spike out and back along one edge: make_valid alone gives a polygon and a line.)
        a = self.area([(0, 0), (10, 0), (10, 10), (0, 10), (0, 0), (0, -3), (0, 0)])
        self.assertEqual(shapely.make_valid(shapely.Polygon(a["rings"][0])).geom_type, "GeometryCollection")
        out, ids = mended([a])
        self.assertEqual(ids, ["ZPS/1/0"])
        self.assertEqual(len(out), 1)
        g = shapely.Polygon(out[0]["rings"][0], out[0]["rings"][1:])
        self.assertTrue(g.is_valid)
        self.assertAlmostEqual(g.area, 100.0)

    def test_an_outline_that_crosses_itself_is_both_its_parts(self):
        import shapely
        from terrain3.sources import mended
        out, _ = mended([self.area([(0, 0), (10, 10), (10, 0), (0, 10), (0, 0)])])
        self.assertEqual(sorted(a["id"] for a in out), ["ZPS/1/0", "ZPS/1/0~1"])
        self.assertAlmostEqual(sum(shapely.Polygon(a["rings"][0]).area for a in out), 50.0)

    def test_a_sliver_is_no_place_and_a_sound_outline_is_left_alone(self):
        from terrain3.sources import mended
        sound = self.area([(0, 0), (10, 0), (10, 10), (0, 10), (0, 0)], [[(2, 2), (4, 2), (4, 4), (2, 4), (2, 2)]])
        sliver = self.area([(0, 0), (5, 0), (5, 0.001), (0, 0.001), (0, 0)], id_="ZPS/2/0")
        out, ids = mended([sound, sliver])
        self.assertIs(out[0], sound)
        self.assertEqual((len(out), ids), (1, ["ZPS/2/0"]))

    def test_the_faces_cut_along_an_outline_read_without_the_reader(self):
        from terrain3.faces import outline
        a = self.area([(0, 0), (10, 0), (10, 10), (0, 10), (0, 0), (0, -3), (0, 0)])
        b = outline(a).boundary
        self.assertIsNotNone(b)
        self.assertAlmostEqual(b.length, 40.0)


class ReaderAxes(unittest.TestCase):
    """Axes shorter than JOIN and axes recorded twice, at read time."""

    def rail(self, id_, *pts, mode="tram"):
        return {"id": id_, "mode": mode, "pts": np.array(pts, float)}

    def test_join_is_the_corridors(self):
        from terrain3 import corridors, sources
        self.assertEqual(sources.JOIN, corridors.JOIN)

    def test_an_axis_shorter_than_join_is_the_point_where_its_neighbours_meet(self):
        from terrain3.corridors import chains
        from terrain3.sources import pointed
        a = self.rail("a", (0, 0, 200), (50, 0, 201))
        stub = self.rail("stub", (50.2, 0, 201.1), (50.6, 0, 201.1))
        b = self.rail("b", (50.8, 0, np.nan), (100, 0, 202))
        out, gone = pointed([a, stub, b])
        self.assertEqual(gone, ["stub"])
        self.assertEqual([r["id"] for r in out], ["a", "b"])
        np.testing.assert_allclose(out[0]["pts"][-1], [50.4, 0, 201])
        np.testing.assert_allclose(out[1]["pts"][0], [50.4, 0, 201.1])
        self.assertEqual([ids for _, ids in chains([(r["id"], r["pts"]) for r in out])], [["a", "b"]])
        self.assertEqual(a["pts"][-1, 0], 50)  # (the record read is not changed)

    def test_an_axis_recorded_twice_is_kept_once_with_its_heights(self):
        from terrain3.sources import once
        bare = self.rail("old", (0, 0, np.nan), (40, 0, np.nan), (80, 0, np.nan))
        copy = self.rail("new", (0, 0.05, 200), (20, 0.05, 201), (40, 0.05, 202), (60, 0.05, 203), (80.3, 0.05, 204))
        other = self.rail("other", (0, 4, 200), (80, 4, 204))
        out, gone = once([bare, copy, other])
        self.assertEqual(gone, {"old": "new"})
        self.assertEqual(sorted(r["id"] for r in out), ["new", "other"])
        self.assertEqual(np.isfinite(next(r for r in out if r["id"] == "new")["pts"][:, 2]).sum(), 5)

    def test_an_axis_recorded_again_in_pieces_is_one_axis_with_their_heights(self):
        from terrain3.sources import once
        whole = self.rail("whole", (0, 0, np.nan), (80, 0, np.nan))
        p1 = self.rail("p1", (0, 0.05, 200), (30, 0.05, 201))
        p2 = self.rail("p2", (30, 0.05, 201), (55, 0.05, 202), (80, 0.05, 203))
        out, gone = once([whole, p1, p2])
        self.assertEqual(gone, {"p1": "whole", "p2": "whole"})
        self.assertEqual([r["id"] for r in out], ["whole"])
        p = out[0]["pts"]
        self.assertTrue(np.isfinite(p[:, 2]).all())
        np.testing.assert_allclose(p[:, 1], 0)  # (its course is the whole axis')
        np.testing.assert_allclose(np.interp(55, p[:, 0], p[:, 2]), 202)

    def test_a_track_beside_or_branching_off_another_is_not_a_copy(self):
        from terrain3.sources import once
        main = self.rail("main", (0, 0, 200), (200, 0, 204), mode="rail")
        piece = self.rail("piece", (50, 0.05, 201), (120, 0.05, 202.4), mode="rail")  # (only part of it)
        tram = self.rail("tram", (0, 0.05, 200), (200, 0.05, 204))  # (another mode)
        out, gone = once([main, piece, tram])
        self.assertEqual((len(out), gone), (3, {}))

    def test_cleaning_twice_changes_nothing_more(self):
        from terrain3.sources import clean
        d = {"rails": [self.rail("old", (0, 0, np.nan), (80, 0, np.nan)), self.rail("new", (0, 0.05, 200), (80, 0.05, 204)),
                       self.rail("stub", (80.2, 0, 204), (80.5, 0, 204))],
             "areas": [ReaderOutlines.area(None, [(0, 0), (10, 10), (10, 0), (0, 10), (0, 0)])]}
        once_ = clean(d)
        self.assertEqual({k: len(v) for k, v in once_["manifest"]["cleaned"].items()}, {"outlines mended": 1, "axes shorter than JOIN": 1, "axes recorded twice": 1})
        again = clean(copy.deepcopy(once_))
        self.assertEqual({k: len(v) for k, v in again["manifest"]["cleaned"].items()}, {"outlines mended": 0, "axes shorter than JOIN": 0, "axes recorded twice": 0})


class ReaderGuards(unittest.TestCase):
    """What a window with nothing in it, or a track that is only a point, must not break."""

    def test_a_window_with_nothing_to_solve_is_solved(self):
        from terrain3.fit import Strip, solve
        z, report = solve([], [])
        self.assertEqual((len(z), report["unknowns"], report["turns"]), (0, 0, 0))

    def test_a_strip_with_no_observations_settles(self):
        from terrain3.fit import Strip, solve
        z, report = solve([Strip("a", 20.0, 10.0)], [])
        self.assertTrue(np.isfinite(z).all())

    def test_a_track_runs_on_across_a_tiles_edge(self):
        """Two tiles built each alone, the axis read from another start in each: at the edge the
        rails, their webs and the ballast of the two meet exactly, and the sleepers go on at
        their own spacing. A track's end inside a tile has its rails to the very end."""
        import shapely
        from terrain3.payload import TIES, tracks

        class C:
            mode = "rail"

            def __init__(self, line):
                self.line = line

            def at(self, s):
                return shapely.get_coordinates(shapely.line_interpolate_point(self.line, s))

        class P:
            bed = 0.2

            def __init__(self, line):
                self.c = C(line)

            def running(self, s):
                return 200 + 0.01 * self.c.at(s)[:, 0]
        # (A curve of 200 m radius that crosses x = 100 askew, from two starts, 0.37 m apart in step.)
        turn = np.radians(np.arange(20, 60, 0.5))
        whole = shapely.LineString(np.column_stack([-40 + 200 * np.sin(turn), 200 * np.cos(turn)]))
        at = whole.project(whole.intersection(shapely.LineString([(100, 0), (100, 300)])))
        parts = [shapely.ops.substring(whole, at - 40.13, at + 30), shapely.ops.substring(whole, at - 30.5, whole.length)]
        grid = (np.arange(0, 301, 100.0), np.arange(0, 301, 100.0))
        made = [tracks([P(l)], shapely.box(x, 100, x + 100, 200), grid) for l, x in zip(parts, (0, 100))]
        s = [{k: whole.project(shapely.points(np.array([t for q, t in m if q == k])[:, :, :2])) - at for k in ("head", "web", "bed", "sleeper")} for m, _, _ in made]
        for k in ("head", "web", "bed"):
            self.assertAlmostEqual(s[0][k].max(), 0, delta=0.01)
            self.assertAlmostEqual(s[1][k].min(), 0, delta=0.01)
        rim = [{tuple(np.round(v, 6)) for q, t in m if q in ("head", "web", "bed") for v in t if abs(whole.project(shapely.Point(v[:2])) - at) < 0.01} for m, _, _ in made]
        self.assertEqual(rim[0], rim[1])
        self.assertGreaterEqual(len(rim[0]), 10)
        middles = np.sort(np.concatenate([x["sleeper"].reshape(-1, 6, 3).mean((1, 2)) for x in s]))
        self.assertLess(np.abs(np.diff(middles) - TIES).max(), 0.03)
        # (Which tile draws it is said by the axis: a sleeper's end over the edge is still its own tile's.)
        self.assertTrue((made[0][2][:, 0] < 100).all() and (made[1][2][:, 0] > 100).all())
        self.assertEqual([len(m) for m, _, _ in made], [len(h) for _, _, h in made])
        self.assertAlmostEqual(s[1]["head"].max(), whole.length - at, delta=0.05)

    def test_a_tiles_file_has_its_own_tracks_to_the_edge(self):
        """Written tile by tile: each file's rails, webs and ballast end at the edge between them,
        which is no whole metre along the track (they ended at the last whole one). A track
        beside an edge has both its rails in its own tile's file, the one over the edge too."""
        r = solve_window(crossing(), BOX, quiet)
        ends, over = [], []
        for k, box in (("0_1", [10, 10, 50.4, 90]), ("1_1", [50.4, 10, 90, 90])):
            with tempfile.TemporaryDirectory() as to:
                write(Path(to), r, crossing(), [box], 40, {"origin": [-10.4, 0.0]})
                blob = gzip.decompress((Path(to) / "tiles" / f"{k}.solved.bin.gz").read_bytes())
            size = struct.unpack("<I", blob[:4])[0]
            at = 4 + size
            for d in json.loads(blob[4:4 + size])["draw"]:
                t = np.frombuffer(blob, "<f4", d["triangles"] * 9, at).reshape(-1, 3)
                if d["kind"] == "head" and (t[:, 2] < 205).any():
                    over.append((k, round(float(t[t[:, 2] < 205, 0].max()), 3)))
                t = t[(np.abs(t[:, 1] - 50) < 2) & (t[:, 2] > 205)]
                if d["kind"] in ("head", "web", "bed") and len(t):
                    ends.append((d["kind"], k, round(float(t[:, 0].max() if k == "0_1" else t[:, 0].min()), 3)))
                at += d["triangles"] * 48
        self.assertEqual(sorted(ends), sorted((kind, k, 50.4) for kind in ("head", "web", "bed") for k in ("0_1", "1_1")))
        self.assertEqual(over, [("0_1", 50.792)])

    def test_a_track_shorter_than_two_joins_has_no_rails(self):
        import shapely
        from terrain3.payload import tracks

        class C:
            def __init__(self, length):
                self.mode, self.line = "rail", shapely.LineString([(0, 0), (length, 0)])

            def at(self, s):
                return np.column_stack([s, np.zeros(len(s))])

        class P:
            bed = 0.2

            def __init__(self, length):
                self.c = C(length)

            def running(self, s):
                return np.full(len(s), 200.0)
        made, axes, _ = tracks([P(0.3), P(1.0)], shapely.box(-10, -10, 10, 10))
        self.assertEqual((made, axes), ([], []))
        made, axes, _ = tracks([P(8.0)], shapely.box(-10, -10, 10, 10))
        self.assertTrue(made and axes)


class ReaderCounts(unittest.TestCase):
    """A package read wrong fails the read, not the solve."""

    def everything(self, kinds):
        from terrain3.sources import EVERY
        return {t: 5 for t in EVERY if t in kinds}

    def test_a_package_with_every_class_it_should_have_passes(self):
        from terrain3.sources import AREAS, LINES, counted
        counted("lines", self.everything(LINES))
        counted("areas", {**self.everything(AREAS), "010000002403": 3})

    def test_a_package_with_nothing_or_without_a_class_every_district_has_fails(self):
        from terrain3.sources import AREAS, LINES, counted
        with self.assertRaisesRegex(ValueError, "no objects"):
            counted("empty", {})
        lines = self.everything(LINES)
        lines["010000016802"] = 0
        with self.assertRaisesRegex(ValueError, "wall"):
            counted("lines", lines)
        areas = self.everything(AREAS)
        del areas["010000021503"]
        with self.assertRaisesRegex(ValueError, "green"):
            counted("areas", areas)

    def test_a_class_missing_from_whole_districts_is_checked_over_the_city(self):
        from terrain3.sources import AREAS, AXES, LINES, city
        full = {"a": {**{t: 1 for t in (*LINES, *AREAS)}}, "b_DI": {m: 2 for m in AXES}}
        self.assertEqual(city(full)["tram"], 2)
        full["b_DI"]["tram"] = 0
        with self.assertRaisesRegex(ValueError, "tram axes"):
            city(full)

    def test_objects_in_reads_a_package_and_checks_it(self):
        import shapely
        import sqlite3
        import struct
        import zipfile
        from terrain3.sources import EVERY, LINES, objects_in

        def blob(g):
            x0, y0, x1, y1 = g.bounds
            return b"GP\x00\x03" + struct.pack("<i4d", 5514, x0, x1, y0, y1) + shapely.to_wkb(g)
        with tempfile.TemporaryDirectory() as tmp:
            def package(tables):
                path = Path(tmp) / f"p{len(list(Path(tmp).glob('*.zip')))}.zip"
                db = sqlite3.connect(Path(tmp) / "p.gpkg")
                db.execute("create table gpkg_contents (table_name text)")
                for name, n in tables.items():
                    db.execute("insert into gpkg_contents values (?)", (name,))
                    db.execute(f'create table "{name}" (ID integer, UrovenUmisteniObjektuZPS integer, shape blob)')
                    for k in range(n):
                        db.execute(f'insert into "{name}" values (?, 0, ?)', (k, blob(shapely.LineString([(k, 0), (k + 1, 1)]))))
                db.commit()
                db.close()
                with zipfile.ZipFile(path, "w") as z:
                    z.write(Path(tmp) / "p.gpkg", "p.gpkg")
                (Path(tmp) / "p.gpkg").unlink()
                return path
            good = package({t: 2 for t in EVERY if t in LINES})
            # (The box sees one object of each class; the check counts all of them.)
            self.assertEqual(len(objects_in((good, (0.5, 0, 0.7, 1)))), len(EVERY & set(LINES)))
            with self.assertRaisesRegex(ValueError, "railing"):
                objects_in((package({t: 2 for t in EVERY if t in LINES and LINES[t] != "railing"}), (-1e9, -1e9, 1e9, 1e9)))


HAVE = (OUT / "prague.json.gz").exists()


def variant(name):
    """One build of the real sites, in a process of its own."""
    site = json.loads(SITES.read_text(encoding="utf-8"))["prague"]
    data = load(OUT / "prague.json.gz")
    if name == "larger":
        data = restrict(data, site["larger"])
    else:
        data = restrict(data, site["solve"])
    if name == "hillside":
        # Every bit of ground that isn't transport, 3 m up and rough.
        z = data["lidar"]["z"]
        free = np.ones(z.shape, bool)
        import shapely
        y, x = np.mgrid[0:z.shape[0], 0:z.shape[1]]
        for a in data["areas"]:
            if a["kind"] in ("road", "rail", "tram", "bridge"):
                g = shapely.Polygon(a["rings"][0], a["rings"][1:]).buffer(2.0)
                shapely.prepare(g)
                free &= ~shapely.contains_xy(g, x + data["lidar"]["x0"], y + data["lidar"]["y0"])
        z[free] += 3 + np.random.default_rng(1).normal(0, 0.3, free.sum())
    r = solve_window(data, site["output"], quiet)
    t, owner, level = np.array(r.mesh.t), np.array(r.mesh.owner), np.array([-9 if v is None else v for v in r.mesh.level])
    probe = {}
    for p in r.profiles:
        s = p.c.s
        xy = p.c.at(s)
        for a, z in zip(np.round(xy, 1), p.running(s)):
            probe[p.c.mode, tuple(a), round(float(z))] = float(z)
    # Solved heights by the source axis, at the axis' own vertices.
    own = {}
    for w in data["rails"]:
        p = next((p for p in r.profiles if w["id"] in p.c.sources), None)
        if p is not None:
            s, t_, _ = p.c.locate(w["pts"][:, :2])
            own[w["id"].split("~")[0]] = [(*np.round(q, 2), float(h)) for q, h in zip(w["pts"][:, :2], p.running(s))]
    result = judge(load(OUT / "prague.json.gz"), site["output"], *(Mesh(t, owner),) * 2)
    # (A path's problems where it goes under a deck into what is open under it: E1.)
    import shapely
    edges = shapely.union_all([p.boundary for _, p in r.decks])
    paths = {w["id"] for w in data["ways"] if w["tags"].get("highway") in ("footway", "path", "cycleway", "steps", "pedestrian")}
    under = [str(p) for p in result["problems"] if p.route.split("#")[0] in paths and len(p.at) >= 2 and edges.distance(shapely.Point(*p.at[:2])) < 1.0]
    return {"problems": [str(p) for p in result["problems"]], "own": own, "routes": len(result["routes"]), "tri": t, "level": level, "owner": owner, "under deck": under}


@lru_cache
def variants():
    names = ["base", "larger", "hillside"]
    with ProcessPoolExecutor(3) as pool:
        return dict(zip(names, pool.map(variant, names)))


@unittest.skipUnless(HAVE, "no records: python -m terrain3.sources")
class Real(unittest.TestCase):
    def heights(self, name):
        v = variants()[name]
        boxes = json.loads(SITES.read_text(encoding="utf-8"))["prague"]["output"]
        inside = lambda x, y: any(a <= x <= c and b <= y <= d for a, b, c, d in boxes)
        return {(i, x, y): z for i, pts in v["own"].items() for x, y, z in pts if inside(x, y)}

    def test_all_routes_pass(self):
        for name, v in variants().items():
            bad = v["problems"]
            if name == "hillside":
                # (Paths over the land go up with it, and so leave the survey they are judged by;
                # and where one goes under a deck, into the open space the survey holds under it
                # (E1), it steps down from the raised land at the deck's edge.)
                bad = [p for p in bad if not p.startswith("evidence: OSM/") and p not in v["under deck"]]
                self.assertLessEqual(len(v["under deck"]), 5)
            self.assertEqual(bad, [], name)
            self.assertGreater(v["routes"], 40)

    def test_a_hillside_does_not_move_transport(self):
        a, b = self.heights("base"), self.heights("hillside")
        self.assertGreater(len(a), 40)
        self.assertLess(max(abs(a[k] - b[k]) for k in a), 0.02)

    def test_a_larger_window_gives_the_same_inside(self):
        a, b = self.heights("base"), self.heights("larger")
        self.assertEqual(set(a), set(b))
        self.assertLess(max(abs(a[k] - b[k]) for k in a), 0.02)


class Trap:
    """LiDAR that may not be read: any use of it raises."""
    def __getattr__(self, k):
        raise AssertionError(f"LiDAR read ({k})")

    def __getitem__(self, k):
        raise AssertionError(f"LiDAR read ({k})")

    def __contains__(self, k):
        raise AssertionError("LiDAR read")


def survey(lines=(), areas=(), ways=(), rails=()):
    """Records for the survey verdict: no LiDAR (a trap) and nothing else."""
    return {"lines": list(lines), "areas": list(areas), "ways": list(ways), "rails": list(rails), "lidar": Trap(), "manifest": {}}


def kerb(name, pts, sort="1", level=0, kind="transport edge"):
    return {"id": name, "kind": kind, "sort": sort, "level": level, "pts": np.array(pts, float)}


def at(v, name, s):
    """The state code of a line's point at station s."""
    from terrain3.verdict import IN
    hit = [c for s0, s1, c in v["lines"][name]["st"] if s0 - 1e-6 <= s <= s1 + 1e-6]
    return max(hit) if hit else None


class Verdict(unittest.TestCase):
    """The survey verdict (terrain3/verdict.py, Phase 0 step 5 part 1): by the record and the
    map, never by LiDAR."""

    def judge(self, data):
        from terrain3.verdict import judge
        return judge(data)

    def test_a_gentle_open_edge_is_in(self):
        from terrain3.verdict import IN
        v = self.judge(survey([kerb("a", line(0, 0, 50, 0, 200, 201, 5.0))]))
        self.assertEqual({c for _, _, c in v["lines"]["a"]["st"]}, {IN})
        self.assertAlmostEqual(sum(s1 - s0 for s0, s1, _ in v["lines"]["a"]["st"]), 50.0, 3)

    def test_a_vertex_two_metres_up_in_one_is_set_aside_as_steep(self):
        from terrain3.verdict import IN, STEEPED, REASON
        v = self.judge(survey([kerb("a", [[0, 0, 200], [10, 0, 200], [11, 0, 202], [12, 0, 200], [20, 0, 200]])]))
        self.assertEqual(at(v, "a", 11.0), STEEPED)
        self.assertEqual((at(v, "a", 5.0), at(v, "a", 15.0)), (IN, IN))
        self.assertIn("steeper than 0.3", REASON[STEEPED])

    def test_a_run_far_over_its_neighbours_is_set_aside_with_their_ids(self):
        from terrain3.verdict import IN, GROSSED
        others = [kerb(f"n{k}", line(0, 3 * k, 60, 3 * k, 200, 200, 5.0)) for k in range(1, 6)]
        v = self.judge(survey([kerb("a", line(0, 0, 60, 0, 275, 275, 5.0))] + others))
        self.assertEqual(at(v, "a", 30.0), GROSSED)
        self.assertTrue(set(v["lines"]["a"]["ids"][str(GROSSED)]) <= {f"n{k}" for k in range(1, 6)})
        self.assertEqual(len(v["lines"]["a"]["ids"][str(GROSSED)]), 3)
        v = self.judge(survey([kerb("a", line(0, 0, 60, 0, 200.6, 200.6, 5.0))] + others))
        self.assertEqual(at(v, "a", 30.0), IN)

    def test_building_edges_do_not_vote(self):
        from terrain3.verdict import IN, CONTRADICTED
        up = lambda kind: [kerb(f"b{k}", line(0, 0.6 * k, 40, 0.6 * k, 204, 204, 5.0), sort=None if kind != "transport edge" else "2", kind=kind) for k in range(1, 6)]
        v = self.judge(survey([kerb("a", line(0, 0, 40, 0, 200, 200, 5.0))] + up("building edge")))
        self.assertEqual(at(v, "a", 20.0), IN)
        # (Five transport edges there would: the same edge is outvoted.)
        v = self.judge(survey([kerb("a", line(0, 0, 40, 0, 200, 200, 5.0))] + up("transport edge")))
        self.assertEqual(at(v, "a", 20.0), CONTRADICTED)

    def test_one_neighbouring_line_is_one_vote_however_many_its_points(self):
        from terrain3.verdict import IN
        dense = kerb("many", line(0, 2, 40, 2, 204, 204, 0.1), sort="2")
        v = self.judge(survey([kerb("a", line(0, 0, 40, 0, 200, 200, 5.0)), dense,
                               kerb("b", line(0, -2, 40, -2, 200, 200, 5.0), sort="2"), kerb("c", line(0, -3, 40, -3, 200, 200, 5.0), sort="2")]))
        self.assertEqual(at(v, "a", 20.0), IN)

    def test_two_levels_with_a_wall_between_or_none_both_stay_in(self):
        from terrain3.verdict import IN, TWO
        rows = [kerb(f"u{k}", line(0, y, 30, y, 203, 203, 5.0), sort="2") for k, y in enumerate((0.0, 1.0, 2.0))]
        rows += [kerb(f"d{k}", line(0, y, 30, y, 200, 200, 5.0), sort="2") for k, y in enumerate((3.0, 4.0, 4.5))]
        wall = kerb("wall", line(-5, 2.5, 35, 2.5, 202, 202, 5.0), sort=None, kind="wall")
        v = self.judge(survey(rows + [wall]))
        for l in rows:
            self.assertEqual(at(v, l["id"], 15.0), IN, l["id"])
            self.assertEqual(v["lines"][l["id"]]["two"], [])
        v = self.judge(survey(rows))
        for l in rows:
            self.assertEqual(at(v, l["id"], 15.0), IN, l["id"])
            self.assertTrue(v["lines"][l["id"]]["two"], l["id"])
        from terrain3.verdict import told
        data = survey(rows)
        data["verdict"] = {"product": "test", "lines": v["lines"], "points": [], "missing": []}
        self.assertTrue(told(data, [[-10, -10, 40, 10]])[TWO])

    def test_a_carriageways_two_edges_that_disagree_are_both_set_aside(self):
        from terrain3.verdict import IN, PAIRED
        road = {"id": "road", "kind": "road", "level": 0, "rings": [np.array([[0, -0.1], [30, -0.1], [30, 7.1], [0, 7.1], [0, -0.1]], float)]}
        for rise, want in ((1.5, PAIRED), (0.3, IN)):
            far = kerb("b", [[0, 7, 200], [5, 7, 200], [10, 7, 200 + rise], [16, 7, 200 + rise], [21, 7, 200], [30, 7, 200]])
            v = self.judge(survey([kerb("a", line(0, 0, 30, 0, 200, 200, 5.0)), far], [road]))
            self.assertEqual((at(v, "a", 13.0), at(v, "b", 13.0)), (want, want), rise)
            self.assertEqual((at(v, "a", 2.0), at(v, "b", 2.0)), (IN, IN), rise)
            if want == PAIRED:
                self.assertEqual(v["lines"]["a"]["ids"][str(PAIRED)], ["b"])
            # (V6: what is in, on the area's outline.)
            self.assertTrue(v["lines"]["a"]["on"] and v["lines"]["b"]["on"])
            self.assertEqual({a for _, _, a in v["lines"]["a"]["on"]}, {"road"})

    def test_an_edge_on_a_wall_line_is_set_aside(self):
        from terrain3.verdict import IN, ON_WALL_LINE
        wall = kerb("wall", line(10, 0.2, 20, 0.2, 201, 201, 5.0), sort=None, kind="wall")
        v = self.judge(survey([kerb("a", line(0, 0, 30, 0, 200, 200, 5.0)), wall]))
        self.assertEqual(at(v, "a", 15.0), ON_WALL_LINE)
        self.assertEqual(at(v, "a", 3.0), IN)
        self.assertEqual(v["lines"]["a"]["ids"][str(ON_WALL_LINE)], ["wall"])

    def test_an_edge_under_a_bridge_is_covered_and_over_a_tunnel_in(self):
        from terrain3.verdict import IN, COVERED
        for tags, want in (({"highway": "primary", "bridge": "yes", "layer": "1"}, COVERED), ({"highway": "primary", "tunnel": "yes", "layer": "-1"}, IN)):
            way = {"id": "w", "tags": tags, "pts": np.array([[25.0, -20], [25, 20]])}
            v = self.judge(survey([kerb("a", line(0, 0, 50, 0, 200, 200, 5.0))], ways=[way]))
            self.assertEqual(at(v, "a", 25.0), want, tags)
            self.assertEqual(at(v, "a", 5.0), IN)

    def test_a_decks_edge_recorded_at_level_0_is_set_aside_one_below_it_covered(self):
        from terrain3.verdict import COVERED, DECK_EDGE
        deck = {"id": "deck", "kind": "road", "level": 1, "rings": [np.array([[0, -4], [50, -4], [50, 4], [0, 4], [0, -4]], float)]}
        rim = kerb("rim", line(0, 0, 50, 0, 206, 206, 5.0), level=1)
        v = self.judge(survey([rim, kerb("a", line(0, 0.2, 50, 0.2, 206, 206, 5.0))], [deck]))
        self.assertEqual(at(v, "a", 25.0), DECK_EDGE)
        v = self.judge(survey([rim, kerb("a", line(0, 0.2, 50, 0.2, 201, 201, 5.0))], [deck]))
        self.assertEqual(at(v, "a", 25.0), COVERED)

    def test_a_slope_up_to_a_terrace_is_no_gross_error(self):
        from terrain3.verdict import IN
        # (Five lines on a terrace 11 m up, 30 m away: a slope of 0.37 at most, no datum error.)
        others = [kerb(f"t{k}", line(0, 30 + 2 * k, 60, 30 + 2 * k, 211, 211, 5.0), sort="2") for k in range(5)]
        v = self.judge(survey([kerb("a", line(0, 0, 60, 0, 200, 200, 5.0))] + others))
        self.assertEqual(at(v, "a", 30.0), IN)

    def test_a_level_0_edge_on_an_upper_line_where_no_deck_is_stays_in(self):
        from terrain3.verdict import IN
        # (An upper line on the ground with nothing under it: no deck, so no deck's edge.)
        v = self.judge(survey([kerb("rim", line(0, 0, 50, 0, 206, 206, 5.0), level=1), kerb("a", line(0, 0.2, 50, 0.2, 206, 206, 5.0))]))
        self.assertEqual(at(v, "a", 25.0), IN)

    def test_an_axis_off_itself_and_its_neighbours_is_set_aside_a_ramp_beside_them_is_not(self):
        from terrain3.verdict import IN, SPIKE
        axis = lambda name, y, z0, z1: {"id": name, "mode": "rail", "pts": line(0, y, 100, y, z0, z1, 5.0)}
        rails = [axis("r0", 0, 200, 200), axis("r1", 4, 200, 200), axis("r2", 8, 200, 200), axis("ramp", 12, 200, 204)]
        rails[1]["pts"][10, 2] = 203.0  # (x = 50)
        v = self.judge(survey(rails=rails))
        bad = {(r, k): c for r, ps in v["rails"].items() for k, x, y, z, c, ids in ps}
        self.assertEqual(bad.get(("r1", 10)), SPIKE)
        self.assertFalse([k for k in bad if k[0] == "ramp"])
        self.assertEqual(sum(c == SPIKE for c in bad.values()), 1)
        # (One axis alone, whatever LiDAR would say of it: the trap is never read.)
        alone = axis("alone", 0, 200, 200)
        alone["pts"][5, 2] = 201.5
        self.assertEqual(self.judge(survey(rails=[alone]))["rails"]["alone"], [])

    def test_a_covered_axis_does_not_vote(self):
        from terrain3.verdict import SPIKE
        axis = lambda name, y: {"id": name, "mode": "rail", "pts": line(0, y, 100, y, 200, 200, 5.0)}
        rails = [axis("r0", 0), axis("r2", 2), axis("r1", 8)]
        rails[2]["pts"][10, 2] = 203.0  # (x = 50)
        hall = {"id": "hall", "tags": {"highway": "footway", "covered": "yes"}, "pts": np.array([[-10.0, 1], [110, 1]])}
        spikes = lambda v: {(r, k) for r, ps in v["rails"].items() for k, x, y, z, c, ids in ps if c == SPIKE}
        self.assertEqual(spikes(self.judge(survey(rails=rails))), {("r1", 10)})
        self.assertEqual(spikes(self.judge(survey(ways=[hall], rails=rails))), set())

    def test_an_axis_voted_on_only_at_one_end_is_not_set_aside_whole(self):
        # (A long climbing axis with other axes, a storey and more apart, only round its first
        # vertices: the gross vote does not cover it, so it says nothing of the whole.)
        climb = {"id": "climb", "mode": "rail", "pts": line(0, 0, 1000, 0, 230, 250, 10.0)}
        junction = [{"id": f"j{k}", "mode": "rail", "pts": line(-30, 2 + k, 20, 2 + k, 260 + k, 260 + k, 5.0)} for k in range(3)]
        v = self.judge(survey(rails=[climb] + junction))
        self.assertEqual(v["rails"]["climb"], [])

    def test_a_run_voted_on_a_small_part_is_set_aside_only_there(self):
        from terrain3.verdict import IN, CONTRADICTED
        # (Three lines 5 m up beside 10 m of a 100 m run: that part is aside, the run split there.)
        up = lambda x1: [kerb(f"u{k}", line(40, k, x1, k, 205, 205, 1.0), sort="2") for k in (1, 2, 3)]
        v = self.judge(survey([kerb("a", line(0, 0, 100, 0, 200, 200, 5.0))] + up(50)))
        self.assertEqual(at(v, "a", 45.0), CONTRADICTED)
        self.assertEqual((at(v, "a", 10.0), at(v, "a", 90.0)), (IN, IN))
        aside = sum(s1 - s0 for s0, s1, c in v["lines"]["a"]["st"] if c == CONTRADICTED)
        self.assertLess(aside, 20.0)
        # (Beside 60 m of it, the votes cover half the run or more: aside whole.)
        v = self.judge(survey([kerb("a", line(0, 0, 100, 0, 200, 200, 5.0))] + [kerb(f"u{k}", line(-5, k, 60, k, 205, 205, 1.0), sort="2") for k in (1, 2, 3)]))
        self.assertEqual((at(v, "a", 45.0), at(v, "a", 90.0)), (CONTRADICTED, CONTRADICTED))

    def test_two_lines_are_too_few_to_contradict(self):
        from terrain3.verdict import IN
        v = self.judge(survey([kerb("a", line(0, 0, 40, 0, 200, 200, 5.0))] + [kerb(f"u{k}", line(0, k, 40, k, 205, 205, 5.0), sort="2") for k in (1, 2)]))
        self.assertEqual(at(v, "a", 20.0), IN)

    def test_a_covered_line_does_not_vote(self):
        from terrain3.verdict import IN, COVERED, CONTRADICTED
        rows = [kerb(f"u{k}", line(0, k, 40, k, 205, 205, 5.0), sort="2") for k in (1, 2, 3)]
        house = {"id": "house", "kind": "building", "level": 0, "rings": [np.array([[-5, 0.5], [45, 0.5], [45, 4], [-5, 4], [-5, 0.5]], float)]}
        v = self.judge(survey([kerb("a", line(0, 0, 40, 0, 200, 200, 5.0))] + rows, [house]))
        self.assertEqual((at(v, "a", 20.0), at(v, "u2", 20.0)), (IN, COVERED))
        # (The same lines in the open outvote it.)
        v = self.judge(survey([kerb("a", line(0, 0, 40, 0, 200, 200, 5.0))] + rows))
        self.assertEqual(at(v, "a", 20.0), CONTRADICTED)

    def test_a_covered_point_is_not_judged(self):
        from terrain3.verdict import COVERED, GROSSED
        # (Under cover, outside the open ground's contest: open lines or axes a storey off do
        # not set it aside.)
        house = {"id": "house", "kind": "building", "level": 0, "rings": [np.array([[-5, -1], [45, -1], [45, 0.5], [-5, 0.5], [-5, -1]], float)]}
        rows = [kerb(f"u{k}", line(0, k, 40, k, 205, 205, 5.0), sort="2") for k in (1, 2, 3)]
        v = self.judge(survey([kerb("a", line(0, 0, 40, 0, 200, 200, 5.0))] + rows, [house]))
        self.assertEqual(at(v, "a", 20.0), COVERED)
        axis = lambda name, y, z: {"id": name, "mode": "rail", "pts": line(0, y, 100, y, z, z, 5.0)}
        rails = [axis("low", 0, 210), axis("o1", 6, 222), axis("o2", 9, 222), axis("o3", 12, 222)]
        deck = {"id": "w", "tags": {"railway": "rail", "bridge": "yes", "layer": "1"}, "pts": np.array([[-10.0, 0], [110, 0]])}
        states = lambda v: {c for r, ps in v["rails"].items() if r == "low" for k, x, y, z, c, ids in ps}
        self.assertEqual(states(self.judge(survey(rails=rails))), {GROSSED})
        self.assertEqual(states(self.judge(survey(ways=[deck], rails=rails))), {COVERED})

    def test_a_line_set_aside_does_not_vote_and_the_passes_settle(self):
        from terrain3.verdict import IN, GROSSED
        # (Three lines 30 m up beside a: aside by the gross vote of the lines round them, so
        # they do not set a aside; a second pass finds it.)
        up = [kerb(f"u{k}", line(0, k, 40, k, 230, 230, 5.0), sort="2") for k in (1, 2, 3)]
        round_ = [kerb(f"g{k}", line(0, y, 40, y, 200, 200, 5.0), sort="2") for k, y in enumerate((10, 14, 18, 22, 26, 30))]
        v = self.judge(survey([kerb("a", line(0, 0, 40, 0, 200, 200, 5.0))] + up + round_))
        self.assertEqual(at(v, "u2", 20.0), GROSSED)
        self.assertEqual(at(v, "a", 20.0), IN)
        self.assertGreater(v["passes"], 1)

    def test_a_block_joined_only_by_jumps_is_set_aside_however_many_its_lines(self):
        from terrain3.verdict import IN, BLOCK, STEEPED
        # (A 55_59 shape: seven lines and a spine 76 m up, more than the lines round them within
        # 40 m, joined to the street below only by a line that jumps.)
        low = [kerb(f"l{k}", line(0, y, 60, y, 200, 200, 5.0)) for k, y in enumerate((-20, -24, -28, 30, 34))]
        block = [kerb(f"b{k}", line(10, 2 * k, 50, 2 * k, 276, 276, 5.0)) for k in range(7)]
        spine = kerb("spine", line(10, 0, 10, 12, 276, 276, 2.0))
        jump = kerb("jump", [[10, -20, 200], [10, -15, 200], [10, -14, 276], [10, 0, 276]])
        lines = low + block + [spine, jump]
        v = self.judge(survey(lines))
        for l in block + [spine]:
            self.assertEqual(at(v, l["id"], 1.0), BLOCK, l["id"])
            self.assertTrue(set(v["lines"][l["id"]]["ids"][str(BLOCK)]) & {f"l{k}" for k in range(5)}, l["id"])
        self.assertEqual((at(v, "jump", 2.0), at(v, "jump", 5.5), at(v, "jump", 15.0)), (IN, STEEPED, BLOCK))
        for l in low:
            self.assertEqual(at(v, l["id"], 30.0), IN, l["id"])
        # (Without the jump nothing joins them: the block outvotes the street (the gross rule's
        # count alone, as before), so the jump is what tells them apart.)
        v = self.judge(survey(low + block + [spine]))
        self.assertEqual(at(v, "b3", 20.0), IN)
        # (A stretch of the block under a survey building stays covered: outside the contest.)
        from terrain3.verdict import COVERED
        house = {"id": "house", "kind": "building", "level": 0, "rings": [np.array([[38, 5], [52, 5], [52, 7], [38, 7], [38, 5]], float)]}
        v = self.judge(survey(lines, [house]))
        self.assertEqual((at(v, "b3", 5.0), at(v, "b3", 35.0)), (BLOCK, COVERED))

    def test_a_network_ten_times_a_block_is_no_party_to_its_jump(self):
        from terrain3.verdict import IN, BLOCK
        # (The street round the block is one network of 12 km, joined at its far end, with one
        # jump to it: it judges the block, though the block outnumbers it near by.)
        low = [kerb(f"l{k}", line(-1500, y, 1500, y, 200, 200, 25.0)) for k, y in enumerate((-20, -24, 30, 34))]
        ties = [kerb(f"tie{k}", line(-1400, a, -1400, b, 200, 200, 2.0)) for k, (a, b) in enumerate(((-20, -24), (-24, 30), (30, 34)))]
        block = [kerb(f"b{k}", line(10, 2 * k, 50, 2 * k, 276, 276, 5.0)) for k in range(7)]
        spine = kerb("spine", line(10, 0, 10, 12, 276, 276, 2.0))
        jump = kerb("jump", [[10, -20, 200], [10, -15, 200], [10, -14, 276], [10, 0, 276]])
        v = self.judge(survey(low + ties + block + [spine, jump]))
        for l in block + [spine]:
            self.assertEqual(at(v, l["id"], 1.0), BLOCK, l["id"])
        for l in low:
            self.assertEqual(at(v, l["id"], 1530.0), IN, l["id"])

    def test_a_suspect_group_far_from_the_survey_round_it_only_in_part_is_no_block(self):
        from terrain3.verdict import IN, BLOCK
        # (The street the block jumps to is a suspect too; a terrace beside one end of it is far
        # from its last points, not from most of them.)
        low = [kerb(f"l{k}", line(0, y, 120, y, 200, 200, 5.0)) for k, y in enumerate((-20, -24, -28, -32, 30, 34))]
        block = [kerb(f"b{k}", line(10, 2 * k, 50, 2 * k, 276, 276, 5.0)) for k in range(7)]
        spine = kerb("spine", line(10, 0, 10, 12, 276, 276, 2.0))
        jump = kerb("jump", [[10, -20, 200], [10, -15, 200], [10, -14, 276], [10, 0, 276]])
        terrace = [kerb(f"t{k}", line(110, y, 120, y, 225, 225, 2.0), sort="2") for k, y in enumerate((-40, -41, -42, -43))]
        v = self.judge(survey(low + block + [spine, jump] + terrace))
        self.assertEqual(at(v, "b3", 20.0), BLOCK)
        self.assertEqual((at(v, "l0", 5.0), at(v, "l0", 118.0), at(v, "jump", 2.0)), (IN, IN, IN))

    def test_a_terrace_up_a_stair_is_no_block(self):
        from terrain3.verdict import IN, STEEPED, statics
        # (25 m up a stair over 40 m, far steeper than a street but no jump beyond a slope of
        # one: nothing is suspect. A jump of 76 m over 1 m is one.)
        low = [kerb(f"l{k}", line(0, y, 60, y, 200, 200, 5.0)) for k, y in enumerate((-30, -34, -38))]
        top = [kerb(f"t{k}", line(10, 15 + 2 * k, 50, 15 + 2 * k, 225, 225, 5.0)) for k in range(5)]
        spine = kerb("spine", line(10, 15, 10, 23, 225, 225, 2.0))
        stair = kerb("stair", [[10, -30, 200], [10, -25, 200], [10, 15, 225], [10, 20, 225]], sort="2")
        data = survey(low + top + [spine, stair])
        v = self.judge(data)
        for l in low + top + [spine]:
            self.assertEqual(at(v, l["id"], 2.0), IN, l["id"])
        self.assertEqual((at(v, "stair", 2.0), at(v, "stair", 25.0), at(v, "stair", 48.0)), (IN, STEEPED, IN))
        links = statics(data, {"stair"})["lines"]["stair"]["links"]
        self.assertIn(("stair", 0, "stair", 1, False), links)
        self.assertIn(("stair", 1, "spine", 0, False), links)
        stair["pts"][2, 1] = -24.0
        stair["pts"][2:, 2] = 276.0
        links = statics(survey(low + top + [spine, stair]), {"stair"})["lines"]["stair"]["links"]
        self.assertIn(("stair", 0, "stair", 1, True), links)
        self.assertIn(("stair", 1, "spine", 0, True), links)

    def test_a_point_two_other_lines_agree_with_is_on_a_level_of_its_own(self):
        from terrain3.verdict import IN
        rows = [kerb("a", line(0, 0, 40, 0, 200, 200, 5.0))] + [kerb(f"s{k}", line(0, y, 40, y, 200, 200, 5.0), sort="2") for k, y in enumerate((0.5, 1.0))]
        rows += [kerb(f"u{k}", line(0, y, 40, y, 205, 205, 5.0), sort="2") for k, y in enumerate((1.5, 2.0, 2.5, 3.0, 3.5))]
        v = self.judge(survey(rows))
        self.assertEqual(at(v, "a", 20.0), IN)
        self.assertTrue(v["lines"]["a"]["two"])

    def test_two_parts_that_set_each_other_aside_both_stay_in(self):
        from terrain3.verdict import IN, CONTRADICTED, second, released
        part = (0, 0, 9)
        recs = {"a": {"local": {part: {"b": 8, "c": 2}}, "two": []}, "b": {"local": {part: {"a": 9}}, "two": []}, "c": {"local": {}, "two": []}}
        second(recs)
        self.assertEqual([p for p, _ in recs["a"]["mutual"]], [part])
        self.assertEqual([p for p, _ in recs["b"]["mutual"]], [part])
        code = np.full(12, CONTRADICTED, np.int8)
        self.assertEqual(released(code, np.zeros(12, np.int8), recs["a"]).tolist(), [IN] * 10 + [CONTRADICTED] * 2)
        # (Named back for less than half of what is against it: aside.)
        recs = {"a": {"local": {part: {"b": 2, "c": 8}}, "two": []}, "b": {"local": {part: {"a": 9}}, "two": []}, "c": {"local": {}, "two": []}}
        second(recs)
        self.assertEqual(recs["a"]["mutual"], [])

    def test_the_pair_rule_reads_only_edges_in_scope(self):
        from terrain3.verdict import IN, COVERED
        road = {"id": "road", "kind": "road", "level": 0, "rings": [np.array([[0, -0.1], [30, -0.1], [30, 7.1], [0, 7.1], [0, -0.1]], float)]}
        far = kerb("b", [[0, 7, 200], [5, 7, 200], [10, 7, 201.5], [16, 7, 201.5], [21, 7, 200], [30, 7, 200]])
        deck = {"id": "w", "tags": {"highway": "service", "bridge": "yes", "layer": "1", "width": "2"}, "pts": np.array([[-5.0, 7], [35, 7]])}
        v = self.judge(survey([kerb("a", line(0, 0, 30, 0, 200, 200, 5.0)), far], [road], ways=[deck]))
        self.assertEqual((at(v, "a", 13.0), at(v, "b", 13.0)), (IN, COVERED))

    def test_the_store_reaches_as_far_as_a_rule_across_a_piece(self):
        import tempfile
        from terrain3 import verdict as V
        # (Short lines either side of a piece's edge (x = CHUNK): the gross vote reaches 40 m
        # into the next piece, so each piece must read that far round its own lines.)
        x = V.CHUNK
        lines = [kerb("a", line(x - 20, 6, x - 1, 6, 275, 275, 1.0))] + [kerb(f"n{k}", line(x + 12, 3 * k, x + 60, 3 * k, 200, 200, 2.0)) for k in range(5)]
        whole = survey(lines)
        del whole["lidar"]
        with tempfile.TemporaryDirectory() as tmp:
            V.build(whole, tmp, jobs=1, log=lambda *a: None)
            pieces = {}
            for f in Path(tmp, "chunks").glob("*.json.gz"):
                pieces.update(json.loads(gzip.decompress(f.read_bytes()))["lines"])
        once = V.judge(whole)["lines"]
        self.assertEqual(at({"lines": once}, "a", 10.0), V.GROSSED)
        self.assertEqual(pieces, once)

    def test_the_verdict_is_the_same_in_pieces_and_in_a_window(self):
        import tempfile
        from terrain3 import verdict as V
        rng = np.random.default_rng(7)
        lines, areas = [], []
        for k, y in enumerate(np.arange(0, 1300, 37.0)):
            z = 200 + 0.02 * y
            lines.append(kerb(f"e{k}a", line(0, y, 1300, y, z, z + 3, 10.0) + [0, 0, 0]))
            lines.append(kerb(f"e{k}b", line(0, y + 7, 1300, y + 7, z, z + 3, 10.0) + [0, 0, 0]))
            areas.append({"id": f"r{k}", "kind": "road", "level": 0, "rings": [np.array([[0, y - 0.1], [1300, y - 0.1], [1300, y + 7.1], [0, y + 7.1], [0, y - 0.1]], float)]})
            if k % 4 == 1:
                lines[-1]["pts"][40:50, 2] += 1.5   # (a pair that disagrees)
            if k % 5 == 2:
                lines[-2]["pts"][60:70, 2] += 20.0  # (a gross error)
        for k, x in enumerate(np.arange(5, 1300, 61.0)):
            lines.append(kerb(f"c{k}", line(x, 0, x, 1300, 200, 226, 10.0), sort="2"))
        for l in lines:
            l["pts"][:, 2] += rng.normal(0, 0.02, len(l["pts"]))
        whole = survey(lines, areas)
        del whole["lidar"]
        with tempfile.TemporaryDirectory() as tmp:
            V.build(whole, tmp, jobs=2, log=lambda *a: None)
            pieces = {}
            for f in Path(tmp, "chunks").glob("*.json.gz"):
                pieces.update(json.loads(gzip.decompress(f.read_bytes()))["lines"])
        self.assertEqual(set(pieces), {l["id"] for l in lines})
        self.assertGreater(len({c for e in pieces.values() for _, _, c in e["st"]}), 2)
        once = V.judge(whole)["lines"]
        for k, e in once.items():
            self.assertEqual(pieces[k], e, k)
        # A window with MARGIN round it gives the same for every line inside it.
        import shapely
        core = shapely.box(300, 300, 700, 700)
        win = core.buffer(V.MARGIN, join_style="mitre")
        part = survey([l for l in lines if shapely.LineString(l["pts"][:, :2]).intersects(win)], [a for a in areas if shapely.Polygon(a["rings"][0]).intersects(win)])
        got = V.judge(part)["lines"]
        inside = [l["id"] for l in lines if core.contains(shapely.LineString(l["pts"][:, :2]))]
        for k in inside:
            self.assertEqual(got[k], pieces[k], k)

    def test_the_verdict_is_carried_and_told_and_changes_nothing_solved(self):
        import tempfile
        from terrain3 import verdict as V
        from terrain3_compare.area import digest
        data = overpass()
        whole = {k: data[k] for k in ("lines", "areas", "ways", "rails")}
        with tempfile.TemporaryDirectory() as tmp:
            V.build(whole, tmp, jobs=1, log=lambda *a: None)
            V.summarise(tmp, {"test": True}, log=lambda *a: None)
            carried = V.attach(copy.deepcopy(data), tmp, [0, 0, 100, 100])
        judged_ = {l["id"] for l in data["lines"] if l["level"] == 0 and l["kind"] == "transport edge"}
        self.assertEqual(set(carried["verdict"]["lines"]), judged_)
        self.assertEqual(carried["verdict"]["missing"], [])
        cut = restrict(carried, [0, 0, 100, 100])
        self.assertEqual(set(cut["verdict"]["lines"]), {l["id"] for l in cut["lines"] if l["id"] in judged_})
        t = V.told(cut, BOX)
        self.assertEqual(set(t), {"survey set aside", "survey verdict m", V.TWO})
        self.assertGreater(t["survey verdict m"]["in"] + t["survey verdict m"]["covered"], 0)
        for e in t["survey set aside"]:
            self.assertTrue(e["reason"] in V.REASON.values() and "line" in e and "m inside" in e)
        a, b = solve_window(restrict(data, [0, 0, 100, 100]), BOX, log=quiet), solve_window(cut, BOX, log=quiet)
        self.assertEqual(digest(a), digest(b))

    def test_a_short_stretch_between_two_steep_ones_is_part_of_the_step(self):
        from terrain3.verdict import IN, STEP_PART, STEEPED, REASON
        # (A wall's top 0.8 m long between two climbs of 1.7 m: part of the step; 3 m long: a run.)
        for top, want in ((0.8, STEP_PART), (3.0, IN)):
            b = 10.7 + top
            v = self.judge(survey([kerb("a", [[0, 0, 200], [10, 0, 200], [10.7, 0, 201.7], [b, 0, 201.7], [b + 0.7, 0, 200], [25, 0, 200]])]))
            self.assertEqual(at(v, "a", 10.7 + top / 2), want, top)
            self.assertEqual((at(v, "a", 5.0), at(v, "a", 20.0), at(v, "a", 10.3)), (IN, IN, STEEPED), top)
        self.assertIn("part of the step", REASON[STEP_PART])
        # (A run at the line's end is no such stretch: one side only. One whose second steep
        # stretch is the line's last is.)
        v = self.judge(survey([kerb("a", [[0, 0, 201.7], [0.8, 0, 201.7], [1.5, 0, 200], [25, 0, 200]])]))
        self.assertEqual(at(v, "a", 0.4), IN)
        v = self.judge(survey([kerb("a", [[0, 0, 200], [10, 0, 200], [10.7, 0, 201.7], [11.5, 0, 201.7], [12.2, 0, 200]])]))
        self.assertEqual((at(v, "a", 11.1), at(v, "a", 5.0)), (STEP_PART, IN))

    def test_the_edge_across_a_wide_carriageway_is_found(self):
        from terrain3.verdict import IN, PAIRED
        # (11.8 m wide, with a second kerb line beside the first: the lines' own points along
        # that side are more than the 24 nearest, and nearer than the edge across.)
        road = {"id": "road", "kind": "road", "level": 0, "rings": [np.array([[0, -0.1], [40, -0.1], [40, 11.9], [0, 11.9], [0, -0.1]], float)]}
        far = kerb("b", [[0, 11.8, 200], [12, 11.8, 200], [15, 11.8, 202], [25, 11.8, 202], [28, 11.8, 200], [40, 11.8, 200]])
        v = self.judge(survey([kerb("a", line(0, 0, 40, 0, 200, 200, 5.0)), kerb("c", line(0, 0.1, 40, 0.1, 200, 200, 5.0)), far], [road]))
        self.assertEqual((at(v, "a", 20.0), at(v, "b", 20.0)), (PAIRED, PAIRED))
        self.assertEqual((at(v, "a", 3.0), at(v, "b", 3.0)), (IN, IN))

    def test_an_edge_too_steep_to_most_of_its_areas_outline_is_set_aside(self):
        from terrain3.verdict import IN, OUTLINE, REASON
        # One road area; its outline at y = 0 is the upper edge u (206, x 0..6) and then the
        # lower edges l1 and l2 (200, x 7..30) along it; on the other side l3 and l4 (200, from
        # x 10: none square across u, so the pair rule has nothing to say of it). u is 6 m over
        # all of them; each lower line is too steep to u only, of three or four.
        road = {"id": "road", "kind": "road", "level": 0, "rings": [np.array([[0, -0.1], [30, -0.1], [30, 6.1], [0, 6.1], [0, -0.1]], float)]}
        rows = [kerb("u", line(0, 0, 6, 0, 206, 206, 2.0)), kerb("l1", line(7, 0, 12, 0, 200, 200, 1.0)), kerb("l2", line(13, 0, 30, 0, 200, 200, 1.0)),
                kerb("l3", line(10, 6, 20, 6, 200, 200, 2.0)), kerb("l4", line(20, 6, 30, 6, 200, 200, 2.0))]
        v = self.judge(survey(rows, [road]))
        self.assertEqual({c for _, _, c in v["lines"]["u"]["st"]}, {OUTLINE})
        self.assertTrue({"l1", "l3"} <= set(v["lines"]["u"]["ids"][str(OUTLINE)]))
        for l in ("l1", "l2", "l3", "l4"):
            self.assertEqual({c for _, _, c in v["lines"][l]["st"]}, {IN}, l)
        # (One against one is undecided, as with the pair rule: both aside there. A line is no
        # witness of its own: l1 is too steep to u, of u and l3.)
        v = self.judge(survey([rows[0], rows[1], rows[3]], [road]))
        self.assertEqual((at(v, "u", 3.0), at(v, "l1", 1.0)), (OUTLINE, OUTLINE))
        self.assertIn("outline", REASON[OUTLINE])
        # (A street climbing 20 % in one area is one surface: nothing is too steep, along its
        # outline from one kerb line to the next nor across.)
        rows = [kerb("a1", line(0, 0, 14, 0, 200, 202.8, 2.0)), kerb("a2", line(16, 0, 30, 0, 203.2, 206, 2.0)), kerb("b", line(0, 6, 30, 6, 200, 206, 2.0))]
        v = self.judge(survey(rows, [road]))
        self.assertEqual({c for l in ("a1", "a2", "b") for _, _, c in v["lines"][l]["st"]}, {IN})


def half(job):
    """One side of a site's output box, cut at its `seam`, solved as a window of its own."""
    name, side = job
    site, M = json.loads(SITES.read_text(encoding="utf-8"))[name], 100.0
    (x0, y0, x1, y1), cut = site["output"][0], site["seam"]
    box = [x0, y0, cut, y1] if side == 0 else [cut, y0, x1, y1]
    data = restrict(load(OUT / f"{site.get('records', name)}.json.gz"), [box[0] - M, box[1] - M, box[2] + M, box[3] + M])
    return np.array(solve_window(data, [box], quiet).mesh.t)


def floors(t, x, y):
    """The heights of every surface over (x, y) in triangles [n, 3, 3]."""
    a, b, c = t[:, 0], t[:, 1], t[:, 2]
    ax, ay, bx, by = b[:, 0] - a[:, 0], b[:, 1] - a[:, 1], c[:, 0] - a[:, 0], c[:, 1] - a[:, 1]
    det, px, py = ax * by - ay * bx, x - a[:, 0], y - a[:, 1]
    with np.errstate(divide="ignore", invalid="ignore"):
        u, v = (px * by - py * bx) / det, (ax * py - ay * px) / det
        ok = (np.abs(det) > 1e-9) & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
    return np.unique(np.round(a[ok, 2] + u[ok] * (b[ok, 2] - a[ok, 2]) + v[ok] * (c[ok, 2] - a[ok, 2]), 3))


HAVE_STATION = (OUT / "station.json.gz").exists()


@unittest.skipUnless(HAVE_STATION, "no records: python -m terrain3.sources --site station")
class Seams(unittest.TestCase):
    # Two windows that share an edge are two tiles of the city: whatever one solves along it,
    # the other must too, or the edge is a step (an edge with one side gets no wall).
    # Today which surface owns a cell, the land, and the floors afoot depend on the window
    # (docs/terrain-v3-city.md): up to 2.5 m at Wilsonova. Transport already agrees.
    @unittest.expectedFailure
    def test_two_windows_agree_along_their_shared_edge(self):
        sites = json.loads(SITES.read_text(encoding="utf-8"))
        names = [n for n, s in sites.items() if isinstance(s, dict) and "seam" in s]
        self.assertGreater(len(names), 1)
        with ProcessPoolExecutor(2 * len(names)) as pool:
            got = list(pool.map(half, [(n, k) for n in names for k in (0, 1)]))
        for i, name in enumerate(names):
            a, b = got[2 * i], got[2 * i + 1]
            (x0, y0, x1, y1), cut = sites[name]["output"][0], sites[name]["seam"]
            for y in np.arange(y0 + 0.25, y1, 0.5):
                za, zb = floors(a, cut - 1e-3, y), floors(b, cut + 1e-3, y)
                with self.subTest(site=name, y=float(y)):
                    self.assertEqual(len(za), len(zb))
                    self.assertLess(np.abs(za - zb).max(), 0.01)


def checked(data, rid, xy, box=(10, 10, 90, 90)):
    """The checker's evidence for a route at a point: (height, slack, how)."""
    import shapely
    from terrain3.expect import evidence
    z = {r[0]: r[3] for r in evidence(data, shapely.box(*box))}[rid]
    h, slack = z(np.asarray(xy, float))
    return h, slack, z.how(np.asarray(xy, float)) if hasattr(z, "how") else None


def avenue(left=200.6, right=200.6, lidar=200.0, y0=44, y1=56, lines=None, areas=None, ways=None, rails=()):
    """A street along y = 50 in a road area from y0 to y1, its kerbs surveyed on both sides of
    it (None: not surveyed), on flat LiDAR."""
    kerbs = [("transport edge", "1", 0, (0, y, 100, y, z, z)) for y, z in ((y0, left), (y1, right)) if z is not None]
    return town(lambda x, y: np.full_like(x, lidar), ways or [("s", {"highway": "residential"}, [(0, 50), (100, 50)])],
                areas or [("road", 0, BOXED(0, 100, y0, y1))], kerbs + list(lines or []), rails)


class Checker(unittest.TestCase):
    """The checker on open ground (Phase 0 step 5, part 2): the survey the area attributes to
    a point wins over LiDAR; set-aside survey is never evidence; LiDAR is never read to decide."""

    def test_attributed_edges_win_over_lidar_and_a_floor_off_them_is_still_a_fault(self):
        h, slack, how = checked(avenue(), "OSM/s", (50, 50))
        self.assertAlmostEqual(h, 200.6, 2)
        self.assertEqual((slack, how), (0.0, 1))
        # (The counter-test: a floor half a metre off the survey, above or below, is a fault
        # whatever LiDAR has; a floor on the survey is clean.)
        for floor, fault in ((200.1, True), (201.1, True), (200.6, False)):
            self.assertEqual(abs(floor - h) > 0.35, fault, floor)
        # (With crossfall, the straight line between them: 3 m from one, 9 m from the other.)
        data = avenue(200.5, 200.7, ways=[("s", {"highway": "residential"}, [(0, 47), (100, 47)])])
        self.assertAlmostEqual(checked(data, "OSM/s", (50, 47))[0], 200.55, 2)

    def test_an_axis_three_metres_from_each_edge_is_on_them(self):
        h, slack, _ = checked(avenue(y0=47, y1=53), "OSM/s", (50, 50))
        self.assertAlmostEqual(h, 200.6, 2)
        self.assertEqual(slack, 0.0)

    def test_one_edge_alone_speaks_within_todays_reach_and_a_junction_mouth_keeps_todays_rule(self):
        # (One edge 1.5 m off, 1.2 m over LiDAR: the survey wins, past today's 1 m test.)
        self.assertAlmostEqual(checked(avenue(201.2, None, y0=48.5, y1=60), "OSM/s", (50, 50))[0], 201.2, 2)
        # (One edge 4 m off and none across, a junction's mouth: today's rule, LiDAR here.)
        h, _, how = checked(avenue(right=None, y0=46, y1=60), "OSM/s", (50, 50))
        self.assertAlmostEqual(h, 200.0, 2)
        self.assertEqual(how, 0)

    def test_a_short_gap_in_the_edges_takes_the_line_between_and_a_long_one_todays_rule(self):
        # Both kerbs break off round x = 50 (the road area goes on). 8 m: the cross-sections
        # either side, 2.5 m off, give the line between them; 12 m: LiDAR, as today.
        for gap, want, how in ((8, 200.7, 1), (12, 200.0, 0)):
            a, b = 50 - gap / 2, 50 + gap / 2
            kerbs = [("transport edge", "1", 0, (x0, y, x1, y, z0, z1)) for y in (44, 56) for x0, x1, z0, z1 in ((0, a, 200.6 - 0.002 * a, 200.6), (b, 100, 200.8, 200.8 + 0.002 * (100 - b)))]
            data = avenue(None, None, lines=kerbs)
            h, slack, got = checked(data, "OSM/s", (50, 50))
            self.assertAlmostEqual(h, want, 1, gap)
            self.assertEqual((slack, got), (0.0, how), gap)

    def test_an_edge_across_a_wall_on_another_area_is_not_used(self):
        # The street in A (y 40..51); the edge, 1.5 m off, on the outline of B (y 51.5..70).
        areas = [("road", 0, BOXED(0, 100, 40, 51)), ("road", 0, BOXED(0, 100, 51.5, 70))]
        lines = [("transport edge", "1", 0, (0, 51.5, 100, 51.5, 200.6, 200.6))]
        h, _, how = checked(avenue(None, None, areas=areas, lines=lines), "OSM/s", (50, 50))
        self.assertAlmostEqual(h, 200.0, 2)
        self.assertEqual(how, 0)
        # (On A's own outline it is.)
        lines = [("transport edge", "1", 0, (0, 51, 100, 51, 200.6, 200.6))]
        self.assertAlmostEqual(checked(avenue(None, None, areas=areas, lines=lines), "OSM/s", (50, 50))[0], 200.6, 2)

    def test_set_aside_survey_is_never_evidence(self):
        # On a wall line (from x 40 to 60): the kerb there says how high the wall is.
        wall = ("wall", None, 0, (40, 44.2, 60, 44.2, 201.0, 201.0))
        data = avenue(right=None, y0=44, y1=60, lines=[wall], ways=[("s", {"highway": "residential"}, [(0, 46), (100, 46)])])
        self.assertAlmostEqual(checked(data, "OSM/s", (50, 46))[0], 200.0, 2)
        # Its carriageway's two edges disagree: both aside there.
        ring = [(0, -0.1), (30, -0.1), (30, 7.1), (0, 7.1)]
        b = ("transport edge", "1", 0, (0, 7, 30, 7, 200.0, 200.0))
        data = town(lambda x, y: np.full_like(x, 200.6), [("p", {"highway": "residential"}, [(0, 1.5), (30, 1.5)])], [("road", 0, ring)],
                    [("transport edge", "1", 0, (0, 0, 30, 0, 200.0, 200.0)), b])
        data["lines"][1]["pts"] = np.array([[0, 7, 200], [5, 7, 200], [10, 7, 201.5], [16, 7, 201.5], [21, 7, 200], [30, 7, 200]], float)
        self.assertAlmostEqual(checked(data, "OSM/p", (13, 1.5), (1, -5, 29, 10))[0], 200.6, 2)
        # Far over its neighbours (a gross error): aside, with them as its witnesses.
        others = [("transport edge", "2", 0, (0, 50 + 3 * k, 100, 50 + 3 * k, 200.0, 200.0)) for k in range(1, 6)]
        data = town(lambda x, y: np.full_like(x, 274.5), [("g", {"highway": "residential"}, [(0, 48.5), (100, 48.5)])], [],
                    [("transport edge", "1", 0, (0, 50, 100, 50, 275.0, 275.0))] + others)
        self.assertAlmostEqual(checked(data, "OSM/g", (50, 48.5))[0], 274.5, 2)

    def test_under_a_bridge_the_evidence_is_as_before(self):
        h, slack, how = checked(overpass(), "OSM/under", (35, 50))
        self.assertEqual(how, 0)
        self.assertTrue(np.isfinite(h))

    def test_a_walk_in_a_pavement_the_kerb_bounds_takes_the_kerb(self):
        walk = [("s", {"highway": "residential"}, [(0, 50), (100, 50)]), ("f", {"highway": "footway"}, [(0, 57.5), (100, 57.5)])]
        for kind, want in (("pavement", 201.2), ("grass", 200.0)):
            data = avenue(201.2, 201.2, areas=[("road", 0, BOXED(0, 100, 44, 56)), (kind, 0, BOXED(0, 100, 56, 60))], ways=walk)
            self.assertAlmostEqual(checked(data, "OSM/f", (50, 57.5))[0], want, 2, kind)

    def test_a_tram_is_on_its_own_di(self):
        tram = {"id": "DI/t", "mode": "tram", "pts": line(0, 50, 100, 50, 200.4)}
        data = avenue(None, None, rails=[tram], ways=[("s", {"highway": "residential"}, [(0, 30), (100, 30)])])
        h, slack, how = checked(data, "DI/t", (50, 50))
        self.assertAlmostEqual(h, 200.4, 2)
        self.assertEqual((slack, how), (0.0, 2))

    def test_a_track_off_lidar_but_true_to_its_own_axis_keeps_its_heights(self):
        rails = [{"id": "DI/a", "mode": "rail", "pts": line(0, 50, 100, 50, 201.5, step=5.0)},
                 {"id": "DI/b", "mode": "rail", "pts": line(0, 53, 100, 53, 200.0, step=5.0)}]
        data = town(lambda x, y: np.full_like(x, 200.0), [], [], [], rails)
        h, _, _ = checked(data, "DI/a", (50, 50))
        self.assertAlmostEqual(h, 201.5, 2)

    def test_todays_pick_reads_the_lines_own_vertices_but_never_a_set_aside_stretchs(self):
        from terrain3.expect import surveyed
        data = avenue(None, None, lines=[("transport edge", "1", 0, (0, 51, 100, 51, 200.6, 200.6))])
        # (Aside from 40 to 60 m along it: its vertices there are no one's pick.)
        verdict = {"lines": {"edge/0": {"st": [[0.0, 40.0, 0], [40.0, 60.0, 6], [60.0, 100.0, 0]]}}, "points": [], "missing": []}
        x = surveyed(data, verdict)["vertices"][:, 0]
        self.assertEqual(len(x), 51 - 9)
        self.assertFalse(((x > 40.5) & (x < 59.5)).any())
        self.assertTrue(((x >= 40) & (x <= 60)).sum() == 2)

    def test_where_a_street_meets_a_bridges_end_is_not_open_ground(self):
        # The street up to x = 60, a bridge way on from there (no deck area): its end is on the
        # abutment, and the edges beside it do not win there; 3 m back they do.
        ways = [("s", {"highway": "residential"}, [(0, 50), (60, 50)]), ("b", {"highway": "residential", "bridge": "yes", "layer": "1"}, [(60, 50), (100, 50)])]
        data = avenue(ways=ways)
        self.assertEqual(checked(data, "OSM/s", (59.5, 50))[2], 0)
        self.assertEqual(checked(data, "OSM/s", (57, 50))[2], 1)

    def test_the_report_tells_the_metres_attributed_and_none_judged_by_their_ends(self):
        from terrain3_compare.area import JUDGED
        import shapely
        from terrain3.expect import evidence, HOW_SURVEY
        data = avenue()
        r = solve_window(data, BOX, quiet)
        notes = judged(data, r, BOX)["routes"]["OSM/s"]
        self.assertIn("metres by attributed survey", JUDGED)
        self.assertGreater(notes["metres by attributed survey"], 70)
        self.assertEqual(notes["metres judged by its ends"], 0.0)
        self.assertIn("metres where its edges disagree (two levels)", JUDGED)
        self.assertEqual(notes["metres where its edges disagree (two levels)"], 0.0)

    def in_scope(self, data):
        """Every line in scope and on the road area's outline: the checker's own rule under test."""
        data["verdict"] = {"lines": {l["id"]: {"st": [[0.0, 100.0, 0]], "L": 100.0, "sort": "1", "ids": {}, "two": [], "on": [[0.0, 100.0, "area/0"]]} for l in data["lines"]},
                           "points": [], "missing": []}
        return data

    def test_edges_that_disagree_across_speak_for_nothing(self):
        from terrain3.expect import HOW_DOUBT
        for right, want, how in ((203.0, 200.0, HOW_DOUBT), (200.9, 200.75, 1)):
            h, slack, got = checked(self.in_scope(avenue(200.6, right)), "OSM/s", (50, 50))
            self.assertEqual(got, how, right)
            self.assertAlmostEqual(h, want, 2, right)

    def test_one_edge_alone_speaks_only_if_the_edges_beside_it_agree(self):
        from terrain3.expect import HOW_DOUBT
        for other, want, how in ((199.0, 200.0, HOW_DOUBT), (201.3, 201.2, 1)):
            data = avenue(None, None, y0=46, y1=60, lines=[("transport edge", "1", 0, (0, 48.5, 100, 48.5, 201.2, 201.2)), ("transport edge", "1", 0, (0, 48.0, 100, 48.0, other, other))])
            h, _, got = checked(self.in_scope(data), "OSM/s", (50, 50))
            self.assertEqual(got, how, other)
            self.assertAlmostEqual(h, want, 2, other)

    def test_a_walk_between_two_edges_that_disagree_takes_neither(self):
        from terrain3.expect import HOW_DOUBT
        walk = [("s", {"highway": "residential"}, [(0, 50), (100, 50)]), ("f", {"highway": "footway"}, [(0, 57.5), (100, 57.5)])]
        for other, want, how in ((199.0, 200.0, HOW_DOUBT), (201.3, 201.2, 1)):
            data = avenue(201.2, 201.2, areas=[("road", 0, BOXED(0, 100, 44, 56)), ("pavement", 0, BOXED(0, 100, 56, 59))], ways=walk,
                          lines=[("transport edge", "1", 0, (0, 59, 100, 59, other, other))])
            h, _, got = checked(self.in_scope(data), "OSM/f", (50, 57.5))
            self.assertEqual(got, how, other)
            self.assertAlmostEqual(h, want, 2, other)

    def test_a_gap_between_cross_sections_that_disagree_is_not_filled(self):
        from terrain3.expect import HOW_DOUBT
        # Both kerbs break off from x = 46 to 54; after the gap they are 3 m higher (two levels).
        for after, how in ((203.6, HOW_DOUBT), (200.8, 1)):
            kerbs = [("transport edge", "1", 0, (x0, y, x1, y, z, z)) for y in (44, 56) for x0, x1, z in ((0, 46, 200.6), (54, 100, after))]
            h, slack, got = checked(self.in_scope(avenue(None, None, lines=kerbs)), "OSM/s", (50, 50))
            self.assertEqual(got, how, after)
            if how == HOW_DOUBT:
                self.assertAlmostEqual(h, 200.0, 2)


class Scope(unittest.TestCase):
    """verify_scope (terrain3_compare): every fault point part 1 had and part 2 has not is
    explained, or it is reported."""

    def run_(self, before, after, data=None):
        from terrain3.verdict import judge
        from terrain3_compare.verify_scope import verify
        data = data or avenue()
        data["verdict"] = {"lines": judge(data)["lines"], "points": [], "missing": []}
        rep = lambda probs, ends=0.0: {"status": "faults", "judged": {"OSM/s": {"mode": "road", "length": 80.0, "metres judged by its ends": ends}},
                                       "features": [{"route": "OSM/s", "kind": "street", "status": "faults" if probs else "clean", "clusters": []}],
                                       "problems": [["OSM/s", "street", "evidence", x, 50.0, z, 0.0, f"{z - 200.6:+.2f} m from the surveyed height", "collision"] for x, z in probs]}
        return verify("u", rep(*before), rep(*after), lambda: (data, [[10, 10, 90, 90]]), lambda d, o: self.fail("no mesh needed"))

    def test_a_hidden_fault_is_reported(self):
        out = self.run_(([(50.0, 200.0)],), ([],))
        self.assertEqual([(x["route"], x["passes"]) for x in out["lost"]], [("OSM/s", False)])

    def test_a_shrunk_clusters_lost_point_is_reported_and_one_on_the_survey_passes(self):
        out = self.run_(([(40.0, 200.0), (50.0, 200.0)],), ([(40.0, 200.0)],))
        self.assertEqual([(x["at"][0], x["passes"]) for x in out["lost"]], [(50.0, False)])
        out = self.run_(([(50.0, 200.62)],), ([],))
        self.assertTrue(out["lost"][0]["passes"])

    def test_open_ground_over_a_bore_is_open_and_a_bridge_way_is_not(self):
        from terrain3_compare.verify_scope import Scope
        from terrain3.verdict import judge
        ways = [("s", {"highway": "residential"}, [(0, 50), (100, 50)]), ("t", {"railway": "rail", "tunnel": "yes", "layer": "-1"}, [(0, 30), (100, 30)]),
                ("c", {"highway": "footway", "covered": "yes"}, [(0, 70), (100, 70)]), ("b", {"highway": "residential", "bridge": "yes", "layer": "1"}, [(80, 20), (80, 40)])]
        data = avenue(ways=ways)
        data["verdict"] = {"lines": judge(data)["lines"], "points": [], "missing": []}
        sc = Scope(data)
        self.assertTrue(np.isfinite(sc.lidar(np.array([30.0, 30.0]))))   # over the tunnel
        self.assertFalse(np.isfinite(sc.lidar(np.array([30.0, 70.0]))))  # under the covered way
        self.assertFalse(np.isfinite(sc.lidar(np.array([80.0, 41.0]))))  # just past the bridge way's end

    def test_survey_of_two_levels_beside_a_route_is_found(self):
        from terrain3_compare.verify_scope import Scope, two_levels
        from terrain3.verdict import judge
        import shapely
        for upper, found in ((205.0, True), (200.7, False)):
            data = avenue(lines=[("transport edge", "1", 0, (0, 51.5, 100, 51.5, upper, upper)), ("transport edge", "1", 0, (0, 49.5, 100, 49.5, 200.6, 200.6))])
            # (Every line in scope: which the verdict keeps is not the question here.)
            data["verdict"] = {"lines": {l["id"]: {"st": [[0.0, 100.0, 0]], "L": 100.0, "sort": "1", "ids": [], "two": None, "on": []} for l in data["lines"]}, "points": [], "missing": []}
            sc = Scope(data)
            got = two_levels(sc, shapely.LineString([(20, 50.5), (80, 50.5)]))
            self.assertEqual(bool(got), found, upper)

    def test_a_floor_at_the_very_limit_passes(self):
        from terrain3_compare import verify_scope as VS
        self.assertGreater(VS.ROUND, 0)
        self.assertLessEqual(VS.ROUND, 0.01)
        out = self.run_(([(50.0, 200.955)],), ([],))
        self.assertTrue(out["lost"][0]["passes"], out["lost"][0])

    def test_the_photo_mesh_judge_reads_the_ground_past_a_vehicle_and_not_under_a_tree(self):
        from terrain3_compare.photo_judge import ground
        cell, box = 0.25, (0.0, 0.0, 6.0, 6.0)
        top = np.full((24, 24), 200.0)
        y, x = (np.mgrid[0:24, 0:24] + 0.5) * cell
        car = top.copy()
        car[(x > 3.0) & (x < 5.0) & (np.abs(y - 3.0) < 1.0)] = 201.5   # a car beside the point
        self.assertAlmostEqual(ground(car, box, (3.0, 3.0), 200.1, cell)[0], 200.0, 2)
        tree = np.where(np.hypot(x - 3.0, y - 3.0) < 2.5, 206.0, 200.0)   # a crown over it
        self.assertEqual(ground(tree, box, (3.0, 3.0), 200.1, cell), (None, "covered"))
        self.assertEqual(ground(top - 3.0, box, (3.0, 3.0), 200.1, cell), (None, "no open floor"))

    def test_a_grown_hidden_length_is_reported(self):
        out = self.run_(([], 0.0), ([], 5.0))
        self.assertEqual([x["route"] for x in out["routes"]], ["OSM/s"])

    def test_the_counter_test_refuses_edges_that_disagree_as_the_checker_does(self):
        from terrain3_compare.verify_scope import Scope, rule
        import shapely
        for right, two in ((203.0, True), (200.9, False)):
            data = avenue(200.6, right)
            data["verdict"] = {"lines": {l["id"]: {"st": [[0.0, 100.0, 0]], "L": 100.0, "sort": "1", "ids": {}, "two": [], "on": [[0.0, 100.0, "area/0"]]} for l in data["lines"]}, "points": [], "missing": []}
            sc = Scope(data)
            sc.survey("road", np.array([50.0, 50.0]), np.array([1.0, 0.0]))
            self.assertEqual((sc.at_point is None, sc.two), (two, two), right)
            got = rule(sc, "road", "OSM/s", shapely.LineString([(0, 50), (100, 50)]), 50.0)
            self.assertEqual(got[2], "two levels" if two else "point", right)

    def test_an_added_fault_on_a_copied_height_or_on_edges_that_disagree_is_in_doubt(self):
        from terrain3_compare.verify_scope import Scope, attribution_doubt
        data = avenue(200.6, 203.0)
        data["verdict"] = {"lines": {l["id"]: {"st": [[0.0, 100.0, 0]], "L": 100.0, "sort": "1", "ids": {}, "two": [], "on": [[0.0, 100.0, "area/0"]]} for l in data["lines"]}, "points": [], "missing": []}
        sc = Scope(data)
        xy, t = np.array([50.0, 50.0]), np.array([1.0, 0.0])
        self.assertEqual(attribution_doubt(sc, ["edge/0"], xy, "copied", t), "copied")
        self.assertEqual(attribution_doubt(sc, ["edge/0"], xy, "between", t), "between")
        self.assertIsNone(attribution_doubt(sc, ["edge/0"], xy, "point", t))
        self.assertEqual(attribution_doubt(sc, ["edge/0", "edge/1"], xy, "point", t), "its edges disagree")
        # (Along one line its own climb is no disagreement.)
        data = avenue(lines=[("transport edge", "1", 0, (0, 44, 100, 44, 150.0, 250.0))])
        data["verdict"] = {"lines": {l["id"]: {"st": [[0.0, 100.0, 0]], "L": 100.0, "sort": "1", "ids": {}, "two": [], "on": []} for l in data["lines"]}, "points": [], "missing": []}
        self.assertIsNone(attribution_doubt(Scope(data), ["edge/2"], xy, "point", t))

    def test_the_counter_test_reads_todays_pick_at_the_checkers_stations_beside_a_point(self):
        import shapely
        from terrain3_compare.verify_scope import Scope, pick_near
        # (One flat kerb, y = 44, in no area: no rule attributes it; today's pick is kept
        # within 2 m of its vertices.)
        data = avenue(200.5, None)
        data["areas"] = []
        data["verdict"] = {"lines": {l["id"]: {"st": [[0.0, 100.0, 0]], "L": 100.0, "sort": "1", "ids": {}, "two": [], "on": []} for l in data["lines"]}, "points": [], "missing": []}
        sc = Scope(data)
        # A path away from it: its point 2.03 m from the kerb has no pick, its station before
        # it (1.95 m) has, and the checker reads between the two.
        far = shapely.LineString([(10.0, 42.05), (10.0, 30.0)])
        p = np.array(far.interpolate(0.08).coords[0])
        self.assertIsNone(sc.pick(p))
        self.assertAlmostEqual(pick_near(sc, far, 0.08, p), 200.5, 3)
        self.assertIsNone(pick_near(sc, far, 5.5, np.array(far.interpolate(5.5).coords[0])))

    def test_the_photo_mesh_gate_tells_a_made_up_height_from_the_survey_against_the_mesh(self):
        from terrain3_compare.photo_judge import gate_class
        on = {"seen": 3, "on mesh": True, "off mesh": False, "off LiDAR": False}
        off = {"seen": 2, "on mesh": False, "off mesh": True, "off LiDAR": True}
        self.assertEqual(gate_class({"class": "told hidden fault", "lines on mesh": {"a": on, "b": on}}), "lines on the mesh")
        self.assertEqual(gate_class({"class": "told hidden fault", "lines on mesh": {"a": off}}), "lines off the mesh and LiDAR")
        self.assertEqual(gate_class({"class": "told hidden fault", "lines on mesh": {"a": on, "b": off}}), "mixed")
        self.assertEqual(gate_class({"class": "attribution in doubt", "lines on mesh": {"a": on}}), "attribution in doubt")
        self.assertEqual(gate_class({"class": "told hidden fault", "lines on mesh": {"a": {"seen": 0}}}), "lines not seen")


def overbridge(extra=(), lines=(), areas=(), tower=205.5, under=True):
    """A footbridge (x = 30-70, at y = 50) over a street at x = 50 (north-south, at 200). Steps
    on the land climb to a landing at `tower` at each end (x = 10-20 and 80-90 the steps, 20-30
    and 70-80 the landings); LiDAR sees them, and the street and open ground at 200. Under the
    footbridge LiDAR has the ground at 200 (as it would see under a deck: never to be read).
    Not `under`: no street, but a path under it at x = 50 in a cutting at 194 (x = 48-52)."""
    def z(x, y):
        g = np.full_like(x, 200.0) if under else np.where(np.abs(x - 50) < 2, 194.0, 200.0)
        band = (np.abs(y - 50) <= 1.4) & ((x < 30) | (x > 70))  # (ground LiDAR: the deck itself is not in it)
        up = np.clip(np.minimum(x - 10, 90 - x) / 10, 0, 1) * (tower - 200)
        return np.where(band, 200 + up, g)
    ways = [("foot", {"highway": "footway"}, [(0, 50), (10, 50)]), ("stairs", {"highway": "steps", "incline": "up"}, [(10, 50), (20, 50)]),
            ("landing", {"highway": "footway"}, [(20, 50), (30, 50)]), ("deck", {"highway": "footway", "bridge": "yes", "layer": "1"}, [(30, 50), (70, 50)]),
            ("landing2", {"highway": "footway"}, [(70, 50), (80, 50)]), ("stairs2", {"highway": "steps", "incline": "down"}, [(80, 50), (90, 50)]),
            ("foot2", {"highway": "footway"}, [(90, 50), (100, 50)]), *extra]
    ways.append(("street", {"highway": "residential"}, [(50, 0), (50, 100)]) if under else ("lane", {"highway": "footway"}, [(50, 0), (50, 100)]))
    return town(z, ways, [("road", 0, [(46, 0), (54, 0), (54, 100), (46, 100)])] if under else [] + list(areas), lines)


def tops(r, x, y=50.0):
    """Every floor of the mesh over (x, y), lowest first."""
    return floors(np.asarray(r.mesh.t, float), x + 0.013, y + 0.017)


class Footbridges(unittest.TestCase):
    """Footbridges are decks, as a street's bridge is (owner, 24 December): their heights from
    the survey's edges on the deck and from where they meet the ground or a street at each end,
    never LiDAR on or under them; what is below them is open (E1)."""
    same = Classifiers.same

    def walk(self, r):
        return next(p for p in r.profiles if p.c.mode == "walk")

    def test_a_footbridge_over_a_street_is_a_deck_with_the_street_free_under_it(self):
        """Before, a footbridge lay on the land: over the street there was no deck at all."""
        data = overbridge()
        r = solve_window(data, BOX, quiet)
        p = self.walk(r)
        self.assertIn("OSM/deck", p.c.sources)
        self.assertEqual(p.c.status, "")
        # (Its ends from the landings the steps come up to, read past the deck: 205.5.)
        self.assertLess(np.abs(p.running(np.array([0.0, p.c.line.length])) - 205.5).max(), 0.15)
        for x in (35, 50, 65):
            self.assertLess(min(abs(h - 205.5) for h in tops(r, x)), 0.15, x)
        # (Over the street it is open: the street is there, at its own height.)
        self.assertLess(min(abs(h - 200.0) for h in tops(r, 50.0, 30.0)), 0.1)
        self.assertLess(min(abs(h - 200.0) for h in tops(r, 50.0)), 0.15)
        self.assertEqual([c for c in judged(data, r, BOX)["problems"] if "OSM/street" in c.route], [])
        self.assertIn(1, set(r.levels.values()))

    def test_a_footbridge_reads_no_lidar_on_or_under_it(self):
        import shapely
        data = overbridge()
        base = solve_window(copy.deepcopy(data), BOX, quiet)
        self.assertIn("OSM/deck", self.walk(base).c.sources)
        inner = shapely.box(32.5, 49.0, 67.5, 51.0)
        for dz in (0.4, 3.0):
            r = solve_window(raised(data, (31.0, 69.0, 48.6, 51.4), dz), BOX, quiet)
            self.same(base, r)
            self.assertEqual(mesh_in(base, inner), mesh_in(r, inner), dz)

    def test_a_footbridge_ending_on_a_street_is_as_high_as_the_street_there(self):
        """A footbridge from the landing (205.5) down onto a street on a bank at 203 (x = 70):
        its end is the street's height, not the ground's beside it."""
        data = overbridge(under=False)
        data["ways"] = [w for w in data["ways"] if w["id"] not in ("OSM/landing2", "OSM/stairs2", "OSM/foot2")]
        data["ways"].append({"id": "OSM/bank", "tags": {"highway": "residential"}, "pts": np.array([[70.0, 0], [70, 100]])})
        y, x = np.mgrid[0:101, 0:101].astype(float)
        data["lidar"]["z"] = np.where(x >= 66, 203.0, data["lidar"]["z"])
        data["areas"].append({"kind": "road", "level": 0, "id": "area/bank", "rings": [np.array([[66.0, 0], [74, 0], [74, 100], [66, 100], [66, 0]])]})
        r = solve_window(data, BOX, quiet)
        p = self.walk(r)
        s = p.c.locate(np.array([[70.0, 50.0]]))[0]
        self.assertLess(abs(float(p.running(s)[0]) - 203.0), 0.15)
        self.assertTrue(any(str(o[4]).startswith("end on") for o in p.c.seen))

    def test_a_footbridge_follows_the_surveys_edges_on_its_deck(self):
        """Charles Bridge (53_64): the survey's outline of the bridge (level 1) with its edges,
        humped from 205 at its ends to 206 in its middle, over water (the survey's bridge
        outline stands in for it). The deck follows the edges; it is open under it all."""
        lines = [("transport edge", "16", 1, (30, y, 50, y, 205.0, 206.0)) for y in (45, 55)] + [("transport edge", "16", 1, (50, y, 70, y, 206.0, 205.0)) for y in (45, 55)]
        data = town(lambda x, y: np.where((x > 30) & (x < 70), 195.0, 205.0),
                    [("bank", {"highway": "footway"}, [(0, 50), (30, 50)]), ("bridge", {"highway": "pedestrian", "bridge": "yes", "layer": "1", "width": "10"}, [(30, 50), (70, 50)]),
                     ("bank2", {"highway": "footway"}, [(70, 50), (100, 50)])],
                    [("bridge", 1, BOXED(30, 70, 45, 55)), ("pavement", 1, BOXED(30, 70, 45, 55))], lines)
        r = solve_window(data, BOX, quiet)
        p = self.walk(r)
        self.assertGreater(sum(o[4] == "deck edge" for o in p.c.seen), 10)
        z = p.running(p.c.locate(np.array([[40.0, 50], [50, 50], [60, 50]]))[0])
        self.assertLess(np.abs(z - [205.5, 206.0, 205.5]).max(), 0.15)
        for x in (40, 50, 60):
            h = tops(r, x)
            self.assertLess(min(abs(v - z[1] if x == 50 else abs(v - 205.5)) for v in h), 0.2, x)
            self.assertLess(h.min(), 200.0, x)  # (open under it: the water's bed)

    def test_a_short_footbridge_over_a_stream_only_lies_on_the_land(self):
        """A path at 200 crosses a ditch 1.5 m deep on a 6 m footbridge the survey has no deck
        for, and nothing the map has passes under it: no deck (G2, 25 December); it lies on the
        land, as it did, told (no fault)."""
        data = town(lambda x, y: np.where((x > 46) & (x < 54), 198.5, 200.0),
                    [("path", {"highway": "path"}, [(0, 50), (47, 50)]), ("plank", {"highway": "footway", "bridge": "yes", "layer": "1"}, [(47, 50), (53, 50)]),
                     ("path2", {"highway": "path"}, [(53, 50), (100, 50)])])
        r = solve_window(data, BOX, quiet)
        self.assertFalse([p for p in r.profiles if p.c.mode == "walk"])
        v = r.status["OSM/plank"]
        self.assertEqual((v["status"], v["kind"]), ("not drawn", "footpath"))
        self.assertIn("lies on the land", v["why"])
        self.assertEqual(r.unheighted, [])

    def test_a_short_footbridge_over_a_path_is_a_deck(self):
        """The same footbridge over a path in the ditch (at 194, 6 m under it): a deck, at the
        path's height either side; open under it, where the path goes (E1), the path heighted."""
        data = town(lambda x, y: np.where((x > 46) & (x < 54), 194.0, 200.0),
                    [("path", {"highway": "path"}, [(0, 50), (47, 50)]), ("plank", {"highway": "footway", "bridge": "yes", "layer": "1"}, [(47, 50), (53, 50)]),
                     ("path2", {"highway": "path"}, [(53, 50), (100, 50)]), ("ditch", {"highway": "path"}, [(50, 0), (50, 100)]),
                     ("street", {"highway": "residential"}, [(0, 90), (100, 90)])], [("road", 0, BOXED(0, 100, 86, 94))])
        r = solve_window(data, BOX, quiet)
        p = self.walk(r)
        self.assertEqual(p.c.status, "")
        self.assertLess(np.abs(p.running(p.c.s) - 200.0).max(), 0.1)
        self.assertGreater(next(u for u in r.underdeck if u["deck"] == "walk/plank")["bridge m"], 0)
        self.assertEqual(r.unheighted, [])

    def test_steps_on_a_footbridge_may_be_as_steep_as_stairs(self):
        """A footbridge whose steps are mapped on it too (bridge=yes): no gradient limit of a
        ramp makes it fall back, and it clears the street under it."""
        data = overbridge(tower=200.0)
        for w in data["ways"]:
            if w["id"] in ("OSM/stairs", "OSM/landing", "OSM/landing2", "OSM/stairs2"):
                w["tags"] = {**w["tags"], "bridge": "yes", "layer": "1"}
        r = solve_window(data, BOX, quiet)
        p = self.walk(r)
        self.assertEqual(p.c.status, "")
        self.assertIn("OSM/stairs", p.c.sources)
        s = p.c.locate(np.array([[50.0, 50.0]]))[0]
        self.assertGreater(float(p.running(s)[0]), 200.0 + 4.2 + 0.8 - 0.05)

    def test_a_footbridge_climbs_its_steps_as_steeply_as_stairs(self):
        """Steps mapped on the footbridge climb 5 m in 10 m from the open ground at each end to
        clear the street: half as steep again as a ramp may be, as stairs are. It meets the ground
        at its ends and clears the street."""
        bridge = {"bridge": "yes", "layer": "1"}
        data = town(lambda x, y: np.full_like(x, 200.0),
                    [("foot", {"highway": "footway"}, [(0, 50), (32, 50)]), ("stairs", {"highway": "steps", **bridge}, [(32, 50), (42, 50)]),
                     ("deck", {"highway": "footway", **bridge}, [(42, 50), (58, 50)]), ("stairs2", {"highway": "steps", **bridge}, [(58, 50), (68, 50)]),
                     ("foot2", {"highway": "footway"}, [(68, 50), (100, 50)]), ("street", {"highway": "residential"}, [(50, 0), (50, 100)])],
                    [("road", 0, [(46, 0), (54, 0), (54, 100), (46, 100)])])
        r = solve_window(data, BOX, quiet)
        p = self.walk(r)
        self.assertEqual(p.c.status, "")
        s = p.c.locate(np.array([[32.0, 50.0], [50.0, 50.0], [68.0, 50.0]]))[0]
        z = p.running(s)
        self.assertGreater(float(z[1]), 200.0 + 4.2 + 0.8 - 0.05)
        self.assertLess(np.abs(z[[0, 2]] - 200.0).max(), 0.3)

    def test_a_footbridges_end_is_where_the_path_coming_up_to_it_arrives(self):
        """A path ramps up to each end at 1 in 5 (the ground LiDAR sees, 2-6 m past the end):
        the end is as high as that slope reaches at it, not the ground's middle height there."""
        def z(x, y):
            band = np.abs(y - 50) <= 1.4
            return np.where(band & (x < 30), 200 + np.clip(x, 0, 30) / 5, np.where(band & (x > 70), 200 + np.clip(100 - x, 0, 30) / 5, 200.0))
        data = town(z, [("foot", {"highway": "footway"}, [(0, 50), (30, 50)]), ("deck", {"highway": "footway", "bridge": "yes", "layer": "1"}, [(30, 50), (70, 50)]),
                        ("foot2", {"highway": "footway"}, [(70, 50), (100, 50)]), ("street", {"highway": "residential"}, [(50, 0), (50, 100)])],
                    [("road", 0, [(46, 0), (54, 0), (54, 100), (46, 100)])])
        r = solve_window(data, BOX, quiet)
        ends = sorted((o[0], o[2]) for o in self.walk(r).c.seen if o[4] == "landing")
        self.assertEqual(len(ends), 2)
        for _, h in ends:
            self.assertAlmostEqual(h, 206.0, delta=0.15)

    def test_a_footbridge_crossing_a_bridge_at_its_own_layer_is_on_its_deck(self):
        """A footway mapped across a road bridge at the bridge's own layer (a crossing on its
        deck, between the sidewalks): it is on the deck, not a footbridge of its own, and asks no
        room under it; the road is not pushed under it."""
        lines = [("transport edge", "1", 1, (0, y, 100, y, 205.0)) for y in (46, 54)]
        data = town(lambda x, y: np.full_like(x, 205.0),
                    [("bridge", {"highway": "residential", "bridge": "yes", "layer": "1"}, [(0, 50), (100, 50)]),
                     ("across", {"highway": "footway", "bridge": "yes", "layer": "1"}, [(50, 38), (50, 62)])],
                    [("bridge", 1, BOXED(0, 100, 46, 54)), ("road", 1, BOXED(0, 100, 46, 54))], lines)
        r = solve_window(data, BOX, quiet)
        self.assertFalse([c for c in r.crossings if "under walk" in c["what"]])
        self.assertFalse([p for p in r.profiles if p.c.mode == "walk"])
        road = next(p for p in r.profiles if p.c.mode == "road")
        self.assertLess(abs(float(road.running(road.c.locate(np.array([[50.0, 50.0]]))[0])[0]) - 205.0), 0.2)

    def test_a_street_bridges_sidewalk_mapped_on_its_own_is_on_the_street_deck(self):
        """A road bridge's sidewalk, mapped as a footway bridge of its own along it at its layer,
        whose outer edge the survey has lower than the carriageway (a cornice): it is the
        street's sidewalk, on the street's deck as before, not a footbridge of its own drawn from
        that edge."""
        lines = [("transport edge", "1", 1, (0, y, 100, y, 205.0)) for y in (46, 54)] + [("building edge", "2", 1, (0, 58, 100, 58, 204.0))]
        data = town(lambda x, y: np.full_like(x, 205.0),
                    [("bridge", {"highway": "residential", "bridge": "yes", "layer": "1"}, [(0, 50), (100, 50)]),
                     ("pavement", {"highway": "footway", "bridge": "yes", "layer": "1"}, [(0, 56), (100, 56)])],
                    [("bridge", 1, BOXED(0, 100, 42, 58)), ("road", 1, BOXED(0, 100, 46, 54))], lines)
        r = solve_window(data, BOX, quiet)
        self.assertFalse([p for p in r.profiles if p.c.mode == "walk"])
        self.assertNotIn("OSM/pavement", r.status)

    def test_a_tram_bridges_sidewalk_mapped_on_its_own_is_on_its_deck(self):
        """A tram bridge's sidewalk, mapped as a footway bridge of its own along it at its layer:
        on the tram bridge's deck as before, not a footbridge of its own."""
        data = town(lambda x, y: np.full_like(x, 205.0),
                    [("tram", {"railway": "tram", "bridge": "yes", "layer": "1"}, [(0, 50), (100, 50)]),
                     ("pavement", {"highway": "footway", "bridge": "yes", "layer": "1"}, [(0, 54), (100, 54)])],
                    [("bridge", 1, BOXED(0, 100, 46, 56))], [("transport edge", "1", 1, (0, y, 100, y, 205.0)) for y in (46, 56)])
        r = solve_window(data, BOX, quiet)
        self.assertFalse([p for p in r.profiles if p.c.mode == "walk"])

    def test_a_footbridge_nothing_gives_a_height_is_not_drawn_and_told_not_a_fault(self):
        """A footbridge between two buildings (a skywalk): no edge on it, and neither end on open
        ground or a street: not drawn, told with its metres, no fault (it lies on the land)."""
        from terrain3_compare import area
        data = town(lambda x, y: np.full_like(x, 200.0), [("sky", {"highway": "footway", "bridge": "yes", "layer": "2"}, [(30, 50), (70, 50)])],
                    [("building", 0, BOXED(10, 32, 30, 70)), ("building", 0, BOXED(68, 90, 30, 70))])
        r = solve_window(data, BOX, quiet)
        self.assertFalse([p for p in r.profiles if p.c.mode == "walk"])
        v = r.status["OSM/sky"]
        self.assertEqual((v["status"], v["kind"]), ("not drawn", "footpath"))
        self.assertIn("not drawn", r.ledger["OSM/sky"])
        rep = area.report(data, BOX, r, judged(data, r, BOX), [])
        self.assertEqual(rep["clusters"].get("footpath", 0), 0)

    def test_another_decks_edges_beside_a_footbridge_are_not_its_own(self):
        """A road deck at 203 runs beside a footbridge (y = 52-60) that the survey has no deck
        for: its edges are not the footbridge's; the footbridge is as high as its landings."""
        lines = [("transport edge", "1", 1, (30, y, 70, y, 203.0)) for y in (52, 60)]
        data = overbridge(under=False, tower=200.0)
        data["areas"].append({"kind": "road", "level": 1, "id": "area/deck", "rings": [np.array([*BOXED(30, 70, 52, 60), (30, 52)], float)]})
        data["lines"] += [{"sort": o, "id": f"edge/b{n}", "kind": k, "level": v, "pts": line(*q, step=2.0)} for n, (k, o, v, q) in enumerate(lines)]
        r = solve_window(data, BOX, quiet)
        p = self.walk(r)
        self.assertFalse([o for o in p.c.seen if o[4] == "deck edge"])
        self.assertLess(np.abs(p.running(p.c.s) - 200.0).max(), 0.15)

    def test_a_footbridge_under_another_bridge_reads_none_of_its_edges(self):
        """A stepped footbridge over a stream and its towpath (y = 50, x = 42-58) passes under a railway viaduct along
        it, whose deck the survey has at 208 (the viaduct's surface carries the footbridge's whole
        length): from the banks at 200 and 201 it could climb to none of those edges, even as
        steeply as stairs; it runs between its banks."""
        lines = [("transport edge", "1", 1, (41, y, 59, y, 208.0)) for y in (47, 53)]
        data = town(lambda x, y: np.where((x > 42) & (x < 58), 197.0, np.where(x < 50, 200.0, 201.0)),
                    [("bank", {"highway": "footway"}, [(0, 50), (42, 50)]), ("bridge", {"highway": "steps", "bridge": "yes", "layer": "1"}, [(42, 50), (58, 50)]),
                     ("bank2", {"highway": "footway"}, [(58, 50), (100, 50)]), ("towpath", {"highway": "path"}, [(50, 0), (50, 100)])],
                    [("bridge", 2, BOXED(41, 59, 47, 53))], lines)
        r = solve_window(data, BOX, quiet)
        p = self.walk(r)
        self.assertFalse([o for o in p.c.seen if o[4] == "deck edge"])
        self.assertLess(float(p.running(p.c.s).max()), 201.3)

    def test_a_way_going_on_from_a_footbridges_end_is_not_below_it(self):
        """A footbridge the survey has edges for, from a bank into a building, the survey's bridge
        outline a metre past each end: the paths going on from its ends are where it ends, not
        ways under its deck that nothing gives a height (told as kept solid under it, a fault)."""
        lines = [("transport edge", "16", 1, (30, y, 70, y, 205.0, 206.0)) for y in (48, 52)]
        data = town(lambda x, y: np.where((x > 30) & (x < 70), 195.0, 205.0),
                    [("bank", {"highway": "footway"}, [(0, 50), (28.5, 50)]), ("link", {"highway": "footway"}, [(28.5, 50), (30, 50)]),
                     ("bridge", {"highway": "footway", "bridge": "yes", "layer": "1", "width": "4"}, [(30, 50), (70, 50)]),
                     ("hall", {"highway": "footway"}, [(70, 50), (71.5, 50), (100, 50)])],
                    [("bridge", 1, BOXED(29, 71, 48, 52)), ("building", 0, BOXED(70, 100, 40, 60))], lines)
        r = solve_window(data, BOX, quiet)
        p = self.walk(r)
        self.assertGreater(sum(o[4] == "deck edge" for o in p.c.seen), 5)
        self.assertFalse([u for u in r.unheighted if u["way"] in ("OSM/link", "OSM/hall")])

    def test_steps_going_down_off_a_footbridges_side_are_not_below_it(self):
        """Steps leave the footbridge from its side, half-way along, down to the bank (as stairs
        come down off a bridge to an island): joined to it there, not a way under its deck that
        nothing gives a height (told as kept solid under it, a fault)."""
        lines = [("transport edge", "16", 1, (20, y, 80, y, 205.0)) for y in (48, 52)]
        data = town(lambda x, y: np.where((x > 20) & (x < 80), 195.0, 205.0),
                    [("bank", {"highway": "footway"}, [(0, 50), (20, 50)]), ("bridge", {"highway": "footway", "bridge": "yes", "layer": "2", "width": "4"}, [(20, 50), (80, 50)]),
                     ("bank2", {"highway": "footway"}, [(80, 50), (100, 50)]),
                     ("top", {"highway": "footway", "layer": "1"}, [(50, 50), (50, 53)]), ("down", {"highway": "steps"}, [(50, 53), (50, 75)])],
                    [("bridge", 1, BOXED(20, 80, 48, 52))], lines)
        r = solve_window(data, BOX, quiet)
        self.assertGreater(sum(o[4] == "deck edge" for o in self.walk(r).c.seen), 5)
        self.assertFalse([u for u in r.unheighted if u["way"] == "OSM/top"])

    def test_a_footbridge_ending_on_another_bridge_takes_no_landing_there(self):
        """A short footbridge branching off a long one (a skywalk between two buildings, which
        nothing gives a height): its end there is on that bridge, not on the ground under it; with
        one end only it is not drawn, and told."""
        data = town(lambda x, y: np.full_like(x, 200.0), [("sky", {"highway": "footway", "bridge": "yes", "layer": "2"}, [(20, 50), (80, 50)]),
                                                           ("stub", {"highway": "footway", "bridge": "yes", "layer": "2"}, [(50, 50), (50, 30)]),
                                                           ("path", {"highway": "footway"}, [(50, 30), (50, 10)])],
                    [("building", 0, BOXED(5, 22, 40, 60)), ("building", 0, BOXED(78, 95, 40, 60))])
        r = solve_window(data, BOX, quiet)
        self.assertFalse([p for p in r.profiles if p.c.mode == "walk"])
        self.assertEqual(r.status["OSM/stub"]["status"], "not drawn")

    def test_a_footbridge_that_falls_back_is_a_footpath_fault(self):
        from terrain3.build import status
        from terrain3.corridors import Corridor
        import shapely
        c = Corridor("OSM/w1", "walk", shapely.LineString([(0, 0), (10, 0)]), ["OSM/w1"], status="fallback", why="x")
        self.assertEqual(status([c], [], {}, shapely.box(-5, -5, 15, 5))["OSM/w1"]["kind"], "footpath")


def plank(z=lambda x, y: np.full_like(x, 200.0), deck=None, extra=(), areas=(), lines=(), rails=(), on=((0, 50), (30, 50), (70, 50), (100, 50)), cut=True):
    """A footbridge from (30, 50) to (70, 50) at layer 1 (tags `deck`), a path going on from each
    end. Under it (`cut`) a path north-south at x = 50 in a cutting 4 m below the ground LiDAR
    has (x = 47-53); otherwise nothing under it unless `extra` puts it there."""
    a, b, c, d = on
    lane = [("lane", {"highway": "footway"}, [(50, 0), (50, 100)])] if cut else []
    ground = (lambda x, y: np.where(np.abs(x - 50) < 3, z(x, y) - 4.0, z(x, y))) if cut else z
    return town(ground, [("path", {"highway": "footway"}, [a, b]), ("deck", deck or {"highway": "footway", "bridge": "yes", "layer": "1"}, [b, c]),
                         ("path2", {"highway": "footway"}, [c, d]), *lane, *extra], areas, lines, rails)


def viaduct(top):
    """A path's footbridge, north-south (x = 50, y = 30-70, at the ground's 200), under a railway on
    an embankment, east-west at y = 50, its surveyed axis at `top`, the map's way at layer 0."""
    data = plank(lambda x, y: np.where(np.abs(y - 50) < 4, top, 200.0), on=((50, 0), (50, 30), (50, 70), (50, 100)), cut=False,
                 extra=[("line", {"railway": "rail"}, [(0, 50), (100, 50)])], rails=[{"id": "DI/line", "mode": "rail", "pts": line(0, 50, 100, 50, top)}])
    return data


class FootbridgeChecks(unittest.TestCase):
    """The second round of footbridges as decks (gate of 25 December): where each end lands, by the
    survey first; a footbridge its heights put too low over what it crosses, or too close under
    what crosses over it, is not drawn and told; and the rules the first round's tests left
    unpinned."""

    def walk(self, r):
        return next((p for p in r.profiles if p.c.mode == "walk"), None)

    def ends(self, r):
        return sorted((round(o[0], 1), o[2], o[4]) for o in self.walk(r).c.seen if o[4] != "deck edge")

    # -- landings --

    def test_a_footbridge_lands_where_the_survey_has_the_ground_past_its_end(self):
        """The survey's path edges 1 m higher than LiDAR's ground past each end: the survey wins
        on open level-0 ground where it has a line (owner, 22 December), so the ends are there."""
        lines = [("transport edge", "2", 0, (x0, y, x1, y, 201.0)) for y in (48.5, 51.5) for x0, x1 in ((20, 30), (70, 80))]
        r = solve_window(plank(lines=lines), BOX, quiet)
        e = self.ends(r)
        self.assertEqual([w for *_, w in e], ["survey landing"] * 2)
        for _, h, _ in e:
            self.assertAlmostEqual(h, 201.0, delta=0.05)
        self.assertLess(np.abs(self.walk(r).running(np.array([0.0, 20.0, 40.0])) - 201.0).max(), 0.15)

    def test_the_survey_where_it_lands_is_the_nearest_past_the_end(self):
        """The survey has the path at 201 at the end and 3-6 m past it a kerb 2 m lower (a street
        beyond): the landing is the path's, the nearest counting most, nothing past ASHORE."""
        lines = [("transport edge", "2", 0, (x0, y, x1, y, 201.0)) for y in (48.5, 51.5) for x0, x1 in ((27.5, 30), (70, 72.5))]
        lines += [("transport edge", "1", 0, (x0, y, x1, y, 199.0)) for y in (48.5, 51.5) for x0, x1 in ((20, 26.5), (73.5, 80))]
        r = solve_window(plank(lines=lines), BOX, quiet)
        for _, h, w in self.ends(r):
            self.assertEqual(w, "survey landing")
            self.assertAlmostEqual(h, 201.0, delta=0.05)

    def test_a_deck_edge_recorded_at_the_ground_level_is_no_landing(self):
        """The survey has lines at 203 on the ground's level inside a raised surface it has beside
        the west end (a deck's edge recorded at level 0): not where the footbridge lands; the path
        going north-west from that end lands it on the open ground LiDAR sees, at 200."""
        lines = [("transport edge", "2", 0, (25, 48, 28.6, 48, 203.0))]
        data = plank(lines=lines, areas=[("pavement", 1, BOXED(20, 29, 44, 50.5))], on=((20, 60), (30, 50), (70, 50), (100, 50)))
        r = solve_window(data, BOX, quiet)
        e = self.ends(r)
        self.assertEqual(e[0][2], "landing")
        self.assertAlmostEqual(e[0][1], 200.0, delta=0.1)

    def test_the_lidar_landing_starts_past_the_deck(self):
        """Only where the survey has no line: LiDAR from LANDING[0] past the end; what it sees in
        the first 2 m (the abutment, a metre up) is not the ground the footbridge comes down onto."""
        def z(x, y):
            g = np.full_like(x, 200.0)
            return np.where((np.abs(y - 50) < 3) & (((x > 28.5) & (x < 30)) | ((x > 70) & (x < 71.5))), 201.0, g)
        r = solve_window(plank(z), BOX, quiet)
        for _, h, w in self.ends(r):
            self.assertEqual(w, "landing")
            self.assertAlmostEqual(h, 200.0, delta=0.15)

    def test_a_walls_smear_past_the_end_is_not_read_as_its_landing(self):
        """5.5 m past each end a wall drops 5 m: LiDAR there is the wall's smear, not ground."""
        r = solve_window(plank(lambda x, y: np.where((x < 24.5) | (x > 75.5), 195.0, 200.0)), BOX, quiet)
        for _, h, _ in self.ends(r):
            self.assertAlmostEqual(h, 200.0, delta=0.15)

    def test_a_landing_read_up_a_steep_bank_is_no_steeper_than_steps(self):
        """The ground past each end climbs 1 in 1 away from it: the line read back to the end is
        no steeper than steps (STEPS), not the bank's slope carried down to the end."""
        rise = lambda x: np.clip(np.maximum(28 - x, x - 72), 0, None)
        r = solve_window(plank(lambda x, y: 200.0 + rise(x)), BOX, quiet)
        from terrain3.corridors import STEPS
        expect = np.median([200.0 + (q - 2) - STEPS * q for q in range(2, 7)])
        for _, h, _ in self.ends(r):
            self.assertAlmostEqual(h, expect, delta=0.15)

    def test_a_footbridge_ending_on_a_street_bridge_is_as_high_as_its_deck(self):
        """A footbridge from a landing at 205.5 onto a street bridge (the survey's deck, its edges
        at 205.5; LiDAR has the ground under it at 200): its end there is the street's deck, from
        what the street is solved from, never LiDAR under the deck."""
        data = overbridge(under=False)
        data["ways"] = [w for w in data["ways"] if w["id"] not in ("OSM/landing2", "OSM/stairs2", "OSM/foot2")]
        data["ways"].append({"id": "OSM/viaduct", "tags": {"highway": "residential", "bridge": "yes", "layer": "1"}, "pts": np.array([[70.0, 0], [70, 100]])})
        data["areas"] += [{"kind": k, "level": 1, "id": f"area/v{k}", "rings": [np.array([*BOXED(66, 74, 0, 100), (66, 0)], float)]} for k in ("road", "bridge")]
        data["lines"] += [{"sort": "1", "id": f"edge/v{x}", "kind": "transport edge", "level": 1, "pts": line(x, 0, x, 100, 205.5, step=2.0)} for x in (66, 74)]
        r = solve_window(data, BOX, quiet)
        e = self.ends(r)
        self.assertTrue(e[-1][2].startswith("end on"), e)
        self.assertAlmostEqual(e[-1][1], 205.5, delta=0.15)

    def test_a_footbridge_ending_on_another_surveyed_deck_takes_that_decks_height(self):
        """Its east end is on a raised surface the survey has (a station's deck, its edges at 204),
        not its own: the end is as high as that deck's edges there, and it is drawn."""
        lines = [("transport edge", "16", 1, (70, 44, 70, 56, 204.0))]
        data = plank(lambda x, y: np.where(x < 70, 204.0, 200.0), lines=lines, areas=[("pavement", 1, BOXED(70, 90, 44, 56))], on=((0, 50), (30, 50), (70.3, 50), (90, 50)))
        r = solve_window(data, BOX, quiet)
        self.assertIsNotNone(self.walk(r))
        e = self.ends(r)
        self.assertEqual(e[-1][2], "end on a deck")
        self.assertAlmostEqual(e[-1][1], 204.0, delta=0.05)

    def test_the_survey_is_read_before_lidar_where_both_have_the_ground(self):
        """Survey 1 m under LiDAR at one end, LiDAR alone at the other: one survey landing, one
        LiDAR landing, each as its source has it."""
        lines = [("transport edge", "2", 0, (20, y, 30, y, 199.0)) for y in (48.5, 51.5)]
        r = solve_window(plank(lines=lines), BOX, quiet)
        self.assertEqual([(w, round(h)) for _, h, w in self.ends(r)], [("survey landing", 199), ("landing", 200)])

    def test_the_survey_landing_counts_the_nearest_most(self):
        """Past the west end the survey has the path at 201 0.2 and 1 m out, and a kerb at 199
        1.8 to 3 m out (more points, further): the nearest count most, so the landing is 201."""
        data = plank()
        data["lines"] += [{"sort": o, "id": f"edge/n{n}{y}", "kind": "transport edge", "level": 0, "pts": np.array([[x, y, z] for x in xs], float)}
                          for n, (o, z, xs) in enumerate((("2", 201.0, (29.8, 29.0)), ("1", 199.0, (28.2, 27.6, 27.0)))) for y in (48.5, 51.5)]
        r = solve_window(data, BOX, quiet)
        e = self.ends(r)
        self.assertEqual(e[0][2], "survey landing")
        self.assertAlmostEqual(e[0][1], 201.0, delta=0.05)

    def test_the_survey_landing_reads_no_further_than_ashore(self):
        """Past the west end the survey has the path at 201 2 and 3 m out, and a kerb at 199 from
        3.2 to 6 m out: only what is within ASHORE (3 m) is where it lands, 201."""
        data = plank()
        data["lines"] += [{"sort": o, "id": f"edge/a{n}{y}", "kind": "transport edge", "level": 0, "pts": np.array([[x, y, z] for x in xs], float)}
                          for n, (o, z, xs) in enumerate((("2", 201.0, (28.0, 27.0)), ("1", 199.0, (26.8, 25.8, 24.8, 24.0)))) for y in (48.5, 51.5)]
        r = solve_window(data, BOX, quiet)
        e = self.ends(r)
        self.assertEqual(e[0][2], "survey landing")
        self.assertAlmostEqual(e[0][1], 201.0, delta=0.05)

    def test_a_footbridge_with_one_end_and_no_deck_edges_is_not_drawn(self):
        """Its east end goes into a building (nothing read there): one end landed, no edge on its
        deck. Not drawn, told."""
        r = solve_window(plank(areas=[("building", 0, BOXED(70, 100, 30, 70))]), BOX, quiet)
        self.assertIsNone(self.walk(r))
        self.assertIn("one end", r.status["OSM/deck"]["why"])

    def test_a_footbridge_over_a_path_nothing_gives_a_height_beside_is_not_drawn(self):
        """A path passes under it between two buildings that come up to the deck on both sides
        (nothing read beside the deck, and no survey): how much room it has is not known. Not
        drawn, told; not a way kept solid under a deck."""
        houses = [("building", 0, BOXED(40, 60, 30, 48.6)), ("building", 0, BOXED(40, 60, 51.4, 70))]
        r = solve_window(plank(areas=houses, extra=[("under", {"highway": "footway"}, [(50, 0), (50, 100)])], cut=False), BOX, quiet)
        self.assertIsNone(self.walk(r))
        self.assertIn("nothing gives a height", r.status["OSM/deck"]["why"])
        self.assertEqual(r.unheighted, [])

    # -- too low over, too close under --

    def test_a_footbridge_too_low_over_a_street_is_not_drawn_and_the_street_is_left_alone(self):
        """Landings 3 m over the street it crosses, which needs 4.2 m free and the deck 0.8 m: the
        records contradict a deck there. Not drawn, told (no fault), the street not pushed down."""
        data = overbridge(tower=203.0)
        r = solve_window(data, BOX, quiet)
        self.assertIsNone(self.walk(r))
        v = r.status["OSM/deck"]
        self.assertEqual((v["status"], v["kind"]), ("not drawn", "footpath"))
        self.assertIn("m over OSM/street", v["why"])
        st = next(p for p in r.profiles if "OSM/street" in p.c.sources)
        self.assertLess(abs(float(st.running(st.c.locate(np.array([[50.0, 50.0]]))[0])[0]) - 200.0), 0.1)

    def test_a_footbridge_level_with_the_streets_it_crosses_is_not_drawn(self):
        """A footbridge mapped across streets at their own height (a forecourt deck they share,
        13_73): not over them; not drawn as a deck of its own."""
        r = solve_window(overbridge(tower=200.0), BOX, quiet)
        self.assertIsNone(self.walk(r))
        self.assertEqual(r.status["OSM/deck"]["status"], "not drawn")

    def test_a_footbridge_with_room_under_a_railway_viaduct_is_drawn_and_the_railway_is_over_it(self):
        """A path's footbridge (at 200) passes under a railway on an embankment the map has at
        layer 0 (its axis at 206): room enough under the railway; the footbridge is drawn, and the
        railway, solved 6 m over the deck, is not told as kept solid under it."""
        r = solve_window(viaduct(206.0), BOX, quiet)
        self.assertIsNotNone(self.walk(r))
        self.assertFalse([u for u in r.unheighted if "rail" in u["way"] or u["way"].startswith("DI/")], r.unheighted)

    def test_a_footbridge_too_close_under_a_railway_is_not_drawn(self):
        """The same railway 2.5 m over the footbridge, which needs 2.2 m free and 0.9 m of the
        railway's structure: not drawn, and told."""
        r = solve_window(viaduct(202.5), BOX, quiet)
        self.assertIsNone(self.walk(r))
        self.assertIn("m under", r.status["OSM/deck"]["why"])

    def test_a_footbridge_too_low_over_a_path_under_it_is_not_drawn(self):
        """A path crosses under it with the ground past the deck 1 m under the deck: no walker's
        room (2.2 m and the deck's 0.8 m). Not drawn, and nothing kept solid under it is told."""
        lines = [("transport edge", "2", 0, (x0, y, x1, y, 201.0)) for y in (48.5, 51.5) for x0, x1 in ((20, 30), (70, 80))]
        r = solve_window(plank(lines=lines, extra=[("under", {"highway": "path"}, [(50, 0), (50, 100)])], cut=False), BOX, quiet)
        self.assertIsNone(self.walk(r))
        self.assertIn("m over OSM/under", r.status["OSM/deck"]["why"])
        self.assertEqual(r.unheighted, [])

    def test_a_footbridge_high_over_a_path_under_it_is_drawn_and_the_path_has_its_height(self):
        """The same path under it, with the landings 5.5 m up (the survey's): drawn; the path under
        it has its height from the ground past the deck, nothing kept solid."""
        lines = [("transport edge", "2", 0, (x0, y, x1, y, 205.5)) for y in (48.5, 51.5) for x0, x1 in ((20, 30), (70, 80))]
        r = solve_window(plank(lines=lines, extra=[("under", {"highway": "path"}, [(50, 0), (50, 100)])], cut=False), BOX, quiet)
        self.assertIsNotNone(self.walk(r))
        self.assertEqual(r.unheighted, [])

    def test_two_footbridges_crossing_without_room_between_are_not_drawn(self):
        """Two footbridges cross each other 2 m apart in height (28_43): neither is a storey over
        the other (2.2 m free and 0.8 m of deck); neither is drawn, both told, no fallback."""
        lines = [("transport edge", "2", 0, (x0, y, x1, y, 201.0)) for y in (48.5, 51.5) for x0, x1 in ((20, 30), (70, 80))]
        lines += [("transport edge", "2", 0, (x, y0, x, y1, 203.0)) for x in (48.5, 51.5) for y0, y1 in ((20, 30), (70, 80))]
        extra = [("up", {"highway": "footway"}, [(50, 0), (50, 30)]), ("over", {"highway": "footway", "bridge": "yes", "layer": "2"}, [(50, 30), (50, 70)]),
                 ("up2", {"highway": "footway"}, [(50, 70), (50, 100)])]
        r = solve_window(plank(lines=lines, extra=extra, cut=False), BOX, quiet)
        self.assertFalse([p for p in r.profiles if p.c.mode == "walk"])
        self.assertEqual({r.status[k]["status"] for k in ("OSM/deck", "OSM/over")}, {"not drawn"})

    def test_a_footbridge_whose_ends_it_could_not_climb_between_is_not_drawn(self):
        """Its ends 6 m apart in height over 15 m, no steps on it: steeper than a ramp may be
        (RAMP) by more than SAME; one end is not where it is. Not drawn, and told."""
        lines = [("transport edge", "2", 0, (20, y, 30, y, 200.0)) for y in (48.5, 51.5)] + [("transport edge", "2", 0, (45, y, 55, y, 206.0)) for y in (48.5, 51.5)]
        r = solve_window(plank(lines=lines, on=((0, 50), (30, 50), (45, 50), (100, 50))), BOX, quiet)
        self.assertIsNone(self.walk(r))
        self.assertIn("apart in height", r.status["OSM/deck"]["why"])

    def test_a_footbridge_with_steps_on_it_may_climb_from_its_ends_to_clear_a_street(self):
        """Its steps let it climb from its ends at 200 as stairs do (STEPS): enough over the
        street at its middle, so it is drawn; without steps the same footbridge is not."""
        def data(steps):
            t = {"highway": "steps" if steps else "footway", "bridge": "yes", "layer": "1"}
            return town(lambda x, y: np.full_like(x, 200.0),
                        [("foot", {"highway": "footway"}, [(0, 50), (32, 50)]), ("stairs", t, [(32, 50), (42, 50)]),
                         ("deck", {"highway": "footway", "bridge": "yes", "layer": "1"}, [(42, 50), (58, 50)]), ("stairs2", t, [(58, 50), (68, 50)]),
                         ("foot2", {"highway": "footway"}, [(68, 50), (100, 50)]), ("street", {"highway": "residential"}, [(50, 0), (50, 100)])],
                        [("road", 0, [(46, 0), (54, 0), (54, 100), (46, 100)])])
        self.assertIsNotNone(self.walk(solve_window(data(True), BOX, quiet)))
        self.assertIsNone(self.walk(solve_window(data(False), BOX, quiet)))

    def test_a_path_the_footbridge_branches_off_at_its_end_is_not_under_it(self):
        """A path runs north-south through the footbridge's east end (the footbridge leaves it
        there, 18_57), along a rough bank where LiDAR has no open ground: it meets the deck at
        its end, crossing it nowhere between; not a way under the deck that nothing gives a
        height (told as kept solid under it, a fault)."""
        z = lambda x, y: np.where((x > 68.6) & (x < 70.5) & (np.abs(y - 50) > 1.5), 200.0 + 3.0 * ((np.round(x) + np.round(y)) % 2), 200.0)
        r = solve_window(plank(z, extra=[("by", {"highway": "footway"}, [(69.5, 0), (69.5, 100)])]), BOX, quiet)
        self.assertIsNotNone(self.walk(r))
        self.assertFalse([u for u in r.unheighted if u["way"] == "OSM/by"])

    def test_a_path_through_its_end_that_also_crosses_it_is_under_it(self):
        """A path passes the footbridge's east end (0.4 m off it), turns back and crosses under
        it 3.5 m from that end, in a cutting 4 m deep: it crosses the deck between its ends, so
        it is a way under it, and the deck is open over it (E1) as over the lane at x = 50."""
        leg = shapely.LineString([(68, 53), (64, 45), (45, 30)])
        def z(x, y):
            d = shapely.distance(leg, shapely.points(np.c_[np.ravel(x), np.ravel(y)])).reshape(np.shape(x))
            return np.where(d < 2.5, 196.0, 200.0)
        r = solve_window(plank(z, extra=[("vee", {"highway": "footway"}, [(70.4, 100), (70.4, 50), (68, 53), (64, 45), (45, 30)]),
                                         ("street", {"highway": "residential"}, [(0, 90), (100, 90)])], areas=[("road", 0, BOXED(0, 100, 86, 94))]), BOX, quiet)
        self.assertIsNotNone(self.walk(r))
        self.assertGreater(next(u for u in r.underdeck if u["deck"] == "walk/deck")["bridge m"], 6.0)

    def test_a_boardwalk_is_no_footbridge(self):
        """Planks on the ground (bridge=boardwalk), at layer 0, with a path crossing them at their
        level: no deck, no corridor; it lies on the land."""
        r = solve_window(plank(deck={"highway": "footway", "bridge": "boardwalk"}), BOX, quiet)
        self.assertFalse([p for p in r.profiles if p.c.mode == "walk"])
        self.assertNotIn("OSM/deck", r.status)

    # -- the rules the first round left unpinned --

    def test_a_footway_area_on_a_bridge_is_no_footbridge(self):
        """A pedestrian area (area=yes) mapped on a bridge: an outline, not a way to build a deck along."""
        data = plank(extra=[("plaza", {"highway": "pedestrian", "area": "yes", "bridge": "yes", "layer": "1"}, [(20, 20), (40, 20), (40, 40), (20, 40), (20, 20)])])
        r = solve_window(data, BOX, quiet)
        self.assertFalse([p for p in r.profiles if "OSM/plaza" in p.c.sources])
        self.assertNotIn("OSM/plaza", r.status)

    def test_a_footbridge_shorter_than_join_is_none(self):
        """A footbridge way 0.4 m long: shorter than JOIN, a fold in the map, not a deck."""
        data = plank(extra=[("crumb", {"highway": "footway", "bridge": "yes", "layer": "1"}, [(20, 20), (20.4, 20)])])
        r = solve_window(data, BOX, quiet)
        self.assertFalse([p for p in r.profiles if "OSM/crumb" in p.c.sources])
        self.assertNotIn("OSM/crumb", r.status)

    def test_a_footbridge_chain_is_at_its_highest_layer(self):
        """A sidewalk along a street bridge at layer 2, mapped as two footway bridges, one at layer
        1 and one at 2: one chain at layer 2, the street's, so it is the street's sidewalk."""
        lines = [("transport edge", "1", 2, (0, y, 100, y, 205.0)) for y in (46, 54)]
        data = town(lambda x, y: np.full_like(x, 205.0),
                    [("bridge", {"highway": "residential", "bridge": "yes", "layer": "2"}, [(0, 50), (100, 50)]),
                     ("pave1", {"highway": "footway", "bridge": "yes", "layer": "1"}, [(0, 56), (30, 56)]),
                     ("pave2", {"highway": "footway", "bridge": "yes", "layer": "2"}, [(30, 56), (100, 56)])],
                    [("bridge", 2, BOXED(0, 100, 42, 58)), ("road", 2, BOXED(0, 100, 46, 54))], lines)
        r = solve_window(data, BOX, quiet)
        self.assertFalse([p for p in r.profiles if p.c.mode == "walk"])
        self.assertFalse([k for k in r.status if "pave" in k])  # (not a footbridge at all: no status)

    def test_a_footbridge_leaving_a_street_bridge_across_it_is_no_sidewalk(self):
        """A footbridge at the street bridge's layer leaves it nearly at right angles (7 degrees
        off), more than half of it within the street's sheet (a path passes under it): it does
        not run along the street (BESIDE), so it is no sidewalk."""
        lines = [("transport edge", "1", 1, (0, y, 100, y, 205.5)) for y in (46, 54)]
        data = town(lambda x, y: np.where(np.abs(y - 60) < 2, 199.0, np.where(y > 54, 205.5, 200.0)),
                    [("bridge", {"highway": "residential", "bridge": "yes", "layer": "1"}, [(0, 50), (100, 50)]),
                     ("arm", {"highway": "footway", "bridge": "yes", "layer": "1"}, [(50, 50), (52, 66)]), ("on", {"highway": "footway"}, [(52, 66), (52, 100)]),
                     ("lane", {"highway": "footway"}, [(0, 60), (100, 60)])],
                    [("bridge", 1, BOXED(0, 100, 46, 54)), ("road", 1, BOXED(0, 100, 46, 54))], lines)
        r = solve_window(data, BOX, quiet)
        self.assertTrue([p for p in r.profiles if p.c.mode == "walk"])

    def test_a_footbridge_along_a_street_bridge_for_most_of_it_is_its_sidewalk(self):
        """A footway bridge runs along a street bridge for 70 % of its length, then goes on past
        the bridge's end: more than ALONG_DECK of it is the street's sidewalk, so it is that."""
        lines = [("transport edge", "1", 1, (0, y, 70, y, 205.0)) for y in (46, 54)]
        data = town(lambda x, y: np.where(x < 70, 205.0, 205.0),
                    [("bridge", {"highway": "residential", "bridge": "yes", "layer": "1"}, [(0, 50), (70, 50)]), ("road", {"highway": "residential"}, [(70, 50), (100, 50)]),
                     ("pavement", {"highway": "footway", "bridge": "yes", "layer": "1"}, [(10, 56), (80, 56)])],
                    [("bridge", 1, BOXED(0, 70, 42, 58)), ("road", 1, BOXED(0, 70, 46, 54))], lines)
        r = solve_window(data, BOX, quiet)
        self.assertFalse([p for p in r.profiles if p.c.mode == "walk"])

    def test_a_footbridge_over_a_street_bridge_along_it_is_no_sidewalk(self):
        """A footbridge at layer 2 runs along a street bridge at layer 1 (a gallery over it): not at
        the street's layer, so not its sidewalk; a footbridge of its own."""
        lines = [("transport edge", "1", 1, (0, y, 100, y, 205.0)) for y in (46, 54)]
        data = town(lambda x, y: np.where(np.abs(y - 56) < 6, 210.0, 205.0),
                    [("bridge", {"highway": "residential", "bridge": "yes", "layer": "1"}, [(0, 50), (100, 50)]),
                     ("gallery", {"highway": "footway", "bridge": "yes", "layer": "2"}, [(20, 56), (80, 56)]),
                     ("g1", {"highway": "footway"}, [(0, 56), (20, 56)]), ("g2", {"highway": "footway"}, [(80, 56), (100, 56)])],
                    [("bridge", 1, BOXED(0, 100, 46, 54)), ("road", 1, BOXED(0, 100, 46, 54))], lines)
        r = solve_window(data, BOX, quiet)
        self.assertNotEqual(r.status.get("OSM/gallery", {}).get("why", ""), "lies on the land; no profile of its own")
        self.assertNotEqual(r.ledger.get("OSM/gallery"), "lies on the land; no profile of its own")

    def test_a_footbridges_own_deck_edges_are_on_its_own_rim_only(self):
        """A footbridge on its own surveyed deck (edges at 205.5) beside another deck whose edge is
        3 m away at 204.6: only its own rim's edges are its deck's."""
        lines = [("transport edge", "16", 1, (30, y, 70, y, 205.5)) for y in (48, 52)] + [("transport edge", "1", 1, (30, 55, 70, 55, 204.6))]
        data = overbridge(under=False)
        data["areas"] += [{"kind": k, "level": 1, "id": f"area/x{n}", "rings": [np.array([*p, p[0]], float)]} for n, (k, p) in enumerate((("bridge", BOXED(30, 70, 48, 52)), ("road", BOXED(30, 70, 55, 62))))]
        data["lines"] += [{"sort": o, "id": f"edge/x{n}", "kind": k, "level": v, "pts": line(*q, step=2.0)} for n, (k, o, v, q) in enumerate(lines)]
        r = solve_window(data, BOX, quiet)
        p = self.walk(r)
        self.assertTrue(all(abs(o[2] - 205.5) < 0.01 for o in p.c.seen if o[4] == "deck edge"))
        self.assertLess(np.abs(p.running(p.c.s) - 205.5).max(), 0.15)

    def test_the_grounds_lines_on_a_footbridges_rim_are_not_its_deck(self):
        """Its own surveyed deck has its edges at 205.5 near its ends; mid-span the rim's lines are
        on the ground's level at 204.8 (the foot of the parapet, or a deck's edge recorded at level
        0): those are not the deck's edges."""
        lines = [("transport edge", "16", 1, (x0, y, x1, y, 205.5)) for y in (48, 52) for x0, x1 in ((30, 38), (62, 70))]
        lines += [("transport edge", "16", 0, (42, y, 58, y, 204.8)) for y in (48, 52)]
        data = overbridge(under=False)
        data["areas"].append({"kind": "bridge", "level": 1, "id": "area/own", "rings": [np.array([*BOXED(30, 70, 48, 52), (30, 48)], float)]})
        data["lines"] += [{"sort": o, "id": f"edge/x{n}", "kind": k, "level": v, "pts": line(*q, step=2.0)} for n, (k, o, v, q) in enumerate(lines)]
        r = solve_window(data, BOX, quiet)
        p = self.walk(r)
        self.assertLess(abs(float(p.running(p.c.locate(np.array([[50.0, 50.0]]))[0])[0]) - 205.5), 0.15)

    def test_another_decks_edges_on_its_rim_off_its_way_are_dropped(self):
        """On its own deck's rim lie its edges at 205.5 and, along the middle, a lower deck's at
        203.5 (one outline for both): of all of them, those on one way from end to end."""
        lines = [("transport edge", "16", 1, (30, y, 70, y, 205.5)) for y in (48, 52)] + [("transport edge", "16", 1, (40, y, 60, y, 203.5)) for y in (48, 52)]
        data = overbridge(under=False)
        data["areas"].append({"kind": "bridge", "level": 1, "id": "area/own", "rings": [np.array([*BOXED(30, 70, 48, 52), (30, 48)], float)]})
        data["lines"] += [{"sort": o, "id": f"edge/x{n}", "kind": k, "level": v, "pts": line(*q, step=2.0)} for n, (k, o, v, q) in enumerate(lines)]
        r = solve_window(data, BOX, quiet)
        p = self.walk(r)
        self.assertFalse([o for o in p.c.seen if o[4] == "deck edge" and o[2] < 204])
        self.assertLess(abs(float(p.running(p.c.locate(np.array([[50.0, 50.0]]))[0])[0]) - 205.5), 0.15)

    def test_a_long_footbridges_own_deck_carries_deck_run_of_it(self):
        """A 60 m footbridge whose surveyed deck (edges at 206.5) carries 26 m of its middle: more
        than DECK_RUN, though less than half of it, so that is its own deck."""
        lines = [("transport edge", "16", 1, (37, y, 63, y, 206.5)) for y in (48, 52)]
        data = town(lambda x, y: np.full_like(x, 205.5),
                    [("path", {"highway": "footway"}, [(0, 50), (20, 50)]), ("deck", {"highway": "footway", "bridge": "yes", "layer": "1"}, [(20, 50), (80, 50)]),
                     ("path2", {"highway": "footway"}, [(80, 50), (100, 50)])], [("bridge", 1, BOXED(37, 63, 48, 52))], lines)
        r = solve_window(data, BOX, quiet)
        p = self.walk(r)
        self.assertGreater(sum(o[4] == "deck edge" for o in p.c.seen), 5)
        self.assertLess(abs(float(p.running(p.c.locate(np.array([[50.0, 50.0]]))[0])[0]) - 206.5), 0.15)

    def test_a_footbridges_deck_edges_are_near_its_way(self):
        """A footbridge along the north side of a wide surveyed deck it is carried by (a plaza on a
        bridge, 30 m wide): the edges on the far rim, 25 m off (0.3 m higher), are not its own
        deck's."""
        lines = [("transport edge", "16", 1, (20, 25, 80, 25, 205.8))] + [("transport edge", "16", 1, (20, 52, 80, 52, 205.5))]
        data = town(lambda x, y: np.full_like(x, 205.5),
                    [("path", {"highway": "footway"}, [(0, 50), (20, 50)]), ("deck", {"highway": "footway", "bridge": "yes", "layer": "1"}, [(20, 50), (80, 50)]),
                     ("path2", {"highway": "footway"}, [(80, 50), (100, 50)])], [("bridge", 1, BOXED(20, 80, 25, 52))], lines)
        r = solve_window(data, BOX, quiet)
        p = self.walk(r)
        self.assertFalse([o for o in p.c.seen if o[4] == "deck edge" and o[2] > 205.7])

    def test_a_footbridges_deck_edges_are_between_its_ends(self):
        """Its surveyed deck goes on 6 m past its west end (a stair head) with edges at 206.4 there:
        those past its end are not on its deck."""
        lines = [("transport edge", "16", 1, (24, y, 30, y, 206.4)) for y in (48, 52)] + [("transport edge", "16", 1, (30, y, 70, y, 205.5)) for y in (48, 52)]
        data = overbridge(under=False)
        data["areas"].append({"kind": "bridge", "level": 1, "id": "area/own", "rings": [np.array([*BOXED(24, 70, 48, 52), (24, 48)], float)]})
        data["lines"] += [{"sort": o, "id": f"edge/x{n}", "kind": k, "level": v, "pts": line(*q, step=2.0)} for n, (k, o, v, q) in enumerate(lines)]
        r = solve_window(data, BOX, quiet)
        p = self.walk(r)
        self.assertFalse([o for o in p.c.seen if o[4] == "deck edge" and (o[0] <= 0.01 or o[0] >= p.c.line.length - 0.01)])

    def test_a_footbridges_bare_deck_is_as_wide_as_the_map_has_it(self):
        """A footbridge 2 m wide (width=2) the survey has no outline for: its deck is 1 m to each
        side of its way, not a lane's half width."""
        data = overbridge()
        next(w for w in data["ways"] if w["id"] == "OSM/deck")["tags"]["width"] = "2"
        r = solve_window(data, BOX, quiet)
        self.assertIsNotNone(self.walk(r))
        self.assertLess(min(abs(h - 205.5) for h in tops(r, 40.0, 50.6)), 0.2)
        self.assertGreater(min(abs(h - 205.5) for h in tops(r, 40.0, 51.9)), 1.0)

    def test_a_footbridge_reads_lidar_beside_a_covered_railway_as_a_street_does(self):
        """A covered railway (a depot hall's track, covered=yes) runs 8 m past its east end: what
        hides LiDAR from a track (OFF round covered track) does not from a footbridge, which takes
        a street's cover; its landing there is read."""
        data = plank(extra=[("hall", {"railway": "rail", "covered": "yes"}, [(78, 0), (78, 100)])])
        r = solve_window(data, BOX, quiet)
        self.assertIsNotNone(self.walk(r))
        self.assertEqual([w for *_, w in self.ends(r)], ["landing", "landing"])

    def test_a_footbridge_stopping_on_a_streets_carriageway_comes_down_onto_it(self):
        """A footbridge ends on a street's carriageway a metre short of its axis: it comes down
        onto it there; no room is asked under it, and neither one falls back. (A path in a
        cutting at x = 35 passes under it.)"""
        data = town(lambda x, y: np.where(np.abs(x - 35) < 2, 194.0, 200.0),
                    [("path", {"highway": "footway"}, [(0, 50), (20, 50)]), ("deck", {"highway": "footway", "bridge": "yes", "layer": "1"}, [(20, 50), (49, 50)]),
                     ("street", {"highway": "residential"}, [(50, 0), (50, 100)]), ("lane", {"highway": "footway"}, [(35, 0), (35, 100)])], [("road", 0, [(46, 0), (54, 0), (54, 100), (46, 100)])])
        r = solve_window(data, BOX, quiet)
        p = self.walk(r)
        self.assertIsNotNone(p)
        self.assertEqual(p.c.status, "")
        self.assertFalse([c for c in r.crossings if "under walk" in c["what"]])
        self.assertNotIn("OSM/street", r.status)


class FootbridgeDecks(unittest.TestCase):
    """The third round of footbridges as decks (25 December): what kept real footbridges from
    being drawn (a deck's assumed structure against a surveyed one, a deck that cannot rise
    over a street, survey beside a deck's end read as its landing, a footbridge ending on
    another's side), and the rules the round-2 gate's
    surviving mutants showed unpinned."""

    def walk(self, r, src="OSM/deck"):
        return next((p for p in r.profiles if p.c.mode == "walk" and src in p.c.sources), None)

    def ends(self, r, src="OSM/deck"):
        return sorted((round(o[0], 1), o[2], o[4]) for o in self.walk(r, src).c.seen if o[4] != "deck edge")

    @staticmethod
    def surveyed(tower):
        """`overbridge` (the street at 200 under it at x = 50) with the footbridge's own deck surveyed
        at `tower`: a level-1 surface under it, its edges on the rim."""
        data = overbridge(tower=tower)
        data["areas"].append({"kind": "bridge", "level": 1, "id": "area/own", "rings": [np.array([*BOXED(30, 70, 48, 52), (30, 48)], float)]})
        data["lines"] += [{"sort": "16", "id": f"edge/own{y}", "kind": "transport edge", "level": 1, "pts": line(30, y, 70, y, tower, step=2.0)} for y in (48, 52)]
        return data

    # -- what kept real footbridges from being drawn --

    def test_a_footbridge_whose_deck_the_survey_has_is_as_thin_as_the_room_under_it_leaves(self):
        """Its own deck surveyed 4.6 m over the street under it (72_42, 66_62): both heights are
        measured, so the deck is there; it is as thin as THIN under its surface, not the 0.8 m a
        footbridge nothing measures is given, and the street keeps its height."""
        r = solve_window(self.surveyed(204.6), BOX, quiet)
        p = self.walk(r)
        self.assertIsNotNone(p, r.status.get("OSM/deck"))
        self.assertLess(p.c.need["depth"], 0.5)
        self.assertLess(abs(float(p.running(p.c.locate(np.array([[50.0, 50.0]]))[0])[0]) - 204.6), 0.15)
        st = next(q for q in r.profiles if "OSM/street" in q.c.sources)
        self.assertLess(abs(float(st.running(st.c.locate(np.array([[50.0, 50.0]]))[0])[0]) - 200.0), 0.1)

    def test_a_surveyed_footbridge_with_room_under_it_keeps_a_footbridges_depth(self):
        """Its own deck surveyed 6 m over the street: room for the street and 0.8 m of deck, so it
        keeps a footbridge's depth; thin only where nothing else leaves the room."""
        from terrain3.corridors import MODES
        r = solve_window(self.surveyed(206.0), BOX, quiet)
        p = self.walk(r)
        self.assertIsNotNone(p, r.status.get("OSM/deck"))
        self.assertEqual(p.c.need["depth"], MODES["walk"]["depth"])

    def test_a_footbridge_the_survey_has_no_deck_for_rises_over_a_street_as_a_ramp_may(self):
        """Landings 4 m over the street it crosses, 20 m from it each side, nothing on its deck
        (61_75, 85_72): a ramp anyone can walk (HUMP) rises 1.7 m in 20 m, enough for the
        street's 4.2 m and the deck's 0.8 m; it is drawn, lifted over the street by the fit, and
        the street keeps its height."""
        r = solve_window(overbridge(tower=204.0), BOX, quiet)
        p = self.walk(r)
        self.assertIsNotNone(p, r.status.get("OSM/deck"))
        self.assertEqual(p.c.status, "")
        self.assertGreater(float(p.running(p.c.locate(np.array([[50.0, 50.0]]))[0])[0]), 205.0 - 0.05)
        st = next(q for q in r.profiles if "OSM/street" in q.c.sources)
        self.assertLess(abs(float(st.running(st.c.locate(np.array([[50.0, 50.0]]))[0])[0]) - 200.0), 0.1)

    def test_the_survey_beside_a_footbridges_deck_short_of_its_end_is_no_landing(self):
        """The survey has a pavement at 197 1.5 m beside the deck in its last 3 m (a street below,
        61_75's east end): beside the deck, short of its end, is not where it comes down. Its
        landing there is the open ground past the end."""
        lines = [("transport edge", "2", 0, (66.5, y, 69.4, y, 197.0)) for y in (48.5, 51.5)]
        r = solve_window(plank(lines=lines), BOX, quiet)
        e = self.ends(r)
        self.assertEqual(e[-1][2], "landing")
        self.assertAlmostEqual(e[-1][1], 200.0, delta=0.15)

    @staticmethod
    def tee(branch_cut=196.0, main_cut=196.0):
        """A footbridge east-west (x = 30-70, y = 50) over a lane in a cutting at x = 40, and a
        branch footbridge from its middle north to (50, 80), over a lane in a cutting at y = 65
        (x > 44); paths go on from the three ends, and a street runs off to the south-east. LiDAR
        has the ground at 200."""
        def z(x, y):
            g = np.full_like(x, 200.0)
            g = np.where(np.abs(x - 40) < 2, main_cut, g)
            return np.where((np.abs(y - 65) < 2) & (x > 44), branch_cut, g)
        ways = [("path", {"highway": "footway"}, [(0, 50), (30, 50)]), ("deck", {"highway": "footway", "bridge": "yes", "layer": "1"}, [(30, 50), (70, 50)]),
                ("path2", {"highway": "footway"}, [(70, 50), (100, 50)]), ("arm", {"highway": "footway", "bridge": "yes", "layer": "1"}, [(50, 50), (50, 80)]),
                ("path3", {"highway": "footway"}, [(50, 80), (50, 100)]), ("lane", {"highway": "footway"}, [(40, 0), (40, 100)]),
                ("lane2", {"highway": "footway"}, [(44, 65), (100, 65)]), ("street", {"highway": "residential"}, [(85, 0), (85, 40)])]
        return town(z, ways)

    def test_a_footbridge_ending_on_another_ones_side_takes_its_height_there(self):
        """The branch's south end is on the main footbridge's side, a deck, not the ground (97_73,
        71_68): it is as high as the main one is there, and drawn over its lane."""
        r = solve_window(self.tee(), BOX, quiet)
        main, arm = self.walk(r), self.walk(r, "OSM/arm")
        self.assertIsNotNone(main)
        self.assertIsNotNone(arm, r.status.get("OSM/arm"))
        e = self.ends(r, "OSM/arm")
        self.assertEqual(e[0][2], f"end on {main.c.id}")
        self.assertAlmostEqual(e[0][1], float(np.interp(main.c.line.project(shapely.Point(50, 50)), main.c.s, main.c.rough)), delta=0.01)

    def test_another_footbridges_end_on_it_at_another_height_is_a_crossing(self):
        """The branch has its own surveyed deck (edges at 201.5) and a landing at its north end; its
        south end meets the main footbridge's side, which its landings put at 200 (51_36): not
        one level where they meet, so the branch is over it there, too close; the main one is
        not drawn, and told."""
        data = self.tee()
        data["areas"].append({"kind": "bridge", "level": 1, "id": "area/arm", "rings": [np.array([*BOXED(49, 51, 52, 78), (49, 52)], float)]})
        data["lines"] += [{"sort": "16", "id": f"edge/arm{x}", "kind": "transport edge", "level": 1, "pts": line(x, 52, x, 78, 201.5, step=2.0)} for x in (49, 51)]
        r = solve_window(data, BOX, quiet)
        self.assertIsNotNone(self.walk(r, "OSM/arm"), r.status.get("OSM/arm"))
        self.assertIsNone(self.walk(r))
        self.assertIn("under OSM/arm", r.status["OSM/deck"]["why"])

    def test_a_footbridge_with_an_end_in_the_air_keeps_a_footbridges_depth(self):
        """Its own deck surveyed 4.6 m over the street, but its east end goes on as a bridleway
        bridge (no landing there; 72_42): one end in the air does not show the deck is thin. With
        0.8 m of deck it is too low over the street: not drawn, and told."""
        data = self.surveyed(204.6)
        next(w for w in data["ways"] if w["id"] == "OSM/landing2")["tags"].update({"highway": "bridleway", "bridge": "yes", "layer": "1"})
        r = solve_window(data, BOX, quiet)
        self.assertIsNone(self.walk(r))
        self.assertIn("m over OSM/street", r.status["OSM/deck"]["why"])

    def test_a_footbridge_going_on_from_its_side_is_not_what_it_passes_over(self):
        """Nothing under the main footbridge (no lane at x = 40); the branch goes on from its side
        over its own lane: the main one passes over nothing, so it lies on the land, and the
        branch, whose end is only on it, is not drawn either."""
        data = self.tee(main_cut=200.0)
        data["ways"] = [w for w in data["ways"] if w["id"] != "OSM/lane"]
        r = solve_window(data, BOX, quiet)
        self.assertIsNone(self.walk(r))
        self.assertIn("lies on the land", r.status["OSM/deck"]["why"])
        self.assertIsNone(self.walk(r, "OSM/arm"))

    def test_a_footbridge_ending_only_on_one_not_drawn_is_not_drawn(self):
        """The main footbridge is too low over its lane (a cutting 2 m deep): not drawn; the branch
        whose south end is only as high as it is not drawn either, and told."""
        r = solve_window(self.tee(main_cut=198.0), BOX, quiet)
        self.assertIsNone(self.walk(r))
        self.assertIsNone(self.walk(r, "OSM/arm"))
        self.assertIn("which is not drawn", r.status["OSM/arm"]["why"])

    # -- the round-2 gate's surviving mutants --

    def test_a_line_over_the_grounds_level_past_its_end_is_no_landing(self):
        """(G10) Past its east end the survey has an upper level's edge at 205 (no surface for it):
        not the ground's level, so not where it lands; LiDAR's open ground there is."""
        lines = [("transport edge", "2", 1, (70.5, y, 74, y, 205.0)) for y in (48.5, 51.5)]
        r = solve_window(plank(lines=lines), BOX, quiet)
        e = self.ends(r)
        self.assertEqual(e[-1][2], "landing")
        self.assertAlmostEqual(e[-1][1], 200.0, delta=0.15)

    def test_a_surveyed_track_past_its_end_is_where_it_lands(self):
        """(G11) A surveyed track axis crosses the path 1.5 m past its east end, at 201: the
        survey's ground there, so it lands at 201, not on LiDAR's 200."""
        rails = [{"id": "DI/x", "mode": "tram", "pts": line(71.5, 0, 71.5, 100, 201.0, step=1.0)}]
        r = solve_window(plank(rails=rails, extra=[("tram", {"railway": "tram"}, [(71.5, 0), (71.5, 100)])]), BOX, quiet)
        e = self.ends(r)
        self.assertEqual(e[-1][2], "survey landing")
        self.assertAlmostEqual(e[-1][1], 201.0, delta=0.05)

    def test_how_high_a_way_under_it_is_is_read_past_the_deck_not_under_it(self):
        """(G12) A path under it; landings at 203.6 (the survey's), LiDAR sees the deck (203.6) over
        the path to 2.1 m off its way, and the ground 200 only in a strip past it before
        buildings: the path's height is read past the deck, 3.6 m under it, room for a walker
        and the deck; read on the deck's edge too, it would be over 200.9 and too close."""
        def z(x, y):
            return np.where((np.abs(y - 50) < 2.1) & (x > 30) & (x < 70), 203.6, 200.0)
        lines = [("transport edge", "2", 0, (x0, y, x1, y, 203.6)) for y in (48.5, 51.5) for x0, x1 in ((20, 30), (70, 80))]
        houses = [("building", 0, BOXED(40, 60, 30, 46.4)), ("building", 0, BOXED(40, 60, 53.6, 70))]
        r = solve_window(plank(z, lines=lines, areas=houses, extra=[("under", {"highway": "footway"}, [(50, 0), (50, 100)])], cut=False), BOX, quiet)
        self.assertIsNotNone(self.walk(r), r.status.get("OSM/deck"))

    def test_a_way_at_its_own_layer_crossing_it_is_not_under_it(self):
        """(G13) A footway mapped at layer 1 crosses it, nothing else under it, no surveyed deck:
        not below it; it lies on the land."""
        r = solve_window(plank(cut=False, extra=[("level", {"highway": "footway", "layer": "1"}, [(50, 0), (50, 100)])]), BOX, quiet)
        self.assertIsNone(self.walk(r))
        self.assertIn("lies on the land", r.status["OSM/deck"]["why"])

    def test_a_tunnel_under_it_is_not_what_it_passes_over(self):
        """(G14) A footway in a tunnel at layer -1 passes under it, nothing else: the ground is
        over the tunnel; it lies on the land."""
        r = solve_window(plank(cut=False, extra=[("bore", {"highway": "footway", "tunnel": "yes", "layer": "-1"}, [(50, 0), (50, 100)])]), BOX, quiet)
        self.assertIsNone(self.walk(r))
        self.assertIn("lies on the land", r.status["OSM/deck"]["why"])

    def test_room_over_a_way_under_it_counts_the_decks_own_depth(self):
        """(G15) Landings 2.6 m over the ground past the deck where a path crosses under it, no
        surveyed deck: a walker's 2.2 m but not the deck's 0.8 m as well. Not drawn."""
        lines = [("transport edge", "2", 0, (x0, y, x1, y, 202.6)) for y in (48.5, 51.5) for x0, x1 in ((20, 30), (70, 80))]
        r = solve_window(plank(lines=lines, extra=[("under", {"highway": "path"}, [(50, 0), (50, 100)])], cut=False), BOX, quiet)
        self.assertIsNone(self.walk(r))
        self.assertIn("m over OSM/under", r.status["OSM/deck"]["why"])

    def test_the_survey_landing_reads_only_beside_the_way_on(self):
        """(G16) Past its west end the survey has the path's edges at 201 1.5 m to each side, and
        kerbs at 197 4 m to each side (more of them): only what is beside the way on is where it
        lands, 201."""
        lines = [("transport edge", "2", 0, (27, y, 30, y, 201.0)) for y in (48.5, 51.5)]
        lines += [("transport edge", "1", 0, (26.5, y, 30, y, 197.0)) for y in (45.8, 46.2, 53.8, 54.2)]
        r = solve_window(plank(lines=lines), BOX, quiet)
        e = self.ends(r)
        self.assertEqual(e[0][2], "survey landing")
        self.assertAlmostEqual(e[0][1], 201.0, delta=0.05)

    def test_an_end_on_a_deck_reads_only_that_decks_rim(self):
        """(G17) Its east end is on a surveyed deck (edges on its rim at 204); on that deck, off its
        rim and nearer, an upper level's edges at 208: not the deck it ends on."""
        lines = [("transport edge", "16", 1, (70, 44, 70, 56, 204.0))] + [("transport edge", "16", 1, (x, 47, x, 53, 208.0)) for x in (71.0, 72.0, 73.0)]
        data = plank(lambda x, y: np.where(x < 70, 204.0, 200.0), lines=lines, areas=[("pavement", 1, BOXED(70, 90, 44, 56))], on=((0, 50), (30, 50), (70.3, 50), (90, 50)))
        r = solve_window(data, BOX, quiet)
        e = self.ends(r)
        self.assertEqual(e[-1][2], "end on a deck")
        self.assertAlmostEqual(e[-1][1], 204.0, delta=0.05)

    def test_an_end_on_another_mapped_bridge_has_no_ground_landing(self):
        """(G18) Its east end goes on as a bridleway on a bridge (a deck the map has, no route of
        its own): not the ground; no landing there, so one end and no surveyed deck: not drawn."""
        data = plank()
        next(w for w in data["ways"] if w["id"] == "OSM/path2")["tags"].update({"highway": "bridleway", "bridge": "yes", "layer": "1"})
        r = solve_window(data, BOX, quiet)
        self.assertIsNone(self.walk(r))
        self.assertIn("one end", r.status["OSM/deck"]["why"])

    def test_a_lidar_landing_takes_two_open_readings(self):
        """(G20) Past its east end only the first reading is open ground (a building from 2.5 m
        on): one reading is no landing; one end, nothing on its deck: not drawn."""
        r = solve_window(plank(areas=[("building", 0, BOXED(72.5, 100, 30, 70))]), BOX, quiet)
        self.assertIsNone(self.walk(r))
        self.assertIn("one end", r.status["OSM/deck"]["why"])

    def test_a_footbridge_without_steps_is_fitted_no_steeper_than_a_ramp(self):
        """(G29) Landings 200 and 204.5 over 15 m (0.3, within the ends' allowance), no steps: the
        fit keeps the deck no steeper than RAMP."""
        from terrain3.corridors import RAMP
        lines = [("transport edge", "2", 0, (20, y, 30, y, 200.0)) for y in (48.5, 51.5)] + [("transport edge", "2", 0, (45, y, 55, y, 204.5)) for y in (48.5, 51.5)]
        z = lambda x, y: np.where(np.abs(x - 38) < 2, 194.0, 200.0)
        data = town(z, [("path", {"highway": "footway"}, [(0, 50), (30, 50)]), ("deck", {"highway": "footway", "bridge": "yes", "layer": "1"}, [(30, 50), (45, 50)]),
                        ("path2", {"highway": "footway"}, [(45, 50), (100, 50)]), ("lane", {"highway": "footway"}, [(38, 0), (38, 100)])], (), lines)
        r = solve_window(data, BOX, quiet)
        p = self.walk(r)
        self.assertIsNotNone(p, r.status.get("OSM/deck"))
        s = np.arange(0, p.c.line.length, 0.5)
        self.assertLess(np.abs(np.diff(p.running(s)) / 0.5).max(), RAMP + 0.01)

    def test_a_path_coming_off_its_side_is_not_under_it(self):
        """(G32) A path comes off its side at its middle onto a bank at its level to the north: it
        goes on from the deck, not under it; the footbridge, over a lane in a cutting, is drawn."""
        def z(x, y):
            g = np.where(np.abs(x - 40) < 2, 196.0, 200.0)
            return np.where((y > 52) & (x > 45) & (x < 55), 205.0, g)
        lines = [("transport edge", "2", 0, (x0, y, x1, y, 205.5)) for y in (48.5, 51.5) for x0, x1 in ((20, 30), (70, 80))]
        ways = [("path", {"highway": "footway"}, [(0, 50), (30, 50)]), ("deck", {"highway": "footway", "bridge": "yes", "layer": "1"}, [(30, 50), (70, 50)]),
                ("path2", {"highway": "footway"}, [(70, 50), (100, 50)]), ("side", {"highway": "footway"}, [(50, 50), (50, 100)]), ("lane", {"highway": "footway"}, [(40, 0), (40, 100)])]
        r = solve_window(town(z, ways, (), lines), BOX, quiet)
        self.assertIsNotNone(self.walk(r), r.status.get("OSM/deck"))


class LandAside(unittest.TestCase):
    """The land reads no stretch of a survey line the survey verdict sets aside as a line far
    off its neighbours (GROSSED, SPIKE, BLOCK: a mislevelled line, judged by the survey and the
    map, never by LiDAR). Every other line it reads as before (55_59: two level-0 edges at up to
    280 m over LiDAR at 202, in a strip of land between two steps where LiDAR is read only along
    its middle, outvoted it and lifted the strip 75 m)."""

    def town_with(self, z_odd):
        """A strip 2.6 m wide on a ledge at 202, between steps along two building edges at x =
        25.9 and 28.5 (down to 199 west, up to 206 east), with two edges along it at `z_odd`, and
        five more at 202 across the east step."""
        from terrain3.verdict import judge
        lines = [("transport edge", "1", 0, (35 + 2 * k, 10, 35 + 2 * k, 90, 202.0)) for k in range(5)]
        lines += [("transport edge", "1", 0, (x, 10, x, 90, z_odd)) for x in (26.5, 27.8)]
        lines += [("building edge", None, 0, (x, 0, x, 100, 202.0)) for x in (25.9, 28.5)]
        data = town(lambda x, y: np.where(x < 25.9, 199.0, np.where(x < 28.5, 202.0, 206.0)), [("lane", {"highway": "service"}, [(20, 0), (20, 100)])],
                    [("road", 0, [(15, 0), (25, 0), (25, 100), (15, 100)])], lines)
        v = judge({**data, "lidar": None})
        data["verdict"] = {"product": "test", "lines": v["lines"], "points": [], "missing": []}
        return data, v

    def strip(self, data):
        r = solve_window(data, BOX, quiet)
        p = np.array([[a, b] for a in (26.0, 27.0, 28.0) for b in (30.0, 50.0, 70.0)])
        k = next(k for k, g in enumerate(r.regions) if g.contains(shapely.Point(27.0, 50.0)))
        return r.land.at(k, p)

    def test_lines_far_over_their_neighbours_do_not_lift_the_land(self):
        from terrain3.verdict import GROSSED
        data, v = self.town_with(277.0)
        for k in (5, 6):
            self.assertEqual({c for _, _, c in v["lines"][f"edge/{k}"]["st"]}, {GROSSED})
        z = self.strip(data)
        self.assertLess(np.abs(z - 202.0).max(), 1.0, z)

    def test_lines_in_scope_still_hold_the_land(self):
        from terrain3.verdict import IN
        data, v = self.town_with(202.6)
        for k in (5, 6):
            self.assertEqual({c for _, _, c in v["lines"][f"edge/{k}"]["st"]}, {IN})
        z = self.strip(data)
        self.assertGreater(z.min(), 202.4, z)


def cambered_deck():
    """A tram bridge 140 m long over a valley, two tracks on it surveyed (DI) with a camber 1 m
    up mid-span; one is matched to the mapped bridge, the other lies 5.5 m off its way and is
    not (the stretch on the deck is traced, as Palackého most's DI/1000428539518). The survey's
    level-1 edges along the deck carry one straight grade from abutment to abutment, a vertex
    every 3.5 m, and one more edge has its two ends only."""
    y, x = np.mgrid[0:101, 0:201].astype(float)
    z = np.where((x > 30) & (x < 170), 190.0, 200.0)
    camber = lambda xx: np.where((xx > 30) & (xx < 170), 200.0 + 0.4 * (xx - 30) / 140 + 1.0 * (1 - ((xx - 100) / 70) ** 2), np.where(xx <= 30, 200.0, 200.4))
    xs = np.arange(0, 201, 10.0)
    rails = [{"id": k, "mode": "tram", "name": None, "accuracy": [], "pts": np.column_stack([xs, np.full(len(xs), yy), camber(xs)])} for k, yy in (("DI/tram", 50.0), ("DI/tram2", 55.5))]
    ex = np.arange(30, 170.01, 3.5)
    grade = 200.0 + 0.4 * (ex - 30) / 140
    lines = [{"sort": "1", "id": f"edge/{yy}", "kind": "transport edge", "level": 1, "pts": np.column_stack([ex, np.full(len(ex), yy), grade])} for yy in (36.0, 56.0, 47.0)]
    lines.append({"sort": "1", "id": "edge/chord", "kind": "transport edge", "level": 1, "pts": np.array([[30.0, 54.0, 200.0], [170.0, 54.0, 200.4]])})
    ring = lambda x0, y0, x1, y1: [np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]], float)]
    areas = [{"id": "area/t", "kind": "tram", "level": 1, "rings": ring(30, 47, 170, 56)}, {"id": "area/r", "kind": "road", "level": 1, "rings": ring(30, 36, 170, 47)},
             {"id": "area/b", "kind": "bridge", "level": 1, "rings": ring(30, 36, 170, 56)},
             {"id": "area/w", "kind": "road", "level": 0, "rings": ring(0, 36, 30, 56)}, {"id": "area/e", "kind": "road", "level": 0, "rings": ring(170, 36, 200, 56)}]
    ways = [{"id": "OSM/w", "tags": {"railway": "tram"}, "pts": np.array([[0.0, 50], [30, 50]])},
            {"id": "OSM/bridge", "tags": {"railway": "tram", "bridge": "yes", "layer": "1"}, "pts": np.array([[30.0, 50], [170, 50]])},
            {"id": "OSM/e", "tags": {"railway": "tram"}, "pts": np.array([[170.0, 50], [200, 50]])},
            {"id": "OSM/rw", "tags": {"highway": "secondary"}, "pts": np.array([[0.0, 41], [30, 41]])},
            {"id": "OSM/rb", "tags": {"highway": "secondary", "bridge": "yes", "layer": "1"}, "pts": np.array([[30.0, 41], [170, 41]])},
            {"id": "OSM/re", "tags": {"highway": "secondary"}, "pts": np.array([[170.0, 41], [200, 41]])}]
    return {"rails": rails, "lines": lines, "areas": areas, "ways": ways, "lidar": {"x0": 0, "y0": 0, "z": z, }, "manifest": {}}, camber


class GradedDecks(unittest.TestCase):
    """A deck's survey line graded in between two measured heights (its vertices on one straight
    grade from abutment to abutment) does not outvote a surveyed axis's own heights on the deck,
    and a long chord of a line tells a height only near its vertices there (Palackého most)."""

    def test_the_tracks_on_a_cambered_deck_follow_their_own_heights(self):
        data, camber = cambered_deck()
        r = solve_window(data, [[5, 5, 195, 95]], quiet)
        s = np.array([70.0, 100.0, 130.0])
        for rid in ("DI/tram", "DI/tram2"):
            p = next(p for p in r.profiles if rid in p.c.sources)
            got = p.running(np.abs(s - p.c.line.coords[0][0]))
            self.assertLess(np.abs(got - camber(s)).max(), 0.15, (rid, got))

    def test_a_graded_line_keeps_its_heights_unless_an_axis_on_it_says_otherwise(self):
        from terrain3.build import SAME, ungraded
        ex = np.arange(30, 170.01, 3.5)
        line_ = np.column_stack([ex, np.full(len(ex), 44.0), 200.0 + 0.4 * (ex - 30) / 140])
        axis = lambda dz: np.column_stack([np.arange(40, 161, 10.0), np.full(13, 50.0), 200.0 + 0.4 * (np.arange(40, 161, 10.0) - 30) / 140 + dz])
        self.assertTrue(np.isfinite(ungraded(line_)[:, 2]).all())
        self.assertTrue(np.isfinite(ungraded(line_, axis(0.05))[:, 2]).all())  # (the axis agrees)
        self.assertTrue(np.isfinite(ungraded(line_, axis(SAME + 0.5))[:, 2]).all())  # (on another level)
        far = axis(0.6)
        far[:, 1] = 60.0
        self.assertTrue(np.isfinite(ungraded(line_, far)[:, 2]).all())  # (too far from the line)
        cut = ungraded(line_, axis(0.6))
        self.assertTrue(np.isfinite(cut[[0, -1], 2]).all())
        self.assertFalse(np.isfinite(cut[1:-1, 2]).any())
        # (A line that bends is not graded in: every height kept.)
        bent = line_.copy()
        bent[len(bent) // 2, 2] += 0.3
        self.assertGreater(np.isfinite(ungraded(bent, axis(0.6))[:, 2]).sum(), len(bent) // 2)


if __name__ == "__main__":
    unittest.main()
