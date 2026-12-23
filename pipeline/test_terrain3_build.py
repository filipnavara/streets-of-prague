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
        with self.assertRaisesRegex(Unresolved, "OSM/spur"):
            solve_window(data, BOX, quiet)
        # (A refusal is per route: out of the box it is told, and its window solved.)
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

    def test_a_route_that_falls_back_on_one_piece_counts_toward_the_most(self):
        from terrain3 import build
        data = yard()
        data["ways"] += [{"id": f"OSM/moved{k}", "tags": {"railway": "rail"}, "pts": np.array([[0.0, y], [100, y]])} for k, y in enumerate((40, 52))]
        r = solve_window(copy.deepcopy(data), BOX, quiet)
        n = sum(v["status"] == "fallback" and v["inside"] > 0 for v in r.status.values())
        self.assertEqual(n, 2)
        old = build.MOST
        try:
            build.MOST = 1
            with self.assertRaises(Unresolved):
                solve_window(copy.deepcopy(data), BOX, quiet)
        finally:
            build.MOST = old

    def test_more_fallbacks_than_a_window_takes_refuse_it(self):
        data = yard()
        data["ways"] += [{"id": f"OSM/moved{k}", "tags": {"railway": "rail"}, "pts": np.array([[0.0, y], [100, y]])} for k, y in enumerate((40, 52, 64, 76))]
        with self.assertRaises(Unresolved):
            solve_window(data, BOX, quiet)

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
        with self.assertRaises(Unresolved):
            solve_window(self.tram_bore(np.nan), BOX, quiet)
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
        with self.assertRaises(Unresolved):
            solve_window(data, BOX, quiet)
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
                with self.assertRaisesRegex(Unresolved, "DI/tram/0"):  # (running track: never left undrawn)
                    solve_window(data, BOX, quiet)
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
        import terrain3.build as B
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
        with self.assertRaisesRegex(Unresolved, "DI/b"):
            solve_window(copy.deepcopy(data), BOX, quiet)
        data["rails"][0]["pts"] = data["rails"][0]["pts"] - [0, 36, 0]  # (out of the box: told, its window solved)
        r = solve_window(data, BOX, quiet)
        self.assertEqual(r.status["DI/b"]["status"], "blind")

    def test_a_bore_end_takes_no_height_from_a_line_over_it(self):
        """A running track in a tunnel that ends 3 m from an open surface line it doesn't
        leave: not pinned to it (refused here, nothing else tells), while one that leaves the
        line at grade is (test_running_track_in_a_tunnel_..._as_a_fallback)."""
        data = yard()
        data["ways"].append({"id": "OSM/bore", "tags": {"railway": "rail", "tunnel": "yes", "layer": "-1"}, "pts": np.array([[50.0, 33], [50, 95]])})
        with self.assertRaisesRegex(Unresolved, "OSM/bore"):
            solve_window(data, BOX, quiet)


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
    C.classify(found, data, lidar, areas)
    over = shapely.union_all([areas.union("deck", 1), areas.union("rail", 1)]).buffer(1.5)
    C.hidden(found, lidar, over)
    match = C.matched(data)
    cover = C.Cover(data, areas, match, lidar)
    trace(found, data, lidar, over, areas.union("deck", 1), areas.union("road", 0), cover)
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
        building whose roof rises as an embankment would. The ramp is not the roof."""
        ground = lambda x, y: np.where(x < 80, np.where((x > 21) & (x < 40), 200 + 0.15 * (x - 20), 200.0), 206.0)
        data = ramp()
        y, x = np.mgrid[0:101, 0:101].astype(float)
        data["lidar"]["z"] = ground(x, y)
        bare = solve_window(copy.deepcopy(data), BOX, quiet)
        data["areas"].append(house(21, 40, 44, 56, 9))
        r = solve_window(data, BOX, quiet)
        import shapely
        at = lambda r: next(p.running(p.c.locate(np.array([[35.0, 50]]))[0])[0] for p in r.profiles if p.c.line.distance(shapely.Point(35, 50)) < 0.1)
        self.assertLess(abs(float(at(bare)) - 202.25), 0.3)  # (in the open, an embankment)
        self.assertGreater(abs(float(at(r)) - 202.25), 0.3)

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
        made, axes = tracks([P(0.3), P(1.0)], shapely.box(-10, -10, 10, 10))
        self.assertEqual((made, axes), ([], []))
        made, axes = tracks([P(8.0)], shapely.box(-10, -10, 10, 10))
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
