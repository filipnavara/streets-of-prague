import sys
import unittest

from shapely.geometry import LineString, box

from street_lighting import HUNG, infer_suspended_lamps, off_the_road, posts_in_road


class OffTheRoadTest(unittest.TestCase):
    # A street 8 m wide along x, houses 3 m behind each kerb for its first 100 m.
    def setUp(self):
        self.road = [box(0, -4, 300, 4)]
        self.houses = [box(0, 7, 100, 20), box(0, -20, 100, -7)]

    def test_post_in_the_middle_between_houses_is_hung(self):
        xy, kinds, (kerbed, hung, far) = off_the_road([(50, 0.2)], [0], self.road, self.houses)
        self.assertEqual((kinds, hung), ([HUNG], 1))
        self.assertAlmostEqual(xy[0][0], 50, places=3)
        self.assertAlmostEqual(xy[0][1], 0, places=2, msg="over the middle of the street")
        self.assertEqual(posts_in_road(xy, kinds, self.road), [])

    def test_a_hung_lamp_moves_over_the_middle_across_a_tile_edge(self):
        # Sokolská: the post 2 m off the middle; the roadway cut in two by a tile's edge.
        roads = [box(0, -7, 300, 0), box(0, 0, 300, 7)]
        xy, kinds, _ = off_the_road([(50, 2.0)], [0], roads, [box(0, 10, 100, 20)])
        self.assertEqual(kinds, [HUNG])
        self.assertAlmostEqual(xy[0][1], 0, places=2)

    def test_post_just_inside_the_kerb_is_put_on_the_pavement(self):
        xy, kinds, (kerbed, hung, far) = off_the_road([(50, 3.2)], [0], self.road, self.houses)
        self.assertEqual((kinds, kerbed), ([0], 1))
        self.assertAlmostEqual(xy[0][1], 4.5, places=3)
        self.assertEqual(posts_in_road(xy, kinds, self.road), [])

    def test_post_deep_in_an_open_road_goes_to_the_nearest_kerb(self):
        xy, kinds, (kerbed, hung, far) = off_the_road([(200, -1)], [2], self.road, self.houses)
        self.assertEqual((kinds, far), ([2], 1), "nothing to hang it from: it stays a gas lamp on its post")
        self.assertAlmostEqual(xy[0][1], -4.5, places=3)

    def test_post_between_two_roadways_is_hung_rather_than_moved_into_the_other(self):
        roads = [box(0, -4, 300, 4), box(0, 4.05, 300, 12)]
        xy, kinds, _ = off_the_road([(200, 3.4)], [0], roads, [])
        self.assertEqual(kinds, [HUNG])
        self.assertEqual(posts_in_road(xy, kinds, roads), [])

    def test_posts_on_the_pavement_and_lamps_without_posts_are_left(self):
        lamps, kinds = [(50, 5.5), (50, 0), (60, 0), (70, 3.9)], [0, 1, 6, 0]
        xy, got, counts = off_the_road(lamps, kinds, self.road, self.houses)
        self.assertEqual((xy, got, counts), (lamps, kinds, (0, 0, 0)), "a wall lamp, one set in the ground, and a post on the kerb's line")

    def test_the_check_finds_a_post_in_the_roadway(self):
        self.assertEqual(posts_in_road([(50, 0), (50, 6), (80, 1)], [0, 0, 7], self.road), [0])


