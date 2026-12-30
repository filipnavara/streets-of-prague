"""Room for what drives there, by the ground's plan: a track's surface as wide as its vehicle, a
level crossing's lane, one floor in a tunnel (terrain3/plan.py).

Run: python -m unittest test_terrain3_clearance"""
import types
import unittest
from unittest import mock

import numpy as np
import shapely

from terrain3 import corridors, fill, plan
from terrain3.build import solve_window
from terrain3.corridors import Corridor
from terrain3.evidence import Work, evidence
from terrain3.oracle import Mesh
from test_terrain3_build import BOX, judged, line, quiet

ring = lambda x0, y0, x1, y1: [np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]], float)]
edge = lambda level, *p: {"sort": "1", "id": f"edge/{p}", "kind": "transport edge", "level": level, "pts": line(*p, step=2.0)}
way = lambda id_, tags, *p: {"id": id_, "tags": tags, "pts": np.array(p, float)}


def scene(z, **k):
    return {"rails": [], "lines": [], "areas": [], "ways": [], "manifest": {}, "lidar": {"x0": 0, "y0": 0, "z": z}, **k}


def grid():
    y, x = np.mgrid[0:101, 0:101].astype(float)
    return x, y


def viaduct(edge_at=50.3, level=1, kinds=("rail", "bridge"), beside=200.0, bridge="yes", *more):
    """A track along y = 50 on a deck 9 m up, whose surveyed outline ends `edge_at`: the survey has it
    at `level`, as `kinds`. On the ground's level its first 65 m are an embankment, and past them the
    map has a bridge and the ground beside it is `beside`."""
    x, y = grid()
    areas = [{"kind": k, "level": level, "rings": ring(0, 44, 100, edge_at)} for k in kinds]
    z = np.where((level == 0) & (x < 65), 209.0, beside)
    return scene(z, areas=areas, rails=[{"id": "DI/up", "mode": "rail", "pts": line(0, 50, 100, 50, 209)}],
                 ways=[way("OSM/up", {"railway": "rail", "bridge": bridge, "layer": "1"}, (0 if level else 65, 50), (100, 50)), *more,
                       *([] if level else [way("OSM/on", {"railway": "rail"}, (0, 50), (65, 50))])])


def twin(level, far=53.2, ground=True):
    """Two tracks along y = 50 and y = 55.5 on decks of their own, 9 m up from x = 65, over a surveyed
    kerb. Their outlines are 2.9 m apart, too far for a joint; with room for the wheels at y = 50 it is
    1.2 m. At `level` 1 both come down onto one approach at x = 60 (without `ground` they never do: they
    meet on the deck); at 0 the survey has it all as ground."""
    d = viaduct(50.3, level, ("rail",))
    d["areas"].append({"kind": "rail", "level": level, "rings": ring(0, far, 100, 58)})
    d["rails"].append({"id": "DI/two", "mode": "rail", "pts": line(0, 55.5, 100, 55.5, 209)})
    d["ways"].append(way("OSM/two", {"railway": "rail", "bridge": "yes", "layer": "1"}, (65, 55.5), (100, 55.5)))
    d["lines"].append(edge(0, 66, 52.4, 100, 52.4, 200.0))
    if not ground:
        d["rails"][1]["pts"] = np.array([[0, 50, 209], [4, 50.5, 209], [10, 55.5, 209], [100, 55.5, 209]], float)
        d["areas"].append({"kind": "rail", "level": 1, "rings": ring(0, 44, 12, 58)})
    elif level:
        d["areas"][0]["rings"], d["areas"][1]["rings"] = ring(60, 44, 100, 50.3), ring(60, far, 100, 58)
        d["areas"].append({"kind": "rail", "level": 0, "rings": ring(0, 44, 60, 58)})
        d["lidar"]["z"][:, :60] = 209.0
    return d


