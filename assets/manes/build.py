"""Rebuild Mánes and the Šítkov water tower in the shared Prague survey frame."""

import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from pyproj import Transformer
from scipy.ndimage import gaussian_filter
from shapely.geometry import Point, Polygon
from shapely.geometry.polygon import orient

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for lib in [
    "pipeline",
    "assets/old-town-square",
    "assets/prague-castle",
    "assets/national-theatre",
]:
    sys.path.insert(0, str(ROOT / lib))
import itertools

from craft import Atlas, Building, lathe, rod
from masonry import Plane, polygons
from materials import SCALE

ORIGIN = (-3716.0, 1976.0)
ELEVATION = 185.7

# Outlines at 7, 10 and 13 metres above the gallery datum, in IPR's 2023 survey.
LOWER = [
    (-18.2, 12.2),
    (-9.2, 16.2),
    (23.2, 20.3),
    (22.4, 26.9),
    (31.1, 28.0),
    (32.4, -5.7),
    (27.5, -6.4),
    (28.0, -10.9),
    (4.7, -13.4),
    (4.4, -12.8),
    (-5.7, -17.7),
    (-5.4, -18.5),
    (-20.0, -25.1),
    (-21.6, -21.8),
    (-22.5, -22.3),
    (-34.7, 6.4),
    (-27.8, 9.5),
    (-27.4, 8.8),
    (-18.6, 13.1),
]
HALL = [
    (-18.2, 12.2),
    (-9.2, 16.2),
    (23.2, 20.3),
    (22.4, 26.9),
    (31.1, 28.0),
    (32.4, -5.7),
    (3.2, -9.4),
    (0.5, -10.6),
    (2.1, -13.9),
    (-4.9, -17.3),
]
SOUTH_ROOM = [
    (0.5, -10.6),
    (3.2, -9.4),
    (27.5, -6.4),
    (28.0, -10.9),
    (4.7, -13.4),
    (4.4, -12.8),
    (2.1, -13.9),
]
WEST_ROOM = [(-34.7, 6.4), (-27.8, 9.5), (-15.4, -18.8), (-22.5, -22.3)]
WEST_PAVILION = [(-27.9, 7.6), (-18.1, -15.0), (-23.2, -17.3), (-33.0, 5.4)]

COLORS = {
    "manes-white": (230, 228, 216),
    "manes-edge": (207, 207, 197),
    "manes-reveal": (172, 174, 166),
    "manes-concrete": (145, 144, 133),
    "manes-shadow": (104, 108, 99),
    "manes-mullion": (84, 101, 94),
    "manes-green": (106, 122, 109),
    "manes-rail": (112, 127, 116),
    "manes-roof": (146, 145, 132),
    "manes-frame": (184, 191, 181),
    "manes-trim": (157, 152, 132),
    "manes-stone-edge": (148, 138, 117),
    "manes-copper": (78, 123, 119),
    "manes-rib": (95, 141, 132),
    "manes-dark": (62, 67, 61),
    "manes-parasol": (222, 213, 183),
    "manes-wood": (146, 126, 96),
}


