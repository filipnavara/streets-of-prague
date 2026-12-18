"""Small synthetic checks for the benchmark, independent of Prague map files."""

import unittest
from types import SimpleNamespace

import numpy as np
from shapely import Point
from terrain_audit import options
from terrain_audit_report import classify, surveyed_pair


class AuditTests(unittest.TestCase):
    def test_survey_requires_matching_samples_and_distinguishes_missing_coverage(self):
        x, y = np.meshgrid(np.arange(-1.0, 1.1, 0.5), np.arange(0.0, 2.1, 0.5))
        xy = np.stack([x, y], axis=-1)
        survey = SimpleNamespace(window=lambda *_: (xy, {0: {}}))
        route = {'id': 'test', 'name': 'street', 'level': 0, 'half': 1}
        scan = {'samples': 25, 'pass': True, 'rise': 0, 'kink': 0, 'cross': 0}
        grid = [[a, b, 0, 0] for a, b in xy.reshape(-1, 2)]
        before = {'grid': grid, 'scan': scan, 'drive': {}}
        after = dict(before, grid=[p.copy() for p in grid])
        result = surveyed_pair(route, [before, after], survey)
        self.assertEqual([p['diagnosis'] for p in result['phases']], ['No coverage'] * 2)
        after['grid'][1][0] += 0.5
        with self.assertRaisesRegex(ValueError, 'Different scan coordinates'):
            surveyed_pair(route, [before, after], survey)
        after['grid'].pop()
        with self.assertRaisesRegex(ValueError, 'Incomplete grid'):
            surveyed_pair(route, [before, after], survey)

    def test_selects_ground_to_deck_in_travel_order(self):
        def edge(u, v, level):
            return {
                'id': str(u),
                'u': u,
                'v': v,
                'pts': [(u, 0), (v, 0)],
                'hw': 'primary',
                'width': 7,
                'level': level,
            }

        tile = {'drive': [edge(-60, 0, 0), edge(0, 60, 1)]}
        m = SimpleNamespace(
            tile_of=lambda *_: (0, 0),
            tile=lambda x, y: tile if x == y == 0 else None,
            _tiles={},
            heights=lambda x, y: np.zeros_like(x),
        )
        choices = options(m, (0, 0), Point(200, 200).buffer(1))
        _, route = choices['bridge']
        self.assertEqual(route['edges'], ['-60', '0'])
        np.testing.assert_allclose(route['xy'][::14, 0], [-42, 0, 42])
        self.assertFalse(options(m, (0, 0), Point(0, 0).buffer(5)))

    def test_off_strip_lift_is_still_a_failed_drive(self):
        route = {'line': [[50, 14], [50, 14.001]], 'half': 2}
        scan = {'pass': True, 'kink': 0.0, 'cross': 0.0, 'rise': 0.0}
        drive = {
            'pass': False,
            'lift': 0.06,
            'liftAt': [50.00003, 14.0005],
            'kink': 0.0,
            'bend': 0.0,
            'arrived': True,
            'strayed': 3.3,
        }
        flags = classify(route, {'scan': scan, 'drive': drive})
        self.assertFalse(flags['clean'])
        self.assertEqual(flags['outside'], ['lift'])
        self.assertEqual(flags['scan'], [])


if __name__ == '__main__':
    unittest.main()
