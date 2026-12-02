"""Bazilika sv. Petra a Pavla. +X follows the nave from the twin towers to the choir."""

if __name__ == "__main__":
    import json

    from build import build
    from craft import square_crs

import math
from itertools import pairwise

import numpy as np
from shapely import union_all
from shapely.geometry import Polygon, box

from cathedral import pinnacle
from craft import at, edges, finial, lathe, rod
from masonry import Plane, arch
from statuary import figure
from vysehrad_materials import ASHLAR, LIME, SLATE, textures

__all__ = ["SITE", "COPYRIGHT", "decorate", "finish", "textures"]
SITE = ("vysehrad", "Bazilika svatého Petra a Pavla", "7-2", [121789],
        (-3440.04, 532.125), math.degrees(math.atan2(-0.9, 15.69)), 227.0)
COPYRIGHT = ("Survey © IPR Praha, CC BY 4.0. Door panels and tympana adapted from photographs "
             "by Ludek, CC BY-SA 3.0. Model and atlas CC BY-SA 4.0.")


def lancet(face, x, z, width, height, lights=2, material="glass", frame=0.15):
    return face.opening(x, z, width, height, style="pointed", lights=lights, infill=material,
                        trim="carving", frame=frame, depth=0.38)


def foil(face, x, z, radius, depth=-0.08, lobes=4):
    a = np.arange(24) * math.tau / 24
    centre = np.array([x, z])
    ring = ((1 + 0.16 * np.cos(lobes * a)) * radius)[:, None] * np.column_stack((np.cos(a), np.sin(a)))
    face.strip(centre + ring, centre + ring * 0.75, depth, depth + 0.06, "carving")


def portal(face, x, panel):
    centre = panel == "judgment"
    z = 0.39
    w, h = (5.66, 6.90) if centre else (4.38, 5.86)
    outer = arch(x, z, w, h, "pointed")
    face.cuts.append(Polygon(outer))
    # Four concentric stone orders. The innermost arch, door and lintel
    # stand at different depths and remain legible on a grazing approach.
    depth = 0
    for i in range(4):
        width = w * (1 - 0.085 * (i + 1))
        height = h - (i + 1) * 0.20
        inner = arch(x, z, width, height, "pointed")
        face.strip(outer, inner, depth, depth + 0.10, "carving")
        face.strip(inner, inner, depth + 0.10, depth - 0.175, "sandstone")
        for sign in (-1, 1):
            px, py, _ = face.lift([x + sign * (width / 2 + 0.04), z], depth + 0.03)
            shaft = h * 0.46
            lathe(face.mesh, px, py, [(z, 0.13), (0.62, 0.16), (0.8, 0.10),
                                     (shaft, 0.10), (shaft + 0.14, 0.16), (shaft + 0.23, 0.14)], "carving", 7)
        outer, depth = inner, depth - 0.175
    opening = Polygon(inner)
    lintel = z + h * 0.475
    door_width = width * 0.87
    doors = box(x - door_width / 2, z, x + door_width / 2, lintel)
    face.fill(opening.difference(doors), "carving", depth)
    # A slim bevel around the timber brings out the step behind the carved stone.
    frame = arch(x, z, door_width, lintel - z, "square")
    face.strip(frame, frame, depth, depth - 0.17, "edge")
    for side in (-1, 1):
        cx = x + side * door_width / 4
        leaf = box(cx - door_width / 4, z, cx + door_width / 4, lintel)
        left = cx - door_width / 4 if centre else x - door_width / 2
        span = door_width / 2 if centre else door_width
        face.fill(leaf, "heraldry" if centre else "diamonds", depth - 0.17, (left, z, span, lintel - z))
        face.ledge(cx - side * (door_width / 4 - 0.035), z, 0.055, lintel - z, depth - 0.13, "iron")
    carving = opening.intersection(box(x - w, lintel + 0.22, x + w, z + h))
    a, b, c, d = carving.bounds
    face.fill(carving, panel, depth + 0.018, (a, b, c - a, d - b))
    face.ledge(x, lintel - 0.01, width + 0.12, 0.23, depth + 0.18, "carving")
    # Two shallow entrance treads meet the forecourt.
    for i in range(2):
        face.ledge(x, -0.02 + i * 0.18, w + 0.24 - i * 0.12, 0.22, 0.62 - i * 0.32, "plinth")


