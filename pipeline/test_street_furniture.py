import unittest

from build_street_furniture import newsstand_trade, parcel_locker, transit_furniture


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

    def test_outdoor_parcel_lockers_preserve_the_mapped_network(self):
        for tags, kind in (({"brand": "Z-Box"}, "Z-BOX"), ({"name": "AlzaBox"}, "AlzaBox"),
                           ({"brand:wikidata": "Q121537464"}, "Z-BOX")):
            self.assertEqual(parcel_locker({"amenity": "parcel_locker", **tags}), kind)
        for override in ({"brand": "PPL Parcelbox", "operator": "Zásilkovna"}, {"indoor": "yes"},
                         {"location": "underground"}, {"level": "-1"}, {"access": "private"}, {"amenity": "post_office"}):
            self.assertIsNone(parcel_locker({"amenity": "parcel_locker", "brand": "Z-Box", **override}))


class PlaygroundTest(unittest.TestCase):
    def test_only_mapped_equipment_one_row_per_shape(self):
        from pyproj import Transformer
        from shapely.affinity import rotate
        from shapely.geometry import LineString, MultiPolygon, Point, box
        from playground_equipment import equipment

        # An identity projection keeps the small test site in metres.
        identity = Transformer.from_crs(3857, 3857, always_xy=True)
        pit = rotate(box(1, 2, 5, 5), 14)
        tags = {"playground": "sandpit"}
        features = [({"leisure": "playground"}, rotate(box(0, 0, 20, 20), 8)),
                    (tags, LineString(pit.exterior.coords)), (tags, MultiPolygon([pit])),
                    (tags, Point(3, 3.5)), ({"playground": "slide"}, LineString([(10, 4), (13, 4)])),
                    ({"playground": "springy", "direction": "180"}, Point(15, 5)),
                    ({"playground": "springy", "playground:theme": "ship"}, Point(16, 5)),
                    ({"playground": "swing"}, Point(8, 8)), ({"playground": "swing"}, Point(8, 8)),
                    ({"leisure": "playground", "access": "private"}, box(21, 21, 30, 30)),
                    ({"playground": "springy"}, Point(25, 25)), ({"playground": "swing", "indoor": "yes"}, Point(2, 7)),
                    ({"playground": "swing", "level": "1"}, Point(3, 7)), ({"playground": "slide"}, Point(80, 80))]
        rows = list(equipment(features, identity, (0, 0, 40, 40)))
        self.assertCountEqual([row[0] for row in rows], ["sandpit", "spring rider", "slide", "swing", "boat spring rider"])
        data = {kind: (p, angle, dims) for kind, p, angle, dims in rows}
        self.assertEqual(data["sandpit"][2], [4, 3])
        self.assertEqual(data["slide"][:2], (Point(11.5, 4), 0))
        self.assertAlmostEqual(data["spring rider"][1], -1.57079633)
