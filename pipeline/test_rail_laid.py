"""The railway beyond a tile's edge at its neighbour's mesh's heights (rail_reach.laid)."""
import tempfile
import unittest
from pathlib import Path

import numpy as np

import rail_reach
from rail_reach import RailReach

META = {"tile": 250.0, "box": [0.0, 0.0, 1000.0, 1000.0]}
TERRAIN = {"index": {"n": 3, "step": 10.0}, "tiles": {}}
RAILS = [{"kind": "rail", "pts": [[100.0, 125.0], [250.0, 125.0]]}, {"kind": "rail", "pts": [[250.0, 125.0], [400.0, 125.0]]}]


class LaidHeightsTests(unittest.TestCase):
    def test_a_surface_s_heights_along_the_tile_s_own_track(self):
        grid = np.tile(np.arange(251.0) * 0.01, (251, 1))  # (rising 1 % eastwards)
        rows = rail_reach.laid_heights(RAILS + [{"kind": "tram", "pts": [[260.0, 0.0], [260.0, 250.0]]}], (250.0, 0.0, 500.0, 250.0), grid, 250.0, 0.0, 1.0)
        self.assertEqual(len(rows), 151)  # (the 150 m in the tile, every metre; not the tram)
        self.assertTrue(np.allclose(rows[:, 2], (rows[:, 0] - 250.0) * 0.01))
        self.assertTrue((rows[:, 0] >= 250.0).all())

    def test_no_railway_nothing_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            rail_reach.write_laid(Path(tmp), "1_0", np.array([[260.0, 125.0, 5.0]]))
            self.assertTrue((Path(tmp) / "1_0.bin").exists())
            rail_reach.write_laid(Path(tmp), "1_0", np.zeros((0, 3)))
            self.assertFalse((Path(tmp) / "1_0.bin").exists())


class ReachTests(unittest.TestCase):
    def reach(self, tmp, meshed=None):
        r = RailReach(RAILS, META, TERRAIN, ".", None, laid=tmp, meshed=meshed)
        r.ground = lambda x, y: 211.0 if 280 < x < 290 else 205.0  # (the lattice: a spike beside the track)
        return r

    def test_beyond_the_edge_the_mesh_s_ground_not_the_lattice_s_spike(self):
        # Výstaviště: the next tile's mesh has the bed's level ground where the lattice has a point 6 m up.
        with tempfile.TemporaryDirectory() as tmp:
            xs = np.arange(250.0, 400.5, 1.0)
            rail_reach.write_laid(Path(tmp), "1_0", np.column_stack([xs, np.full(len(xs), 125.0), 204.0 + (xs - 250.0) * 0.001]))
            (out,) = self.reach(tmp).tile("0_0")
            zs = [p[2] for p in out["pts"]]
            self.assertLess(max(zs), 204.3)
            self.assertAlmostEqual(out["pts"][2][2], 204.0 + 8 * 0.001, places=2)

    def test_the_lattice_where_no_mesh_s_heights_were_kept_or_the_tile_draws_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            (out,) = self.reach(tmp).tile("0_0")
            self.assertEqual(max(p[2] for p in out["pts"]), 211.0)
            xs = np.arange(250.0, 400.5, 1.0)
            rail_reach.write_laid(Path(tmp), "1_0", np.column_stack([xs, np.full(len(xs), 125.0), np.full(len(xs), 204.0)]))
            (out,) = self.reach(tmp, meshed={"0_0"}).tile("0_0")
            self.assertEqual(max(p[2] for p in out["pts"]), 211.0)

    def test_a_point_off_the_kept_track_reads_the_lattice(self):
        with tempfile.TemporaryDirectory() as tmp:
            rail_reach.write_laid(Path(tmp), "1_0", np.array([[300.0, 200.0, 190.0], [301.0, 200.0, 190.0]]))
            r = self.reach(tmp)
            self.assertEqual(r.laid(300.5, 200.0), 190.0)
            self.assertEqual(r.laid(300.0, 125.0), 205.0)


if __name__ == "__main__":
    unittest.main()
