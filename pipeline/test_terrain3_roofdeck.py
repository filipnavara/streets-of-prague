"""A deck on a building's roof, and what runs below the ground under the building
(`fill.beneath`). Places by hand; nothing here is a place in Prague."""
import unittest

import numpy as np

import test_terrain3_build as T
from terrain3.build import solve_window
from terrain3.oracle import Mesh

LOW, HIGH = 200.0, 206.0
METRO = {"railway": "subway", "tunnel": "yes", "layer": "-3"}
STEPS = {"highway": "steps", "level": "-2;-1"}


def roof(*below, house=True):
    """A street along x = 70 over the roof of a hall (x from 50, y from 25 to 75), level with the
    ground north and south of the hall, and the ground west of x = 50 lower. On the roof it is a
    deck, since the map does not say it is on one (`corridors.grounded`)."""
    all_, road = [(50, 25), (100, 25), (100, 75), (50, 75)], lambda a, b: [(66, a), (74, a), (74, b), (66, b)]
    return T.town(lambda x, y: np.where(x < 50, LOW, HIGH), [("top", {"highway": "service"}, [(70, 0), (70, 25)]), ("deck", {"highway": "service", **({} if house else {"bridge": "yes"})}, [(70, 25), (70, 75)]),
                                                             ("on", {"highway": "service"}, [(70, 75), (70, 100)]), *below],
                  [*([("building", 0, all_)] if house else []), ("pavement", 1, all_), ("road", 1, road(25, 75)), ("road", 0, road(0, 25)), ("road", 0, road(75, 100))],
                  [("transport edge", "1", 1, (x, 25, x, 75, HIGH)) for x in (50, 66, 74, 100)] + [("transport edge", "1", 1, (50, y, 100, y, HIGH)) for y in (25, 75)])


def stacks(r, points):
    m = Mesh(np.array(r.mesh.t), list(r.mesh.owner))
    return [[v[0] for v in m.heights(x + 0.013, y + 0.017)] for x, y in points]


def hollow(r):
    return sum(q.area for _, _, q in r.beneath)


class RoofDeck(unittest.TestCase):
    def test_what_is_open_under_the_deck_digs_no_pit_in_the_roof_beside_it(self):
        """A metro, steps or a subway through under the building: the deck is open over it (E1),
        and the roof beside the deck is as flat as with nothing below."""
        beside, plain = [(x, y) for x in (56, 60, 63, 65, 75, 77, 80) for y in range(28, 73, 3)], hollow(solve_window(roof(), T.BOX, T.quiet))
        for tags in (METRO, STEPS, {"highway": "footway", "tunnel": "yes", "layer": "-1"}):
            r = solve_window(roof(("below", tags, [(0, 50), (100, 50)])), T.BOX, T.quiet)
            self.assertGreater(hollow(r) - plain, 10, tags)
            self.assertLess(np.abs(np.array([v[0] for v in stacks(r, beside)]) - HIGH).max(), 0.1, tags)

    def test_with_no_building_a_way_below_still_opens_the_deck(self):
        r = solve_window(roof(("below", METRO, [(0, 50), (100, 50)]), house=False), T.BOX, T.quiet)
        self.assertGreater(hollow(r) - hollow(solve_window(roof(house=False), T.BOX, T.quiet)), 10)

    def test_a_covered_path_at_the_grounds_level_is_still_under_the_deck(self):
        """Through the building, not below it: told, since nothing gives its height."""
        r = solve_window(roof(("through", {"highway": "footway", "covered": "yes"}, [(0, 50), (100, 50)])), T.BOX, T.quiet)
        self.assertEqual([u["way"] for u in r.unheighted], ["OSM/through"])


if __name__ == "__main__":
    unittest.main()
