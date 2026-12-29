"""What LiDAR has under cover is read by nobody, but by a street that is itself on that roof (O2):
a building's roof, a deck or a canopy changed at random moves no floor but that street's own.

    .venv/bin/python -m unittest test_terrain3_roofs
"""
import copy
import unittest

import numpy as np
import shapely

import test_terrain3_build as T
from terrain3 import corridors as C
from terrain3.build import solve_window
from terrain3_compare.area import digest
from test_terrain3_stages import staged

ROOF, GROUND = 206.0, 200.0
BAND = (30, 70, 58, 62)  # (the street on the roof, at y = 60: within ROOFED of it, over the house)


def station(z=None, ways=(), areas=(), lines=(), top="1"):
    """A building 40 m square with a street mapped on its roof (at `top`) along y = 60, a street
    through it at the ground's level (y = 40) and one in the open along its north wall (y = 71.5)."""
    house = lambda x, y: np.where((x >= 30) & (x <= 70) & (y >= 30) & (y <= 70), ROOF, GROUND)
    return T.town(z or house, [("roof", {"highway": "service", "layer": top}, [(30, 60), (70, 60)]), ("in", {"highway": "service"}, [(0, 40), (100, 40)]),
                               ("beside", {"highway": "residential"}, [(0, 71.5), (100, 71.5)]), *ways],
                  [("building", 0, T.BOXED(30, 70, 30, 70)), *areas], lines)


def changed(data, g, seed=1):
    """`data` with LiDAR in `g` changed at random: 3 to 9 m up or down, one cell in 20 a hole."""
    data, r = copy.deepcopy(data), np.random.default_rng(seed)
    z = data["lidar"]["z"]
    y, x = np.mgrid[0:z.shape[0], 0:z.shape[1]].astype(float)
    on = shapely.intersects_xy(g, x, y)
    z[on] += (r.uniform(3, 9, z.shape) * r.choice([-1, 1], z.shape))[on]
    z[on & (r.uniform(size=z.shape) < 0.05)] = np.nan
    return data


def box(b):
    return shapely.box(b[0], b[2], b[1], b[3])


def corridor(w, way):
    return next(c for c in w.found if f"OSM/{way}" in c.sources)


def grid(x0, x1, y0, y1, step=0.37):
    x, y = np.meshgrid(np.arange(x0, x1, step), np.arange(y0, y1, step))
    return np.column_stack([x.ravel(), y.ravel()])


