import gzip
import struct
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import shapely as s
from terrain_edges import polygons, rings
from terrain_rail_clearance import clear_railway, crossing_roofs


class RailClearanceTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        # An IPR shed owned by the western tile crosses the boundary.
        # The railway spans the eastern tile only. Both have collisions.
        self.region = s.box(0, 0, 20, 10)
        self.shed = s.box(6, 1, 13, 7)
        self.neighbour = s.box(1, 1, 4, 7)
        self.owner = dict(box=[0, 0, 10, 10], ipr={'buildings': 2},
                          solid=rings(self.shed.intersection(s.box(0, 0, 12, 10))) + rings(self.neighbour))
        self.track = dict(level=1, pts=[[11, 0], [11, 10]])
        self.east = dict(box=[10, 0, 20, 10], bridgeTracks=[self.track],
                         solid=rings(self.shed.intersection(s.box(8, 0, 20, 10))))
        self.tiles = {(0, 0): self.owner, (1, 0): self.east}
        faces = []
        for x, u in ((6, 13), (1, 4)):
            a, b, c, d = (x, 8, 1), (u, 8, 1), (u, 8, 7), (x, 8, 7)
            faces.extend([[a, b, c], [c, d, a], [a, b, (x, 1, 1)], [b, (x, 1, 1), (u, 1, 1)]])
        packed = struct.pack('<II', len(faces), 2) + (np.array(faces) * 100).astype('<i2').tobytes()
        (self.folder / '0_0.ipr.bin.gz').write_bytes(gzip.compress(packed + bytes(4 * len(faces))))

    def candidates(self):
        return list(crossing_roofs(self.tiles, self.region, self.folder, 200))

    def test_open_site_clears_whole_mesh_and_both_collision_tiles(self):
        candidates = self.candidates()
        [(key, plan, faces)] = candidates
        self.assertEqual(key, (0, 0))
        self.assertEqual(len(faces), 4)
        self.assertTrue(plan.equals(self.shed))
        self.assertEqual(clear_railway(self.tiles, candidates, lambda x, y: 201 + x * 0), 1)
        mask = polygons(self.owner['railClearance'])
        self.assertTrue(mask.contains(self.shed))
        self.assertFalse(mask.intersects(self.neighbour))
        self.assertNotIn('railClearance', self.east)
        self.assertTrue(polygons(self.owner['solid']).equals(self.neighbour))
        self.assertEqual(self.east['solid'], [])

    def test_current_map_and_incomplete_windows_veto_clearance(self):
        for level in (-1, 0):
            self.track['level'] = level
            self.assertFalse(self.candidates())
        self.track['level'] = 1
        self.east['buildings'] = [dict(rings=rings(s.box(12, 2, 14, 6))[0])]
        self.assertFalse(self.candidates())
        self.east['buildings'] = []
        self.region = s.box(8, 0, 20, 10)
        self.assertFalse(self.candidates())

    def test_obscured_roofs_partial_demolition_and_missing_survey_are_kept(self):
        candidates = self.candidates()
        self.assertEqual(len(candidates), 1)
        for surface in (np.nan, 210, 208, 204):
            self.assertEqual(clear_railway(self.tiles, candidates, lambda x, y: surface + x * 0), 0)
        for rest in (208, np.nan):
            self.assertEqual(clear_railway(self.tiles, candidates, lambda x, y: np.where(x < 11, 201, rest)), 0)
        self.assertNotIn('railClearance', self.owner)
        self.assertTrue(self.east['solid'])
