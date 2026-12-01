"""Build Podolí stadium in metres from the southwest corner of its indoor 50 m pool.

survey.json contains roof outlines from IPR Praha CityGML sheet Prah_7-3,
buildings _143671 and _144950. The basin outlines and the two public doors come
from OpenStreetMap. The local +Y follows the indoor swimming lanes. Elevations
are relative to 193 m above sea level at the Podolská entrance.
"""

import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator
from shapely import constrained_delaunay_triangles, get_parts
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for directory in ("pipeline", "assets/old-town-square"):
    sys.path.insert(0, str(ROOT / directory))
from craft import Atlas, Building, rod
from landmark_colours import pack_glb, parse_glb
from materials import COLOURS, samples

SURVEY = json.loads((HERE / "survey.json").read_text())
# Section through the southern elevation. It dips slightly at the street-side
# eave, rises to the ridge, then descends beneath the open-air grandstand.
roof = PchipInterpolator(
    [-7.35, -5.7, -3.0, 0.2, 3.8, 7.8, 10.1, 12.0, 15, 20, 25, 30.70],
    [13.91, 13.80, 13.92, 15.46, 18.16, 19.12, 19.04, 18.65, 16.9, 13.76, 10.55, 6.70],
)


def floor(m, polygon, z, mat):
    if not isinstance(polygon, Polygon):
        polygon = Polygon(polygon)
    for tri in get_parts(constrained_delaunay_triangles(polygon)):
        coords = np.asarray(orient(tri, sign=1).exterior.coords)[:3]
        m.face([(x, y, z) for x, y in coords], mat)


def top(m, pts, mat, uv=None):
    if np.cross(np.subtract(pts[1], pts[0]), np.subtract(pts[2], pts[0]))[2] < 0:
        pts = pts[::-1]
        if uv is not None:
            uv = uv[::-1]
    m.face(pts, mat, uv)


def wall(m, a, b, low, high, mat):
    m.face([(*a, low), (*b, low), (*b, high), (*a, high)], mat)


def fence(m, a, b, z, height=0.96, spacing=1.6):
    a, b = np.array(a), np.array(b)
    if np.linalg.norm(b - a) < 0.15:
        return
    rod(m, (*a, z + height), (*b, z + height), 0.045, "rail")
    rod(m, (*a, z + height * 0.48), (*b, z + height * 0.48), 0.028, "rail")
    for p in np.linspace(a, b, math.ceil(np.linalg.norm(b - a) / spacing) + 1):
        rod(m, (*p, z), (*p, z + height), 0.034, "rail", 5)


