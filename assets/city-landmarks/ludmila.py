"""Josef Mocker's basilica on náměstí Míru, in the surveyed nave frame (+X towards the choir)."""

import math
from itertools import pairwise

import numpy as np
from cathedral import pinnacle
from craft import at, edges, finial, lathe, rod
from ludmila_materials import textures
from masonry import Plane, arch
from shapely.geometry import Polygon, box
from statuary import figure

__all__ = ["COPYRIGHT", "SITE", "decorate", "finish", "textures"]

SITE = (
    "ludmila",
    "Bazilika svaté Ludmily",
    "6-2",
    [104243],
    (-2057.515, 1754.635),
    math.degrees(math.atan2(3.57, 15.15)),
    245.6,
)
BRICK, SLATE = "vinohrady-brick", "vinohrady-slate"
COPYRIGHT = (
    "Survey © IPR Praha, CC BY 4.0. Footprint © OpenStreetMap contributors. "
    "Portal detail adapted from Enfo, CC BY-SA 3.0. Model and atlas CC BY-SA 4.0."
)


def section(face, cx, width, z, depth, material):
    face.ledge(cx, z, width, 0.13, depth, material)


def buttress(face, cx, width, depth, height):
    # The long offsets carry sloping weatherings. Keep the brick bond vertical on the sides.
    profile = [
        (-2.2, depth),
        (height * 0.43, depth),
        (height * 0.43 + 0.35, depth * 0.77),
        (height * 0.75, depth * 0.77),
        (height * 0.75 + 0.30, depth * 0.55),
        (height - 0.65, depth * 0.55),
        (height, 0.08),
    ]
    for (lo, d0), (hi, d1) in pairwise(profile):
        left, right = cx - width / 2, cx + width / 2
        a, b = face.lift([[left, lo], [right, lo]], d0)
        c, d = face.lift([[right, hi], [left, hi]], d1)
        p, q, r, s = face.lift([[left, lo], [right, lo], [right, hi], [left, hi]], -0.05)
        for points in ([a, b, c, d], [p, a, d, s], [b, q, r, c]):
            panel = Plane(face.mesh, np.array(points))
            panel.finish(BRICK if d0 == d1 else "sandstone")
    section(face, cx, width + 0.12, height * 0.43 - 0.12, depth + 0.08, "flashing")


def lancet(face, x, z, width, height, lights=2, infill="leaded", frame=0.13):
    return face.opening(
        x,
        z,
        width,
        height,
        style="pointed",
        lights=lights,
        infill=infill,
        trim="sandstone",
        frame=frame,
        depth=0.30,
    )


def gable(face, x, base, half, rise):
    # Twin coping stones run up each rake, carrying the small crockets.
    for sign in (-1, 1):
        a = np.array([x + sign * half, base])
        b = np.array([x, base + rise])
        for offset, radius, mat in ((0, 0.13, "sandstone"), (0.14, 0.075, "flashing")):
            rod(face.mesh, *face.lift([a + [0, offset], b + [0, offset]], 0.10), radius, mat, 5)
        for fraction in np.linspace(0.10, 0.91, 8):
            p = face.lift(a + (b - a) * fraction, 0.12)
            lathe(face.mesh, *p[:2], [(p[2], 0.085), (p[2] + 0.16, 0.145), (p[2] + 0.33, 0.034)], "sandstone", 5)
    tip = face.lift(b, 0.10)
    pinnacle(face.mesh, *tip, 0.95, 0.15)


def circle(centre, radius, sides=32):
    a = np.arange(sides) * math.tau / sides
    return centre + radius * np.column_stack((np.cos(a), np.sin(a)))


def rose(face, x, z, radius):
    centre = np.array([x, z])
    outer = circle(centre, radius, 72)
    face.cuts.append(Polygon(outer))
    previous = 0
    for r, depth, material in (
        (0.97, 0.18, "carving"),
        (0.94, 0.07, "sandstone"),
        (0.91, 0.16, "carving"),
        (0.89, -0.42, "sandstone"),
    ):
        inner = circle(centre, radius * r, 72)
        face.strip(outer, inner, previous, depth, material)
        outer, previous = inner, depth
    face.fill(Polygon(inner), "leaded", -0.42, (x - radius, z - radius, 2 * radius, 2 * radius))

    def bead(outline, middle, scale):
        # A bevel with a recessed inside edge gives each stone ring a rounded lip.
        front = middle + (outline - middle) * scale
        face.strip(outline, front, -0.09, 0.02, "carving")
        face.strip(front, middle + (front - middle) * scale, 0.02, -0.20, "sandstone")

    bead(circle(centre, 0.70), centre, 0.92)
    for i in range(12):
        a = i * math.tau / 12
        radial = np.array([math.cos(a), math.sin(a)])
        mid = centre + 2.42 * radial
        bead(circle(mid, 0.66, 24), mid, 0.936)
        t = np.arange(36) * math.tau / 36
        r = (0.52 + 0.073 * np.cos(5 * (t - a)))[:, None]
        bead(mid + r * np.column_stack((np.cos(t), np.sin(t))), mid, 0.957)
        direction = np.array([math.cos(a + math.pi / 12), math.sin(a + math.pi / 12)])
        rod(
            face.mesh,
            *face.lift([centre + 0.65 * direction, centre + 2.42 * direction], -0.085),
            0.063,
            "carving",
            6,
        )


