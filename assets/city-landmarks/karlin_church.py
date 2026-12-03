"""Saints Cyril and Methodius on Karlínské náměstí. Local +Y runs from the park to the choir."""

import math
from itertools import pairwise

if __name__ == "__main__":
    import json

    from build import build
    from craft import square_crs

import numpy as np
from craft import at, edges, finial, lathe, rect, rod
from karlin_church_materials import textures
from masonry import Plane, arch, plane_at
from shapely.geometry import Polygon, box
from statuary import figure

SITE = (
    "karlin-church",
    "Kostel svatých Cyrila a Metoděje",
    "6-1",
    [77328],
    (-1265.51, 3554.42),
    -161.1,
    186.6,
)
COPYRIGHT = "CityGML © IPR Praha, CC BY 4.0. Portal and tower plans © OpenStreetMap contributors. Three tympana adapted from ŠJů, Wikimedia Commons, CC BY 4.0. Exterior and materials: Streets of Prague."
STONE, SLATE, FRIEZE = "karlin-ashlar", "karlin-slates", "karlin-frieze"
LANDING = 1.36


def column(face, x, bottom, height, radius, depth, mat="sandstone"):
    p = face.lift([x, bottom], depth)
    cap = min(height * 0.15, radius * 2.4)
    lathe(
        face.mesh,
        *p[:2],
        [
            (bottom, 1.44 * radius),
            (bottom + cap * 0.36, 1.44 * radius),
            (bottom + cap * 0.68, radius),
            (bottom + height - cap, radius),
            (bottom + height - cap * 0.5, radius * 1.38),
            (bottom + height, radius * 1.54),
        ],
        mat,
        8,
    )


def circle(x, z, radius, segments=48):
    theta = np.arange(segments) * (math.tau / segments)
    return (x, z) + radius * np.column_stack((np.cos(theta), np.sin(theta)))


def bead(face, x, z, radius, thickness, depth, segments=32, mat="carving"):
    outside = circle(x, z, radius, segments)
    inside = circle(x, z, radius - thickness, segments)
    face.strip(outside, inside, depth, depth + 0.045, mat)
    face.strip(inside, inside, depth + 0.045, depth - 0.12, "sandstone")


def portal(face, x, tympanum):
    large = tympanum == "patrons"
    radius, spring, inner, rings = (4.72, 6.05, 1.75, 7) if large else (2.65, 5.18, 1.04, 4)
    bottom = LANDING - 0.1

    def outline(r):
        theta = np.linspace(0, math.pi, 49)
        crown = np.column_stack((x + r * np.cos(theta), spring + r * np.sin(theta)))
        return np.vstack(([x - r, bottom], [x + r, bottom], crown))

    outer = outline(radius)
    face.cuts.append(Polygon(outer))
    # Nested archivolts and shafts follow the splay in the mapped doorway.
    front, back = (0.65, -1.60) if large else (0.26, -1.12)
    face.strip(outer, outer, 0, front, "sandstone")
    step = (radius - inner) / rings
    for i in range(rings):
        r = radius - i * step
        d = front + (back - front) * i / rings
        d2 = front + (back - front) * (i + 1) / rings
        face.strip(outline(r), outline(r - 0.15 * step), d, d + 0.09, "pale")
        face.strip(
            outline(r - 0.15 * step),
            outline(r - 0.72 * step),
            d + 0.09,
            d + 0.025,
            "carving" if i % 2 else "sandstone",
        )
        face.strip(outline(r - 0.72 * step), outline(r - step), d + 0.025, d2, "recess")
        for side in (-1, 1):
            column(
                face,
                x + side * (r - step * 0.52),
                bottom,
                spring - bottom,
                step * 0.34,
                d + 0.12,
            )
        # Interlace and leaf carving follow the curve of individual stone orders.
        if i % 2:
            outer = outline(r - 0.15 * step)[2:]
            inner_edge = outline(r - 0.72 * step)[2:]
            for j in range(len(outer) - 1):
                u0, u1 = (j % 3) / 3, (j % 3 + 1) / 3
                pts = [outer[j], outer[j + 1], inner_edge[j + 1], inner_edge[j]]
                face.mesh.face(face.lift(pts, d + 0.102), "interlace", [(u0, 0), (u1, 0), (u1, 1), (u0, 1)])
    aperture = Polygon(outline(inner))
    face.fill(
        aperture.intersection(box(x - inner, bottom, x + inner, spring)),
        "door",
        back,
        (x - inner, bottom, 2 * inner, spring - bottom),
    )
    face.fill(
        aperture.intersection(box(x - inner, spring, x + inner, spring + inner)),
        tympanum,
        back,
        (x - inner, spring, 2 * inner, inner),
    )
    lintel = arch(x, spring - 0.12, 2 * inner + 0.19, 0.23, "square")
    face.relief(lintel, back + 0.27, "pale", back=back)


