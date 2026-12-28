"""The checker (terrain3/expect.py, terrain3_compare/area.py) on streets, walks and tracks made by hand, with the
floors made by hand too: what it must say of a floor that is wrong, and what it must not say of one that is right."""
import types
import unittest

import numpy as np
import shapely

from terrain3 import afoot, expect
from terrain3.oracle import Mesh
from terrain3_compare import area, gate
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


class Absent(unittest.TestCase):
    """A walk far down is not drawn: told once with its metres, and counted. (By its level: `Postponed`.)"""
    DEEP = {"highway": "footway", "tunnel": "yes", "layer": "-3"}

    def setUp(self):
        self.data = town(FLAT_GROUND, [("s", {"highway": "residential"}, [(0, 50), (100, 50)]), ("deep", self.DEEP, [(50, 0), (50, 60)]), ("deep~2", self.DEEP, [(50, 60), (50, 80)])])
        self.found = judged(self.data, GROUND)

    def report(self, **more):
        r = types.SimpleNamespace(mesh=types.SimpleNamespace(t=np.zeros((1, 3, 3))), **more)
        return area.report(self.data, BOX, r, self.found, area.scored(self.found["problems"], r) if hasattr(self.found["problems"], "x") else self.found["problems"])

    def test_it_is_told_once_with_the_metres_inside(self):
        self.assertEqual({k: v[0] for k, v in self.found["absent"].items()}, {"OSM/deep": 70.0})
        rep = self.report()
        mine = [f for f in rep["features"] if f["route"].split("~")[0] == "OSM/deep"]
        self.assertEqual([(f["status"], f["inside"], len(f["clusters"])) for f in mine], [("absent", 70.0, 1)])
        self.assertEqual((rep["status"], rep["clusters"], rep["routes"]["absent"]), ("faults", {"footpath": 1}, {"routes": 1, "m": 70.0}))

    def test_it_is_not_told_again_as_solid_under_a_deck(self):
        rep = self.report(unheighted=[{"way": "OSM/deep", "m": 12.0, "why": "nothing gives its height", "at": [50.0, 50.0]}])
        self.assertEqual(rep["clusters"], {"footpath": 1})

    def test_it_is_not_ridden_on_the_street_over_it_nor_blames_it(self):
        self.assertEqual(self.found["problems"], [])
        self.assertNotIn("OSM/deep", {k.split("~")[0].split("#")[0] for k in self.found["routes"]})

    def test_it_is_what_the_build_leaves_out(self):
        tags = [{"highway": k, **({"level": v} if v else {}), **more} for k in ("footway", "steps", "corridor", "path", "cycleway", "pedestrian", "service")
                for v in ("", "0", "-1", "-2", "-1;-2", "-2;-3", "-1.5", "-3;0", "-2,-1", "x", "1") for more in ({}, {"bridge": "yes"}, {"tunnel": "yes", "layer": "-2"}, {"tunnel": "building_passage", "layer": "-2"}, {"covered": "yes", "layer": "-3"}, {"layer": "-2"}, {"tunnel": "yes"}, {"tunnel": "yes", "layer": "x"})]
        for t in tags:
            data = town(FLAT_GROUND, [("w", t, [(20, 50), (60, 50)])])
            left = [w for w, why in afoot.subways(data, [], lambda p: np.full(len(p), 200.0), BOX[0])[1] if "more than a storey down" in why]
            self.assertEqual(expect.absent(t), bool(left), t)


