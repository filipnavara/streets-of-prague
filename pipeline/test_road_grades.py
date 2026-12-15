import unittest

from road_grades import screen


class ProfileScreen(unittest.TestCase):
    def test_reject_both_sides_of_a_seam_when_neighbour_tilts(self):
        index = dict(built="a", bbox_wgs84=[-1, -1, 1, 1], tile=250, origin=[125, 125])
        row = dict(id="neighbour", lean=3, twist=0, step=0, bump=0, crown=0,
                   wave2=0, wave5=0, wave12=0)
        before = dict(built="a", rows=[row])
        after = dict(built="a", rows=[dict(row, lean=-18, leanAt=[0, 0])])
        tiles = {"0_0": [[1]], "1_0": [[1], [2]], "2_0": [[2]], "3_0": [[3]]}
        self.assertEqual(screen(index, tiles, before, after), {"3_0": [[3]]})
        self.assertEqual(screen(index, tiles, before, before), tiles)
        with self.assertRaises(ValueError):
            screen(index, tiles, before, dict(after, built="b"))
