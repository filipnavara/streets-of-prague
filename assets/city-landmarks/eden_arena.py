"""Build only Eden stadium and print its city-landmarks placement from the Prague survey."""

import json
import math
import sys
from itertools import pairwise
from pathlib import Path

import numpy as np
from pyproj import Transformer
from shapely import union_all
from shapely.geometry import LineString, Polygon
from shapely.geometry.polygon import orient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "assets/old-town-square"))
from craft import Building, at, edges, rod, square_crs
from ipr_buildings import buildings, krovak_to_local
from eden_materials import textures

# Centre and bearing of the OSM 105 x 68 m pitch in the full-city projection.
CENTRE = np.array([425.0, 867.25])
ANGLE = math.radians(-3.98)
AXES = np.array([[math.cos(ANGLE), -math.sin(ANGLE)], [math.sin(ANGLE), math.cos(ANGLE)]])
BASE = 209.02
GATES = (np.array([[365.6, 951.8], [483.0, 948.7], [471.4, 778.2], [352.2, 795.3]]) - CENTRE) @ AXES


def survey(crs):
    transform = krovak_to_local(crs)

    def xy(ring):
        return (np.column_stack(transform.transform(*ring[:, :2].T)) - CENTRE) @ AXES

    sheet = ROOT / "pipeline/.cache/ipr/BD3_Prah_5-2.gml"
    faces = next(faces for ident, faces in buildings(sheet) if ident == "_123205")
    grounds = [Polygon(xy(r), [xy(h) for h in holes]) for kind, r, holes in faces if kind == 2]
    shell = max(grounds, key=lambda g: g.area)
    # The hotel projects beyond the northern roofline in two adjoining solids.
    annexes = [
        (xy(r), np.mean(r[:, 2]) - BASE)
        for k, r, _ in faces
        if k == 1 and np.ptp(r[:, 2]) < 0.02 and Polygon(xy(r)).area > 50
    ]
    return shell, union_all(grounds), annexes


def rounded(west, east, south, north, radius):
    """Matching sections on four straight stands and the four rounded corners, CCW."""
    pts = []
    corners = [
        (east - radius, north - radius),
        (west + radius, north - radius),
        (west + radius, south + radius),
        (east - radius, south + radius),
    ]
    for i, centre in enumerate(corners):
        a = i * math.pi / 2
        n = np.array([math.cos(a), math.sin(a)])
        start = corners[i - 1] + radius * n
        end = centre + radius * n
        pts.extend(start + (end - start) * t for t in np.linspace(0, 1, 13 if i % 2 == 0 else 9)[:-1])
        for angle in np.linspace(a, a + math.pi / 2, 6)[:-1]:
            pts.append(centre + radius * np.array([math.cos(angle), math.sin(angle)]))
    return np.array(pts)


def section_lines(shell):
    mouth = rounded(-41.8, 41.6, -60.1, 60.1, 6.5)
    guide = rounded(-77.5, 68, -92, 92, 33)
    outer, inner = [], []
    for p, q in zip(mouth, guide):
        ray = LineString([p - (q - p) * 0.45, p + (q - p) * 1.5])
        outer.append(shell.exterior.intersection(ray).coords[0])
        inner.append(shell.interiors[0].intersection(ray).coords[0])
    return np.array(inner), np.array(outer)


def mix(a, b, t):
    return a + (b - a) * t


def roof_z(x, band):
    # Three surveyed zinc courses: gutter, high point behind the stands, inner lip.
    west = np.clip((38 - x) / 74, 0, 1)
    return (
        229.93 - BASE + 5.0 * west + np.interp(band, [0, 0.48, 0.82, 1], [0, 1.28, 0.36, -0.43 - 0.67 * west])
    )


