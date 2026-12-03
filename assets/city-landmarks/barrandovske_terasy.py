"""Barrandovské terasy. Rebuild only this site and print its city-landmarks placement.

    uv run --project pipeline python assets/city-landmarks/barrandovske_terasy.py

Local +X follows the dining room towards the river. Heights are metres above 232 m Bpv.
The 2023 survey supplies the restaurant envelope. The garden follows the available
strip between the cliff and the newer curved hotel on the IPR orthophoto.
"""

import json
import math
import sys
from itertools import pairwise
from pathlib import Path

import numpy as np
import shapely
from PIL import Image
from pyproj import Transformer
from scipy.interpolate import CubicSpline
from shapely.geometry import LineString, Polygon, box
from shapely.geometry.polygon import orient

ROOT = Path(__file__).resolve().parents[2]
for lib in ["assets/old-town-square", "assets/prague-castle", "assets/national-theatre"]:
    sys.path.insert(0, str(ROOT / lib))
from craft import Atlas, Building, at, rod, square_crs
from ipr_buildings import buildings, krovak_to_local
from landmark_colours import pack_glb, parse_glb
from masonry import Plane, polygons
from materials import SCALE

NAME = "barrandovske-terasy"
TITLE = "Barrandovské terasy"
CENTRE = np.array([-4522.6, -2454.7])
BASE = 232.0
TURN = math.radians(-19.55)
AXES = np.array([[math.cos(TURN), -math.sin(TURN)], [math.sin(TURN), math.cos(TURN)]])
CREAM, LIP, FELT, PAVING = "limewash", "white-coping", "roof-felt", "terrace-paving"


