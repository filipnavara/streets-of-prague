"""The height fit on small made cases."""
import unittest

import numpy as np

from terrain3.fit import Infeasible, Row, Strip, add, evaluate, place, solve


def observe(strip, points, sigma=0.05, **k):
    return [Row(strip.row(s), z, sigma, **k) for s, z in points]


class Fit(unittest.TestCase):
    def test_one_wrong_height_does_not_move_the_track(self):
        a = Strip("a", 100, 10)
        place([a])
        points = [(s, 200 + 0.01 * s) for s in range(0, 101, 10)]
        points[0] = (0, 197.3)  # as at the end of one surveyed axis
        z, _ = solve([a], observe(a, points))
        for s in (0, 5, 50):
            self.assertAlmostEqual(evaluate(z, a.row(s)), 200 + 0.01 * s, delta=0.05)

    def crest(self, top, wide, bend, wrong=(), length=120.0):
        """The most a street's fit is off a crest (`top` m high, `wide` m from foot to foot) that LiDAR has every
        2 m. `wrong`: other readings [(station, height over 200, sigma)]."""
        a = Strip("a", length, 8.0, 20.0, bend)
        place([a])
        true = lambda s: 200 + top * max(0.0, 1 - abs(s - 60) / (wide / 2))
        s = np.arange(0, length + 0.1, 2.0)
        z, _ = solve([a], observe(a, [(v, true(v)) for v in s], 0.1) + [Row(a.row(v), 200 + h, sigma) for v, h, sigma in wrong])
        return max(abs(evaluate(z, a.row(v)) - true(v)) for v in np.arange(0, length, 0.5))

    def test_a_street_may_bend_as_the_citys_do(self):
        from terrain3.plan import SHAPE
        self.assertLess(self.crest(0.8, 32.0, SHAPE["road"][2]), 0.3)
        self.assertLess(self.crest(1.2, 40.0, SHAPE["road"][2]), 0.3)

    def test_a_street_does_not_follow_every_reading(self):
        from terrain3.plan import SHAPE
        a = Strip("a", 120.0, *SHAPE["road"])
        place([a])
        z, _ = solve([a], observe(a, [(s, 200 + 0.1 * (-1) ** (s // 8)) for s in range(0, 121, 2)], 0.1))
        g = [evaluate(z, a.row(s, slope=True)) for s in np.arange(16, 104, 0.5)]
        self.assertLess(max(g) - min(g), 0.0024)

    def test_a_track_bends_less_than_a_street(self):
        from terrain3.plan import SHAPE
        self.assertGreater(self.crest(1.0, 32.0, SHAPE["tram"][2]), self.crest(1.0, 32.0, SHAPE["road"][2]) + 0.1)

    def test_clearance_is_kept_and_shared(self):
        up, low = Strip("up", 80, 8), Strip("low", 80, 8)
        place([up, low])
        rows = observe(up, [(s, 205.0) for s in range(0, 81, 10)]) + observe(low, [(s, 200.0) for s in range(0, 81, 10)])
        gap = add(up.row(37.3), low.row(41.7))
        z, report = solve([up, low], rows, [(gap, 5.6, {"what": "clearance"})])
        self.assertAlmostEqual(evaluate(z, gap), 5.6, places=3)
        # As sure of one as of the other: each gives way as much.
        self.assertAlmostEqual(evaluate(z, up.row(37.3)) - 205, 200 - evaluate(z, low.row(41.7)), delta=0.02)
        self.assertEqual([a["what"] for a in report["active"]], ["clearance"])

    def test_limits_broken_between_knots_are_found(self):
        a = Strip("a", 60, 10)
        place([a])
        rows = observe(a, [(s, 200.0) for s in range(0, 61, 5)])

        def search(z):
            s = np.arange(0, 60.01, 0.25)
            h = [evaluate(z, a.row(v)) - 0.2 * np.exp(-((v - 33.4) / 2) ** 2) - 200 for v in s]
            k = int(np.argmin(h))
            return [(a.row(s[k]), 200 + 0.2 * np.exp(-((s[k] - 33.4) / 2) ** 2), {"what": f"hump at {s[k]}"})] if h[k] < -1e-4 else []
        z, _ = solve([a], rows, search=search)
        for v in np.arange(0, 60, 0.05):
            self.assertGreater(evaluate(z, a.row(v)), 200 + 0.2 * np.exp(-((v - 33.4) / 2) ** 2) - 2e-3)

    def test_contradiction_names_its_witnesses(self):
        up, low = Strip("up", 40, 8), Strip("low", 40, 8)
        place([up, low])
        rows = observe(up, [(0, 205), (40, 205)]) + observe(low, [(0, 200), (40, 200)])
        limits = [(add(up.row(20), low.row(20)), 6.0, {"what": "clearance"}),
                  ({k: -v for k, v in up.row(20).items()}, -204.0, {"what": "roof over the upper route"}),
                  (low.row(20), 199.5, {"what": "sewer under the lower route"}),
                  (low.row(35), 190.0, {"what": "not part of it"})]
        with self.assertRaises(Infeasible) as e:
            solve([up, low], rows, limits)
        self.assertEqual({w["what"] for w in e.exception.witnesses}, {"clearance", "roof over the upper route", "sewer under the lower route"})

    def test_crossfall(self):
        a = Strip("a", 60, 10, cross=20)
        place([a])
        rows = [Row(a.row(s, t), 200 + 0.025 * t, 0.03) for s in range(0, 61, 6) for t in (-4, 3)]
        z, _ = solve([a], rows)
        self.assertAlmostEqual(evaluate(z, a.row(30, 4)) - evaluate(z, a.row(30, -4)), 0.2, delta=0.01)

    def test_fixed_values_from_the_joint_fit_give_it_back(self):
        # Two routes, one over the other, with the clearance binding: half of the unknowns
        # pinned at the joint fit's values leave the rest where the joint fit had them.
        up, low = Strip("up", 80, 8, cross=20), Strip("low", 80, 8)
        place([up, low])
        rows = [Row(up.row(s, t), 205.0 + 0.02 * t, 0.05, False) for s in range(0, 81, 10) for t in (-3, 3)]
        rows += [Row(low.row(s), 200.0 + 0.002 * s, 0.05, False) for s in range(0, 81, 10)]
        gap = add(up.row(37.3), low.row(41.7))
        limits = [(gap, 5.6, {"what": "clearance"})]
        z, report = solve([up, low], rows, limits)
        self.assertEqual([a["what"] for a in report["active"]], ["clearance"])
        for pinned in (range(up.base, up.base + up.n + up.m), range(low.base, low.base + 6), [up.base + 4, low.base + 7]):
            fixed = {k: z[k] for k in pinned}
            again, r = solve([up, low], rows, limits, fixed=fixed)
            self.assertEqual(r["fixed"], len(fixed))
            self.assertLess(np.abs(again - z).max(), 1e-6)
            for k in fixed:
                self.assertEqual(again[k], z[k])

    def test_fixed_values_that_break_a_limit_are_infeasible(self):
        up, low = Strip("up", 40, 8), Strip("low", 40, 8)
        place([up, low])
        rows = observe(up, [(0, 205), (40, 205)], robust=False) + observe(low, [(0, 200), (40, 200)], robust=False)
        limits = [(add(up.row(20), low.row(20)), 5.6, {"what": "clearance"}),
                  (low.row(20), 199.5, {"what": "sewer under the lower route"})]
        z, _ = solve([up, low], rows, limits)
        fixed = {k: z[k] - 2.0 for k in range(up.base, up.base + up.n)}  # (the upper route 2 m lower)
        with self.assertRaises(Infeasible) as e:
            solve([up, low], rows, limits, fixed=fixed)
        self.assertEqual({w["what"] for w in e.exception.witnesses}, {"clearance", "sewer under the lower route"})
        # And a limit on pinned unknowns alone is checked as it stands.
        with self.assertRaises(Infeasible):
            solve([up, low], rows, [(up.row(20), 210.0, {"what": "roof"})], fixed=fixed)

    def test_knots_on_global_stations(self):
        # One route, cut from two windows: the whole of it, and from global station 37 on.
        h = 10.0
        whole, tail = Strip("a", 100, h), Strip("a", 63, h, shift=37 % h)
        self.assertTrue(all(abs(((c + 37) / h) - round((c + 37) / h)) < 1e-9 for _, c, _ in tail.anchors()))
        place([whole]), place([tail])
        truth = lambda g: 200 + 0.03 * g + 0.4 * np.sin(g / 15)
        rows = [Row(whole.row(g), truth(g), 0.05, False) for g in np.arange(0, 100.1, 2.5)]
        z, _ = solve([whole], rows)
        key = {round(c / h): k for k, c, _ in whole.anchors()}
        fixed = {k: z[key[round((c + 37) / h)]] for k, c, _ in tail.anchors() if c + 37 <= 60}
        rows = [Row(tail.row(g - 37), truth(g) + 0.3, 0.05, False) for g in np.arange(37, 100.1, 2.5)]  # (other evidence)
        again, _ = solve([tail], rows, fixed=fixed)
        for g in np.arange(37, 50, 0.5):
            self.assertAlmostEqual(evaluate(again, tail.row(g - 37)), evaluate(z, whole.row(g)), places=9)


if __name__ == "__main__":
    unittest.main()
