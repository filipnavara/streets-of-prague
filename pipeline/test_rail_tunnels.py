"""The railway's tunnels as tunnel levels with their tracks on the floor (rail_tunnels,
structures.rail_tunnel_pieces, layers.tunnel_tracks)."""
import unittest

import numpy as np
from shapely.geometry import LineString, Polygon, box

import layers
import rail_tunnels
import structures


def embankment(xs, ys):
    """Vysočany's north portals: the embankment over the tunnel at 212 m out to y = 118, the
    cutting at 205.5 m beyond (the tunnel runs from y = 0 to its portal at y = 100)."""
    return np.where(np.asarray(ys) < 118, 212.0, 205.5)


def way(wid, pts, grade=(True, True), nodes=None):
    nodes = nodes or [wid * 10 + k for k in range(len(pts))]
    g = [False] * len(pts)
    g[0], g[-1] = grade
    return {"id": wid, "kind": "tunnel", "layer": -1, "mapped_layer": -1, "hw": "rail", "rail": True,
            "w": rail_tunnels.WIDTH, "pts": [list(p) for p in pts], "nodes": nodes, "grade": g, "on_ground": list(g)}


class ParseTests(unittest.TestCase):
    def test_retained_rail_bridge_is_part_of_the_same_deck_survey(self):
        source = "n1 x14.4 y50.1\nn2 x14.41 y50.1\nw4 Trailway=disused,bridge=viaduct Nn1,n2"
        self.assertFalse(rail_tunnels.parse(source)[1])
        self.assertFalse(rail_tunnels.parse(source, "tram", {4})[1])
        nodes, ways = rail_tunnels.parse(source, retained={4})
        bridge, = rail_tunnels.bridge_lines(nodes, ways, lambda x, y: (x, y))
        self.assertEqual(list(bridge.coords), [(14.4, 50.1), (14.41, 50.1)])

    OPL = "\n".join([
        "n1 x14.48 y50.10", "n2 x14.48 y50.101", "n3 x14.48 y50.102", "n4 x14.48 y50.103",
        "w10 Trailway=rail,tunnel=yes,layer=-1,name=Tunel%20%I Nn2,n3",
        "w11 Trailway=rail Nn1,n2", "w12 Trailway=rail,tunnel=building_passage Nn3,n4",
        "w13 Trailway=tram,tunnel=yes Nn3,n4",
    ])

    def test_a_tunnel_way_and_its_portals(self):
        nodes, ways = rail_tunnels.parse(self.OPL)
        self.assertEqual([w[0] for w in ways], [10, 11, 12])  # (no tram)
        got = rail_tunnels.tunnel_ways(nodes, ways, lambda lon, lat: (lon * 0, (lat - 50.1) * 111000))
        self.assertEqual(len(got), 1)  # (a passage through a station's hall is on the ground)
        (w,) = got
        self.assertEqual((w["id"], w["kind"], w["layer"], w["name"]), (10, "tunnel", -1, "Tunel I"))
        # A portal where a railway on the ground meets it (a passage through a station's hall
        # is on the ground too).
        self.assertEqual(w["grade"], [True, True])
        self.assertAlmostEqual(w["pts"][1][1] - w["pts"][0][1], 111.0, delta=0.1)

    def test_outside_the_area(self):
        nodes, ways = rail_tunnels.parse(self.OPL)
        self.assertEqual(rail_tunnels.tunnel_ways(nodes, ways, lambda lon, lat: (lon, lat), bbox=(0, 0, 1, 1)), [])

    def test_the_railway_s_bridges(self):
        nodes, ways = rail_tunnels.parse(self.OPL + "\nw14 Trailway=rail,bridge=yes Nn1,n4")
        (line,) = rail_tunnels.bridge_lines(nodes, ways, lambda lon, lat: (lon * 0, (lat - 50.1) * 111000))
        self.assertAlmostEqual(line.length, 333.0, delta=0.5)


