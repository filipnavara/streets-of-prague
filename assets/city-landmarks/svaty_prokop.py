"""St Procopius in Žižkov. The site frame follows the nave from tower to choir."""

import math
from itertools import pairwise

if __name__ == "__main__":
    import json

    from build import build
    from craft import square_crs

import numpy as np
from craft import at, edges, finial, lathe, rect, rod
from masonry import Plane, arch, plane_at
from prokop_materials import textures
from shapely.geometry import Polygon, box
from statuary import figure

__all__ = ["COPYRIGHT", "SITE", "decorate", "finish", "textures"]

SITE = ("svaty-prokop", "Kostel svatého Prokopa", "6-1", [90593], (-1096.82, 2723.60), -10.6, 239.7)
COPYRIGHT = (
    "Survey © IPR Praha, CC BY 4.0. Footprint © OpenStreetMap contributors. "
    "Portal details adapted from PatrikPaprika, CC BY-SA 4.0. Model and atlas CC BY-SA 4.0."
)
BRICK, SLATE, BASE = "prokop-brick", "prokop-slate", "prokop-base"
THRESHOLD = 3.94
WEST = np.array([-3.80, 0.70])
NORTH = np.array([25.98, 15.71])
NORTH_OUT = np.array([0.022, 0.99976])  # Normal of CityGML face 43, towards Seifertova.


def band(face, x, z, width, depth=0.15):
    face.ledge(x, z, width, 0.10, depth, "trim")
    face.ledge(x, z + 0.10, width + 0.03, 0.11, depth + 0.045, "sandstone")


def tracery(face, x, z, r, lobes=4, depth=-0.06):
    t = np.arange(32) * math.tau / 32
    dirs = np.column_stack((np.cos(t), np.sin(t)))
    c = np.array([x, z])
    radii = r * (0.83 + 0.17 * np.cos(lobes * t))[:, None]
    outer = c + radii * dirs
    inner = c + (radii - r * 0.15) * dirs
    face.strip(outer, inner, depth, depth + 0.045, "carving")
    face.strip(inner, inner, depth + 0.045, depth - 0.09, "sandstone")


def window(face, x, z, width, height, lights=2):
    if not face.opening(
        x,
        z,
        width,
        height,
        style="pointed",
        infill="glass",
        frame=0.14,
        trim="carving",
        depth=0.45,
        lights=lights,
    ):
        return
    face.ledge(x, z - 0.10, width + 0.18, 0.13, 0.21, "sandstone")
    if lights > 1:
        tracery(face, x, z + height - width * 0.36, width * 0.135)
    if lights >= 3:
        for sign in (-1, 1):
            tracery(face, x + sign * width * 0.235, z + height - width * 0.52, width * 0.105, 3)


def buttress(mesh, xy, outward, top=18.35, width=1.02, projection=1.55):
    """Three receding stages with stone weatherings on the brick pier."""
    n = np.asarray(outward)
    side = np.array([-n[1], n[0]]) * width / 2
    centre = np.asarray(xy) - 0.07 * n
    levels = [
        (-0.2, 1),
        (6.2, 1),
        (6.65, 0.76),
        (12.55, 0.76),
        (12.94, 0.56),
        (top - 0.78, 0.56),
        (top, 0.025),
    ]
    for (lo, d0), (hi, d1) in pairwise(levels):
        a, b = centre - side, centre + side
        p, q = a + n * d0 * projection, b + n * d0 * projection
        r, s = a + n * d1 * projection, b + n * d1 * projection
        for pts in (
            [at(p, lo), at(q, lo), at(s, hi), at(r, hi)],
            [at(a, lo), at(p, lo), at(r, hi), at(a, hi)],
            [at(q, lo), at(b, lo), at(b, hi), at(s, hi)],
        ):
            f = Plane(mesh, np.array(pts))
            f.bands.append((-1, 4.65, BASE))
            f.finish(BRICK if d0 == d1 else "trim")


