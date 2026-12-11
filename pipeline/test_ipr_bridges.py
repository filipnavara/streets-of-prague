"""A street the map has on the ground over one of IPR's bridges (structures.ipr_bridges)."""

import unittest

import numpy as np
from shapely.geometry import LineString

import structures


def street(ident, pts, width=10.0, hw="tertiary"):
    return {"id": ident, "hw": hw, "width": width, "pts": pts}


def trench(depth, half=5.0):
    # Ground at 240 m with a trench along y = 0, `depth` deep and 2 * half wide.
    return lambda xs, ys: 240.0 - depth * (np.abs(np.asarray(ys, float)) < half)


def deck(x0, x1, y0, y1, h):
    # IPR's flat faces at height h over a box, on its 1 m grid.
    return {(x, y): np.array([h]) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)}


class IprBridges(unittest.TestCase):
    def test_street_over_ipr_deck_goes_on_a_bridge(self):
        # Sekaninova over Na Slupi: the street at 240 m runs north across a trench 5 m
        # deep, IPR's deck at the street's height over it.
        got = structures.ipr_bridges([], {"a": street("a", [[0, -60], [0, 60]])}, trench(5), deck(-8, 8, -7, 7, 240.0))
        self.assertEqual(len(got), 1)
        b = got[0]
        self.assertTrue(b["cut"] and b["ipr"])
        ys = [p[1] for p in b["pts"]]
        # (From where the ground meets the deck on one side to the other.)
        self.assertLessEqual(min(ys), -5)
        self.assertGreaterEqual(max(ys), 5)
        self.assertLess(max(ys) - min(ys), 30)
        # As wide as IPR's deck (17 m), at least the street's own width.
        self.assertGreaterEqual(b["w"], 10.0)

    def test_street_under_the_deck_stays_on_the_ground(self):
        # The street in the trench, along it: IPR's deck over it is 5 m over its approaches.
        got = structures.ipr_bridges([], {"b": street("b", [[-60, 0], [60, 0]])}, trench(5, half=200.0), deck(-8, 8, -7, 7, 240.0))
        self.assertEqual(got, [])

    def test_street_already_on_a_bridge_is_left_alone(self):
        osm = [{"kind": "bridge", "pts": [[0, -20], [0, 20]]}]
        got = structures.ipr_bridges(osm, {"a": street("a", [[0, -60], [0, 60]])}, trench(5), deck(-8, 8, -7, 7, 240.0))
        self.assertEqual(got, [])

    def test_tram_along_it_and_footway_across_its_junction_go_up_with_it(self):
        # The track 2 m off the street's line; the footway on its pavement, 6 m off.
        rails = [LineString([[-2, -60], [-2, 60]])]
        path = {"id": "p", "hw": "footway", "width": 2.0, "pts": [[6, -30], [6, 30]]}
        got = structures.ipr_bridges([], {"a": street("a", [[0, -60], [0, 60]])}, trench(5), deck(-8, 8, -7, 7, 240.0),
                                     rails, [path])
        kinds = sorted(w["hw"] for w in got)
        self.assertEqual(kinds, ["footway", "tertiary", "tram"])
        foot = next(w for w in got if w["hw"] == "footway")
        self.assertEqual(foot["ends_h"], [240.0, 240.0])

    def test_street_s_other_direction_is_not_put_on_twice(self):
        streets = {"a": street("a", [[0, -60], [0, 60]]), "b": street("b", [[0, 60], [0, -60]])}
        got = structures.ipr_bridges([], streets, trench(5), deck(-8, 8, -7, 7, 240.0))
        self.assertEqual(len(got), 1)

    def test_path_down_in_the_trench_stays_under(self):
        # A path along the trench floor, under the deck: its ends never meet the deck's height.
        path = {"id": "q", "hw": "footway", "width": 2.0, "pts": [[-30, 0], [30, 0]]}
        got = structures.ipr_bridges([], {"a": street("a", [[0, -60], [0, 60]])}, trench(5), deck(-8, 8, -7, 7, 240.0), (), [path])
        self.assertNotIn("footway", [w["hw"] for w in got])


if __name__ == "__main__":
    unittest.main()