def window_wall(m, a, b, bottom, crown, levels, entrance=False):
    """Masonry between window openings, a recessed pane, four reveals and a proud sill."""
    a, b = np.array(a), np.array(b)
    v = b - a
    length = np.linalg.norm(v)
    if length < 1e-4:
        return
    along = v / length
    out = np.array([along[1], -along[0]])

    def p(s, z, d=0):
        return (*tuple(a + along * s + out * d), z)

    def quad(s0, s1, z0, z1, mat, d=0):
        m.face([p(s0, z0, d), p(s1, z0, d), p(s1, z1, d), p(s0, z1, d)], mat)

    old = bottom
    for z0, z1 in levels:
        quad(0, length, old, z0, "cream")
        old = z1
        bays = len("REHABILITACE") if entrance else max(1, round(length / 3.15))
        for i in range(bays):
            s0 = i * length / bays
            s1 = (i + 1) * length / bays
            jamb = min(0.33, 0.16 * (s1 - s0))
            lo, hi = s0 + jamb, s1 - jamb
            quad(s0, lo, z0, z1, "ivory")
            quad(hi, s1, z0, z1, "ivory")
            # Street-facing pair of doors aligns with OSM's two mapped entrances.
            mid = a + along * (lo + hi) / 2
            door = entrance and 50 < mid[1] < 56 and z0 < 1.6
            sill = z0 if not door else 0.16
            depth = 0.25 if not door else 0.43
            for sa, sb, za, zb in [
                (lo, hi, sill, sill),
                (hi, hi, sill, z1),
                (hi, lo, z1, z1),
                (lo, lo, z1, sill),
            ]:
                m.face(
                    [p(sa, za), p(sb, zb), p(sb, zb, -depth), p(sa, za, -depth)],
                    "concrete",
                )
            quad(lo, hi, sill, z1, "door" if door else "wing-pane", -depth)
            if entrance and z0 > 4:
                # The rehabilitation centre's lettering sits pane by pane inside the sashes.
                u0, u1 = i / bays, (i + 1) / bays
                m.face(
                    [
                        p(lo, sill + 0.04, -depth + 0.01),
                        p(hi, sill + 0.04, -depth + 0.01),
                        p(hi, sill + 0.79, -depth + 0.01),
                        p(lo, sill + 0.79, -depth + 0.01),
                    ],
                    "rehab-letters",
                    [(u0, 1), (u1, 1), (u1, 0), (u0, 0)],
                )
                quad(lo, hi, sill + 0.77, sill + 0.9, "ivory", -0.06)
            mid = (lo + hi) / 2
            quad(mid - 0.065, mid + 0.065, sill, z1, "ivory", -0.08)
            quad(lo, hi, z1 - 0.58, z1 - 0.46, "ivory", -0.08)
            if door:
                for s in (mid - 0.18, mid + 0.18):
                    rod(m, p(s, 1.04, -0.23), p(s, 1.63, -0.23), 0.032, "alloy", 6)
            else:
                m.face(
                    [
                        p(lo, sill, -depth),
                        p(hi, sill, -depth),
                        p(hi, sill, 0.09),
                        p(lo, sill, 0.09),
                    ],
                    "ivory",
                )
    quad(0, length, old, crown, "cream")


def wings(m):
    # The street-level podium under the glass; separate wings have their own
    # floor levels on the downhill side, leaving the public approaches open.
    for key, z, levels in [
        ("south_apron", 4.03, [(0.6, 3.10)]),
        ("foyer", 8.23, [(0.16, 2.95), (4.24, 7.33)]),
    ]:
        ring = np.asarray(orient(Polygon(SURVEY[key])).exterior.coords)[:-1]
        floor(m, ring, z, "concrete")
        for a, b in zip(ring, np.roll(ring, -1, axis=0)):
            entry = key == "foyer" and max(a[0], b[0]) < -14
            window_wall(m, a, b, -0.3, z, levels, entry)
            if entry or (key == "south_apron" and max(a[1], b[1]) < -11):
                fence(m, a, b, z)
    # The entrance sign stands on the Podolská roof parapet, read from the west.
    m.face(
        [
            (-15.27, 65.6, 8.48),
            (-15.27, 55.8, 8.48),
            (-15.27, 55.8, 9.52),
            (-15.27, 65.6, 9.52),
        ],
        "stadium-sign",
    )
    for x in (51.65, 53.35):
        m.box(-15.32, x - 0.18, -14.57, x + 0.18, -0.21, 3.18, "concrete")
    m.box(-16.02, 49.92, -14.6, 55.5, 3.14, 3.38, "ivory")
    # Revolving main door beside its accessible hinged leaf on Podolská.
    cx, cy = -14.76, 53.30
    door_arc = np.column_stack(
        (
            cx + 0.83 * np.cos(np.linspace(math.pi / 2, 1.5 * math.pi, 15)),
            cy + 0.83 * np.sin(np.linspace(math.pi / 2, 1.5 * math.pi, 15)),
        )
    )
    for i, (a, b) in enumerate(zip(door_arc, door_arc[1:])):
        wall(m, a, b, 2.52, 2.80, "alloy")
        if i < 4 or i >= 10:
            wall(m, a, b, 0.18, 2.50, "hall-glass")
        if i in (0, 4, 10, 13):
            rod(m, (*a, 0.18), (*a, 2.52), 0.04, "alloy")
    for angle in (0.4, 2.5, 4.6):
        end = (cx + 0.76 * math.cos(angle), cy + 0.76 * math.sin(angle))
        wall(m, (cx, cy), end, 0.20, 2.47, "wing-pane")
        rod(m, (*end, 0.20), (*end, 2.47), 0.03, "alloy")
    for part in SURVEY["annex"]:
        z = part["z"]
        ring = np.asarray(orient(Polygon(part["ring"]).simplify(0.12)).exterior.coords)[
            :-1
        ]
        floor(m, ring, z, "asphalt")
        lo = 11.08 if z > 12 else -0.54
        levels = (
            [(lo + 0.2, z - 0.38)]
            if z > 12
            else [
                (a, b) for a, b in [(1.0, 3.0), (4.9, 7.0), (8.2, 10.3)] if b < z - 0.2
            ]
        )
        for a, b in zip(ring, np.roll(ring, -1, axis=0)):
            window_wall(m, a, b, lo, z, levels)
            if z > 10 and z < 12 and np.linalg.norm(b - a) > 15:
                fence(m, a, b, z)