def portal(face, x, north):
    # The projecting gable overlaps the bottom of the glazed window behind it.
    w, z = (5.20 if north else 4.67), THRESHOLD
    height = 6.46 if north else 6.18
    gable = np.array(
        [
            [x - w * 0.54, z - 0.08],
            [x + w * 0.54, z - 0.08],
            [x + w * 0.54, z + 3.45],
            [x, z + height + 2.55],
            [x - w * 0.54, z + 3.45],
        ]
    )
    face.cuts.append(Polygon(arch(x, z, w, height, "pointed")))
    outer = arch(x, z, w, height, "pointed")
    face.strip(gable, gable, 0, 0.60, "sandstone")
    face.fill(Polygon(gable).difference(Polygon(outer)), "ochre", 0.60)
    front = 0.60
    for delta, back, mat in [
        (0.23, 0.75, "carving"),
        (0.39, 0.39, "redstone"),
        (0.53, 0.48, "ochre"),
        (0.67, 0.16, "carving"),
        (0.82, -0.23, "sandstone"),
    ]:
        inner = arch(x, z, w - delta * 2, height - delta * 1.35, "pointed")
        face.strip(outer, inner, front, back, mat)
        outer, front = inner, back
    opening = Polygon(outer)
    lintel = z + 3.14
    dw = w - 1.64
    face.fill(
        opening.intersection(box(x - w, z, x + w, lintel)), "door", -0.23, (x - dw / 2, z, dw, lintel - z)
    )
    panel = opening.intersection(box(x - w, lintel, x + w, z + height))
    left, bottom, right, top = panel.bounds
    face.fill(
        panel, "north-relief" if north else "west-tracery", -0.23, (left, bottom, right - left, top - bottom)
    )
    face.ledge(x, lintel - 0.10, dw + 0.08, 0.18, 0.03, "carving")
    for side in (-1, 1):
        for dx, depth, mat in [(0.11, 0.74, "redstone"), (0.36, 0.49, "redstone"), (0.60, 0.27, "redstone")]:
            p = face.lift([x + side * (w / 2 - dx), z], depth)
            lathe(
                face.mesh,
                *p[:2],
                [
                    (z, 0.18),
                    (z + 0.18, 0.18),
                    (z + 0.30, 0.12),
                    (lintel - 0.22, 0.12),
                    (lintel - 0.12, 0.17),
                    (lintel + 0.02, 0.21),
                ],
                mat,
                10,
            )
        foot = np.array([x + side * w * 0.54, z + 3.45])
        peak = np.array([x, z + height + 2.55])
        rod(face.mesh, *face.lift([foot, peak], 0.64), 0.13, "sandstone")
        for t in np.linspace(0.12, 0.89, 7):
            p = face.lift(foot + (peak - foot) * t, 0.65)
            lathe(face.mesh, *p[:2], [(p[2], 0.085), (p[2] + 0.16, 0.16), (p[2] + 0.39, 0.035)], "carving", 6)
    tracery(face, x, z + height + 0.48, 0.40, 4, 0.65)
    tip = face.lift([x, z + height + 2.5], 0.64)
    lathe(face.mesh, *tip[:2], [(tip[2], 0.13), (tip[2] + 0.36, 0.19), (tip[2] + 0.72, 0.035)], "carving", 6)


def gable_lights(face, x, base, span):
    for j in range(-3, 4):
        h = 6.10 - abs(j) * 1.30
        face.opening(
            x + j * span / 8,
            base,
            span * 0.090,
            h,
            style="pointed",
            infill="shadow",
            trim="sandstone",
            frame=0.12,
            depth=0.34,
        )
    band(face, x, base - 0.39, span + 0.08, 0.18)


