"""Jinonický zámek, in metres east/north of the lower courtyard.

Rebuild just this landmark with pipeline/.venv/bin/python assets/city-landmarks/jinonice.py.
The command prints the placement entry for the city-landmarks manifest.
"""

import math

if __name__ == "__main__":
    import json
    from build import build
    from craft import square_crs

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely.geometry import Polygon, Point, box

from craft import Atlas, edges, lathe, rod, unit
from ipr_buildings import triangulate
from masonry import Plane, plane_at
from materials import SCALE

SITE = (
    "jinonicky-zamek",
    "Jinonický zámek",
    "9-3",
    [131385, 131720, 132123, 132404, 132961, 133065, 133079],
    (-7828, -701),
    0,
    311.0,
)
COPYRIGHT = "CityGML and orthophoto reference © IPR Praha, CC BY 4.0. Custom architecture and procedural materials: Streets of Prague."
# Centre line of each vaulted drive. Signed sides are resolved from the actual
# planes so the cut, the barrel and the collision opening meet at both mouths.
PORTALS = {
    (132404, 15): ("street", (39, -25.3)),
    (132404, 12): ("street", (28, -24.2)),
    (131385, 4): ("upper", (8.4, 21.7)),
    (131385, 6): ("upper", (9.4, 31.7)),
}
# Only outward faces. CityGML also encloses each wing with full-height party walls.
EXPOSED = {
    131385: {4, 6, 7, 8, 9, 14, 17, 20},
    131720: {5, 8, 16, 17, 18, 19},
    132123: {2, 3, 5},
    132404: {5, 7, 8, 12, 15, 16, 17, 26, 27, 31, 34},
}


def textures():
    y, x = np.indices((192, 192))
    rng = np.random.default_rng(132404)
    course = y // 12
    column = (x + (course % 2) * 8) // 16 % 12
    across = (x + (course % 2) * 8) % 16
    shade = (
        rng.uniform(-8, 8, (16, 12))[course, column]
        + rng.normal(0, 2.4, x.shape)
        - 16 * (y % 12 == 11)
        + 6 * (y % 12 == 0)
        - 13 * (across == 0)
    )
    clay = Image.fromarray(np.uint8(np.clip((173, 102, 74) + shade[:, :, None], 0, 255)))
    SCALE["jinonice-clay"] = (2.76, 2.88)
    images = {"jinonice-clay": clay}
    for key, timber, cross in [
        ("sash", (66, 51, 43), True),
        ("small-sash", (173, 165, 149), True),
        ("dormer", (51, 54, 53), False),
    ]:
        w, h = 88, 112
        yy, xx = np.indices((h, w))
        l = 28 * (1 - yy / h) + 8 * np.sin(0.067 * xx + 0.055 * yy) - 10 * (xx < 8)
        im = Image.fromarray(np.uint8(np.clip((61, 76, 83) + l[:, :, None], 0, 255)))
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, w - 1, h - 1), outline=timber, width=5)
        if cross:
            d.line((44, 0, 44, h), fill=timber, width=4)
            for py in (37, 78):
                d.line((0, py, w, py), fill=timber, width=4 if py == 37 else 2)
        images[key] = im
    im = Image.new("RGB", (148, 148), (81, 64, 51))
    d = ImageDraw.Draw(im)
    d.ellipse((4, 4, 144, 144), fill=(37, 40, 40), outline=(171, 146, 109), width=3)
    font = ImageFont.load_default(size=13)
    for i, roman in enumerate(("XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI")):
        a = i * math.tau / 12
        d.text((74 + 53 * math.sin(a), 74 - 53 * math.cos(a)), roman, font=font, fill=(238, 223, 186), anchor="mm")
    d.line([(50, 58), (74, 74), (98, 36)], fill=(229, 205, 143), width=4)
    d.ellipse((70, 70, 78, 78), fill=(228, 200, 136))
    images["dial"] = im
    colors = {
        "lime": (230, 223, 207),
        "cornice": (237, 228, 206),
        "sandstone": (181, 166, 143),
        "plinth": (184, 176, 160),
        "timber": (87, 67, 52),
        "zinc": (69, 72, 72),
        "copper": (113, 125, 120),
        "water": (92, 142, 135),
        "bronze": (145, 122, 76),
        "iron": (75, 78, 74),
        "pale": (209, 195, 164),
    }
    return Atlas(512, images, colors)


