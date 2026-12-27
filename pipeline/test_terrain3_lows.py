"""Streets mapped below ground with no tunnel, covered or indoor tag: what is over them
(`corridors.lows`), and how they are solved. Places by hand; nothing here is a place in Prague."""
import unittest

import numpy as np
import shapely

import test_terrain3_build as T
from terrain3 import corridors as C
from terrain3.build import restrict, solve_window
from terrain3.oracle import Mesh

BOX, BOXED = T.BOX, T.BOXED
ROAD = {"highway": "service"}
LOW = {**ROAD, "layer": "-1"}


def solved(data, way):
    """The window solved, and the profiles of a way."""
    r = solve_window(data, BOX, T.quiet)
    return r, [p for p in r.profiles if f"OSM/{way}" in p.c.sources]


def metres(data, way):
    """How much of a way is each thing `lows` tells."""
    return {k: round(sum(b - a for a, b in v), 1) for k, v in C.lows(data)[f"OSM/{way}"].items()}


def roof(r, x, y):
    """How far over the lowest surface at a place the highest is."""
    z = [h for h, _ in Mesh(np.array(r.mesh.t), list(r.mesh.owner)).heights(x + 0.03, y + 0.03)]
    return max(z) - min(z)


def cover_of(data, way):
    """`Cover` of a window, and the corridor a way is on."""
    return C.Cover(data, C.Areas(data), C.matched(data), C.Lidar(data["lidar"])), next(c for c in C.routes(data)[0] if f"OSM/{way}" in c.sources)


FOOT = {"highway": "footway", "bridge": "yes", "layer": "1"}
flat = lambda x, y: np.full_like(x, 200.0)


