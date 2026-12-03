"""Emauzy abbey church, from the west portal (+X towards the choir, +Y north).

Rebuild only this site with `uv run --project pipeline python assets/city-landmarks/emauzy_church.py`.
Dimensions below are sections of the unnamed church solids on IPR Praha sheet BD3_Prah_7-2.
The cloister is the separate survey landmark "emauzy".
"""

import json
import math
import sys
from itertools import pairwise
from pathlib import Path

import numpy as np
from pyproj import Transformer
from scipy.interpolate import PchipInterpolator
from shapely import union_all
from shapely.geometry import Point, Polygon, box
from shapely.geometry.polygon import orient

ROOT = Path(__file__).resolve().parents[2]
for folder in ("old-town-square", "prague-castle", "national-theatre"):
    sys.path.insert(0, str(ROOT / "assets" / folder))
from craft import Building, at, edges, finial, lathe, rod, square_crs, unit
from masonry import Plane, arch, polygons
from statuary import figure
from emauzy_materials import textures

CENTRE = np.array([-3467.6, 1409.8])
ANGLE = math.radians(6.5)
BASE = 206.4
DECK = 18.44

# Counterclockwise eaves of the western block, two aisles and raised polygonal choir.
EAVES = np.array(
    [
        [-0.15, -13.23, DECK],
        [7.86, -13.28, 18.45],
        [47.98, -13.22, 18.68],
        [50.36, -10.85, 18.48],
        [50.16, -6.73, 20.84],
        [52.32, -6.69, 22.93],
        [55.79, -3.18, 22.93],
        [55.98, 2.43, 22.93],
        [52.42, 6.00, 23.53],
        [49.82, 6.05, 21.32],
        [50.14, 9.94, 18.48],
        [47.78, 12.20, 19.09],
        [7.86, 12.78, DECK],
        [0.10, 12.89, DECK],
    ]
)
NORTH_PIERS = [1.12, 7.72, 13.66, 20.35, 26.53, 32.67, 38.83, 45.0]


def lancet(f, cx, sill, width, head, lights=2):
    frame = 0.14
    if not f.opening(
        cx,
        sill,
        width,
        head - sill,
        style="pointed",
        depth=0.46,
        trim="carving",
        frame=frame,
        infill="glazing",
    ):
        return
    f.ledge(cx, sill - 0.13, width + 0.22, 0.15, 0.20, "sandstone")
    # Carve the lights and foils from one slab. The branches of the tracery
    # actually join the mullions and the arch, including on an oblique view.
    clear = width - 2 * frame
    base, top = sill + frame, head - frame
    field = Polygon(arch(cx, base, clear, top - base, "pointed"))
    span = clear / lights
    head_of_light = top - clear * ({2: 0.51, 3: 0.68, 4: 0.74}[lights])
    apertures = []
    for i in range(lights):
        x = cx + span * (i + 0.5 - lights / 2)
        apertures.append(arch(x, base + 0.035, span - 0.09, head_of_light - base, "pointed"))
    # The larger central quatrefoil sits above two smaller eyes on the west front.
    foils = [(0, 0.32, 0.17)] if lights == 2 else [(0, 0.34, 0.17), (-0.23, 0.60, 0.135), (0.23, 0.60, 0.135)]
    for offset, drop, radius in foils:
        r = clear * radius
        x, y = cx + offset * clear, top - drop * clear
        foil = union_all(
            [
                Point(x + dx * r / 2, y + dy * r / 2).buffer(r * 0.54, quad_segs=5)
                for dx, dy in [(1, 0), (0, 1), (-1, 0), (0, -1)]
            ]
        )
        apertures.append(np.array(orient(foil, 1).exterior.coords[:-1]))
    slab = field.difference(union_all([Polygon(r) for r in apertures]))
    # Open the small spaces between the lobes without thinning the mullions.
    for gap in polygons(slab.buffer(-0.09, quad_segs=2).simplify(0.022)):
        if gap.area > 0.014:
            apertures.append(np.array(orient(gap, 1).exterior.coords[:-1]))
            slab = slab.difference(gap)
    f.fill(slab, "carving", -0.07)
    for outline in apertures:
        f.strip(outline, outline, -0.07, -0.24, "sandstone")
    for h in np.arange(sill + 1.25, head_of_light - 0.45 * span, 1.25):
        f.relief(arch(cx, h, width - 0.30, 0.048, "square"), -0.21, "lead", -0.30)


