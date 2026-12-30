"""The solver's and checker's faster paths against the code they replaced (terrain3_reference.py,
test-only): the same answers, bit for bit, on random input and on made-up scenes placed where a
mistake would show.

    .venv/bin/python -m unittest test_terrain3_exact
"""
import unittest
import warnings
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

import numpy as np
import shapely

import terrain3_reference as R
from terrain3 import build as B
from terrain3 import ground as G
from terrain3 import plan as PL  # (the module that calls `build.nearest_of` and the rest: where `shadowed` puts its own)
from terrain3.corridors import MODES, Corridor, Lidar
from terrain3.solid import Profile, Surface, blend


def same(a, b):
    """Bit for bit (NaN as NaN, -0 as -0)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and a.tobytes() == b.tobytes()


def profile(c, rng=None, nan=False, cross=True, h=None):
    """A made-up solved corridor: spline knots every 5 m (random, or `h` and rising 5 cm over
    its length), and a cross fall."""
    p = Profile.__new__(Profile)
    p.c, p.bed, p.need = c, c.need["bed"], c.need
    n = int(np.ceil(c.line.length / 5.0)) + 4 if np.isfinite(c.line.length) else 44
    p.h = 200 + np.cumsum(rng.normal(0, 0.4, n)) if h is None else h + np.linspace(0, 0.05, n)
    if nan:
        p.h[n // 2] = np.nan
    p.f = (rng.normal(0, 0.02, n) if rng is not None else np.full(n, 0.01)) if cross else np.zeros(0)
    p.step = p.cross = 5.0
    p.shift = p.cshift = 0.0
    return p


def corridors(rng, k=24, size=300.0, cut=True):
    out = []
    for i in range(k):
        a = rng.uniform(0, size, 2)
        pts = a + np.cumsum(rng.normal(0, 25, (rng.integers(2, 6), 2)), 0)
        c = Corridor(f"c{i}", "road" if i % 3 else "walk", shapely.LineString(pts), [f"c{i}"])
        if cut and i == 0:
            c.cuts = (0.0, c.line.length)  # (a street cut where it went into a tunnel: its ends count farther)
        out.append(c)
    return out


def straight(name, mode, a, b):
    return Corridor(name, mode, shapely.LineString([a, b]), [name])


@contextmanager
def unguarded():
    """Every surface pruned, whatever its members: what the guard is there to prevent."""
    with mock.patch.object(Surface, "pruned", property(lambda self: True)):
        yield


class Pruning(unittest.TestCase):
    """`Surface.on_side` and `Surface.at` read only the members that can count."""

    def surface(self, seed, nan=False, extra=0.0):
        rng = np.random.default_rng(seed)
        cs = corridors(rng)
        ms = [profile(c, rng, nan=nan and i == 5, cross=i % 2 == 0) for i, c in enumerate(cs)]
        return Surface("s", ms, 0, "street", extra), rng

    def test_at_pruned_is_at_whole_on_random_points(self):
        for seed in range(6):
            s, rng = self.surface(seed, extra=4.0 * (seed % 2))
            self.assertTrue(s.pruned)
            p = rng.uniform(-30, 330, (3000, 2))
            # (and on the lines themselves, at their ends, and just past a cut end)
            c0 = s.members[0].c.line
            p = np.vstack([p, shapely.get_coordinates(c0), shapely.get_coordinates(c0) + rng.normal(0, 0.5, (len(c0.coords), 2))])
            want = R.at(s, p)
            self.assertTrue(same(s._blended(p), want), seed)
            self.assertTrue(same(s._blended_full(p), want), seed)
            self.assertTrue(same(s.at(p), want), seed)

    def test_on_side_pruned_is_on_side_whole(self):
        pruned = 0
        for seed in range(4):
            s, rng = self.surface(seed, extra=4.0 * (seed % 2))
            here = lambda q: q[0] < 150
            for n in range(150):
                centre = rng.uniform(-20, 320, 2)
                xy = centre + rng.uniform(-1.5, 1.5, (6, 2))
                for seen, h in ((np.nan, None), (rng.uniform(190, 215), None), (rng.uniform(190, 215), here)):
                    self.assertTrue(same(s.on_side(xy, centre, seen, h), R.on_side(s, xy, centre, seen, h)), (seed, n, seen))
                lines = [m.c.line for m in s.members]
                reach = np.array([m.need["sheet"] for m in s.members]) + s.extra
                pruned += len(s._within(xy, reach, lines)) < len(s.members)
        self.assertGreater(pruned, 0)  # (or the test reads nothing pruned)

    def test_on_side_told_which_member_is_the_nearest(self):
        """`first` (`Surface.reached`): each member within its reach of the middle, not only the
        nearest, and with a height seen there, which may choose yet another."""
        told = other = 0
        for seed in range(4):
            s, rng = self.surface(seed, extra=4.0 * (seed % 2))
            for n in range(60):
                centre = shapely.get_coordinates(s.members[n % len(s.members)].c.line.interpolate(0.5, normalized=True))[0] + rng.uniform(-3, 3, 2)
                xy = centre + rng.uniform(-1.5, 1.5, (6, 2))
                d, z, _, reach, _ = s._nearest_to(centre)
                plain = s.on_side(xy, centre)
                for k in np.flatnonzero(d < reach).tolist():
                    for seen, h in ((np.nan, None), (z[k] + 9, None), (z[k] - 2, lambda q: False)):
                        got = s.on_side(xy, centre, seen, h, k)
                        self.assertTrue(same(got, R.on_side(s, xy, centre, seen, h, k)), (seed, n, k, seen))
                        told += k != np.argmin(d) and not same(got, plain)
                        other += np.isfinite(seen) and not same(got, s.on_side(xy, centre, first=k))
        self.assertGreater(told, 20)   # (or `first` makes no difference here)
        self.assertGreater(other, 20)  # (nor does what is seen)

    def test_a_member_with_a_nan_height_turns_pruning_off_for_its_surface(self):
        s, rng = self.surface(3, nan=True)
        self.assertFalse(s.pruned)
        p = rng.uniform(-30, 330, (3000, 2))
        whole = R.at(s, p)
        self.assertTrue(same(s.at(p), whole))
        # (Pruned, 0 x NaN would be left out: that is why it is off.)
        self.assertFalse(same(s._blended(p), whole))
        for n in range(40):
            centre = rng.uniform(-20, 320, 2)
            xy = centre + rng.uniform(-1.5, 1.5, (6, 2))
            self.assertTrue(same(s.on_side(xy, centre, 200.0), R.on_side(s, xy, centre, 200.0)))

    def test_the_nearest_beyond_its_reach_is_read(self):
        """A path 3 m off (its reach is 2 m) is nearer than a road 3.2 m off: it is the nearest,
        though the first pass (members within reach) does not read it."""
        walk, road = straight("w", "walk", (-50, 0), (50, 0)), straight("r", "road", (-50, 6.2), (50, 6.2))
        s = Surface("s", [profile(road, h=203.0, cross=False), profile(walk, h=200.0, cross=False)], 0, "street")
        centre = np.array([0.0, 3.0])
        xy = centre + np.array([[0, 0], [0.5, 0.2], [-0.5, -0.3], [1.0, 0.4]])
        got = s.on_side(xy, centre)
        self.assertTrue(same(got, R.on_side(s, xy, centre)))
        self.assertLess(np.abs(got - 200.0).max(), 0.06)  # (the path's level, not the road's)

    def test_a_member_within_its_reach_not_the_nearest_is_chosen_by_seen(self):
        """The nearest street is 4.5 m off (beyond LANES), so `on_side` looks among the members
        within their reach (`can`) for the one as high as the ground is seen. The other street is
        that one, just inside its reach (by 1 cm to 45 cm, with and without `extra`): its distance
        must be read, though it is neither the nearest nor within its reach less half a metre."""
        for extra in (0.0, 4.0):
            for inside in (0.01, 0.05, 0.2, 0.45):
                reach = MODES["road"]["sheet"] + extra
                a = straight("a", "road", (-100, 0), (100, 0))
                b = straight("b", "road", (-100, 4.5 + reach - inside), (100, 4.5 + reach - inside))
                s = Surface("s", [profile(a, h=200.0), profile(b, h=203.0)], 0, "street", extra)
                xy = np.array([[0, 4.5], [1, 5.0], [-1, 4.0], [2, 6.0]], float)
                got, want = s.on_side(xy, xy[0], 203.0), R.on_side(s, xy, xy[0], 203.0)
                self.assertTrue(same(got, want), (extra, inside))
                self.assertGreater(want[0], 202.0, (extra, inside))  # (b's level, not a's)


class Ties(unittest.TestCase):
    """Of members equally near a point, the first gives `near` (the level the others are weighed
    against, and the height where none weighs): twins on one line, and two lines either side of
    the point at one distance, each pair at heights more than ALIKE apart."""

    def check(self, ms, p):
        for order in (ms, ms[::-1]):
            s = Surface("s", list(order), 0, "street")
            self.assertTrue(s.pruned)
            want = R.at(s, p)
            self.assertTrue(same(s._blended(p), want))
            self.assertTrue(same(s._blended_full(p), want))
            self.assertTrue(same(s.at(p), want))
            for centre in p[:: max(1, len(p) // 6)]:
                for seen in (np.nan, 200.5):
                    self.assertTrue(same(s.on_side(p[:4], centre, seen), R.on_side(s, p[:4], centre, seen)))
        # (and the order does tell: the first gives near)
        self.assertFalse(same(R.at(Surface("s", list(ms), 0, "street"), p), R.at(Surface("s", list(ms[::-1]), 0, "street"), p)))

    def test_twins_at_two_heights(self):
        a = straight("a", "road", (-50, 0), (50, 0))
        twin = Corridor("twin", "road", a.line, ["twin"])
        x = np.linspace(-40, 40, 41)
        near = np.column_stack([x, np.tile([0.0, 0.5, -2.0, 6.0], 11)[:41]])   # (within reach: weighed)
        far = np.column_stack([x, np.full(41, 30.0)])                          # (beyond it: `near` itself)
        self.check([profile(a, h=200.0, cross=False), profile(twin, h=200.6, cross=False)], np.vstack([near, far]))

    def test_two_lines_as_near_at_two_heights(self):
        a, b = straight("a", "road", (-50, 3), (50, 3)), straight("b", "road", (-50, -3), (50, -3))
        x = np.linspace(-40, 40, 41)
        p = np.vstack([np.column_stack([x, np.zeros(41)]),                    # (on the middle line: weighed)
                       np.column_stack([60 + np.arange(8) * 5.0, np.zeros(8)])])  # (past both ends, beyond reach: `near` itself)
        ms = [profile(a, h=200.0, cross=False), profile(b, h=200.6, cross=False)]
        d = [R.locate(m.c, p)[2] for m in ms]
        self.assertTrue(same(d[0], d[1]))  # (as near, exactly)
        self.check(ms, p)


class Guard(unittest.TestCase):
    """A surface with a member whose heights, cross fall or bed are not all finite is read whole.
    Placed where it matters: two members weigh at the points, the bad one is beyond its reach
    there, so pruned it would be left out, and whole it makes the blend fall back to the
    nearest (0 x NaN)."""

    def triad(self, bad, value=np.nan, at=2):
        """The two roads and the bad one (`bad`: "h", "f" or "bed" set to `value`), the bad one
        at place `at` among the members."""
        a, b = straight("a", "road", (0, -50), (0, 50)), straight("b", "road", (-50, 0), (50, 0))
        c = straight("c", "road", (-50, 30), (50, 30))
        ms = [profile(a, h=200.0), profile(b, h=200.1), profile(c, h=199.0)]
        m = ms[2]
        if bad == "h":
            m.h[9:13] = value   # (the knots round station 50, the nearest to the origin)
        elif bad == "f":
            m.f[9:13] = value
        elif bad == "bed":
            m.bed = value
        ms.insert(at, ms.pop(2))
        return Surface("s", ms, 0, "street")

    POINTS = np.array([[0, 0], [1, 1], [-1.5, 0.5], [2, -2], [0.3, 0.2], [-3, -1]], float)

    def test_each_kind_of_non_finite_member_reads_the_surface_whole(self):
        """NaN, inf and -inf, in the heights, the cross fall or the bed, of the first, a middle
        or the last member."""
        p = self.POINTS
        for bad in ("h", "f", "bed"):
            for value in (np.nan, np.inf, -np.inf):
                for at in (0, 1, 2):
                    case = (bad, value, at)
                    s = self.triad(bad, value, at)
                    self.assertFalse(s.pruned, case)
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore", RuntimeWarning)
                        self.assertTrue(same(s.at(p), R.at(s, p)), case)
                        for centre in p[:3]:
                            for seen in (np.nan, 200.05):
                                self.assertTrue(same(s.on_side(p, centre, seen), R.on_side(s, p, centre, seen)), (case, centre, seen))
                        with unguarded():  # (the points are where the guard matters)
                            self.assertFalse(same(s._blended(p), R.at(s, p)), case)
                            self.assertFalse(same(s.on_side(p, p[0]), R.on_side(s, p, p[0])), case)

    def test_a_good_surface_is_pruned(self):
        s = self.triad(None)
        self.assertTrue(s.pruned)
        self.assertTrue(same(s.at(self.POINTS), R.at(s, self.POINTS)))
        self.assertTrue(same(s.on_side(self.POINTS, self.POINTS[0]), R.on_side(s, self.POINTS, self.POINTS[0])))

    def test_an_infinite_vertex_needs_no_guard(self):
        """GEOS measures to a line's finite segments only, and its bounding box holds them, so
        the box still bounds the distance from below: pruned is whole. (A NaN vertex fails in
        `locate` before anything is pruned.)"""
        a, b = straight("a", "road", (0, -50), (0, 50)), straight("b", "road", (-50, 0), (50, 0))
        c = Corridor("c", "road", shapely.LineString([(-50, 30), (-15, 30), (-15, -np.inf)]), ["c"])
        ms = [profile(a, h=200.0), profile(b, h=200.1), profile(c, h=199.0)]
        s = Surface("s", ms, 0, "street")
        with warnings.catch_warnings(), unguarded():
            warnings.simplefilter("ignore", RuntimeWarning)
            self.assertTrue(same(s._blended(self.POINTS), R.at(s, self.POINTS)))
            self.assertTrue(same(s.on_side(self.POINTS, self.POINTS[0]), R.on_side(s, self.POINTS, self.POINTS[0])))


class Brink(unittest.TestCase):
    """A hair inside its reach a street counts for less than 1e-30, and is no lower for that."""

    def reads(self, s, xy):
        p = np.array([xy], float)
        return {"at": s.at(p)[0], "pruned": s._blended(p)[0], "whole": s._blended_full(p)[0], "on_side": s.on_side(p, p[0])[0],
                "reference at": R.at(s, p)[0], "reference on_side": R.on_side(s, p, p[0])[0]}

    def test_a_street_has_its_height_to_the_very_end_of_its_reach(self):
        s = Surface("s", [profile(straight("a", "road", (0, 0), (100, 0)), h=200.0, cross=False)], 0, "street")
        end = s.members[0].need["sheet"] + s.extra
        inside = [end]
        for _ in range(4):
            inside.append(np.nextafter(inside[-1], 0))
        self.assertTrue(all(0 < blend(y, end) < 1e-30 for y in inside[1:]))  # (or the test asks nothing)
        want = s.at(np.array([[50.0, 0.0]]))[0]
        for y in (end - 0.01, *inside, end + 0.01):
            for how, z in self.reads(s, (50.0, y)).items():
                self.assertAlmostEqual(z, want, 9, (how, end - y))

    def test_two_streets_that_both_end_there_still_count_alike(self):
        a = profile(straight("a", "road", (0, 0), (100, 0)), h=200.0, cross=False)
        end = a.need["sheet"]
        y = np.nextafter(end, 0)
        s = Surface("s", [a, profile(straight("b", "road", (0, 2 * y), (100, 2 * y)), h=200.2, cross=False)], 0, "street")
        p = np.array([[50.0, y]])
        self.assertEqual(*(m.c.locate(p)[2][0] for m in s.members))  # (as near, exactly)
        self.assertLess(2 * blend(y, end), 1e-30)
        middle = np.mean([m.running(50.0) - m.bed for m in s.members])
        for how, z in self.reads(s, p[0]).items():
            self.assertAlmostEqual(z, middle, 9, how)

    def test_a_solved_street_has_its_height_to_the_very_end_of_its_reach(self):
        import test_terrain3_build as T
        r = B.solve_window(T.avenue(), T.BOX, T.quiet)
        s = next(iter(r.surfaces.values()))
        end = 50 + s.members[0].need["sheet"] + s.extra
        for y in (end - 0.01, np.nextafter(end, 0), end + 0.01):
            p = np.array([[50.0, y]])
            for z in (s.at(p), s.on_side(p, p[0])):
                self.assertAlmostEqual(z[0], s.at(np.array([[50.0, 50.0]]))[0], delta=0.6)


class Nearest(unittest.TestCase):
    """`build.nearest_of` and `build.nearer_seen` read a corridor only where it can count."""

    def test_nearest_of_is_every_corridor_read(self):
        for seed in range(6):
            rng = np.random.default_rng(100 + seed)
            cs = corridors(rng, k=30)
            p = rng.uniform(-30, 330, (4000, 2))
            p = np.vstack([p, shapely.get_coordinates(cs[0].line)])
            for a, b in zip(B.nearest_of(cs, p), R.nearest_of(cs, p)):
                self.assertTrue(same(a, b), seed)
            self.assertTrue(same(B.nearest_of(cs, p)[2], R.far(cs, p)))

    def test_of_equally_near_corridors_the_first(self):
        rng = np.random.default_rng(3)
        cs = corridors(rng, k=8, cut=False)
        twin = Corridor("twin", "road", cs[2].line, ["twin"])
        cs = cs[:3] + [twin] + cs[3:] + [Corridor("twin2", "road", cs[2].line, ["twin2"])]
        p = np.vstack([shapely.get_coordinates(cs[2].line), rng.uniform(-30, 330, (2000, 2))])
        who = B.nearest_of(cs, p)[0]
        self.assertTrue(same(who, R.nearest_of(cs, p)[0]))
        self.assertTrue((who[: len(cs[2].line.coords)] == 2).all())

    def test_nearer_seen_is_every_corridor_read(self):
        rng = np.random.default_rng(9)
        for case in range(8):
            cs = corridors(rng, k=12, size=120.0, cut=case % 2 == 0)
            for c in cs:
                c.rough = 200 + np.cumsum(rng.normal(0, 0.3, len(c.s)))
            for c in cs[5::4]:
                c.mode = "rail"  # (never read)
            p = rng.uniform(-10, 130, (3000, 2))
            # (and points just inside and just outside each one's sheet)
            for c in cs[:4]:
                q = shapely.get_coordinates(shapely.line_interpolate_point(c.line, rng.uniform(0, c.line.length, 50)))
                for d in (c.need["sheet"] - 0.5, c.need["sheet"] - 1e-3, c.need["sheet"] + 1e-3):
                    p = np.vstack([p, q + [0, d], q - [d, 0]])
            seen = 200 + rng.normal(0, 2, len(p))
            z = 200 + rng.normal(0, 2, len(p))
            self.assertTrue(same(B.nearer_seen(cs, p, seen, z), R.nearer_seen(cs, p, seen, z)), case)

    def test_nearer_seen_keeps_the_first_of_two_as_near_seen(self):
        """Half a metre under the seen ground and half a metre over it are as near: the first
        stays."""
        c = straight("c", "road", (0, 0), (40, 0))
        c.rough = np.full(len(c.s), 201.0)
        p = np.array([[5.0, 1.0], [20, -3], [35, 0.5]])
        z = np.full(len(p), 200.0)
        got = B.nearer_seen([c], p, np.full(len(p), 200.5), z)
        self.assertTrue(same(got, R.nearer_seen([c], p, np.full(len(p), 200.5), z)))
        self.assertTrue(same(got, z))

    def groups_scene(self, rng, k=14, size=120.0):
        """Corridors in groups 0, 1 and 2 (group 2 has none in `here`), some left out of `here`,
        `here` in no particular order, railways in each group, and in group 0 a twin of a corridor
        at another height (equally near: the first in `here` counts)."""
        cs = corridors(rng, k=k, size=size, cut=True)
        cs.append(Corridor("twin", "road", cs[3].line, ["twin"]))
        for c in cs:
            c.rough = 200 + np.cumsum(rng.normal(0, 0.3, len(c.s)))
        for c in cs[4::5]:
            c.mode = "rail"
        group = {i: (0 if i in (3, len(cs) - 1) else int(rng.integers(0, 2))) for i in range(len(cs))}
        group[len(cs) - 2] = 2
        here = [int(i) for i in rng.permutation(len(cs)) if i != len(cs) - 2 and i != 7]
        return cs, here, group

    def test_a_groups_rough_and_nearest_are_every_corridor_read(self):
        """`build.group_rough` and `group_nearest` (`solve_window`'s `rough` and `nearest`) against
        the old loops: two groups of several corridors each, read at points of either."""
        rng = np.random.default_rng(41)
        for case in range(6):
            cs, here, group = self.groups_scene(rng)
            p = rng.uniform(-10, 130, (2500, 2))
            p = np.vstack([p, shapely.get_coordinates(cs[3].line), shapely.get_coordinates(cs[0].line) + [0.3, -0.2]])
            seen = 200 + rng.normal(0, 2, len(p))
            for g in (0, 1, 2):
                mine = [i for i in here if group[i] == g]
                got, want = B.group_rough(cs, here, group, g, p), R.rough(cs, here, group, g, p)
                self.assertTrue(same(got, want), (case, g))
                self.assertTrue(same(B.group_nearest(cs, here, group, g, p, seen), R.nearest(cs, here, group, g, p, seen)), (case, g))
                if g == 2:
                    self.assertTrue((got == 0).all())  # (a group with nothing here: 0)
                else:
                    self.assertGreater(len(mine), 2)
            # (and the groups do differ, so that reading another's corridors would show)
            self.assertFalse(same(R.rough(cs, here, group, 0, p), R.rough(cs, here, group, 1, p)))
            self.assertFalse(same(R.rough(cs, here, group, 0, p), R.rough(cs, sorted(here), {i: 0 for i in group}, 0, p)))

    def test_of_twins_in_a_group_the_first_here_gives_the_rough_height(self):
        rng = np.random.default_rng(42)
        cs, here, group = self.groups_scene(rng)
        twin = len(cs) - 1
        p = shapely.get_coordinates(shapely.line_interpolate_point(cs[3].line, np.linspace(0, cs[3].line.length, 40)))
        for order in (here, here[::-1]):
            self.assertTrue(same(B.group_rough(cs, order, group, 0, p), R.rough(cs, order, group, 0, p)))
        first = 3 if here.index(3) < here.index(twin) else twin
        self.assertTrue(same(R.rough(cs, here, group, 0, p), np.interp(R.locate(cs[first], p)[0], cs[first].s, cs[first].rough)))

    def test_of_two_as_near_the_seen_ground_the_first_here_counts(self):
        """On street c (its own height 199), streets a and b 1 and 2 m off at 200 and 201, the
        ground seen at 200.5: a and b are as near it, and of the two the first here counts."""
        c, a, b = (straight(n, "road", (0, y), (40, y)) for n, y in (("c", 0.0), ("a", 1.0), ("b", 2.0)))
        for k, z in ((c, 199.0), (a, 200.0), (b, 201.0)):
            k.rough = np.full(len(k.s), z)
        found, group = [c, a, b], {0: 0, 1: 0, 2: 0}
        p = np.column_stack([np.linspace(5, 35, 7), np.zeros(7)])
        seen = np.full(len(p), 200.5)
        got = {}
        for here in ([0, 1, 2], [0, 2, 1]):
            got[tuple(here)] = B.group_nearest(found, here, group, 0, p, seen)
            self.assertTrue(same(got[tuple(here)], R.nearest(found, here, group, 0, p, seen)), here)
        self.assertTrue((got[(0, 1, 2)] == 200.0).all() and (got[(0, 2, 1)] == 201.0).all())


class Corridors(unittest.TestCase):
    """`Corridor.locate` and `Profile._spline`: the same arithmetic in fewer calls."""

    def test_locate_is_the_old_reading(self):
        rng = np.random.default_rng(21)
        for case in range(10):
            cs = corridors(rng, k=10)
            for c in cs[::3]:
                c.cuts = (0.0, c.line.length)
            p = np.vstack([rng.uniform(-30, 330, (2000, 2)), *(shapely.get_coordinates(c.line) for c in cs)])
            for c in cs:
                for a, b in zip(c.locate(p), R.locate(c, p)):
                    self.assertTrue(same(a, b), (case, c.id))

    def test_spline_is_the_old_arithmetic(self):
        rng = np.random.default_rng(22)
        for step in (5.0, 8.0, 10.0, 20.0, 4.0, 3.0, 0.7):
            coef = rng.normal(200, 3, rng.integers(4, 60))
            s = np.r_[rng.uniform(-10, len(coef) * step + 10, 200000), np.arange(0, len(coef) * step, step), rng.uniform(0, 1e4, 1000)]
            self.assertTrue(same(Profile._spline(coef, step, s), R.spline(coef, step, s)), step)


def land_scene():
    """A piece of land with everything `Land._fit` branches on: a rock face (steep LiDAR, far
    from any line a wall stands on) striped by a deck's shadow, so a point on it lies between two
    that are not; a slit 0.2 m wide that neighbours on either side are not joined across; hard
    and soft pins; surveyed lines; and the transport's edges. And an island: grid points inside a
    moat 0.4 m wide, joined to each other but to nothing outside (the neck across the moat holds
    no grid line), under a deck, with no line, pin or edge near: nothing measured on it, so it is
    left out (`sure`), though the region is one polygon."""
    y, x = np.mgrid[0:61, 0:61].astype(float)
    z = 200 + 0.05 * y + np.where(x > 30, 3.0 * (x - 30), 0.0)
    lidar = Lidar({"x0": 0, "y0": 0, "z": z})
    moat = shapely.box(49.2, 3.2, 56.8, 9.8).difference(shapely.box(49.6, 3.6, 56.4, 9.4)).difference(shapely.box(52.2, 3.0, 52.7, 4.0))
    region = shapely.box(2, 2, 58, 58).difference(shapely.box(14.4, 10, 14.6, 40)).difference(moat)
    over = shapely.union_all([*(shapely.box(k - 0.2, 20, k + 0.2, 50) for k in range(33, 58, 2)), shapely.box(49.5, 3.5, 56.5, 9.5)])
    pins = [(shapely.box(40.5, 52.5, 46.5, 56.5), lambda xy: np.full(len(xy), 235.0)),
            (shapely.box(5.5, 44.5, 11.5, 48.5), lambda xy: 201.5 + 0.01 * xy[:, 0], False)]
    lines = [{"pts": np.array([[3.0, 52, 200.4], [12, 52, 200.5], [25, 52.5, 200.7]])}]
    ex = np.arange(3.0, 26.0)
    edges = (np.column_stack([ex, np.full(len(ex), 4.2)]), 200.2 + 0.001 * ex)
    return dict(regions=[region], lidar=lidar, lines=lines, over=over, edges=edges, pins=pins, sheer=shapely.LineString([(1000, 1000), (1001, 1000)]))


def same_piece(test, new, old):
    test.assertEqual(sorted(new), sorted(old))
    for k in new:
        if k == "tree":
            test.assertTrue(same(new[k].data, old[k].data))
        elif k == "index":
            test.assertEqual(new[k], old[k])
        else:
            test.assertTrue(new[k] is None and old[k] is None or same(new[k], old[k]), k)


class Fit(unittest.TestCase):
    """`Land._fit` (rows as arrays) against the row-by-row build."""

    def test_a_piece_with_every_branch_fits_the_same(self):
        sc = land_scene()
        make = lambda: G.Land(sc["regions"], sc["lidar"], sc["lines"], sc["over"], sc["edges"], pins=sc["pins"], sheer=sc["sheer"])
        new = make()
        with mock.patch.object(G.Land, "_fit", lambda self, *a: R.fit(self, *a)):
            old = make()
        same_piece(self, new.pieces[0], old.pieces[0])
        # (and the scene does reach what it is there for)
        xy, z = new.pieces[0]["xy"], new.pieces[0]["z"]
        self.assertTrue(np.isfinite(z).all())
        at = {(int(a), int(b)): v for (a, b), v in zip(xy, z)}
        self.assertEqual(at[(44, 54)], 235.0)                       # (pinned, exactly)
        self.assertLess(at[(8, 46)], 202.3 - 0.01)                  # (soft: pulled off LiDAR's 202.3)
        self.assertGreater(abs(at[(14, 30)] - at[(15, 30)]), 0)     # (either side of the slit)
        g = sc["regions"][0]
        self.assertEqual(g.geom_type, "Polygon")
        island = [(a, b) for a in range(50, 57) for b in range(4, 10)]
        self.assertTrue(all(shapely.contains_xy(g, a, b) for a, b in island))
        self.assertFalse(any(k in at for k in island))              # (nothing measured on it: left out)
        self.assertIn((52, 3), at)
        self.assertIn((48, 6), at)


@contextmanager
def shadowed(test):
    """Every pruned or array path of a solve also run the old way, and compared."""
    seen = {"on_side": 0, "on_side told the nearest": 0, "at": 0, "nearest_of": 0, "nearer_seen": 0, "fit": 0, "rough": 0, "nearest": 0,
            "rough of 2+ corridors": 0, "rough of a window with 2+ groups": 0, "rough of a group but the first": 0}
    on_side, blended, nearest_of, nearer_seen, fit = Surface.on_side, Surface._blended, B.nearest_of, B.nearer_seen, G.Land._fit
    group_rough, group_nearest = B.group_rough, B.group_nearest
    inside = {"nearest": False}

    def on_side_(self, xy, centre, seen_=np.nan, here=None, first=None):
        a = on_side(self, xy, centre, seen_, here, first)
        test.assertTrue(same(a, R.on_side(self, xy, centre, seen_, here, first)))
        seen["on_side"] += 1
        seen["on_side told the nearest"] += first is not None
        return a

    def blended_(self, p):
        a = blended(self, p)
        test.assertTrue(same(a, R.at(self, p)))
        seen["at"] += 1
        return a

    def nearest_of_(cs, xy):
        a = nearest_of(cs, xy)
        for x, y in zip(a, R.nearest_of(cs, xy)):
            test.assertTrue(same(x, y))
        seen["nearest_of"] += 1
        return a

    def nearer_seen_(cs, xy, seen_, z):
        a = nearer_seen(cs, xy, seen_, z)
        test.assertTrue(same(a, R.nearer_seen(cs, xy, seen_, z)))
        seen["nearer_seen"] += 1
        return a

    def fit_(self, *a):
        new = fit(self, *a)
        same_piece(test, new, R.fit(self, *a))
        seen["fit"] += 1
        return new

    def group_rough_(found, here, group, g, xy):
        a = group_rough(found, here, group, g, xy)
        test.assertTrue(same(a, R.rough(found, here, group, g, xy)))
        seen["rough"] += 1
        seen["rough of 2+ corridors"] += sum(group[i] == g for i in here) >= 2
        seen["rough of a window with 2+ groups"] += len({group[i] for i in here}) >= 2
        # (solve_window's own `rough` asked for each group's, not one for all; `nearest`'s own reading aside)
        seen["rough of a group but the first"] += not inside["nearest"] and g != min(group[i] for i in here)
        return a

    def group_nearest_(found, here, group, g, xy, seen_):
        inside["nearest"] = True
        try:
            a = group_nearest(found, here, group, g, xy, seen_)
        finally:
            inside["nearest"] = False
        test.assertTrue(same(a, R.nearest(found, here, group, g, xy, seen_)))
        seen["nearest"] += 1
        return a
    with mock.patch.object(Surface, "on_side", on_side_), mock.patch.object(Surface, "_blended", blended_), \
            mock.patch.object(PL, "nearest_of", nearest_of_), mock.patch.object(PL, "nearer_seen", nearer_seen_), mock.patch.object(G.Land, "_fit", fit_), \
            mock.patch.object(PL, "group_rough", group_rough_), mock.patch.object(PL, "group_nearest", group_nearest_):
        yield seen


class Shadowed(unittest.TestCase):
    """Whole made-up solves with every faster path checked against the old code at each call."""

    def test_the_made_up_scenes_solve_the_same_both_ways(self):
        import test_terrain3_build as T
        import test_terrain3_turns
        scenes = [(d, T.BOX) for d in (T.crossing(), T.crossing(cap=True), T.overpass(), T.avenue(), T.overbridge(), T.plank(), T.yard())]
        scenes.append((test_terrain3_turns.ramp(), [[2, 2, 98, 98]]))  # (a street that turns back beside itself: `on_side` told the nearest)
        scenes.append((T.cambered_deck()[0], [[5, 5, 195, 95]]))  # (two tracks in one group, and the land's group: `rough` of 2+ corridors)
        with shadowed(self) as seen:
            for data, box in scenes:
                B.solve_window(data, box, T.quiet)
        for k, n in seen.items():
            self.assertGreater(n, 0, k)


def mesh(rng, n=400, size=40.0):
    """Made-up triangles: floors over each other, steep and flat, slivers and degenerate ones,
    and some sharing corners, so points fall on edges and corners."""
    from terrain3.oracle import Mesh
    a = rng.uniform(0, size, (n, 1, 3)) * [1, 1, 0.25] + [0, 0, 200]
    t = a + rng.normal(0, 3, (n, 3, 3)) * [1, 1, 0.3]
    t[: n // 10, 2] = t[: n // 10, 0] + 2 * (t[: n // 10, 1] - t[: n // 10, 0])  # (degenerate: in a line)
    t[n // 10: n // 5, 1, :2] = t[n // 10: n // 5, 0, :2]                          # (a wall: two corners on one plan point)
    t[n // 5: n // 4, 0] = t[n // 4: n // 4 + n // 20, 0]                           # (corners shared)
    t[n // 4: n // 3, :, 2] = 203.0                                                 # (equal heights: ties)
    return Mesh(t, [f"o{k % 7}" for k in range(n)])


class Floors(unittest.TestCase):
    """`oracle.Mesh.heights_many` is `heights` at each point."""

    def test_heights_many_is_heights_at_each_point(self):
        for seed in range(4):
            rng = np.random.default_rng(200 + seed)
            m = mesh(rng)
            corners = m.t[:, :, :2].reshape(-1, 2)
            mids = (m.t[:, [0, 1, 2], :2] + m.t[:, [1, 2, 0], :2]).reshape(-1, 2) / 2
            p = np.vstack([rng.uniform(-5, 45, (4000, 2)), corners, mids, np.floor(rng.uniform(0, 40, (200, 2))), [[-1e6, 0.0]]])
            many = m.heights_many(p)
            self.assertEqual(len(many), len(p))
            for xy, got in zip(p, many):
                self.assertEqual(got, m.heights(*xy), (seed, xy))
            self.assertEqual(m.heights_many(np.zeros((0, 2))), [])

    def test_a_tiny_triangle_is_skipped_as_heights_skips_it(self):
        """A triangle under 1e-10 m2 in plan, steep enough to stand on, is too small to solve
        for: `heights` skips it, and so must `heights_many`; one a little larger is read."""
        from terrain3.oracle import Mesh
        tiny = lambda x, e: [[x, 10, 200], [x + e, 10, 200 + e / 10], [x, 10 + e, 200]]
        m = Mesh(np.array([tiny(10.0, 1e-6), tiny(12.0, 2e-5), [[0, 0, 199], [30, 0, 199], [0, 30, 199]]]), ["a", "b", "ground"])
        p = np.array([[10 + 2e-7, 10 + 2e-7], [12 + 4e-6, 10 + 4e-6]])
        many = m.heights_many(p)
        self.assertEqual(many, [m.heights(*q) for q in p])
        self.assertEqual([len(h) for h in many], [1, 2])

    def test_the_judge_needs_heights_many_and_says_so(self):
        """No quiet fall back to the point by point reading: a mesh without it is an error."""
        from terrain3.expect import ride
        from terrain3.oracle import supported

        class Old:
            def __init__(self, m):
                self.m, self.under, self.t, self.owners = m, m.under, m.t, m.owners

            def heights(self, x, y):
                return self.m.heights(x, y)

            def near(self, *a):
                return self.m.near(*a)
        m = Old(mesh(np.random.default_rng(1)))
        with self.assertRaises(AttributeError):
            ride(m, shapely.LineString([(1, 20), (39, 20)]), lambda p: (201.0, 0.0), 0.0, 0.5)
        route = type("Route", (), {"id": "r", "pts": np.array([[1.0, 20, 201], [39, 20, 201]]), "wheels": (0.0, 0.7), "floor": (0.3, 0.3)})()
        with self.assertRaises(AttributeError):
            supported(route, m, "render")


class Wheels(unittest.TestCase):
    def test_supported_is_the_point_by_point_reading(self):
        """`oracle.supported` (wheels read in one batch) against the old wheel by wheel loop."""
        from terrain3 import oracle as O
        rng = np.random.default_rng(31)
        n = 0
        for seed in range(6):
            m = mesh(np.random.default_rng(300 + seed))
            for k in range(12):
                pts = np.column_stack([np.cumsum(rng.uniform(0.5, 4, 8)), rng.uniform(5, 35) + np.cumsum(rng.normal(0, 1, 8)), rng.uniform(199.5, 211, 8)])
                r = O.Route(f"r{k}", "road", pts, 1.5, 0.2, 4.2, wheels=(0.0, 0.9) if k % 2 else (0.0,), floor=(0.4, 0.3))
                inside = None if k % 3 else (lambda x, y: x < 20)
                want, got = R.supported(r, m, "render", inside), O.supported(r, m, "render", inside)
                self.assertEqual(want, got, (seed, k))
                n += len(want[1])
        self.assertGreater(n, 50)


class Crossing(unittest.TestCase):
    def test_crossing_is_the_pair_by_pair_reading(self):
        from terrain3 import oracle as O

        rng = np.random.default_rng(7)
        route = lambda pts: type("Route", (), {"pts": np.asarray(pts, float)})()
        cases = [(route(rng.uniform(0, 50, (rng.integers(1, 30), 3))), route(rng.uniform(0, 50, (rng.integers(1, 30), 3)))) for _ in range(200)]
        g = np.array([[0, 0, 1], [10, 0, 2], [10, 10, 3], [0, 10, 4.0]])
        cases += [(route(g), route(g)), (route(g), route(g[::-1])), (route([[0, 5, 0], [10, 5, 0]]), route([[5, 0, 1], [5, 5, 1], [5, 10, 1]]))]  # (overlapping, through a vertex)
        hits = 0
        for a, b in cases:
            want, got = R.crossing(a, b), O.crossing(a, b)
            self.assertEqual(len(want), len(got))
            for (x, za, zb), (y, ya, yb) in zip(want, got):
                self.assertTrue(same(x, y) and za == ya and zb == yb)
            hits += len(got)
        self.assertGreater(hits, 50)


class Rooms(unittest.TestCase):
    """`Across._pairs` asks whether the room covers the segment, the prepared room first; it
    is the same answer as whether the segment is covered by the room."""

    def test_a_way_along_the_rooms_edge_is_inside_it(self):
        """A way that runs along the room's outline is in the room (covers, as covered_by
        was), not out of it (contains). In a real scene the room is the area grown by ON_RIM,
        so a point the area holds is inside the room and no way from it lies on its outline:
        here the room is set by hand so that one does."""
        from terrain3.expect import Across
        ring = lambda *p: [np.array([*p, p[0]], float)]
        data = {"areas": [{"kind": "road", "level": 0, "id": "A", "rings": ring((0, 0), (20, 0), (20, 10), (0, 10))}]}
        scope = {"pts": np.array([[15.0, 2, 200], [12, 6, 200], [15, -1, 200]]), "in": np.ones(3, bool), "on": [(0, "A"), (1, "A"), (2, "A")]}
        across = Across(data, scope)
        across.room = np.array([shapely.box(0, 2, 20, 10)], object)
        shapely.prepare(across.room)
        p = np.array([[5.0, 2], [5, 5]])
        I, J = across._pairs(p, ("road",), 20.0)
        got = set(zip(I.tolist(), J.tolist()))
        rim = {(i, j) for i, j in got if i == 0 and np.allclose(across.p[j, :2], [15, 2])}
        self.assertEqual(len(rim), 1)                   # (along the edge: kept)
        self.assertFalse(any(across.p[j, 1] < 0 for _, j in got))  # (out of the room: not)
        seg = shapely.linestrings(np.stack([p[I, :2], across.p[J, :2]], 1))
        self.assertTrue((shapely.covered_by(seg, across.room[across.a[J]])).all())

    def test_covers_is_covered_by_along_edges_and_through_corners(self):
        from terrain3 import verdict as VD
        rng = np.random.default_rng(11)
        rooms = [shapely.Polygon([(0, 0), (20, 0), (20, 8), (8, 8), (8, 20), (0, 20)]),                 # (an L: a reflex corner)
                 shapely.Polygon([(0, 0), (30, 0), (30, 30), (0, 30)], [[(10, 10), (20, 10), (20, 20), (10, 20)]]),  # (with a hole)
                 shapely.MultiPolygon([shapely.box(0, 0, 5, 5), shapely.box(5, 5, 10, 10)]),            # (two touching at a corner)
                 shapely.Polygon(rng.uniform(0, 30, (12, 2))).buffer(0)]
        rooms = [shapely.make_valid(g) for g in rooms]
        rooms += [g.buffer(VD.ON_RIM) for g in rooms]
        n = 0
        for g in rooms:
            ring = np.vstack([shapely.get_coordinates(b) for b in shapely.get_parts(g.boundary)])
            vertex = ring[rng.integers(0, len(ring), 400)]
            k = rng.integers(0, len(ring) - 1, 400)
            on_edge = ring[k] + rng.uniform(0, 1, (400, 1)) * (ring[k + 1] - ring[k])
            inner = shapely.get_coordinates(shapely.points(rng.uniform(-5, 35, (400, 2))))
            a = np.vstack([vertex, on_edge, inner, ring[:-1], vertex])
            b = np.vstack([on_edge, vertex, vertex, ring[1:], inner])
            seg = shapely.linestrings(np.stack([a, b], 1))
            seg = np.r_[seg, shapely.linestrings(np.stack([ring[:-1], ring[1:]], 1))]  # (each edge itself)
            room = shapely.from_wkb(shapely.to_wkb(g))
            shapely.prepare(room)
            many = np.full(len(seg), room, object)
            self.assertTrue((shapely.covers(many, seg) == shapely.covered_by(seg, many)).all())
            n += int(shapely.covers(many, seg).sum())
        self.assertGreater(n, 1000)




class Unions(unittest.TestCase):
    """`expect.evidence` makes each union `known` reads once (`Once`): the same evidence as making
    it for every route. The scene has streets on three layers, and a bridge (layer 2) whose deck
    edges below say two heights, so whether anything is above it decides what they say."""

    def scene(self):
        import test_terrain3_build as T
        street = lambda i, a, b, y=50, **t: (i, {"highway": "primary", **t}, [(a, y), (b, y)])
        ways = [street("west", 0, 20), street("bridge", 20, 80, bridge="yes", layer="2"), street("east", 80, 100), street("low", 30, 70, y=42.5, bridge="yes", layer="1")]
        edge = lambda y, z, x0=30, x1=70: ("transport edge", "1", 1, (x0, y, x1, y, z))
        return T.town(lambda x, y: np.where((x > 20) & (x < 80), 198.0, 209.0), ways,
                      [("road", 1, T.BOXED(20, 80, 46, 54)), ("road", 1, T.BOXED(30, 70, 36, 43))],
                      [edge(43, 203), edge(36, 203), edge(47.5, 203), edge(52.5, 209, 20, 80), ("building edge", None, 1, (20, 46, 80, 46, 209)), ("building edge", None, 1, (20, 54, 80, 54, 209))])

    def readings(self, data):
        import test_terrain3_build as T
        from terrain3 import expect as E
        out = {}
        for rid, mode, part, z, level in E.evidence(data, shapely.box(*T.BOX[0])):
            q = shapely.get_coordinates(shapely.line_interpolate_point(part, np.arange(0, part.length, 1.0)))
            out[rid] = np.array([z(p) for p in q], float)
        return out

    def test_unions_made_once_are_the_unions_made_each_time(self):
        from terrain3 import expect as E

        class EachTime(E.Once):
            def __call__(self, key, make):
                return make()
        data = self.scene()
        once = self.readings(data)
        with mock.patch.object(E, "Once", EachTime):
            each = self.readings(data)
        self.assertEqual(sorted(once), sorted(each))
        for rid in once:
            self.assertTrue(same(once[rid], each[rid]), rid)
        # (The bridge's own deck edges speak for it, as nothing is above it.)
        self.assertGreater(int((once["OSM/bridge"][:, 1] == 0).sum()), 5)

    def test_once_keeps_each_key_apart(self):
        from terrain3.expect import Once
        once, made = Once(), []
        for key in ("tunnels", ("above", 0), ("above", 1), ("above", 0), "tunnels", ("above", 1)):
            once(key, lambda key=key: made.append(key) or str(key))
        self.assertEqual(made, ["tunnels", ("above", 0), ("above", 1)])
        self.assertEqual([once(k, None) for k in ("tunnels", ("above", 1), ("above", 0))], ["tunnels", "('above', 1)", "('above', 0)"])


class Unread(unittest.TestCase):
    """`sources.unread` leaves the 5 m band out where every sample of the track is plainly in it."""

    def test_unread_is_the_band_difference(self):
        from terrain3 import sources as S
        banded = R.unread
        rng = np.random.default_rng(5)
        window = shapely.box(0, 0, 200, 200)
        short = 0
        for case in range(60):
            rails, ways = [], []
            for n in range(rng.integers(0, 6)):
                axis = np.cumsum(rng.normal(0, 30, (rng.integers(2, 8), 2)), 0) + rng.uniform(0, 200, 2)
                mode = "tram" if n % 2 else "rail"
                rails.append({"mode": mode, "pts": np.column_stack([axis, np.full(len(axis), 200.0)])})
                # (OSM's track: beside the axis by up to the band and a little more, or far off)
                off = rng.choice([0.0, 2.0, 4.6, 4.9, 5.2, 30.0])
                d = np.diff(axis, axis=0)
                normal = np.r_[d, d[-1:]][:, ::-1] * [1, -1] / np.maximum(np.hypot(*np.r_[d, d[-1:]].T), 1e-9)[:, None]
                ways.append({"tags": {"railway": mode}, "pts": axis + off * normal})
                if rng.random() < 0.3:
                    ways.append({"tags": {"railway": mode, "service": "yard"}, "pts": axis + 1.0})
            got, want = S.unread(rails, ways, window), banded(rails, ways, window)
            self.assertEqual(got, want, case)
            lines = [shapely.LineString(r["pts"][:, :2]) for r in rails if r["mode"] == "tram"]
            seen = shapely.union_all([shapely.LineString(w["pts"]) for w in ways if w["tags"] == {"railway": "tram"}]).intersection(window)
            short += bool(lines) and not seen.is_empty and S._near_all(seen, lines, 5)
        self.assertGreater(short, 3)  # (the short cut was taken)

    def unread_both(self, axis, track):
        from terrain3 import sources as S
        rails = [{"mode": "tram", "pts": np.column_stack([axis, np.full(len(axis), 200.0)])}]
        ways = [{"tags": {"railway": "tram"}, "pts": np.asarray(track, float)}]
        window = shapely.box(-100, -100, 200, 200)
        return S.unread(rails, ways, window)["tram"], R.unread(rails, ways, window)["tram"]

    def test_a_track_inside_5_m_but_out_of_the_polygonal_band(self):
        """It curls round the end of an axis at 4.997 m: within 5 m of it everywhere, but the
        buffer's chords cut the curl, so the band difference is not empty. The short cut must
        not answer for it."""
        th = np.linspace(-np.pi / 2, np.pi / 2, 400)
        got, want = self.unread_both(np.array([[0, 0], [60, 0]], float), np.column_stack([60 + 4.997 * np.cos(th), 4.997 * np.sin(th)]))
        self.assertEqual(got, want)
        self.assertGreater(want[1], 0)

    def test_one_sample_out_of_reach_is_enough_to_read_the_band(self):
        """4.7 m off the axis but for one vertex 5.1 m off, whose neighbours are the samples
        either side: one sample out of reach, and 0.2 m of track out of the band."""
        track = [(-50, 4.7), (9.8, 4.7), (10, 5.1), (10.2, 4.7), (50, 4.7)]
        got, want = self.unread_both(np.array([[-100, 0], [100, 0]], float), track)
        self.assertEqual(got, want)
        self.assertEqual(want[1], 0.2)

    def across_a_corner(self, u0, u1):
        """Inside an L of axis (along y = 0 and x = 0, so min(x, y) from it), a straight track
        across the corner's bisector at (5.1, 5.1): 5.1 m off at its peak, nearer either side."""
        d = np.array([1, -1]) / np.sqrt(2)
        return self.unread_both(np.array([[100, 0], [0, 0], [0, 100]], float), np.array([[5.1, 5.1] + u0 * d, [5.1, 5.1] + u1 * d]))

    def test_a_peak_between_two_samples_is_allowed_for(self):
        """The track's 0.5 m samples fall either side of its peak, 4.96 and 4.89 m off: the
        short cut must allow for step / 2 between samples, or it answers 0 for 0.3 m out of the
        band."""
        got, want = self.across_a_corner(-0.2, 0.3)
        self.assertEqual(got, want)
        self.assertGreater(want[1], 0)

    def test_the_samples_are_every_step(self):
        """A track 2 m long whose peak lies between samples 2 m apart: sampled every 0.5 m, as the
        allowance assumes, a sample is out of reach and the band decides."""
        got, want = self.across_a_corner(-1.1, 0.9)
        self.assertEqual(got, want)
        self.assertGreater(want[1], 0)