def decorate(face, index, kind, ring, ident):
    # The survey compresses the whole clock storey and belfry into a tall pyramid.
    # The tower, its flanking chapels and the split south gable are built in finish().
    if 56 <= index <= 69 or index in (38, 39):
        return
    if kind == 1:
        face.finish(SLATE)
        return
    lo, _, hi, top = face.shape.bounds
    cx, w = (lo + hi) / 2, hi - lo

    def along(local_x):
        return (local_x - face.origin[0]) / face.right[0]

    if index in (17, 24):
        for u in (7.2, 13.2, 18.95):
            window(face, along(u), 6.30, 3.05, 11.38)
        for u in (4.38, 10.48, 16.18):
            buttress(face.mesh, face.lift([along(u), 0])[:2], face.normal[:2])
    elif index in (15, 25):
        window(face, along(33.55), 6.32, 3.04, 11.38)
    elif index in (10, 11, 12, 14, 37, 40, 41, 44):
        window(face, cx, 6.12, min(w * 0.67, 3.04), 11.60)
    elif index == 13:
        for u in (38.84, 43.32):
            window(face, along(u), 6.12, 2.5, 11.60)
    elif index == 9:
        window(face, along(43.56), 6.12, 2.40, 11.60)
    elif index == 43:
        window(face, cx, 9.12, 4.76, 9.76, 3)
        portal(face, cx, True)
        gable_lights(face, cx, 20.18, w)
    elif index in (51, 52, 53, 54):
        for j in range(2 if w > 4 else 1):
            u = cx + (j - 0.5) * w * 0.45 if w > 4 else cx
            window(face, u, 8.35, min(1.40, w * 0.53), 3.48, 1)
        if index == 53:
            face.opening(cx, 3.30, 1.56, 2.85, style="pointed", infill="door")
    elif index >= 80 and w > 1.0:
        face.opening(cx, 5.9 + (index % 3) * 1.61, 0.39, 1.03, depth=0.22, infill="glass")
    face.bands.append((-1, 4.65, BASE))
    if w > 1.3 and top > 16 and index not in (18, 23):
        face.bands.append((4.65, 4.84, "trim"))
        face.bands.append((18.99, 19.22, "trim"))
    face.finish(BRICK)


def tower(mesh):
    c = np.array([0.05, 0.70])
    footprint = rect(*c, 7.70, 8.24)
    for i, (a, b) in enumerate(edges(footprint)):
        right = (b - a) / np.linalg.norm(b - a)
        mid = (a + b) / 2
        w = np.linalg.norm(b - a)
        f = plane_at(mesh, mid, right, w, -0.22, 45.10)
        x = sum(f.shape.bounds[::2]) / 2
        if i == 3:  # west
            portal(f, x, False)
            window(f, x, 11.88, 2.86, 5.48, 2)
            for k in range(-2, 3):
                f.opening(
                    x + k * 1.22,
                    19.25,
                    1.08,
                    11.95,
                    style="pointed",
                    infill="sandstone",
                    trim="trim",
                    depth=0.33,
                    frame=0.08,
                )
            p = f.lift([x, 20.30], 0.08)
            lathe(mesh, *p[:2], [(20.04, 0.18), (20.29, 0.52), (20.44, 0.50)], "carving", 8)
            figure(mesh, p, 1.74, 2, "sandstone")
            canopy = f.lift([x, 24.10], 0.18)
            lathe(
                mesh, *canopy[:2], [(23.89, 0.55), (24.13, 0.62), (24.75, 0.28), (25.41, 0.03)], "carving", 6
            )
        for side in (-1, 1):
            cx = x + side * w * 0.181
            outer = arch(cx, 32.33, w * 0.331, 8.94, "pointed")
            inner = arch(cx, 32.49, w * 0.331 - 0.43, 8.57, "pointed")
            f.cuts.append(Polygon(outer))
            f.strip(outer, inner, 0, 0.13, "carving")
            f.strip(inner, inner, 0.13, -0.45, "sandstone")
            # Open bell chamber; timber transoms span each arch and leave sky between.
            for zz in [33.00, 35.28, 37.57, 39.18]:
                f.ledge(cx, zz, w * 0.331 - 0.47, 0.108, -0.13, "iron")
            f.ledge(cx, 32.44, 0.083, 7.26, -0.12, "iron")
        for zz in (18.54, 31.72, 41.55, 44.88):
            band(f, x, zz, w + 0.14, 0.20)
        dial_z = 43.86
        t = np.arange(48) * math.tau / 48
        directions = np.column_stack((np.cos(t), np.sin(t)))
        center = np.array([x, dial_z])
        radius = 1.38
        face_ring = center + radius * directions
        f.fill(Polygon(face_ring), "dial", 0.32, (x - radius, dial_z - radius, 2 * radius, 2 * radius))
        f.strip(center + (radius + 0.12) * directions, face_ring, 0.16, 0.32, "ochre")
        gable = np.array([[x - 1.96, 44.54], [x + 1.96, 44.54], [x, 48.32]])
        f.relief(gable, 0.12, "ochre")
        for p, q in ((gable[0], gable[2]), (gable[1], gable[2])):
            rod(mesh, *f.lift([p, q], 0.15), 0.12, "lead", 5)
        for dx in (-0.40, 0.40):
            f.fill(Polygon(arch(x + dx, 45.47, 0.36, 1.01, "pointed")), "shadow", 0.135)
        f.bands.append((-0.5, 4.65, BASE))
        f.finish(BRICK)
    # The bell and timber yoke are visible between the paired openings.
    mesh.box(-2.70, 0.52, 2.80, 0.90, 38.1, 38.5, "iron")
    lathe(
        mesh,
        *c,
        [
            (35.34, 1.22),
            (35.48, 1.27),
            (35.93, 0.95),
            (36.65, 0.71),
            (37.27, 0.61),
            (37.62, 0.35),
            (37.77, 0.12),
            (38.19, 0.10),
        ],
        "iron",
        20,
    )
    rod(mesh, (c[0], c[1], 35.40), (c[0], c[1], 35.04), 0.08, "iron")
    # Horizontal ledges leave the chamber between the paired openings genuinely open.
    for z in (32.26, 41.74):
        mesh.face([at(p, z) for p in footprint], "shadow")
        mesh.face([at(p, z + 0.12) for p in footprint[::-1]], "shadow")
    for x, y in footprint:
        for a, b in edges(rect(x, y, 1.22, 1.22)):
            f = Plane(mesh, np.array([at(a, 41.80), at(b, 41.80), at(b, 45.2), at(a, 45.2)]))
            cx = sum(f.shape.bounds[::2]) / 2
            f.opening(cx, 43.16, 0.39, 0.94, style="pointed", infill="shadow", trim="trim", frame=0.07)
            f.finish(BRICK)
        lathe(mesh, x, y, [(45.02, 0.97), (45.31, 1.00), (48.72, 0.07)], "lead", 4, math.pi / 4)
        finial(mesh, x, y, 48.68, 0.74)
    # The lead hips break at the foot and again just below the gilt ball.
    rings = [(44.99, 3.93), (46.60, 3.52), (67.91, 0.37), (68.32, 0.49), (69.60, 0.14)]
    for (z, r), (h, s) in pairwise(rings):
        for (a, b), (d, e) in zip(edges(rect(*c, 2 * r, 2 * r)), edges(rect(*c, 2 * s, 2 * s))):
            Plane(mesh, np.array([at(a, z), at(b, z), at(e, h), at(d, h)])).finish(SLATE)
            rod(mesh, at(a, z), at(d, h), 0.055, "lead", 5)
    finial(mesh, *c, 69.58, 2.90)
    # The gilded cross faces diagonally across the square.
    rod(mesh, (-0.63, 1.26, 71.88), (0.73, 0.14, 71.88), 0.048, "gold", 8)
    for u, v in [(-3.3, -2.8), (-3.3, 4.3)]:
        buttress(mesh, (u, v), (-0.74, np.sign(v - 0.7) * 0.67), top=18.55, width=0.97, projection=1.75)