def offset_pier(face, x, width, levels):
    """Projecting masonry with sloping weatherings between successive setbacks."""
    left, right = x - width / 2, x + width / 2
    for (lo, d0), (hi, d1) in pairwise(levels):
        a, b = face.lift([[left, lo], [right, lo]], d0)
        c, d = face.lift([[right, hi], [left, hi]], d1)
        p, q, r, s = face.lift([[left, lo], [right, lo], [right, hi], [left, hi]], -0.03)
        for pts in ([a, b, c, d], [p, a, d, s], [b, q, r, c]):
            Plane(face.mesh, np.array(pts)).finish(ASHLAR if d0 == d1 else "sandstone")


def west_front(face, x, width):
    portal(face, x, "judgment")
    lancet(face, x, 8.00, 4.65, 8.00, 4, frame=0.21)
    foil(face, x, 14.14, 0.64)
    for sign in (-1, 1):
        foil(face, x + sign * 0.66, 13.42, 0.32, lobes=3)
        # Mosaic medallions flanking the west window.
        centre = np.array([x + sign * 3.03, 15.18])
        angles = np.arange(20) * math.tau / 20
        circle = np.column_stack((np.cos(angles), np.sin(angles)))
        face.strip(centre + circle * 0.61, centre + circle * 0.49, 0, 0.11, "carving")
        face.fill(Polygon(centre + circle * 0.49), "medallion", 0.05,
                  (centre[0] - 0.49, centre[1] - 0.49, 0.98, 0.98))
        foil(face, *centre, 0.65, 0.055)
        shield = x + sign * 3.26
        face.relief([(shield - 0.34, 6.78), (shield + 0.34, 6.78), (shield + 0.29, 6.26),
                     (shield, 6.02), (shield - 0.29, 6.26)], 0.10, "carving")
    for z in (7.18, 16.94):
        face.ledge(x, z, width + 0.06, 0.24, 0.20, "carving")
    # Five canopied niches follow the west gable's pitch.
    for i in range(-2, 3):
        cx = x + 1.52 * i
        base = 17.30
        height = 7.30 - abs(i) * 1.45
        lancet(face, cx, base, 1.38, height, 0, "shadow", 0.12)
        figure(face.mesh, face.lift([cx, base + 0.38], -0.16), 0.85 + (2 - abs(i)) * 0.11, i, "sandstone")
        face.ledge(cx, base + 0.15, 1.18, 0.20, 0.19, "carving")
    # The stone gable stands proud of the roof and carries crockets up both rakes.
    a, _, b, peak = face.shape.bounds
    for edge in (a, b):
        p = np.array([edge, peak - 7.56])
        q = np.array([x, peak + 0.43])
        rod(face.mesh, *face.lift([p, q], 0.13), 0.16, "carving", 6)
        for t in np.linspace(0.08, 0.92, 9):
            point = face.lift(p * (1 - t) + q * t, 0.13)
            lathe(face.mesh, *point[:2], [(point[2], 0.075), (point[2] + 0.19, 0.16),
                                          (point[2] + 0.35, 0.05)], "cap", 5)
    pinnacle(face.mesh, *face.lift([x, peak + 0.22], 0.08), 1.40, 0.22)