def canopy(m, inside, outside):
    for i, (a, b) in enumerate(edges(np.arange(len(outside)))):

        def point(u, v, dz=0):
            p = mix(mix(outside[a], outside[b], u), mix(inside[a], inside[b], u), v)
            return at(p, roof_z(p[0], v) + dz)

        def sheet(u, t, v, w, mat, dz=0, down=False):
            face = [point(u, v, dz), point(t, v, dz), point(t, w, dz), point(u, w, dz)]
            m.face(face[::-1] if down else face, mat)

        for v, w in pairwise([0, 0.48, 0.82, 1]):
            sheet(0, 1, v, w, "skylight" if v == 0.82 else "zinc")
            sheet(0, 1, v, w, "skylight" if v == 0.82 else "cedar", -0.48, down=True)
        for v, direction in [(0, 1), (1, -1)]:
            face = [point(0, v, -0.49), point(1, v, -0.49), point(1, v), point(0, v)]
            m.face(face[::direction], "metal")
        # Individual solar tables stop short of the zinc walkways and the inner skylight.
        # The shallow break in the canopy at its crown is shared by the module planes.
        for v, w in [(0.09, 0.275), (0.281, 0.47), (0.49, 0.63), (0.636, 0.78)]:
            spans = [np.linalg.norm(point(1, depth)[:2] - point(0, depth)[:2]) for depth in (v, w)]
            width = math.floor((min(spans) - 0.5) / 0.99) * 0.99
            if width > 0:
                # Whole rectangular modules run across each table. At a corner
                # the shorter inner rows leave stepped strips of zinc exposed.
                u, t = [(1 - width / span) / 2 for span in spans]
                m.face(
                    [point(u, v, 0.09), point(1 - u, v, 0.09), point(1 - t, w, 0.09), point(t, w, 0.09)],
                    "cells",
                )
        rod(m, point(0, 0, -0.08), point(1, 0, -0.08), 0.33, "metal", 8)
        rod(m, point(0, 0.05, -0.65), point(0, 0.99, -0.67), 0.11, "frame", 5)
        if i % 2 == 0:
            rod(m, point(0.36, 0.965, -0.90), point(0.64, 0.965, -0.90), 0.20, "lamp", 6)


def bowl(m, inside, outside):
    # The west directors' boxes separate two rakes. Elsewhere the fans sit on
    # a continuous terrace cut by stairs and short tunnels from the concourse.
    front = rounded(-38.3, 38.3, -56.6, 56.6, 4.2)
    rear = mix(inside, outside, 0.79)
    riser = 0.59
    corners = (rear + np.roll(rear, -1, axis=0)) / 2
    screens = {np.linalg.norm(corners - p, axis=1).argmin() for p in [(-55, 74), (53, -73)]}
    for i, (a, b) in enumerate(edges(np.arange(len(front)))):
        vip = outside[a, 0] < -66 and outside[b, 0] < -66
        rows = 26

        def at_row(u, row, z):
            p = mix(mix(front[a], front[b], u), mix(rear[a], rear[b], u), row / rows)
            return at(p, z)

        def panel(u, v, r, s, z, h, texture):
            # Along the outer rim CCW, then inward, so visible treads face up;
            # a vertical front faces the pitch.
            m.face([at_row(u, s, h), at_row(v, s, h), at_row(v, r, z), at_row(u, r, z)], texture)

        panel(0, 1, 0, 0, -0.25, 1.24, "frame")
        for r in range(rows):
            z = 1.24 + riser * r + (2.65 if vip and r >= 14 else 0)
            rise = riser + (2.65 if vip and r == 13 else 0)
            # Interrupt four rows at each stepped passage out of the concourse.
            portal = i % 2 == 0 and 8 <= r < 12
            aisle = 0.19 if portal else 0.10
            if portal:
                # The tunnel floor stays level under the rising adjacent rows.
                floor = 1.24 + 8 * riser
                panel(0, aisle, r, r + 1, floor, floor, "dark")
                for u in (0, aisle):
                    wall = [
                        at_row(u, r, floor),
                        at_row(u, r + 1, floor),
                        at_row(u, r + 1, z + rise + 0.45),
                        at_row(u, r, z + 0.45),
                    ]
                    m.face(wall if u == aisle else wall[::-1], "concrete")
                if r == 11:
                    panel(0, aisle, r + 1, r + 1, floor, z + rise, "dark")
                    panel(0, aisle, r + 1, r + 1, z + rise, z + rise + 0.35, "white")
            else:
                panel(0, aisle, r, r + 1, z, z, "concrete")
                panel(0, aisle, r + 1, r + 1, z, z + riser, "riser")
            seat = "directors" if vip and abs(outside[a, 1]) < 24 else "seats"
            panel(aisle, 1, r, r + 0.30, z, z, "riser")
            panel(aisle, 1, r + 0.30, r + 0.35, z, z + 0.23, seat)
            panel(aisle, 1, r + 0.35, r + 0.82, z + 0.23, z + 0.26, seat)
            panel(aisle, 1, r + 0.82, r + 0.87, z + 0.26, z + 0.47, seat)
            panel(aisle, 1, r + 0.87, r + 1, z + 0.47, z + riser, "riser")
            if vip and r == 13:
                panel(0, 1, r + 1, r + 1, z + riser, z + 0.69, "white")
                panel(0, 1, r + 1, r + 1, z + 0.69, z + rise - 0.19, "pane")
                panel(0, 1, r + 1, r + 1, z + rise - 0.19, z + rise, "white")
                for u in (0.18, 0.39, 0.61, 0.82):
                    rod(
                        m,
                        at_row(u, r + 0.97, z + 0.67),
                        at_row(u, r + 0.97, z + rise - 0.18),
                        0.055,
                        "metal",
                        4,
                    )
        z = 1.24 + rows * riser + (2.65 if vip else 0)
        # Walkway behind the final row and the inner elevation of the outer
        # shell. From the pitch the occupied hotel and west stand have a back
        # wall; only the other stands have a daylight slot below the cedar.
        fascia = Bay(m, rear[b], rear[a])
        outer_inner = Bay(m, mix(inside[b], outside[b], 0.94), mix(inside[a], outside[a], 0.94))
        m.face(
            [outer_inner.p(1, 0, z), outer_inner.p(0, 0, z), fascia.p(0, 0, z), fascia.p(1, 0, z)], "concrete"
        )
        fascia.face(0, 1, z, z + 1.22, "red" if vip else "shell")
        mid = (outside[a] + outside[b]) / 2
        closed = mid[0] < -31 or mid[1] > 75
        high = roof_z(mid[0], 0.07) - (0.65 if closed else 1.8)
        outer_inner.face(0, 1, z - 0.2, high, "frame")
        if vip and abs(mid[1]) < 40:
            fascia.face(0, 1, z + 1.22, z + 3.45, "arena" if i % 4 == 0 else "red")
            outer_inner.face(0.03, 0.97, z + 3.4, high - 0.35, "pane", -0.06)
        else:
            fascia.face(0, 1, z + 1.22, max(z + 1.6, high - 1.0), "shell")
        if i in screens:
            # Suspended rectangular video boards face the field across the
            # corners. Their mounting bars disappear into the roof soffit.
            for u in (-0.17, 1.17):
                rod(m, fascia.p(u, -0.58, z + 0.25), fascia.p(u, -0.58, high + 0.70), 0.15, "frame", 6)
            fascia.face(-0.47, 1.47, z - 0.2, z + 4.0, "frame", -0.82)
            fascia.face(-0.43, 1.43, z - 0.04, z + 3.84, "dark", -0.84)
        rod(
            m,
            outer_inner.p(0.03, -0.35, z),
            outer_inner.p(0.03, -0.35, roof_z(mid[0], 0.07) - 0.36),
            0.20,
            "metal",
            6,
        )
        # The terrace underside is visible between the columns of the eastern concourse.
        m.face(
            [at_row(0, 10, 5.1), at_row(1, 10, 5.1), at_row(1, rows, z - 0.54), at_row(0, rows, z - 0.54)],
            "riser",
        )
        rod(m, at_row(0, 10, 4.85), at_row(0, rows, z - 0.80), 0.37, "concrete", 4)