OPL = """n1 v1 x14.4000000 y50.0000000
n2 v1 x14.4010000 y50.0000000
n3 v1 x14.4020000 y50.0005000
n4 v1 x14.4500000 y50.0500000
n5 v1 x14.4510000 y50.0510000
n6 v1
n7 v1 x14.4005000 y50.0002000
n8 v1 x14.4600000 y50.0600000
w10 v1 Thighway=residential,name=A%20%b Nn1,n2,n3
w11 v1 Trailway=tram,bridge=yes Nn3,n4
w12 v1 Tindoor=corridor,level=-1 Nn4,n5,n6,n4
w13 v1 Tbuilding=yes Nn1,n7,n2
w14 v1 Thighway=footway Nn8,n9
w15 v1 Tstairwell=yes Nn7,n1
"""


class Opl(unittest.TestCase):
    """`sources._opl`, the one reader of OSM for osmium's path and the index, against OPL lines
    written by hand: escaped tag keys and values, nodes in the way's order, and what it skips."""

    def test_the_reader_reads_what_the_lines_say(self):
        from terrain3 import sources as S
        lines = ["n7 v1 dV c0 t i0 u T x14.4000000 y50.0000000\n",
                 "n3 v2 x-0.0000001 y50.1234567",
                 "n9 v1 x y",                              # (no location: not a node to read)
                 "",
                 "w5 v3 Thighway=residential,name=Na%20%P%159%%ed%kop%11b%,note=a%2c%b%3d%c,%25%=%40% Nn3,n7,n9,n3",
                 "w6 v1 Tbuilding=yes Nn7,n3",           # (not kept)
                 "w8 v1 Trailway=tram Nn9x14.4y50.0,n7x14.4000000y50.0000000",
                 "r1 v1 Mw5@,w6@ Ttype=route"]
        got = list(S._opl(lines))
        self.assertEqual(got, [("n", "7", 14.4, 50.0), ("n", "3", -1e-7, 50.1234567),
                               ("w", "OSM/w5", {"highway": "residential", "name": "Na P\u0159\u00edkop\u011b", "note": "a,b=c", "%": "@"}, ["3", "7", "9", "3"]),
                               ("w", "OSM/w8", {"railway": "tram"}, ["9", "7"])])