class ExtendTests(unittest.TestCase):
    def test_carried_out_over_the_slope_to_the_cutting_s_floor(self):
        w = way(1, [(0, 0), (0, 100)])
        longer = rail_tunnels.extend([w], [LineString([(0, 100), (0, 200)])], embankment)
        self.assertAlmostEqual(longer, 18.0, delta=1.0)
        self.assertAlmostEqual(w["pts"][-1][1], 118.0, delta=1.0)
        self.assertEqual(w["grade"], [True] + [False] * (len(w["pts"]) - 2) + [True])
        self.assertEqual(len(w["nodes"]), len(w["pts"]))
        # (The open track on from the new end, for its height.)
        self.assertAlmostEqual(w["out"][-1][0][1], w["pts"][-1][1], delta=0.01)
        self.assertEqual(w["out"][-1][-1], [0.0, 200.0])

    def test_at_its_first_end_too(self):
        w = way(1, [(0, 100), (0, 0)])
        rail_tunnels.extend([w], [LineString([(0, 100), (0, 200)])], embankment)
        self.assertAlmostEqual(w["pts"][0][1], 118.0, delta=1.0)
        self.assertEqual(w["grade"][0], True)
        self.assertEqual(w["grade"][1:-1], [False] * (len(w["pts"]) - 2))

    def test_a_cutting_at_the_portal_isn_t_carried_over(self):
        w = way(1, [(0, 0), (0, 100)])
        rail_tunnels.extend([w], [LineString([(0, 100), (0, 200)])], lambda xs, ys: np.full(np.shape(xs), 205.5))
        self.assertEqual(len(w["pts"]), 2)

    def test_a_dip_before_a_hump_at_the_cutting_s_end_isn_t_its_floor(self):
        # (Vysočany's west track: 207.2 m, 209.9 m, then the cutting at 205.4 m.)
        def uneven(xs, ys):
            ys = np.asarray(ys)
            return np.where(ys < 112, 212.0, np.where(ys < 114, 206.3, np.where(ys < 117, 209.9, 205.4)))
        w = way(1, [(0, 0), (0, 100)])
        self.assertAlmostEqual(rail_tunnels.extend([w], [LineString([(0, 100), (0, 200)])], uneven), 17.0, delta=1.0)

    def test_not_out_to_a_dip_further_on(self):
        w = way(1, [(0, 0), (0, 100)])
        dip = lambda xs, ys: np.where(np.abs(np.asarray(ys) - 130) < 4, 206.0, 210.0)  # noqa: E731
        self.assertEqual(rail_tunnels.extend([w], [LineString([(0, 100), (0, 200)])], dip), 0.0)

    def test_not_onto_a_bridge(self):
        # The south portal at Vysočany is at the end of a deck over a street 2-7 m down.
        w = way(1, [(0, 0), (0, 100)])
        deck = LineString([(0, 101), (0, 160)])
        rail_tunnels.extend([w], [LineString([(0, 100), (0, 200)])], lambda xs, ys: np.where(np.asarray(ys) < 101, 212.0, 200.0), [deck])
        self.assertEqual(len(w["pts"]), 2)

    def test_carried_out_to_a_few_metres_short_of_its_bridge_it_runs_to_the_bridge(self):
        # (Libeň's longer bore: the cutting's floor 8 m before the deck over Na Žertvách.)
        w = way(1, [(0, 0), (0, 100)])
        deck = LineString([(0, 126), (0, 200)])
        rail_tunnels.extend([w], [LineString([(0, 100), (0, 200)])], embankment, [deck])
        self.assertAlmostEqual(w["pts"][-1][1], 125.0, delta=0.5)
        self.assertTrue(w["deck_end"][-1])

    def test_under_a_road_bridge_crossing_the_cutting(self):
        # (Hlavní nádraží's throat, under the magistrála: only the railway's own bridges stop it.)
        w = way(1, [(0, 0), (0, 100)])
        across = LineString([(-50, 125), (50, 125)])  # (a railway bridge crossing over, not this track's)
        rail_tunnels.extend([w], [LineString([(0, 100), (0, 200)])], embankment, [across])
        self.assertAlmostEqual(w["pts"][-1][1], 118.0, delta=1.0)


class EndHeightTests(unittest.TestCase):
    def test_on_a_deck(self):
        track = LineString([(0, 0), (0, 50)])
        h, how = rail_tunnels.end_height(track, lambda xs, ys: np.full(len(xs), 199.0),
                                         lambda xs, ys: np.where(np.asarray(ys) >= 2, 206.0, np.nan))
        self.assertEqual((h, how), (206.0, "deck"))

    def test_the_cutting_s_floor_before_a_deck_further_on(self):
        # Vysočany's north portal: 30 m of cutting at 205.5 m, then a bridge at 206 m.
        track = LineString([(0, 0), (0, 50)])
        h, how = rail_tunnels.end_height(track, lambda xs, ys: np.where(np.asarray(ys) < 3, 207.0, 205.5),
                                         lambda xs, ys: np.where(np.asarray(ys) >= 30, 206.0, np.nan))
        self.assertEqual((h, how), (205.5, "ground"))

    def test_going_on_down_the_valley(self):
        # (Not the lowest 40 m on, where the track has gone on down at 2 %.)
        track = LineString([(0, 0), (0, 50)])
        h, _ = rail_tunnels.end_height(track, lambda xs, ys: 210.0 - 0.02 * np.asarray(ys))
        self.assertAlmostEqual(h, 210.0, delta=0.03)

    def test_not_a_dip_further_on(self):
        # The Vítkov tunnels' west portals: the line runs on level, over a street 30 m out.
        track = LineString([(0, 0), (0, 50)])
        dip = lambda xs, ys: np.where(np.abs(np.asarray(ys) - 30) < 4, 206.0, 209.5)  # noqa: E731
        self.assertEqual(rail_tunnels.end_height(track, dip), (209.5, "ground"))

    def test_within_a_railway_s_grade_of_a_deck_further_on(self):
        track = LineString([(0, 0), (0, 50)])
        h, _ = rail_tunnels.end_height(track, lambda xs, ys: np.full(len(xs), 200.0),
                                       lambda xs, ys: np.where(np.asarray(ys) >= 20, 206.0, np.nan))
        self.assertAlmostEqual(h, 206.0 - rail_tunnels.GRADE * 20)

    def test_nothing_says(self):
        self.assertEqual(rail_tunnels.end_height(None, lambda xs, ys: xs), (None, None))