def rose(face, x):
    z, radius = 23.8, 4.86
    hole = circle(x, z, radius, 72)
    face.cuts.append(Polygon(hole))
    previous, d = hole, 0
    for r, depth, mat in [
        (4.76, 0.18, "carving"),
        (4.60, 0.14, "sandstone"),
        (4.48, 0.21, "pale"),
        (4.30, -0.04, "sandstone"),
        (4.06, -0.25, "carving"),
        (3.90, -0.54, "recess"),
    ]:
        nxt = circle(x, z, r, 72)
        face.strip(previous, nxt, d, depth, mat)
        previous, d = nxt, depth
    face.strip(previous, previous, d, -0.83, "sandstone")
    face.fill(Polygon(previous), "leaded", -0.83, (x - 3.90, z - 3.90, 7.8, 7.8))
    # Twelve radial lights with ringed oculi at their heads. The stone webs stand
    # proud of the glass, right down to the little cusps in the inner wheel.
    bead(face, x, z, 3.83, 0.13, -0.37, 60)
    bead(face, x, z, 0.88, 0.17, -0.30)
    for t in np.arange(12) * math.tau / 12:
        n = np.array([math.cos(t), math.sin(t)])
        side = np.array([-n[1], n[0]])
        p = (x, z) + 2.99 * n
        bead(face, *p, 0.75, 0.13, -0.38, 22)
        p = (x, z) + 1.64 * n
        a = np.arange(28) * math.tau / 28
        petal = np.outer(np.cos(a) * 0.37, side) + np.outer(np.sin(a) * 0.74, n)
        face.strip(p + 1.11 * petal, p + 0.89 * petal, -0.40, -0.35, "carving")
        end = (x, z) + 2.45 * n + 0.51 * side
        rod(
            face.mesh,
            face.lift((x, z) + 0.82 * n + 0.17 * side, -0.43),
            face.lift(end, -0.43),
            0.09,
            "carving",
            6,
        )


def gable_edge(face, x, half, base, peak):
    for sign in (-1, 1):
        a, b = np.array([x + sign * half, base]), np.array([x, peak])
        rod(face.mesh, face.lift(a, 0.08), face.lift(b, 0.08), 0.18, "trim", 6)
        for t in np.linspace(0.08, 0.94, max(3, int(half / 0.88))):
            p = a + (b - a) * t
            face.ledge(p[0], p[1] - 0.59, 0.33, 0.40, 0.19, "trim")


def front(face, index):
    lo, _, hi, top = face.shape.bounds
    x, w = (lo + hi) / 2, hi - lo
    if index == 15:
        portal(face, x, "patrons")
        rose(face, x)
        face.ledge(x, 11.42, w + 0.27, 0.31, 0.38, "sandstone")
        face.ledge(x, 11.72, w + 0.50, 0.18, 0.51, "carving")
        for i, cx in enumerate(np.linspace(lo + 1.50, hi - 1.50, 11)):
            face.opening(
                cx,
                12.07,
                1.30,
                3.12,
                style="round",
                infill="recess",
                frame=0.10,
                depth=0.32,
            )
            p = face.lift([cx, 12.10], -0.085)
            figure(face.mesh, p, 1.27, i, "carving")
        gable_edge(face, x, w / 2, 28, top)
        for cx in (lo + 0.30, hi - 0.30):
            face.ledge(cx, LANDING, 0.56, 26.50, 0.24, "trim")
    else:
        # The side entrances are pulled in towards the nave on the actual plan.
        cx = face.flat([[(-11.12 if index == 19 else 11.01), 0, 0]])[0, 0]
        portal(face, cx, "eden" if index == 19 else "annunciation")
        ridge_side = 1 if index == 19 else -1
        a, b = [x - ridge_side * w / 2, 13.82], [x + ridge_side * w / 2, 18.90]
        rod(face.mesh, face.lift(a, 0.12), face.lift(b, 0.12), 0.20, "trim", 6)
        for t in np.linspace(0.1, 0.94, 8):
            p = np.array(a) + (np.array(b) - a) * t
            face.ledge(p[0], p[1] - 0.56, 0.3, 0.38, 0.20, "trim")
    face.bands.append((-0.3, LANDING + 0.04, "plinth"))
    face.finish(STONE)