def passage(face, key, xy, ornate, mesh):
    street = key == "street"
    w, crown, spring = (3.15, 4.6, 3.45) if street else (3.55, 9.0, 7.25)
    u = face.flat(np.array([*xy, 0]))[0]
    # The soffit is elliptical at the street portal and nearly semicircular
    # at the upper drive. Extend the reveals below the sloping terrain.
    t = np.linspace(0, math.pi, 17)
    inner = np.vstack(
        (
            [[u - w / 2, -1.5], [u + w / 2, -1.5]],
            np.column_stack((u + w / 2 * np.cos(t), spring + (crown - spring) * np.sin(t))),
        )
    )
    face.cuts.append(Polygon(inner))
    mesh.jinonice_mouths.setdefault(key, []).append(face.lift(inner))
    if ornate:
        outer = inner.copy()
        outer[:, 0] = u + (outer[:, 0] - u) * (1 + 0.68 / w)
        outer[2:, 1] += 0.28 * np.sin(t)
        face.strip(outer, inner, 0.13, 0.13, "sandstone")
        face.strip(outer, outer, 0, 0.13, "sandstone")
        face.strip(inner, inner, 0.13, 0, "sandstone")
        for side in (-1, 1):
            face.ledge(u + side * (w / 2 + 0.49), -0.4, 0.45, crown + 0.98, 0.21, "cornice")
            face.ledge(u + side * (w / 2 + 0.49), 0.03, 0.59, 0.54, 0.26, "plinth")
        face.ledge(u, crown + 0.53, w + 1.52, 0.21, 0.29, "cornice")
        face.ledge(u, crown + 0.74, w + 1.65, 0.09, 0.35, "zinc")
        # A carved shield with a crown sits between the first-floor windows.
        shield = np.array([[-0.59, 0.48], [0.59, 0.48], [0.54, -0.22], [0.30, -0.46], [0, -0.61], [-0.40, -0.40]])
        centre = np.array([u, crown + 1.78])
        for scale, depth, mat in ((1.18, 0.13, "sandstone"), (0.91, 0.19, "pale"), (0.71, 0.22, "sandstone")):
            face.relief(centre + shield * scale, depth, mat)
        for dx in (-0.30, 0, 0.30):
            face.relief(
                centre
                + np.array(
                    [(dx - 0.14, 0.54), (dx - 0.16, 0.79), (dx, 0.65), (dx + 0.14, 0.81), (dx + 0.12, 0.54)]
                ),
                0.18,
                "sandstone",
            )
        face.ledge(u, crown + 1.68, 0.68, 0.08, 0.25, "pale")
        face.ledge(u, crown + 1.47, 0.085, 0.63, 0.25, "pale")
    return u