def platform_end(half=3.0, gap=0.4):
    """Two tracks along y = 44.5 and y = 55.5 on railway land, a platform between them from x = 50 on,
    and a street along y = 50 that comes to its end: both `half` to each side of y = 50. The survey's
    paving stops `gap` short of the platform."""
    x, y = grid()
    z = np.where(np.abs(y - 50) < half, np.where(x < 50, 200.0, 200.3), 199.8)
    return scene(z, lines=[edge(0, 0, k, 50 - gap, k, 200.0) for k in (50 - half, 50 + half)],
                 areas=[{"kind": "rail", "level": 0, "rings": ring(0, 36, 100, 64)}, {"kind": "road", "level": 0, "rings": ring(0, 50 - half, 50 - gap, 50 + half)}],
                 rails=[{"id": f"DI/{k}", "mode": "rail", "pts": line(0, k, 100, k, 200.0)} for k in (44.5, 55.5)],
                 ways=[way("OSM/street", {"highway": "service"}, (0, 50), (50.5, 50)), *(way(f"OSM/rail{k}", {"railway": "rail"}, (0, k), (100, k)) for k in (44.5, 55.5)),
                       way("OSM/platform", {"railway": "platform", "area": "yes"}, *ring(50, 50 - half, 95, 50 + half)[0].tolist())])


def planned(data):
    w = Work(data, BOX)
    evidence(w), plan.plan(w)
    return w


def standing(r, x, y):
    """The floors at a place, from the lowest: [(height, whether something is under it)]."""
    h = sorted(Mesh(r.mesh.t, r.mesh.owner).heights(x + 0.0013, y + 0.0017))
    return [(round(float(z), 1), str(r.mesh.kind[q])) for z, q in h]


def level_crossing(street=200.12):
    """A street along y = 50 over two tracks along x = 46 and x = 54, on their level."""
    x, y = grid()
    lines = [edge(0, 0, 46, 100, 46, street), edge(0, 0, 54, 100, 54, street)]
    areas = [{"kind": "rail", "level": 0, "rings": ring(40, 0, 60, 100)}, {"kind": "road", "level": 0, "rings": ring(0, 46, 100, 54)}]
    rails = [{"id": f"DI/{n}", "mode": "rail", "pts": line(n, 0, n, 100, 200.0)} for n in (46, 54)]
    return scene(np.where(np.abs(y - 50) < 4, street, 199.8), lines=lines, areas=areas, rails=rails, ways=[way("OSM/street", {"highway": "residential"}, (0, 50), (100, 50)),
                 *(way(f"OSM/rail{n}", {"railway": "rail"}, (n, 0), (n, 100)) for n in (46, 54))])


def tunnel(fall=0.06, turned=False):
    """A street along y = 50 that goes down into a tunnel at x = 45 and out of the picture. The
    survey's paving runs on 20 m past the portal; its heights end there. `turned`: the same from east
    to west, so that the tunnel is the first part of the street and the open one the second."""
    x, _ = grid()
    z = 200 - fall * x
    lines = [edge(0, 0, 45, 45, 45, 200, 200 - 45 * fall), edge(0, 0, 55, 45, 55, 200, 200 - 45 * fall)]
    data = scene(np.where(x > 45, 206.0, z), lines=lines, areas=[{"kind": "road", "level": 0, "rings": ring(0, 45, 65, 55)}],
                 ways=[way("OSM/open", {"highway": "secondary"}, (0, 50), (45, 50)), way("OSM/bore", {"highway": "secondary", "tunnel": "yes", "layer": "-1"}, (45, 50), (100, 50))])
    if turned:
        data["lidar"]["z"] = data["lidar"]["z"][:, ::-1]
        for p in [*(l["pts"] for l in lines), *(q for a in data["areas"] for q in a["rings"]), *(v["pts"] for v in data["ways"])]:
            p[:, 0] = 100 - p[:, 0]
        for v in data["ways"]:
            v["pts"] = v["pts"][::-1]
        data["ways"].reverse()
    return data