def west_chapels(mesh):
    walls = []
    for sign in (-1, 1):
        cy = 0.76 + sign * 7.07
        ring = np.array(
            [
                [4.33, cy - 2.61],
                [4.33, cy + 2.61],
                [2.12, cy + 2.61],
                [0.22, cy + 1.40],
                [0.22, cy - 1.40],
                [2.12, cy - 2.61],
            ]
        )
        for i, (a, b) in enumerate(edges(ring)):
            f = Plane(mesh, np.array([at(a, -0.2), at(b, -0.2), at(b, 10.10), at(a, 10.10)]))
            w = f.shape.bounds[2] - f.shape.bounds[0]
            cx = sum(f.shape.bounds[::2]) / 2
            if i in (2, 3, 4):
                window(f, cx, 5.08, min(w * 0.61, 1.35), 4.07, 1)
            f.bands.extend([(-1, 4.65, BASE), (9.82, 10.10, "trim")])
            f.finish(BRICK)
            roof = Plane(mesh, np.array([at(a, 10.10), at(b, 10.10), [2.60, cy, 14.95]]))
            roof.finish(SLATE)
        walls.append([ring.tolist()])
        # A polygonal stair turret rises between the chapel and the tower.
        xy = np.array([1.0, 0.70 + sign * 4.85])
        angles = np.arange(8) * math.tau / 8 + math.pi / 8
        turret = xy + 1.83 * np.column_stack((np.cos(angles), np.sin(angles)))
        for i, (a, b) in enumerate(edges(turret)):
            f = Plane(mesh, np.array([at(a, 0), at(b, 0), at(b, 20.18), at(a, 20.18)]))
            cx = sum(f.shape.bounds[::2]) / 2
            for z in (5.70, 12.30, 17.90):
                f.opening(
                    cx,
                    z + (i % 3) * 0.52,
                    0.32,
                    1.06,
                    style="pointed",
                    depth=0.21,
                    infill="shadow",
                    frame=0.07,
                )
            f.bands.extend([(-1, 4.65, BASE), (13.75, 13.98, "trim"), (19.77, 20.0, "trim")])
            f.finish(BRICK)
        lathe(mesh, *xy, [(20.10, 1.96), (20.36, 1.98), (24.14, 0.11)], "lead", 8, math.pi / 8)
        walls.append([turret.tolist()])
    return walls


