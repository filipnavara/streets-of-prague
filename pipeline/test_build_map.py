"""build_map.py builds a map as the current one was made, and leaves out no step."""
import json
import tempfile
import unittest
from pathlib import Path

import build_map

HERE = Path(__file__).resolve().parent
# Scripts named build_* that make something other than an area's map.
NOT_MAP_STEPS = {
    "build_map",               # (this)
    "build_cache",             # a library the steps use
    "build_audio",             # the game's sounds, public/audio
    "build_prague_boroughs",   # src/ data, the same for every area
    "build_prague_outline",    # src/prague.json, the start screen's map
    "build_traffic_profile",   # prints a TypeScript literal for src/
}


def scripts_in(steps):
    return {arg.removesuffix(".py") for step in steps for arg in step if arg.endswith(".py")}


class BuildMapTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_every_map_step_is_built(self):
        """A new build_* script or layer step goes into build_map.steps (or NOT_MAP_STEPS)."""
        for area in build_map.AREAS:
            with self.subTest(area=area):
                listed = scripts_in(build_map.steps(area, False, options=build_map.DEFAULTS["praha"]))
                builders = {p.stem for p in HERE.glob("build_*.py")} - NOT_MAP_STEPS - {"build_power"}
                layer_steps = {p.stem for p in HERE.glob("*.py")
                               if not p.stem.startswith("test_") and p.stem != "build_map"
                               and '"--no-assemble"' in p.read_text(encoding="utf-8")}
                praha_only = {"young_woods", "tree_sizes"}  # (measured on assembled praha tiles)
                expected = builders | layer_steps | {"fetch_sources", "layers", "tin_tiles", "road_grades", "landmarks"}
                if area != "praha":
                    expected -= praha_only
                self.assertEqual(expected - listed, set())

    def test_praha_repeats_its_maps_options(self):
        folder = self.tmp_path / "praha_now"
        folder.mkdir()
        (folder / "index.json").write_text(json.dumps({
            "terrainOptions": {"dense": True, "survey_scan": "2023", "scan_deck_ends": True, "tin": True,
                               "step_lines": True, "no_survey": False, "ground_blocks": ["x"]},
            "tin": {"format": 1, "tol": 0.1, "loose": 0.25, "lidar": True, "road": True, "tiles": ["0_0"]}}), encoding="utf-8")
        options = build_map.map_options("praha", self.tmp_path)
        steps = build_map.steps("praha", False, fetch=False, options=options)
        self.assertEqual(steps[0], ["build_parking.py", "praha"])
        self.assertIn(["ipr_terrain.py", "praha", "--survey-scan", "--scan-deck-ends", "--tin", "--step-lines",
                       "--resume", "--no-assemble"], steps)
        mesh = steps.index(["tin_tiles.py", "praha", "--stale", "--road-model", "--road-refused", "--road-ribbons"])
        self.assertLess(steps.index(["layers.py", "praha", "--strict"]), mesh)
        self.assertEqual(steps[mesh + 1], ["python", "road_grades.py", "praha"])
        # (nothing after the road fit assembles the tiles again)
        self.assertFalse(any(s[0] == "layers.py" or "--no-assemble" in s for s in steps[mesh:]))

    def test_first_build_and_maps_without_meshes(self):
        self.assertEqual(build_map.map_options("praha", self.tmp_path), build_map.DEFAULTS["praha"])
        terrain, tin = build_map.map_options("ujezd", self.tmp_path)
        self.assertIsNone(tin)
        self.assertEqual(build_map.terrain_flags(terrain), [])
        self.assertFalse(any("tin_tiles.py" in s or "road_grades.py" in s
                             for s in build_map.steps("ujezd", True, options=(terrain, tin))))

    def test_options_it_cannot_repeat_stop_the_build(self):
        with self.assertRaisesRegex(SystemExit, "ipr_lidar"):
            build_map.terrain_flags({"dense": True, "ipr_lidar": "/somewhere"})
        self.assertEqual(build_map.terrain_flags({"dense": False}), ["--coarse"])
        self.assertEqual(build_map.mesh_flags({"lidar": False, "tol": 0.2, "loose": 0.25}), ["--no-lidar", "--tol", "0.2"])


if __name__ == "__main__":
    unittest.main()
