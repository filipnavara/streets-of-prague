"""Near a wall, the mesh takes each side's height from the models a few metres out
(tin_tiles.wall_sides), where the LiDAR bears that out, not the 4 m lattice's: the tram's
walled ramp by Mezi Vodami had its 5 m east wall smeared into a 1.5 m step and a grass
bank (December 2026). Where IPR's dense model lacks a wall that the LiDAR and the lattice
have (a pit in a hillside), the lattice stays."""
import unittest

import numpy as np

import tin_tiles

G = 0.5
BOX = (0.0, 0.0, 40.0, 40.0)
N = int((BOX[2] - BOX[0]) / G) + 1
WALL = 20.0  # the wall runs north along x = 20 m: the terrace (201 m) west of it, the foot (196 m) east
TOP, FOOT = 201.0, 196.0


def step(xs, width=1.0):
    """A wall's step at WALL, smeared over `width` m as a 1 m raster smears it."""
    xs = np.asarray(xs, float)
    return FOOT + (TOP - FOOT) * np.clip((WALL + width / 2 - xs) / width, 0, 1)


class Dense:
    def __init__(self, flat=False):
        self.flat = flat

    def heights(self, box, nx, ny, g):
        xs = box[0] + np.arange(nx) * g
        row = np.full(nx, TOP) if self.flat else step(xs, 0.5)
        return np.tile(row, (ny, 1))


def target(hl, hr, lattice):
    xs = BOX[0] + np.arange(N) * G
    X, _ = np.meshgrid(xs, BOX[1] + np.arange(N) * G)
    side = np.where(X < WALL, 2, 0).astype(np.uint8)
    ys = np.arange(0.0, 40.0 + 1e-9, 0.25)
    lines = np.c_[np.full(len(ys), WALL), ys, np.full(len(ys), hl), np.full(len(ys), hr),
                  np.full(len(ys), 2), np.zeros(len(ys))]  # (north: its left is the west)
    meta = dict(nx=N, ny=N, grid=G, box=list(BOX), i=0, j=0, lengths=[len(ys)])
    return dict(meta=meta, h=lattice(X), side=side, paved=np.zeros((N, N), bool), lines=lines)


def run(t, dense, scan=lambda x, y: step(x)):
    targets = lambda i, j: t if (i, j) == (0, 0) else None  # noqa: E731
    held = tin_tiles.held_ground(lambda k: {} if k == "0_0" else None, 0, 0)
    new, lines, *_ = tin_tiles.surface(t, targets, dense, scan, set(), [], held)
    at = lambda x, y: float(new[int(round((y - BOX[1]) / G)), int(round((x - BOX[0]) / G))])  # noqa: E731
    return at, lines


class WallSidesTests(unittest.TestCase):
    def test_a_smeared_wall_takes_the_models_top_and_foot(self):
        # The lattice: the wall as a slope over 8 m, and the outline's step 1.5 m.
        smear = lambda X: FOOT + (TOP - FOOT) * np.clip((WALL + 4 - X) / 8, 0, 1)  # noqa: E731
        at, lines = run(target(199.5, 198.0, smear), Dense())
        for y in (10.0, 20.0, 30.0):
            self.assertAlmostEqual(at(19.0, y), TOP, delta=0.3, msg="the top beside the wall")
            self.assertAlmostEqual(at(21.0, y), FOOT, delta=0.3, msg="the foot beside the wall")
            self.assertAlmostEqual(at(23.0, y), FOOT, delta=0.3, msg="the foot further out")
        mid = len(lines) // 2
        self.assertAlmostEqual(float(lines[mid, 2]), TOP, delta=0.3)
        self.assertAlmostEqual(float(lines[mid, 3]), FOOT, delta=0.3)

    def test_a_wall_the_dense_model_lacks_keeps_the_lattice(self):
        # A pit: the LiDAR and the lattice have the step, the dense model is level at the top.
        sharp = lambda X: np.where(X < WALL, TOP, FOOT)  # noqa: E731
        at, lines = run(target(TOP, FOOT, sharp), Dense(flat=True))
        mid = len(lines) // 2
        self.assertAlmostEqual(float(lines[mid, 3]), FOOT, delta=0.01, msg="the outline's foot is the lattice's")
        self.assertAlmostEqual(at(20.5, 20.0), FOOT, delta=0.3, msg="the foot by the wall is the lattice's")

    def test_nothing_changes_near_the_tiles_edge(self):
        # The sides' labels are each tile's own: near a seam the two tiles would judge the
        # wall apart, so neither moves anything there.
        smear = lambda X: FOOT + (TOP - FOOT) * np.clip((WALL + 4 - X) / 8, 0, 1)  # noqa: E731
        at, lines = run(target(199.5, 198.0, smear), Dense())
        self.assertAlmostEqual(at(21.0, 2.0), float(smear(21.0)), delta=0.05, msg="2 m from the edge: as it was")
        self.assertAlmostEqual(at(21.0, 20.0), FOOT, delta=0.3, msg="in the middle: the foot")
        self.assertAlmostEqual(float(lines[4, 3]), 198.0, delta=0.01, msg="the outline 1 m from the edge: as it was")


if __name__ == "__main__":
    unittest.main()