class Postponed(unittest.TestCase):
    """Walks two storeys down or more, and the metro, stay undrawn for now (owner): listed with their metres as a class
    of their own, and no faults. Nothing else is excused."""
    HALL = {"highway": "corridor", "level": "-2", "indoor": "yes"}
    TRACK = ("m", {"railway": "subway", "tunnel": "yes", "layer": "-3"}, [(0, 20), (100, 20)])

    def told(self, *ways, **more):
        data = town(FLAT_GROUND, list(ways))
        r = types.SimpleNamespace(mesh=types.SimpleNamespace(t=np.zeros((1, 3, 3))), **more)
        found = judged(data, GROUND)
        return area.report(data, BOX, r, found, found["problems"])

    def test_a_walk_two_storeys_down_is_listed_and_not_counted(self):
        for tags in (self.HALL, {"highway": "steps", "level": "-1;-2"}, {"highway": "footway", "tunnel": "yes", "level": "-4", "layer": "-1"}):
            rep = self.told(("deep", tags, [(20, 50), (60, 50)]))
            self.assertEqual((rep["status"], rep["clusters"], rep["undrawn"]), ("clean", {}, {"deep walk": {"routes": 1, "m": 40.0}}), tags)
            self.assertEqual([(f["route"], f["kind"], f["status"], f["class"], f["inside"]) for f in rep["features"]], [("OSM/deep", "footpath", "undrawn", "deep walk", 40.0)])
            self.assertEqual(gate.faults_of("1_1", rep), [])

    def test_a_tunnel_that_only_its_layer_has_far_down_is_a_fault(self):
        # (Through a hill, open onto the street at both ends: no storey is said.)
        for more in ({}, {"level": "x"}, {"level": "0"}):
            rep = self.told(("hill", {"highway": "footway", "tunnel": "yes", "layer": "-3", **more}, [(20, 50), (60, 50)]))
            self.assertEqual(rep["undrawn"], {}, more)
            if "0" not in more.values():
                self.assertEqual((rep["status"], rep["clusters"]), ("faults", {"footpath": 1}), more)

    def test_a_walk_one_storey_down_that_is_not_there_is_a_fault(self):
        ways = [("hall", {**self.HALL, "level": "-1"}, [(30, 50), (70, 50)]), ("west", {**UP, "step_count": "24"}, [(30, 50), (22, 50)]), OUT[0]]
        rep = self.told(*ways)
        self.assertEqual(rep["undrawn"], {})
        self.assertTrue(rep["clusters"].get("footpath"))

    def test_the_metro_is_listed_by_its_metres(self):
        rep = self.told(self.TRACK, ("p", {"highway": "platform", "public_transport": "platform", "level": "-3", "layer": "-3"}, [(20, 24), (80, 24)]), ("q", {"public_transport": "platform", "tunnel": "yes", "layer": "-1"}, [(20, 16), (50, 16)]),
                        ("over", {"railway": "subway", "bridge": "yes", "layer": "1"}, [(0, 80), (100, 80)]), ("named", {"railway": "platform", "subway": "yes"}, [(20, 84), (60, 84)]))
        self.assertEqual((rep["status"], rep["clusters"]), ("clean", {}))
        self.assertEqual(rep["undrawn"], {"metro platform": {"routes": 3, "m": 130.0}, "metro track": {"routes": 2, "m": 160.0}})
        self.assertEqual({f["kind"] for f in rep["features"]}, {"metro track", "metro platform"})

    def test_what_is_not_the_metros_is_not_listed_as_the_metro(self):
        for tags, y in (({"railway": "platform"}, 24), ({"railway": "platform", "level": "-1", "train": "yes"}, 24), ({"public_transport": "platform", "tunnel": "yes", "tram": "yes"}, 24),
                        ({"railway": "platform", "level": "-1"}, 60), ({"railway": "tram"}, 24), ({"highway": "platform", "public_transport": "platform"}, 24), ({"railway": "rail", "tunnel": "yes"}, 24), ({"highway": "footway", "public_transport": "platform", "level": "-1"}, 24)):
            self.assertEqual(self.told(self.TRACK, ("p", tags, [(20, y), (80, y)]))["undrawn"], {"metro track": {"routes": 1, "m": 80.0}}, (tags, y))

    def test_one_that_has_been_built_is_no_longer_excused(self):
        walk = types.SimpleNamespace(steps=False, parts=[types.SimpleNamespace(id="OSM/deep")])
        rep = self.told(("deep", self.HALL, [(20, 50), (60, 50)]), walks=[walk])
        self.assertEqual((rep["status"], rep["clusters"], rep["undrawn"]), ("faults", {"footpath": 1}, {}))
        self.assertIn("take it out", rep["features"][-1]["clusters"][0]["detail"])

    def test_the_totals_add_it_up_apart(self):
        rep = self.told(("deep", self.HALL, [(20, 50), (60, 50)]))
        t = area.totals([rep, rep])
        self.assertEqual((t["undrawn"], t["clusters"]), ({"deep walk": {"routes": 2, "m": 80.0}}, {}))

    def test_the_gate_names_one_that_slips_in_or_out(self):
        deep = self.told(("deep", self.HALL, [(20, 50), (60, 50)]))
        flat = self.told(("deep", {"highway": "footway"}, [(20, 50), (60, 50)]))
        none = self.told(("other", {"highway": "footway"}, [(20, 50), (60, 50)]))
        for before, after, why in ((flat, deep, "judged before, only listed now"), (deep, none, "listed before, told nowhere now"), (deep, flat, None), (none, deep, None), (deep, deep, None)):
            v = gate.Verdict("a", "b", "same")
            gate.judge_later(v, "census", ["1_1"], {"1_1": before}, {"1_1": after})
            self.assertEqual([why in n for n in v.items[0]["names"]], [True] if why else [], why)