def textures():
    colors = {
        CREAM: (231, 228, 213),
        LIP: (240, 237, 224),
        "soffit": (197, 194, 180),
        "return": (152, 149, 138),
        "frame": (175, 177, 166),
        "rail": (101, 107, 104),
        "sill": (169, 161, 142),
        "steel": (53, 63, 67),
        "stair": (199, 205, 197),
        "interior": (95, 106, 110),
        "vault": (177, 182, 180),
        "canvas": (214, 200, 168),
        "canvas-edge": (180, 160, 131),
        "wood": (143, 111, 81),
        "leaves": (91, 108, 66),
        "grass": (126, 137, 87),
    }
    rng = np.random.default_rng(1929)
    y, x = np.mgrid[:128, :128]
    noise = rng.normal(0, 3.2, (128, 128))
    images = {}

    def material(key, rgb, variation):
        images[key] = Image.fromarray(np.uint8(np.clip(rgb + variation[:, :, None], 0, 255))).resize(
            (96, 96), Image.Resampling.LANCZOS
        )

    # Four by four concrete pavers, staggered by half a stone in alternate courses.
    joint = ((x + (y // 32 % 2) * 16) % 32 == 0) | (y % 32 == 0)
    material(PAVING, np.array([185, 177, 159]), noise - 23 * joint)
    material(FELT, np.array([129, 133, 129]), noise - 14 * (x % 32 < 2) - 8 * (y == 0))
    material("revetment", np.array([157, 151, 137]), noise * 1.6 - 24 * joint)
    for i in range(6):
        sky = 19 * np.cos(y / 128 * 2.8) + 10 * np.sin(x / 88 + i * 1.7)
        sky += (i % 3 - 1) * 7 + 4 * np.sin((x + 2 * y) / 63 + i)
        material(f"pane{i}", np.array([85, 106, 118]), sky)
    material("stair-glass", np.array([87, 124, 149]), 15 * np.cos(y / 45) + 7 * np.sin(x / 50))
    SCALE.update({PAVING: (2.8, 2.8), FELT: (5.6, 6.4), "revetment": (3.4, 1.6)})
    return Atlas(512, images, colors)


def survey(crs):
    transform = krovak_to_local(crs)
    sheet = ROOT / "pipeline/.cache/ipr/BD3_Prah_7-4.gml"
    for bid, faces in buildings(sheet):
        if bid == "_165186":
            return {
                i: Polygon((np.column_stack(transform.transform(*ring[:, :2].T)) - CENTRE) @ AXES)
                for i, (kind, ring, _) in enumerate(faces)
                if kind == 1
            }
    raise ValueError(f"Restaurant _165186 is missing from {sheet}")


def loop(poly):
    return np.asarray(orient(poly, 1).exterior.coords)[:-1]


def cap(mesh, shape, z, mat, underside=False):
    for poly in polygons(shape):
        pts = loop(poly)
        if underside:
            pts = pts[::-1]
        plane = Plane(
            mesh,
            np.array([at(p, z) for p in pts]),
            [np.array([at(p, z) for p in r.coords[:-1]]) for r in poly.interiors],
        )
        plane.textured(plane.shape, mat)


def slab(mesh, shape, bottom, top, surface=PAVING, side=CREAM, underside=False):
    cap(mesh, shape, top, surface)
    if underside:
        cap(mesh, shape, bottom, "soffit", True)
    for poly in polygons(shape):
        for ring in [orient(poly, 1).exterior, *orient(poly, 1).interiors]:
            for a, b in pairwise(ring.coords):
                mesh.wall(a, b, bottom, top, side)


def softened(poly, radius):
    return poly.buffer(-radius, join_style="mitre").buffer(radius, quad_segs=6).simplify(0.015)


def rail(mesh, points, base, height=0.98, pitch=1.65):
    """Continuous pipe rails with evenly spaced stanchions, including at the ends."""
    points = np.asarray(points)
    path = LineString(points)
    for distance in np.linspace(0, path.length, math.ceil(path.length / pitch) + 1):
        p = path.interpolate(distance).coords[0]
        rod(mesh, at(p, base), at(p, base + height), 0.033, "rail", 6)
    # Bend each tube around the corners as a continuous mesh. This leaves an
    # unbroken handrail and only two end caps even on the long cliff-side curve.
    along = np.gradient(points, axis=0)
    along /= np.linalg.norm(along, axis=1)[:, None]
    sideways = np.column_stack((-along[:, 1], along[:, 0], np.zeros(len(points))))
    angles = np.arange(6) * math.tau / 6
    normals = sideways[:, None, :] * np.cos(angles)[None, :, None]
    normals[:, :, 2] = np.sin(angles)
    for dz, radius in [(0.36 * height, 0.025), (0.66 * height, 0.025), (height, 0.043)]:
        centre = np.column_stack((points, np.full(len(points), base + dz)))
        rings = centre[:, None, :] + radius * normals
        for i in range(len(points) - 1):
            for j in range(6):
                k = (j + 1) % 6
                corners = [(i, j), (i, k), (i + 1, k), (i + 1, j)]
                mesh.face(
                    [rings[idx] for idx in corners],
                    "rail",
                    [(0.5, 0.5)] * 4,
                    [normals[idx] for idx in corners],
                )
        mesh.face(rings[0, ::-1], "rail")
        mesh.face(rings[-1], "rail")


def window(f, a, b, sill, head, lights, *, door=False, transom=True):
    """Window reveal, glazing, projecting sill and metal casements, in wall metres."""

    def quad(l, r, low, high):
        return np.array([(l, low), (r, low), (r, high), (l, high)])

    depth = 0.22 if not door else 0.34
    border = quad(a, b, sill, head)
    f.cuts.append(Polygon(border))
    f.strip(border, border, 0, -depth, "return")
    if not door:
        f.ledge((a + b) / 2, sill - 0.065, b - a + 0.08, 0.08, 0.095, "sill")
    for j in range(lights):
        l = a + (b - a) * j / lights
        r = a + (b - a) * (j + 1) / lights
        f.mesh.face(f.lift(quad(l, r, sill, head), -depth), f"pane{(int(sill * 4) + j) % 6}")
        f.mesh.face(f.lift(quad(l, l + 0.068, sill, head), -0.12), "frame")
        f.mesh.face(
            [
                *f.lift([[l + 0.068, sill], [l + 0.068, head]], -0.12),
                *f.lift([[l + 0.068, head], [l + 0.068, sill]], -depth),
            ],
            "return",
        )
    for z in [sill, head - 0.065] + ([head - min(0.72, (head - sill) * 0.37)] if transom else []):
        f.mesh.face(f.lift(quad(a, b, z, z + 0.065), -0.12), "frame")
    if door:
        p = f.lift([[(a + b) / 2 - 0.13, sill + 0.78]], -0.08)[0]
        rod(f.mesh, p, p + [0, 0, 0.47], 0.027, "rail", 6)


def car_park_entrance(f, l, r):
    # The street door is a pair of glazed leaves set deep in a white rectangular portal.
    mid = (l + r) / 2
    low, high = 1.98, 4.52

    def rect(a, b, z, h):
        return np.array([(a, z), (b, z), (b, h), (a, h)])

    opening = rect(mid - 1.42, mid + 1.42, low, high)
    f.cuts.append(Polygon(opening))
    f.strip(opening, opening, 0, -0.54, "return")

    def panel(a, b, z, h, depth, mat):
        f.mesh.face(f.lift(rect(a, b, z, h), depth), mat)

    for left, right in [(mid - 1.42, mid - 0.91), (mid + 0.91, mid + 1.42)]:
        panel(left, right, low, high, -0.54, CREAM)
    for left, right in [(mid - 0.91, mid), (mid, mid + 0.91)]:
        panel(left, right, low, high, -0.54, "pane3")
        panel(left, left + 0.065, low, high, -0.48, "frame")
        panel(right - 0.045, right, low, high, -0.48, "frame")
        panel(left, right, low, low + 0.21, -0.48, "frame")
        panel(left, right, low + 2.02, low + 2.11, -0.48, "frame")
        handle = f.lift([[(left + right) / 2 + (0.28 if left < mid else -0.28), low + 0.78]], -0.40)[0]
        rod(f.mesh, handle, handle + [0, 0, 0.42], 0.031, "rail", 6)
    for left, right in [(mid - 1.60, mid - 1.42), (mid + 1.42, mid + 1.60)]:
        f.relief(rect(left, right, low, high), 0.085, LIP)
    # From the car park towards the recessed leaves, two pink-granite treads.
    for a, b, z in [(-0.54, 0.48, 1.98), (0.48, 0.86, 1.83)]:
        corners = [
            f.lift([[u, 0]], d)[0][:2]
            for u, d in [(mid - 1.59, a), (mid + 1.59, a), (mid + 1.59, b), (mid - 1.59, b)]
        ]
        slab(f.mesh, Polygon(corners), 1.48, z, "sill", "sill")


def walls(mesh, shape, base, top, style):
    for a, b in pairwise(orient(shape, 1).exterior.coords):
        length = math.dist(a, b)
        if length < 0.005:
            continue
        f = Plane(mesh, np.array([at(a, base), at(b, base), at(b, top), at(a, top)]))
        l, _, r, _ = f.shape.bounds
        x, y = (np.array(a) + b) / 2
        # The long wall facing the car park has a deep double-leaf portal,
        # high service windows and a large low window on the entrance floor.
        entrance = style == "street" and x < -11 and -6.5 < y < 1 and length > 4
        valley = (f.normal[0] > 0.52 and y < 4) or (f.normal[1] < -0.5 and x > -3.4)
        if entrance:
            car_park_entrance(f, l, r)
        elif length > 1.12:
            if style == "office":
                if length > 4:
                    width = min(3.64, length * 0.58)
                    window(f, (l + r - width) / 2, (l + r + width) / 2, base + 0.62, top - 0.44, 4)
            elif valley or style == "hall" and x > 2:
                bays = max(1, round(length / 4.2))
                for i in range(bays):
                    w = length / bays
                    left = l + i * w
                    window(
                        f,
                        left + 0.15,
                        left + w - 0.15,
                        max(2.27 if i % 3 == 1 else 2.61, base + 0.43),
                        top - 0.24,
                        max(1, round(w / 1.05)),
                        door=style == "street" and i % 3 == 1,
                    )
            else:
                bays = max(1, round(length / 3.5))
                for i in range(bays):
                    w = length / bays
                    mid = l + (i + 0.5) * w
                    span = w * (0.76 if w > 2.9 else 0.58)
                    low = (2.28 if i % 2 == 0 else 2.99) if style == "street" else base + 0.81
                    window(f, mid - span / 2, mid + span / 2, low, top - 0.38, max(1, round(span / 0.9)))
        f.finish(CREAM)


def restaurant(mesh, roofs):
    footprint = shapely.union_all(list(roofs.values())).buffer(0.018).buffer(-0.018).simplify(0.05)
    # The survey closes the balcony recesses with solid walls. Preserve its outer lip,
    # then cut the two dining-room fronts back to their own glazing lines.
    open_corner = box(0.1, -22.6, 20.25, 0.48).union(box(20.24, -3, 24.0, 9.20))
    room = softened(footprint.difference(open_corner).simplify(0.07), 0.22)
    rim = softened(footprint, 0.25)
    walls(mesh, room, -0.46, 4.55, "street")
    slab(mesh, rim, 4.47, 4.70, underside=True)
    walls(mesh, room, 4.70, 7.59, "upper")
    slab(mesh, rim.buffer(0.12, quad_segs=3).simplify(0.015), 7.52, 7.74, underside=True)
    # Curved ends and rounded inside corners on both tiers of the verandas.
    lip = np.array(
        [
            (0.36, -20.95),
            (0.58, -21.50),
            (1.05, -21.79),
            (1.67, -21.77),
            (2.19, -21.49),
            (2.44, -20.96),
            (2.50, -3.84),
            (2.68, -3.08),
            (3.10, -2.45),
            (3.72, -1.98),
            (4.48, -1.71),
            (5.38, -1.62),
            (20.78, -1.48),
            (21.64, -1.26),
            (22.24, -0.80),
            (22.68, -0.08),
            (22.74, 0.61),
            (22.75, 9.39),
            (22.34, 10.26),
            (21.77, 10.82),
            (20.62, 11.38),
            (10.02, 11.38),
        ]
    )
    for base in [4.70, 7.74]:
        rail(mesh, lip, base)
        for a, b in pairwise(lip):
            mesh.wall(a, b, base, base + 0.14, LIP)
    for x, y in [
        (2.28, -19.35),
        (2.32, -13.75),
        (2.36, -8.1),
        (2.65, -3.2),
        (8.2, -1.22),
        (14.6, -1.22),
        (20.9, -1.04),
        (22.34, 4.35),
        (22.36, 8.85),
    ]:
        mesh.box(x - 0.105, y - 0.105, x + 0.105, y + 0.105, 1.52, 7.52, "soffit")

    upper = shapely.union_all([roofs[k] for k in [35, 49, 50, 58, 77, 95]]).buffer(0.04).buffer(-0.04)
    upper = softened(upper.simplify(0.1), 0.16)
    walls(mesh, upper, 7.74, 10.77, "hall")
    slab(mesh, upper.buffer(0.12, quad_segs=3).simplify(0.015), 10.77, 11.03, FELT, LIP, True)
    # A shallow barrel of standing-seam metal over the long dining room, behind its fascia.
    arch = np.linspace(0.80, 9.03, 13)
    crown = 11.07 + 0.36 * (1 - ((arch - 4.915) / 4.115) ** 2)
    for y0, y1, z0, z1 in zip(arch, arch[1:], crown, crown[1:]):
        mesh.face([(5.78, y0, z0), (20.02, y0, z0), (20.02, y1, z1), (5.78, y1, z1)], "vault")
    for x in np.linspace(5.78, 20.02, 22):
        for y0, y1, z0, z1 in zip(arch, arch[1:], crown, crown[1:]):
            mesh.face(
                [
                    (x - 0.018, y0, z0 + 0.014),
                    (x + 0.018, y0, z0 + 0.014),
                    (x + 0.018, y1, z1 + 0.014),
                    (x - 0.018, y1, z1 + 0.014),
                ],
                "frame",
            )
    return footprint, room


def watchtower(mesh):
    # The river and west walls are square. The stair bows out of the *north* wall
    # towards the entrance. The two office storeys end below the open lookout.
    tower = box(-10.75, -18.68, -3.23, -11.65)
    for base, top in [(11.03, 14.54), (14.54, 18.10)]:
        walls(mesh, tower, base, top, "office")
    # Keep the sheltered lookout open between its parapet and the overhanging lid.
    slab(mesh, tower, 18.10, 18.35, "soffit", CREAM)
    parapet = tower.difference(tower.buffer(-0.19, join_style="mitre"))
    slab(mesh, parapet, 18.35, 19.58, LIP, CREAM)
    for x, y in [(-10.44, -18.37), (-3.54, -18.37), (-10.44, -11.94), (-3.54, -11.94)]:
        mesh.box(x - 0.10, y - 0.10, x + 0.10, y + 0.10, 18.35, 21.0, "frame")
    xc, yc = -6.99, -11.65
    angles = np.linspace(0, math.pi, 19)
    arc = np.column_stack((xc + 2.96 * np.cos(angles), yc + 2.23 * np.sin(angles)))
    penthouse = Polygon([*arc, (xc - 2.96, yc - 0.09), (xc + 2.96, yc - 0.09)])
    roof = tower.union(penthouse).buffer(0.31, join_style="round")
    slab(mesh, roof, 20.99, 21.34, FELT, LIP, True)
    # The real stair and its winding pale stringer are legible through the bowed curtain wall.
    radius = 2.46
    centre = np.array([xc, yc])
    # Fifty risers reach the lookout floor. Its canopy is clear above the landing.
    for i in range(50):
        angle = math.tau * i / 22
        sector = np.array([angle, angle + math.tau / 22])
        steps = np.column_stack([np.cos(sector), np.sin(sector) * 0.78])
        z = 10.90 + i * 0.15
        outer, inner = centre + radius * steps, centre + 0.56 * steps
        pts = [outer[0], outer[1], inner[1], inner[0]]
        mesh.face([at(p, z + 0.15) for p in pts], "stair")
        mesh.wall(inner[0], outer[0], z, z + 0.15, "interior")
        mesh.face(
            [
                at(outer[0], z - 0.43),
                at(outer[1], z - 0.28),
                at(outer[1], z + 0.15),
                at(outer[0], z + 0.15),
            ],
            "stair",
        )
        rod(mesh, at(outer[0], z + 1.00), at(outer[1], z + 1.15), 0.026, "rail", 5)
    mesh.turned(centre, [(10.92, 0.56), (20.93, 0.56)], "interior", 16)
    for a in arc[::2]:
        rod(mesh, at(a, 10.98), at(a, 21.0), 0.046, "steel", 7)
    for z in np.linspace(11.04, 20.90, 7):
        for a, b in pairwise(arc):
            rod(mesh, at(a, z), at(b, z), 0.039, "steel", 6)
    return arc


def garden(mesh):
    # Paired surveyed-plan traces. The inner edge stays clear of the S-shaped hotel.
    # The outer edge turns along the rim of the former quarry towards the Vltava.
    inside = np.array(
        [
            [-22.9, -78.3],
            [-27.8, -69.4],
            [-30.5, -60.9],
            [-30.6, -53.4],
            [-27.5, -45.1],
            [-21.9, -37.4],
            [-15.1, -31.6],
            [-8.9, -27.1],
            [-5.7, -23.2],
            [1.3, -21.8],
            [5.3, -17.0],
            [6.5, -11.0],
            [8.8, -7.3],
            [13.2, -5.7],
            [17.7, -5.5],
            [21.5, -1.1],
        ]
    )
    outside = np.array(
        [
            [-16.5, -80.2],
            [-16.6, -73],
            [-20.2, -62.2],
            [-19.0, -55.4],
            [-14.6, -48.3],
            [-8.7, -43.1],
            [-2.2, -39.4],
            [4.3, -36.0],
            [9.2, -32.1],
            [17.6, -28.3],
            [22.9, -22.3],
            [24.0, -17.0],
            [24.5, -13.0],
            [25.1, -10.0],
            [26.1, -6.8],
            [26.9, -4.5],
        ]
    )
    stations = np.r_[0, np.cumsum(np.linalg.norm(np.diff((inside + outside) / 2, axis=0), axis=1))]
    sample = np.unique(np.r_[np.linspace(0, stations[-1], 95), stations])
    inner, outer = [CubicSpline(stations, p, bc_type="natural")(sample) for p in [inside, outside]]
    floors = []

    def deck(shape, z):
        cap(mesh, shape, z, PAVING)
        floors.append((z, shape))

    # Three broad levels joined by continuous low steps. Leading edges remain visible
    # from below the cliff. Each level carries its own walking height in the GLB.
    spans = [
        (0, 0.33, 2.27),
        (0.33, 0.352, 2.11),
        (0.352, 0.374, 1.95),
        (0.374, 0.396, 1.79),
        (0.396, 0.69, 1.63),
        (0.69, 0.723, 1.47),
        (0.723, 1, 1.31),
    ]

    def edge(t):
        return (1 - t) * inner + t * outer

    for i, (start, end, z) in enumerate(spans):
        path = edge(end)
        ring = Polygon(np.vstack([edge(start), path[::-1]]))
        deck(ring, z)
        if i + 1 < len(spans):
            for a, b in pairwise(path):
                mesh.wall(a, b, spans[i + 1][2], z, LIP)
        else:
            for a, b in pairwise(path):
                points = np.asarray([at(a, -5), at(b, -5), at(b, z - 0.15), at(a, z - 0.15)])
                f = Plane(mesh, points)
                f.textured(f.shape, "revetment")
                mesh.wall(a, b, z - 0.15, z, LIP)
        for t in [0, -1]:
            a, b = edge(start)[t], path[t]
            mesh.wall(*((a, b) if t == 0 else (b, a)), -4, z, "revetment")
    rail(mesh, edge(0.986), 1.31)
    obstacles = [LineString(edge(0.986)).buffer(0.24, cap_style="flat")]
    for end in [0, -1]:
        cross = np.linspace(inner[end], outer[end], 25)
        # Keep the landing into the upper garden open by the restaurant.
        if end == 0:
            rail(mesh, cross[:9], 2.27)
            rail(mesh, cross[10:17], 1.63)
        rail(mesh, cross[19:], 1.31)
    # The forecourt nestles between the two wings. Its curved garden edge meets
    # the topmost terrace while preserving the half-round planting bay.
    apron = Polygon(
        [
            (-9, -27.4),
            (-12, -22),
            (-12, -17),
            (-0.48, -17),
            (-0.48, 0.57),
            (20.22, 0.57),
            (22.5, 0.9),
            (21.5, -1.1),
            *inner[(sample >= stations[7]) & (sample < stations[-1])][::-1],
            (-9, -27.4),
        ]
    ).buffer(0)
    garden_shape = shapely.union_all([shape for _, shape in floors])
    apron = apron.difference(garden_shape)
    for poly in polygons(apron):
        deck(poly, 2.27)
        for a, b in pairwise(orient(poly, 1).exterior.coords):
            mesh.wall(a, b, -0.5, 2.27, "sill")
    for a, b in pairwise(inner[::-1]):
        mesh.wall(a, b, -1.5, 2.27, "sill")

    # Hedges follow the sweep of the seating rows in the 1930s aerial photograph.
    # Gaps give access between the tables and the cross-steps at each level.
    for shift, z in [(0.29, 2.27), (0.66, 1.63)]:
        path = edge(shift)
        for lo, hi in [(7, 18), (22, 34), (40, 53), (59, 70), (75, 88)]:
            run = path[(sample > lo) & (sample < hi)]
            if len(run) < 2:
                continue
            bed = LineString(run).buffer(0.43, quad_segs=3)
            slab(mesh, bed, z, z + 0.18, "sill", "sill")
            obstacles.append(bed)
            crown = bed.buffer(-0.095).simplify(0.012)
            slab(mesh, crown, z + 0.18, z + 0.46, "leaves", "leaves")
    lawn = softened(
        Polygon(
            [
                (5.9, -19.8),
                (5.9, -11.2),
                (6.7, -9.0),
                (8.2, -7.7),
                (10.4, -7.3),
                (12.3, -7.6),
                (14.0, -8.7),
                (12.7, -10.9),
                (8.0, -17.4),
            ]
        ),
        0.76,
    )
    # Small café groups on the open side of the tier, set back from the rail.
    for shift, z, distances in [
        (0.12, 2.27, [12, 25, 48, 69, 83]),
        (0.51, 1.63, [18, 33, 56, 74, 90]),
        (0.86, 1.31, [30, 49, 65]),
    ]:
        path = edge(shift)
        for j, d in enumerate(distances):
            i = np.argmin(abs(sample - d))
            if lawn.distance(shapely.Point(*path[i])) < 1.65:
                continue
            if np.linalg.norm(outer[i] - inner[i]) * (0.15 if shift == 0.86 else 0.12) > 1.05:
                cafe_table(mesh, *path[i], z, canopy=j % 3 == 1 and shift != 0.86)
    slab(mesh, lawn, 2.27, 2.48, "sill", "sill")
    cap(mesh, lawn.buffer(-0.12), 2.50, "grass")
    obstacles.append(lawn)
    return floors, obstacles


def cafe_table(mesh, x, y, z, canopy=False):
    centre = np.array([x, y])
    mesh.turned(
        centre,
        [
            (z, 0.31),
            (z + 0.055, 0.32),
            (z + 0.08, 0.06),
            (z + 0.71, 0.055),
            (z + 0.72, 0.52),
            (z + 0.78, 0.52),
        ],
        "wood",
        12,
    )
    for angle in [0.35, 2.48, 4.50]:
        d = np.array([math.cos(angle), math.sin(angle)])
        sideways = np.array([-d[1], d[0]])
        seat = centre + d * 0.85
        corners = [
            seat + u * 0.22 * sideways + v * 0.19 * d for u, v in [(1, -1), (1, 1), (-1, 1), (-1, -1)]
        ]
        for p in corners:
            rod(mesh, at(p, z + 0.03), at(p, z + 0.45), 0.024, "steel", 5)
        mesh.face([at(p, z + 0.45) for p in corners[::-1]], "wood")
        mesh.face(
            [
                at(corners[1], z + 0.48),
                at(corners[2], z + 0.48),
                at(corners[2] + d * 0.065, z + 0.82),
                at(corners[1] + d * 0.065, z + 0.82),
            ],
            "wood",
        )
    if canopy:
        rod(mesh, at(centre, z + 0.78), at(centre, z + 2.66), 0.039, "wood", 8)
        az = np.arange(11) * math.tau / 10
        rim = centre + np.column_stack([np.cos(az), np.sin(az)]) * 1.50
        for i, (a, b) in enumerate(pairwise(rim)):
            material = "canvas" if i % 2 == 0 else "canvas-edge"
            tip = at(centre, z + 2.75)
            mesh.face([at(a, z + 2.18), at(b, z + 2.18), tip], material)
            mesh.face([tip, at(b, z + 2.17), at(a, z + 2.17)], "canvas-edge")
            mesh.wall(a, b, z + 2.09, z + 2.18, material)


def save(mesh, arc, extras):
    # One opaque draw for the building and garden, one translucent draw for the stairwell.
    opaque_count = len(mesh.indices)
    for a, b in pairwise(arc):
        mesh.wall(a, b, 11.02, 21.0, "stair-glass")
    # Skin and paving meet along surveyed curves. Discard slivers narrower
    # than the quantized position stream before splitting the two index ranges.
    positions = np.rint(np.asarray(mesh.vertices)[:, :3] * 32767 / 85).astype(np.int64)
    triangles = np.asarray(mesh.indices).reshape(-1, 3)
    a, b, c = positions[triangles].transpose(1, 0, 2)
    keep = np.any(np.cross(b - a, c - a), axis=1)
    opaque_count = 3 * int(np.count_nonzero(keep[: opaque_count // 3]))
    used, remapped = np.unique(triangles[keep].ravel(), return_inverse=True)
    mesh.vertices = [mesh.vertices[i] for i in used]
    mesh.indices = remapped.tolist()
    path = ROOT / f"public/city-landmarks/{NAME}.glb"
    mesh.save(
        path,
        TITLE,
        "City model and orthophoto © IPR Praha, CC BY 4.0. Custom architecture and "
        "procedural materials: Streets of Prague.",
        extent=85,
        extras=extras,
    )
    doc, blob = parse_glb(path.read_bytes())
    original = doc["meshes"][0]["primitives"][0]
    indices = doc["accessors"][original["indices"]]
    size = {5123: 2, 5125: 4}[indices["componentType"]]
    doc["accessors"].append(
        {**indices, "count": indices["count"] - opaque_count, "byteOffset": size * opaque_count}
    )
    indices["count"] = opaque_count
    doc["materials"].append(
        {
            "name": "Curved stair glazing",
            "alphaMode": "BLEND",
            "pbrMetallicRoughness": {
                **doc["materials"][0]["pbrMetallicRoughness"],
                "baseColorFactor": [1, 1, 1, 0.53],
            },
        }
    )
    doc["meshes"][0]["primitives"].append({**original, "material": 1, "indices": len(doc["accessors"]) - 1})
    path.write_bytes(pack_glb(doc, blob))


def build(crs):
    mesh = Building(textures())
    footprint, room = restaurant(mesh, survey(crs))
    arc = watchtower(mesh)
    floors, obstacles = garden(mesh)
    garden_area = shapely.union_all([p for _, p in floors])
    for x, y in [(2, -6), (3, -14), (13, -3.3), (8.8, -3.3)]:
        cafe_table(mesh, x, y, 2.27)

    def rings(shape):
        return [
            [np.round(r.coords[:-1], 3).tolist() for r in [p.exterior, *p.interiors]]
            for p in polygons(shape)
        ]

    collision = {
        "pavement": rings(garden_area.union(footprint)),
        "walls": rings(room) + [r for p in obstacles for r in rings(p)],
    }
    extras = {"walkingFloor": collision, "landmarkTreads": [[z, r[0]] for z, p in floors for r in rings(p)]}
    save(mesh, arc, extras)
    geo = Transformer.from_crs(crs, 4326, always_xy=True)
    return dict(
        name=NAME,
        origin=np.round(geo.transform(*CENTRE), 9).tolist(),
        axis=np.round(geo.transform(*(CENTRE + 100 * AXES[:, 0])), 9).tolist(),
        elevation=BASE,
        polygons=rings(footprint.buffer(0.48).union(garden_area).simplify(0.07)),
    )


if __name__ == "__main__":
    print(json.dumps(build(square_crs()), separators=(",", ":")))
