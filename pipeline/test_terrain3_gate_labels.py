"""The gate's lists (terrain3_compare/gate.py): what the first gate after L2 named too little, or under the
wrong heading. A label is matched within its tile, a fault without a measure hides no measured one, a tile
of two sets is named and summed once, and a block's reports have the region the tiles alone have."""
import json
import pickle
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

import test_terrain3_gate as T
from terrain3_compare import gate as G, measures as M

CLUSTERS, LABELS = "regions: new clusters over 0.5 m", "regions: new labels"


def tile(r, s, u, problems=None, others=None, **more):
    """Tile `u` of set `s` told anew, with what is not given as it was."""
    old = r["reports"][s][u]
    r["reports"][s][u] = T.report(old["stratum"], old["problems"] if problems is None else problems,
                                  [f for f in old["features"] if f["status"] not in ("clean", "faults")] if others is None else others, **more)


class Labels(T.Runs):
    def test_a_label_in_the_next_tile_excuses_none_here(self):
        """w1 fell back in tile 1_1 and still does; now it does in 2_1 too: new there, and named."""
        v, failed, _ = self.same(lambda r: tile(r, "regions", "2_1", others=[*r["reports"]["regions"]["2_1"]["features"][1:], {**T.FELL, "inside": 25.0}]))
        self.assertIn(LABELS, failed)
        self.assertEqual([n.split(" @")[0] for n in self.names(v, LABELS)], ["regions/2_1 OSM/w1+OSM/w2 fallback"])

    def test_a_label_that_moves_to_the_next_tile_is_one_gone_and_one_new(self):
        def move(r):
            tile(r, "regions", "1_1", others=[])
            tile(r, "regions", "2_1", others=[*r["reports"]["regions"]["2_1"]["features"][1:], T.FELL])
        v, failed, _ = self.same(move)
        item = next(i for i in v.items if i["item"] == LABELS)
        self.assertEqual((item["state"], item["changes"]["street"]), ("fail", [1, 1]))

    def test_what_is_solid_under_a_deck_is_a_place_and_may_lie_past_the_edge(self):
        f = lambda u, x: G.Fault(u, "street", "OSM/w1", G.PLACED, np.array([[x, 0, np.inf]]), (x, 0.0), frozenset({"OSM/w1"}), True)
        self.assertEqual([len(p) for p in G.matched([f("1_1", 249)], [f("2_1", 251)])], [1, 0, 0])
        self.assertIsNone(G.fresh(f("2_1", 251), [f("1_1", 249)]))

    def test_a_measured_fault_is_still_matched_past_the_edge(self):
        f = lambda u, x: G.Fault(u, "street", "OSM/w1", ("evidence",), np.array([[x, 0, 0.9]]), (x, 0.0), frozenset({"OSM/w1"}))
        self.assertEqual([len(p) for p in G.matched([f("1_1", 249)], [f("2_1", 251)])], [1, 0, 0])

    def test_labels_have_a_heading_of_their_own(self):
        def change(r):
            p = r["reports"]["regions"]["1_1"]["problems"]
            tile(r, "regions", "1_1", p + T.line("OSM/w20", "street", 1150, 2020, 3, 0.9), [T.FELL, {**T.FELL, "route": "OSM/w77"}])
        v, failed, _ = self.same(change)
        self.assertLessEqual({CLUSTERS, LABELS}, set(failed))
        self.assertEqual([[n.split()[1] for n in self.names(v, i)] for i in (CLUSTERS, LABELS)], [["OSM/w20"], ["OSM/w77"]])
        n = {i["item"]: i["changes"]["street"] for i in v.items if "changes" in i and i["item"].startswith("regions")}
        self.assertEqual(n, {CLUSTERS: [1, 0], LABELS: [1, 0]})

    def test_a_label_told_in_two_parts_is_not_called_small(self):
        """A chain cut in two where it was one: no new label to name, and not a cluster of under 0.5 m."""
        v, failed, _ = self.same(lambda r: tile(r, "regions", "1_1", others=[{**T.FELL, "route": "OSM/w1", "inside": 20.0}, {**T.FELL, "route": "OSM/w2", "inside": 20.0}]))
        self.assertNotIn(LABELS, failed)
        self.assertNotIn("regions: smaller new clusters", [i["item"] for i in v.items])
        self.assertIn("1 (of a route that had the label", next(i for i in v.items if i["item"] == "regions: labels told apart")["told"])

    def test_the_rule_for_a_grid_that_moves_lists_them_apart_too(self):
        def fell(r):
            tile(r, "regions", "1_1", others=[T.FELL, {**T.FELL, "route": "OSM/w77"}])
        v = G.grid(self.run_(), self.run_(fell), self.run_(fell))
        state = {i["item"]: i["state"] for i in v.items}
        self.assertEqual((state["R1: new clusters over 0.5 m in both"], state["R1: new labels in both"]), ("pass", "fail"))


