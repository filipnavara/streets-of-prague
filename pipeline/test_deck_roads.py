"""A deck is paved as one that carries streets in every tile it's in (layers.DeckRoads)."""
import unittest

from shapely.geometry import box

import layers


class Level1:
    def edge(self, e):
        return 1


def ring(b):
    return [[list(b.exterior.coords)]]


class DeckRoadsTests(unittest.TestCase):
    """A deck cut by a tile's edge, its road all in the first tile."""

    def setUp(self):
        self.tiles = {"0_0": [{"kind": "bridge", "level": 1, "polys": ring(box(0, 0, 100, 10))}],
                      "1_0": [{"kind": "bridge", "level": 1, "polys": ring(box(100, 0, 104, 10))},
                              {"kind": "bridge", "level": 1, "polys": ring(box(150, 0, 200, 10))}]}
        self.roads = layers.DeckRoads(Level1())
        self.roads.collect({"structures": [{"kind": "bridge", "hw": "primary", "pts": [[10.0, 5.0], [90.0, 5.0]]},
                                           {"kind": "bridge", "hw": "footway", "pts": [[160.0, 5.0], [190.0, 5.0]]}]})

    def test_the_piece_next_door_is_marked(self):
        piece = [dict(self.tiles["1_0"][0])]
        self.roads.mark(1, 0, piece, self.tiles)
        self.assertTrue(piece[0].get("roads"))

    def test_another_deck_of_the_level_with_only_a_footway_is_not(self):
        other = [dict(self.tiles["1_0"][1])]
        self.roads.mark(1, 0, other, self.tiles)
        self.assertFalse(other[0].get("roads"))

    def test_not_where_the_tile_s_carriageway_covers_it(self):
        piece = [dict(self.tiles["1_0"][0])]
        self.roads.mark(1, 0, piece, self.tiles, {"road": [[list(box(99, 0, 104, 10).exterior.coords)]]})
        self.assertFalse(piece[0].get("roads"))

    def test_not_where_a_street_of_the_tile_runs_over_it(self):
        piece = [dict(self.tiles["1_0"][0])]
        self.roads.mark(1, 0, piece, self.tiles, drive=[{"pts": [[102.0, -5.0], [102.0, 15.0]]}])
        self.assertFalse(piece[0].get("roads"))


if __name__ == "__main__":
    unittest.main()
