"""The independent check, on geometry made by hand: what must fail and what must pass."""
import unittest

import numpy as np

from terrain3.oracle import Expect, Mesh, Route, check


def quad(a, b, c, d):
    return [[a, b, c], [a, c, d]]


def flat(x0, y0, x1, y1, z):
    return quad((x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z))


def upright(a, b, z0, z1):
    return quad((*a, z0), (*b, z0), (*b, z1), (*a, z1))


class Scene:
    def __init__(self):
        self.tris, self.owners = [], []

    def add(self, owner, tris):
        self.tris += tris
        self.owners += [owner] * len(tris)
        return self

    def copy(self):
        s = Scene()
        s.tris, s.owners = list(self.tris), list(self.owners)
        return s

    def mesh(self):
        return Mesh(self.tris, self.owners)


def rail(rid, pts):
    return Route(rid, "rail", np.array(pts, float), 1.9, 0.35, 4.75, "test", wheels=(0.72,))


def cutting():
    """A lower track along y in a cutting to y=30, then under a roof that carries an upper
    track beside and over it. Rails at 0 and 7; the ballast 0.2 below; soffit at 5.6."""
    s = Scene()
    s.add("lower floor", flat(-2.5, 0, 2.5, 60, -0.2))
    s.add("cutting wall", upright((-2.5, 0), (-2.5, 30), -0.2, 6.8) + upright((2.5, 0), (2.5, 30), -0.2, 6.8))
    s.add("lining", upright((-2.5, 30), (-2.5, 60), -0.2, 5.6) + upright((2.5, 30), (2.5, 60), -0.2, 5.6))
    s.add("soffit", flat(-2.5, 30, 2.5, 60, 5.6))
    s.add("headwall", upright((-2.5, 30), (2.5, 30), 5.6, 6.8))
    # The roof is the upper track's formation: they touch, and should.
    s.add("roof", flat(-2.5, 30, 2.5, 60, 6.8))
    s.add("upper formation", flat(2.5, 0, 9, 60, 6.8))
    routes = [rail("lower", [(0, 0, 0), (0, 60, 0)]), rail("upper", [(6, 0, 7), (6, 25, 7), (-1.5, 60, 7)])]
    s.add("upper formation", flat(-6, 30, -2.5, 60, 6.8))
    return s, routes, Expect({"lower": 60, "upper": 60}, [("upper", "lower")])


def underpass():
    """A wall with an opening 3 m wide and 2.6 m high for a path along x."""
    s = Scene()
    s.add("path", flat(-10, -1.5, 10, 1.5, 0))
    for x in (-0.2, 0.2):
        s.add("wall", upright((x, -8), (x, -1.5), 0, 4) + upright((x, 1.5), (x, 8), 0, 4) + upright((x, -1.5), (x, 1.5), 2.6, 4))
    s.add("lintel", flat(-0.2, -1.5, 0.2, 1.5, 2.6))
    return s, [Route("path", "walk", np.array([(-9, 0, 0), (9, 0, 0)], float), 0.45, 0.25, 2.2, "test")], Expect({"path": 18})


def street():
    """A road on a slab over a street with a tram's rails in its paving."""
    s = Scene()
    s.add("street", flat(-40, -8, 40, 8, 0))
    s.add("rail in the paving", flat(-40, 0.6, 40, 0.7, 0.005) + flat(-40, -0.7, 40, -0.6, 0.005))
    s.add("deck", flat(-6, -40, 6, 40, 7.7) + flat(-6, -40, 6, 40, 6.5) + upright((-6, -40), (-6, 40), 6.5, 7.7) + upright((6, -40), (6, 40), 6.5, 7.7))
    s.add("pier", upright((-0.5, 6), (0.5, 6), 0, 6.5))
    tram = Route("tram", "tram", np.array([(-39, 0, 0), (39, 0, 0)], float), 1.55, 0.2, 3.8, "test", wheels=(0.72,))
    car = Route("street", "road", np.array([(-39, -4, 0), (39, -4, 0)], float), 1.6, 0.2, 4.3, "test", wheels=(0.8,))
    road = Route("bridge", "road", np.array([(2, -39, 7.7), (2, 39, 7.7)], float), 1.6, 0.2, 4.3, "test", wheels=(0.8,))
    return s, [tram, car, road], Expect({"tram": 78, "street": 78, "bridge": 78}, [("bridge", "tram"), ("bridge", "street")])


def kinds(result):
    return {p.check for p in result["problems"]}