class MouthTests(unittest.TestCase):
    def test_tracks_out_of_one_mouth_at_one_height(self):
        found = {1: (206.0, "deck"), 2: (203.5, "ground"), 3: (210.0, "ground"), 4: (211.0, "ground")}
        at = {1: (0, 0), 2: (4, 0), 3: (100, 0), 4: (104, 0)}
        self.assertEqual(rail_tunnels.one_mouth(found, at), {1: 206.0, 2: 206.0, 3: 210.5, 4: 210.5})


class ProfileTests(unittest.TestCase):
    def test_even_between_its_ends(self):
        w = way(1, [(0, 0), (0, 50), (0, 100)])
        (prof,) = rail_tunnels.profiles([w], {10: 206.0, 12: 204.0})
        np.testing.assert_allclose(prof[1], [206.0, 205.0, 204.0])
        np.testing.assert_allclose(prof[0], [0.0, 50.0, 100.0])

    def test_joined_where_tracks_meet_inside(self):
        a = way(1, [(0, 0), (0, 100)], nodes=[1, 2])
        b = way(2, [(0, 100), (0, 200)], nodes=[2, 3])
        c = way(3, [(0, 100), (100, 100)], nodes=[2, 4])
        got = rail_tunnels.profiles([a, b, c], {1: 200.0, 3: 200.0, 4: 203.0})
        self.assertAlmostEqual(got[0][1][1], got[1][1][0])
        self.assertAlmostEqual(got[0][1][1], got[2][1][0])
        self.assertAlmostEqual(got[0][1][1], 201.0)

    def test_one_known_end_is_level_and_none_is_nothing(self):
        a = way(1, [(0, 0), (0, 100)], nodes=[1, 2])
        b = way(2, [(50, 0), (50, 100)], nodes=[5, 6])
        got = rail_tunnels.profiles([a, b], {1: 207.0})
        np.testing.assert_allclose(got[0][1], [207.0, 207.0])
        self.assertIsNone(got[1])


class _Bridge:
    kind, tracks = "bridge", []

    def __init__(self, tracks, h):
        self.tracks, self.h = tracks, h

    def height(self, xs, ys):
        return np.full(len(xs), self.h)