class Lying(unittest.TestCase):
    """The map may count a walk's floors from a street far above it, and the ground may be the floor of one that a
    path in the open leads onto. Nothing is drawn for it all the same: it is told like any other, however well
    the ground there fits, and lends what joins it the height of that path."""

    def found(self, low=0.0, flight=False, over=()):
        deep = {**Absent.DEEP, "level": "-4"}
        ways = [("path", {"highway": "steps" if flight else "footway"}, [(10, 50), (30, 50)]), ("deep", deep, [(30, 50), (60, 50)]), ("deeper", deep, [(60, 50), (88, 50)])]
        self.data = town(FLAT_GROUND, ways)
        return judged(self.data, slab(0, 0, 58, 100, 200.0), slab(58, 0, 100, 100, 200.0 - low), over)

    def test_it_is_told_wherever_the_ground_is(self):
        # (Nothing is drawn for it. On open ground that fits it was called clean, and told nowhere.)
        for low in (0.0, 0.6, 0.9, -0.6):
            found = self.found(low)
            self.assertEqual({k: v[0] for k, v in found["absent"].items()}, {"OSM/deep": 30.0, "OSM/deeper": 28.0}, low)
            self.assertEqual((of(found, "deep"), of(found, "deeper"), found["problems"]), ([], [], []))
            self.assertFalse({"OSM/deep", "OSM/deeper"} & set(found["routes"]))

    def test_a_floor_there_that_moves_is_a_new_label_for_the_gate(self):
        def labels(low):
            found = self.found(low, over=slab(28, 40, 90, 60, 207.0, owner="road/w1"))
            r = types.SimpleNamespace(mesh=types.SimpleNamespace(t=np.zeros((1, 3, 3))))
            rep = area.report(self.data, BOX, r, found, [])
            self.assertEqual((rep["clusters"], rep["undrawn"]), ({}, {"deep walk": {"routes": 2, "m": 58.0}}))
            return rep

        def named(before, after):
            v = gate.Verdict("a", "b", "same")
            gate.judge_later(v, "census", ["1_1"], {"1_1": before}, {"1_1": after})
            return [n.split(": ")[0].split("/", 1)[1] for n in v.items[0]["names"]], v.items[0]["state"]
        self.assertEqual([f["there"] for f in labels(0.0)["features"] if f["status"] == "undrawn"], ["on the ground"] * 2)
        self.assertEqual(named(labels(0.0), labels(0.0)), ([], "pass"))
        for low in (0.6, 0.9, 1.6, -0.6, -0.9):
            names, state = named(labels(0.0), labels(low))
            self.assertIn("1_1 OSM/deep", names, low)
            self.assertEqual(state, "fail")
            self.assertEqual(named(labels(low), labels(0.0)), ([], "pass"))  # (one that is mended is nothing to name)

    def test_so_is_one_under_a_deck_that_the_ground_fits(self):
        deck = slab(28, 40, 90, 60, 207.0, owner="road/w1")
        self.assertEqual(set(self.found(over=deck)["absent"]), {"OSM/deep", "OSM/deeper"})

    def test_no_deep_walk_inside_is_ever_left_out(self):
        for kind in ("footway", "corridor", "steps", "path"):
            for tags in ({"level": "-2"}, {"level": "-2", "tunnel": "yes"}, {"level": "-4", "covered": "yes"}, {"level": "-2;0"}, {"tunnel": "yes", "layer": "-3"}):
                ways = [("path", {"highway": "footway"}, [(10, 50), (30, 50)]), ("deep", {"highway": kind, **tags}, [(30, 50), (33.9, 50)])]
                found = judged(town(FLAT_GROUND, ways), GROUND)
                self.assertEqual({k: v[0] for k, v in found["absent"].items()}, {"OSM/deep": 3.9}, (kind, tags))

    def test_it_lends_the_height_of_the_path_that_leads_onto_it(self):
        for first, want in (("footway", 200.0), ("steps", np.nan), ("residential", np.nan)):  # (below a flight, or a street, nobody knows how deep it is)
            ways = [("path", {"highway": first}, [(10, 50), (30, 50)]), ("deep", {**Absent.DEEP, "level": "-4"}, [(30, 50), (60, 50)]), ("hall", {"highway": "footway", "tunnel": "yes", "layer": "-1"}, [(60, 50), (80, 50)])]
            z = {r[0]: r[3] for r in expect.evidence(town(FLAT_GROUND, ways), shapely.box(*BOX[0]))}
            np.testing.assert_allclose(z["OSM/hall"](np.array([70.0, 50.0]))[0], want, atol=0.1)

    def test_a_lift_down_from_it_does_not_lead_the_height_further_down(self):
        ways = [("path", {"highway": "footway"}, [(10, 50), (30, 50)]), ("deep", {**Absent.DEEP, "level": "-4"}, [(30, 50), (60, 50)]), ("lower", {**Absent.DEEP, "level": "-5"}, [(60, 50), (88, 50)])]
        data = town(FLAT_GROUND, ways)
        self.assertEqual(expect.reached(data), {"OSM/deep"})
        self.assertEqual(set(judged(data, GROUND)["absent"]), {"OSM/deep", "OSM/lower"})

    def test_below_a_flight_it_is_told_too(self):
        self.assertEqual(set(self.found(flight=True)["absent"]), {"OSM/deep", "OSM/deeper"})