def roof_fittings(mesh):
    # Three slate-clad dormers alternate with the window bays of each public flank.
    for sign in (-1, 1):
        for x in (9.9, 15.7, 33.6):
            y = 0.80 + sign * 8.95
            z = 20.15
            pts = np.array(
                [
                    [x - 0.48, y, z],
                    [x + 0.48, y, z],
                    [x + 0.48, y, z + 1.54],
                    [x, y, z + 2.05],
                    [x - 0.48, y, z + 1.54],
                ]
            )
            if sign > 0:
                pts = pts[::-1]
            f = Plane(mesh, pts)
            cx = sum(f.shape.bounds[::2]) / 2
            f.opening(cx, z + 0.64, 0.49, 0.79, style="pointed", infill="shadow", trim="trim", frame=0.07)
            f.finish("lead")
            tip = [x, y - sign * 0.08, z + 3.03]
            for a, b in edges(rect(x, y - sign * 0.68, 1.12, 1.55)):
                mesh.face([at(a, z + 1.53), at(b, z + 1.53), tip], "lead")
            finial(mesh, x, y - sign * 0.08, z + 2.99, 0.51)
    x, y = 26.10, 0.77
    lathe(mesh, x, y, [(29.17, 1.14), (31.86, 1.14), (32.11, 0.99), (32.25, 1.10)], "copper", 8)
    for t in np.arange(8) * math.tau / 8:
        px, py = x + 0.87 * math.cos(t), y + 0.87 * math.sin(t)
        lathe(mesh, px, py, [(32.16, 0.13), (34.64, 0.11), (34.81, 0.20)], "copper", 6)
    lathe(mesh, x, y, [(33.46, 0.27), (33.58, 0.40), (34.22, 0.19)], "iron", 8)
    lathe(mesh, x, y, [(34.68, 1.12), (34.93, 1.21), (35.36, 0.91), (40.33, 0.06)], "copper", 8)
    finial(mesh, x, y, 40.31, 0.98, True)