def facade(face, ring, ident, i):
    a, bottom, b, top = face.shape.bounds
    width = b - a
    # Pick the eave rather than the apex on a gable.
    upper = ring[:, 2][ring[:, 2] > bottom + 2.6]
    eave = float(np.min(upper)) if len(upper) else top
    if ident == 131385 and i < 10:
        eave = 11.7  # Central wing. Its party with the lower east roof splits several walls at 6.3 m.
    elif ident == 132404 and i == 8:
        eave = 7.90
    if bottom < 4.5:
        face.shape = face.shape.union(box(a, -2, b, bottom + 0.01))
    if width < 0.8:
        face.finish("lime")
        return
    portal = PORTALS.get((ident, i))
    gate = None
    if portal:
        gate = passage(face, *portal, (ident, i) == (132404, 15), face.mesh)
    two = eave - bottom > 6.65
    bays = max(1, round(width / (3.45 if two else 4.35)))
    z1 = eave - 2.67
    sill = eave - (6.78 if two else 3.08)
    for n in range(bays):
        x = a + (n + 0.5) * width / bays
        if gate is None or abs(x - gate) > 2.7:
            door = n % 7 == 3 and ((ident, i) not in ((132404, 8), (132404, 7)))
            if door:
                face.opening(
                    x, max(bottom + 0.03, sill - 1.10), 1.34, 2.45, frame=0.10, trim="cornice", infill="timber"
                )
            else:
                h = 1.24 if two and ident == 131385 else 1.69
                if face.opening(
                    x,
                    sill,
                    1.12,
                    h,
                    frame=0.08,
                    trim="cornice",
                    depth=0.19,
                    infill="small-sash" if ident == 131385 else "sash",
                ):
                    face.ledge(x, sill - 0.06, 1.25, 0.085, 0.105, "sandstone")
        dial_bay = (ident, i) == (131385, 4) and abs(x - (gate - 2.1)) < 1.24
        if two and not dial_bay and ((ident, i) != (132404, 15) or abs(x - gate) > 1.05):
            if face.opening(
                x,
                z1,
                1.15,
                1.8,
                frame=0.085,
                trim="cornice",
                depth=0.20,
                infill="small-sash" if ident == 131385 else "sash",
            ):
                face.ledge(x, z1 - 0.06, 1.32, 0.09, 0.13, "sandstone")
    if top - eave > 2:
        face.opening((a + b) / 2, eave + 0.90, 0.84, 0.83, trim="cornice", frame=0.065)
    for z, h, depth, mat in (
        (eave - 0.33, 0.18, 0.13, "cornice"),
        (eave - 0.15, 0.12, 0.19, "cornice"),
        (eave - 0.03, 0.055, 0.20, "zinc"),
    ):
        strip = box(a, z, b, z + h).intersection(face.shape)
        if strip.area > 0.08 and strip.geom_type == "Polygon":
            face.relief(strip.exterior.coords[:-1], depth, mat)
    if two:
        face.bands.append((eave - 3.85, eave - 3.68, "cornice"))
    face.bands.append((-2, bottom + 0.55, "plinth"))
    if (ident, i) == (131385, 4):
        # The sundial on the south face is immediately west of the upper passage.
        cx = gate - 2.1
        face.ledge(cx, 8.93, 1.56, 1.68, 0.04, "pale")
        pivot = [cx, 10.39]
        for dx in np.linspace(-0.65, 0.65, 9):
            end = [cx + dx, 9.13 + abs(dx) * 0.24]
            rod(face.mesh, face.lift(pivot, 0.052), face.lift(end, 0.052), 0.012, "bronze", 5)
        rod(face.mesh, face.lift(pivot, 0.06), face.lift([cx, 9.83], 0.54), 0.021, "iron", 6)
    face.finish("lime")


def roof_fittings(face, ident, i):
    # Dormers sit low on the tile slope. Omit the roof over the clock portal,
    # whose eastern slope has only small skylights in the restoration.
    n = face.normal
    if n[2] < 0.40 or n[2] > 0.94 or face.shape.area < 24:
        return
    a, base, b, high = face.shape.bounds
    width = b - a
    if width < 7 or high - base < 4.1:
        return
    along = face.right
    outward = unit(n[:2])
    uphill = np.array([-outward[0], -outward[1], 0])
    count = max(1, round(width / 5.15))
    street = (ident, i) in ((132404, 11), (131385, 11))
    for j in range(count):
        u, v = a + (j + 0.5) * width / count, base + (high - base) * 0.28
        if not face.shape.buffer(-0.63).covers(Point(u, v)):
            continue
        p = face.lift([u, v])
        if math.hypot(p[0] - 33.35, p[1] + 24.85) < 3.2:
            continue
        if street:
            if j % 3 != 1:
                continue
            gl = box(u - 0.33, v - 0.46, u + 0.33, v + 0.46)
            face.fill(gl, "dormer", 0.06, (u - 0.33, v - 0.46, 0.66, 0.92))
            continue
        w = 1.48
        p[2] -= 0.05
        left, right = p - along * w / 2, p + along * w / 2
        rise = 1.43
        # The back intersects the surveyed slope; the cap falls to the front.
        depth = rise / (np.linalg.norm(n[:2]) / n[2] - 0.16)
        lift = np.array([0, 0, rise])
        back = uphill * depth + np.array([0, 0, 0.16 * depth])
        # A hip narrows towards the ridge. Keep both cheeks and the rear of
        # the dormer within the roof instead of projecting over its verge.
        xy = np.array([left, right, right + back, left + back])
        xy[:, 2] -= ((xy - face.origin) @ n) / n[2]
        if not face.shape.covers(Polygon(face.flat(xy))):
            continue
        front = plane_at(face.mesh, p[:2], along[:2], w, p[2], p[2] + rise)
        lo, _, hi, _ = front.shape.bounds
        front.opening(
            (lo + hi) / 2, p[2] + 0.06, w - 0.14, rise - 0.15, frame=0.05, depth=0.09, trim="zinc", infill="dormer"
        )
        front.finish("zinc")
        face.mesh.face([left, left + lift, left + lift + back], "zinc")
        face.mesh.face([right, right + lift + back, right + lift], "zinc")
        lid = [
            left + lift - along * 0.10,
            right + lift + along * 0.10,
            right + lift + back + along * 0.10,
            left + lift + back - along * 0.10,
        ]
        Plane(face.mesh, np.array(lid)).finish("jinonice-clay")