def west_front(face, x, width):
    rose(face, x, 17.65, 3.50)
    for sign in (-1, 1):
        face.ledge(x + sign * 3.75, 13.87, 0.14, 7.56, 0.14, "sandstone")
    for h in (13.87, 21.28):
        section(face, x, 7.64, h, 0.16, "sandstone")
    for i, h in enumerate((1.85, 4.4, 6.65, 4.4, 1.85)):
        lancet(face, x + 1.48 * (i - 2), 22.05, 1.16, h, 0, "shadow" if i == 2 else BRICK)
    gable(face, x, 21.82, width / 2, 8.35)
    face.bands.append((21.32, 21.85, "frieze"))

    # The portal stands proud of the brick front. Cut the entire gabled stone surround,
    # then step the archivolts in to the tympanum and rectangular wooden leaves.
    base = 2.03
    surround = np.array([[x - 3.10, base], [x + 3.10, base], [x + 3.10, 6.62], [x, 13.38], [x - 3.10, 6.62]])
    outer = arch(x, base, 5.87, 8.35, "pointed")
    face.cuts.append(Polygon(surround))
    face.strip(surround, surround, 0, 0.92, "sandstone")
    face.fill(Polygon(surround).difference(Polygon(outer)), "portal", 0.92)
    for k in range(5):
        d = 0.92 - k * 0.23
        inner = arch(x, base, 5.87 - (k + 1) * 0.52, 8.35 - (k + 1) * 0.48, "pointed")
        face.strip(outer, inner, d, d + 0.07, "portal" if k % 2 == 0 else "carving")
        face.strip(inner, inner, d + 0.07, d - 0.23, "sandstone")
        for sign in (-1, 1):
            stem = face.lift([x + sign * np.ptp(inner[:, 0]) / 2, base], d)
            lathe(
                face.mesh,
                *stem[:2],
                [(base, 0.14), (base + 0.27, 0.15), (base + 0.38, 0.10), (5.38, 0.10), (5.48, 0.16), (5.59, 0.16)],
                "shaft",
                8,
            )
        outer = inner
    opening = Polygon(outer)
    door = opening.intersection(box(x - 2, base, x + 2, 5.46))
    face.fill(door, "oak", -0.23, (x - np.ptp(outer[:, 0]) / 2, base, np.ptp(outer[:, 0]), 3.43))
    panel = opening.difference(door)
    left, bottom, right, top = panel.bounds
    face.fill(panel, "tympanum", -0.23, (left, bottom, right - left, top - bottom))
    face.ledge(x, 5.44, np.ptp(outer[:, 0]), 0.24, 0.05, "portal")
    centre = np.array([x, 11.31])
    face.strip(circle(centre, 0.58), circle(centre, 0.50), 0.93, 1.03, "carving")
    face.fill(Polygon(circle(centre, 0.50)), "medallion", 1.01, (x - 0.50, 10.81, 1, 1))
    # Leaf bosses catch the light along the carved outer order and gable rakes.
    crown = arch(x, base, 5.84, 8.35, "pointed")[2:]
    for a, b in pairwise(crown):
        for t in (0.20, 0.65):
            p = face.lift(a + (b - a) * t, 0.955)
            lathe(face.mesh, *p[:2], [(p[2] - 0.07, 0.035), (p[2], 0.089), (p[2] + 0.08, 0.04)], "carving", 5)
    for sign in (-1, 1):
        niche = x + sign * 3.76
        lancet(face, niche, base, 1.03, 4.13, 0, "shadow")
        for edge in (-0.56, 0.56):
            p = face.lift([niche + edge, base], 0.14)
            lathe(
                face.mesh,
                *p[:2],
                [(base, 0.11), (base + 0.27, 0.14), (base + 0.40, 0.08), (5.19, 0.08), (5.31, 0.14)],
                "portal",
                7,
            )
        face.relief(
            [
                [niche - 0.65, 5.40],
                [niche, 6.85],
                [niche + 0.65, 5.40],
                [niche + 0.50, 5.31],
                [niche, 6.38],
                [niche - 0.50, 5.31],
            ],
            0.30,
            "portal",
        )
        face.ledge(niche, base + 0.23, 1.14, 0.26, 0.38, "portal")
        figure(face.mesh, face.lift([niche, base + 0.49], 0.13), 1.05, 0, "carving")
        pinnacle(face.mesh, *face.lift([niche, 6.09], 0.23), 2.05, 0.31)
        rod(face.mesh, *face.lift([[x + sign * 3.12, 6.63], [x, 13.40]], 0.93), 0.105, "portal", 6)
        for t in np.linspace(0.10, 0.90, 7):
            p = face.lift([x + sign * 3.10 * (1 - t), 6.63 + 6.77 * t], 0.86)
            lathe(face.mesh, *p[:2], [(p[2], 0.07), (p[2] + 0.23, 0.16), (p[2] + 0.36, 0.06)], "carving", 5)