class Bay:
    """One elevation bay. u runs to the viewer's right and d runs into the building."""

    def __init__(self, mesh, a, b):
        self.m, self.a, self.b = mesh, a, b
        self.span = np.linalg.norm(b - a)
        self.n = np.array([a[1] - b[1], b[0] - a[0]]) / self.span

    def p(self, u, d, z):
        return at(mix(self.a, self.b, u) + d * self.n, z)

    def face(self, u, v, z, h, mat, d=0):
        self.m.face([self.p(u, d, z), self.p(v, d, z), self.p(v, d, h), self.p(u, d, h)], mat)

    def recess(self, u, v, z, h, depth, mat):
        self.face(u, v, z, h, mat, depth)
        corners = [(u, z), (v, z), (v, h), (u, h)]
        for (f, l), (t, k) in zip(corners, corners[1:] + corners[:1]):
            self.m.face([self.p(f, 0, l), self.p(t, 0, k), self.p(t, depth, k), self.p(f, depth, l)], "frame")

    def windows(self, z, h, mat, count, wide=0.65):
        for j in range(count):
            u, v = (j + (1 - wide) / 2) / count, (j + (1 + wide) / 2) / count
            self.face(j / count, u, z, h, mat)
            self.recess(u, v, z, h, 0.23, "pane")
            self.face((u + v) / 2 - 0.007, (u + v) / 2 + 0.007, z, h, "metal", 0.17)
            self.face(v, (j + 1) / count, z, h, mat)

    def gate(self, number, base):
        self.recess(0.03, 0.97, base, base + 3.1, 1.15, "dark")
        for u in np.linspace(0.075, 0.925, 14):
            rod(self.m, self.p(u, 0.31, base), self.p(u, 0.31, base + 2.9), 0.038, "metal", 5)
        self.face(0.02, 0.98, base + 3.1, base + 4.0, "gate" + str(number), -0.03)

    def retail(self, base, top, label=None):
        self.recess(0.045, 0.955, base, top - 0.62, 0.55, "pane")
        for u in [0.22, 0.40, 0.50, 0.60, 0.78]:
            self.face(u - 0.009, u + 0.009, base, top - 0.62, "frame", 0.45)
        self.face(0.045, 0.955, base + 2.35, base + 2.44, "metal", 0.45)
        self.face(0.045, 0.955, top - 0.62, top, label or "frame")