def hall(m):
    a, b = -4.15, 56.9
    xs = np.unique(np.r_[np.linspace(-7.35, 12.0, 37), np.linspace(12.0, 30.70, 27)])
    # Folded metal over the crescent-shaped street half; a smooth cream underside
    # is also visible from the basin through the glazed curtain.
    for x0, x1 in zip(xs, xs[1:]):
        z0, z1 = float(roof(x0)), float(roof(x1))
        pts = [(x0, a, z0), (x1, a, z1), (x1, b, z1), (x0, b, z0)]
        if x1 <= 12.001:
            top(m, pts, "metal")
        m.face([(x, y, z - 0.40) for x, y, z in pts[::-1]], "soffit")
        for y, sgn in [(a, -1), (b, 1)]:
            # Deep white edge of the concrete shell follows the exposed wave.
            face = [
                (x0, y + 0.04 * sgn, z0 - 0.42),
                (x1, y + 0.04 * sgn, z1 - 0.42),
                (x1, y + 0.04 * sgn, z1 + 0.18),
                (x0, y + 0.04 * sgn, z0 + 0.18),
            ]
            m.face(face if sgn < 0 else face[::-1], "ivory")
    for y in np.arange(a, b + 0.01, 2.15):
        for x0, x1 in zip(xs[:36], xs[1:37]):
            rod(
                m,
                (x0, y, float(roof(x0)) + 0.02),
                (x1, y, float(roof(x1)) + 0.02),
                0.033,
                "frame",
                4,
            )
    for y in np.arange(a + 0.4, b, 5.9):
        for x0, x1 in zip(xs[::3], list(xs[3::3])):
            rod(
                m,
                (x0, y, float(roof(x0)) - 0.54),
                (x1, y, float(roof(x1)) - 0.54),
                0.15,
                "beam",
                4,
            )
    # Wavy glazed ends and a full row of panes along the western street wall.
    pane_z = 4.18
    for y, sgn in [(a, -1), (b, 1)]:
        xx = np.linspace(-7.35, 30.70, 20)
        for x0, x1 in zip(xx, xx[1:]):
            z0, z1 = roof(x0) - 0.44, roof(x1) - 0.44
            face = [(x0, y, pane_z), (x1, y, pane_z), (x1, y, z1), (x0, y, z0)]
            m.face(face if sgn < 0 else face[::-1], "hall-glass")
            rod(m, (x0, y, pane_z), (x0, y, z0), 0.067, "alloy", 4)
            for z in np.arange(pane_z, min(z0, z1), 1.95):
                rod(m, (x0, y, z), (x1, y, z), 0.047, "alloy", 4)
        rod(m, (xx[-1], y, pane_z), (xx[-1], y, roof(xx[-1]) - 0.43), 0.08, "ivory", 4)
    x = -7.34
    z = float(roof(x)) - 0.35
    for y0, y1 in zip(np.linspace(a, b, 28), np.linspace(a, b, 28)[1:]):
        m.face([(x, y1, pane_z), (x, y0, pane_z), (x, y0, z), (x, y1, z)], "hall-glass")
        rod(m, (x - 0.03, y0, pane_z), (x - 0.03, y0, z), 0.065, "alloy", 4)
    for h in np.arange(pane_z, z, 1.92):
        rod(m, (x - 0.03, a, h), (x - 0.03, b, h), 0.055, "alloy", 4)
    m.box(-7.39, a, 30.6, b, 3.85, pane_z, "tile")
    # The indoor pool's eastern wall carries the stand and an elevated spectator gallery.
    wall(m, (30.53, b), (30.53, a), 3.7, 6.72, "cream")
    for y in np.arange(a + 2, b, 5.8):
        m.box(26.9, y - 0.19, 27.28, y + 0.19, 4.13, 8.15, "beam")
    m.box(26.85, a, 30.55, b, 6.28, 6.54, "concrete")
    fence(m, (26.9, a), (26.9, b), 6.54)


