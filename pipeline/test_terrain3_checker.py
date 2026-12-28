"""The checker (terrain3/expect.py, terrain3_compare/area.py) on streets, walks and tracks made by hand, with the
floors made by hand too: what it must say of a floor that is wrong, and what it must not say of one that is right."""
import types
import unittest

import numpy as np
import shapely

from terrain3 import afoot, expect
from terrain3.oracle import Mesh
from terrain3_compare import area
from test_terrain3_build import BOX, line, town

UP = {"highway": "steps", "level": "-1;0", "incline": "up"}
FLAT = {"highway": "footway", "level": "-1", "tunnel": "yes", "layer": "-1"}


def slab(x0, y0, x1, y1, z, z1=None, owner="land/0", along=0):
    """A floor: a rectangle at z, or from z to z1 along x (or y: `along` 1)."""
    h = lambda x, y: z if z1 is None else z + (z1 - z) * ((y - y0) / (y1 - y0) if along else (x - x0) / (x1 - x0))
    a, b, c, d = ((x, y, h(x, y)) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)))
    return [((a, b, c), owner), ((a, c, d), owner)]


def judged(data, *floors):
    q = [t for f in floors for t in f]
    m = Mesh(np.array([t for t, _ in q], float), [o for _, o in q])
    return expect.judge(data, BOX, m, m)


def of(found, way, *checks):
    """What was found of a mapped way (by those checks only, where any are named)."""
    return [p for p in found["problems"] if p.route.split("#")[0] == f"OSM/{way}" and (not checks or p.check in checks)]


OUT = [("wout", {"highway": "footway"}, [(22, 50), (5, 50)]), ("eout", {"highway": "footway"}, [(78, 50), (95, 50)])]  # (the paths outside, whose height LiDAR gives)
FLAT_GROUND = lambda x, y: np.full_like(x, 200.0)
GROUND = slab(0, 0, 100, 100, 200.0)