def buttress(mesh, xy, normal, width, depth, top):
    n = unit(np.array(normal, dtype=float))
    across = np.array([-n[1], n[0]])
    xy = np.array(xy) - 0.09 * n

    def rim(d, w):
        return np.array(
            [
                xy - w * across / 2,
                xy + d * n - w * across / 2,
                xy + d * n + w * across / 2,
                xy + w * across / 2,
            ]
        )

    stages = [
        (-0.65, 1, 1),
        (2.12, 1, 1),
        (2.27, 0.92, 0.94),
        (8.06, 0.92, 0.94),
        (8.16, 0.97, 0.99),
        (8.25, 0.97, 0.99),
        (8.54, 0.72, 0.89),
        (top - 2.0, 0.72, 0.89),
        (top - 1.6, 0.53, 0.82),
        (top - 0.65, 0.53, 0.82),
        (top, 0.05, 0.82),
    ]
    for (z, d, w), (h, e, v) in pairwise(stages):
        lower, upper = rim(d * depth, w * width), rim(e * depth, v * width)
        for i in range(3):
            pts = [at(lower[i], z), at(lower[i + 1], z), at(upper[i + 1], h), at(upper[i], h)]
            material = "emauzy-foot" if h <= 2.12 else "emauzy-ashlar"
            Plane(mesh, np.array(pts)).finish(material if d == e else "coping")
    mesh.face([at(p, top) for p in upper], "coping")
    return Polygon(rim(depth, width))


def west_front(f):
    def along(y):
        return (y - f.origin[1]) / f.right[1]

    centre = along(-0.12)
    for y, w, lights in [(9.12, 2.62, 3), (-0.12, 4.12, 4), (-9.05, 2.62, 3)]:
        lancet(f, along(y), 8.53, w, 16.25, lights)
    # Nested archivolts around a square oak door and the painted tympanum.
    outer = arch(centre, 0.22, 3.75, 5.79, "pointed")
    f.cuts.append(Polygon(outer))
    inner = outer
    for w, z, h, depth, prev, mat in [
        (3.44, 0.25, 5.52, 0.22, 0, "carving"),
        (3.14, 0.27, 5.30, 0.08, 0.22, "sandstone"),
        (2.94, 0.28, 5.11, 0.20, 0.08, "carving"),
        (2.67, 0.30, 4.86, -0.32, 0.20, "sandstone"),
    ]:
        shape = arch(centre, z, w, h, "pointed")
        f.strip(inner, shape, prev, depth, mat)
        inner = shape
    tympanum = Polygon(inner).intersection(box(centre - 1.34, 3.64, centre + 1.34, 5.17))
    f.fill(tympanum, "tympanum", -0.32, (centre - 1.34, 3.64, 2.68, 1.52))
    f.fill(
        Polygon(arch(centre, 0.29, 2.64, 3.39, "square")), "door", -0.28, (centre - 1.32, 0.29, 2.64, 3.39)
    )
    f.ledge(centre, 3.63, 2.72, 0.23, -0.13, "carving")
    for side in (-1, 1):
        a, b = [centre + side * 2.15, 4.46], [centre, 6.52]
        rod(f.mesh, f.lift(a, 0.30), f.lift(b, 0.30), 0.13, "carving", 6)
        x = along(-0.12 + side * 3.65)
        f.ledge(x, 13.12, 0.67, 0.20, 0.50, "sandstone")
        f.ledge(x, 13.32, 0.81, 0.18, 0.54, "carving")
        pedestal = f.lift([x, 13.04], 0.30)
        lathe(
            f.mesh,
            *pedestal[:2],
            [(12.65, 0.10), (12.78, 0.17), (12.87, 0.25), (13.05, 0.27), (13.13, 0.35)],
            "sandstone",
            8,
        )
        base = f.lift([x, 13.50], 0.34)

        class WestFacing:
            def face(self, points, material, normals=None):
                rotate = np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1]])
                f.mesh.face(
                    base + np.array(points) @ rotate,
                    material,
                    normals=None if normals is None else np.array(normals) @ rotate,
                )

        figure(WestFacing(), np.zeros(3), 1.13, int(side > 0), "statue")
    # Three shallow stone treads above the existing terrace paving.
    for i in range(3):
        far = 0.1 + (3 - i) * 0.33
        near = -0.30 if i == 2 else far - 0.33
        z = 0.76 + 0.15 * i
        pts = [
            f.lift([centre - 1.70, z], far),
            f.lift([centre + 1.70, z], far),
            f.lift([centre + 1.70, z], near),
            f.lift([centre - 1.70, z], near),
        ]
        f.mesh.face(pts, "carving")
        for a, b in edges(np.array(pts)):
            f.mesh.wall(a[:2], b[:2], 0.22, z, "sandstone")
    base = f.lift([centre, 6.43], 0.30)
    rod(f.mesh, base, base + [0, 0, 0.55], 0.038, "coping")
    rod(f.mesh, base + [0, -0.16, 0.38], base + [0, 0.16, 0.38], 0.038, "coping")