class Roofs(unittest.TestCase):
    def solve(self, data):
        return solve_window(copy.deepcopy(data), T.BOX, T.quiet)

    def running(self, r):
        return {p.c.id: p.running(p.c.s) for p in r.profiles}

    def test_a_roof_streets_lidar_reaches_no_one_else(self):
        """Neither at a point on it, nor in the building beside it, nor just outside the wall."""
        data = station()
        a, b = (C.Lidar(d["lidar"], hide=C.unread(d)) for d in (data, changed(data, box(BAND))))
        q = grid(25, 75, 25, 78)
        for of in ("filled", "range", "z"):
            np.testing.assert_array_equal(a.at(q, getattr(a, of)), b.at(q, getattr(b, of)), of)
        self.assertLess(np.abs(a.at(q) - GROUND).max(), 1e-9)

    def test_the_street_on_the_roof_reads_the_roofs_top(self):
        w = staged(station(), T.BOX, "evidence")
        c = corridor(w, "roof")
        own = [o for o in c.seen if o[4] == "ipr_lidar"]
        self.assertGreater(len(own), 10)
        self.assertLess(max(abs(o[2] - ROOF) for o in own), 1e-9)
        self.assertLess(np.abs(c.rough[2:-2] - ROOF).max(), 1e-9)
        for way in ("in", "beside"):
            c = corridor(w, way)
            self.assertTrue([o for o in c.seen if o[4] == "ipr_lidar"])
            self.assertLess(max(abs(o[2] - GROUND) for o in c.seen if o[4] == "ipr_lidar"), 1e-9, way)

    def moved_with_the_roof(self, data, band, dz):
        """The roof street moves by `dz` with its LiDAR; no other route and no land by anything."""
        base, r = self.solve(data), self.solve(T.raised(data, band, dz))
        a, b = self.running(base), self.running(r)
        self.assertEqual(set(a), set(b))
        self.assertGreater(np.abs(a["OSM/roof"] - b["OSM/roof"]).min(), 0.9 * abs(dz))
        for k in set(a) - {"OSM/roof"}:
            np.testing.assert_array_equal(a[k], b[k], k)
        floor = lambda r: {(str(o), tuple(np.round(np.ravel(t), 6))) for o, t in zip(r.mesh.owner, r.mesh.t) if str(o).startswith("land")}
        self.assertTrue(floor(base))
        self.assertEqual(floor(base), floor(r))

    def test_a_roof_changed_moves_only_the_street_on_it(self):
        self.moved_with_the_roof(station(), (29.5, 70.5, 57.5, 62.5), 1.5)

    def test_the_land_along_the_wall_does_not_move_with_the_roof(self):
        """The roof street runs along the building's north wall, 1.5 m over uneven ground: the land
        outside is what LiDAR has there, whatever step it has at the wall."""
        relief = lambda x, y: GROUND + 0.3 * np.sin(x / 3) * np.cos(y / 2) + 1.5 * ((x >= 30) & (x <= 70) & (y >= 30) & (y <= 70))
        data = T.town(relief, [("roof", {"highway": "service", "layer": "1"}, [(30, 68.5), (70, 68.5)]), ("far", {"highway": "residential"}, [(0, 15), (100, 15)])],
                      [("building", 0, T.BOXED(30, 70, 30, 70))])
        self.moved_with_the_roof(data, (29.5, 70.5, 66, 70.5), 1.5)

    def test_the_rest_of_the_cover_changed_at_random_moves_nothing(self):
        """The building but for the roof street's band, a deck over the open and a canopy, with holes."""
        data = station(ways=[("bridge", {"highway": "footway", "bridge": "yes", "layer": "1"}, [(80, 20), (80, 60)]), ("canopy", {"highway": "footway", "covered": "yes"}, [(10, 80), (25, 80)])],
                       areas=[("road", 1, T.BOXED(5, 20, 10, 20))])
        cover = shapely.union_all([shapely.box(30, 30, 70, 70).difference(box(BAND)), shapely.LineString([(80, 20), (80, 60)]).buffer(1.5, cap_style="flat"),
                                   shapely.LineString([(10, 80), (25, 80)]).buffer(2.0), shapely.box(5, 10, 20, 20)])
        base = digest(self.solve(data))
        for seed in (1, 2):
            self.assertEqual(digest(self.solve(changed(data, cover, seed))), base, seed)

    def test_two_streets_on_a_roof_each_read_their_own(self):
        """5 m apart at two heights: neither's height, nor its spread, is the other's."""
        two = lambda x, y: np.where((x >= 30) & (x <= 70) & (y >= 30) & (y <= 70), np.where(y < 57.5, 209.0, ROOF), GROUND)
        data = station(two, ways=[("upper", {"highway": "service", "layer": "2"}, [(30, 55), (70, 55)])])
        w = staged(data, T.BOX, "evidence")
        for way, y, h in (("roof", 60, ROOF), ("upper", 55, 209.0)):
            c, q = corridor(w, way), grid(32, 68, y - 1.95, y + 1.96)
            self.assertLess(np.abs(w.cover.heights(c, q) - h).max(), 1e-9, way)
            self.assertLess(w.cover.spread(c, q).max(), 1e-9, way)

    def test_a_roof_streets_own_edges_are_weighed_against_its_roof(self):
        """The survey's edges of the street, at the roof's height, stay its evidence."""
        edges = [("transport edge", "1", 0, (32, y, 68, y, ROOF)) for y in (57.5, 62.5)]
        c = corridor(staged(station(lines=edges), T.BOX, "evidence"), "roof")
        self.assertGreater(len([o for o in c.seen if str(o[4]).startswith("edge/")]), 10)

    def test_paving_on_a_roof_is_not_cut_by_the_ground_beside_the_building(self):
        """The survey's paving round the roof street is its own: no LiDAR tells it is at another height."""
        data = station(areas=[("road", 0, T.BOXED(32, 68, 55, 65))])
        r = self.solve(data)
        paved = shapely.union_all([g for s, g in r.ground if s.name == "road/roof"])
        self.assertGreater(paved.intersection(shapely.box(32, 55, 68, 65)).area, 0.95 * 360)
        for seed in (1, 2):
            q = self.solve(changed(data, box(BAND).difference(shapely.box(29, 58.5, 71, 61.5)), seed))
            self.assertLess(paved.symmetric_difference(shapely.union_all([g for s, g in q.ground if s.name == "road/roof"])).area, 1e-6)

    def test_nothing_of_a_canopy_over_the_street_is_read(self):
        """A covered footway over the roof street at its own layer: right beside it the street reads
        only the roof's own cells."""
        data = station(ways=[("canopy", {"highway": "footway", "covered": "yes", "layer": "1"}, [(50, 50), (50, 68)])])
        q = np.array([[47.9, 60.0], [47.5, 60.3], [52.1, 60.0], [52.6, 59.0]])
        for d in (data, changed(data, shapely.LineString([(50, 50), (50, 68)]).buffer(2.0))):
            w = staged(d, T.BOX, "evidence")
            c = corridor(w, "roof")
            self.assertTrue(w.cover.at(c, [[50.0, 60.0]])[0])
            self.assertLess(np.abs(w.cover.heights(c, q) - ROOF).max(), 1e-9)
            self.assertLess(w.cover.spread(c, q).max(), 1e-9)

    def test_a_sliver_of_a_building_without_a_cell_gives_no_height(self):
        """A wall 0.4 m wide between two rows of cells: there is nothing of its own to read."""
        data = T.town(lambda x, y: np.full_like(x, GROUND), [("s", {"highway": "service", "layer": "1"}, [(0, 50), (100, 50)])], [("building", 0, T.BOXED(50.3, 50.7, 40, 60))])
        self.assertEqual(C.tops(data), {})
        w = staged(data, T.BOX, "evidence")
        self.assertTrue(w.cover.at(corridor(w, "s"), [[50.5, 50.0]])[0])

    def test_a_deck_and_a_bridge_are_no_roof(self):
        """O2 is for a street on a building alone: over the open, or as a bridge, none of it is read."""
        for tags, areas in (({"layer": "1", "bridge": "yes"}, [("building", 0, T.BOXED(30, 70, 40, 60))]), ({"layer": "0"}, [("building", 0, T.BOXED(30, 70, 40, 60))]),
                            ({"layer": "1"}, [("road", 1, T.BOXED(30, 70, 40, 60))]), ({"layer": "1"}, [("building", 0, T.BOXED(30, 70, 60, 80))])):
            data = T.town(lambda x, y: np.full_like(x, ROOF), [("s", {"highway": "service", **tags}, [(0, 50), (100, 50)])], areas)
            self.assertEqual(C.tops(data), {}, tags)

        # (Nor one over a covered way, however narrow the map has it: a deck, whole.)
        low = ("low", {"highway": "footway", "covered": "yes"}, [(50, 42), (50, 58)])
        for under, roof in (([], True), ([low], False)):
            data = T.town(lambda x, y: np.full_like(x, ROOF), [("s", {"highway": "service", "layer": "1", "width": "2"}, [(0, 50), (100, 50)]), *under], [("building", 0, T.BOXED(30, 70, 40, 60))])
            self.assertEqual(bool(C.tops(data)), roof)

    def test_a_step_in_the_roof_is_no_height_of_the_street(self):
        """Where the roof goes up 3 m within a metre, LiDAR is on neither level: read at both sides of it only."""
        step = lambda x, y: np.where((x >= 30) & (x <= 70) & (y >= 30) & (y <= 70), np.where(x < 50, ROOF, ROOF + 3), GROUND)
        w = staged(station(step), T.BOX, "evidence")
        c = corridor(w, "roof")
        self.assertGreater(w.cover.spread(c, [[49.5, 60.0]])[0], 2.9)
        at = [c.at(np.array([o[0]]))[0][0] for o in c.seen if o[4] == "ipr_lidar"]
        self.assertTrue(min(at) < 45 and max(at) > 55)
        self.assertFalse([x for x in at if 48.1 < x < 50.9])

    def test_what_stands_in_for_a_hole_is_no_roofs(self):
        """LiDAR's holes in the open take the open ground's middle height, not one a roof moves."""
        g = shapely.box(-1, -1, 80, 101)
        z = np.full((101, 101), 200.0)
        z[:, 90:] = 201.0
        z[50, 95] = np.nan
        a, b = C.Lidar({"x0": 0, "y0": 0, "z": z}, hide=g), C.Lidar({"x0": 0, "y0": 0, "z": np.where(np.mgrid[0:101, 0:101][1] < 81, 230.0, z)}, hide=g)
        np.testing.assert_array_equal(a.filled, b.filled)
        self.assertIn(b.filled[50, 95], (200.0, 201.0))

    def test_a_window_all_under_cover_reads_nothing(self):
        for h in (207.0, 230.0):
            a = C.Lidar({"x0": 0, "y0": 0, "z": np.full((21, 21), h)}, hide=shapely.box(-1, -1, 30, 30))
            self.assertTrue((a.filled == 0).all() and np.isnan(a.z).all() and (a.range == 0).all())


if __name__ == "__main__":
    unittest.main()