class HiddenFloors(unittest.TestCase):
    """What is below ground has its height from its ends, which may be further off than the floor is wrong:
    what it joins says that it is wrong all the same."""

    def underpass(self, down=0.0):
        """A corridor 4 m down between flights, and one off it that no flight joins. `down`: how far the
        corridors lie below the flights' feet."""
        ways = [("hall", FLAT, [(30, 50), (50, 50), (70, 50)]), ("side", FLAT, [(50, 50), (50, 70)]),
                ("west", UP, [(30, 50), (22, 50)]), ("east", UP, [(70, 50), (78, 50)]), *OUT]
        z = 196.0 - down
        made = [GROUND_OUT, slab(30, 48, 70, 52, z, owner="walk/subway"), slab(48, 52, 52, 72, z, owner="walk/subway"),
                slab(22, 48, 30, 52, 200.0, 196.0, owner="walk/west"), slab(70, 48, 78, 52, 196.0, 200.0, owner="walk/east")]
        return judged(town(FLAT_GROUND, ways), *made)

    def test_an_underpass_that_is_right_is_clean(self):
        for way in ("hall", "side", "west", "east"):
            self.assertEqual(of(self.underpass(), way), [])

    def test_a_floor_lower_than_all_its_flights_is_told_of_every_way_on_it(self):
        for down in (0.6, 0.9, 1.6, -0.6, -0.9):
            found = self.underpass(down)
            for way in ("hall", "side"):
                self.assertTrue(of(found, way), (down, way))

    def test_one_flight_off_does_not_condemn_the_floor(self):
        def at(meets, buried=True):
            f = lambda p: (196.0, 1.2)
            f.meets, f.buried = meets, buried
            return f
        hall = np.column_stack([np.arange(30, 70.1, 0.5), np.full(81, 50.0), np.full(81, 196.0)])
        three = {f"f{k}": (30.0 + 10 * k, 50.0) for k in range(3)}
        ridden = {"hall": (hall, at([(xy, k) for k, xy in three.items()]), []),
                  **{k: (np.array([[*xy, 196.0], [xy[0], 51.0, 196.9 if k == "f0" else 196.3]]), at([]), [("step", (xy[0], 51.0), 196.9, "+0.90 m in 0.5 m")] if k == "f0" else []) for k, xy in three.items()}}
        found = expect.joints(ridden, set(three))
        self.assertEqual([p.detail for p in found], ["-0.90 m where f0 meets it"])

    def hall(self, flights=None, side=196.0, foot={}):
        """`joints` on a corridor at 196 m that flights join (each: the step up onto it a metre on), and on one at
        `side` off it that none does. (Its height is known to 1.2 m.) `foot`: how much higher than it a flight ends."""
        def at(meets, buried=True):
            f = lambda p: (196.0, 1.2)
            f.meets, f.buried = meets, buried
            return f
        along = lambda x0, y0, x1, y1, z: np.column_stack([np.linspace(x0, x1, 41), np.linspace(y0, y1, 41), np.full(41, z)])
        spots = {k: (30.0 + 5 * n, 50.0) for n, k in enumerate(flights or {})}
        ridden = {"hall": (along(30, 50, 50, 50, 196.0), at([(xy, k) for k, xy in spots.items()] + [((50.0, 50.0), "side")]), []), "side": (along(50, 50, 50, 70, side), at([((50.0, 50.0), "hall")]), [])}
        for k, xy in spots.items():
            up = flights[k]
            ridden[k] = np.array([[*xy, 196.0], [xy[0], 51.0, 196.0 + up]]), at([]), [("step", (xy[0], 51.0), 196.0 + up, f"{up:+.2f} m in 0.5 m")] if abs(up) > expect.JUMP else []
        return {rid: [p.detail for p in expect.joints(ridden, set(flights or {})) if p.route == rid] for rid in ("hall", "side")}

    def test_a_step_between_two_hidden_floors_is_told_from_the_step_limit_on(self):
        for up, told in ((0.3, 0), (0.4, 1), (0.6, 1), (-0.4, 1)):
            found = self.hall(side=196.0 + up)
            self.assertEqual({k: len(v) for k, v in found.items()}, {"hall": told, "side": told}, up)

    def test_most_of_a_floors_flights_say_that_it_is_wrong_and_not_only_all(self):
        self.assertEqual(self.hall({"f0": 0.9, "f1": 0.9, "f2": 0.1})["side"], ["-0.90 m from 2 of the 3 flights that join its floor"])
        for flights in ({"f0": 0.9, "f1": 0.1, "f2": 0.1}, {"f0": 0.9, "f1": -0.9}, {"f0": 0.9}):
            self.assertEqual(self.hall(flights)["side"], [], flights)

    def test_a_flight_that_is_itself_astray_blames_no_floor(self):
        def at(meets):
            f = lambda p: (196.0, 1.2)
            f.meets, f.buried = meets, True
            return f
        hall = np.column_stack([np.arange(30, 70.1, 0.5), np.full(81, 50.0), np.full(81, 196.0)])
        for bad, told in (([("evidence", (30.0, 50.0), 200.0, "+4.00 m from the height between its ends")], 0), ([], 1)):
            ridden = {"hall": (hall, at([((30.0, 50.0), "up")]), []), "up": (np.array([[30.0, 50, 200], [29.5, 50, 200]]), at([]), bad)}
            self.assertEqual(len(expect.joints(ridden, {"up"})), told)

    def test_the_floor_at_a_mouth_is_as_high_as_the_path_outside(self):
        ways = [("path", {"highway": "footway"}, [(10, 50), (30, 50)]), ("tunnel", {"highway": "footway", "tunnel": "yes", "layer": "-1"}, [(30, 50), (70, 50)]), ("out", {"highway": "footway"}, [(70, 50), (90, 50)])]
        for low, told in ((0.0, False), (1.0, True)):
            found = judged(town(FLAT_GROUND, ways), GROUND_OUT, slab(30, 48, 70, 52, 200.0 - low, owner="walk/subway"))
            self.assertEqual(bool(of(found, "tunnel")), told)

    def test_only_a_walk_below_ground_is_held_closer_to_its_ends(self):
        # (In the open a bank or a wall may be what LiDAR has, and a street in a tunnel may climb.)
        for way, tags, want in (("walk", {"highway": "footway"}, 0.4), ("street", {"highway": "service"}, 1.2)):
            data = town(FLAT_GROUND, [("in", tags, [(5, 50), (30, 50)]), ("dark", {**tags, "tunnel": "yes", "layer": "-1"}, [(30, 50), (70, 50)]), ("on", tags, [(70, 50), (95, 50)])])
            z = {r[0]: r[3] for r in expect.evidence(data, shapely.box(*BOX[0]))}["OSM/dark"]
            self.assertAlmostEqual(z(np.array([33.0, 50.0]))[1], want, delta=0.13)


# (The ground with nothing over the corridors, so that what is asked is the corridors' floor.)
GROUND_OUT = [*slab(0, 0, 22, 100, 200.0), *slab(78, 0, 100, 100, 200.0), *slab(22, 0, 78, 48, 200.0), *slab(22, 74, 78, 100, 200.0)]


if __name__ == "__main__":
    unittest.main()