class Scenes(unittest.TestCase):
    def faults(self, data, kinds=("clearance", "support")):
        r = solve_window(data, BOX, quiet)
        return [str(p) for p in judged(data, r, BOX)["problems"] if p.check in kinds]

    def test_a_track_has_its_deck_under_both_wheels(self):
        self.assertEqual(self.faults(viaduct()), [])

    def test_and_what_it_has_past_its_outline_is_a_deck_never_fill(self):
        # The survey has the viaduct over the ground but as nothing with a structure (so it is solid,
        # E1), or on the ground's level: beside its outline the pavement stays open either way.
        path = way("OSM/path", {"highway": "footway", "covered": "yes"}, (0, 51.2), (100, 51.2))
        for level in (1, 0):
            for more in ((), (path,)):
                r = solve_window(viaduct(50.3, level, ("rail",), 200.0, "yes", *more), BOX, quiet)
                for x in (75, 85):
                    got = standing(r, x, 51.2)
                    self.assertEqual([k for _, k in got], ["earth", "soffit", "ballast"], (level, len(more), x))
                    self.assertLess(np.abs(np.array([z for z, _ in got]) - (200, 207.9, 208.8)).max(), 0.15)
                    self.assertEqual(standing(r, x, 53.0), [(200.0, "earth")], (level, len(more), x))

    def test_the_joint_they_make_is_a_deck_never_fill(self):
        for level in (0, 1):
            r = solve_window(twin(level), BOX, quiet)
            for x in (75, 85):
                for y in (51.2, 52.6):
                    got = standing(r, x, y)
                    self.assertEqual([k for _, k in got], ["earth", "soffit", "ballast"], (level, x, y))
                    self.assertLess(np.abs(np.array([z for z, _ in got]) - (200, 207.9, 208.8)).max(), 0.15)

    def test_and_so_where_the_deck_has_no_ground_of_its_own(self):
        # (A deck from edge to edge of the window: whether it comes down in another window is no reason.)
        both = lambda k: shapely.union_all([p for n in k for _, p in planned(twin(1, ground=False)).owned[n]])
        self.assertTrue(both(["decks"]).contains(shapely.box(10, 50.4, 90, 53.1)))
        self.assertEqual(both(["ground"]).intersection(shapely.box(10, 50.4, 90, 53.1)).area, 0)

    def test_there_only_a_slot_along_a_strip_is_closed(self):
        deck = shapely.union_all([shapely.box(0, 0, 40, 4), shapely.box(0, 5, 40, 9), shapely.box(0, 10, 40, 14)])
        strip, none = shapely.box(0, 3, 40, 4), shapely.Polygon()
        self.assertEqual([[round(v, 2) for v in p.bounds] for p in plan.joints(none, deck, strip)], [[0, 4, 40, 5]])
        self.assertEqual(plan.joints(none, deck), [])

    def test_a_deck_of_the_surveys_needs_no_bridge_on_the_map(self):
        w = planned(viaduct(50.3, 1, ("rail",), 200.0, "no"))
        self.assertTrue(any(p.contains(shapely.box(70, 50.4, 90, 51.4)) for p in w.wider.values()))

    def test_a_joint_the_outlines_make_is_as_it_was(self):
        # (1 m between a deck and its approach, by the survey alone: no strip makes it.)
        d = viaduct(56, 0, ("rail",))
        d["areas"] = [{"kind": "rail", "level": 0, "rings": ring(0, 44, 64, 56)}, {"kind": "rail", "level": 1, "rings": ring(65, 44, 100, 56)}]
        w = planned(d)
        self.assertEqual(w.wider, {})
        self.assertTrue(shapely.union_all([p for n in ("ground", "decks") for _, p in w.owned[n]]).contains(shapely.box(64.1, 46, 64.9, 54)))

    def test_a_pavement_or_a_building_beside_it_stays_as_it_is(self):
        for kind in ("pavement", "building"):
            d = viaduct(50.3, 0, ("rail",), 208.9, "no")
            d["areas"].append({"kind": kind, "level": 0, "rings": ring(0, 51, 100, 60)})
            own = shapely.union_all([p for _, p in planned(d).owned["ground"]])
            self.assertTrue(own.contains(shapely.box(10, 50, 90, 50.95)), kind)
            self.assertLess(own.intersection(shapely.box(10, 51.05, 90, 60)).area, 0.01, kind)

    def test_a_tunnels_roof_stays_at_its_portal(self):
        # The tunnel's band runs on some metres past its mouth, till it is out in the open.
        d = viaduct(50.3, 0, ("rail",), 208.9)
        d["areas"][0]["rings"] = ring(45, 44, 100, 50.3)
        d["lidar"]["z"] = np.where(grid()[0] < 49, 218.0, 208.9)
        d["ways"] = [way("OSM/bore", {"railway": "rail", "tunnel": "yes", "layer": "-1"}, (0, 50), (45, 50)), way("OSM/up", {"railway": "rail", "layer": "0"}, (45, 50), (100, 50))]
        r = solve_window(d, BOX, quiet)
        for x in (30, 46, 47):
            self.assertEqual([k for _, k in standing(r, x, 51.2)], ["ballast", "soffit", "earth"], x)
        self.assertEqual(standing(r, 60, 51.2)[-1][1], "ballast")

    def test_a_tram_on_the_ground_has_what_the_street_has(self):
        for bridge, wide in (("no", False), ("yes", True)):
            d = viaduct(50.3, 0, ("road",), 208.9, bridge)
            d["rails"][0]["mode"] = "tram"
            for v in d["ways"]:
                v["tags"]["railway"] = "tram"
            w = planned(d)
            self.assertEqual([g for g, p in w.wider.items() if p.area > 1] != [], wide, bridge)
            self.assertEqual(shapely.union_all([p for n in ("ground", "decks") for _, p in w.owned[n]]).contains(shapely.box(70, 50, 90, 51.4)), wide, bridge)

    def test_a_track_on_the_ground_has_ground_under_both_wheels(self):
        r = solve_window(viaduct(50.3, 0, ("rail",), 208.9, "no"), BOX, quiet)
        self.assertEqual(standing(r, 80, 51.2), [(208.8, "ballast")])

    def test_the_ground_beside_it_is_read_as_before(self):
        # The land falls towards the viaduct, down to where the wheels' strip ends.
        data = viaduct(50.3, 0, ("rail",), 200 + 0.5 * np.clip(grid()[1] - 52, 0, 4))
        r = solve_window(data, BOX, quiet)
        self.assertLess(standing(r, 80, 52.2)[-1][0], 200.35)

    def test_it_is_there_over_a_street_below_too(self):
        data = viaduct(50.3, 1, ("rail",))
        data["areas"].append({"kind": "road", "level": 0, "rings": ring(0, 48, 100, 56)})
        data["ways"].append(way("OSM/street", {"highway": "residential"}, (0, 53), (100, 53)))
        r = solve_window(data, BOX, quiet)
        self.assertEqual([k for _, k in standing(r, 70, 51.2)], ["asphalt", "soffit", "ballast"])

    def test_a_way_under_nothing_else_is_not_told_as_solid(self):
        # (Nothing gives the path's height; under the strip nothing is solid, so there is nothing to tell.)
        path = way("OSM/path", {"highway": "footway", "covered": "yes"}, (75, 51.4), (85, 51.4))
        r = solve_window(viaduct(50.3, 0, ("rail",), 200.0, "yes", path), BOX, quiet)
        self.assertEqual(r.unheighted, [])

    def test_no_lidar_is_read_under_it(self):
        got = []
        for under in (200.0, 205.0, 196.0):
            data = viaduct(50.3, 0, ("rail",))
            data["lidar"]["z"][51, 70:] = under
            r = solve_window(data, BOX, quiet)
            got.append([standing(r, 80, y) for y in (51.0, 51.4, 53.0, 54.0)])
        self.assertEqual(got[1], got[0])
        self.assertEqual(got[2], got[0])

    def test_nor_where_only_the_deck_it_is_on_says_that_it_is_covered(self):
        # (No bridge on the map, and the strip's edge is further out than what is hidden beside any
        # outline. The heights differ by less than a wall's smear, which is not read anywhere.)
        got = []
        for under in (200.0, 200.5, 199.5):
            data = viaduct(50.25, 1, ("rail",), 200.0, "no")
            data["rails"][0]["pts"][:, 1] = data["ways"][0]["pts"][:, 1] = 50.2
            data["lidar"]["z"][52, 70:] = under
            r = solve_window(data, BOX, quiet)
            m = Mesh(r.mesh.t, r.mesh.kind)
            got.append([float(m.heights(80.0013, y)[-1][0]) for y in (51.6, 51.9, 52.1, 52.4)])
        np.testing.assert_allclose(got[1:], [got[0]] * 2, atol=0.001)

    def test_a_street_has_no_kerb_in_its_lane_at_a_level_crossing(self):
        self.assertEqual(self.faults(level_crossing()), [])

    def test_the_lane_is_the_streets_all_the_way_across(self):
        r = solve_window(level_crossing(), BOX, quiet)
        t = np.array(r.mesh.t)
        floor = np.isin(r.mesh.kind, ("asphalt", "earth", "ballast"))
        flat = shapely.polygons(t[:, :, :2])
        for x in (44.2, 46.1, 48.2, 50.1, 54.1, 56.2):
            for y in (48.2, 50.2, 51.9):
                self.assertEqual({r.mesh.owner[i] for i in np.flatnonzero(shapely.intersects(flat, shapely.Point(x, y)) & floor)}, {"road/street"}, (x, y))

    def test_and_only_there(self):
        # (Past the rails the street turns and runs along them, 4 m beside: there each has what is nearer.)
        data = level_crossing()
        data["areas"] += [{"kind": "rail", "level": 0, "rings": ring(60, 0, 64, 100)}, {"kind": "road", "level": 0, "rings": ring(55, 54, 62, 100)}]
        data["ways"][0] = way("OSM/street", {"highway": "residential"}, (0, 50), (58, 50), (58, 100))
        w = planned(data)
        track = {g for g, i in zip(w.group, w.found) if i.mode == "rail"}
        for y, whose in ((52, False), (90, True)):
            self.assertEqual({g in track for g, p in w.owned["ground"] if p.contains(shapely.Point(55.7, y))}, {whose}, y)

    def test_and_is_as_high_as_the_rails(self):
        r = solve_window(level_crossing(), BOX, quiet)
        z = {p.c.sources[0]: float(p.running(p.c.locate(np.array([[46.0, 50.0]]))[0])[0]) for p in r.profiles if p.c.line.distance(shapely.Point(46, 50)) < 0.1}
        self.assertEqual(len(z), 2)
        self.assertLess(abs(z["OSM/street"] - z["DI/46"]), 0.04)

    def test_a_street_has_no_slot_where_a_platform_begins(self):
        r = solve_window(platform_end(), BOX, quiet)
        self.assertEqual([p.name for p in r.platforms], ["platform/platform"])
        t = np.array(r.mesh.t)
        flat, floor = shapely.polygons(t[:, :, :2]), np.isin(r.mesh.kind, ("asphalt", "earth", "ballast", "paving"))
        for y in (48.3, 50.1, 51.7):
            self.assertEqual({r.mesh.owner[i].split("/")[0] for i in np.flatnonzero(shapely.intersects(flat, shapely.Point(49.8, y)) & floor)}, {"road"}, y)

    def test_one_floor_in_a_tunnel_the_paving_runs_on_into(self):
        for turned in (False, True):
            r = solve_window(tunnel(turned=turned), BOX, quiet)
            t = np.array(r.mesh.t)
            flat, floor = shapely.polygons(t[:, :, :2]), np.isin(r.mesh.kind, ("asphalt", "earth")) & (t[:, :, 2].mean(1) < 203)
            bore, = {p.c.id.split("@")[1] for p in r.profiles if (p.c.support == "covered").mean() > 0.5}
            self.assertEqual(bore, "0" if turned else "1")
            for x in (47.3, 50.3, 54.3, 58.3):
                for y in (50.7, 52.2):
                    whose = [r.mesh.owner[i].split("@")[1] for i in np.flatnonzero(shapely.intersects(flat, shapely.Point(100 - x if turned else x, y)) & floor)]
                    self.assertEqual(set(whose), {bore}, (turned, x, y))

    def test_not_of_the_street_that_goes_on_over_the_tunnel(self):
        # (It leaves the open part at x = 0, climbs beside it along y = 59.5 and is 6 m up from x = 45 on.)
        for up in (False, True):
            data = tunnel()
            data["areas"][0]["rings"] = ring(0, 45, 49, 55)
            if up:
                x, y = grid()
                data["ways"].append(way("OSM/up", {"highway": "secondary"}, (0, 50), (4, 59.5), (100, 59.5)))
                data["areas"].append({"kind": "road", "level": 0, "rings": ring(0, 55, 100, 63)})
                data["lidar"]["z"] = np.where((y > 55) & (x < 45), 200 + 6 * x / 45, data["lidar"]["z"])
            w = planned(data)
            bore = {g for g, c in zip(w.group, w.found) if c.id.endswith("@1")}
            self.assertEqual({g in bore for g, p in w.owned["ground"] if p.contains(shapely.Point(47, 51))}, {not up})

    def test_the_land_round_the_paving_is_as_it_was(self):
        # (Nothing the tunnel takes of the paving moves where the paving's rim is read for the land.)
        rims = []
        for f in (plan.shared_floor, lambda *a: NONE):
            with mock.patch.object(plan, "shared_floor", f), mock.patch.object(fill, "Land", side_effect=fill.Land) as made:
                solve_window(tunnel(), BOX, quiet)
            rims.append(made.call_args.args[4])
        (p, h), (q, g) = rims
        np.testing.assert_array_equal(p, q)
        out = p[:, 0] < 44
        self.assertGreater(out.sum(), 20)
        np.testing.assert_allclose(h[out], g[out], atol=1e-6)
        self.assertGreater(np.abs(h - g).max(), 0.02)  # (and in the tunnel the rim is the tunnel's)

    def test_no_lidar_under_a_cover_tells_of_a_level_crossing(self):
        # A hall over a street 1.4 m over the rails by the survey: LiDAR has the hall's roof at one
        # height for both, and makes no crossing of it; nor does its roof undo a real one.
        for street, crosses in ((201.4, 0), (200.12, 2)):
            for roof in (200.0, 207.0, 193.0):
                data = level_crossing(street)
                data["areas"].append({"kind": "building", "level": 0, "rings": ring(36, 36, 64, 64)})
                x, y = grid()
                data["lidar"]["z"] = np.where((abs(x - 50) <= 14) & (abs(y - 50) <= 14), roof, data["lidar"]["z"])
                w = Work(data, BOX)
                evidence(w), plan.plan(w), plan.transport(w)
                self.assertEqual(sum(row.source == "level crossing" for row in w.r.rows), crosses, (street, roof))

    def test_nor_whose_the_lane_is(self):
        # (`corridors.settle` leaves no height of LiDAR's under a roof before the plan. Neither the lane
        # nor the tie hangs on that: with it switched off, what they go by is blank under the hall.)
        for roof in (200.0, 207.0):
            data = level_crossing()
            data["lines"] = []
            data["areas"].append({"kind": "building", "level": 0, "rings": ring(36, 36, 64, 64)})
            x, y = grid()
            data["lidar"]["z"] = np.where((abs(x - 50) <= 14) & (abs(y - 50) <= 14), roof, data["lidar"]["z"])
            w = Work(data, BOX)
            with mock.patch.object(corridors, "settle"), mock.patch.object(plan, "level_crossings", side_effect=plan.level_crossings) as asked:
                evidence(w), plan.plan(w), plan.transport(w)
            self.assertEqual(asked.call_count, 2)
            for call in asked.call_args_list:
                (c, z), = [(c, z) for c, z in zip(*call.args[:2]) if c.id == "OSM/street"]
                self.assertTrue(np.isnan(z[(c.s > 37) & (c.s < 63)]).all(), roof)
                self.assertTrue(np.isfinite(z[(c.s < 35) | (c.s > 65)]).all(), roof)
                self.assertEqual(plan.level_crossings(*call.args, **call.kwargs), [])

