"""The slot between a deck and the street on the ground that the same route lands on, where the
solver cut that route in two and so has them in two groups (terrain3/plan.py, `slots`).

Run: python -m unittest test_terrain3_slots"""
import types
import unittest
from unittest import mock

import numpy as np
import shapely

import terrain3.build as B
import test_terrain3_build as T
from terrain3 import corridors as C, plan
from terrain3.evidence import Work

UP = 210.8


def surface(ids, y=0.0, z=UP, x=(0, 40), kind="street"):
    """A level surface of routes `ids`, each along y = `y` from x[0] to x[1]."""
    line = shapely.LineString([(x[0], y), (x[1], y)])
    return types.SimpleNamespace(name=ids[0], kind=kind, at=lambda p: np.full(len(p), float(z)), members=[types.SimpleNamespace(c=types.SimpleNamespace(id=i, line=line)) for i in ids])


# A deck up to x = 20 and the street it lands on from there, whose outline has a notch of 0.6 m2
# at the deck's edge (two round outlines that meet: the pit by Wilsonova had 0.44 m2).
DECK = shapely.box(0, -4, 20, 4)
NOTCH = shapely.Polygon([(20, 1), (21, 1.6), (20, 2.2)])


class Slots(unittest.TestCase):
    def shut(self, deck=("way@0",), street=("way@1", "other"), notch=NOTCH, **k):
        """The area of the notch that `slots` closes."""
        s = surface(deck, x=(0, 20))
        got = plan.slots(s, DECK, [(surface(street, x=(20, 40), **k), shapely.box(20, -4, 40, 4).difference(notch))])
        self.assertTrue(all(q.intersection(DECK).area < 1e-6 for q in got))
        return sum(q.intersection(notch).area for q in got)

    def test_the_slot_where_a_cut_route_lands_is_shut(self):
        self.assertAlmostEqual(self.shut(), NOTCH.area, delta=0.02)

    def test_not_beside_another_route(self):
        self.assertEqual(self.shut(street=("other@1",)), 0)
        self.assertEqual(self.shut(deck=("way",), street=("way",)), 0)

    def test_not_far_from_the_routes_line(self):
        far = shapely.box(20, -4, 40, 12).difference(shapely.affinity.translate(NOTCH, 0, 6))
        s = surface(("way@0",), x=(0, 20))
        self.assertEqual(plan.slots(s, shapely.box(0, -4, 20, 12), [(surface(("way@1",), x=(20, 40)), far)]), [])

    def test_not_to_a_street_at_another_height(self):
        self.assertEqual(self.shut(z=UP - plan.SAME - 0.1), 0)
        self.assertGreater(self.shut(z=UP - plan.SAME + 0.1), 0.5)

    def test_not_what_is_wider_than_a_joint(self):
        wide = shapely.box(20, 0, 22.5, 2.5)
        self.assertLess(self.shut(notch=wide), 0.3)

    def test_not_the_tip_of_a_wider_island(self):
        # (69_78: with its tip cut off, an island at the deck's edge was one with the ground under
        # the deck, and its corner sank by 2 m.)
        self.assertEqual(self.shut(notch=shapely.Polygon([(20, 0), (26, -0.8), (26, 0.8)])), 0)

    def test_not_a_slot_in_the_street_alone(self):
        # (A slot that the deck does not come to is the street's own: an island, a kerb.)
        self.assertEqual(self.shut(notch=shapely.affinity.translate(NOTCH, 0.4, 0)), 0)

    def test_a_route_cut_in_two_has_no_slot_where_it_lands(self):
        """`overpass`, its one route cut where the deck ends, as `corridors.cut` does it, and a notch
        in the outline of the street it lands on: nothing is left between the two."""
        w, cut = Work(T.overpass(), T.BOX), iter([{1}, set(), set()])
        B.evidence(w)
        with mock.patch.object(C, "tangled", lambda *a, **k: next(cut)):
            B.plan(w)
        self.assertEqual([c.id[-2:] for c in w.found[1:]], ["@0", "@1"])
        notch = shapely.Polygon([(72, 51), (73, 51.6), (72, 52.2)])
        w.owned["ground"] = [(g, p.difference(notch) if n else p) for n, (g, p) in enumerate(w.owned["ground"])]
        B.transport(w)
        B.surfaces(w)
        left = notch.difference(shapely.union_all([p for _, p in w.ground + w.decks]))
        self.assertLess(left.area, 0.02)

    def test_the_decks_take_their_slots(self):
        w, told = Work(T.overpass(), T.BOX), []
        extra = shapely.box(72, 47, 73, 48)
        for f in (B.evidence, B.plan, B.transport):
            f(w)
        with mock.patch.object(plan, "slots", lambda s, shape, ground: told.append((s, shape, ground)) or [extra]):
            B.surfaces(w)
        self.assertEqual([s.name for s, *_ in told], [s.name for s, _ in w.decks])
        self.assertTrue(told and all(g is w.ground for *_, g in told))
        self.assertTrue(all(p.covers(extra.buffer(-0.02)) and p.area > q.area for (_, p), (_, q, _) in zip(w.decks, told)))


if __name__ == "__main__":
    unittest.main()