def decorate(face, index, kind, ring, ident):
    # The small lean-tos on the southern garden elevation disappeared when the
    # flats were built. The footprint still removes them from the older city mesh.
    if ident not in EXPOSED or (ident == 132404 and index >= 40):
        return
    if not hasattr(face.mesh, "jinonice_mouths"):
        face.mesh.jinonice_mouths = {}
    if kind == 1:
        # Preserve the vertex elevations of the survey's mildly twisted roof quads.
        for tri in triangulate(ring):
            Plane(face.mesh, np.asarray(tri)).finish("jinonice-clay")
        roof_fittings(face, ident, index)
    elif index in EXPOSED[ident]:
        facade(face, ring, ident, index)
    else:
        # Where two eaves differ, part of their party wall is exposed above
        # the lower roof. These small vertical faces close the stepped joins.
        face.finish("lime")


def tower(mesh):
    centre = np.array([33.35, -24.85])
    v = unit(np.array([0.101, 1.0]))
    u = np.array([v[1], -v[0]])
    ring = np.array(
        [centre + u * x + v * y for x, y in [(-1.03, -1.03), (1.03, -1.03), (1.03, 1.03), (-1.03, 1.03)]]
    )
    for a, b in edges(ring):
        mesh.wall(a, b, 12.2, 15.95, "timber")
        direction = unit(b - a)
        mid = (a + b) / 2
        normal = np.array([direction[1], -direction[0]])
        p = plane_at(mesh, mid + normal * 0.014, direction, 1.58, 14.16, 15.74)
        a0, z0, b0, z1 = p.shape.bounds
        p.fill(p.shape, "dial", 0, (a0, z0, b0 - a0, z1 - z0))
        for side in (-1, 1):
            p.ledge((a0 + b0) / 2 + side * 0.91, 13.50, 0.09, 2.4, 0.03, "timber")
    for lo, hi, mat in [
        ((15.83, 0.01), (15.98, 0.17), "timber"),
        ((15.98, 0.17), (16.06, 0.23), "copper"),
        ((16.06, 0.23), (16.56, -0.19), "copper"),
        ((16.56, -0.19), (17.65, -0.88), "copper"),
        ((17.65, -0.88), (17.85, -1.0), "copper"),
    ]:
        mesh.course(ring, lo, hi, mat, cap=False)
    lathe(
        mesh,
        *centre,
        [(17.79, 0.075), (18.03, 0.075), (18.11, 0.14), (18.23, 0.085), (18.72, 0.016)],
        "bronze",
        10,
    )


def gallery(mesh, centre, along, towards, span, top, base):
    # Freestanding steel-and-glass stairheads connect by narrow overhead bridges.
    # Open bays between the posts show the stair flights from the courtyard.
    u = unit(np.asarray(along, dtype=float))
    v = np.asarray(towards, dtype=float)
    c = np.asarray(centre, dtype=float)

    def block(x, y, w, d, z, h, mat):
        pts = np.array(
            [
                c + u * (x + dx) + v * (y + dy)
                for dx, dy in [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]
            ]
        )
        if np.cross(np.r_[u, 0], np.r_[v, 0])[2] < 0:
            pts = pts[::-1]
        mesh.course(pts, (z, 0), (h, 0), mat)
        return pts

    footprint = block(0, 0, 3.55, 3.35, base - 0.5, base + 0.24, "plinth")
    for x in (-1.62, 0, 1.62):
        for y in (-1.54, 1.54):
            block(x, y, 0.10, 0.10, base + 0.22, top, "iron")
    for z in np.arange(base + 1.45, top, 1.48):
        for y in (-1.54, 1.54):
            block(0, y, 3.38, 0.085, z, z + 0.08, "iron")
        for x in (-1.62, 1.62):
            block(x, 0, 0.085, 3.08, z, z + 0.08, "iron")
    block(-0.85, 0, 1.48, 1.85, base + 0.24, top - 0.10, "zinc")
    for flight in range(3):
        for j in range(9):
            h = base + 0.34 + (flight + (j + 1) / 9) * (top - base - 0.6) / 3
            block(0.72, (-1) ** flight * (-1.30 + j * 0.32), 1.42, 0.34, h - 0.10, h, "plinth")
    block(0, 0, 3.80, 3.60, top, top + 0.13, "zinc")
    for z in (top - 3.04, top):
        block(0, (span + 1.65) / 2, 1.85, span - 1.65, z - 0.16, z, "zinc")
    for x in (-0.85, 0.85):
        for y in np.linspace(1.7, span, 4):
            block(x, y, 0.09, 0.09, top - 3.08, top, "iron")
        block(x, (span + 1.65) / 2, 0.075, span - 1.65, top - 1.9, top - 1.82, "iron")
    return [footprint.round(3).tolist()]


