"""Small, offline checks of the city survey readers."""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import terrain_survey as survey
from road_height_sources import rasterise_top


class CitySurvey(unittest.TestCase):
    def setUp(self):
        self.map = SimpleNamespace(local="EPSG:3857")
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_sparse_raster_matches_window_including_overlaps_and_clipping(self):
        random = np.random.default_rng(42)
        xy = random.uniform(-2, 4, (60, 3, 2))
        xy[0] = 0  # degenerate
        xy[1] = [[0, 0], [.25, 0], [0, .25]]
        points = np.concatenate([xy, random.uniform(180, 203, (len(xy), 3, 1))], axis=-1)
        expected, _ = rasterise_top(points, -1, 0, 17, 15, survey.PIXEL)
        top = np.full_like(expected, -np.inf)
        for part in np.array_split(points, 3):
            survey.rasterise(top, part, -1, 0)
        top[top == -np.inf] = np.nan
        np.testing.assert_array_equal(top, expected)

    def test_block_edges_and_cached_subset(self):
        def patch_of_road(n):
            z = 180. if n["id"] == "ground" else 190.
            pts = np.array([[-2., -2., z], [4., -2., z], [-2., 4., z]])
            pts[:, 2] += pts[:, 0] / 10
            return pts, None

        lower, upper = [dict(id=key, mbs=[0, 0, 180, 6]) for key in ["ground", "deck"]]
        x = np.array([[-.125, 0., .125], [-.25, 0., .25]])
        y = np.array([[-.125, 0., .125], [.25, .25, .25]])
        with patch.object(survey, 'BLOCK', 4), patch.object(survey.ph, 'triangles', side_effect=patch_of_road):
            for pieces, height in [([lower], 180), ([lower, upper], 190)]:
                photo = survey.PhotoSurvey(self.map, pieces, self.root)
                np.testing.assert_allclose(photo(x, y), height + x / 10)
                self.assertTrue(np.isnan(photo(np.array([-50.]), np.array([0.]))[0]))
            with patch.object(survey.ph, 'triangles', side_effect=AssertionError):
                cached = survey.PhotoSurvey(self.map, [lower, upper], self.root)
                np.testing.assert_allclose(cached(x, y), 190 + x / 10)

    def test_references_skip_irrelevant_spheres_but_keep_the_pixel_halo(self):
        parts = [
            dict(id='near', mbs=[-.1, 2, 200, .1]),
            dict(id='far', mbs=[80, 2, 200, 1]),
        ]
        root = dict(id='root', level=survey.MESH_LEVEL-1, children=parts)
        requests = survey.Requests()
        self.assertEqual(requests.references(self.map, True), [])
        requests(np.array([.01]), np.array([2.]))
        with patch.object(survey.ph, "NODES", self.root):
            with self.assertRaises(FileNotFoundError):
                requests.references(self.map, True)
            (self.root / "nodes_root").write_text(json.dumps(root), encoding="utf-8")
            with self.assertRaises(FileNotFoundError):
                requests.pieces(self.map, True)
            (self.root / "nodes_near_geometries_0").touch()
            pieces = requests.pieces(self.map, True)
            self.assertEqual([p["id"] for p in pieces], ["near"])
            self.assertEqual(pieces[0]["mbs"], parts[0]["mbs"])
            requests.rectangle((81, 2, 82, 3), 1)
            self.assertEqual(len(requests.references(self.map, True)), 2)

    def test_old_map_without_dmr_fills_only_missing_points_from_its_own_lattice(self):
        x = np.array([[-1., 0.], [1., 2.]])
        self.map.heights = lambda x, y: 180. + x + y
        lidar = lambda x, y: np.where(x == 0, 205., np.nan)
        with (patch.object(survey.ipr_lidar, 'sampler', return_value=(lidar, None)),
              patch.object(survey.dmr5g, 'raster') as read):
            sample = survey.ground_sampler(self.map, True, dmr_gaps=False)
            np.testing.assert_allclose(sample(x, x), [[178., 205.], [182., 184.]])
            read.assert_not_called()

    def test_ground_fallback_only_fills_holes_across_projected_block_boundary(self):
        # Linear surface sampled on the two padded 2 m grids either side of x=0.
        def raster(name, bounds):
            x0, y0, x1, y1 = bounds
            x = np.arange(x0+1, x1, 2)
            y = np.arange(y1-1, y0, -2)
            return 192+x[None, :] / 10+y[:, None] / 5, x0, y1

        def lidar(x, y):
            return np.where(x == 0, 201., np.nan)

        with (patch.object(survey.ipr_lidar, 'sampler', return_value=(lidar, None)),
              patch.object(survey.dmr5g, '_projection', return_value=lambda x, y: (x, y)),
              patch.object(survey.dmr5g, 'BLOCK', 10),
              patch.object(survey.dmr5g, 'raster_path', return_value=self.root / "absent"),
              patch.object(survey.dmr5g, 'raster', side_effect=raster) as read):
            x = np.array([[-.3, 0., .3], [-1., .4, 0.]])
            y = np.full_like(x, 6.)
            with self.assertRaises(FileNotFoundError):
                survey.ground_sampler(self.map, True)(x, y)
            sample = survey.ground_sampler(self.map)
            for _ in range(2):
                np.testing.assert_allclose(sample(x, y), np.where(x == 0, 201., 193.2+x/10))
            self.assertEqual(read.call_count, 2)


if __name__ == '__main__':
    unittest.main()