def tower_wall(face, x, width, outer):
    if outer:
        lancet(face, x, 6.28, 1.92, 8.67)
        lancet(face, x, 16.0, 1.56, 4.68)
        for sign in (-1, 1):
            buttress(face, x + sign * (width / 2 - 0.45), 0.98, 1.75, 37.95)
    for k in (-1, 0, 1):
        lancet(face, x + k * 1.52, 22.64, 1.22, 6.96, 0, "leaded" if k == 0 else BRICK)
    for sign in (-1, 1):
        cx = x + sign * 1.14
        w, z, h = 2.04, 30.96, 6.50
        lancet(face, cx, z, w, h, 0, "shadow", 0.15)
        # Separate inclined slats leave dark gaps to the inset bell chamber.
        clear = Polygon(arch(cx, z + 0.15, w - 0.30, h - 0.30, "pointed"))
        for level in np.arange(z + 0.27, z + h - 0.3, 0.29):
            row = clear.intersection(box(cx - w, level, cx + w, level + 0.13))
            if row.is_empty:
                continue
            l, _, r, _ = row.bounds
            face.mesh.face(
                [
                    *face.lift([[l, level], [r, level]], -0.04),
                    *face.lift([[r, level + 0.13], [l, level + 0.13]], -0.18),
                ],
                "shutter",
            )
    clock_gable(face, x, width, face.shape.bounds[3])
    for z in (5.86, 15.54, 21.87, 30.23, 37.81):
        # The back and inner faces begin on the nave or aisle roof.
        if z > face.shape.bounds[1] + 0.5:
            section(face, x, width + 0.12, z, 0.17, "flashing")
    face.bands.extend([(21.32, 21.85, "frieze"), (29.76, 30.24, "frieze")])


def decorate(face, index, kind, ring, ident):
    # IPR building 104243 includes the four-sided proxy roofs and a solid crossing
    # lantern. The authored crowns and open lantern replace those faces entirely.
    if 74 <= index <= 77 or 83 <= index <= 86 or index >= 104:
        return
    if kind == 1:
        face.finish(SLATE if index not in (94, 99) else "flashing")
        return
    a, low, b, high = face.shape.bounds
    x, w = (a + b) / 2, b - a
    if index in (78, 79, 80, 81, 87, 89, 91, 92):
        tower_wall(face, x, w, index in (78, 79, 87, 92))
    elif index == 49:
        west_front(face, x, w)
    elif index in (48, 52):
        # Buttresses divide four bays on each side of the nave.
        for i in range(4):
            cx = a + w * (i + 0.5) / 4
            lancet(face, cx, 4.05, 3.38, 10.22, 3)
        for cx in np.linspace(a, b, 5)[1:-1]:
            buttress(face, cx, 1.28, 1.86, 15.45)
    elif index in (46, 54):
        lancet(face, x, 4.35, 6.55, 15.72, 4, "leaded", 0.22)
        for i in (-1, 0, 1):
            lancet(face, x + i * 1.70, 22.33, 1.24, 5.70 - 2.0 * abs(i), 0, BRICK)
        for sign in (-1, 1):
            buttress(face, x + sign * (w / 2 - 0.54), 1.24, 1.74, 22.12)
        gable(face, x, 21.80, w / 2, 8.53)
    elif index in (35, 36, 37, 38, 39):
        # In the long choir bays the sacristy roofs rise in front of the western half.
        cx = face.flat(np.array([[46.55, ring[:, 1].mean(), 0]]))[0, 0] if index in (35, 39) else x
        lancet(face, cx, 5.95, min(3.10, w * 0.78), 14.33, 2)
        buttress(face, a + 0.11, 0.75, 1.38, 21.40)
    elif index in (32, 42):
        lancet(face, x, 9.12, 2.54, 5.87, 2)
    elif index in (62, 63, 64, 70, 71, 72):
        n = 3 if w > 7 else 1
        for i in range(n):
            lancet(face, a + w * (i + 0.5) / n, 2.62, min(1.59, w / n * 0.62), 4.98, 2)
    elif index in (96, 101):
        lancet(face, x, 1.11, 1.60, 4.0, 0, "oak")
    if high - low > 3:
        face.bands.append((-3.2, 2.04, "basement"))
    if index in (32, 42, 46, 48, 52, 54) or 35 <= index <= 39:
        eave = 21.80 if index in (46, 54) or 35 <= index <= 39 else high
        face.bands.append((eave - 0.68, eave - 0.15, "frieze"))
        section(face, x, w + 0.07, eave - 0.14, 0.13, "sandstone")
    face.finish(BRICK)