def side_bays(face, upper, count):
    lo, _, hi, top = face.shape.bounds
    width = (hi - lo) / count
    for i in range(count):
        x = lo + width * (i + 0.5)
        z, h, w = (20.1, 6.42, 3.05) if upper else (3.33, 8.85, 3.16)
        face.opening(
            x,
            z,
            w,
            h,
            style="round",
            infill="leaded",
            trim="sandstone",
            frame=0.24,
            depth=0.46,
        )
        # Bifora have two round-headed lights over a slender central shaft.
        column(face, x, z + 0.18, h - w * 0.58, 0.087, -0.29)
        for sign in (-1, 1):
            r = (w - 0.50) / 4
            head = (x + sign * r, z + h - 0.92 - r)
            arc = np.linspace(0, math.pi, 15)
            curve = np.column_stack((np.cos(arc), np.sin(arc)))
            face.strip(head + r * curve, head + (r - 0.10) * curve, -0.28, -0.26, "sandstone")
        face.ledge(x, z - 0.16, w + 0.26, 0.16, 0.22, "trim")
        if i:
            face.ledge(
                lo + width * i,
                19.1 if upper else 1.4,
                0.51,
                7.78 if upper else 11.55,
                0.18,
                "trim",
            )
    face.bands.extend([(0, 1.43, "plinth"), (top - 0.95, top - 0.26, FRIEZE)])
    face.ledge((lo + hi) / 2, top - 0.23, hi - lo + 0.08, 0.20, 0.24, "trim")
    face.finish(STONE)


def decorate(face, index, kind, ring, ident):
    # The survey breaks up the belfry gables and crosses the openings of the
    # blind arcades with facet seams. Their complete faces are built below.
    if 75 <= index <= 118 or index >= 161 or 48 <= index <= 64 or 129 <= index <= 137 or 150 <= index <= 159:
        return
    if kind == 1:
        face.finish(SLATE)
    elif index in (15, 19, 25):
        front(face, index)
    elif index in (6, 14, 18, 26):
        side_bays(face, index in (6, 14), 7)
    elif index in (11, 13, 67, 72):
        # Face 13 also continues behind the east tower.
        if index == 13:
            x = face.flat([[-9.05, 59.0, 0]])[0, 0]
            face.opening(x, 20.1, 3.0, 6.42, style="round", infill="leaded", depth=0.45)
            face.finish(STONE)
        else:
            side_bays(face, index == 11, 1)
    else:
        if index == 12:
            lo, _, hi, top = face.shape.bounds
            gable_edge(face, (lo + hi) / 2, (hi - lo) / 2, 27.92, top)
        face.bands.append((0, 1.44, "plinth"))
        face.finish(STONE)


def lime_panel(face, outline, hole=None):
    """Keep the rendered arch open through both the limewash and the stone backing."""
    panel = Polygon(outline)
    face.cuts.append(panel)
    face.fill(panel.difference(Polygon(hole)) if hole is not None else panel, "plaster", 0.018)