class NoMeasure(T.Runs):
    """No floor at all along 10 m of w30 before; now it has one, 9 m off."""
    def pair(self, old, new):
        a, b = T.base(), T.base()
        for r, p in ((a, old), (b, new)):
            tile(r, "regions", "1_1", r["reports"]["regions"]["1_1"]["problems"] + p)
        self.n += 2
        v = G.same(G.Run(T.written(self.at / f"r{self.n}a", a)), G.Run(T.written(self.at / f"r{self.n}b", b)))
        return v, [i["item"] for i in v.items if i["state"] == "fail"]

    def test_it_hides_no_measured_fault(self):
        gone = T.line("OSM/w30", "footpath", 1150, 2020, 20, None, "support")
        v, failed = self.pair(gone, T.line("OSM/w30", "footpath", 1150, 2020, 20, 9.23))
        self.assertEqual(failed, [CLUSTERS])
        self.assertIn("[grown, without a measure before] footpath, 9.23 m", self.names(v, CLUSTERS)[0])

    def test_nor_beside_a_smaller_measured_one(self):
        old = T.line("OSM/w30", "footpath", 1150, 2020, 20, 2.36) + T.line("OSM/w30", "footpath", 1150, 2021, 20, None, "support")
        v, failed = self.pair(old, T.line("OSM/w30", "footpath", 1150, 2020, 20, 9.23))
        self.assertEqual((failed, len(self.names(v, CLUSTERS))), ([CLUSTERS], 1))
        self.assertEqual(self.pair(old, T.line("OSM/w30", "footpath", 1150, 2020, 20, 2.5))[1], [])

    def test_what_has_no_measure_in_both_is_no_new_fault(self):
        gone = T.line("OSM/w30", "footpath", 1150, 2020, 20, None, "support")
        self.assertEqual(self.pair(gone, gone)[1], [])
        self.assertEqual(self.pair(gone, T.line("OSM/w30", "footpath", 1150, 2020, 20, 0.4))[1], [])
        self.assertEqual(self.pair(T.line("OSM/w30", "footpath", 1150, 2020, 20, 9.0), gone)[1], [CLUSTERS])