def atlas():
    rng = np.random.default_rng(1930)
    # Rough river sandstone, cut with uneven joints; far fewer and larger units than brick.
    size = 252
    image = Image.new("RGB", (size, size), (173, 163, 145))
    draw = ImageDraw.Draw(image)
    for row in range(9):
        x = -int(rng.integers(10, 52))
        y = row * 28
        while x < size:
            w = int(rng.integers(28, 57))
            v = float(rng.normal(0, 12))
            base = rng.choice(
                [(139, 131, 117), (125, 123, 118), (148, 137, 123), (159, 151, 134)]
            )
            col = tuple(int(c + v) for c in base)
            draw.rectangle((x + 1, y + 1, x + w - 1, y + 26), fill=col)
            draw.line((x + 3, y + 1, x + w - 3, y + 1), fill=tuple(c + 9 for c in col))
            x += w
    n = rng.normal(size=(size, size))
    rough = (
        4 * n
        + gaussian_filter(n, 2, mode="wrap") * 36
        + gaussian_filter(n, 10, mode="wrap") * 98
    )
    masonry = Image.fromarray(
        np.uint8(np.clip(np.array(image) + rough[:, :, None], 0, 255))
    )
    # Four neighbouring original pane samples: a lit reveal, an interior ceiling,
    # dark display space and a partially drawn blind. Frames are modeled separately.
    panes = Image.new("RGB", (192, 96))
    d = ImageDraw.Draw(panes)
    for i, base in enumerate(
        [(146, 168, 166), (126, 151, 148), (151, 170, 165), (116, 144, 141)]
    ):
        x = i * 48
        for y in range(96):
            delta = 8 * math.cos(y * 0.038) - 5 * y / 96
            d.line((x, y, x + 47, y), fill=tuple(int(c + delta) for c in base))
        d.polygon([(x, 4), (x + 47, 0), (x + 47, 5), (x, 13)], fill=(152, 162, 154))
        if i == 2:
            for y in range(8, 28, 4):
                d.line((x + 1, y, x + 47, y - 2), fill=(156, 166, 154))
    glassroof = Image.new("RGB", (64, 80))
    d = ImageDraw.Draw(glassroof)
    for j in range(80):
        q = int(8 * math.sin(j / 29))
        d.line((0, j, 63, j), fill=(147 + q, 169 + q, 174 + q))
    # Individual displays seen through the large street-level windows. Their
    # casements and entrance doors stand forward of these interior panels.
    displays = Image.new("RGB", (384, 120))
    d = ImageDraw.Draw(displays)
    for i in range(4):
        x = i * 96
        for y in range(120):
            c = int(177 - 0.44 * y)
            d.line((x, y, x + 95, y), fill=(c - 10, c + 5, c + 1))
        d.polygon(
            [(x, 0), (x + 95, 0), (x + 95, 13), (x + 14, 31), (x, 25)],
            fill=(142, 151, 146),
        )
        d.polygon(
            [(x + 5, 27), (x + 21, 33), (x + 21, 100), (x + 5, 115)],
            fill=(176, 179, 164),
        )
        d.polygon(
            [(x, 117), (x + 34, 99), (x + 95, 100), (x + 95, 119), (x, 119)],
            fill=(149, 143, 125),
        )
        if i == 0:
            for dx in (23, 45, 67):
                d.rectangle((x + dx, 44, x + dx + 14, 63), fill=(156, 146, 123))
                d.rectangle((x + dx + 1, 45, x + dx + 13, 62), fill=(183, 184, 169))
                d.arc(
                    (x + dx + 2, 49, x + dx + 10, 58),
                    45,
                    258,
                    fill=(122, 132, 126),
                    width=2,
                )
        elif i == 1:
            d.rectangle((x + 38, 32, x + 75, 101), fill=(93, 105, 98))
            d.rectangle((x + 41, 35, x + 72, 98), fill=(138, 154, 149))
            d.line((x + 56, 35, x + 56, 98), fill=(103, 112, 106), width=2)
            d.rectangle((x + 78, 56, x + 86, 65), fill=(197, 192, 168))
        elif i == 2:
            d.rectangle((x + 37, 73, x + 62, 101), fill=(180, 178, 160))
            d.ellipse((x + 39, 48, x + 60, 76), fill=(113, 119, 106))
            d.ellipse((x + 45, 53, x + 58, 66), fill=(153, 165, 155))
        else:
            d.rectangle((x + 14, 77, x + 75, 99), fill=(145, 135, 118))
            d.rectangle((x + 13, 75, x + 78, 79), fill=(182, 176, 154))
            d.line((x + 23, 73, x + 38, 73), fill=(151, 161, 146), width=4)
    SCALE["manes-ashlar"] = (3.95, 2.95)
    return Atlas(
        512,
        {
            "manes-ashlar": masonry,
            "manes-glass": panes,
            "manes-display": displays,
            "manes-roof-glass": glassroof,
        },
        COLORS,
    )