def masonry(mesh):
    plans = [Polygon(EAVES[:, :2])]
    for i, (a, b) in enumerate(edges(EAVES)):
        f = Plane(mesh, np.array([at(a[:2], -0.60), at(b[:2], -0.60), b, a]))
        lo, _, hi, top = f.shape.bounds
        cx = (lo + hi) / 2
        n = f.normal[:2]

        def pier(x, w, d, h):
            plans.append(buttress(mesh, f.lift([x, 0])[:2], n, w, d, h))

        if i == 13:
            west_front(f)
            for y in [-12.03, -5.42, 5.79, 12.07]:
                pier((y - f.origin[1]) / f.right[1], 1.32, 1.78, 17.58)
            f.ledge(cx, 8.35, hi - lo, 0.15, 0.16, "sandstone")
        elif i in (0, 1, 11, 12):
            # The survey splits each long flank at the east edge of the roof terrace.
            for x in NORTH_PIERS:
                u = (x - f.origin[0]) / f.right[0]
                if lo <= u < hi:
                    pier(u, 1.34 if i in (0, 1) else 1.66, 1.50 if i in (0, 1) else 1.86, 17.58)
            for p, q in pairwise(NORTH_PIERS):
                u = ((p + q) / 2 - f.origin[0]) / f.right[0]
                if lo < u < hi:
                    lancet(f, u, 5.15, 2.9, 16.64, 2)
        elif i in (5, 6, 7):
            lancet(f, cx, 3.75, min(3.62, (hi - lo) * 0.68), 17.15, 3)
            for u in (-0.60, 0.60):
                f.opening(cx + u, 19.0, 0.73, 2.05, style="round", infill="recess", depth=0.37, frame=0.075)
        elif i in (2, 3, 9, 10):
            lancet(f, cx, 4.4, min((hi - lo) * 0.65, 2.5), 16.6)
        f.bands.append((-1, 2.12, "emauzy-foot"))
        f.finish("emauzy-lime")
        rod(mesh, a, b, 0.15, "coping", 6)
    for i in [2, 3, 5, 6, 7, 8, 10, 11]:
        p, q, r = EAVES[[i - 1, i, (i + 1) % len(EAVES)], :2]
        v = unit(q - p) + unit(r - q)
        plans.append(buttress(mesh, q, [v[1], -v[0]], 1.03, 1.34, 21.70 if i in (5, 6, 7, 8) else 17.75))
    return union_all(plans)


