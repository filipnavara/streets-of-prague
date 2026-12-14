"""Line-mapped streams and rivers passing under surveyed bridges."""
import unittest
from unittest.mock import patch

import numpy as np
from shapely.geometry import LineString, Point, Polygon, box

import dtm
import dtm_heights
import osm_area
import step_lines


class ChannelTests(unittest.TestCase):
    def width(self, **tags):
        row = {"element": "way", "id": 10, "waterway": "river", "width": "4 m", **tags}
        return osm_area.channel_width(row, dict.get)

    def test_only_open_perennial_water_with_a_width(self):
        self.assertEqual(self.width(layer="-1", width="2,5 m"), 2.5)
        for width in (None, "0", "-1", "3 ft", "5mm", "nan", "inf", "2-4"):
            self.assertIsNone(self.width(width=width))
        for key in ("bridge", "covered", "intermittent", "seasonal", "tunnel"):
            self.assertIsNone(self.width(**{key: "yes"}))
        self.assertIsNone(self.width(location="underground"))
        self.assertEqual(self.width(id=30963926, tunnel="yes"), 4)
        self.assertIsNone(self.width(id=30963926, tunnel="culvert"))

    def test_mapped_banks_and_tunnel_mouth(self):
        banks = box(-1, -1, 10, 1)
        water = osm_area.channel_water([(LineString([(0, 0), (15, 0)]), 4)], [banks])
        self.assertEqual(water.bounds, (10, -2, 15, 2))
        self.assertTrue(osm_area.channel_water([(LineString([(0, 0), (5, 0)]), 4)], [banks]).is_empty)

    def test_bend_at_a_shared_node_has_no_dry_wedge(self):
        water = osm_area.channel_water([(LineString([(0, 0), (10, 0)]), 4),
                                        (LineString([(10, 0), (10, 10)]), 4)], [])
        self.assertTrue(water.contains(Point(11, -1)))

    def test_ground_extraction(self):
        features = (np.array([LineString([(14.4001, 50.08025), (14.4004, 50.08025)])], dtype=object),
                    [{"element": "way", "id": 1, "waterway": "stream", "width": "4"}])
        with patch.object(dtm, "streets", return_value=Polygon()), patch.object(dtm, "land", return_value={}), \
                patch.object(dtm, "parking", return_value=Polygon()):
            t = osm_area.extract("ujezd", bbox=(14.4, 50.08, 14.4005, 50.0805), features=features)
        self.assertTrue(t["areas"]["water"].equals(t["areas"]["channel"]))
        self.assertAlmostEqual(t["areas"]["water"].bounds[3], 2, places=2)

    def test_only_the_bridge_keeps_water_across_the_street(self):
        river = box(0, 0, 4, 40)
        streets = [box(-5, 5, 10, 15), box(-5, 25, 10, 35)]
        wet = dtm_heights.ground_water(river, streets, [(streets[0], streets[0].buffer(2))])
        self.assertTrue(wet.contains(Point(2, 10)))
        self.assertFalse(wet.contains(Point(2, 30)))

    def test_inferred_bank_does_not_inherit_the_valley_rim(self):
        water = [[[(10, 10), (14, 10), (14, 70), (10, 70)]]]
        def read(x, y, label):
            return np.full_like(x, 196. if label == 1 else 201.)
        for channels, bank in [(water, 196.35), ([], 201.)]:
            lines = step_lines.for_tile((0, 0, 100, 100), water, [], read, channels=channels)
            self.assertTrue(lines)
            for line in lines:
                for x, y, left, right in line["pts"]:
                    self.assertEqual({line["l"]: left, line["r"]: right}, {0: bank, 1: 196.})