def write_placement():
    manifest = json.loads((ROOT / "public/data/praha_now/landmarks.json").read_text())
    old = next(lm for lm in manifest if lm["name"] == "manes")
    index = json.loads((ROOT / "public/data/praha_now/index.json").read_text())
    w, s, e, n = index["bbox_wgs84"]
    tr = Transformer.from_crs(
        f"+proj=tmerc +lat_0={(s + n) / 2} +lon_0={(w + e) / 2} +ellps=WGS84 +units=m",
        4326,
        always_xy=True,
    )
    site = {
        "name": "manes",
        "origin": tr.transform(*ORIGIN),
        "axis": tr.transform(ORIGIN[0] + 100, ORIGIN[1]),
        "elevation": ELEVATION,
        "polygons": [
            [np.round(np.asarray(r) - ORIGIN, 3).tolist() for r in polygon]
            for polygon in old["polygons"]
        ],
    }
    (HERE / "placement.json").write_text(json.dumps(site, separators=(",", ":")) + "\n")


def horizontal(mesh, shape, z, material, up=True):
    from shapely import constrained_delaunay_triangles, get_parts

    for part in polygons(shape):
        for tri in get_parts(constrained_delaunay_triangles(part)):
            pts = np.array(orient(tri, 1).exterior.coords)[:3]
            mesh.face([(x, y, z) for x, y in pts[:: 1 if up else -1]], material)


def pane(mesh, quad, variant):
    left, right = (variant + 0.03) / 4, (variant + 0.97) / 4
    mesh.face(
        quad, "manes-glass", [(left, 0.98), (right, 0.98), (right, 0.02), (left, 0.02)]
    )


def window(f, x, z, width, height, cols, rows, *, door=False, display=0):
    # The real glazing families are set in steel casements in recessed concrete bays.
    l, r = x - width / 2, x + width / 2
    pts = np.array([(l, z), (r, z), (r, z + height), (l, z + height)])
    aperture = Polygon(pts)
    if not f.shape.covers(aperture):
        return
    f.cuts.append(aperture)
    depth = -1.08 if door else -0.26 if height > 2.7 else -0.19
    f.strip(pts, pts, 0, depth, "manes-reveal")
    if door:
        u = 0.25 * (display % 4)
        f.mesh.face(
            f.lift(pts, depth - 0.04),
            "manes-display",
            [
                (u + 0.003, 0.99),
                (u + 0.247, 0.99),
                (u + 0.247, 0.01),
                (u + 0.003, 0.01),
            ],
        )
    else:
        for i in range(cols):
            a = l + i * width / cols
            b = l + (i + 1) * width / cols
            pane(
                f.mesh,
                f.lift(
                    [(a, z), (b, z), (b, z + height), (a, z + height)], depth - 0.04
                ),
                (i + round(x)) % 4,
            )
    if door:
        depth = -0.17
    for i in range(cols + 1):
        a = l + i * width / cols
        v = f.lift([(a, z), (a, z + height)], depth - 0.01)
        rod(f.mesh, *v, 0.043 if door else 0.036, "manes-mullion", 4)
    for j in range(rows + 1):
        h = z + j * height / rows
        rod(f.mesh, *f.lift([(l, h), (r, h)], depth - 0.005), 0.047, "manes-green", 4)
    if door and display in (0, 1):
        rod(
            f.mesh,
            *f.lift([(x - width / 4, z + 2.35), (x + width / 4, z + 2.35)], depth),
            0.042,
            "manes-green",
            4,
        )
        for xx in (x - 0.20, x + 0.20):
            rod(
                f.mesh,
                *f.lift([(xx, z + 0.92), (xx, z + 1.40)], depth + 0.08),
                0.032,
                "manes-frame",
                5,
            )