def clock_gable(face, x, width, base):
    # Each clock sits in a separate triangular gable in front of the octagonal spire.
    peak = base + 5.25
    outline = np.array(
        [
            [x - width / 2, base - 0.05],
            [x + width / 2, base - 0.05],
            [x + width / 2, base + 0.24],
            [x, peak],
            [x - width / 2, base + 0.24],
        ]
    )
    wall = Plane(face.mesh, face.lift(outline, 0.015))
    wall.finish(BRICK)
    # From the sides the rakes are little pitched roofs, not paper-thin triangles.
    for a, b in pairwise(outline[2:]):
        face.mesh.face([*face.lift([a, b], -2.6), *face.lift([b, a], 0.015)], "flashing")
        rod(face.mesh, *face.lift([a, b], 0.04), 0.115, "sandstone", 5)
    cz, r = base + 1.53, 1.18
    theta = np.arange(48) * math.tau / 48
    circle = np.column_stack((np.cos(theta), np.sin(theta)))
    centre = np.array([x, cz])
    face.strip(centre + circle * (r + 0.10), centre + circle * r, 0.04, 0.16, "carving")
    face.fill(Polygon(centre + circle * r), "dial", 0.15, (x - r, cz - r, r * 2, r * 2))
    pinnacle(face.mesh, *face.lift([x, peak], 0.025), 0.72, 0.13)


def spire(mesh, x, y):
    centre = np.array([x, y])
    angles = np.arange(8) * math.tau / 8 + math.pi / 8
    angular = np.column_stack((np.cos(angles), np.sin(angles)))
    for (lo, r), (hi, s) in pairwise([(37.78, 3.54), (42.70, 2.77), (59.63, 0.105)]):
        lower, upper = centre + r * angular, centre + s * angular
        for i, j in zip(range(8), np.roll(np.arange(8), -1)):
            pts = np.array([at(lower[i], lo), at(lower[j], lo), at(upper[j], hi), at(upper[i], hi)])
            plane = Plane(mesh, pts)
            if lo > 40 and i % 2 == 1:
                a, z, b, h = plane.shape.bounds
                u = (a + b) / 2
                plane.opening(
                    u,
                    z + (h - z) * 0.26,
                    0.55,
                    2.05,
                    style="pointed",
                    frame=0.08,
                    infill="shadow",
                    trim="sandstone",
                    depth=0.19,
                )
            plane.finish("steeple")
            rod(mesh, pts[0], pts[3], 0.073 if lo > 40 else 0.10, "sandstone", 5)
    for sx in (-1, 1):
        for sy in (-1, 1):
            pinnacle(mesh, x + sx * 3.0, y + sy * 2.99, 37.75, 4.35, 0.32)
    finial(mesh, x, y, 59.58, 0.95, True)


def crossing_lantern(mesh):
    x, y = 28.9, 0
    lathe(mesh, x, y, [(27.7, 1.66), (30.75, 1.66), (30.97, 1.46), (31.17, 1.54)], "copper", 8)
    for theta in np.arange(8) * math.tau / 8:
        px, py = x + 1.33 * math.cos(theta), y + 1.33 * math.sin(theta)
        lathe(mesh, px, py, [(31.14, 0.20), (31.42, 0.15), (34.67, 0.105), (34.99, 0.23)], "copper", 6)
    lathe(mesh, x, y, [(32.55, 0.38), (32.64, 0.52), (33.40, 0.26), (33.44, 0.14)], "iron", 10)
    lathe(mesh, x, y, [(34.84, 1.56), (35.14, 1.69), (35.64, 1.22), (43.98, 0.09)], "copper", 8)
    finial(mesh, x, y, 43.92, 1.79, True)