class Lows(unittest.TestCase):
    def underpass(self, **tags):
        """A street on the ground's level at 200 goes on below a deck at 205 (x from 40), and
        ends there. LiDAR has the deck's top; the survey files its paving and its edges at the
        ground's level. Two bridges of the map's cross on it."""
        z = lambda x, y: np.where(x > 40, 205.0, 200.0)
        up = {"highway": "service", "bridge": "yes", "layer": "1"}
        return T.town(z, [("in", ROAD, [(0, 50), (38, 50)]), ("low", {**ROAD, **tags}, [(38, 50), (85, 50)]), ("a", up, [(46, 0), (46, 100)]), ("b", up, [(70, 0), (70, 100)])],
                      [("road", 0, BOXED(0, 40)), ("road", 0, BOXED(40, 100, 0, 100))],
                      [("transport edge", "1", 0, (41, y, 95, y, 205.0)) for y in (47, 53)] + [("transport edge", "1", 0, (2, y, 38, y, 200.0)) for y in (47, 53)])

    def test_an_underpass_does_not_take_the_edges_of_the_deck_over_it(self):
        for tags in ({"layer": "-1"}, {"level": "-1"}):
            data = self.underpass(**tags)
            r, on = solved(data, "low")
            self.assertTrue(on)
            for p in on:
                s = p.c.s
                self.assertLess(np.abs(p.running(s) - 200).max(), 0.6, tags)
                self.assertFalse([o for o in p.c.seen if o[2] > 203], tags)
            self.assertTrue(any((p.c.support == "covered").any() for p in on), tags)
            self.assertNotIn("OSM/low", " ".join(r.status))
            # (Under both bridges, between them, and on to its end: LiDAR has the deck there.)
            m = metres(data, "low")
            self.assertGreater(m["covered"], 35)
            self.assertGreater(m["unsaid"], 10)
            self.assertIn("solved as covered", r.ledger["OSM/low"])
            # (LiDAR has the deck over what no bridge is over: a roof there too.)
            self.assertLess(m["bared"], 3)
            self.assertGreater(roof(r, 55, 50), 4)
            self.assertGreater(roof(r, 80, 50), 4)
            # (Something 1 m high on the deck is no gap in it.)
            data["lidar"]["z"][:, 79:81] += 1
            self.assertEqual([metres(data, "low")[k] for k in ("covered", "bared")], [m["covered"], m["bared"]])

    def aisle(self, kind="road", **over):
        """A street and an aisle off it mapped at layer -1 to a dead end, on one lot at 200 that
        rises to the aisle's end. What is beside it is 1.5 m higher."""
        z = lambda x, y: np.where((x > 62) & (y > 55), 201.5, 200.0 + 0.02 * np.maximum(y - 40, 0))
        return T.town(z, [("street", ROAD, [(0, 40), (50, 40), (100, 40)]), ("low", LOW, [(50, 40), (50, 85)]), *over.get("ways", ())],
                      [("road", 0, BOXED(0, 100, 30, 48)), (kind, 0, BOXED(40, 60, 48, 95)), *over.get("areas", ())])

    def test_an_open_aisle_at_layer_1_below_is_a_street_as_any(self):
        data = self.aisle()
        self.assertEqual(metres(data, "low"), {"over": 0, "deck": 0, "open": 45.0, "unsaid": 0, "covered": 0, "bared": 0})
        r, on = solved(data, "low")
        self.assertEqual([p.c.status for p in on], [""])
        self.assertEqual(set(on[0].c.support), {"ground"})
        self.assertGreater(sum(o[4] == "ipr_lidar" for o in on[0].c.seen), 15)
        self.assertLess(np.abs(on[0].running(np.array([5.0, 25, 40])) - [200.1, 200.5, 200.8]).max(), 0.1)
        self.assertNotIn("OSM/low", r.status)
        self.assertIn("45 m in the open", r.ledger["OSM/low"])

    def test_open_ground_over_a_garage_is_not_its_floor(self):
        """Nothing mapped over it, LiDAR and the paving are the square's: never read as the
        street's, nor drawn under a roof on the layer alone. As it was, and told."""
        # Off a street's node, under a square, a lawn, or what the survey has nothing for.
        for kind in ("pavement", "green", "median"):
            m = metres(self.aisle(kind), "low")
            self.assertLess(m["open"], 10, kind)  # (to the edge of the street's own carriageway)
            self.assertGreater(m["unsaid"], 35, kind)
            # (Nor is the garage's own floor, where the survey has it, the ground's.)
            self.assertLess(metres(self.aisle(kind, areas=[("road", -1, BOXED(40, 60, 48, 95))]), "low")["open"], 10, kind)
            self.assertEqual(m["covered"], 0, kind)
        # Under a car park at the street's level, down a ramp: LiDAR has a step at its portal.
        ramp = lambda x, y: np.where((np.abs(x - 50) < 4) & (y > 40) & (y < 65), 200 - 0.12 * np.maximum(y - 40, 0), 200.0)
        data = T.town(ramp, [("street", ROAD, [(0, 40), (50, 40), (100, 40)]), ("low", LOW, [(50, 40), (50, 95)])], [("road", 0, BOXED(0, 100, 30, 100))])
        low = C.lows(data)["OSM/low"]
        self.assertLess(low["open"][-1][1], 26)
        self.assertGreater(metres(data, "low")["unsaid"], 28)
        r, on = solved(data, "low")
        self.assertFalse(T.lidar_seen(r, "OSM/low", shapely.box(45, 68, 55, 96)))
        self.assertIn("nothing to say which", r.ledger["OSM/low"])
        # Its aisles meet no street in the open: another way below ground, or a tunnel, only.
        for tags in ({"layer": "-1", **ROAD}, {**ROAD, "tunnel": "yes", "layer": "-1"}):
            data = T.town(flat, [("low", LOW, [(50, 40), (50, 95)]), ("other", tags, [(20, 40), (50, 40), (80, 40)]), ("street", ROAD, [(0, 20), (100, 20)])], [("road", 0, BOXED(0, 100, 0, 100))])
            self.assertEqual(metres(data, "low")["open"], 0)
            self.assertEqual(metres(data, "low")["covered"], 0)

    def test_a_street_partly_under_a_building_is_covered_there_and_open_beside_it(self):
        z = lambda x, y: np.where((x > 45) & (x < 75), 207.0, 200.0)
        data = T.town(z, [("in", ROAD, [(0, 50), (15, 50)]), ("low", LOW, [(15, 50), (95, 50)]), ("out", ROAD, [(95, 50), (100, 50)])],
                      [("road", 0, BOXED(0, 100)), ("building", 0, BOXED(45, 75, 30, 70))])
        low = C.lows(data)["OSM/low"]
        for k, want in (("open", [(0, 30), (60, 80)]), ("over", [(30, 60)]), ("covered", [(30, 60)])):
            self.assertEqual(len(low[k]), len(want), k)
            self.assertLess(np.abs(np.array(low[k]) - want).max(), 3.0, k)
        r, on = solved(data, "low")
        where = lambda state: shapely.union_all([shapely.MultiPoint(p.c.at(p.c.s)[p.c.support == state]) for p in on if (p.c.support == state).any()]).bounds
        self.assertGreater(where("covered")[0], 40)
        self.assertLess(where("covered")[2], 80)
        self.assertTrue(T.lidar_seen(r, "OSM/low", shapely.box(18, 45, 40, 55)))
        self.assertTrue(T.lidar_seen(r, "OSM/low", shapely.box(80, 45, 94, 55)))
        self.assertFalse(T.lidar_seen(r, "OSM/low", shapely.box(45, 45, 75, 55)))
        self.assertLess(max(np.abs(p.running(p.c.s) - 200).max() for p in on), 0.2)

    def test_a_way_the_map_has_in_a_tunnel_is_as_it_was(self):
        data = self.underpass(tunnel="yes", layer="-1")
        self.assertEqual(C.lows(data), {})
        found, ledger = C.routes(data)
        c = next(c for c in found if "OSM/low" in c.sources)
        self.assertEqual([(round(a), round(b), k) for a, b, k in c.gaps], [(38, 85, "covered")])
        self.assertEqual(ledger["OSM/low"], "solved")

    def test_a_higher_way_is_over_it_only_where_no_node_joins_them(self):
        """A way at a higher layer that crosses it is over it; at a node of both they meet on
        one level, whatever their layers."""
        for tags in ({"highway": "service"}, {"highway": "residential", "layer": "1"}, {"highway": "footway"}):
            over = metres(self.aisle(ways=[("x", tags, [(20, 60), (80, 60)])]), "low")["over"]
            self.assertGreater(over, 1.9, tags)
            data = self.aisle()
            data["ways"][1]["pts"] = np.array([[50.0, 40], [50, 60], [50, 85]])
            data["ways"].append({"id": "OSM/x", "tags": tags, "pts": np.array([[20.0, 60], [50, 60], [80, 60]])})
            self.assertEqual(metres(data, "low")["over"], 0, tags)
        # (Nor is a way as low as it is, or lower: a subway line far under it.)
        for tags in ({"highway": "service", "layer": "-1"}, {"railway": "rail", "layer": "-5", "tunnel": "yes"}):
            self.assertEqual(metres(self.aisle(ways=[("x", tags, [(20, 60), (80, 60)])]), "low")["over"], 0, tags)

    def test_a_footbridge_over_an_open_street_does_not_make_it_a_tunnel(self):
        data = self.aisle(ways=[("x", {"highway": "footway", "bridge": "yes", "layer": "1"}, [(20, 60), (80, 60)])])
        m = metres(data, "low")
        self.assertEqual((m["covered"], m["unsaid"]), (0, 0))
        self.assertGreater(m["over"], 2)
        # (A storey up past it, LiDAR has something else: not the same street.)
        z = data["lidar"]["z"]
        z[60:, 40:60] += 2.6
        self.assertGreater(metres(data, "low")["unsaid"], 15)

    def test_openness_goes_on_from_one_way_below_ground_to_the_next(self):
        data = T.town(flat, [("street", ROAD, [(0, 50), (20, 50)]), ("a", LOW, [(20, 50), (50, 50)]), ("low", LOW, [(50, 50), (80, 50)])], [("road", 0, BOXED(0, 100))])
        self.assertEqual(metres(data, "low")["open"], 30)
        # (A tunnel that begins at its end has its portal there: the open street is not under its roof.)
        bore = {**data, "ways": data["ways"] + [{"id": "OSM/bore", "tags": {**LOW, "tunnel": "yes"}, "pts": np.array([[80.0, 50], [95, 50]])}]}
        cover = C.Cover(bore, C.Areas(bore), C.matched(bore), C.Lidar(bore["lidar"]))
        c = next(c for c in C.routes(bore)[0] if "OSM/low" in c.sources)
        self.assertEqual(cover.at(c, [[40, 50], [79, 50], [81, 50], [94, 50]]).tolist(), [False, False, True, True])
        data["ways"] = data["ways"][1:]
        self.assertEqual(metres(data, "low")["open"], 0)

    def gateway(self, a=30, b=44, yard=("road", 0, BOXED(44, 100, 30, 70)), out=()):
        """A street, a way at layer -1 through a house (x from `a` to `b`), and what is behind it
        at the street's level, to a dead end."""
        z = lambda x, y: np.where((x >= a) & (x <= b), 212.0, 200.0)
        return T.town(z, [("in", ROAD, [(0, 50), (15, 50)]), ("low", LOW, [(15, 50), (85, 50)]), *out],
                      [("road", 0, BOXED(0, a, 30, 70)), ("building", 0, BOXED(a, b, 20, 80))] + ([yard] if yard else []))

    def test_no_roof_is_drawn_on_a_yard_behind_a_house(self):
        """However long the passage, whatever the survey has the yard as, and wherever the way
        ends: LiDAR is on the street's level there, so nothing shows a roof."""
        yards = (("road", 0, BOXED(44, 100, 30, 70)), ("pavement", 0, BOXED(44, 100, 30, 70)), None)
        for data in [self.gateway(yard=y) for y in yards] + [self.gateway(out=[("out", ROAD, [(85, 50), (100, 50)])])]:
            low = C.lows(data)["OSM/low"]
            self.assertEqual(len(low["covered"]), 1)
            # (Past more of a house than a height is read over, only a street in the open there opens it.)
            self.assertEqual(any(b > 40 and a < 60 for a, b in low["open"]), len(data["ways"]) > 2)
            self.assertLess(np.abs(np.array(low["covered"][0]) - (15, 29)).max(), 1.1)
            r, on = solved(data, "low")
            self.assertGreater(roof(r, 37, 50), 4)
            for x in (50, 60, 70, 80):
                self.assertLess(roof(r, x, 50), 0.1, x)
            self.assertLess(max(np.abs(p.running(p.c.s) - 200).max() for p in on), 0.2)
        # Two houses, and a yard between them.
        data = self.gateway(20, 34, ("building", 0, BOXED(66, 80, 20, 80)), [("out", ROAD, [(85, 50), (100, 50)])])
        r, _ = solved(data, "low")
        self.assertEqual(len(C.lows(data)["OSM/low"]["covered"]), 2)
        for x in (42, 50, 58):
            self.assertLess(roof(r, x, 50), 0.1, x)

    def test_a_way_cut_at_the_windows_edge_is_told_as_the_whole_one_is(self):
        data = self.gateway(yard=None, out=[("out", ROAD, [(85, 50), (100, 50)])])
        whole, part = (C.lows(d)["OSM/low"]["covered"] for d in (data, restrict(data, (0, 0, 80, 100))))
        self.assertEqual((len(whole), len(part)), (1, 1))
        self.assertLess(np.abs(np.array(whole[0]) - part[0]).max(), 1.1)

    def test_an_open_ramp_down_to_a_house_has_no_roof(self):
        """All of it nearer the house than a height is read: it goes down to the house by the
        heights of its ends, in the open."""
        z = lambda x, y: np.where((x >= 26) & (x < 60) & (np.abs(y - 50) < 10), 208.0, np.where((np.abs(y - 50) < 2.6) & (x < 26), 200 - 0.12 * np.clip(x - 15, 0, 11), 200.0))
        data = T.town(z, [("in", ROAD, [(0, 50), (15, 50)]), ("low", LOW, [(15, 50), (55, 50)])], [("road", 0, BOXED(0, 15)), ("building", 0, BOXED(26, 60, 40, 60))])
        m = metres(data, "low")
        self.assertGreater(m["bared"], 9)
        r, _ = solved(data, "low")
        self.assertLess(roof(r, 20, 50), 0.1)
        self.assertGreater(roof(r, 40, 50), 4)
        self.assertIn("with no roof drawn", r.ledger["OSM/low"])

    def test_footbridges_over_a_cut_make_no_tunnel_of_it(self):
        """Not between two of them, nor where one crosses at a slant, on more of the street than it is wide."""
        cut = [("road", 0, BOXED(0, 15)), ("road", 0, BOXED(85, 100))]
        for over in ([("a", FOOT, [(25, 20), (25, 80)]), ("b", FOOT, [(75, 20), (75, 80)])], [("a", FOOT, [(15, 44), (40, 57)])]):
            data = T.town(flat, [("in", ROAD, [(0, 50), (15, 50)]), ("low", LOW, [(15, 50), (85, 50)]), ("out", ROAD, [(85, 50), (100, 50)]), *over], cut)
            m = metres(data, "low")
            self.assertGreater(m["over"], 5)
            self.assertEqual(m["covered"], 0)
        # (A street's bridge does, where it is.)
        data = T.town(flat, [("in", ROAD, [(0, 50), (15, 50)]), ("low", LOW, [(15, 50), (85, 50)]), ("a", {**ROAD, "bridge": "yes", "layer": "1"}, [(25, 20), (25, 80)])], cut)
        m = metres(data, "low")
        self.assertLess(abs(m["covered"] - m["bared"] - 7), 2.5)

    def test_lidar_is_not_read_under_another_streets_tunnel_beside_a_partly_open_way(self):
        """A tunnel at its layer 3.5 m beside it: whether or not something is over the way further on."""
        for house in ((), [("building", 0, BOXED(80, 82, 40, 60))]):
            data = T.town(flat, [("in", ROAD, [(0, 50), (15, 50)]), ("low", LOW, [(15, 50), (85, 50)]), ("out", ROAD, [(85, 50), (100, 50)]), ("bore", {**LOW, "tunnel": "yes"}, [(35, 53.5), (70, 53.5)]),
                                 ("b1", ROAD, [(0, 60), (35, 53.5)]), ("b2", ROAD, [(70, 53.5), (100, 60)])], [("road", 0, BOXED(0, 100, 40, 70)), *house])
            cover, c = cover_of(data, "low")
            self.assertEqual(cover.at(c, [[25, 50], [45, 50], [60, 50], [76, 50]]).tolist(), [False, True, True, False])

    def test_a_garage_under_a_mapped_square_is_under_it(self):
        """The whole of it, though the survey has the square as carriageway. Not where the way comes onto it at a node."""
        square = [(30, 20), (95, 20), (95, 80), (30, 80), (30, 20)]
        for tags in ({"highway": "pedestrian", "area": "yes"}, {"highway": "service", "area": "yes", "layer": "1"}):
            data = T.town(flat, [("st", ROAD, [(0, 50), (15, 50), (15, 0)]), ("low", LOW, [(15, 50), (85, 50)]), ("sq", tags, square)], [("road", 0, BOXED(0, 100, 0, 100))])
            low = C.lows(data)["OSM/low"]
            self.assertLess(np.abs(np.array(low["over"]) - (15, 70)).max(), 1.1)
            self.assertEqual(len(low["over"]), 1)
            data["ways"][1]["pts"] = np.array([[15.0, 50], [30, 50], [85, 50]])
            data["ways"][2]["pts"] = np.array([*square[:4], (30, 50), square[0]], float)
            self.assertEqual(metres(data, "low")["over"], 0)

    def test_an_underpass_is_told_alike_from_either_end(self):
        """Whichever way it is drawn on the map; and in a gap between two decks, LiDAR on the street,
        it is one stretch, with no roof there."""
        data = self.underpass(layer="-1")
        there = C.lows(data)["OSM/low"]["covered"]
        data["ways"][1]["pts"] = data["ways"][1]["pts"][::-1]
        back = C.lows(data)["OSM/low"]["covered"]
        self.assertEqual((len(there), len(back)), (1, 1))
        self.assertLess(np.abs(47 - np.array(back[0])[::-1] - there[0]).max(), 1.1)
        z = lambda x, y: np.where((x > 30) & (x < 42) | (x > 50), 205.0, 200.0)
        data = T.town(z, [("in", ROAD, [(0, 50), (30, 50)]), ("low", LOW, [(30, 50), (85, 50)])], [("road", 0, BOXED(0, 30)), ("building", 0, BOXED(31, 41, 30, 70)), ("building", 0, BOXED(51, 70, 30, 70))])
        low = C.lows(data)["OSM/low"]
        self.assertEqual(len(low["covered"]), 1)
        self.assertGreater(low["covered"][0][1], 39)
        self.assertTrue(any(a < 15 < b for a, b in low["bared"]))
        r, _ = solved(data, "low")
        self.assertGreater(roof(r, 36, 50), 4)
        self.assertLess(roof(r, 46, 50), 0.1)
        self.assertGreater(roof(r, 60, 50), 4)

    def test_where_lidar_has_nothing_is_not_level_ground(self):
        data = self.aisle()
        data["lidar"]["z"][60:75, 40:60] = np.nan
        low = C.lows(data)["OSM/low"]
        self.assertLess(low["open"][-1][1], 21)
        self.assertGreater(metres(data, "low")["unsaid"], 14)

    def test_an_open_street_is_as_even_as_a_street(self):
        """Neither a step nor a slope no street climbs, each alone; nor what lies under a surveyed deck."""
        # (A bank of 30 %, 2 m wide each way: no step within a metre.)
        # (And a step along it, beside its axis.)
        for z in (lambda x, y: 200 + 0.3 * np.clip(y - 60, 0, 20), lambda x, y: np.where((x > 50.5) & (y > 60), 201.5, 200.0), lambda x, y: np.where(np.abs(y - 65) < 1, 201.0, 200.0)):
            data = self.aisle()
            y, x = np.mgrid[0:101, 0:101].astype(float)
            data["lidar"]["z"] = z(x, y)
            self.assertLess(C.lows(data)["OSM/low"]["open"][0][1], 27)
        m = metres(self.aisle(areas=[("road", 1, BOXED(20, 80, 60, 70))]), "low")
        self.assertGreater(m["deck"], 9)
        self.assertLess(m["open"], 36)

    def test_only_a_street_in_the_open_opens_one(self):
        """The street it meets is under a house at their node: nothing is shown in the open."""
        self.assertEqual(metres(self.aisle(areas=[("building", 0, BOXED(40, 49, 30, 45))]), "low")["open"], 0)

    def test_a_cover_far_from_any_open_street_is_left_as_it_was(self):
        """No height is read near enough to either end of it."""
        z = lambda x, y: np.where((x >= 50) & (x <= 64), 212.0, 200.0)
        data = T.town(z, [("in", ROAD, [(0, 50), (15, 50)]), ("low", LOW, [(15, 50), (90, 50)])], [("road", 0, BOXED(0, 15)), ("building", 0, BOXED(50, 64, 20, 80))])
        m = metres(data, "low")
        self.assertGreater(m["over"], 13)
        self.assertEqual(m["covered"], 0)

    def test_what_is_over_it(self):
        """A canopy or a mapped deck of any width beside its axis, a tramway's crossing; and by `level` where no layer is given."""
        deck = {**ROAD, "bridge": "yes", "layer": "1"}
        for way in (("x", {"highway": "footway", "covered": "yes"}, [(51, 55), (51, 80)]), ("x", FOOT, [(51, 58), (51, 75)]), ("x", deck, [(51, 58), (51, 75)]), ("x", {"railway": "tram"}, [(20, 60), (80, 60)])):
            self.assertGreater(metres(self.aisle(ways=[way]), "low")["over"], 3, way)
        self.assertEqual(metres(self.aisle(ways=[("x", {**ROAD, "level": "-2"}, [(20, 60), (80, 60)])]), "low")["over"], 0)
        self.assertGreater(C.rank({"level": "0"}), C.rank({"level": "-1"}))


if __name__ == "__main__":
    unittest.main()
