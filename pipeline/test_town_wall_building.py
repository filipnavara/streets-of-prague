import unittest

import numpy as np
from shapely.geometry import Polygon

import layers
import osm_area


class TownWallBuildingTests(unittest.TestCase):
    """The Hunger Wall is mapped as barrier=city_wall and building=yes: extruded, it
    was a long house with windows hanging off Petřín's slope (beta feedback, 18 Dec)."""

    def extract(self, tags):
        # A strip 2 m wide and 60 m long in an empty corner, like a piece of the wall.
        strip = Polygon([(14.5970, 50.0330), (14.5978, 50.0330), (14.5978, 50.03302), (14.5970, 50.03302)])
        return osm_area.extract(
            "praha", bbox=(14.5965, 50.0325, 14.5985, 50.0335),
            features=(np.array([strip], dtype=object), [{"element": "way", "id": 1, **tags}]),
            ground=False, buildings_only=True,
        )["buildings"]

    def test_town_wall_building_is_marked(self):
        got = [b for b in self.extract({"building": "yes", "barrier": "city_wall"}) if b["id"] == "way/1"]
        self.assertTrue(got and all(b.get("townWall") for b in got))

    def test_ordinary_building_is_not(self):
        got = [b for b in self.extract({"building": "yes"}) if b["id"] == "way/1"]
        self.assertTrue(got and not any(b.get("townWall") for b in got))

    def test_dropped_only_where_ipr_has_no_building(self):
        wall = {"id": "way/1", "townWall": 1, "noIpr": True, "rings": [[[0, 0]]]}
        bastion = {"id": "way/2", "townWall": 1, "rings": [[[0, 0]]]}
        house = {"id": "way/3", "noIpr": True, "rings": [[[0, 0]]]}
        kept = layers.drop_wall_buildings([wall, bastion, house])
        self.assertEqual([b["id"] for b in kept], ["way/2", "way/3"])
        self.assertNotIn("townWall", kept[0])


if __name__ == "__main__":
    unittest.main()