class Controls(unittest.TestCase):
    """Sound geometry, with everything touching that is meant to touch."""

    def passes(self, made):
        s, routes, expect = made
        result = check(routes, expect, s.mesh(), s.mesh())
        self.assertEqual([str(p) for p in result["problems"]], [])
        return result

    def test_roof_carrying_a_track(self):
        r = self.passes(cutting())["routes"]["lower"]["render"]
        self.assertAlmostEqual(r["headroom"]["m"], 5.6, 6)
        self.assertIn(r["headroom"]["witness"]["owner"], ("soffit", "headwall"))  # they share an edge
        self.assertAlmostEqual(r["side"]["m"], 2.5, 6)

    def test_opening_in_a_wall(self):
        self.assertAlmostEqual(self.passes(underpass())["routes"]["path"]["render"]["headroom"]["m"], 2.6, 6)

    def test_road_over_an_embedded_tram(self):
        self.assertAlmostEqual(self.passes(street())["routes"]["tram"]["render"]["headroom"]["m"], 6.5, 6)

    def test_wall_just_touching_the_envelope(self):
        s, routes, expect = cutting()
        s.add("cable trough", upright((1.9, 10), (1.9, 20), -0.2, 1.0))
        self.passes((s, routes, expect))


class Faults(unittest.TestCase):
    def test_cap_between_stations(self):
        s, routes, expect = cutting()
        # 8 cm long, wholly between the metre stations either side of it.
        s.add("cap", quad((-2.5, 40.46, 4.4), (2.5, 40.46, 4.4), (2.5, 40.54, 4.4), (-2.5, 40.54, 4.4)))
        found = [p for p in check(routes, expect, s.mesh(), s.mesh())["problems"] if p.check == "clearance"]
        self.assertTrue(found)
        self.assertEqual({p.owner for p in found}, {"cap"})
        self.assertTrue(all(40 <= p.station < 41 for p in found))

    def test_wall_across_the_upper_track(self):
        s, routes, expect = cutting()
        s.add("parapet", upright((3, 10.3), (9, 10.3), 6.8, 7.8))
        self.assertIn("parapet", {p.owner for p in check(routes, expect, s.mesh(), s.mesh())["problems"]})

    def test_swapped_level(self):
        s, routes, expect = street()
        swapped = [Route(r.id, r.mode, r.pts + [0, 0, {"bridge": -7.7}.get(r.id, 7.7)], r.half, r.low, r.high, r.source, r.floor, r.wheels) for r in routes]
        self.assertIn("order", kinds(check(swapped, expect, s.mesh(), s.mesh())))

    def test_opening_sealed_only_where_drawn(self):
        s, routes, expect = underpass()
        drawn = s.copy().add("masonry", upright((-0.2, -1.5), (-0.2, 1.5), 0, 2.6))
        result = check(routes, expect, drawn.mesh(), s.mesh())
        self.assertEqual({(p.check, p.mesh, p.owner) for p in result["problems"]}, {("clearance", "render", "masonry")})

    def test_opening_sealed_only_for_collision(self):
        s, routes, expect = underpass()
        solid = s.copy().add("collider", upright((0, -1.5), (0, 1.5), 0, 2.6))
        self.assertEqual({p.mesh for p in check(routes, expect, s.mesh(), solid.mesh())["problems"]}, {"collision"})

    def test_missing_route(self):
        s, routes, expect = cutting()
        result = check(routes[:1], expect, s.mesh(), s.mesh())
        self.assertEqual([(p.check, p.route) for p in result["problems"]], [("missing", "upper")])

    def test_shortened_route(self):
        s, routes, expect = cutting()
        routes[0].pts = np.array([(0, 0, 0), (0, 45, 0)], float)
        self.assertIn("missing", kinds(check(routes, expect, s.mesh(), s.mesh())))

    def test_hole_in_the_floor(self):
        s, routes, expect = cutting()
        s.tris[:2] = flat(-2.5, 0, 2.5, 20.2, -0.2) + flat(-2.5, 21.8, 2.5, 60, -0.2)
        s.owners[:2] = ["lower floor"] * 4
        self.assertEqual({(p.check, p.route) for p in check(routes, expect, s.mesh(), s.mesh())["problems"]}, {("support", "lower")})

    def test_broken_join(self):
        s = Scene().add("floor", flat(-3, 0, 3, 40, -0.2))
        a, b = rail("a", [(0, 0, 0), (0, 20, 0)]), rail("b", [(0, 20, 0.06), (0, 40, 0)])
        result = check([a, b], Expect({"a": 20, "b": 20}, joins=[("a", -1, "b", 0)]), s.mesh(), s.mesh())
        self.assertEqual(kinds(result), {"join"})


if __name__ == "__main__":
    unittest.main()