def sign(f, cx, z, h):
    outlines = {
        "M": [[(0, 0), (0, 1), (0.48, 0.43), (0.96, 1), (0.96, 0)]],
        "Á": [
            [(0, 0), (0.44, 1), (0.88, 0)],
            [(0.18, 0.40), (0.70, 0.40)],
            [(0.49, 1.10), (0.69, 1.32)],
        ],
        "N": [[(0, 0), (0, 1), (0.85, 0), (0.85, 1)]],
        "E": [[(0.76, 1), (0, 1), (0, 0), (0.76, 0)], [(0, 0.51), (0.61, 0.51)]],
        "S": [
            [
                (0.81, 0.86),
                (0.66, 1),
                (0.21, 1),
                (0.02, 0.85),
                (0.02, 0.65),
                (0.20, 0.53),
                (0.66, 0.46),
                (0.82, 0.33),
                (0.82, 0.15),
                (0.66, 0),
                (0.18, 0),
                (0, 0.14),
            ]
        ],
    }
    start = cx - 3.10 * h
    for i, char in enumerate("MÁNES"):
        for path in outlines[char]:
            pts = f.lift(
                [(start + (1.33 * i + x) * h, z + y * h) for x, y in path], 0.105
            )
            for a, b in itertools.pairwise(pts):
                rod(f.mesh, a, b, h * 0.057, "manes-mullion", 5)


def window_bays(f, count, z, h, ratio, cols, rows, door=False):
    a, _, b, _ = f.shape.bounds
    step = (b - a) / count
    for i in range(count):
        window(
            f,
            a + (i + 0.5) * step,
            z,
            step * ratio,
            h,
            cols,
            rows,
            door=door,
            display=i,
        )


def wall_plane(mesh, a, b, base, top):
    return Plane(mesh, np.array([[*a, base], [*b, base], [*b, top], [*a, top]]))


def ring_edges(points):
    ring = np.array(orient(Polygon(points), 1).exterior.coords[:-1])
    return zip(ring, np.roll(ring, -1, axis=0))


def rail(mesh, a, b, z, glass=False):
    a, b = np.array(a), np.array(b)
    number = max(1, math.ceil(np.linalg.norm(b - a) / 1.65))
    for p in np.linspace(a, b, number + 1):
        rod(mesh, (*p, z), (*p, z + 1.00), 0.031, "manes-rail", 5)
    for h in (0.19, 0.60, 1.0) if not glass else (0.12, 1.0):
        rod(mesh, (*a, z + h), (*b, z + h), 0.033, "manes-rail", 5)


