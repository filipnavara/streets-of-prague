"""The held patches (tin_tiles.held_patches): a car street's carriageway stays held up
to its kerbs, though a face runs beside it (Legerova by its underpass broke into a cliff
where the patch let go of it, council #16); what a patch holds depends only on the ground
within its reach, so neighbouring tiles hold the same at their seam; and a tile reads
further round itself where a deck the map calls ground lies that near."""
import unittest
from types import SimpleNamespace

import numpy as np
import shapely
from shapely.geometry import box

import tin_tiles

G = 0.5


def read(h_over):
    """A 60 × 60 m read: the LiDAR and the dense model flat at 100 m, the city pass
    `h_over` m higher from y 20 m north (a street drawn 1.5 m high, say)."""
    n = int(60 / G)
    xs = np.arange(n) * G
    PX, PY = np.meshgrid(xs, xs)
    flat = np.full(PX.shape, 100.0)
    face = (np.abs(PX - 25) < G / 2) | (np.abs(PY - 22) < G / 2)  # one across the middle, one beside it
    from scipy.ndimage import distance_transform_edt
    return SimpleNamespace(PX=PX, PY=PY, sp=flat, ok=np.ones(PX.shape, bool), far_p=flat, have_p=np.ones(PX.shape, bool),
                           h_p=np.where(PY >= 20, 100 + h_over, 100.0), street=flat, paved_p=(PY >= 20) & (PY <= 40),
                           d_face=distance_transform_edt(~face) * G)


class HeldPatchTests(unittest.TestCase):
    def test_road_spans_lower_footpath_only_between_stable_approaches(self):
        path = dict(hw="footway", pts=[[30, 20], [30, 40]], tunnel=True, level=-1)
        tile = dict(box=[0, 0, 250, 250], walk=[path], drive=[
            dict(pts=[[0, 30], [60, 30]], kerb=[3, 5])])
        def crossings():
            return tin_tiles.held_ground(lambda k: tile if k == "0_0" else None, 0, 0)["foot_crossings"]

        X, Y = np.meshgrid(np.arange(61.), np.arange(61.))
        grade = 100 + .05 * X
        low = grade - 3 * (np.abs(X - 30) < 6) + .4 * (X == 38)
        def scan(x, y):
            return 100 + .05 * x - 3 * (np.abs(x - 30) < 6)

        road = low.copy()
        tin_tiles.span_foot_tunnels(road, X, Y, crossings(), scan)
        np.testing.assert_allclose(road[27:36], grade[27:36])
        np.testing.assert_equal(road[[20, 40]], low[[20, 40]])
        for sample in (lambda x, y: scan(x, y) + (x > 48), lambda x, y: 100 + .05 * x):
            road = low.copy()
            tin_tiles.span_foot_tunnels(road, X, Y, crossings(), sample)
            np.testing.assert_equal(road, low)
        path.update(level=0, tunnel=False)
        self.assertEqual(crossings(), [])

    def test_only_overhead_tracks_hide_the_surface_survey(self):
        tile = dict(box=[0, 0, 250, 250], bridgeTracks=[
            dict(level=-1, pts=[[10, 20], [90, 20]]),
            dict(level=1, pts=[[10, 40], [90, 40]])])
        geo = tin_tiles.held_ground(lambda k: tile if k == "0_0" else None, 0, 0)
        self.assertFalse(shapely.contains_xy(geo["decks"], 50, 20))
        self.assertTrue(shapely.contains_xy(geo["decks"], 50, 40))
        self.assertTrue(shapely.contains_xy(geo["tunnels"], 50, 24))
        self.assertFalse(shapely.contains_xy(geo["tunnels"], 50, 40))

    def test_the_carriageway_stays_held_by_a_face_beside_it(self):
        r = read(1.5)
        road = box(0, 20, 60, 40)
        geo = dict(middles=box(0, 29, 60, 31), footprint=road, road_carriage=road)
        held = tin_tiles.held_patches(r, geo, G)
        at = lambda x, y: bool(held[int(y / G), int(x / G)])  # noqa: E731
        self.assertTrue(at(30, 30), "the street's middle")
        self.assertTrue(at(30, 21.5), "by the face beside it, still the carriageway")
        self.assertFalse(at(30, 41), "off the street, where the models agree")

    def test_a_patch_holds_by_the_ground_near_it_only(self):
        # A patch that leaves a tile's read and comes back: before, the part outside
        # joined the two, so a tile that read less held less.
        rng = np.random.default_rng(3)
        within = rng.random((300, 300)) < 0.62
        seed = np.zeros_like(within)
        seed[150, 150] = seed[40, 260] = seed[250, 30] = True
        within |= seed
        reach = 15.0
        full = tin_tiles.grown(seed, within, reach, G)
        m = int(np.ceil(1.1 * reach / G)) + 2
        core = (slice(100, 200), slice(100, 200))
        part = tin_tiles.grown(seed[100 - m:200 + m, 100 - m:200 + m], within[100 - m:200 + m, 100 - m:200 + m], reach, G)
        self.assertTrue(full[core].any())
        self.assertTrue(np.array_equal(full[core], part[m:-m, m:-m]))
        from scipy.ndimage import distance_transform_edt
        self.assertTrue((distance_transform_edt(~seed)[full] * G <= reach).all(), "none further than its reach")

    def test_a_deck_the_map_calls_ground_near_the_tile_widens_its_read(self):
        def tile(i, h):
            m = dict(nx=501, ny=501, grid=G, box=[250.0 * i, 0.0, 250.0 * i + 250, 250.0], i=i, j=0)
            return dict(meta=m, h=np.full((501, 501), h), paved=np.zeros((501, 501), bool))
        scan = lambda x, y: np.full(np.shape(x), 100.0)  # noqa: E731
        geo = dict(aloft=box(-60, 20, -55, 22))  # 55 m west of the tile, in its western neighbour
        for over, want in ((0.0, False), (6.0, True)):
            ts = {0: tile(0, 100.0), -1: tile(-1, 100.0 + over)}
            targets = lambda i, j, ts=ts: ts.get(i) if j == 0 else None  # noqa: E731
            self.assertEqual(tin_tiles.aloft_wide(geo, targets, ts[0]["meta"], scan) > 0, want)
        far = dict(aloft=box(-150, 20, -145, 22))
        self.assertEqual(tin_tiles.aloft_wide(far, targets, ts[0]["meta"], scan), 0, "too far to reach the tile's read")
        self.assertEqual(tin_tiles.aloft_wide(dict(aloft=shapely.Polygon()), targets, ts[0]["meta"], scan), 0)


if __name__ == "__main__":
    unittest.main()


class KerbSides(unittest.TestCase):
    def test_the_carriageway_takes_the_maps_kerbs_right_then_left(self):
        # "kerb" is [right, left] (build_tiles, ground.ts): 2 m right of the way's
        # direction, 5 m left. Read the other way round, the mask lay 3 m off to one side.
        import shapely
        tile = dict(box=[0, 0, 250, 250], drive=[dict(u="a", v="b", pts=[[0, 10], [100, 10]], width=10, kerb=[2.0, 5.0])])
        c = tin_tiles.held_ground(lambda k: tile if k == "0_0" else None, 0, 0)["carriage"]
        self.assertTrue(shapely.contains_xy(c, 50, 14))
        self.assertFalse(shapely.contains_xy(c, 50, 6))
