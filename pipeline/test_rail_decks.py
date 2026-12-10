"""Which deck a railway is on, and at what height (structures.own_profile, track_ends,
OnLevels.rails): the places where the decks' own heights from their tracks went wrong."""
import math
import unittest

import numpy as np
import shapely
from shapely import STRtree
from shapely.geometry import LineString, box

import structures


def street(xs, ys):
    """A street at 184 m everywhere."""
    return np.full(len(np.atleast_1d(xs)), 184.0)


class UnderTheDeckTests(unittest.TestCase):
    def test_tracks_along_under_ipr_s_deck_don_t_give_it_their_height(self):
        # (Holešovice: the railway bridge over Argentinská took a tram's ends in the street
        # under it, 184 m, under IPR's deck at 191.8 m.)
        outline = box(0, -20, 60, 20)
        trams = [LineString([(-40, 0), (100, 0)])]
        decks = {(x, y): np.array([191.8], dtype=np.float32) for x in range(0, 61) for y in range(-20, 21)}
        height = structures.own_profile(outline, street, decks, None, None, (trams, STRtree(trams)))
        np.testing.assert_allclose(height(np.array([5.0, 30.0, 55.0]), np.zeros(3)), 191.8, atol=0.01)

    def test_a_track_running_on_onto_another_bridge_has_no_end_there(self):
        # (Florenc: a railway bridge's end read the street under the viaduct the track runs on
        # onto, 188 m, 7.8 m under IPR's deck and the track's other end.)
        outline, viaduct = box(0, -5, 100, 5), box(101, -5, 300, 5)
        tracks = [LineString([(-40, 0), (300, 0)])]

        def ground(xs, ys):
            return np.where(np.asarray(xs, float) > 100, 188.0, 195.3)

        def elsewhere(pts, poly):
            return shapely.contains_xy(viaduct, pts[:, 0], pts[:, 1])
        axis, c = structures._long_axis(outline)
        self.assertIsNotNone(structures.track_ends(outline, axis, c, ground, (tracks, STRtree(tracks))))
        self.assertIsNone(structures.track_ends(outline, axis, c, ground, (tracks, STRtree(tracks)), elsewhere=elsewhere))


class TwoDecksTests(unittest.TestCase):
    def test_one_outline_over_tracks_at_two_heights_is_two_decks(self):
        # (Vysočany: the main line on IPR's deck at 213.5 m and branches crossing under it at
        # 206 m, one outline. As one piece it was a slope with IPR's faces in patches, steps
        # of up to 4 m along the branches.)
        outline = box(0, 0, 60, 100)
        main = [LineString([(10, -5), (10, 105)]), LineString([(14, -5), (14, 105)])]
        branch = [LineString([(50, -5), (30, 105)])]
        decks = {}
        for x in range(0, 61):
            for y in range(0, 101):
                decks[(x, y)] = np.array([213.5 if x < 22 else 206.0], dtype=np.float32)
        parts = [line.intersection(outline) for line in main + branch]
        split = structures.track_decks(outline, parts, decks)
        self.assertEqual(len(split), 2)
        (low, low_lines, low_h), (high, high_lines, high_h) = split
        self.assertEqual((len(low_lines), len(high_lines)), (1, 2))
        np.testing.assert_allclose(low_h(np.array([40.0, 35.0]), np.array([10.0, 90.0])), 206.0, atol=0.01)
        np.testing.assert_allclose(high_h(np.array([12.0, 12.0]), np.array([5.0, 95.0])), 213.5, atol=0.01)
        self.assertAlmostEqual(low.area + high.area, outline.area, delta=1)

    def test_tracks_at_one_height_are_one_deck(self):
        outline = box(0, 0, 60, 100)
        parts = [LineString([(10, 0), (10, 100)]), LineString([(40, 0), (40, 100)])]
        decks = {(x, y): np.array([210.0 + y / 100], dtype=np.float32) for x in range(0, 61) for y in range(0, 101)}
        self.assertIsNone(structures.track_decks(outline, parts, decks))


class RoadDeckTests(unittest.TestCase):
    def on(self, hw):
        tiles = {"0_0": [{"kind": "bridge", "level": 1, "polys": [[list(box(0, -15, 200, 15).exterior.coords)]]}]}
        ways = [{"kind": "bridge", "level": 1, "hw": hw, "pts": [[0.0, 5.0], [200.0, 5.0]]}]
        return structures.OnLevels(ways, tiles).rails("0_0", [{"kind": "rail", "pts": [[-20.0, 0.0], [220.0, 0.0]]}], kind="rail")

    def test_a_railway_along_under_a_flyover_is_not_on_it(self):
        # (Malešice: the yard's tracks along under the Štěrboholská radiála, laid on it 12 m up.)
        self.assertEqual(self.on("trunk"), [])

    def test_but_along_a_footway_on_a_deck_it_is(self):
        self.assertEqual({r["level"] for r in self.on("footway")}, {1})

    def test_trams_still_run_on_a_road_s_deck(self):
        tiles = {"0_0": [{"kind": "bridge", "level": 1, "polys": [[list(box(0, -15, 200, 15).exterior.coords)]]}]}
        ways = [{"kind": "bridge", "level": 1, "hw": "primary", "pts": [[0.0, 0.0], [200.0, 0.0]]}]
        got = structures.OnLevels(ways, tiles).rails("0_0", [{"kind": "tram", "pts": [[-20.0, 0.0], [220.0, 0.0]], "bridge": True}])
        self.assertEqual({r["level"] for r in got}, {1})


class Heights:
    """Two tiles side by side, 100 m each: the ground at 244 m, a deck at 255.8 m."""

    def __init__(self, lines):
        self.lines, self.tree = lines, STRtree(lines)

    def key(self, x, y):
        return f"{math.floor(x / 100)}_0"

    def box(self, k):
        i = int(k.split("_")[0])
        return (i * 100.0, -50.0, (i + 1) * 100.0, 50.0)

    def ground(self, x, y):
        return 244.0

    def level_height(self, k, level, x, y):
        return 255.8


class SeamTests(unittest.TestCase):
    def test_both_tiles_settle_a_track_across_their_seam_alike(self):
        # (Malešice: 48 m of a track on the deck out to one tile's edge stayed up, a loose end;
        # its 11 m on in the next tile came down. A step of 9.5 m at the seam.)
        deck = [[list(box(40, -15, 115, 15).exterior.coords)]]
        tiles = {k: [{"kind": "bridge", "level": 1, "polys": deck}] for k in ("0_0", "1_0")}
        line = LineString([(-50.0, 0.0), (250.0, 0.0)])
        on = structures.OnLevels([], tiles)
        heights = Heights([line])
        for k, (x0, x1) in (("0_0", (0, 100)), ("1_0", (100, 200))):
            mine = [{"kind": "rail", "pts": [[float(x0), 0.0], [float(x1), 0.0]]}]
            self.assertEqual(on.rails(k, mine, kind="rail", heights=heights), [], k)


if __name__ == "__main__":
    unittest.main()