def gallery(mesh):
    lower = Polygon(LOWER)
    main = Polygon(HALL)
    south = Polygon(SOUTH_ROOM)
    west = Polygon(WEST_ROOM)
    pavilion = Polygon(WEST_PAVILION)
    for a, b in ring_edges(LOWER):
        w = np.linalg.norm(b - a)
        f = wall_plane(mesh, a, b, 4.52, 9.52)
        if w > 26 and f.normal[0] > 0.9:
            continue  # The boulevard display windows cross this storey line.
        if w > 5:
            count = max(1, round(w / 6.4))
            window_bays(f, count, 6.25, 1.50, 0.84, 4, 2)
        f.bands.append((4.52, 4.70, "manes-edge"))
        f.finish("manes-white")
    # Concrete deck carved completely open under the five river bays. The front
    # and rear bands frame the flow; the piers continue in the direction of it.
    start, end = np.array([-9.2, 16.2]), np.array([23.2, 20.3])
    tangent = (end - start) / np.linalg.norm(end - start)
    down = np.array([tangent[1], -tangent[0]])

    def p(i, v):
        return start + i * (end - start) / 5 + v * down

    channel = Polygon([p(-0.01, -20), p(5.01, -20), p(5.01, 62), p(-0.01, 62)])
    # The smaller open bay at the island end stands under the restaurant and its terrace.
    island_bay = Polygon([(-31, 12), (-25, 13), (-17, -18), (-23, -21)])
    abutments = lower.difference(channel.union(island_bay))
    for part in polygons(abutments):
        for ring in [part.exterior, *part.interiors]:
            for a, b in zip(ring.coords, ring.coords[1:]):
                face = wall_plane(mesh, np.array(a), np.array(b), -1.6, 4.55)
                # The union may wind the ring clockwise; both banks must face the water.
                mid = (np.array(a) + b) / 2
                if part.contains(Point(*(mid + face.normal[:2] * 0.02))):
                    face = wall_plane(mesh, np.array(b), np.array(a), -1.6, 4.55)
                face.finish("manes-concrete")
    for i in range(6):
        spine = Polygon(
            [p(i - 0.052, -2), p(i + 0.052, -2), p(i + 0.052, 45), p(i - 0.052, 45)]
        ).intersection(lower)
        for part in polygons(spine):
            for a, b in ring_edges(part.exterior.coords):
                f = wall_plane(mesh, a, b, -1.7, 4.53)
                # Pale exposed noses against damp inner channel walls.
                nose = abs(f.normal[:2] @ down) > 0.8
                f.bands.append((-1.7, 0.62, "manes-shadow"))
                f.finish("manes-edge" if nose else "manes-concrete")
        # A shallow taper beneath the slab forms the faceted top of each bay.
        for along in (-1, 1):
            foot = Polygon(
                [p(i, -2), p(i + along * 0.18, -2), p(i + along * 0.18, 45), p(i, 45)]
            ).intersection(lower)
            for part in polygons(foot):
                for a, b in ring_edges(part.exterior.coords):
                    z0 = 3.92 + min(1, abs((a - p(i, 0)) @ tangent) / 1.13) * 0.63
                    z1 = 3.92 + min(1, abs((b - p(i, 0)) @ tangent) / 1.13) * 0.63
                    mesh.face(
                        [(*a, z0), (*b, z1), (*b, 4.56), (*a, 4.56)], "manes-edge"
                    )
                pts = np.array(orient(part, 1).exterior.coords)[:-1]
                mesh.face(
                    [
                        (*v, 3.92 + min(1, abs((v - p(i, 0)) @ tangent) / 1.13) * 0.63)
                        for v in pts[::-1]
                    ],
                    "manes-shadow",
                )
    horizontal(mesh, lower, 4.53, "manes-shadow", False)
    horizontal(mesh, lower.difference(main.union(south).union(west)), 9.5, "manes-roof")
    for a, b in ring_edges(HALL):
        f = wall_plane(mesh, a, b, 9.49, 16.72)
        left, _, right, _ = f.shape.bounds
        cx = (left + right) / 2
        w = right - left
        norm = f.normal
        if w > 26 and norm[0] > 0.9:
            # Boulevard elevation: tall display bays below and continuous casements above.
            f = wall_plane(mesh, a, b, 4.52, 16.72)
            window_bays(f, 4, 7.53, 4.73, 0.89, 4, 2, True)
            window_bays(f, 4, 14.03, 1.74, 0.89, 4, 2)
            sign(f, left + 0.154 * w, 15.95, 0.63)
        elif w > 26 and norm[1] > 0.8:
            for i in range(4):
                window(f, left + w * (0.083 + 0.187 * i), 13.87, 0.17 * w, 2.08, 4, 2)
            for i in range(3):
                window(f, left + w * (0.807 + 0.071 * i), 13.87, 0.041 * w, 2.08, 1, 2)
            window(f, left + w * 0.875, 9.57, w * 0.195, 3.05, 4, 2, door=True)
        elif w > 20 and norm[1] < -0.8:
            window_bays(f, 4, 13.98, 1.76, 0.88, 4, 2)
            window_bays(f, 4, 9.65, 2.42, 0.89, 4, 2)
        elif w > 20:
            window_bays(f, 7, 10.05, 2.6, 0.79, 3, 2)
            window_bays(f, 7, 14.24, 1.41, 0.84, 3, 2)
        elif w > 6.3 and norm[1] > 0.8 and a[1] > 23:
            window(f, cx, 9.60, w * 0.68, 3.65, 3, 2, door=True)
            sign(f, cx, 15.25, 0.95)
        elif w > 6.3:
            window_bays(f, max(1, round(w / 4.2)), 10.05, 3.00, 0.64, 2, 2)
        f.ledge(cx, 16.54, w + 0.05, 0.15, 0.13, "manes-edge")
        f.finish("manes-white")
    horizontal(mesh, main, 16.71, "manes-roof")
    for footprint, low, top in [
        (south, 9.52, 12.62),
        (west, 9.52, 11.12),
        (pavilion, 11.12, 14.29),
    ]:
        for a, b in ring_edges(footprint.exterior.coords):
            f = wall_plane(mesh, a, b, low, top)
            w = np.linalg.norm(b - a)
            if w > 4:
                window_bays(
                    f,
                    max(1, round(w / 6.4)),
                    low + 0.30,
                    (top - low) * 0.72,
                    0.87,
                    3,
                    2,
                )
            if footprint is south and f.normal[1] < -0.8 and w > 16:
                sign(f, sum(f.shape.bounds[::2]) / 2, top - 0.63, 0.45)
            f.finish("manes-white")
        horizontal(mesh, footprint, top, "manes-roof")
    # Railings on the flat deck of the western wings; the hall's larger wall is behind it.
    promenade = lower.difference(main.union(south).union(west))
    for poly in polygons(promenade):
        for a, b in ring_edges(poly.exterior.coords):
            if (
                np.linalg.norm(b - a) > 2
                and lower.boundary.distance(Point(*((a + b) / 2))) < 0.12
            ):
                rail(mesh, a, b, 9.55)
    for a, b in ring_edges(west.exterior.coords):
        rail(mesh, a, b, 11.14)