def belfry(face, x, width, index):
    west = index in (31, 44)
    if west:
        portal(face, x, "omega" if index == 31 else "alpha")
        lancet(face, x, 6.75, 0.82, 2.45, 0)
        lancet(face, x, 11.10, 1.12, 4.36, 0)
    # The west and flank piers slim to engaged shafts near the belfry.
    if west or index in (32, 43):
        for sign in (-1, 1):
            offset_pier(face, x + sign * (width / 2 - 0.42), 0.90,
                        [(-0.4, 0.86), (9.63, 0.86), (10.02, 0.62), (16.71, 0.62),
                         (17.18, 0.38), (27.35, 0.38), (27.75, 0.05)])
    for z in (9.72, 16.82, 27.53, 36.88):
        if face.shape.covers(box(x - 0.02, z, x + 0.02, z + 0.14)):
            face.ledge(x, z, width + 0.08, 0.24, 0.23, "edge")
            face.ledge(x, z + 0.23, width + 0.14, 0.14, 0.34, "sandstone")
    for k in (-1, 0, 1):
        lancet(face, x + k * 1.49, 18.18, 1.48, 8.11, 0, "glass" if k == 0 else ASHLAR)
    for k in (-1, 1):
        cx = x + k * 1.38
        outer = arch(cx, 28.60, 2.58, 7.56, "pointed")
        clear = arch(cx, 28.79, 2.14, 7.05, "pointed")
        face.cuts.append(Polygon(outer))
        face.strip(outer, clear, 0.0, 0.075, "carving")
        face.strip(clear, clear, 0.075, -0.23, "edge")
        # Narrow paired lights under a blind pointed head. Stone between the
        # lights hides most of the bell frame from the forecourt.
        lights = []
        for sign in (-1, 1):
            mid = cx + sign * 0.46
            light = arch(mid, 28.95, 0.75, 5.38, "pointed")
            lights.append(Polygon(light))
            face.strip(light, light, -0.23, -0.70, "edge")
            face.relief(arch(mid, 31.23, 0.76, 0.12, "square"), -0.26, "cap", -0.40)
        face.fill(Polygon(clear).difference(union_all(lights)), "sandstone", -0.23)
        foil(face, cx, 34.99, 0.34, -0.18)



def roof(face):
    # The borders follow the eaves and ridge, including the facets of the apse.
    a, b, c, d = face.shape.bounds
    width = 3.85
    phase = np.dot(face.right, face.origin)
    base = (18.40 - face.origin[2]) / face.up[2]
    height = (28.18 - 18.40) / face.up[2]
    for i in range(math.floor((a + phase) / width), math.ceil((c + phase) / width)):
        left = i * width - phase
        strip = face.shape.intersection(box(left, b - 1, left + width, d + 1))
        # Clip UVs at the tile ends where the survey roof is slightly twisted.
        for bottom, top, tex in ((b - 1, base, SLATE), (base, base + height, "roof-border"),
                                 (base + height, d + 1, SLATE)):
            if top <= bottom:
                continue
            piece = strip.intersection(box(left, bottom, left + width, top))
            if tex == SLATE:
                face.textured(piece, SLATE)
            else:
                face.fill(piece, tex, uvbox=(left, base, width, height))


def decorate(face, index, kind, ring, ident):
    # Replace IPR's solid square-pyramid spires and solid ridge turret.
    if 26 <= index <= 29 or 36 <= index <= 39 or index >= 67:
        return
    if kind == 1:
        if index in (0, 1, 2, 3, 4, 8, 9):
            roof(face)
        else:
            face.finish(SLATE)
        return
    a, low, b, high = face.shape.bounds
    x, width = (a + b) / 2, b - a
    if high - low < 0.1:
        return
    tower = index in (30, 31, 32, 34, 40, 42, 43, 44)
    stone = tower or index == 21 or 46 < index < 55
    if index == 21:
        west_front(face, x, width)
    elif tower:
        belfry(face, x, width, index)
    elif index in (19, 22):
        # Five northern chapel bays before the sacristy and six to the south,
        # including the Šancovská chapel. The aisle walls have no buttresses.
        count = 5 if index == 19 else 6
        for i in range(count):
            cx = a + width * (i + 0.5) / count
            lancet(face, cx, 2.40, 2.84, 6.95, 2)
            foil(face, cx, 8.28, 0.29)
            face.ledge(cx, 2.28, 3.10, 0.14, 0.21, "sandstone")
        face.ledge(x, high - 0.63, width, 0.18, 0.18, "sandstone")
    elif index in (13, 14, 15, 16, 24):
        lancet(face, x, 3.82, min(width * 0.66, 3.13), 11.68, 2)
        offset_pier(face, a + 0.16, 0.88, [(-0.4, 1.25), (5.60, 1.25), (6.02, 0.98),
                                             (11.89, 0.98), (12.34, 0.75), (16.87, 0.75), (17.44, 0.04)])
        face.ledge(x, 18.0, width + 0.06, 0.25, 0.18, "carving")
    elif index in (17, 18):
        for i in (-1, 1):
            for z in (1.85, 6.75):
                lancet(face, x + i * width * 0.21, z, 1.13, 2.61, 0)
    elif index == 23:
        lancet(face, x, 2.35, 2.87, 7.01, 2)
        for i in (-1, 0, 1):
            lancet(face, x + i * 1.34, 10.02, 1.03, 1.90, 0, LIME)
    elif index in (47, 48, 52, 53):
        for z in (3.15, 8.8, 11.9):
            lancet(face, x, z, 0.68, 1.67, 0)
    elif 61 <= index <= 65:
        lancet(face, x, 4.10, 0.62, 2.19, 0)
    if low < 1:
        face.bands.append((-1.5, 1.06, "plinth"))
        for p, q in edges(ring):
            if max(p[2], q[2]) < 0.8 and np.linalg.norm(q[:2] - p[:2]) > 0.05:
                face.mesh.face([at(p[:2], -1.4), at(q[:2], -1.4), q, p], "plinth")
    face.finish(ASHLAR if stone else LIME)