class PiecesTests(unittest.TestCase):
    def test_vysocany(self):
        # A tunnel from a deck at 206 m (south) under an embankment at 212.5 m to a cutting at
        # 205.5 m (north): its ends at the deck's height and the cutting's floor, a piece on its
        # own, the track along it and out over its portals.
        def ground(xs, ys, **_):
            ys = np.asarray(ys, dtype=float)
            return np.where(ys < 0, 201.0, np.where(ys < 100, 212.5, 205.5))
        w = way(1, [(0, 0), (0, 100)])
        deck = _Bridge([LineString([(0, -40), (0, 0)])], 206.0)
        tracks = [LineString([(0, -40), (0, 0)]), LineString([(0, 100), (0, 140)])]
        from shapely import STRtree
        pieces, groups, on_ground = structures.rail_tunnel_pieces([w], [deck], ground, tracks=(tracks, STRtree(tracks)))
        self.assertEqual(len(pieces), 1)
        self.assertEqual(groups, [[pieces[0]]])
        # (Where the ground at the portal is already the cutting's, the outline still covers
        # the whole way, and the track stays on the floor.)
        self.assertEqual(on_ground, [])
        h = pieces[0].height(np.array([0.0, 0.0, 0.0]), np.array([0.0, 50.0, 100.0]))
        np.testing.assert_allclose(h, [206.0, 205.75, 205.5], atol=0.01)
        (track,) = pieces[0].tracks
        self.assertLess(track.coords[0][1], 0.5)
        self.assertGreater(track.length, 100.0)

    def test_a_trench_under_a_crossing_street_keeps_the_railway_tunnel(self):
        from shapely import STRtree
        tracks = [LineString([(0, -40), (0, 0)]), LineString([(0, 20), (0, 60)])]
        streets = [LineString([(-20, 10), (1, 10)]), LineString([(1, 10), (20, 10)])]
        for bank, expected in [(False, 1), (True, 0)]:
            def ground(xs, ys):
                high = xs > 4 if bank else np.abs(xs) > 4
                return np.where(high, 206., 200.)
            pieces, _, _ = structures.rail_tunnel_pieces([way(1, [(0, 0), (0, 20)])], [], ground,
                                                          tracks=(tracks, STRtree(tracks)), streets=streets)
            self.assertEqual(len(pieces), expected)

    def test_a_tunnel_never_under_the_ground_is_track_on_it(self):
        w = way(1, [(0, 0), (0, 20)])
        flat = lambda xs, ys, **_: np.full(len(np.atleast_1d(xs)), 200.0)  # noqa: E731
        tracks = [LineString([(0, -40), (0, 0)]), LineString([(0, 20), (0, 60)])]
        from shapely import STRtree
        pieces, _, on_ground = structures.rail_tunnel_pieces([w], [], flat, tracks=(tracks, STRtree(tracks)))
        self.assertEqual(pieces, [])
        self.assertEqual(len(on_ground), 1)


class TileTracksTests(unittest.TestCase):
    def test_a_tile_s_share(self):
        tracks = [{"level": 2, "pts": [[0, 0], [10, 0]]}, {"level": -1, "pts": [[-50, 5], [50, 5]]},
                  {"level": 0, "pts": [[5, -10], [5, 10]]}]
        below, down = layers.tunnel_tracks(tracks, box(0, 0, 20, 20))
        self.assertEqual(below, [{"level": -1, "pts": [[0.0, 5.0], [20.0, 5.0]]}])
        self.assertEqual(down, [{"kind": "rail", "tunnel": True, "pts": [[5.0, 0.0], [5.0, 10.0]]}])

    def test_on_levels_keeps_tunnels_off_the_bridges_tracks(self):
        on = structures.OnLevels([], {}, [{"level": 1, "pts": [[0, 0], [1, 0]]}, {"level": -1, "pts": [[0, 0], [1, 0]]}])
        self.assertEqual([t["level"] for t in on.tracks], [1])


class TramPassages(unittest.TestCase):
    def test_reverse_track_shares_road_tunnel_without_a_wall_between(self):
        road = way(1, [(0, 0), (60, 0)])
        companion = way(2, [(60, 3.5), (0, 3.5)])
        other = way(3, [(60, 10), (0, 10)])
        bore = structures.Piece("tunnel", box(12, -2, 48, 2), lambda x, y: x * 0 + 92, [1])
        ground = lambda x, y: x * 0 + 100
        pairs = rail_tunnels.tram_passages([road, companion, other], [bore], ground)
        self.assertEqual(pairs, [(road, bore), (companion, bore)])
        self.assertTrue(bore.shape.covers(box(0, -1, 60, 4.5)))
        np.testing.assert_allclose(bore.height(np.array([0, 30, 60]), np.zeros(3)), [100, 97.9, 100])

    def test_tram_at_grade_only_below_a_clear_deck(self):
        tram = way(1, [(0, 0), (50, 0)])
        deck = structures.Piece("bridge", box(5, -10, 45, 10), lambda x, y: x * 0 + 106)
        ground = lambda x, y: x * 0 + 100
        self.assertEqual(rail_tunnels.tram_passages([tram], [deck], ground), [(tram, None)])
        self.assertFalse(rail_tunnels.tram_passages([tram], [], ground))
        self.assertFalse(rail_tunnels.tram_passages([tram], [deck], lambda x, y: np.where(x < 20, 100, 106)))

    def test_tile_boundary_preserves_tram_levels(self):
        tracks = [{"level": level, "pts": [[-5, y], [5, y]]} for level, y in [(-1, 2), (0, 8)]]
        tile = {"rails": []}
        layers.add_tram_tunnels(tile, tracks, box(0, 0, 10, 10))
        self.assertEqual([r["kind"] for r in tile["rails"]], ["tram", "tram"])
        self.assertEqual(tile["deckRails"], [{"level": -1, "pts": [[0, 2], [5, 2]]}])


if __name__ == "__main__":
    unittest.main()