def stairs(mesh, origin, n, count, rise, half, treads, pavement, walls):
    # The same rectangular slab tops serve as the game's walking surface.
    across = np.array([-n[1], n[0]])
    run = 0.32
    landing = 1.36
    length = landing + (count - 1) * run

    def ring(d0, d1, left, right):
        return np.array(
            [
                origin + n * d0 + across * left,
                origin + n * d1 + across * left,
                origin + n * d1 + across * right,
                origin + n * d0 + across * right,
            ]
        )

    def slab(plan, bottom, top, mat):
        for a, b in edges(plan):
            mesh.wall(a, b, bottom, top, mat)
        mesh.face([at(p, top) for p in plan], mat)

    for i in range(count):
        d0 = -0.28 if i == 0 else landing + (i - 1) * run
        d1 = landing + i * run
        h = THRESHOLD - i * rise
        plan = ring(d0, d1, -half, half)
        slab(plan, -0.55, h - 0.04, "trim")
        slab(ring(d0, d1 + 0.025, -half, half), h - 0.05, h, "paving")
        treads.append([round(h, 4), plan.round(4).tolist()])
    pavement.append([ring(-0.30, length, -half, half).tolist()])
    walls.append([ring(-0.63, -0.31, -half, half).tolist()])
    for sign in (-1, 1):
        offset = sign * (half + 0.13)
        walls.append([ring(-0.30, length + 0.22, offset - 0.17, offset + 0.17).tolist()])
        # A pierced stone balustrade follows the pitch of each flight. Each panel
        # has a four-lobed opening with real thickness and a continuous sloping cap.
        span = (length - landing) / 9
        for j in range(10):
            lo = -0.20 if j == 0 else landing + (j - 1) * span
            hi = landing if j == 0 else lo + span
            za = THRESHOLD - max(lo - landing, 0) * rise / run
            zb = THRESHOLD - max(hi - landing, 0) * rise / run
            p, q = origin + n * lo + across * offset, origin + n * hi + across * offset

            def point(p, d, h):
                return at(p + across * d, h)

            for flank in (-1, 1):
                pp, qq = p + across * 0.16 * flank, q + across * 0.16 * flank
                f = Plane(
                    mesh,
                    np.array([at(pp, za + 0.05), at(qq, zb + 0.05), at(qq, zb + 1.01), at(pp, za + 1.01)])[
                        ::(-flank)
                    ],
                )
                s = (f.shape.bounds[0] + f.shape.bounds[2]) / 2
                t = np.arange(32) * math.tau / 32
                rad = 0.267 * (0.84 + 0.16 * np.cos(4 * t))
                aperture = np.column_stack((s + rad * np.cos(t), (za + zb) / 2 + 0.52 + rad * np.sin(t)))
                f.cuts.append(Polygon(aperture))
                f.strip(aperture, aperture, 0, -0.16, "sandstone")
                f.finish("trim")
            for z, mat, width in [(0.08, "trim", 0.16), (1.05, "carving", 0.22)]:
                mesh.face(
                    [
                        point(p, -width, za + z),
                        point(q, -width, zb + z),
                        point(q, width, zb + z),
                        point(p, width, za + z),
                    ],
                    mat,
                )
                for flank in (-1, 1):
                    mesh.face(
                        np.array(
                            [
                                point(p, flank * width, za + z - 0.10),
                                point(q, flank * width, zb + z - 0.10),
                                point(q, flank * width, zb + z),
                                point(p, flank * width, za + z),
                            ]
                        )[::(-flank)],
                        mat,
                    )
            if j in (0, 4, 9):
                slab(
                    ring(hi - 0.19, hi + 0.19, offset - 0.23, offset + 0.23),
                    zb - 0.45,
                    zb + 1.18,
                    "sandstone",
                )


def finish(mesh):
    tower(mesh)
    walls = west_chapels(mesh)
    roof_fittings(mesh)
    # IPR divides the south transept gable vertically through its window.
    # A single plane permits one continuous tracery opening across its centre.
    a, b = np.array([21.26, -13.49]), np.array([30.43, -13.42])
    mid = np.array([26.09, -13.45])
    south = Plane(mesh, np.array([at(a, 0.35), at(b, 0.35), at(b, 19.74), at(mid, 27.80), at(a, 19.74)]))
    x = sum(south.shape.bounds[::2]) / 2
    window(south, x, 6.12, 4.82, 12.64, 3)
    gable_lights(south, x, 20.16, 9.15)
    south.bands.append((-1, 4.65, BASE))
    south.finish(BRICK)
    # Transept corners and the five-sided choir on the uphill side of the site.
    for y, side in [(15.71, 1), (-13.45, -1)]:
        for x in (21.75, 30.18):
            buttress(mesh, (x, y), (0, side), width=1.12, top=19.25, projection=1.06)
    for p, n in [
        ((36.39, 10.68), (0, 1)),
        ((41.2, 5.6), (0, 1)),
        ((45.45, 5.52), (0.36, 0.93)),
        ((47.85, 2.9), (0.94, 0.34)),
        ((47.85, -0.95), (0.94, -0.34)),
        ((45.14, -3.73), (0.36, -0.93)),
    ]:
        buttress(mesh, p, n, width=0.85, top=18.94)
    treads, pavement = [], []
    stairs(mesh, WEST, np.array([-1.0, 0.0]), 24, 0.16, 2.75, treads, pavement, walls)
    stairs(mesh, NORTH, NORTH_OUT, 21, 0.18, 2.85, treads, pavement, walls)
    return {"landmarkTreads": treads, "walkingFloor": {"pavement": pavement, "walls": walls}}


if __name__ == "__main__":
    print(json.dumps(build(SITE, textures(), square_crs()), separators=(",", ":")))
