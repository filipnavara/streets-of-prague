"""osm_area.track_decks: a railway or tram bridge OSM maps only as tracks gets a deck of
its own; one with a mapped outline or on a street's bridge doesn't get a second."""
import unittest

from shapely.geometry import LineString, box

import osm_area


class TrackDecks(unittest.TestCase):
    def test_two_tram_tracks_with_no_outline_get_one_deck(self):
        # Mezi Vodami: the tram's two tracks cross the street on a beam bridge, 31 m.
        tracks = [LineString([(0, 0), (0, 31)]), LineString([(3.5, 0), (3.5, 31)])]
        decks = osm_area.track_decks(tracks, [], [])
        self.assertEqual(len(decks), 1)
        self.assertAlmostEqual(decks[0].area, 31 * (3.5 + 2 * osm_area.TRACK_DECK), delta=1)
        self.assertTrue(decks[0].contains(LineString([(1.75, 1), (1.75, 30)])))  # (between the tracks too)

    def test_a_track_under_a_mapped_outline_gets_none(self):
        tracks = [LineString([(0, 0), (0, 31)])]
        self.assertEqual(osm_area.track_decks(tracks, [box(-6, -1, 6, 32)], []), [])

    def test_a_track_on_a_streets_bridge_gets_none(self):
        # A tram on a road bridge: the street's own bridge carries it.
        tracks = [LineString([(0, 0), (0, 31)])]
        self.assertEqual(osm_area.track_decks(tracks, [], [LineString([(2, -5), (2, 40)])]), [])

    def test_only_the_uncovered_track_gets_one(self):
        tracks = [LineString([(0, 0), (0, 31)]), LineString([(100, 0), (100, 31)])]
        decks = osm_area.track_decks(tracks, [box(-6, -1, 6, 32)], [])
        self.assertEqual(len(decks), 1)
        self.assertGreater(decks[0].centroid.x, 90)


if __name__ == "__main__":
    unittest.main()