class Covered(unittest.TestCase):
    """A way that the map has under something is on the floor that is under something."""
    WAYS = [("path", {"highway": "footway"}, [(10, 50), (30, 50)]), ("tunnel", {"highway": "footway", "tunnel": "yes", "layer": "-1"}, [(30, 50), (70, 50)]), ("out", {"highway": "footway"}, [(70, 50), (90, 50)])]

    def test_a_covered_floor_far_too_low_is_not_hidden_by_the_street_over_it(self):
        found = judged(town(FLAT_GROUND, self.WAYS), GROUND, slab(30, 48, 70, 52, 195.0, owner="walk/subway"))
        self.assertTrue(of(found, "tunnel", "evidence"))

    def test_one_that_is_right_is_clean(self):
        ramps = [slab(30, 48, 38, 52, 200.0, 197.0, "walk/subway"), slab(38, 48, 62, 52, 197.0, owner="walk/subway"), slab(62, 48, 70, 52, 197.0, 200.0, "walk/subway")]
        over = [slab(0, 0, 30, 100, 200.0), slab(70, 0, 100, 100, 200.0), slab(38, 0, 62, 100, 200.0)]
        self.assertEqual(of(judged(town(FLAT_GROUND, self.WAYS), *over, *ramps), "tunnel", "step"), [])

    def test_a_passage_through_a_house_is_not_on_the_railway_in_the_tunnel_under_it(self):
        ways = [(k, {"highway": "footway", "tunnel": "building_passage"} if k == "tunnel" else t, p) for k, t, p in self.WAYS]
        self.assertEqual(of(judged(town(FLAT_GROUND, ways), GROUND, slab(45, 0, 55, 100, 170.0, owner="rail/1")), "tunnel"), [])

    def test_a_lower_layer_in_the_open_is_a_walk_under_a_bridge(self):
        walk = lambda **t: expect.below({"highway": "footway", **t})
        self.assertIsNone(walk(layer="-1"))
        self.assertIsNone(walk(layer="-1", tunnel="building_passage", level="0"))
        for t in ({"layer": "-1", "tunnel": "yes"}, {"layer": "-1", "covered": "yes"}, {"level": "-1"}, {"tunnel": "yes"}):
            self.assertEqual(walk(**t), "flat", t)

    def test_a_tunnel_that_lies_on_the_street_has_no_floor_of_its_own(self):
        street = lambda x0, x1: slab(x0, 0, x1, 100, 199.0, owner="road/w1")
        for x0, x1, told in ((40, 60, True), (30, 31.5, False)):  # (the second is a mouth on the street)
            found = judged(town(FLAT_GROUND, self.WAYS), slab(0, 0, x0, 100, 199.0), slab(x1, 0, 100, 100, 199.0), street(x0, x1))
            self.assertEqual(any("no floor of its own" in p.detail for p in of(found, "tunnel", "support")), told)
            self.assertFalse([p for p in of(found, "tunnel", "support") if any(c.isdigit() for c in p.detail)])  # (the report would take a way's number for a size)
        found = judged(town(FLAT_GROUND, self.WAYS), GROUND, slab(30, 48, 70, 52, 197.0, owner="road/w1"))
        self.assertFalse(any("no floor of its own" in p.detail for p in of(found, "tunnel")))  # (in the street's own tunnel)

    def test_a_floor_is_covered_only_where_there_is_room_to_walk_under_what_is_over_it(self):
        for over, on in ((1.0, 200.0), (1.7, 200.0), (1.9, 198.1)):   # (the first two: a kerb, a wall's top, a culvert)
            q = GROUND + slab(20, 40, 80, 60, 200.0 - over, owner="land/1")
            mesh = Mesh(np.array([t for t, _ in q], float), [o for _, o in q])
            got = expect.ride(mesh, shapely.LineString([(30, 50), (70, 50)]), lambda p: (200.0, 0.0), 0.0, 0.6, below="flat")
            self.assertEqual({round(float(z), 2) for z in got[0][:, 2]}, {on}, over)

    def test_without_a_floor_of_its_own_it_is_on_what_is_there(self):
        mesh = Mesh(np.array([t for t, _ in GROUND], float), [o for _, o in GROUND])
        got = expect.ride(mesh, shapely.LineString([(30, 50), (70, 50)]), lambda p: (197.0, 0.0), 0.0, 0.6, below="flat")
        self.assertEqual(set(got[0][:, 2]), {200.0})
        self.assertTrue(got[1])