def pitched_roof(mesh):
    # Breaks between the aisle and hall roofs, hip over the high middle apse,
    # and the raised saddle where the postwar construction meets the old ridge.
    sn = np.array([7.57, 6.53, 22.93])
    en = np.array([47.40, 6.07, 23.45])
    ss = np.array([8.06, -6.39, 22.93])
    es = np.array([46.92, -6.70, 22.88])
    west, east = [12.4, -0.16, 28.89], [50.99, -0.24, 29.06]
    joint = [3.35, -0.11, 33.63]
    upper_s, upper_n = [50.16, -6.73, 22.88], [49.82, 6.05, 23.48]

    def panel(points):
        pts = np.array(points)
        if np.cross(pts[1] - pts[0], pts[2] - pts[0])[2] < 0:
            pts = pts[::-1]
        Plane(mesh, pts).finish("emauzy-tile")

    for pts in [
        [EAVES[1], EAVES[2], es, ss],
        [es, EAVES[2], EAVES[3], EAVES[4]],
        [sn, en, EAVES[11], EAVES[12]],
        [en, EAVES[9], EAVES[10], EAVES[11]],
        [ss, EAVES[5], east, west],
        [west, east, EAVES[8], sn],
        [EAVES[5], EAVES[6], east],
        [EAVES[6], EAVES[7], east],
        [EAVES[7], EAVES[8], east],
        [joint, ss, west],
        [joint, west, sn],
    ]:
        panel(pts)
    for points in [
        [EAVES[4], upper_s, es],
        [EAVES[4], EAVES[5], upper_s],
        [en, upper_n, EAVES[9]],
        [EAVES[8], EAVES[9], upper_n],
        [EAVES[12], at(sn[:2], DECK), sn],
        [at(ss[:2], DECK), EAVES[1], ss],
    ]:
        Plane(mesh, np.array(points)).finish("emauzy-lime")
    for p, q in [(west, east), (east, EAVES[6]), (east, EAVES[7]), (joint, west)]:
        rod(mesh, p, q, 0.13, "terracotta", 8)

    # Two rows of small gabled dormers. Their cheeks extend down into the tiles.
    for sign in (-1, 1):
        for row, positions in [(0, [16.8, 29.4, 41.8]), (1, [16.8, 25.1, 33.4, 41.7])]:
            for x in positions:
                width, y, z = (1.7, 10.37, 20.12) if row == 0 else (2.43, 3.82, 25.34)
                a, b = [x - width / 2, sign * y, z - 0.18], [x + width / 2, sign * y, z - 0.18]
                a1, b1 = [a[0], a[1], z + 0.69], [b[0], b[1], z + 0.69]
                crest = [x, sign * y, z + 1.69]
                f = Plane(mesh, np.array([a, b, b1, crest, a1])[::-sign])
                lo, _, hi, _ = f.shape.bounds
                f.opening(
                    (lo + hi) / 2,
                    z + 0.05,
                    width * 0.52,
                    0.96,
                    style="pointed",
                    infill="recess",
                    frame=0.07,
                    depth=0.15,
                )
                f.finish("lead")
                rear = [x, sign * (y - 2.7), crest[2]]
                for p in (a1, b1):
                    q = [p[0], rear[1], p[2]]
                    panel([p, crest, rear, q])
                    mesh.face(
                        np.array([p, q, [q[0], q[1], z - 0.3], [p[0], p[1], z - 0.3]])[
                            :: (1 if (p[0] < x) == (sign == 1) else -1)
                        ],
                        "lead",
                    )

    # Open octagonal sanctus bell turret just before the choir hip.
    x, y = 44.6, -0.18
    lathe(mesh, x, y, [(27.3, 0.83), (29.3, 0.83), (29.56, 0.71), (30.18, 0.67)], "lead", 8)
    for a in np.arange(8) * math.tau / 8:
        px, py = x + 0.53 * math.cos(a), y + 0.53 * math.sin(a)
        lathe(mesh, px, py, [(30.12, 0.078), (32.53, 0.078)], "lead", 6)
    lathe(mesh, x, y, [(31.16, 0.24), (31.46, 0.15)], "recess", 8)
    lathe(mesh, x, y, [(32.45, 0.74), (32.66, 0.77), (33.0, 0.54), (35.30, 0.045)], "lead", 8)
    finial(mesh, x, y, 35.25, 0.80, cross=True)