def tower(mesh, cx, cy):
    width, length = 8.82, 9.12
    plan = rect(cx, cy, width, length)
    roofline = []
    for a, b in edges(plan):
        mid = (a + b) / 2
        ring = np.array([at(a, -0.08), at(b, -0.08), at(b, 49.12), at(mid, 54.76), at(a, 49.12)])
        f = Plane(mesh, ring)
        lo, _, hi, _ = f.shape.bounds
        x, w = (lo + hi) / 2, hi - lo

        for z, h in [(2.6, 10.3), (16.0, 10.3)]:
            panel_outline = arch(x, z, w - 1.24, h, "square")
            opening = arch(x, z + 1.38, 1.70, h - 3.0, "round")
            lime_panel(f, panel_outline, opening)
            f.strip(opening, opening, 0.018, -0.34, "sandstone")
            f.fill(Polygon(opening), "leaded", -0.34, (x - 0.85, z + 1.38, 1.7, h - 3.0))
        panel_outline = arch(x, 29.24, w - 1.33, 5.94, "square")
        lime_panel(f, panel_outline)
        dialbox = box(x - 2.27, 29.96, x + 2.27, 34.50)
        f.fill(dialbox, "dial", 0.06, (x - 2.27, 29.96, 4.54, 4.54))
        bell = arch(x, 38.48, 3.38, 11.35, "round")
        panel_outline = np.array(
            [
                [x - w * 0.32, 37.57],
                [x + w * 0.32, 37.57],
                [x + w * 0.32, 49.33],
                [x, 53.35],
                [x - w * 0.32, 49.33],
            ]
        )
        lime_panel(f, panel_outline, bell)
        f.strip(bell, bell, 0.018, -0.48, "sandstone")
        # Seen through a louvre, the far wall is the inside of a bell chamber.
        # Its inward face has the same opening, so only aligned apertures show sky.
        inside = Plane(mesh, (ring[::-1] - 0.48 * f.normal))
        inside.cuts.append(Polygon(inside.flat(f.lift(bell, -0.48))))
        inside.finish("shadow")
        column(f, x, 38.49, 9.55, 0.16, -0.26, "carving")
        for sign in (-1, 1):
            curve = np.linspace(0, math.pi, 16)
            dirs = np.column_stack((np.cos(curve), np.sin(curve)))
            p = (x + sign * 0.82, 47.79)
            f.strip(p + 0.88 * dirs, p + 0.74 * dirs, -0.2, -0.25, "carving")
            # Tilt individual timber louvres across each light; daylight remains
            # visible between them from below and across the bell chamber.
            for zz in np.arange(39.04, 47.95, 0.49):
                xx = x + sign * 0.83
                points = [
                    [xx - 0.76, zz],
                    [xx + 0.76, zz],
                    [xx + 0.76, zz + 0.31],
                    [xx - 0.76, zz + 0.31],
                ]
                mesh.face(
                    [f.lift(p, -0.40 if i < 2 else -0.65) for i, p in enumerate(points)],
                    "louvre",
                )
        for z in [13.52, 27.63, 36.40]:
            f.ledge(x, z, w + 0.14, 0.29, 0.26, "trim")
            f.ledge(x, z + 0.30, w + 0.32, 0.21, 0.38, "sandstone")
        gable_edge(f, x, w / 2, 49.12, 54.76)
        f.bands.extend([(0, 1.5, "plinth"), (35.68, 36.35, FRIEZE)])
        f.finish(STONE)
        roofline.extend([at(a, 49.15), at(mid, 54.78)])
    mesh.box(cx - 4.25, cy - 4.44, cx + 4.25, cy + 4.44, 36.98, 37.36, "louvre")
    mesh.face([at(p, 50.55) for p in plan[::-1]], "shadow")
    mesh.box(cx - 3.98, cy - 0.18, cx + 3.98, cy + 0.18, 45.10, 45.55, "louvre")
    lathe(
        mesh,
        cx,
        cy,
        [
            (41.74, 1.31),
            (41.97, 1.22),
            (42.38, 0.96),
            (43.48, 0.65),
            (43.62, 0.50),
            (43.86, 0.19),
            (45.15, 0.12),
        ],
        "bronze",
        14,
    )
    apex = np.array([cx, cy, 73.85])
    for a, b in edges(np.array(roofline)):
        Plane(mesh, np.array([a, b, apex])).finish(SLATE)
        rod(mesh, a, apex, 0.055, "lead", 5)
    finial(mesh, cx, cy, 73.78, 4.27, True)
    return plan