def tier_section(m, inner, outer, low, high, steps):
    """Grandstand between matching polylines, curving around the north end."""
    inner = np.asarray(inner, dtype=float)
    outer = np.asarray(outer, dtype=float)
    for (a0, b0), (a1, b1) in zip(
        zip(inner[:-1], outer[:-1]), zip(inner[1:], outer[1:])
    ):
        span = np.linalg.norm(a1 - a0)
        # Separate banks of continuous blue wooden benches by bare stair aisles.
        bays = max(1, round(span / 10.5))
        for r in range(steps):
            t0, t1 = r / steps, (r + 1) / steps
            p = a0 * (1 - t0) + b0 * t0
            q = a1 * (1 - t0) + b1 * t0
            u = a0 * (1 - t1) + b0 * t1
            v = a1 * (1 - t1) + b1 * t1
            z0, z1 = low + (high - low) * t0, low + (high - low) * t1
            top(m, [(*p, z0), (*q, z0), (*v, z0), (*u, z0)], "concrete")
            wall(m, u, v, z0, z1, "ivory")
            for j in range(bays):
                left = (j + 0.06) / bays
                right = (j + 0.94) / bays
                # A continuous aisle breaks the half-height ranges below the ridge.
                if r in (0, steps // 2):
                    continue
                front = p + 0.41 * (u - p)
                end = q + 0.41 * (v - q)
                rear = p + 0.88 * (u - p)
                end2 = q + 0.88 * (v - q)
                af = front * (1 - left) + end * left
                bf = front * (1 - right) + end * right
                ab = rear * (1 - left) + end2 * left
                bb = rear * (1 - right) + end2 * right
                top(
                    m,
                    [
                        (*af, z0 + 0.17),
                        (*bf, z0 + 0.17),
                        (*bb, z0 + 0.17),
                        (*ab, z0 + 0.17),
                    ],
                    "bench",
                )
                wall(m, af, bf, z0 + 0.10, z0 + 0.17, "bench-edge")
        for p, q in [(a0, b0), (a1, b1)]:
            # Only the two exposed ends need fascia. Internal slices touch.
            if not (np.allclose(p, inner[0]) or np.allclose(p, inner[-1])):
                continue
            pts = [
                (*p, low - 0.04),
                (*q, high - 0.04),
                (*q, high + 0.13),
                (*p, low + 0.13),
            ]
            m.face(pts, "ivory")
            m.face(pts[::-1], "ivory")


def stands(m):
    tier_section(
        m,
        [(30.7, -4.12), (30.22, 56.92)],
        [(12.0, -4.12), (12.0, 56.92)],
        6.70,
        18.65,
        25,
    )
    fence(m, (11.97, -4.12), (11.97, 56.92), 18.67, 1.02)
    inner = np.array(
        [
            [30.22, 56.92],
            [30.04, 85.36],
            [30.72, 89.03],
            [33.04, 91.70],
            [35.4, 92.56],
            [44.39, 94.31],
            [51.65, 94.31],
            [55.81, 94.02],
            [61.14, 93.17],
            [66.52, 91.19],
        ]
    )
    outer = np.array(
        [
            [20.77, 56.84],
            [20.52, 87.03],
            [21.02, 90.75],
            [24.55, 97.0],
            [29.8, 100.84],
            [43.77, 103.5],
            [49.23, 103.83],
            [54.33, 103.74],
            [63.07, 102.57],
            [69.12, 100.21],
        ]
    )
    tier_section(m, inner, outer, 6.68, 12.81, 13)
    for name, height in [("stand_walk", 12.79), ("stand_foot", 6.65)]:
        ring = np.asarray(orient(Polygon(SURVEY[name])).exterior.coords)[:-1]
        floor(m, ring, height, "concrete")
        for a, b in zip(ring, np.roll(ring, -1, axis=0)):
            if name == "stand_walk":
                wall(m, a, b, 4.0, height, "soffit")
                fence(m, a, b, height, 1.01, 2.1)
            else:
                # The poolside edge is a glazed lower gallery, stepped up from the deck.
                window_wall(m, a, b, 4.1, height, [(4.38, 6.32)])
    for y in np.arange(-3, 55, 9.9):
        start = np.array([30.6, y, 6.8])
        end = np.array([12.1, y, 18.7])
        fence_slope(m, start, end)
    for y in (5, 28, 53, 76):
        p = [
            (32.4, y, 6.69),
            (32.4, y, 9.3),
            (32.1, y, 10.75),
            (31.1, y, 11.38),
            (29.7, y, 11.46),
        ]
        for a, b in zip(p, p[1:]):
            rod(m, a, b, 0.08, "rail")
        m.box(29.3, y - 0.37, 30.0, y + 0.37, 11.35, 11.57, "lamp")


def fence_slope(m, start, end):
    for t in np.linspace(0, 1, 7):
        x, y, z = start * (1 - t) + end * t
        rod(m, (x, y, z), (x, y, z + 0.92), 0.032, "rail", 5)
    rod(m, start + [0, 0, 0.92], end + [0, 0, 0.92], 0.049, "rail", 6)


def tiled(m, polygon, z, mat, repeat):
    """Clip the original small material sample to the real paving or water boundary."""
    from shapely.geometry import box

    x0, y0, x1, y1 = polygon.bounds
    for i in range(math.floor(x0 / repeat), math.ceil(x1 / repeat)):
        for j in range(math.floor(y0 / repeat), math.ceil(y1 / repeat)):
            a, b = i * repeat, j * repeat
            cut = polygon.intersection(box(a, b, a + repeat, b + repeat))
            for piece in get_parts(cut):
                if not isinstance(piece, Polygon) or piece.area < 0.002:
                    continue
                for tri in get_parts(constrained_delaunay_triangles(piece)):
                    pts = np.asarray(orient(tri).exterior.coords)[:3]
                    uv = np.clip((pts - [a, b]) / repeat, 0, 1)
                    top(m, [(*p, z) for p in pts], mat, list(uv))


def line_on_water(m, x, y0, y1, z, width, mat):
    top(
        m,
        [
            (x - width / 2, y0, z),
            (x + width / 2, y0, z),
            (x + width / 2, y1, z),
            (x - width / 2, y1, z),
        ],
        mat,
        [(0, 1), (0, 0), (1, 0), (1, 1)],
    )


def pools(m):
    from shapely import union_all
    from shapely.geometry import box

    basins = {k: Polygon(r) for k, r in SURVEY["basins"].items()}
    # A thin tiled apron stops at the basin grouping. The two public roads, lawns
    # and the quarry terraces outside it continue to use the original terrain.
    deck = box(32.4, -5.1, 62.15, 87.85)
    deck = union_all(
        [
            deck,
            basins["900431114"].buffer(0.72, join_style="mitre"),
            box(34.85, -10.2, 57.4, -3.3),
        ]
    )
    tiled(m, deck.difference(union_all(list(basins.values()))), 4.59, "deck", 3.4)
    for bid, pool in basins.items():
        h = {"55936419": 4.97, "25192173": 4.77, "502933460": 4.48}.get(bid, 4.52)
        tiled(m, pool, h, "water", 7.0)
        floor(
            m, pool.buffer(0.30, join_style="mitre").difference(pool), h + 0.12, "ivory"
        )
        ring = np.asarray(orient(pool).exterior.coords)[:-1]
        for a, b in zip(ring, np.roll(ring, -1, axis=0)):
            wall(m, b, a, h, h + 0.12, "cobalt")
        if bid not in ("25192169", "502933460"):
            continue
        xa, ya, xb, yb = pool.bounds
        for lane in range(8):
            x = xa + (lane + 0.5) * (xb - xa) / 8
            line_on_water(m, x, ya + 1, yb - 1, h + 0.015, 0.21, "lane")
            for y in [ya + 1.1, yb - 1.1]:
                top(
                    m,
                    [
                        (x - 0.53, y - 0.11, h + 0.018),
                        (x + 0.53, y - 0.11, h + 0.018),
                        (x + 0.53, y + 0.11, h + 0.018),
                        (x - 0.53, y + 0.11, h + 0.018),
                    ],
                    "lane",
                )
            for y in [ya - 0.68, yb + 0.55]:
                m.box(
                    x - 0.28, y - 0.20, x + 0.28, y + 0.20, h + 0.12, h + 0.50, "alloy"
                )
                m.box(
                    x - 0.36, y - 0.30, x + 0.36, y + 0.30, h + 0.50, h + 0.61, "ivory"
                )
                m.box(
                    x - 0.33, y - 0.27, x + 0.33, y + 0.27, h + 0.61, h + 0.63, "cobalt"
                )
        for line in range(1, 8):
            x = xa + line * (xb - xa) / 8
            for y0, y1 in zip(
                np.linspace(ya + 0.18, yb - 0.18, 15),
                np.linspace(ya + 0.18, yb - 0.18, 15)[1:],
            ):
                line_on_water(m, x, y0, y1, h + 0.055, 0.125, "rope")
        # Stainless ladders at the deck edge, returning over the coping.
        for y in [ya + 3, yb - 3]:
            for dy in [0, 0.54]:
                for sign, x in [(-1, xa), (1, xb)]:
                    a = (x + sign * 0.36, y + dy, h + 0.10)
                    b = (x + sign * 0.36, y + dy, h + 0.86)
                    c = (x - sign * 0.19, y + dy, h + 0.88)
                    d = (x - sign * 0.26, y + dy, h + 0.03)
                    for i, j in [(a, b), (b, c), (c, d)]:
                        rod(m, i, j, 0.031, "alloy", 6)


def diving_tower(m):
    # Three angular cantilevers face north over the deep end of the 33 m basin.
    base = 4.62
    m.box(46.80, -6.8, 51.25, -3.55, base - 0.12, base + 0.14, "concrete")
    for x in [47.5, 50.4]:
        for y0, y1, z1 in [(-6.20, -3.37, 9.78), (-4.0, -5.02, 6.8)]:
            p = [
                (x - 0.18, y0 - 0.23, base),
                (x - 0.18, y0 + 0.24, base),
                (x - 0.18, y1 + 0.24, base + z1),
                (x - 0.18, y1 - 0.23, base + z1),
            ]
            q = [(a + 0.35, b, c) for a, b, c in p]
            m.face(p, "ivory")
            m.face(q[::-1], "ivory")
            for i, j in zip(range(4), [1, 2, 3, 0]):
                m.face([p[i], q[i], q[j], p[j]], "ivory")
    for x0, x1, y0, y1, z in [
        (46.75, 48.5, -5.35, 0.20, 3),
        (49.25, 51.2, -5.6, 0.65, 5),
        (46.70, 48.65, -5.4, 0.20, 7.5),
        (48.40, 50.75, -4.95, 1.10, 10),
    ]:
        m.box(x0, y0, x1, y1, base + z - 0.23, base + z, "ivory")
        for x in [x0 + 0.055, x1 - 0.055]:
            fence(m, (x, y0), (x, y1 - 1.15), base + z, 0.80, 1.22)
    # Inclined stair flights alternate on the rear, with open risers and handrails.
    for i, (z0, z1) in enumerate([(0, 3), (3, 5), (5, 7.5), (7.5, 10)]):
        start, end = (-8.7, -5.25) if i % 2 == 0 else (-5.25, -8.7)
        x = 47.83 if i % 2 == 0 else 49.02
        n = math.ceil((z1 - z0) / 0.19)
        for t in range(n):
            y = start + (end - start) * (t + 0.5) / n
            z = base + z0 + (z1 - z0) * (t + 1) / n
            m.box(x - 0.48, y - 0.145, x + 0.48, y + 0.145, z - 0.08, z, "concrete")
        for xx in [x - 0.52, x + 0.52]:
            a = np.array([xx, start, base + z0])
            b = np.array([xx, end, base + z1])
            rod(m, a, b, 0.065, "ivory")
            fence_slope(m, a, b)
        m.box(
            47.20, end - 0.50, 49.70, end + 0.50, base + z1 - 0.13, base + z1, "ivory"
        )


def export(m):
    tris = np.asarray(m.indices).reshape(-1, 3)
    uv = np.asarray(m.vertices)[:, 6:8][tris].mean(axis=1)
    lo, hi = m.atlas.uv("hall-glass", (0, 0)), m.atlas.uv("hall-glass", (1, 1))
    glass = np.all((uv >= lo) & (uv <= hi), axis=1)
    assert 20 < glass.sum() < 300
    m.indices = np.concatenate([tris[~glass], tris[glass]]).ravel()
    out = ROOT / "public/podoli-pool.glb"
    m.save(
        out,
        "Podoli_swimming_stadium",
        "Survey © IPR Praha, CC BY 4.0. Pool outlines and entrances © OpenStreetMap contributors, ODbL. Architecture model and original textures: Streets of Prague.",
        extent=118,
    )
    doc, blob = parse_glb(out.read_bytes())
    p = doc["meshes"][0]["primitives"][0]
    a = doc["accessors"][p["indices"]]
    count = int(glass.sum()) * 3
    a["count"] -= count
    pane = {
        **a,
        "count": count,
        "byteOffset": a["count"] * (2 if a["componentType"] == 5123 else 4),
    }
    doc["accessors"].append(pane)
    doc["materials"].append(
        {
            "name": "Hall curtain glazing",
            "alphaMode": "BLEND",
            "doubleSided": True,
            "pbrMetallicRoughness": {
                "baseColorTexture": {"index": 0},
                "baseColorFactor": [1, 1, 1, 0.74],
                "metallicFactor": 0,
                "roughnessFactor": 0.45,
            },
        }
    )
    doc["meshes"][0]["primitives"].append(
        {**p, "indices": len(doc["accessors"]) - 1, "material": 1}
    )
    out.write_bytes(pack_glb(doc, blob))


if __name__ == "__main__":
    m = Building(Atlas(1024, samples(), COLOURS))
    wings(m)
    hall(m)
    stands(m)
    pools(m)
    diving_tower(m)
    export(m)