class TwoSets(T.Runs):
    """Tile 1_1 is in the census and in the regions, the same solve in both."""
    def both(self, change, accepted=(), other=False):
        def shas(r, tag):
            for s in ("census", "regions"):
                r["reports"][s]["1_1"]["mesh sha"] = tag + (s if other else "")
        a, b = T.base(), T.base()
        for s in ("census", "regions"):
            change(b, s)
        shas(a, "a"), shas(b, "b")
        self.n += 2
        out = []
        for n, r in enumerate((a, b)):
            f = T.written(self.at / f"r{self.n}{n}", r)
            for s in ("census", "regions"):
                p = f / "measures" / s / "1_1.json"
                p.write_text(json.dumps({**json.loads(p.read_text(encoding="utf-8")), "mesh sha": r["reports"][s]["1_1"]["mesh sha"], "land": {"over 1 m": 20 + 6 * n}}), encoding="utf-8")
            out.append(G.Run(f))
        v = G.same(*out, accepted)
        return v, [i["item"] for i in v.items if i["state"] == "fail"]

    def worse(self, r, s):
        tile(r, s, "1_1", r["reports"][s]["1_1"]["problems"] + T.line("OSM/w20", "street", 1150, 2020, 3, 0.9), [T.FELL, {**T.FELL, "route": "OSM/w77"}])
        r["off"][s, "1_1"][100:103, 200:202] = -5.0

    def test_named_once_and_judged_in_both(self):
        v, failed = self.both(self.worse)
        for what, n in (("new clusters over 0.5 m", 1), ("new labels", 1), ("open land over 1 m off LiDAR", 1), ("no stratum worse", None)):
            self.assertLessEqual({f"census: {what}", f"regions: {what}"}, set(failed))
            if n:
                self.assertEqual([len(self.names(v, f"{s}: {what}")) for s in ("census", "regions")], [n, 0], what)
        self.assertIn("to be fixed or accepted by name: 1, 1 of them named under census", next(i for i in v.items if i["item"] == CLUSTERS)["told"])
        told = next(i for i in v.items if i["item"] == "all sets, each tile once")["told"]
        self.assertIn("3 tiles (1 more are the same solves in another set); track 2 -> 2 / street 3 -> 5 / footpath 1 -> 1; to be fixed or accepted by name: 1 clusters, 1 labels", told)
        self.assertIn("20 -> 26 m2; fallback 40.0 -> 80.0 m", told)

    def test_another_solve_of_the_tile_is_named_too(self):
        v, _ = self.both(self.worse, other=True)
        self.assertEqual([len(self.names(v, f"{s}: new labels")) for s in ("census", "regions")], [1, 1])
        self.assertNotIn("all sets, each tile once", [i["item"] for i in v.items])

    def test_accepted_once(self):
        keys = ["census/1_1 OSM/w20 evidence @1150.0,2020.0", "census/1_1 OSM/w77 fallback @5.0,5.0", "land census/1_1 @1200.5,2100.5"]
        v, failed = self.both(self.worse, [{"key": k, "why": "right", "by": "the owner", "size": z} for k, z in zip(keys, ([0.9, 3], ["none", 1], [6, 5.0]))])
        self.assertEqual({f.split(": ")[1] for f in failed}, {"no stratum worse", "route status, metres inside each tile"})
        self.assertNotIn("accepted names", [i["item"] for i in v.items])


class Strata(unittest.TestCase):
    def test_a_tile_of_two_regions_has_the_first(self):
        from terrain3_compare import photo_drawn as P
        with mock.patch.object(P, "REGIONS", {"R1": [[1, 2, 1, 2]], "R2": [[5, 5, 5, 5]], "R6": [[2, 3, 2, 3]]}):
            self.assertEqual({k: v for k, v in M.strata().items() if k in ("1_1", "2_2", "3_3", "5_5")}, {"1_1": "R1", "2_2": "R1", "3_3": "R6", "5_5": "R2"})

    def test_every_tile_of_the_judged_regions_is_told_as_theirs(self):
        from terrain3_compare.photo_drawn import tiles
        got = M.strata()
        for r in ("R1", "R2"):
            self.assertEqual({got["%d_%d" % t] for t in tiles(r)}, {r})

    def test_the_report_of_a_blocks_tile_has_it(self):
        """As the command writes it, a refused solve standing for any."""
        with tempfile.TemporaryDirectory() as f:
            f = Path(f)
            (f / "solves").mkdir()
            (f / "index.json").write_text("{}", encoding="utf-8")
            (f / "solves" / "R1-61_65.pkl").write_bytes(pickle.dumps({"error": "no", "cls": "Infeasible", "tiles": [[61, 65]]}))
            class Now:
                def __init__(self, n): pass
                def __enter__(self): return self
                def __exit__(self, *a): return False
                def submit(self, g, *a): return types.SimpleNamespace(result=lambda: g(*a))
            with mock.patch("terrain3.spikes.records.MAP", f), mock.patch("terrain3.verdict.ensure_store", lambda n: f), mock.patch.object(M, "ProcessPoolExecutor", Now), \
                    mock.patch.object(M, "as_completed", list), mock.patch.object(sys, "argv", ["m", str(f / "solves"), str(f / "out"), "--reports", str(f / "rep")]), mock.patch("builtins.print"):
                M.main()
            self.assertEqual(json.loads((f / "rep" / "61_65.json").read_text(encoding="utf-8"))["stratum"], "R1")


if __name__ == "__main__":
    unittest.main()
