"""dtm_walls.openings() builds a chunk's openings tile by tile; within the margin
replace() reads, each tile's piece is the same as the chunk's openings made whole."""

import unittest

import numpy as np
import shapely
from shapely.geometry import LineString, Polygon

import dtm_walls
from dtm_walls import BY_HOUSE, GATE, OPEN, REACH, WAY_MIN


def whole(x):
    """openings() as it was: the whole chunk's openings in one shape."""
    parts = [g for g in x["roads"].values() if not g.is_empty]
    parts = [shapely.union_all(parts).buffer(OPEN)] if parts else []
    ways = x.get("ways") or []
    if ways:
        parts.append(shapely.union_all(shapely.buffer(np.array([ls for ls, _ in ways], dtype=object),
                                                      np.array([max(WAY_MIN, half + OPEN) for _, half in ways]), cap_style="flat")))
    passages = [LineString(p["pts"]).buffer(p["w"] / 2 + 0.5) for p in x.get("passages", []) if len(p["pts"]) > 1]
    gates = [shapely.Point(p["gate"][:2]).buffer(GATE) for p in x.get("plots", []) if p.get("gate")]
    houses = [shapely.Polygon(b["rings"][0], b["rings"][1:]) for b in x.get("buildings", [])]
    if houses:
        parts.append(shapely.union_all(shapely.buffer(shapely.make_valid(np.array(houses, dtype=object)), BY_HOUSE)))
    parts += passages + gates
    return shapely.union_all(parts) if parts else None


def ring(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def chunk():
    """500 m square, four 250 m tiles; everything crosses or touches the tile edges at 250."""
    roads = {
        "a": LineString([(0, 120), (240, 250), (500, 260)]).buffer(6),
        "b": LineString([(250.3, 0), (249.7, 500)]).buffer(4, cap_style="flat"),
        "c": LineString([(100, 400), (260, 240), (400, 100)]).buffer(3),
        "d": Polygon(),
        "e": Polygon([(248, 248), (252, 249), (251, 253), (247, 252)]),
    }
    ways = [(LineString([(0, 251), (500, 249)]), 1.2), (LineString([(249, 0), (251, 500)]), 0.2),
            (LineString([(10, 10), (60, 30)]), 0.5)]
    buildings = [{"rings": [ring(240, 300, 260, 320)]},
                 {"rings": [ring(300, 245, 330, 255), ring(310, 248, 320, 252)]},
                 {"rings": [ring(100, 249.5, 130, 280)]}]
    passages = [{"pts": [[245, 400], [255, 410]], "w": 3}, {"pts": [[1, 1]], "w": 2}]
    plots = [{"gate": [250.5, 150, 0]}, {"gate": None}, {}]
    return {"roads": roads, "ways": ways, "buildings": buildings, "passages": passages, "plots": plots}


class OpeningsTest(unittest.TestCase):
    def test_tiles_match_whole(self):
        x = chunk()
        old = whole(x)
        at = dtm_walls.openings(x)
        for i in range(2):
            for j in range(2):
                box = shapely.box(i * 250, j * 250, (i + 1) * 250, (j + 1) * 250)
                near = box.buffer(REACH)
                new = at(box)
                self.assertIsNotNone(new)
                diff = old.intersection(near).symmetric_difference(new.intersection(near)).area
                self.assertLess(diff, 0.05, (i, j, diff))

    def test_along_lines_matches_tile(self):
        """Asked along some lines, the openings cut those lines as the tile's whole openings do."""
        x = chunk()
        at = dtm_walls.openings(x)
        box = shapely.box(0, 0, 250, 250)
        lines = [LineString([(5, 115), (245, 240)]), LineString([(244, 5), (247, 249)]),
                 LineString([(100, 100), (180, 30), (230, 200)]), LineString([(20, 200), (21, 249.5)])]
        whole_tile = at(box)
        along = at(box, shapely.GeometryCollection(lines))
        for ln in lines:
            a, b = ln.difference(whole_tile), ln.difference(along)
            self.assertAlmostEqual(a.length, b.length, delta=0.02)
            self.assertLess(shapely.hausdorff_distance(a, b), 0.02)

    def test_empty(self):
        at = dtm_walls.openings({"roads": {"d": Polygon()}})
        self.assertIsNone(at(shapely.box(0, 0, 250, 250)))


if __name__ == "__main__":
    unittest.main()