def skylight(mesh):
    # The ridge and four eaves are measured from the IPR LOD3 roof. Both panes
    # slope into gutters at the top of a low rectangular kerb.
    sw = np.array([1.93, -0.71, 17.44])
    se = np.array([23.96, 2.13, 17.44])
    nw = np.array([0.70, 8.39, 17.44])
    ne = np.array([22.79, 11.24, 17.44])
    rw = np.array([1.31, 3.65, 20.24])
    re = np.array([23.4, 6.50, 20.24])
    for a, b in [(sw, se), (se, ne), (ne, nw), (nw, sw)]:
        mesh.face([[*a[:2], 16.70], [*b[:2], 16.70], b, a], "manes-edge")
    for w, e, rw0, re0 in [(sw, se, rw, re), (ne, nw, re, rw)]:
        for i in range(24):
            u, v = i / 24, (i + 1) / 24
            a = w * (1 - u) + e * u
            b = w * (1 - v) + e * v
            c = rw0 * (1 - v) + re0 * v
            d = rw0 * (1 - u) + re0 * u
            mesh.face(
                [a, b, c, d], "manes-roof-glass", [(0, 1), (1, 1), (1, 0), (0, 0)]
            )
            rod(mesh, a, d, 0.036, "manes-frame", 4)
        for t in (0, 0.45, 0.83, 1):
            rod(
                mesh,
                (1 - t) * w + t * rw0,
                (1 - t) * e + t * re0,
                0.044,
                "manes-frame",
                4,
            )
    for tri in [[sw, rw, nw], [ne, re, se]]:
        mesh.face(tri, "manes-roof-glass", [(0, 1), (0.5, 0), (1, 1)])
        for p, q in zip(tri, [*tri[1:], tri[0]]):
            rod(mesh, p, q, 0.048, "manes-frame", 5)
        for t in (0.25, 0.50, 0.75):
            a, c, b = tri
            bottom = a * (1 - t) + b * t
            top = (
                a * (1 - 2 * t) + c * 2 * t
                if t < 0.5
                else c * (2 - 2 * t) + b * (2 * t - 1)
            )
            rod(mesh, bottom, top, 0.035, "manes-frame", 4)