def corridor(pts, mode="road", z=200.0, id_="OSM/a", support="ground", fall=0.0):
    c = Corridor(id_, mode, shapely.LineString(pts), [id_])
    c.rough, c.support = np.full(len(c.s), z) + fall * c.s, np.full(len(c.s), support, object)
    return c


class Tracks(unittest.TestCase):
    def test_as_wide_as_the_vehicle_and_no_wider(self):
        c = corridor([(0, 0), (40, 0)], "rail")
        more = plan.beside_axis(c, c.line, shapely.box(0, -3, 40, 0.3))
        self.assertAlmostEqual(more.area, 40 * (c.need["half"] + plan.MARGIN - 0.3), places=3)
        self.assertAlmostEqual(more.bounds[3], c.need["half"] + plan.MARGIN)
        self.assertTrue(plan.beside_axis(c, c.line, shapely.box(0, -3, 40, 3)).is_empty)

    def test_a_bridge_is_the_maps_and_the_tracks_own(self):
        c = corridor([(0, 0), (40, 0)], "rail", id_="DI/1")
        ways = [way("OSM/own", {"railway": "rail", "bridge": "viaduct"}, (10, 1), (20, 1)), way("OSM/no", {"railway": "rail", "bridge": "no"}, (20, 1), (30, 1)),
                way("OSM/other", {"highway": "service", "bridge": "yes"}, (30, 0), (40, 0))]
        got = plan.bridges_of(c, ways, {"axes": {"DI/1": {"OSM/own": 10.0, "OSM/no": 10.0}}})
        self.assertEqual((got.bounds[0], got.bounds[2]), (10, 20))
        self.assertTrue(got.contains(shapely.box(10.1, -c.need["half"], 19.9, c.need["half"])))
        self.assertTrue(plan.bridges_of(c, ways).is_empty)

    def test_not_over_a_neighbour_on_its_level(self):
        # A street's outline begins where the track's ends: the street keeps it.
        data = viaduct(50.3, 0, ("rail",), 209.0, "no")
        data["areas"].append({"kind": "road", "level": 0, "rings": ring(0, 50.3, 100, 60)})
        data["ways"].append(way("OSM/street", {"highway": "residential"}, (0, 55), (100, 55)))
        r = solve_window(data, BOX, quiet)
        m = Mesh(r.mesh.t, r.mesh.owner)
        self.assertEqual({r.mesh.owner[q] for x in (30, 50, 70) for _, q in m.heights(x + 0.0013, 51.2)}, {"road/street"})

    def test_not_where_no_surface_is_its_own(self):
        c = corridor([(0, 0), (40, 0)], "rail")
        self.assertTrue(plan.beside_axis(c, c.line, shapely.box(0, 1, 40, 3)).is_empty)


