"""A tunnel reaches out of its portal only under ground that stands over its road
(structures.open_reach): Blanka's mouth by Trojský most opens onto a cutting, and the
fixed 12 m lay over the open ramp as the tunnel's floor, a dark slab across the lanes."""
import unittest

import numpy as np

import structures


def tunnel(x1):
    # A tunnel along y = 0 from x = 0 to x1, its road at 180 m, both ends on the ground.
    w = {"id": 1, "kind": "tunnel", "layer": -1, "mapped_layer": -1, "hw": "trunk", "w": 8.0,
         "pts": [(0.0, 0.0), (x1, 0.0)], "nodes": [10, 11], "grade": [True, True]}
    return w, (np.array([0.0, x1]), np.array([180.0, 180.0]))


class PortalReach(unittest.TestCase):
    def test_reaches_under_the_face_and_stops_at_the_open_cutting(self):
        # The hillside runs on 5 m past the portal at x = 0 (to x = -5), then the cutting
        # at the road's height; past x = 100 the hill comes all the way out (to x = 130).
        def ground(xs, ys):
            xs = np.asarray(xs, float)
            return np.where((xs > -5) & (xs < 130), 190.0, 180.3)
        w, prof = tunnel(100.0)
        self.assertEqual(structures.open_reach(w, 0, 180.0, structures.PORTAL, ground), 4.0)
        self.assertEqual(structures.open_reach(w, -1, 180.0, structures.PORTAL, ground), structures.PORTAL)
        out, _ = structures.pieces([w], [prof], [], ground, {}, None)
        x0, _, x1, _ = out[0].shape.bounds
        self.assertAlmostEqual(x0, -4.0)
        self.assertAlmostEqual(x1, 100.0 + structures.PORTAL)

    def test_no_reach_onto_a_street_at_the_portals_height(self):
        # Žižkovský tunel's mouth in Thámova: the street runs on level with the tunnel's floor.
        w, prof = tunnel(100.0)
        flat = lambda xs, ys: np.full(len(np.asarray(xs)), 180.2)  # noqa: E731
        self.assertEqual(structures.open_reach(w, 0, 180.0, structures.PORTAL, flat), 0.0)

    def test_outline_starts_back_inside_where_osms_portal_is_in_the_open(self):
        # Žižkovský tunel: OSM's way starts 10 m out in the street, in front of the face.
        def ground(xs, ys):
            xs = np.asarray(xs, float)
            return np.where(xs < 10, 180.2, 190.0)
        w, prof = tunnel(100.0)
        self.assertEqual(structures.open_reach(w, 0, 180.0, structures.PORTAL, ground, prof), -10.0)
        out, _ = structures.pieces([w], [prof], [], ground, {}, None)
        self.assertAlmostEqual(out[0].shape.bounds[0], 10.0)
        # Never more than OPEN_BACK in, whatever the ground.
        flat = lambda xs, ys: np.full(len(np.asarray(xs)), 180.2)  # noqa: E731
        out, _ = structures.pieces([w], [prof], [], flat, {}, None)
        self.assertAlmostEqual(out[0].shape.bounds[0], 0.0)

    def test_no_start_back_inside_up_the_slope_over_a_mouth(self):
        # Rohanské nábřeží: the lattice's ground rises 0.2 m a metre from the portal, over
        # 2.5 m only 13 m in. The outline starts back only where the ground is the road's.
        slope = lambda xs, ys: 180.2 + 0.2 * np.clip(np.asarray(xs, float), 0, None)  # noqa: E731
        w, prof = tunnel(100.0)
        self.assertEqual(structures.open_reach(w, 0, 180.0, structures.PORTAL, slope, prof), -2.0)

    def test_unknown_ground_keeps_the_reach(self):
        w, _ = tunnel(100.0)
        nan = lambda xs, ys: np.full(len(np.asarray(xs)), np.nan)  # noqa: E731
        self.assertEqual(structures.open_reach(w, 0, 180.0, structures.PORTAL, nan), structures.PORTAL)


if __name__ == "__main__":
    unittest.main()
