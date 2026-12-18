"""Small cross sections with no game, projection or external data."""

import unittest
from types import SimpleNamespace

import numpy as np
import shapely as s
from terrain_kerbs import approach_levels, boundaries, diagnosis, evaluate


class KerbAudit(unittest.TestCase):
    def setUp(self):
        x, y = np.meshgrid(np.arange(-1.0, 1.1, 0.5), np.arange(0.0, 2.1, 0.5))
        self.xy = np.stack([x, y], axis=-1)
        self.levels = np.zeros_like(x)

    def test_centred_drive_does_not_steer_into_a_side_street(self):
        from terrain_drive_paths import centre_offsets

        edges = np.tile([3., 1.], (81, 1))
        edges[35:46, 1] = 9
        shift, use = centre_offsets(edges)
        self.assertFalse(use[40])
        np.testing.assert_allclose(shift, -1)
        np.testing.assert_allclose(centre_offsets(edges[:, ::-1])[0], 1)

    def test_drive_falls_back_across_survey_gaps(self):
        from terrain_drive_paths import centre_offsets

        edges = np.tile([3., 1.], (121, 1))
        edges[20:100] = np.nan
        shift, used = centre_offsets(edges)
        self.assertFalse(used[60])
        np.testing.assert_allclose(shift[[0, 60, -1]], [-1, 0, -1])
        edges[2:, 0] = np.nan
        shift, used = centre_offsets(edges)
        self.assertFalse(used.any())
        np.testing.assert_allclose(shift, 0)

    def test_drive_path_keeps_scan_and_ignores_heights(self):
        from terrain_drive_paths import drive_path

        y = np.arange(21) * .5
        grid = np.zeros((len(y), 5, 4))
        grid[:, :, 0] = y[:, None]
        grid[:, :, 1] = np.arange(-1., 1.1, .5)
        route = {"id": "test", "line": [[0, 0], [10, 0]], "half": 1, "level": 0}
        survey = SimpleNamespace(window=lambda g, z: (
            g[..., [1, 0]], {0: {"road": s.box(-3, -1, 1, 11)}}
        ))
        path = drive_path(route, grid, survey)
        self.assertEqual(path["line"], route["line"])
        np.testing.assert_allclose(np.array(path["driveLine"])[:, 1], -1)
        grid[..., 2] = 123
        self.assertEqual(path, drive_path(route, grid, survey))
        grid[10, 2, 1] = .2
        with self.assertRaises(ValueError):
            drive_path(route, grid, survey)

    def test_island_blocks_adjacent_lane(self):
        road = s.box(-1.3, -1, 0.6, 3).union(s.box(0.8, -1, 3, 3))
        edges, labels = boundaries(self.xy, self.levels, {0: {"road": road}})
        np.testing.assert_allclose(edges[0], [1.3, 0.6])
        self.assertEqual(labels[0, -1], "disconnected")

    def test_contiguous_approach_only(self):
        self.levels[1:] = 1
        shapes = {0: {"road": s.box(-5, -2, 5, 3)}, 1: {"road": s.box(-1, 1, 1, 3)}}
        aligned = approach_levels(self.xy, self.levels, shapes, 1)
        np.testing.assert_equal(aligned[:, 2], [0, 0, 1, 1, 1])
        shapes[0]["road"] = s.box(-5, -2, 5, 0.6)
        np.testing.assert_equal(
            approach_levels(self.xy, self.levels, shapes, 1), self.levels
        )

    def score(self, surfaces):
        grid = np.zeros((5, 5, 4))
        grid[2, -1, 2] = 0.04
        survey = SimpleNamespace(window=lambda *_: (self.xy, {0: surfaces}))
        return evaluate(
            grid, 0, survey, {"rise": 0.04, "kink": 0.08, "cross": 0.04, "pass": False}
        )

    def test_excluded_pavement_and_missing_survey_are_different(self):
        surfaces = {"road": s.box(-3, -2, 0.8, 4)}
        self.assertEqual(diagnosis(self.score(surfaces)), "Unresolved")
        surfaces["pavement"] = s.box(0.8, -2, 2, 4)
        self.assertEqual(diagnosis(self.score(surfaces)), "Outside only")

    def test_inside_at_edge_still_fails(self):
        result = self.score({"road": s.box(-3, -2, 1.05, 4)})
        self.assertEqual(diagnosis(result), "Kerb zone")
        self.assertAlmostEqual(result["metrics"]["kink"]["peak"], 0.08)
        self.assertEqual(result["metrics"]["kink"]["insetPeak"], 0)
        self.assertEqual(
            diagnosis(self.score({"road": s.box(-3, -2, 3, 4)})), "Interior kink"
        )

    def test_narrow_gap_between_stations(self):
        road = s.box(-3, -2, 3, 4).difference(s.box(0.9, 0.6, 1.1, 0.7))
        result = self.score({"road": road})
        self.assertEqual(result["metrics"]["kink"]["peak"], 0.04)
        self.assertGreater(result["counts"]["uncertain"], 0)