def side_porch(mesh, sign):
    # Diagonal porches in front of the transepts, missing from the survey solid.
    # The outer threshold and the two bevelled cheeks follow the OSM ground plan.
    plan = np.array(
        [
            [24.47, 10.73],
            [24.47, 15.92],
            [21.60, 16.33],
            [20.65, 17.22],
            [18.88, 19.77],
            [15.35, 16.34],
            [18.70, 13.43],
            [18.14, 10.76],
        ]
    )
    plan[:, 1] *= sign
    if sign < 0:
        plan = plan[::-1]
    apex = at((21.55, sign * 13.85), 11.12)
    for a, b in edges(plan):
        ring = np.array([at(a, -1.3), at(b, -1.3), at(b, 6.41), at(a, 6.41)])
        face = Plane(mesh, ring)
        left, _, right, _ = face.shape.bounds
        cx, w = (left + right) / 2, right - left
        if min(abs(a[1]), abs(b[1])) > 16 and w > 4:
            lancet(face, cx, 0.77, 2.24, 4.22, 0, "oak", 0.20)
        elif w > 2.65:
            lancet(face, cx, 2.10, 1.10, 2.83)
        face.bands.append((-2, 1.15, "basement"))
        face.finish(BRICK)
        roof = Plane(mesh, np.array([at(a, 6.41), at(b, 6.41), apex]))
        roof.finish(SLATE)
    return [plan.tolist()]


def finish(mesh):
    spire(mesh, -0.04, 7.82)
    spire(mesh, 0.38, -7.91)
    crossing_lantern(mesh)
    porches = [side_porch(mesh, side) for side in (-1, 1)]
    # The OSM footprint includes the west flight. Nineteen treads meet a level
    # landing between the flanking piers and the recessed portal.
    steps = {
        "start": -12.06,
        "end": -2.89,
        "halfWidth": 4.57,
        "base": -1.02,
        "tread": 0.34,
        "rise": 0.16,
        "count": 19,
    }
    half = steps["halfWidth"]
    for i in range(steps["count"]):
        x = steps["start"] + i * steps["tread"]
        z = steps["base"] + (i + 1) * steps["rise"]
        end = steps["end"] if i + 1 == steps["count"] else x + steps["tread"]
        joints = [-half, *np.arange(-half + 1.12 + (i % 2) * 0.75, half - 0.1, 1.75), half]
        for left, right in pairwise(joints):
            right -= 0.009
            mesh.box(x, left, end, right, -1.75, z - 0.032, "granite")
            # Chamfer the front edge so each nosing catches light from the square.
            mesh.face(
                [(x, left, z - 0.032), (x + 0.032, left, z), (x + 0.032, right, z), (x, right, z - 0.032)],
                "edge-stone",
            )
            mesh.face([(x + 0.032, left, z), (end, left, z), (end, right, z), (x + 0.032, right, z)], "granite")
    # Slate dormers on the side aisles, with little copper hoods.
    for side in (-1, 1):
        for x in (6.2, 11.2, 16.3, 21.2, 36.8):
            y = side * (9.6 if x < 32 else 9.95)
            z = 16.30 if x < 32 else 16.48
            pts = np.array([[x - 0.43, y, z], [x + 0.43, y, z], [x, y, z + 1.04]])
            if side > 0:
                pts = pts[::-1]
            face = Plane(mesh, pts)
            face.finish("shadow")
            top = np.array([x, y - side * 0.91, z + 1.2])
            for i, j in ((0, 1), (1, 2), (2, 0)):
                roof = Plane(mesh, np.array([pts[j], pts[i], top]))
                roof.finish("copper")
    tread_plan = list(box(steps["start"], -half, steps["end"], half).exterior.coords)[:-1]
    # Close the door at the back of the landing. The map collision grid rounds
    # to cells, so let the threshold overlap the last slab.
    threshold = list(box(steps["end"] - 0.48, -half, steps["end"] + 0.70, half).exterior.coords)[:-1]
    return {"entranceSteps": steps, "walkingFloor": {"pavement": [[tread_plan]], "walls": [*porches, [threshold]]}}
