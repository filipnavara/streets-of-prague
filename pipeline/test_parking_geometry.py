"""Public parking strips: complete downloads, holes and datum conversion."""

import json
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from pyproj import Transformer
from shapely.geometry import box

import parking_geometry as pg


class ParkingGeometryTests(unittest.TestCase):
    def test_parking_only_assembly_preserves_visual_layers_and_road_fit(self):
        import layers
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            out = root / "public" / "test_now"
            cache = root / "cache" / "test"
            (out / "tiles").mkdir(parents=True)
            (cache / "parking").mkdir(parents=True)
            meta = {"area": "test", "tile": 100, "cols": 1, "rows": 1, "origin": [0, 0],
                    "chunk_tiles": 1, "box": [0, 0, 100, 100], "parking": True}
            index = {**meta, "format": layers.FORMAT, "built": "original-build", "tin": {"tiles": ["0_0"]}}
            tile = {"sections": [], "areas": {"cover_grass": [[[[1, 2], [3, 4], [1, 2]]]]},
                    "trees": [[5, 6, 1, 10, 4]], "canopy": [7], "utility": [[8, 9, 1]], "ipr": {"triangles": 123}}
            sections = [{"code": "P1-0606", "bays": []}]
            for path, data in [(cache / "meta.json", meta), (out / "index.json", index),
                               (out / "tiles/0_0.json", tile),
                               (cache / "parking/0_0.json", {"tiles": {"0_0": {"sections": sections}}})]:
                path.write_text(json.dumps(data), encoding="utf-8")
            (out / "road-fit.json").write_text("original road fit", encoding="utf-8")
            with patch.object(layers, "CACHE", root / "cache"), patch.object(layers, "OUT", root / "public"):
                got = layers.assemble_parking("test")
            actual = json.loads((out / "tiles/0_0.json").read_text(encoding="utf-8"))
            self.assertEqual(actual, {**tile, "sections": sections})
            self.assertEqual(got["built"], "original-build")
            self.assertEqual(got["tin"], index["tin"])
            self.assertIn("parkingBuilt", got)
            self.assertEqual((out / "road-fit.json").read_text(encoding="utf-8"), "original road fit")

    def test_native_coordinates_match_tsk_instead_of_arcgis_default_wgs84(self):
        ring = [[-743974.9838, -1042762.6962], [-743973.1019, -1042763.0603],
                [-743975.3579, -1042774.0583], [-743980.9898, -1042801.4453],
                [-743983.1959, -1042800.9912], [-743977.4218, -1042773.3902],
                [-743974.9838, -1042762.6962]]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "strips.json"
            feature = {"attributes": {"TARIFTAB": "P1-0606", "PS_ZPS": "4", "TYPZONY": "1"},
                       "geometry": {"rings": [ring]}}
            path.write_text(json.dumps({"features": [feature]}), encoding="utf-8")
            # Identity after the S-JTSK → WGS84 conversion makes its output inspectable.
            got = pg.sections(Transformer.from_crs(4326, 4326, always_xy=True), box(14, 50, 15, 51), path)
            poly = got["P1-0606"][0]
            self.assertLess(poly.hausdorff_distance(box(14.404604, 50.087911, 14.404671, 50.088264)), .00004)
            self.assertLess(poly.bounds[2], 14.40468)  # ArcGIS default puts it at 14.40474

    def test_multipart_with_hole(self):
        outer = list(box(0, 0, 10, 10).exterior.coords)[::-1]
        hole = list(box(2, 2, 4, 4).exterior.coords)
        other = list(box(20, 0, 22, 2).exterior.coords)[::-1]
        self.assertAlmostEqual(pg.arcgis_polygon([outer, hole, other]).area, 100)

    def test_incomplete_download_never_replaces_cache(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "strips.json"
            path.write_text("previous snapshot", encoding="utf-8")
            with patch.object(pg, "CACHE", path), patch.object(pg, "query", side_effect=[
                {"objectIds": [1, 2]}, {"features": [{"attributes": {"OBJECTID": 1}}]},
            ]):
                with self.assertRaisesRegex(ValueError, "incomplete"):
                    pg.download(refresh=True)
            self.assertEqual(path.read_text(encoding="utf-8"), "previous snapshot")

    def test_monthly_count_cleanup_preserves_technical_snapshot(self):
        import fetch_sources
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            snapshot = path / "technical-sections.json"
            snapshot.write_text("snapshot", encoding="utf-8")
            response = SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"tree": []})
            with patch.object(fetch_sources, "PARKING", path), patch.object(pg, "download"), \
                    patch.object(fetch_sources.requests, "get", return_value=response):
                fetch_sources.parking()
            self.assertEqual(snapshot.read_text(encoding="utf-8"), "snapshot")


if __name__ == "__main__":
    unittest.main()
