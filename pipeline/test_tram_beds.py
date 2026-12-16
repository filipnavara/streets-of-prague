"""What a tram's tracks lie in: a bed only where the technical map has one, its surface from the photographs."""

import unittest

import numpy as np

import layers
import tram_beds

SIZE = 64.0  # m, a small tile
PX = 256     # photo pixels across it (0.25 m)


def square(x0, y0, x1, y1):
    return [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]


def tile(trambed=None):
    return {"i": 0, "j": 0, "box": [0.0, 0.0, SIZE, SIZE],
            "roads": {"road": [square(0, 20, SIZE, 44)], **({"trambed": trambed} if trambed else {})},
            "areas": {}, "rails": [{"kind": "tram", "pts": [[0, 32], [SIZE, 32]]}]}


def photo(bed, street):
    """A photograph with the strip along the track coloured `bed` and the rest `street`."""
    rgb = np.empty((PX, PX, 3), np.float32)
    rgb[:] = street
    rows = slice(int((SIZE - 34) / 0.25), int((SIZE - 30) / 0.25))  # y 30..34 m, image rows from the top
    rgb[rows] = bed
    return lambda t, kind: rgb if kind == "rgb" else None


ASPHALT = (0.25, 0.25, 0.26)
BALLAST = (0.55, 0.47, 0.38)  # warmer and lighter


class TileBedsTests(unittest.TestCase):
    def test_ballast_only_where_the_map_has_a_bed(self):
        # The whole strip looks like ballast, but only its west half is a bed in the map:
        # the east half is tracks let into the street (granite paving looks warm too).
        got = tram_beds.tile_beds(tile(trambed=[square(0, 30, 32, 34)]), photo(BALLAST, ASPHALT))
        gravel = sum(np.ptp(np.array(r[0])[:, 0]) for r in got.get("bed_gravel", []))
        self.assertGreater(gravel, 20)
        xs = [x for r in got["bed_gravel"] for x, _ in r[0]]
        self.assertLessEqual(max(xs), 40)

    def test_bed_like_the_street_is_the_streets_paving(self):
        got = tram_beds.tile_beds(tile(trambed=[square(0, 30, SIZE, 34)]), photo(ASPHALT, ASPHALT))
        self.assertNotIn("bed_gravel", got)
        self.assertNotIn("bed_grass", got)

    def test_no_bed_in_the_map_no_bed(self):
        self.assertEqual(tram_beds.tile_beds(tile(), photo(BALLAST, ASPHALT)), {})

    def test_bed_edges_make_a_bed(self):
        t = tile()
        kerbs = np.array([tram_beds.LineString([(0, 30.5), (SIZE, 30.5)]),
                          tram_beds.LineString([(0, 33.5), (SIZE, 33.5)])], dtype=object)
        got = tram_beds.tile_beds(t, photo(BALLAST, ASPHALT), kerbs)
        self.assertIn("bed_gravel", got)
        self.assertIn("trambed", got)  # a new bed, for the game's lanes and kerbs


    def test_a_car_road_across_a_bed_is_asphalt(self):
        t = tile(trambed=[square(0, 30, SIZE, 34)])
        t["drive"] = [{"hw": "primary", "lanes": 2, "pts": [[32, 0], [32, SIZE]]}]
        got = tram_beds.tile_beds(t, photo(BALLAST, ASPHALT))
        xs = [x for r in got["bed_gravel"] for x, _ in r[0]]
        self.assertFalse(any(28.5 < x < 35.5 for x in xs))  # the road's 6.4 m and its gutters
        g = tram_beds.shapely.union_all(tram_beds._polys(got["bed_gravel"]))
        self.assertFalse(g.contains(tram_beds.shapely.Point(32, 32)))


class MergeBedsTests(unittest.TestCase):
    def test_tile_with_a_bed_says_what_it_is_made_of(self):
        t = {"roads": {"trambed": [["a"]]}}
        layers.merge_beds(t, {"trambed": [["b"]], "bed_gravel": [["g"]], "raised_grass": [["r"]]})
        self.assertEqual(t["roads"]["trambed"], [["a"], ["b"]])
        self.assertEqual(t["roads"]["bed_gravel"], [["g"]])
        self.assertEqual(t["roads"]["bed_grass"], [])  # asphalt, not "from before, all ballast"
        self.assertEqual(t["roads"]["raised_grass"], [["r"]])

    def test_tile_without_beds_is_left_alone(self):
        t = {"roads": {"road": [["x"]]}}
        layers.merge_beds(t, None)
        self.assertEqual(t["roads"], {"road": [["x"]]})


if __name__ == "__main__":
    unittest.main()