def elevations(m, outside):
    centres = (outside + np.roll(outside, -1, axis=0)) / 2
    numbered = {np.linalg.norm(centres - g, axis=1).argmin(): n for n, g in enumerate(GATES, 1)}
    main = min(range(len(centres)), key=lambda i: np.linalg.norm(centres[i] - [-78, 0]))
    for i, (a, b) in enumerate(edges(outside)):
        x, y = centres[i]
        # Wall cladding is set behind the broad continuous lip of the canopy.
        bay = Bay(m, a, b)
        bay = Bay(m, a + bay.n * 1.05, b + bay.n * 1.05)
        top = roof_z(x, 0) - 0.7
        floor = 3.92
        gate = numbered.get(i)
        public = x < -31 or (y > 75 and x < 35)
        if public:
            bay.face(0, 1, -1, floor, "shell")
            podium = floor + 4.0
            if gate:
                bay.gate(gate, floor)
            else:
                label = "museum" if i == main else "shop" if x < -71 and -26 < y < -16 else None
                bay.retail(floor, podium, label)
            for u, v in [(0, 0.045), (0.955, 1)]:
                bay.face(u, v, floor, podium, "shell")
            if i == main:
                bay.recess(0.04, 0.96, podium, top - 0.55, 0.51, "pane")
                for z in np.arange(podium + 0.6, top - 0.6, 3.35):
                    bay.face(0.04, 0.96, z, z + 0.18, "metal", 0.25)
                for u, v in [(0, 0.04), (0.96, 1)]:
                    bay.face(u, v, podium, top - 0.55, "white")
                # The central glass lobby has a projecting fan of glazed
                # panels. Its outer edge marks the museum door from the plaza.
                for j in range(6):
                    u, v = j / 6, (j + 1) / 6
                    m.face(
                        [
                            bay.p(u, -3.65, podium - 0.35),
                            bay.p(v, -3.65, podium - 0.35),
                            bay.p(v, 0, podium + 0.3),
                            bay.p(u, 0, podium + 0.3),
                        ],
                        "skylight",
                    )
                    rod(m, bay.p(u, -3.65, podium - 0.42), bay.p(u, 0, podium + 0.23), 0.10, "metal", 5)
                rod(m, bay.p(0, -3.65, podium - 0.44), bay.p(1, -3.65, podium - 0.44), 0.11, "metal", 6)
                for u in (0.025, 0.975):
                    rod(m, bay.p(u, -3.55, podium - 0.34), bay.p(u, 0, podium + 2.55), 0.046, "metal", 5)
                # The venue name sits on a steel frame above the museum lobby.
                bay.face(-0.42, 1.42, top + 0.9, top + 2.45, "arena", 0.35)
                for u in (-0.35, 0.17, 0.83, 1.35):
                    rod(m, bay.p(u, 0.48, top - 0.2), bay.p(u, 0.48, top + 2.45), 0.075, "metal", 5)
                    rod(m, bay.p(u, 0.48, top + 2.30), bay.p(u, 1.9, top + 0.18), 0.055, "metal", 5)
            else:
                last = podium
                for level, z in enumerate(np.linspace(podium + 0.9, top - 2.95, 4)):
                    bay.face(0, 1, last, z, "clay")
                    ribbon = x < -68 and (level + i // 2) % 3 == 0
                    bay.windows(
                        z,
                        z + 1.40,
                        "clay",
                        max(1, round(bay.span / (5.2 if ribbon else 3.15))),
                        wide=0.92 if ribbon else 0.60,
                    )
                    last = z + 1.40
                bay.face(0, 1, last, top - 0.55, "clay")
                if x < -74 and i % 3 == 0:
                    bay.face(0.10, 0.90, podium + 0.3, top - 0.9, "banner" + str((i // 3) % 3), -0.16)
            bay.face(0, 1, top - 0.55, top, "frame")
        else:
            # Exposed concrete rakers, concourse deck and set-back turnstiles.
            # The shadow gap below the cedar overhang stays open.
            podium = floor + 3.95
            back = Bay(m, a + bay.n * 5.7, b + bay.n * 5.7)
            back.face(0, 1, -1, floor, "shell")
            if gate:
                back.gate(gate, floor)
            else:
                back.face(0, 1, floor, podium, "shell")
                back.face(0.33, 0.67, floor, floor + 2.72, "red", -0.07)
            back.face(0, 1, podium, top - 4.1, "riser")
            bay.face(0, 1, top - 4.2, top - 1.7, "concrete")
            m.face(
                [
                    bay.p(0, 0, top - 4.2),
                    bay.p(1, 0, top - 4.2),
                    bay.p(1, 5, top - 4.2),
                    bay.p(0, 5, top - 4.2),
                ][::-1],
                "riser",
            )
            rod(m, bay.p(0.06, 1.65, -0.45), bay.p(0.06, 0.32, top - 2.2), 0.46, "concrete", 4)
            rod(m, bay.p(0.06, 4.7, top - 3.1), bay.p(0.06, 1.42, 3.8), 0.24, "concrete", 4)
        if i % 2 == 0:
            rod(m, bay.p(0.01, -0.14, 0.0), bay.p(0.01, -0.14, top), 0.095, "metal", 6)


def hotel(m, annexes):
    for ring, height in annexes:
        poly = orient(Polygon(ring), 1)
        ring = np.array(poly.exterior.coords[:-1])
        m.face([at(p, height) for p in ring], "zinc")
        for a, b in edges(ring):
            length = np.linalg.norm(b - a)
            count = max(1, round(length / 6.2))
            for j in range(count):
                bay = Bay(m, mix(a, b, j / count), mix(a, b, (j + 1) / count))
                bay.face(0, 1, -0.4, 4.0, "shell")
                bay.retail(4.0, 7.7, "hotel" if j == count // 2 and length > 33 and bay.n[1] < 0 else None)
                bay.face(0, 0.045, 4.0, 7.7, "shell")
                bay.face(0.955, 1, 4.0, 7.7, "shell")
                last = 7.7
                for z in np.arange(8.35, height - 1.45, 3.05):
                    bay.face(0, 1, last, z, "shell")
                    bay.windows(z, z + 1.44, "clay", 2)
                    last = z + 1.44
                bay.face(0, 1, last, height, "shell")


def pitch_fittings(m):
    # The map already draws the surveyed turf, touchlines and penalty areas.
    for side in (-1, 1):
        y = side * 52.5
        base = 0.30 if side < 0 else 0.60
        for x in (-3.66, 3.66):
            rod(m, (x, y, base - 0.12), (x, y, base + 2.44), 0.065, "white", 8)
            rod(m, (x, y, base + 2.44), (x, y + 1.75 * side, base + 2.10), 0.043, "metal", 6)
            rod(m, (x, y + 1.75 * side, base + 2.10), (x, y + 1.95 * side, base), 0.039, "metal", 6)
        rod(m, (-3.70, y, base + 2.44), (3.70, y, base + 2.44), 0.065, "white", 8)
        for x in np.linspace(-3.66, 3.66, 31):
            rod(m, (x, y + 1.75 * side, base + 2.10), (x, y + 1.95 * side, base), 0.012, "white", 3)
        for h in np.linspace(0.10, 2.1, 9):
            depth = 1.95 - 0.2 * h / 2.1
            rod(m, (-3.66, y + depth * side, base + h), (3.66, y + depth * side, base + h), 0.012, "white", 3)


def build(crs):
    shell, footprint, annexes = survey(crs)
    inner, outer = section_lines(shell)
    m = Building(textures())
    bowl(m, inner, outer)
    canopy(m, inner, outer)
    elevations(m, outer)
    hotel(m, annexes)
    pitch_fittings(m)
    m.save(
        ROOT / "public/city-landmarks/eden-arena.glb",
        "Stadion Eden",
        "City survey © IPR Praha, CC BY 4.0. Pitch and gate positions © OpenStreetMap contributors. "
        "Custom stadium and material atlas by Streets of Prague.",
        extent=106,
    )
    geo = Transformer.from_crs(crs, 4326, always_xy=True)
    mask = footprint.buffer(1.05, join_style="mitre").simplify(0.09)
    return dict(
        name="eden-arena",
        origin=np.round(geo.transform(*CENTRE), 9).tolist(),
        axis=np.round(geo.transform(*(CENTRE + 100 * AXES[:, 0])), 9).tolist(),
        elevation=BASE,
        polygons=[[np.round(r.coords[:-1], 2).tolist() for r in [mask.exterior, *mask.interiors]]],
    )


if __name__ == "__main__":
    print(json.dumps(build(square_crs()), separators=(",", ":")))