class Crossings(unittest.TestCase):
    def crossings(self, across=((10, -20), (10, 20)), within=plan.ALIKE, **k):
        found = [corridor(across, id_="OSM/street"), corridor([(-20, 0), (40, 0)], **{"mode": "rail", "id_": "DI/rail", **k})]
        return plan.level_crossings(found, [c.rough for c in found], within=within)

    def test_a_street_across_a_track(self):
        self.assertEqual([(i, round(s), j, round(q)) for i, s, j, q in self.crossings()], [(0, 20, 1, 30)])

    def test_only_on_one_level_on_the_ground_and_across(self):
        self.assertEqual(self.crossings(z=201.0), [])
        self.assertEqual(self.crossings(z=np.nan), [])
        self.assertEqual(self.crossings(support="deck"), [])
        self.assertEqual(self.crossings(mode="tram"), [])
        self.assertEqual(self.crossings(across=((-10, -2), (30, 2))), [])

    def test_tied_only_where_they_all_but_agree(self):
        self.assertEqual([len(self.crossings(z=200 + d, within=plan.TIED)) for d in (0.1, 0.2)], [1, 0])
        self.assertEqual(len(self.crossings(z=200.2)), 1)

    def test_not_a_street_that_ends_on_the_track(self):
        self.assertEqual(self.crossings(across=((10, -20), (10, 1))), [])
        self.assertEqual(self.crossings(across=((10, -1), (10, 20))), [])
        self.assertEqual(len(self.crossings(across=((10, -20), (10, 3)))), 1)