def crown(mesh, cx, cy):
    centre = np.array([cx, cy])
    angles = np.arange(8) * math.tau / 8 + math.pi / 8
    spokes = np.column_stack((np.cos(angles), np.sin(angles)))
    # An octagonal stone tent in three stages. Both surfaces of each pierced
    # panel and the full depth of every opening are drawn.
    levels = [(37.53, 3.80), (43.84, 2.85), (49.67, 1.88), (54.54, 1.05)]
    for (lo, r), (hi, s) in pairwise(levels):
        for u, v in edges(spokes):
            lower = [centre + r * p for p in (u, v)]
            upper = [centre + s * p for p in (u, v)]
            outline = np.array([at(lower[0], lo), at(lower[1], lo), at(upper[1], hi), at(upper[0], hi)])
            face = Plane(mesh, outline)
            a, z0, b, z1 = face.shape.bounds
            x = (a + b) / 2
            span = b - a
            opening = arch(x, z0 + 0.68, span * 0.49, z1 - z0 - 1.24, "pointed")
            opening[:, 0] = x + (opening[:, 0] - x) * (1 - (1 - s / r) * (opening[:, 1] - z0) / (z1 - z0))
            face.cuts.append(Polygon(opening))
            face.finish("crown")
            thickness = min(0.47, s * 0.27)
            face.strip(opening, opening, 0, -thickness, "edge")
            interior = Plane(mesh, outline[::-1] - face.normal * thickness, [face.lift(opening, -thickness)])
            interior.finish("crown")
            # Continuous arrises, a moulded band between the lancet tiers, and crockets.
            rod(mesh, at(lower[0], lo), at(upper[0], hi), max(0.10, r * 0.078), "cap", 7)
            rod(mesh, at(lower[0], lo + 0.17), at(lower[1], lo + 0.17), max(0.09, r * 0.053), "cap", 6)
            for t in (0.25, 0.52, 0.78):
                p = (1 - t) * lower[0] + t * upper[0]
                z = lo + t * (hi - lo)
                bud = max(0.13, (r * (1 - t) + s * t) * 0.12)
                tip = p + u * bud * 0.96
                rod(mesh, at(p, z), at(tip, z + bud), bud * 0.60, "crown", 5)
                lathe(mesh, *tip, [(z + bud * 0.57, bud * 0.60), (z + bud * 1.3, bud * 0.95),
                                   (z + bud * 2.0, bud * 0.19)], "cap", 5)
    lathe(mesh, cx, cy, [(54.50, 1.05), (55.0, 0.99), (58.20, 0.42), (58.37, 0.55),
                         (58.61, 0.29), (59.05, 0.24), (59.27, 0.43), (59.50, 0.27),
                         (59.73, 0.23), (60.56, 0.08)], "crown", 8)
    for u in spokes[::2]:
        head = centre + u * 0.53
        rod(mesh, at(centre, 59.13), at(head, 59.52), 0.15, "cap", 6)
        lathe(mesh, *head, [(59.33, 0.12), (59.55, 0.20), (59.82, 0.07)], "crown", 6)
    # Pylons frame the pierced tent at its four corners.
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = cx + sx * 3.34, cy + sy * 3.01
            mesh.box(x - 0.46, y - 0.46, x + 0.46, y + 0.46, 37.2, 39.11, "crown")
            lathe(mesh, x, y, [(39.10, 0.58), (39.65, 0.56), (39.82, 0.64), (40.04, 0.48),
                                 (42.95, 0.12), (43.21, 0.24), (43.68, 0.04)], "crown", 6)
    mesh.box(cx - 4.08, cy - 3.73, cx + 4.08, cy + 3.73, 37.12, 37.55, "edge")
    mesh.box(cx - 3.84, cy - 3.51, cx + 3.84, cy + 3.51, 28.27, 28.58, "shadow")
    mesh.box(cx - 0.16, cy - 3.61, cx + 0.16, cy + 3.61, 33.25, 33.56, "shadow")
    lathe(mesh, cx, cy, [(31.48, 0.78), (31.67, 0.72), (32.06, 0.48),
                         (32.75, 0.36), (32.91, 0.18), (33.29, 0.11)], "copper", 12)