def terrace_furniture(mesh):
    # Restaurant tables on the open western deck, seen from the island steps.
    area = Polygon(LOWER).difference(
        Polygon(HALL).union(Polygon(WEST_ROOM)).union(Polygon(SOUTH_ROOM))
    )
    z = 9.54
    for i, centre in enumerate(
        [(-17.5, 6), (-16.1, 1.8), (-14.0, -2.3), (-12.2, -6.5), (-10.2, -10.7)]
    ):
        p = np.array(centre)
        if not area.buffer(-1.3).covers(Point(*p)):
            continue
        lathe(
            mesh,
            *p,
            [
                (z, 0.34),
                (z + 0.07, 0.34),
                (z + 0.10, 0.065),
                (z + 0.79, 0.065),
                (z + 0.79, 0.61),
                (z + 0.85, 0.61),
            ],
            "manes-wood",
            16,
        )
        for s in (-1, 1):
            a = p + [s * 0.91, 0]
            mesh.box(
                a[0] - 0.21,
                a[1] - 0.23,
                a[0] + 0.21,
                a[1] + 0.23,
                z + 0.41,
                z + 0.48,
                "manes-wood",
            )
            mesh.box(
                a[0] + s * 0.21 - 0.029,
                a[1] - 0.22,
                a[0] + s * 0.21 + 0.029,
                a[1] + 0.22,
                z + 0.51,
                z + 0.87,
                "manes-wood",
            )
            for dx in (-0.16, 0.16):
                for dy in (-0.17, 0.17):
                    rod(
                        mesh,
                        (*a + [dx, dy], z),
                        (*a + [dx, dy], z + 0.44),
                        0.023,
                        "manes-rail",
                        5,
                    )
        if i % 2 == 0:
            rod(mesh, (*p, z + 0.80), (*p, z + 2.86), 0.035, "manes-rail", 6)
            lathe(
                mesh,
                *p,
                [(z + 2.43, 1.33), (z + 2.50, 1.32), (z + 2.91, 0.075)],
                "manes-parasol",
                8,
            )
    # Access to lower island-side roof along the open terrace.
    foot = np.array([-23.0, 0.0])
    side = np.array([0.915, 0.40])
    along = np.array([0.40, -0.915])
    for j in range(10):
        a, b = foot + along * j * 0.27, foot + along * (j + 1) * 0.27
        h = 9.54 + (j + 1) * 0.158
        ends = [a - side * 0.78, a + side * 0.78, b + side * 0.78, b - side * 0.78]
        mesh.face([(*q, h) for q in ends[::-1]], "manes-concrete")
        mesh.face(
            [
                (*ends[0], h - 0.158),
                (*ends[1], h - 0.158),
                (*ends[1], h),
                (*ends[0], h),
            ],
            "manes-edge",
        )
    for s in (-1, 1):
        a = foot + s * 0.79 * side
        b = a + along * 2.7
        rod(mesh, (*a, 10.48), (*b, 12.02), 0.034, "manes-rail", 5)


