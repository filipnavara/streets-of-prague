import unittest

from build_street_furniture import newsstand_trade, transit_furniture


class TransitFurnitureTest(unittest.TestCase):
    def test_only_analogue_street_clocks_with_a_supported_mount(self):
        clock = {"amenity": "clock", "support": "pole", "display": "analog"}
        for faces, kind in [("2", "two-faced clock"), ("3", "three-faced clock"), ("4", "four-faced clock")]:
            self.assertEqual(transit_furniture({**clock, "faces": faces}), kind)
        self.assertEqual(transit_furniture(clock), "three-faced clock")
        for change in ({"display": "digital"}, {"display": "sundial"}, {"support": "wall_mounted"}, {"faces": "1"}):
            self.assertIsNone(transit_furniture({**clock, **change}))

    def test_surface_pid_machines_and_payment_tags(self):
        machine = {"vending": "public_transport_tickets", "operator": "DPP"}
        self.assertEqual(transit_furniture(machine), "ticket machine")
        self.assertEqual(transit_furniture({**machine, "payment:visa": "yes", "level": "0"}), "touch ticket machine")
        for change in ({"indoor": "yes"}, {"level": "-1"}, {"layer": "-1"}, {"location": "underground"},
                       {"level": "1"}, {"operator": "Arriva"}, {"access": "private"}, {"vending": "parking_tickets"}):
            self.assertIsNone(transit_furniture({**machine, **change}))

    def test_newsstand_candidates_require_news_retail(self):
        for tags in ({"shop": "newsagent"}, {"shop": "kiosk", "name": "Puzle trafika"},
                     {"shop": "tobacco", "building": "kiosk"}):
            self.assertTrue(newsstand_trade(tags))
        for tags in ({"shop": "kiosk"}, {"shop": "kiosk", "name": "Kebab48"},
                     {"shop": "newsagent", "level": "-1"}, {"shop": "newsagent", "indoor": "yes"},
                     {"shop": "tobacco", "name": "Cigar Lounge"}, {"shop": "kiosk", "amenity": "fuel"}):
            self.assertFalse(newsstand_trade(tags))