def turret(mesh):
    # The Sanctus bell sits above the hip of the choir roof, clear of the ridge.
    x, y = 46.0, 0.03
    lathe(mesh, x, y, [(24.98, 1.32), (28.01, 1.30), (28.54, 1.06), (29.08, 1.23)], "lead", 8)
    for a in np.arange(8) * math.tau / 8:
        px, py = x + 1.04 * math.cos(a), y + 1.04 * math.sin(a)
        lathe(mesh, px, py, [(29.06, 0.16), (29.36, 0.12), (32.22, 0.10), (32.56, 0.17)], "copper", 6)
    lathe(mesh, x, y, [(30.25, 0.40), (30.45, 0.33), (30.95, 0.20), (31.79, 0.09)], "iron", 8)
    lathe(mesh, x, y, [(32.36, 1.27), (32.66, 1.34), (33.30, 0.97), (40.56, 0.07)], "copper", 8)
    finial(mesh, x, y, 40.54, 1.46, True)


def dormer(mesh, x, side, main):
    # Hipped copper lucarnes on the ridge slope, low wedge-shaped vents over the aisles.
    y = side * (4.38 if main else 12.22)
    z = (20.36 if side < 0 else 20.48) if main else 12.58
    w, h = (0.59, 2.06) if main else (0.46, 0.81)
    front = np.array([[x - w, y, z - 0.38], [x + w, y, z - 0.38], [x + w, y, z + h * 0.42],
                      [x, y, z + h], [x - w, y, z + h * 0.42]])
    if side > 0:
        front = front[::-1]
    wall = Plane(mesh, front)
    a, _, b, _ = wall.shape.bounds
    lancet(wall, (a + b) / 2, z + 0.04, w * 1.20, h * 0.65, 0, "shadow", 0.07)
    wall.finish("copper" if main else "lead")
    back = np.array([x, y - side * (1.90 if main else 1.32), z + h * 0.95])
    for p, q in edges(front):
        mesh.face([q, p, back], "copper" if main else "lead")
    if main:
        finial(mesh, x, y, z + h, 0.73)


def finish(mesh):
    crown(mesh, -0.04, -7.80)
    crown(mesh, -0.04, 7.98)
    turret(mesh)
    rod(mesh, (-3.38, 0.10, 27.81), (44.88, 0, 28.32), 0.093, "lead", 6)
    for side in (-1, 1):
        for x in (8, 19.5, 31.0, 42.2):
            dormer(mesh, x, side, True)
        for x in (8.3, 17.7, 27.4, 36.0):
            dormer(mesh, x, side, False)


if __name__ == "__main__":
    print(json.dumps(build(SITE, textures(), square_crs()), separators=(",", ":")))
