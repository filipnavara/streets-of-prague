"""The survey's cache: only the area's own box is kept under the area's name (window.py
reads the whole area's survey from there); a smaller box once replaced it, 8 December 2026."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import dtm_heights
from osm_area import AREAS


class SurveyCache(unittest.TestCase):
    def test_other_box_keeps_its_own_file(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "none").mkdir()
            with mock.patch.object(dtm_heights, "CACHE", d), mock.patch.object(dtm_heights, "PACKAGES", d / "none"), \
                    mock.patch.object(dtm_heights, "LINES", d / "none"):
                dtm_heights.survey("praha", (14.398, 50.006, 14.406, 50.0135))
                self.assertFalse((d / "heights" / "praha.pkl").exists())
                self.assertEqual(len(list((d / "heights").glob("praha-*.pkl"))), 1)
                dtm_heights.survey("praha", AREAS["praha"])
                self.assertTrue((d / "heights" / "praha.pkl").exists())


if __name__ == "__main__":
    unittest.main()
