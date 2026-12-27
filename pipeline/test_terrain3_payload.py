"""What the game loads of a solved window (terrain3/payload.py), and that it is this that
terrain3.verify checks."""
import pickle
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from terrain3 import payload, verify
from terrain3.oracle import Expect, Mesh, Route, check

INDEX = {"origin": [0.0, 0.0]}


def flat(x0, y0, x1, y1, z=200.0):
    a, b, c, d = (x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)
    return [np.array([a, b, c], float), np.array([a, c, d], float)]


def solved(tris, level=0, kind="asphalt"):
    n = len(tris)
    mesh = types.SimpleNamespace(t=tris, owner=["road/w1"] * n, kind=[kind] * n, level=[level] * n, ground=[False] * n)
    return types.SimpleNamespace(mesh=mesh, profiles=[], decks=[])


def written(r, output, tile=100):
    with tempfile.TemporaryDirectory() as to:
        _, (t, owner, _) = payload.write(Path(to), r, {"lines": [], "ways": []}, output, tile, INDEX)
        return {f.name.split(".")[0]: f.read_bytes() for f in Path(to).glob("tiles/*")}, t, owner


class Tiles(unittest.TestCase):
    def test_a_tile_the_output_only_reaches_into_has_its_floor(self):
        """A strip 2 m past an edge, in faces whose middles are all on this side of it."""
        files, *_ = written(solved(flat(60, 10, 102, 90)), [[60, 10, 102, 90]])
        self.assertEqual(sorted(files), ["0_0", "1_0"])
        head, drawn, stood = payload.read(files["1_0"])
        self.assertEqual((head["rects"], drawn), ([[100, 10, 102, 90]], []))
        self.assertEqual([(l, len(t)) for l, t in stood], [(0, 2)])

    def test_no_tile_for_an_edge_s_rounding_nor_where_nothing_is(self):
        files, *_ = written(solved(flat(0, 0, 100, 100)), [[0, 0, 100 + 1e-9, 100 + 1e-9]])
        self.assertEqual(sorted(files), ["0_0"])
        files, *_ = written(solved(flat(0, 0, 90, 90)), [[0, 0, 190, 90]])
        self.assertEqual(sorted(files), ["0_0"])  # (nothing solved there: that tile's own ground stays)


class Loaded(unittest.TestCase):
    ROUTE = [Route("w1", "road", np.array([[62.0, 50, 200], [138, 50, 200]]), 1.0, 0.3, 3.0, floor=(0.3, 0.3))]

    def game(self, level):
        r = solved(flat(50, 40, 150, 60))
        r.mesh.level = level
        files, t, owner = written(r, [[50, 40, 150, 60]])
        return payload.loaded(files.values(), t, owner)

    def faults(self, game):
        found = check(self.ROUTE, Expect({"w1": 76.0}), *(Mesh(*game[k]) for k in ("render", "collision")))
        return {(p.check, p.mesh) for p in found["problems"]}

    def test_the_game_s_triangles_once_with_their_owners(self):
        game = self.game([0, 0])
        for k in ("render", "collision"):
            self.assertEqual((len(game[k][0]), game[k][1]), (2, ["road/w1"] * 2))
        self.assertEqual(self.faults(game), set())

    def test_a_street_that_is_drawn_and_has_no_floor_is_a_fault(self):
        self.assertEqual(self.faults(self.game([None, None])), {("support", "collision")})

    def test_verify_judges_each_on_its_own(self):
        """`verify.main` gives the checker the drawn and the stood-on triangles of the file."""
        game, seen = self.game([0, None]), {}
        with tempfile.TemporaryDirectory() as to:
            kept = {"t": np.zeros((0, 3, 3)), "owner": [], "game": game}
            (Path(to) / "italska.solve.pkl").write_bytes(pickle.dumps(kept))

            def judge(data, output, render, collision):
                seen.update(render=len(render.t), collision=len(collision.t))
                return {"routes": {}, "order": [], "joins": [], "problems": []}
            with mock.patch.multiple(verify, OUT=Path(to), judge=judge, load=lambda p: None), mock.patch.object(sys, "argv", ["verify", "--site", "italska"]), mock.patch("builtins.print"):
                with self.assertRaises(SystemExit) as end:
                    verify.main()
                self.assertEqual((end.exception.code, seen), (False, {"render": 2, "collision": 1}))
                del kept["game"]
                (Path(to) / "italska.solve.pkl").write_bytes(pickle.dumps(kept))
                with self.assertRaisesRegex(SystemExit, "build it again"):
                    verify.main()


if __name__ == "__main__":
    unittest.main()