def concrete_wing(mesh, sign):
    # Each wing starts at one west corner, crosses the centre of the facade
    # and ends on the opposite aisle. Its inner edge arches over the roof deck.
    # (distance along the wing, leading edge XYZ, soffit edge XYZ). The narrow
    # summit is offset in BOTH plan directions, as in the two IPR sections.
    rows = np.array(
        [
            [0.00, 0.02, -13.0, 18.59, 0.02, -13.0, 18.45],
            [0.16, 0.60, -8.0, 21.64, 0.44, -8.0, 18.45],
            [0.23, 1.06, -6.1, 23.64, 0.88, -6.1, 18.46],
            [0.37, 1.64, -3.4, 27.42, 1.54, -3.4, 22.96],
            [0.50, 2.48, -0.48, 33.55, 2.51, -0.48, 25.38],
            [0.59, 3.48, 0.78, 37.41, 3.60, 0.78, 25.89],
            [0.67, 4.60, 1.82, 41.49, 4.83, 1.82, 26.13],
            [0.74, 5.48, 2.48, 46.86, 5.60, 2.48, 25.97],
            [0.75, 5.74, 2.65, 46.86, 5.74, 2.65, 25.90],
            [0.79, 6.19, 3.46, 40.1, 6.07, 3.46, 25.55],
            [0.85, 7.11, 4.98, 29.8, 6.94, 4.98, 23.86],
            [0.91, 7.89, 6.55, 23.41, 7.88, 6.55, 20.44],
            [1.00, 7.93, 12.62, 18.64, 7.94, 12.62, 18.45],
        ]
    )
    if sign < 0:
        # The south tip is closer to the river. Both terminate at the same level.
        rows[:, [1, 4]] -= np.interp(rows[:, 0], [0, 0.50, 0.745, 1], [0, 0, 1.35, 0])[:, None]
        rows[:, [2, 5]] *= -1
    curve = PchipInterpolator(rows[:, 0], rows[:, 1:], axis=0)
    us = np.unique(np.r_[np.linspace(0, 1, 65), rows[:, 0]])
    vs = np.linspace(0, 1, 9)
    samples = curve(us)
    top, bottom = samples[:, :3], samples[:, 3:]
    pts = bottom[:, None, :] + (top - bottom)[:, None, :] * vs[None, :, None]
    # Slight double curvature between the two edge sections. At the terrace the
    # two shells carry through to their feet, leaving the central arch open.
    pts[:, :, 0] += 0.42 * np.sin(np.pi * us[:, None]) * np.sin(np.pi * vs[None, :])
    normals = np.cross(np.gradient(pts, us, axis=0), np.gradient(pts, vs, axis=1))
    normals /= np.linalg.norm(normals, axis=2, keepdims=True)
    normals *= -sign  # west face
    front, back = pts + 0.20 * normals, pts - 0.20 * normals

    def uv(ij):
        i, j = ij
        return [us[i], 1 - (pts[i, j, 2] - DECK) / 29]

    for i in range(len(us) - 1):
        for j in range(len(vs) - 1):
            ids = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)][::-sign]
            for surface, side in [(front, 1), (back, -1)]:
                corners = ids[::side]
                mesh.face(
                    [surface[k] for k in corners],
                    "shuttering",
                    [uv(k) for k in corners],
                    [normals[k] * side for k in corners],
                )
        for j, winding in [(0, sign), (-1, -sign)]:
            mesh.face(
                np.array([front[i, j], front[i + 1, j], back[i + 1, j], back[i, j]])[::winding], "carving"
            )
    for i, winding in [(0, -sign), (-1, sign)]:
        mesh.face(np.array([front[i, 0], front[i, -1], back[i, -1], back[i, 0]])[::winding], "carving")
    # Four metres of gilded point on the small rectangular head of each shell.
    a, b = [np.where(us == u)[0][0] for u in (0.74, 0.75)]
    ring = np.array([front[a, -1], front[b, -1], back[b, -1], back[a, -1]])
    if np.cross(ring[1] - ring[0], ring[2] - ring[0])[2] < 0:
        ring = ring[::-1]
    tip = ring.mean(0) + [0.18, 0.19 * sign, 4.0]
    for p, q in edges(ring):
        mesh.face([p, q, tip], "gold")


def west_roof(mesh):
    mesh.box(-0.15, -13.23, 8.00, 12.90, DECK - 0.14, DECK, "terrace")
    # Glazing behind the opening, folded towards the junction of the two shells.
    for sign in (-1, 1):
        end = [8.05, sign * 6.43, 22.96]
        centre = [3.35, -0.11, 33.63]
        foot = at(end[:2], DECK)
        mid = at(centre[:2], DECK)
        face = np.array([mid, foot, end, centre])[::-sign]
        mesh.face(face, "glazing")
        for t in np.linspace(0, 1, 6):
            top = np.array(centre) * (1 - t) + np.array(end) * t
            rod(mesh, at(top[:2], DECK), top, 0.065, "lead", 6)
        rod(mesh, at(mid[:2], 21.05), at(foot[:2], 21.05), 0.07, "lead", 6)
        concrete_wing(mesh, sign)


def build(crs):
    mesh = Building(textures())
    mask = masonry(mesh).buffer(0.52, join_style="mitre").simplify(0.06)
    pitched_roof(mesh)
    west_roof(mesh)
    mesh.save(
        ROOT / "public/city-landmarks/emauzy-church.glb",
        "Emauzy abbey church",
        "Survey © IPR Praha, CC BY 4.0. Buttress positions © OpenStreetMap contributors. "
        "Custom geometry and procedural materials by Streets of Prague.",
        extent=64,
    )
    geo = Transformer.from_crs(crs, 4326, always_xy=True)
    return dict(
        name="emauzy-church",
        origin=np.round(geo.transform(*CENTRE), 9).tolist(),
        axis=np.round(
            geo.transform(*(CENTRE + 100 * np.array([math.cos(ANGLE), math.sin(ANGLE)]))), 9
        ).tolist(),
        elevation=BASE,
        polygons=[[np.round(mask.exterior.coords[:-1], 2).tolist()]],
    )


if __name__ == "__main__":
    print(json.dumps(build(square_crs()), separators=(",", ":")))
