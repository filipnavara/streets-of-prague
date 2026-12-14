"""Path entrances are independent of whether the walk graph includes bicycles."""
import unittest

from path_bridges import PathBridges


def way(ident, pts, hw="cycleway", level=1):
    return {"id": ident, "kind": "bridge", "level": level, "pts": pts, "hw": hw}


class PathBridgeTests(unittest.TestCase):
    def test_internal_joins_and_tiles_are_not_entrances(self):
        paths = PathBridges([way(1, [[1, 0], [20, 0], [30, 0]]),
                             way(2, [[20, 0], [20, 4]], "footway"),
                             way(3, [[30, 0], [50, 0]], "path"),
                             way(4, [[1, 0], [1, 2]], "service", 2)])
        self.assertEqual([p["ends"] for p in paths.paths], [[0], [1], [1]])
        tile = {"box": [5, -2, 10, 2], "structures": [{"level": 1, "kind": "bridge"}]}
        paths.attach(tile)
        self.assertEqual(tile["pathBridges"], paths.paths[:1])
        self.assertEqual(tile["pathBridges"][0]["pts"][0], [1, 0])

    def test_different_level_and_older_untagged_ways_are_left_alone(self):
        paths = PathBridges([way(1, [[1, 0], [4, 0]]), {"kind": "bridge", "level": 2, "pts": [[1, 1], [3, 1]]}])
        tile = {"box": [0, -2, 10, 2], "structures": [{"level": 2, "kind": "bridge"}]}
        paths.attach(tile)
        self.assertNotIn("pathBridges", tile)