class UnderCover(unittest.TestCase):
    """LiDAR has the roof, not the floor, of what is below ground, whatever floors the map gives it."""

    def test_a_flight_mapped_on_the_ground_floor_that_joins_a_floor_below(self):
        ways = [("hall", FLAT, [(30, 50), (70, 50)]), ("west", UP, [(30, 50), (22, 50)]), ("east", {"highway": "steps", "level": "0", "incline": "up"}, [(70, 50), (78, 50)]), *OUT]
        found = judged(town(FLAT_GROUND, ways), GROUND_OUT, slab(30, 48, 70, 52, 196.0, owner="walk/subway"), slab(22, 48, 30, 52, 200.0, 196.0, "walk/west"), slab(70, 48, 78, 52, 196.0, 200.0, "walk/east"))
        for way in ("hall", "west", "east"):
            self.assertEqual(of(found, way), [])

    def test_a_flight_in_the_open_is_still_read(self):
        ways = [("west", {"highway": "steps"}, [(30, 50), (22, 50)])]
        found = judged(town(FLAT_GROUND, ways), slab(0, 0, 100, 100, 198.0))
        self.assertTrue(of(found, "west", "evidence"))

    def test_a_path_under_a_bridge_leaves_the_flight_it_joins_in_the_open(self):
        ways = [("west", {"highway": "steps"}, [(30, 50), (22, 50)]), ("under", {"highway": "footway", "layer": "-1"}, [(30, 50), (50, 50)])]
        found = judged(town(FLAT_GROUND, ways), slab(0, 0, 100, 100, 199.0))
        self.assertTrue(of(found, "west", "evidence"))


