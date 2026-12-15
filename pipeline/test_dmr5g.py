"""Terrain gaps beyond the city survey and the rail fit on that terrain."""
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

import dmr5g
from tin_tiles import Pass


class Ground(unittest.TestCase):
    def test_fill_across_blocks_and_adjacent_tiles(self):
        def plane(name, bounds):
            x0, y0, x1, y1 = bounds
            x = np.arange(x0 + 1, x1, 2)
            y = np.arange(y1 - 1, y0, -2)
            return 200 + x + 2 * y[:, None], x0, y1

        tiles = {(i, 0): np.full((5, 5), np.nan) for i in (-1, 0)}
        tiles[-1, 0][2, 1] = 300
        with patch.object(dmr5g, "BLOCK", 8), patch.object(dmr5g, "_projection", return_value=lambda x, y: (x, y)), \
                patch.object(dmr5g, "raster", side_effect=plane) as fetch:
            count, paths = dmr5g.fill_missing(tiles, None, 0, -4, 2)
            self.assertEqual(count, 49)
            self.assertEqual(len(paths), 6)
            self.assertEqual(tiles[-1, 0][2, 1], 300)
            np.testing.assert_array_equal(tiles[-1, 0][:, -1], tiles[0, 0][:, 0])
            np.testing.assert_array_equal(tiles[0, 0][0], 192 + 2 * np.arange(5))
            fetch.reset_mock()
            self.assertEqual(dmr5g.fill_missing(tiles, None, 0, -4, 2), (0, []))
            fetch.assert_not_called()

    def test_only_cache_valid_height_images(self):
        def tiff(value):
            data = io.BytesIO()
            Image.new("F", (4, 4), value).save(data, format="TIFF")
            return data.getvalue()

        with tempfile.TemporaryDirectory() as tmp, patch.object(dmr5g, "CACHE", Path(tmp)), \
                patch.object(dmr5g.requests, "get") as fetch:
            bounds = (0, 0, 8, 8)
            fetch.return_value.content = tiff(-9999)
            with self.assertRaises(ValueError):
                dmr5g.raster("test", bounds)
            self.assertFalse(dmr5g.raster_path("test").exists())
            fetch.return_value.content = tiff(184.5)
            dmr5g.raster("test", bounds)
            fetch.reset_mock()
            h, x, y = dmr5g.raster("test", bounds)
            fetch.assert_not_called()
            self.assertEqual((h.mean(), x, y), (184.5, 0, 8))

    def test_rail_fit_only_replaces_missing_scan_samples(self):
        fit = Pass.__new__(Pass)
        fit.scan_at = lambda x, y: np.array([185., np.nan, np.nan])
        fit.centre_heights = lambda x, y: np.where(x == 1, 184., np.nan)
        np.testing.assert_equal(fit.rail_ground(np.arange(3), np.zeros(3)), [185., 184., np.nan])