class CarriagewaysTest(unittest.TestCase):
    def test_cable_street_lamps_hang_even_outside_the_mapped_roadway(self):
        stations = (15, 40, 65, 90)
        cables = [(x, 2.4) for x in stations]
        kerb_posts = [(x, 22.8) for x in stations]
        streets = [
            ("First", "residential", LineString([(0, 0), (50, 0)])),
            ("First", "residential", LineString([(50, 0), (120, 0)])),
            ("Second", "residential", LineString([(0, 20), (120, 20)])),
        ]
        # The first street's row continues across a gap in one façade. The second
        # has an equally regular row close to the centre line, but on the kerb.
        houses = [box(0, -10, 120, -7), box(0, 7, 60, 10), box(70, 7, 120, 10),
                  box(0, 12, 120, 14), box(0, 26, 120, 29)]
        paving = [box(0, -5, 120, 5), box(0, 17, 120, 23)]
        lamps = cables + kerb_posts
        kinds = [0] * len(lamps)
        self.assertEqual(infer_suspended_lamps(
            lamps, kinds, len(lamps), streets, {"residential"}, houses, paving), 4)
        self.assertEqual(lamps, [(x, 0) for x in stations] + kerb_posts)
        self.assertEqual(kinds, [HUNG] * 4 + [0] * 4)

    def test_a_paired_cable_keeps_two_heads_across_the_street(self):
        from build_lamps import PAIRED_CABLE, PAIR_OFFSET, suspend_paired_lamps

        lamps = [(10, 3.5), (-2, 0)]
        kinds = [0, 0]
        suspend_paired_lamps(lamps, kinds, [LineString([(0, 0), (100, 0)])])
        self.assertEqual(lamps, [(10, PAIR_OFFSET), (10, -PAIR_OFFSET), (-2, 0)])
        self.assertEqual(kinds, [PAIRED_CABLE, PAIRED_CABLE, 0])

    def test_podebradska_outer_lane_on_a_self_touching_tile(self):
        import json
        import tempfile
        from pathlib import Path
        from unittest import mock

        import build_lamps
        # Westbound, so the wider right side is north. A spur doubles back at the tile seam.
        asphalt = [[[-30, -10], [0, -10], [0, -9], [0, -10], [30, -10], [30, 7], [-30, 7]]]
        tile = {"drive": [{"pts": [[30, 0], [-30, 0]], "width": 7.5, "kerb": [6.99, 3.75]}],
                "roads": {"road": [asphalt]}}
        with tempfile.TemporaryDirectory() as out:
            tiles = Path(out) / "test_now" / "tiles"
            tiles.mkdir(parents=True)
            (tiles / "0_0.json").write_text(json.dumps(tile), encoding="utf-8")
            with mock.patch.object(build_lamps, "OUT", Path(out)):
                roads, _ = build_lamps.road_geometry("test")
        xy, kinds, _ = off_the_road([(0, 4.8), (0, -5), (10, 8)], [0] * 3, roads, [box(-20, 12, 20, 22)])
        self.assertEqual(xy, [(0, 7.5), (0, -5), (10, 8)])
        self.assertEqual(kinds, [0] * 3)

    def test_a_street_split_at_a_bend_has_no_gap_beside_the_joint(self):
        # Sokolská: one street as two ways meeting at a slight bend, a post 3.3 m off the
        # centre line by the joint, on an asphalt band wider than the street.
        import json
        import tempfile
        from pathlib import Path
        from unittest import mock

        import build_lamps
        with tempfile.TemporaryDirectory() as out:
            tiles = Path(out) / "test_now" / "tiles"
            tiles.mkdir(parents=True)
            asphalt = [[[-20, -50], [20, -50], [20, 50], [-20, 50]]]
            tile = {"drive": [{"pts": [[0, -50], [0, 0]], "width": 10.75}, {"pts": [[0, 0], [-0.7, 50]], "width": 14.0}],
                    "roads": {"road": [asphalt]}}
            (tiles / "0_0.json").write_text(json.dumps(tile), encoding="utf-8")
            with mock.patch.object(build_lamps, "OUT", Path(out)):
                roads, _ = build_lamps.road_geometry("test")
        self.assertEqual(posts_in_road([(3.35, 0.1)], [0], roads), [0])
        xy, kinds, _ = off_the_road([(3.35, 0.1)], [0], roads, [box(10, -50, 20, 50)])
        self.assertEqual(kinds, [HUNG])


def check_area(area):
    """The area's built lamps.bin.gz against its tiles' roadways: the posts standing in one."""
    import gzip
    import struct

    import build_lamps
    buf = gzip.decompress((build_lamps.OUT / f"{area}_now" / "lamps.bin.gz").read_bytes())
    n = struct.unpack_from("<I", buf)[0]
    xy = [struct.unpack_from("<ff", buf, 4 + i * 8) for i in range(n)]
    roads, _ = build_lamps.road_geometry(area)
    return [xy[i] for i in posts_in_road(xy, list(buf[4 + n * 8:4 + n * 9]), roads)], n


if __name__ == "__main__":
    # `uv run test_lamps_off_the_road.py --built ujezd centrum praha` checks the built files instead.
    if "--built" in sys.argv:
        failed = False
        for area in sys.argv[sys.argv.index("--built") + 1:]:
            bad, n = check_area(area)
            print(f"{area}: {n} lamps, {len(bad)} on posts in a roadway{': ' + ', '.join(f'({x:.1f}, {y:.1f})' for x, y in bad[:8]) if bad else ''}")
            failed = failed or bool(bad)
        sys.exit(1 if failed else 0)
    unittest.main()