class Steps(unittest.TestCase):
    """A count of steps says how high a flight climbs only where its steps could be walked."""

    def flights(self, count, floor=196.0):
        ways = [("hall", FLAT, [(30, 50), (70, 50)]), *((k, {**UP, "step_count": str(count)}, p) for k, p in (("west", [(30, 50), (22, 50)]), ("east", [(70, 50), (78, 50)]))), *OUT]
        return judged(town(FLAT_GROUND, ways), GROUND_OUT, slab(30, 48, 70, 52, floor, owner="walk/subway"), slab(22, 48, 30, 52, 200.0, floor, "walk/west"), slab(70, 48, 78, 52, floor, 200.0, "walk/east"))

    def test_a_count_that_no_tread_allows_condemns_nothing(self):
        self.assertEqual(of(self.flights(60), "hall"), [])  # (treads of 0.13 m on 8 m)

    def test_a_long_flight_with_landings_climbs_no_more_than_its_steps(self):
        up = lambda n, m: expect.climb({"id": "OSM/w1", "tags": {**UP, "step_count": str(n)}, "pts": np.array([[0.0, 0], [m, 0]])})
        self.assertAlmostEqual(up(35, 25.1), 35 * expect.STEP_RISE)   # (treads of 0.72 m, landings shared out)
        self.assertAlmostEqual(up(3, 5.8), 3 * expect.STEP_RISE)
        self.assertAlmostEqual(up(56, 9.3), 9.3 * expect.STAIR_SLOPE)  # (0.17 m: two flights counted as one)
        self.assertAlmostEqual(up(25, 8.0), 25 * expect.STEP_RISE)

    def test_a_count_that_can_be_is_held_to(self):
        self.assertEqual(of(self.flights(25), "hall"), [])
        self.assertTrue(of(self.flights(25, 197.8), "hall", "evidence"))
        self.assertTrue(of(self.flights(25, 194.2), "hall", "evidence"))


class Surveyed(unittest.TestCase):
    """Where the survey has the edge of a pavement on the floor below, that is how high the floor is."""

    def hall(self, floor, sort="2", level=-1):
        ways = [("hall", FLAT, [(30, 50), (70, 50)]), ("west", UP, [(30, 50), (22, 50)]), ("east", UP, [(70, 50), (78, 50)]), *OUT]
        data = town(FLAT_GROUND, ways, lines=[("transport edge", sort, level, (30, 52, 70, 52, 197.2, 197.2))])
        return of(judged(data, GROUND_OUT, slab(30, 48, 70, 52, floor, owner="walk/subway"), slab(22, 48, 30, 52, 200.0, floor, "walk/west"), slab(70, 48, 78, 52, floor, 200.0, "walk/east")), "hall", "evidence")

    def test_a_floor_off_its_surveyed_edge_is_told(self):
        self.assertTrue(self.hall(196.0))
        self.assertEqual(self.hall(197.2), [])

    def test_an_edge_of_another_floor_or_of_no_floor_says_nothing(self):
        self.assertEqual(self.hall(196.0, level=0), [])
        self.assertEqual(self.hall(196.0, sort="7"), [])