def apse(mesh, cx, start, cy, radius, top, bays):
    # Polygon edges are centred on the blind arches, including the axial bay.
    t = np.linspace(0, math.pi, bays + 1)
    arc = np.column_stack((cx + radius * np.cos(t), cy + radius * np.sin(t)))
    plan = np.vstack(([[cx + radius, start]], arc, [[cx - radius, start]]))
    for a, b in pairwise(plan):
        w = np.linalg.norm(b - a)
        if w < 0.04:
            continue
        f = plane_at(mesh, (a + b) / 2, (b - a) / w, w, -0.05, top)
        lo, _, hi, _ = f.shape.bounds
        x = (lo + hi) / 2
        tall = top > 15
        h = 12.50 if tall else 6.40
        f.opening(
            x,
            2.1,
            w * 0.98,
            h,
            style="round",
            infill="recess",
            trim="sandstone",
            frame=0.16,
            depth=0.33,
        )
        column(f, lo + 0.07, 1.90, h - w * 0.49 + 0.2, 0.115, 0.04)
        if tall:
            for j in range(3):
                f.opening(
                    lo + (j + 0.5) * w / 3,
                    15.10,
                    w * 0.31,
                    3.43,
                    style="round",
                    infill="recess",
                    frame=0.085,
                    depth=0.24,
                )
        f.ledge(x, 1.62, w, 0.20, 0.19, "trim")
        f.ledge(x, top - 0.27, w, 0.25, 0.27, "trim")
        f.bands.extend([(0, 1.62, "plinth"), (top - 0.95, top - 0.28, FRIEZE)])
        f.finish(STONE)


def stairs(mesh):
    # The terrace continues into the splayed portals, up to each bronze door.
    treads, pavement, walls = [], [], []
    half = 15.58
    for i in range(8):
        end = 1.89 if i == 0 else -3.60 - (i - 1) * 0.39
        start = -3.60 - i * 0.39
        height = LANDING - i * 0.17
        plan = rect(0, (start + end) / 2, 2 * half, end - start)
        mesh.box(-half, start, half, end, -0.50, height - 0.048, "plinth")
        mesh.box(-half, start - 0.025, half, end, height - 0.048, height, "granite")
        treads.append([round(height, 3), plan.round(4).tolist()])
    pavement.append([rect(0, -2.22, 2 * half, 8.22).tolist()])
    # Keep the church solid wherever the landing opens up the mapped footprint.
    for left, right, depth in [
        (-half, -13.1, 0.02),
        (-13.1, -9.12, 1.29),
        (-9.12, -4.73, 0.02),
        (-4.73, 4.73, 1.74),
        (4.73, 8.8, 0.02),
        (8.8, 13.25, 1.30),
        (13.25, half, 0.02),
    ]:
        walls.append([rect((left + right) / 2, (depth + 2.08) / 2, right - left, 2.08 - depth).tolist()])
    for side in (-1, 1):
        x = side * 15.77
        mesh.box(x - 0.23, -6.52, x + 0.23, -0.05, -0.2, LANDING + 0.11, "sandstone")
        mesh.box(x - 0.32, -6.57, x + 0.32, -5.98, -0.20, LANDING + 0.80, "trim")
        mesh.box(x - 0.37, -6.62, x + 0.37, -5.93, LANDING + 0.80, LANDING + 0.94, "carving")
        walls.append([rect(x, -3.15, 0.50, 6.74).tolist()])
        for j in range(9):
            y = -5.85 + j * 0.68
            rod(mesh, (x, y, LANDING + 0.10), (x, y, LANDING + 0.89), 0.030, "iron", 6)
        rod(
            mesh,
            (x, -6.19, LANDING + 0.91),
            (x, -0.18, LANDING + 0.91),
            0.046,
            "iron",
            8,
        )
    return {
        "landmarkTreads": treads,
        "walkingFloor": {"pavement": pavement, "walls": walls},
    }


def finish(mesh):
    floor = stairs(mesh)
    for x, y in [(-12.49, 51.47), (11.81, 51.72)]:
        plan = tower(mesh, x, y)
        floor["walkingFloor"]["walls"].append([plan.tolist()])
    apse(mesh, -0.10, 62.52, 66.1, 7.97, 20.91, 7)
    apse(mesh, -11.89, 62.54, 63.14, 2.98, 10.32, 5)
    apse(mesh, 11.18, 62.52, 63.02, 2.99, 10.30, 5)
    mesh.box(-0.14, -0.17, 0.14, 0.17, 36.2, 38.33, "trim")
    mesh.box(-0.69, -0.17, 0.69, 0.17, 37.62, 37.91, "trim")
    return floor


if __name__ == "__main__":
    print(json.dumps(build(SITE, textures(), square_crs()), separators=(",", ":")))
