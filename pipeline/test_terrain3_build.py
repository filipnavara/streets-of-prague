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

from terrain3.build import restrict, solve_window
from terrain3.corridors import Unresolved, Lidar, misread
from terrain3.expect import judge
from terrain3.fit import Infeasible
from terrain3.oracle import Mesh
from terrain3.payload import steps, write
from terrain3.sources import OUT, SITES, load

ALLOWED = {"numpy", "scipy", "shapely", "pyproj", "shutil", "sqlite3", "argparse", "base64", "collections", "concurrent", "dataclasses", "functools", "gzip", "hashlib", "heapq", "io", "json", "math", "os", "pathlib", "pickle", "re", "struct", "subprocess", "sys", "time", "zipfile", "itertools", "tempfile", "xml", "fiona", "pyogrio", "PIL"}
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
        r, faults = self.faults(self.yard(-4.0))
        self.assertEqual(faults, set())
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

    def test_neither_one_level_nor_two_is_refused(self):
        with self.assertRaises((Unresolved, Infeasible)):
            solve_window(crossing(upper=202.0), BOX, quiet)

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

    def test_a_street_the_survey_calls_upper_but_lidar_lies_on_is_ground(self):
        from terrain3.corridors import grounded
        edges = [("transport edge", "1", 1, (0, y, 100, y, 206)) for y in (46, 54)]
        for ground, level in ((206.0, 0), (200.0, 1)):
            data = town(lambda x, y: np.full_like(x, ground), [], [("road", 1, BOXED(0, 100))], edges)
            out, _ = grounded(data, Lidar(data["lidar"]))
            self.assertEqual({a["level"] for a in out["areas"] if a}, {level}, ground)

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
                    [("terrain edge", "1", 0, (0, edge(0), 100, edge(100), high))]), edge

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
                                [("terrain edge", "1", 0, (60.4, 0, 60.4, 100, 206)), ("terrain edge", "1", 0, (20, 0, 20, 100, 206)),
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
    return {"problems": [str(p) for p in result["problems"]], "own": own, "routes": len(result["routes"]), "tri": t, "level": level, "owner": owner}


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
                # (Paths over the land go up with it, and so leave the survey they are judged by.)
                bad = [p for p in bad if not p.startswith("evidence: OSM/")]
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


if __name__ == "__main__":
    unittest.main()