class Blame(unittest.TestCase):
    """A way with no floor of its own does not make the street over it wrong."""
    DATA = lambda self: town(FLAT_GROUND, [("s", {"highway": "residential"}, [(0, 50), (100, 50)]), ("walk", FLAT, [(50, 20), (50, 80)]), ("n", UP, [(50, 20), (50, 12)]), ("m", UP, [(50, 80), (50, 88)]),
                                           ("nout", {"highway": "footway"}, [(50, 12), (50, 2)]), ("mout", {"highway": "footway"}, [(50, 88), (50, 98)])])

    def test_an_underpass_that_is_not_drawn_is_the_fault_and_not_the_street(self):
        found = judged(self.DATA(), GROUND)
        self.assertEqual(of(found, "s"), [])
        self.assertTrue(of(found, "walk", "order"))

    def test_a_street_that_is_wrong_is_not_excused_by_a_walk_that_is_wrong_too(self):
        found = judged(self.DATA(), slab(0, 0, 100, 100, 190.0))
        self.assertTrue(of(found, "walk", "evidence") and of(found, "s", "evidence"))
        self.assertTrue(of(found, "s", "order"))
        self.assertEqual(of(found, "walk", "order"), [])

    def test_a_street_that_is_itself_wrong_there_is_told(self):
        low = slab(0, 0, 100, 100, 197.0)
        found = judged(self.DATA(), low)
        self.assertTrue(of(found, "s", "order"))


class Heights(unittest.TestCase):
    """"Nothing gives its height" is not said of a walk that the build has given a floor."""

    def label(self, *walks):
        data = town(FLAT_GROUND, [("s", {"highway": "residential"}, [(0, 50), (100, 50)]), ("walk", FLAT, [(50, 20), (50, 80)])])
        r = types.SimpleNamespace(mesh=types.SimpleNamespace(t=np.zeros((1, 3, 3))), walks=walks, unheighted=[{"way": "OSM/walk", "m": 12.0, "why": "nothing gives its height", "at": [50.0, 50.0]}])
        rep = area.report(data, BOX, r, {"routes": {}}, [])
        return [f["route"] for f in rep["features"] if f["status"] == "solid under a deck"]

    def test_one_the_underpass_solve_has_a_floor_for(self):
        part = lambda i: types.SimpleNamespace(id=i)
        self.assertEqual(self.label(types.SimpleNamespace(steps=False, parts=[part("OSM/walk")], id="p")), [])
        self.assertEqual(self.label(types.SimpleNamespace(steps=True, parts=[], id="OSM/walk")), [])

    def test_one_it_has_none_for_is_told(self):
        self.assertEqual(self.label(), ["OSM/walk"])
        self.assertEqual(self.label(types.SimpleNamespace(steps=False, parts=[types.SimpleNamespace(id="OSM/other")], id="p")), ["OSM/walk"])


class Trams(unittest.TestCase):
    """A way that only trams may use needs a tram's room (3.8 m), not a lorry's (4.2 m)."""

    def room(self, over, tags, tram=True):
        way = {"highway": "service", "tunnel": "yes", "layer": "-1", **tags}
        ways = [("in", {"highway": "service"}, [(0, 50), (20, 50)]), ("w", way, [(20, 50), (80, 50)]), ("on", {"highway": "service"}, [(80, 50), (100, 50)]), *([("t", {"railway": "tram", "tunnel": "yes", "layer": "-1"}, [(20, 50.5), (80, 50.5)])] if tram else [])]
        roof = [((a, c, b), o) for (a, b, c), o in slab(30, 40, 70, 60, 200.0 + over, owner="deck/road")]
        return of(judged(town(FLAT_GROUND, ways), GROUND, roof, slab(30, 40, 70, 60, 201.0 + over, owner="road/up")), "w", "clearance")

    def test_a_trams_own_way_is_asked_a_trams_room(self):
        self.assertEqual(self.room(4.0, {"vehicle": "no"}), [])
        self.assertTrue(self.room(3.6, {"vehicle": "no"}))

    def test_any_other_way_is_asked_a_lorrys(self):
        for tags in ({}, {"access": "private"}, {"vehicle": "no", "bus": "yes"}, {"vehicle": "private"}):
            self.assertTrue(self.room(4.0, tags), tags)
        self.assertTrue(self.room(4.0, {"vehicle": "no"}, tram=False))


if __name__ == "__main__":
    unittest.main()