def roads_only(tags):
    """A changed tag filter."""
    return "highway" in tags


def other_osm_ways(pbf, bbox):
    """A changed `osm_ways`."""
    return []


def other_osmium_ways(pbf, bbox):
    """A changed `_osmium_ways`."""
    return []


def other_opl(lines):
    """A changed `_opl`."""
    yield from ()


@unittest.skipUnless(__import__("shutil").which("osmium"), "osmium is not on PATH")
class OsmIndex(unittest.TestCase):
    """`sources.osm_ways` through the extract's index: osmium's answer, and a refusal where
    the extract or the code changed since it was built."""

    def setUp(self):
        import tempfile
        from pathlib import Path
        from terrain3 import osm_index as OI
        self.OI = OI
        self.dir = Path(tempfile.mkdtemp())
        self.pbf = self.dir / "small.osm.pbf"
        self.make(OPL)
        self.patch = mock.patch.object(OI, "FOLDER", self.dir / "index")
        self.patch.start()
        OI._loaded.clear()

    def tearDown(self):
        import shutil
        self.patch.stop()
        self.OI._loaded.clear()
        shutil.rmtree(self.dir, ignore_errors=True)

    def make(self, text):
        import subprocess
        opl = self.dir / "small.opl"
        opl.write_text(text, encoding="utf-8")
        subprocess.run(["osmium", "cat", str(opl), "-o", str(self.pbf), "--overwrite"], check=True, capture_output=True)

    BOXES = [(14.39, 49.99, 14.47, 50.07), (14.3995, 49.9995, 14.4006, 50.0003), (14.4505, 50.0505, 14.4515, 50.0515), (14.401, 50.0, 14.401, 50.0),
             (14.46, 50.06, 14.47, 50.07), (10.0, 10.0, 11.0, 11.0),
             # (Half a step of osmium's grid past n2 at x 14.4010000, the only node of w10 in the box:
             # osmium reads the corner's digits and rounds half away from zero, so 14.40100005 is
             # past n2, though its double times 1e7 is 144010000.5, which rounds to even onto n2;
             # and 14.401000049999999, the same double, is not. On the east, 14.401999949999999 is short
             # of n3 at 14.4020000, though its double times 1e7, 144019999.5, rounds to even onto it;
             # on the south, 50.00050005 is past n3's 50.0005000. Each beside a box that holds n3.)
             (14.40100005, 49.9999, 14.4015, 50.0001), (14.401000049999999, 49.9999, 14.4015, 50.0001),
             (14.4015, 49.9999, 14.401999949999999, 50.0006), (14.4015, 49.9999, 14.402, 50.0006),
             (14.4015, 50.00050005, 14.4025, 50.001), (14.4015, 50.0005, 14.4025, 50.001)]
    HALF = {(14.40100005, 49.9999, 14.4015, 50.0001): [], (14.401000049999999, 49.9999, 14.4015, 50.0001): ["OSM/w10"],
            (14.4015, 49.9999, 14.401999949999999, 50.0006): [], (14.4015, 49.9999, 14.402, 50.0006): ["OSM/w10", "OSM/w11"],
            (14.4015, 50.00050005, 14.4025, 50.001): [], (14.4015, 50.0005, 14.4025, 50.001): ["OSM/w10", "OSM/w11"]}

    def test_the_index_answers_as_osmium_does(self):
        from terrain3 import sources as S
        self.assertIsNone(self.OI.find(self.pbf))
        self.OI.build(self.pbf, log=lambda *a: None)
        n = 0
        for bb in self.BOXES:
            old, new = S._osmium_ways(self.pbf, bb), S.osm_ways(self.pbf, bb)
            self.assertEqual([(w["id"], w["tags"], w["nodes"]) for w in old], [(w["id"], w["tags"], w["nodes"]) for w in new], bb)
            for o, w in zip(old, new):
                self.assertTrue(o["pts"].shape == w["pts"].shape and np.array_equal(o["pts"], w["pts"]), bb)
            n += len(old)
            if bb in self.HALF:
                self.assertEqual([w["id"] for w in old], self.HALF[bb], bb)  # (osmium itself, so the boxes test what they are for)
        self.assertGreater(n, 6)

    def test_a_box_corner_is_read_as_osmium_reads_its_digits(self):
        for v, want in ((14.40100005, 144010001), (14.401000049999999, 144010000), (14.40100015, 144010002), (14.4010000500000001, 144010001),
                        (-0.00000005, -1), (-0.000000049999999, 0), (50.0, 500000000), (14, 140000000)):
            self.assertEqual(self.OI.corner(v), want, v)

    def test_a_way_is_read_as_written(self):
        """w10's tags unquoted (OPL writes a space as %20%) and its nodes in the order the way
        has them, through osmium and through the index."""
        from terrain3 import sources as S
        ws = {w["id"]: w for w in S._osmium_ways(self.pbf, self.BOXES[0])}
        self.assertEqual(ws["OSM/w10"]["tags"], {"highway": "residential", "name": "A b"})
        self.assertEqual(ws["OSM/w10"]["nodes"], ["1", "2", "3"])
        self.assertTrue(np.array_equal(ws["OSM/w10"]["pts"], [[14.4, 50.0], [14.401, 50.0], [14.402, 50.0005]]))
        self.assertEqual(ws["OSM/w12"]["nodes"], ["4", "5", "6", "4"])
        self.OI.build(self.pbf, log=lambda *a: None)
        w10 = next(w for w in S.osm_ways(self.pbf, self.BOXES[0]) if w["id"] == "OSM/w10")
        self.assertEqual((w10["tags"], w10["nodes"]), (ws["OSM/w10"]["tags"], ws["OSM/w10"]["nodes"]))

    def test_a_changed_extract_is_refused(self):
        import os
        self.OI.build(self.pbf, log=lambda *a: None)
        self.make(OPL.replace("x14.4010000", "x14.4011000"))
        with self.assertRaises(self.OI.Stale):
            self.OI.find(self.pbf)

    def test_an_index_of_another_format_is_refused(self):
        """Whatever it holds: an old index without the extract's identity is `Stale` too."""
        import pickle
        self.OI.build(self.pbf, log=lambda *a: None)
        f = self.OI.path_of(self.pbf)
        f.write_bytes(pickle.dumps({"format": self.OI.FORMAT - 1}))
        self.refused("format")

    def test_a_touched_extract_is_refused(self):
        import os
        self.OI.build(self.pbf, log=lambda *a: None)
        st = self.pbf.stat()
        os.utime(self.pbf, ns=(st.st_atime_ns, st.st_mtime_ns + 10 ** 9))
        with self.assertRaises(self.OI.Stale):
            self.OI.find(self.pbf)

    def test_the_reader_keeps_roads_rails_and_indoor_outlines(self):
        from terrain3 import sources as S
        ids = [w["id"] for w in S._osmium_ways(self.pbf, self.BOXES[0])]
        self.assertEqual(ids, ["OSM/w10", "OSM/w11", "OSM/w12", "OSM/w14", "OSM/w15"])  # (not the building, w13)

    def test_a_changed_filter_changes_the_index_and_osmium_alike(self):
        """One tag filter for both: changed, the old index is refused, and one built anew answers
        as osmium does with the changed filter."""
        from terrain3 import sources as S
        self.OI.build(self.pbf, log=lambda *a: None)
        before = [w["id"] for w in S._osmium_ways(self.pbf, self.BOXES[0])]
        self.OI._loaded.clear()
        with mock.patch.object(S, "_kept", roads_only):
            with self.assertRaises(self.OI.Stale):
                self.OI.find(self.pbf)
            self.OI.build(self.pbf, log=lambda *a: None)
            for bb in self.BOXES:
                old, new = S._osmium_ways(self.pbf, bb), S.osm_ways(self.pbf, bb)
                self.assertEqual([(w["id"], w["tags"], w["nodes"]) for w in old], [(w["id"], w["tags"], w["nodes"]) for w in new], bb)
            after = [w["id"] for w in S._osmium_ways(self.pbf, self.BOXES[0])]
        self.assertNotEqual(before, after)
        self.assertEqual(after, ["OSM/w10", "OSM/w14"])

    def refused(self, why):
        with self.assertRaises(self.OI.Stale, msg=why):
            self.OI.find(self.pbf)
        self.OI._loaded.clear()

    def test_other_bytes_of_the_same_size_and_mtime_are_refused(self):
        import os
        self.OI.build(self.pbf, log=lambda *a: None)
        st, data = self.pbf.stat(), bytearray(self.pbf.read_bytes())
        data[len(data) // 2] ^= 0xFF
        self.pbf.write_bytes(bytes(data))
        os.utime(self.pbf, ns=(st.st_atime_ns, st.st_mtime_ns))
        now = self.pbf.stat()
        self.assertEqual((now.st_size, now.st_mtime_ns), (st.st_size, st.st_mtime_ns))
        self.refused("sha256")

    def test_another_size_is_refused(self):
        import os
        self.OI.build(self.pbf, log=lambda *a: None)
        st = self.pbf.stat()
        with self.pbf.open("ab") as f:
            f.write(b"\0")
        os.utime(self.pbf, ns=(st.st_atime_ns, st.st_mtime_ns))
        self.refused("size")

    def test_changed_reading_code_is_refused(self):
        """Each part of the reading code is in the index's hash: `osm_ways`, `_osmium_ways`,
        `_opl`, `_kept`, and osm_index.py itself."""
        from terrain3 import sources as S
        self.OI.build(self.pbf, log=lambda *a: None)
        self.assertIsNotNone(self.OI.find(self.pbf))
        self.OI._loaded.clear()
        for name, other in (("osm_ways", other_osm_ways), ("_osmium_ways", other_osmium_ways), ("_opl", other_opl), ("_kept", roads_only)):
            with mock.patch.object(S, name, other):
                self.refused(name)
        changed = self.dir / "osm_index.py"
        changed.write_bytes(Path(self.OI.__file__).read_bytes() + b"\n# (changed)\n")
        with mock.patch.object(self.OI, "__file__", str(changed)):
            self.refused("osm_index.py")
        self.assertIsNotNone(self.OI.find(self.pbf))  # (and unchanged, read)

    def test_a_changed_tag_filter_is_refused(self):
        from terrain3 import sources as S
        self.OI.build(self.pbf, log=lambda *a: None)
        with mock.patch.object(S, "INDOORS", ("indoor",)):
            with self.assertRaises(self.OI.Stale):
                self.OI.find(self.pbf)
            with self.assertRaises(self.OI.Stale):
                S.osm_ways(self.pbf, self.BOXES[0])
        self.assertIsNotNone(self.OI.find(self.pbf))


class TiesAcrossModes(unittest.TestCase):
    """A path (reach 2 m) and a road (reach 10 m) exactly 5 m either side of the points, the path first, 3 m apart in
    height. HEAD: of the two as near, the first (the path) gives `near`, and the road, 3 m off it, weighs 0: the path's
    level. The road is read (within its reach); the path is not (beyond it) but ties with the nearest read."""

    def scene(self):
        w = straight("w", "walk", (-50, 5), (50, 5))
        r = straight("r", "road", (-50, -5), (50, -5))
        s = Surface("s", [profile(w, h=200.0, cross=False), profile(r, h=203.0, cross=False)], 0, "street")
        p = np.array([[0, 0], [10, 0], [-20, 0], [33.3, 0]], float)
        d = [R.locate(m.c, p)[2] for m in s.members]
        self.assertTrue(same(d[0], d[1]) and (d[0] == 5.0).all())
        self.assertTrue(s.pruned)
        return s, p

    def test_at_a_tie_between_a_member_read_and_one_left_out(self):
        """A left-out member exactly as near as the nearest one read is still in doubt."""
        s, p = self.scene()
        want = R.at(s, p)
        self.assertTrue(same(s.at(p), want))
        self.assertTrue(same(s._blended(p), want))
        self.assertLess(np.abs(want - 200.0).max(), 0.06)   # (the path's level)

    def test_on_side_at_a_tie_between_a_member_read_and_one_left_out(self):
        """And so in `_nearest_to`'s second pass."""
        s, p = self.scene()
        for centre in p:
            want = R.on_side(s, p, centre)
            self.assertTrue(same(s.on_side(p, centre), want))
            self.assertLess(np.abs(want - 200.0).max(), 0.06)


class ReachToTheMillimetre(unittest.TestCase):
    """The test above of a member within its reach, at 0.5 mm and 2 um inside the reach. A first
    pass that reads a hair short of the reach fails here."""

    def test_a_member_just_within_its_reach_is_chosen_by_seen(self):
        for extra in (0.0, 4.0):
            for inside in (5e-4, 2e-6):
                reach = MODES["road"]["sheet"] + extra
                a = straight("a", "road", (-100, 0), (100, 0))
                b = straight("b", "road", (-100, 4.5 + reach - inside), (100, 4.5 + reach - inside))
                s = Surface("s", [profile(a, h=200.0), profile(b, h=203.0)], 0, "street", extra)
                xy = np.array([[0, 4.5], [1, 5.0], [-1, 4.0], [2, 6.0]], float)
                got, want = s.on_side(xy, xy[0], 203.0), R.on_side(s, xy, xy[0], 203.0)
                self.assertTrue(same(got, want), (extra, inside))
                self.assertGreater(want[0], 202.0, (extra, inside))


class UnreadByMode(unittest.TestCase):
    """A tram track 2 m beside a railway's axis, with no tram axis anywhere: HEAD reads all of it as unread (no tram axis
    within 5 m). (The short cut asks only the track's own mode.)"""

    def test_a_track_beside_another_modes_axis_is_unread(self):
        from terrain3 import sources as S
        axis = np.array([[0, 0], [80, 0], [120, 30]], float)
        rails = [{"mode": "rail", "pts": np.column_stack([axis, np.full(len(axis), 200.0)])}]
        ways = [{"tags": {"railway": "tram"}, "pts": axis + [0, 2.0]}, {"tags": {"railway": "rail"}, "pts": axis + [0, 1.0]}]
        window = shapely.box(-50, -50, 200, 200)
        got, want = S.unread(rails, ways, window), R.unread(rails, ways, window)
        self.assertEqual(got, want)
        self.assertGreater(want["tram"][1], 100)


class InfiniteLines(unittest.TestCase):
    """A corridor whose line lies wholly at infinity in x (every vertex x = inf): its bounds' gap to any point is inf, and
    `locate` raises on it (GEOSException), in HEAD's code as in the repaired. The fail-safes kept on purpose
    keep that: read whole, the solve stops there as before. Without them the corridor is never read and the answer comes
    back as if it were not there."""

    def lines(self):
        good = straight("a", "road", (-50, 0), (50, 0))
        bad = Corridor("inf", "road", shapely.LineString([(np.inf, 0), (np.inf, 1)]), ["inf"])
        xy = np.array([[0, 1.0], [5, -2], [-20, 3]], float)
        return good, bad, xy

    def test_nearest_of_raises_as_before(self):
        good, bad, xy = self.lines()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            with self.assertRaises(shapely.errors.GEOSException):
                R.nearest_of([good, bad], xy)
            with self.assertRaises(shapely.errors.GEOSException):
                B.nearest_of([good, bad], xy)

    def test_a_surface_reads_it_and_raises_as_before(self):
        good, bad, xy = self.lines()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            s = Surface("s", [profile(good, h=200.0), profile(bad, h=201.0)], 0, "street")
            self.assertFalse(s.pruned)
            with self.assertRaises(shapely.errors.GEOSException):
                R.at(s, xy)
            with self.assertRaises(shapely.errors.GEOSException):
                s.at(xy)
            with self.assertRaises(shapely.errors.GEOSException):
                R.on_side(s, xy, xy[0])
            with self.assertRaises(shapely.errors.GEOSException):
                s.on_side(xy, xy[0])


class UnreadPastTheChords(unittest.TestCase):
    """A straight tram track along a row of 21 tram axes with gaps of 9.992 m between their ends; each axis bent by pi/64
    at its ends, so the track leaves each end at a chord's middle of the buffer's round cap (GEOS: 16 segments a quarter).
    The track's 0.5 m samples fall either side of each gap's middle, 4.746 m off the nearest end; the middle is 4.996 m off,
    past the chord (5 cos(pi/64) = 4.99398 m): 4 mm of track out of the band at each of 20 gaps, 0.08 m in all, which
    HEAD rounds to 0.1. The short cut's margin (cos(pi/32), not cos(pi/64)) is what keeps it from answering 0 here."""

    def test_samples_inside_but_track_out_of_the_polygonal_band(self):
        from terrain3 import sources as S
        th, half = np.pi / 64, 4.996
        axes = []
        for i in range(21):
            q, p = (20 * i - (20 - 2 * half) if i else -10.0), 20 * i
            mid = (q + p) / 2
            axes.append(np.array([[q, 0], [mid, -(p - mid) * np.tan(th)], [p, 0]]))
        x0 = half - 0.25 - 5.0
        rails = [{"mode": "tram", "pts": np.column_stack([a, np.full(len(a), 200.0)])} for a in axes]
        ways = [{"tags": {"railway": "tram"}, "pts": np.array([[x0, 0.0], [x0 + 400.0, 0.0]])}]
        window = shapely.box(-50, -50, 500, 50)
        got, want = S.unread(rails, ways, window), R.unread(rails, ways, window)
        self.assertEqual(got, want)
        self.assertEqual(want["tram"], [400.0, 0.1])


if __name__ == "__main__":
    unittest.main()