def finish(mesh):
    pavement, walls = [], []
    for name, mouths in mesh.jinonice_mouths.items():
        front, back = mouths
        # The façade coordinates point in opposite directions on the far face.
        back = back[[1, 0, *range(len(back) - 1, 1, -1)]]
        for i in range(1, len(front)):
            j = (i + 1) % len(front)
            corners = [front[i], front[j], back[j], back[i]]
            normal = np.cross(corners[1] - corners[0], corners[2] - corners[0])
            centre = np.mean([front[0], front[1], back[0], back[1]], axis=0)
            if np.dot(normal, centre - np.mean(corners, axis=0)) < 0:
                corners.reverse()
            mesh.face(corners, "sandstone" if name == "street" else "lime")
        a, b, c, d = front[0, :2], front[1, :2], back[1, :2], back[0, :2]
        direction = unit((c + d - a - b) / 2)
        pavement.append(
            [
                [
                    p.round(3).tolist()
                    for p in (
                        a - direction * 0.75,
                        b - direction * 0.75,
                        c + direction * 0.75,
                        d + direction * 0.75,
                    )
                ]
            ]
        )
    tower(mesh)
    walls.append(gallery(mesh, (22.4, -5.7), (0.103, 0.995), (0.995, -0.103), 8.0, 8.18, 1.2))
    walls.append(gallery(mesh, (1.9, -18.0), (0.996, -0.092), (-0.092, -0.996), 8.2, 9.23, 1.6))
    # Stone reservoir opposite the sundial; low coping with water below its lip.
    c = np.array([-9.27, 11.50])
    u = unit(np.array([1.0, -0.095]))
    v = np.array([-u[1], u[0]])
    ring = np.array([c + u * x + v * y for x, y in [(-2.51, -2.46), (2.51, -2.46), (2.51, 2.46), (-2.51, 2.46)]])
    for lo, hi in [
        ((2.72, 0.13), (4.36, 0.13)),
        ((4.36, 0.13), (4.50, 0)),
        ((4.50, 0), (4.76, 0)),
        ((4.76, 0), (4.81, 0.10)),
        ((4.81, 0.10), (4.93, 0.10)),
        ((4.93, 0.10), (4.93, -0.20)),
        ((4.93, -0.20), (4.78, -0.20)),
    ]:
        mesh.course(ring, lo, hi, "sandstone", cap=False)
    mesh.course(ring, (4.77, -0.195), (4.78, -0.195), "water")
    mesh.turned(c, [(4.78, 0.11), (5.07, 0.08)], "bronze", 8)
    walls.append([ring.round(3).tolist()])
    for x, y, h in [
        (-11.25, 32, 17.4),
        (4.8, 28.1, 17.25),
        (17.7, 26.8, 17.1),
        (35.2, -4.0, 13.0),
        (-32.4, -10.0, 15.1),
        (-32.8, -22.3, 15.4),
        (-12, -30.8, 15.9),
        (5.2, -32.3, 15.9),
        (22.5, -33.95, 15.7),
        (33.75, -19.8, 15.2),
    ]:
        mesh.box(x - 0.34, y - 0.42, x + 0.34, y + 0.42, h - 2.8, h, "lime")
        mesh.box(x - 0.4, y - 0.48, x + 0.4, y + 0.48, h, h + 0.12, "cornice")
        mesh.box(x - 0.22, y - 0.30, x + 0.22, y + 0.30, h + 0.12, h + 0.14, "zinc")
    return {"walkingFloor": {"pavement": pavement, "walls": walls}}


if __name__ == "__main__":
    print(json.dumps(build(SITE, textures(), square_crs()), separators=(",", ":")))
