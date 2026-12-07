"""A held patch (tin_tiles.surface) keeps the city pass on the ways a face crosses, not
on the ground round them where the LiDAR and IPR's dense model agree: the tram's walled
ramp by Mezi Vodami, a flat top with vertical sides in both models, came out as the
lattice's mound from the paths beside and under it (December 2026)."""
import unittest

import numpy as np

import tin_tiles

G = 0.5
BOX = (0.0, 0.0, 60.0, 60.0)
N = int((BOX[2] - BOX[0]) / G) + 1


def ramp(xs, ys):
    """Both models: a ramp 10 m wide and 6 m high with vertical sides, along y."""
    xs = np.asarray(xs, float)
    return np.where((xs >= 25) & (xs <= 35), 106.0, 100.0)


def mound(xs):
    """The city pass: the lattice's 4 m can only draw it as a mound."""
    return 100 + 6 * np.clip(1 - np.abs(np.asarray(xs, float) - 30) / 8, 0, 1)


class Dense:
    def heights(self, box, nx, ny, g):
        xs = box[0] + np.arange(nx) * g
        return np.tile(ramp(xs, 0), (ny, 1))


def target():
    xs = BOX[0] + np.arange(N) * G
    ys = BOX[1] + np.arange(N) * G
    X, Y = np.meshgrid(xs, ys)
    paved = np.abs(Y - 30) <= 1.5  # a path across the ramp
    meta = dict(nx=N, ny=N, grid=G, box=list(BOX), i=0, j=0)
    return dict(meta=meta, h=mound(X), side=np.zeros((N, N), np.uint8), paved=paved, lines=np.zeros((0, 6)))


class HeldRampTests(unittest.TestCase):
    def surface(self):
        t = target()
        # The path crosses the ramp's walls by a bridge (its deck beside the path, 33–40 m
        # north), so a face across its middle holds the city pass round it.
        tile = dict(walk=[dict(u="a", v="b", pts=[[0.0, 30.0], [60.0, 30.0]], width=3.0)],
                    structures=[dict(kind="bridge", level=1, polys=[[[[25, 33], [35, 33], [35, 40], [25, 40], [25, 33]]]])])
        held = tin_tiles.held_ground(lambda k: tile if k == "0_0" else None, 0, 0)
        targets = lambda i, j: t if (i, j) == (0, 0) else None  # noqa: E731
        new, *_ = tin_tiles.surface(t, targets, Dense(), ramp, set(), [], held)
        at = lambda x, y: float(new[int(round((y - BOX[1]) / G)), int(round((x - BOX[0]) / G))])  # noqa: E731
        return at

    def test_the_ramp_beside_the_path_is_the_models_walled_box(self):
        at = self.surface()
        for x in (26.0, 30.0, 34.0):
            self.assertAlmostEqual(at(x, 18.0), 106.0, delta=0.3, msg=f"the ramp's top at x {x}")
        self.assertAlmostEqual(at(23.0, 18.0), 100.0, delta=0.3, msg="the ground at its foot")
        self.assertGreater(at(25.5, 18.0) - at(24.0, 18.0), 4.0, msg="a wall, not a slope")

    def test_the_path_across_it_keeps_the_city_pass(self):
        at = self.surface()
        self.assertAlmostEqual(at(27.0, 30.0), float(mound(27.0)), delta=0.3)


if __name__ == "__main__":
    unittest.main()