def water_tower(mesh):
    # The square shaft and smaller roof station lean a little towards the SE.
    # Its measured battered base is broader than the ten-metre shaft.
    tilt = np.array([0.22, -0.37])
    theta = math.radians(24.2)
    axes = np.array(
        [[math.cos(theta), math.sin(theta)], [-math.sin(theta), math.cos(theta)]]
    )
    base = np.array([1.95, -20.47])
    corners = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]])

    def sq(half, z):
        return np.column_stack(
            (
                base + tilt * np.clip((z - 2.0) / 34.3, 0, 1) + half * corners @ axes,
                np.full(4, z),
            )
        )

    for lo, hi in [
        (sq(5.61, -1.7), sq(5.61, 1.34)),
        (sq(5.68, 1.34), sq(5.70, 1.72)),
        (sq(5.70, 1.72), sq(5.07, 3.20)),
    ]:
        for i in range(4):
            k = (i + 1) % 4
            mesh.face([lo[i], lo[k], hi[k], hi[i]], "manes-concrete")
    low, top = sq(5.07, 3.20), sq(5.00, 36.55)
    for i in range(4):
        k = (i + 1) % 4
        f = Plane(mesh, np.array([low[i], low[k], top[k], top[i]]))
        a, _b, c, _d = f.shape.bounds
        for j, z in enumerate(
            [4.75, 8.43, 12.03, 15.58, 19.18, 22.73, 26.30, 29.88, 33.48]
        ):
            # Small square ventilating windows ringed with much lighter sandstone.
            # Set the glass far behind the pale edge so the opening reads at street level.
            fraction = 0.50 if i in (0, 2) else 0.46
            if i == 1 and j in (0, 4):
                fraction = 0.62
            x = a + (c - a) * fraction
            w, h = (1.03, 1.26) if j == 8 else (0.82, 1.05)
            outer = np.array(
                [(x - w / 2, z), (x + w / 2, z), (x + w / 2, z + h), (x - w / 2, z + h)]
            )
            inner = (outer - [x, z + h / 2]) * [0.69, 0.75] + [x, z + h / 2]
            f.cuts.append(Polygon(outer))
            f.strip(outer, inner, 0.08, 0.11, "manes-trim")
            f.strip(inner, inner, 0.11, -0.40, "manes-stone-edge")
            f.fill(Polygon(inner), "manes-dark", -0.40)
            for dx in (-0.115, 0.115):
                rod(
                    mesh,
                    *f.lift([(x + dx, z + 0.15), (x + dx, z + h - 0.14)], -0.25),
                    0.018,
                    "manes-mullion",
                    5,
                )
        for z in (8.23, 15.42, 22.56, 29.72):
            f.ledge((a + c) / 2, z, c - a + 0.09, 0.15, 0.13, "manes-stone-edge")
        f.finish("manes-ashlar")
    centre = base + tilt
    courses = [
        (5.02, 36.12),
        (5.25, 36.29),
        (5.65, 36.45),
        (5.72, 36.66),
        (5.49, 36.82),
    ]
    for (r, z), (s, h) in itertools.pairwise(courses):
        lo, hi = sq(r, z), sq(s, h)
        for i in range(4):
            k = (i + 1) % 4
            mesh.face([lo[i], lo[k], hi[k], hi[i]], "manes-dark")
    # Copper helm: square eaves turn into a shallow octagonal skirt, then
    # an onion which pulls in sharply below the tall stem and weather vane.
    n = 48
    ang = np.arange(n) * math.tau / n + theta

    def shell(z, r, power):
        c, s = np.cos(ang - theta), np.sin(ang - theta)
        xy = (
            np.column_stack(
                (np.sign(c) * abs(c) ** power, np.sign(s) * abs(s) ** power)
            )
            @ axes
        )
        return np.column_stack((centre + r * xy, np.full(n, z)))

    profile = [
        (36.78, 5.63, 0.19),
        (37.36, 4.92, 0.36),
        (38.04, 3.66, 0.68),
        (38.56, 3.69, 0.76),
        (39.65, 4.30, 0.80),
        (40.94, 4.74, 0.81),
        (42.00, 4.83, 0.80),
        (43.24, 4.56, 0.80),
        (44.06, 3.63, 0.82),
        (44.89, 2.51, 0.85),
        (45.55, 1.41, 0.88),
        (46.18, 0.79, 0.91),
        (47.05, 0.43, 1),
        (48.15, 0.22, 1),
        (49.74, 0.085, 1),
    ]
    samples = [shell(z, r, pow_) for z, r, pow_ in profile]
    for j, (lo, hi) in enumerate(itertools.pairwise(samples)):
        for i in range(n):
            k = (i + 1) % n
            col = "manes-copper" if (i % 6 != 1 or j < 3) else "manes-rib"
            mesh.face([lo[i], lo[k], hi[k], hi[i]], col)
            if i % 2 == 0:
                rod(mesh, lo[i], hi[i], 0.026 if j < 9 else 0.016, "manes-rib", 4)
        if j in (3, 5, 7, 9):
            for i in range(n):
                rod(mesh, lo[i], lo[(i + 1) % n], 0.023, "manes-rib", 4)
    lathe(
        mesh,
        *centre,
        [
            (49.60, 0.073),
            (50.02, 0.16),
            (50.25, 0.25),
            (50.48, 0.19),
            (50.66, 0.070),
            (52.95, 0.046),
            (53.72, 0.025),
        ],
        "manes-dark",
        10,
    )
    p = centre + [0.01, 0]
    flag = np.array(
        [
            [*p, 53.01],
            [p[0] + 0.83, p[1] + 0.12, 53.12],
            [p[0] + 0.73, p[1] + 0.11, 53.43],
            [p[0], p[1], 53.35],
        ]
    )
    mesh.face(flag, "manes-mullion")
    mesh.face(flag[::-1], "manes-mullion")


def build():
    mesh = Building(atlas())
    gallery(mesh)
    skylight(mesh)
    terrace_furniture(mesh)
    water_tower(mesh)
    mesh.save(
        ROOT / "public/manes.glb",
        "Manes_gallery_and_Sitkov_water_tower",
        "Survey © IPR Praha, CC BY 4.0. Original modeled details and materials: Streets of Prague.",
        extent=72,
    )
    write_placement()


if __name__ == "__main__":
    build()
