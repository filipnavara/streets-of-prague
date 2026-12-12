"""A street the map has on the ground over one of IPR's bridges (structures.ipr_bridges)."""

import unittest

import numpy as np
from shapely.geometry import LineString, Point

import dtm_heights
import ipr_terrain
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
        # Each end at the street's height where it meets the deck, not at the trench's
        # floor past it (Strakonická's north end came down 1.4 m on one side).
        self.assertEqual(len(b["ends_h"]), 2)
        for h in b["ends_h"]:
            self.assertAlmostEqual(h, 240.0, delta=structures.IPR_JOIN)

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

    def test_ground_stays_up_under_the_deck_s_ends(self):
        # The deck rests on its abutments: the cut that drops the ground to the hollow under
        # it stops short of each end, so the ground meets the street there and no slope or
        # parapet stands across the street at the deck's end (Strakonická).
        b = structures.ipr_bridges([], {"a": street("a", [[0, -60], [0, 60]])}, trench(10, half=15.0), deck(-8, 8, -17, 17, 240.0))[0]
        shape, grown = dtm_heights.cut_shape(b)
        ys = [p[1] for p in b["pts"]]
        lo, hi = shape.bounds[1], shape.bounds[3]
        self.assertAlmostEqual(lo, min(ys) + dtm_heights.IPR_ABUTMENT, delta=0.01)
        self.assertAlmostEqual(hi, max(ys) - dtm_heights.IPR_ABUTMENT, delta=0.01)
        self.assertEqual(grown.bounds[1], lo)
        # And the LiDAR's ground under the deck doesn't sink them again (under_decks).
        keep, points = ipr_terrain.deck_ends([b], [])
        self.assertTrue(keep.contains(Point(0, min(ys) + 2)) and keep.contains(Point(4, max(ys) - 2)))
        self.assertFalse(keep.contains(Point(0, 0)))
        self.assertEqual(len(points), 2)
        # Its street meets it as any bridge's: the mesh holds its landings (tin_tiles),
        # where a cutting's deck meets the street at the terrain's own height.
        on = structures.OnLevels([{**b, "level": 1}], {})
        self.assertTrue(on.over_ipr({"pts": [[0, -60], [0, 60]]}))
        self.assertFalse(structures.OnLevels([{**b, "level": 1, "ipr": False}], {}).over_ipr({"pts": [[0, -60], [0, 60]]}))

    def test_street_over_the_map_s_own_underpass_stays_on_the_ground(self):
        # A footway's tunnel under the street, across the trench: the hollow is the map's
        # underpass, which the tunnel's levels draw (Řeporyjská, Štěrboholská spojka).
        tunnel = {"kind": "tunnel", "pts": [[-30, 0], [30, 0]]}
        got = structures.ipr_bridges([tunnel], {"a": street("a", [[0, -60], [0, 60]])}, trench(5), deck(-8, 8, -7, 7, 240.0))
        self.assertEqual(got, [])

    def test_path_between_stairwells_under_the_deck_stays_under(self):
        # A footway across the street under its deck, from one stairwell to the other: both
        # its ends are on the deck's footprint, and the paths it meets carry on down into
        # the trench (Počernická's underpass, which the map doesn't call a tunnel).
        across = {"id": "x", "hw": "footway", "width": 2.0, "pts": [[-6, 0], [6, 0]]}
        down = [{"id": f"d{k}", "hw": "footway", "width": 2.0, "pts": [[k * 6, 0], [k * 30, 0]]} for k in (-1, 1)]
        got = structures.ipr_bridges([], {"a": street("a", [[0, -60], [0, 60]])}, trench(5), deck(-8, 8, -7, 7, 240.0), (), [across, *down])
        self.assertEqual([w["hw"] for w in got], ["tertiary"])
        # A crossing on top, meeting the pavements on along the deck, goes up with it.
        pavements = [{"id": f"v{k}", "hw": "footway", "width": 2.0, "pts": [[k * 6, -30], [k * 6, 30]]} for k in (-1, 1)]
        got = structures.ipr_bridges([], {"a": street("a", [[0, -60], [0, 60]])}, trench(5), deck(-8, 8, -7, 7, 240.0), (), [across, *pavements])
        self.assertIn([[-6.0, 0.0], [6.0, 0.0]], [w["pts"] for w in got if w["hw"] == "footway"])

    def test_deck_reaches_out_to_where_the_terrain_model_is_back_up(self):
        # The LiDAR has the street back at the deck's height right past the trench, the
        # terrain model 2 m further out (its slope out of the hollow): the deck reaches to
        # the terrain model's, not ending over its slope (Poděbradská, Počernická).
        lidar = trench(5)
        model = trench(5, half=7.0)
        b = structures.ipr_bridges([], {"a": street("a", [[0, -60], [0, 60]])}, model, deck(-8, 8, -7, 7, 240.0), scan=lidar)[0]
        ys = [p[1] for p in b["pts"]]
        self.assertLessEqual(min(ys), -7)
        self.assertGreaterEqual(max(ys), 7)


if __name__ == "__main__":
    unittest.main()