NONE = shapely.Polygon()


class Platforms(unittest.TestCase):
    """The slot between a street's ground and a platform it comes to (`plan.onto_platform`)."""

    def slot(self, gap=0.4, up=0.1, line=((0, 0), (20.5, 0)), tracks=NONE):
        at = lambda z: lambda p: np.full(len(p), float(z))
        s = types.SimpleNamespace(at=at(200 + up), members=[types.SimpleNamespace(c=corridor(line))])
        return sum(q.area for q in plan.onto_platform(s, shapely.box(0, -3, 20 - gap, 3), types.SimpleNamespace(shape=shapely.box(20, -3, 60, 3), at=at(200)), tracks))

    def test_it_is_the_streets(self):
        self.assertAlmostEqual(self.slot(), 2.4, 1)
        self.assertAlmostEqual(self.slot(tracks=shapely.box(0, 2, 60, 9)), 2.0, 1)  # (but for what is in a train's way)

    def test_not_a_wide_one_nor_where_one_is_higher_nor_off_the_streets_line(self):
        self.assertEqual(self.slot(gap=1.7), 0)
        self.assertEqual(self.slot(up=0.4), 0)
        self.assertEqual(self.slot(line=((0, 5), (20.5, 5))), 0)


class Tunnels(unittest.TestCase):
    ground, bore = shapely.box(0, 0, 60, 8), shapely.box(40, 1, 60, 5)
    at = staticmethod(lambda z: lambda p: np.full(len(p), float(z)))

    def test_the_open_ground_in_its_own_bore_is_the_bores(self):
        got = plan.shared_floor(self.ground, self.bore, NONE, self.at(200), self.at(200.3))
        self.assertAlmostEqual(got.symmetric_difference(self.bore).area, 0)

    def test_not_in_the_lanes_of_the_open_part(self):
        got = plan.shared_floor(self.ground, self.bore, shapely.box(0, 0, 45, 8), self.at(200), self.at(200.3))
        self.assertAlmostEqual(got.bounds[0], 45)

    def test_not_what_lies_over_it(self):
        self.assertTrue(plan.shared_floor(self.ground, self.bore, NONE, self.at(205), self.at(200)).is_empty)

    def test_not_the_street_over_the_tunnel_up_to_its_portal(self):
        # (East of x = 50 the ground is seen a storey up, where another street of the open part is.)
        half = [shapely.box(0, 0, 50, 8), shapely.box(50, 0, 60, 8)]
        for up, want in ((206.0, 50), (201.0, 60)):
            faces = types.SimpleNamespace(cut=lambda g: [(n, g.intersection(h)) for n, h in enumerate(half)], height=lambda f, p: np.full(len(p), up if f else np.nan))
            got = plan.shared_floor(self.ground, self.bore, NONE, self.at(200), self.at(200.3), faces, lambda p, z: np.where(np.isfinite(z), z, 200.0))
            self.assertAlmostEqual(got.symmetric_difference(self.bore.intersection(shapely.box(0, 0, want, 8))).area, 0)

    def test_nor_what_only_touches(self):
        self.assertTrue(plan.shared_floor(self.ground, shapely.box(60, 0, 70, 8), NONE, self.at(200), self.at(200)).is_empty)


if __name__ == "__main__":
    unittest.main()
