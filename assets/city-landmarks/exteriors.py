"""Architectural details in each building's survey frame, in metres."""

import math

import numpy as np
from shapely.affinity import translate
from shapely.geometry import Point, Polygon, box
from shapely.geometry.polygon import orient

from craft import rod, lathe
from masonry import Plane, plane_at
from statuary import figure, sweep


def row(left, right, count):
    step = (right - left) / count
    return (left + (i + 0.5) * step for i in range(count))


def cabin(mesh, floor, height, glazed):
    # Round off the corners of the measured three-lobed floor. The skin curves
    # underneath the deck and the glazing sits behind a narrow metal lip.
    poly = Polygon(floor[:, :2]).buffer(0).simplify(0.12)
    poly = orient(poly.buffer(-0.85).buffer(0.85, quad_segs=5).simplify(0.035), 1)
    ring = np.array(poly.exterior.coords[:-1])
    direction = np.roll(ring, -1, axis=0) - ring
    direction /= np.linalg.norm(direction, axis=1)[:, None]
    inward = np.column_stack((-direction[:, 1], direction[:, 0]))
    inward += np.roll(inward, 1, axis=0)
    inward /= np.linalg.norm(inward, axis=1)[:, None]
    base = floor[:, 2].mean()
    layers = [
        (0, 0.64),
        (0.18, 0.30),
        (0.48, 0.08),
        (0.85, 0),
        (1.45, 0),
        (1.50, 0.085),
        (height * 0.53, 0.085),
        (height * 0.53 + 0.08, 0),
        (height - 0.62, 0),
        (height - 0.27, 0.13),
        (height, 0.48),
    ]
    previous = None
    for level, inset in layers:
        points = np.column_stack((ring + inward * inset, np.full(len(ring), base + level)))
        if previous is None:
            f = Plane(mesh, points[::-1])
            f.fill(f.shape, "tin")
        else:
            window = glazed and level == height * 0.53
            for i, a in enumerate(previous):
                j = (i + 1) % len(ring)
                poly = [a, previous[j], points[j], points[i]]
                if window:
                    panels = max(1, round(np.linalg.norm(previous[j] - a) / 1.65))
                    for k in range(panels):
                        lo, hi = k / panels, (k + 1) / panels
                        bottom_edge = previous[j] - a
                        top_edge = points[j] - points[i]
                        mesh.face(
                            [
                                a + lo * bottom_edge,
                                a + hi * bottom_edge,
                                points[i] + hi * top_edge,
                                points[i] + lo * top_edge,
                            ],
                            "pod-glass",
                        )
                else:
                    mesh.face(poly, "tin" if level < 1.5 else "white-metal")
        previous = points
    top = Plane(mesh, previous)
    top.fill(top.shape, "white-metal")


def tower(face, index, kind, ring):
    if index <= 98:
        # The three survey solids include their own underside. Use that single
        # footprint per deck so the curved shell also joins across its three lobes.
        if index in (31, 66, 98):
            cabin(face.mesh, ring, {31: 8.25, 66: 7.0, 98: 6.85}[index], index != 66)
        return
    if kind == 2:
        face.fill(face.shape, "tin")
        return
    if kind == 1 or abs(face.normal[2]) > 0.12:
        face.fill(face.shape, "white-metal")
        return
    if index in (100, 104, 110):
        a, b, c, d = face.shape.bounds
        for x in row(a, c, max(1, round((c - a) / 2.5))):
            face.opening(x, 6.2, 1.6, 3.2, infill="pod-glass", trim="tin", frame=0.08)
    face.finish("white-metal")


def crawler(mesh, centre, radius, altitude, azimuth, direction):
    normal = np.array([math.cos(azimuth), math.sin(azimuth), 0])
    tangent = np.array([-normal[1], normal[0], 0])
    origin = np.array([*centre, altitude]) + radius * normal

    def part(path, widths, depths):
        points = [origin + tangent * x + normal * d + np.array([0, 0, z * direction]) for x, d, z in path]
        sweep(mesh, points, widths, depths, "carbon", 8)

    part(
        [(0, 0.64, -0.94), (0, 0.80, -0.69), (0, 0.78, -0.13), (0, 0.76, 0.44), (0, 0.73, 0.60)],
        [0.22, 0.49, 0.43, 0.52, 0.24],
        [0.21, 0.40, 0.34, 0.39, 0.2],
    )
    part(
        [(0, 0.79, 0.53), (0, 0.84, 0.72), (0, 0.85, 1.08), (0, 0.78, 1.29)],
        [0.19, 0.38, 0.42, 0.18],
        [0.18, 0.38, 0.40, 0.14],
    )
    for s in (-1, 1):
        part(
            [(s * 0.37, 0.75, 0.35), (s * 0.59, 0.50, 0.52), (s * 0.54, 0.17, 0.93), (s * 0.55, 0.08, 1.02)],
            [0.21, 0.18, 0.12, 0.15],
            [0.22, 0.17, 0.10, 0.10],
        )
        part(
            [
                (s * 0.33, 0.79, -0.67),
                (s * 0.50, 0.38, -0.88),
                (s * 0.46, 0.14, -0.65),
                (s * 0.48, 0.18, -1.23),
            ],
            [0.26, 0.23, 0.17, 0.12],
            [0.25, 0.21, 0.15, 0.12],
        )


def tower_details(mesh):
    shafts = [((-5.62, -1.89), 3.48), ((5.09, -5.22), 2.27), ((2.20, 7.49), 2.29)]
    for i, (shaft, radius) in enumerate(shafts):
        for j, z in enumerate(((24, 48, 81, 120), (32, 58, 87), (20, 52, 119))[i]):
            crawler(mesh, shaft, radius, z, (i * 2.15 + j * 2.6), 1 if j % 2 == 0 else -1)
    # Broadcast aerials taper above the cabin decks.
    x, y = shafts[0][0]
    for z in (148, 157, 167, 177, 188):
        lathe(mesh, x, y, [(z, 3.55), (z + 0.18, 3.72), (z + 0.44, 3.72), (z + 0.59, 3.55)], "tin", 24)


def round_light(face, x, z, r):
    # A true recessed oculus with a stone rim and crossed glazing bars.
    circle = Point(x, z).buffer(r, quad_segs=8)
    if not face.shape.covers(circle):
        return
    outer = np.array(circle.exterior.coords[-2::-1])
    inner = [x, z] + (outer - [x, z]) * 0.81
    face.cuts.append(circle)
    face.strip(outer, inner, 0.09, 0.12, "trim")
    face.strip(inner, inner, 0.12, -0.18, "sandstone")
    face.fill(Polygon(inner), "pod-glass", -0.18, (x - r, z - r, 2 * r, 2 * r))
    for dx, dz in ((r * 0.80, 0.045), (0.045, r * 0.80)):
        face.fill(box(x - dx, z - dz, x + dx, z + dz), "trim", -0.10)


def waterworks(face, kind, ring):
    a, b, c, d = face.shape.bounds
    if kind == 1 or abs(face.normal[2]) > 0.12:
        face.textured(face.shape, "zinc-seams" if face.normal[2] > 0.2 else "roof")
        return
    w, h = c - a, d - b
    if h > 8 and w > 3:
        # The south tower has nine lights across the Vltava façade.
        count = max(1, round(w / (3.05 if b > 14 or d > 30 else 4.30)))
        step = w / count
        base = max(b + 0.85, 2.0)
        if d > 30 and b < 1:
            base = 18.1
        # The lower hall continues across the foot of the statue-bearing tower wall.
        statue_front = base == 18.1 and abs(ring[:, 0].mean() + 38) < 2 and face.normal[0] < -0.95
        top = d - 3.1
        for x in row(a, c, count):
            face.opening(x, base, step * 0.68, top - base, trim="trim", infill="sash", frame=0.13, depth=0.34)
            round_light(face, x, d - 1.65, min(step * 0.22, 0.68))
            if base > 17 and b < 1:
                face.opening(x, 14.4, step * 0.59, 1.4, infill="sash", trim="trim", frame=0.09)
            if statue_front:
                face.opening(x, 1.65, step * 0.57, 8.1, infill="sash", trim="trim", depth=0.34)
                round_light(face, x, 11.6, min(step * 0.19, 0.55))
                face.opening(x, 0.51, 0.62, 0.37, infill="pod-glass", trim="plinth", frame=0.06)
        if abs(face.normal[2]) < 0.02:
            face.ledge((a + c) / 2, d - 0.35, w + 0.16, 0.32, 0.28, "trim")
            if base > 17:
                face.ledge((a + c) / 2, base - 0.35, w, 0.30, 0.34, "trim")
            if statue_front:
                face.ledge((a + c) / 2, 10.1, w, 0.22, 0.28, "trim")
                face.ledge((a + c) / 2, 12.85, w, 0.30, 0.40, "trim")
        face.bands.append((b, min(b + 1.2, base - 0.15), "plinth"))
    elif h > 2.4 and w > 4:
        count = max(1, round(w / 3.6))
        for x in row(a, c, count):
            face.opening(
                x, b + 0.6, w / count * 0.66, min(h - 1.1, 2.4), trim="trim", infill="sash", frame=0.1
            )
    face.finish("ivory-stone")


def river_figures(mesh):
    # Ten tributaries on the lower brackets, Vltava on the higher central plinth.
    for i, y in enumerate(np.linspace(-13, 12, 10)):
        mesh.box(-38.95, y - 0.45, -37.72, y + 0.45, 13.50, 13.91, "trim")
        figure(mesh, np.array([-38.48, y, 13.91]), 1.23, i, "bronze")
    mesh.box(-39.02, -1.19, -37.72, -0.03, 17.1, 17.62, "trim")
    figure(mesh, np.array([-38.48, -0.61, 17.62]), 1.92, 1, "bronze")


def glazed_end(face, central):
    a, b, c, d = face.shape.bounds
    w = c - a
    # Carry the fanlight up the surveyed arched gable. The thin outer rim
    # stays as ironwork and each tall panel sits behind its own jambs.
    glazing = face.shape.buffer(-0.63).intersection(box(a, b + 4.4, c, d))
    count = 11 if central else 9
    for x in row(a + 0.55, c - 0.55, count):
        span = (w - 1.10) / count
        opening = glazing.intersection(box(x - span * 0.46, b + 4.6, x + span * 0.46, d))
        if opening.geom_type != "Polygon" or opening.area < 0.1:
            continue
        face.cuts.append(opening)
        pts = np.array(opening.exterior.coords[:-1])
        face.strip(pts, pts, 0, -0.35, "metal")
        face.fill(
            opening, "hall-glass" if central else "amber", -0.35, (x - span / 2, b + 4.4, span, d - b - 4.4)
        )
    for x in row(a + 0.5, c - 0.5, 7 if central else 5):
        face.opening(
            x,
            b + 0.18,
            w / (7 if central else 5) * 0.8,
            3.7,
            trim="trim",
            infill="hall-glass",
            frame=0.12,
            depth=0.45,
        )
    face.ledge((a + c) / 2, b + 4, w, 0.35, 0.45, "trim")
    face.finish("metal" if central else "ochre")
    if central:
        # The curved iron girder has deep haunches where it meets the two towers.
        xs = np.linspace(a + 0.42, c - 0.42, 17)
        outer = [
            (x, face.shape.intersection(box(x - 0.008, b, x + 0.008, d + 0.1)).bounds[3] - 0.27) for x in xs
        ]
        inner = [
            (x, z - 1.55 - 3.75 * offset**2) for (x, z), offset in zip(outer, np.linspace(-1, 1, len(xs)))
        ]
        face.relief(outer + inner[::-1], 0.34, "patina")
        for i in range(len(xs) - 1):
            for curve in (outer, inner):
                rod(face.mesh, *face.lift(curve[i : i + 2], 0.37), 0.13, "trim")
            for start, end in [(outer[i], inner[i + 1]), (inner[i], outer[i + 1])]:
                rod(face.mesh, *face.lift([start, end], 0.38), 0.09, "trim")
        for x in (a + w * 0.33, a + w * 0.67):
            for z in np.arange(b + 8, b + 19, 1.7):
                rod(face.mesh, *face.lift([(x - 0.32, z), (x + 0.32, z + 1.6)], 0.04), 0.075, "trim")
                rod(face.mesh, *face.lift([(x + 0.32, z), (x - 0.32, z + 1.6)], 0.04), 0.075, "trim")


def entrance_hall(face, kind, ring):
    a, b, c, d = face.shape.bounds
    if kind == 1:
        face.fill(face.shape, "roof")
        return
    width = c - a
    if width > 5 and d - b > 5:
        count = max(1, round(width / 4.7))
        for i, x in enumerate(row(a, c, count)):
            if count > 10 and i in (3, 4, count - 4, count - 5):
                # The long entrance is interrupted by two solid mural panels.
                continue
            face.opening(
                x,
                b + 0.12,
                width / count - 0.48,
                d - b - 1.25,
                trim="trim",
                infill="hall-glass",
                frame=0.14,
                depth=0.57,
            )
        face.ledge((a + c) / 2, d - 0.60, width, 0.48, 0.42, "trim")
    face.finish("ivory-stone")


def palace(face, index, kind, ring):
    centre = ring.mean(0)
    if 1562 <= index <= 1588:
        return  # the open clock structure is modelled below
    if index in (1560, 1597, 16, 38):
        glazed_end(face, index in (1560, 1597))
    elif kind == 1 or abs(face.normal[2]) > 0.25:
        face.textured(face.shape, "copper-seams" if centre[2] > 23 or abs(centre[0]) < 22 else "zinc-seams")
    else:
        a, b, c, d = face.shape.bounds
        if index in (1656, 1660, 1675, 1681, 1696, 1697, 1714, 1715):
            x = (a + c) / 2
            width = c - a
            for z in (8.2, 17.4, 26.8):
                face.ledge(x, z, width + 0.18, 0.29, 0.26, "trim")
            for edge in (a + 0.40, c - 0.40):
                face.ledge(edge, 8.5, 0.42, 18.1, 0.19, "trim")
            face.ledge(x, 9.20, width * 0.51, 7.8, 0.12, "trim")
            for z in (11.5, 14.4):
                round_light(face, x, z, 0.49)
                for direction in (-1, 1):
                    for dy in (-1.35, 1.35):
                        rod(
                            face.mesh,
                            *face.lift(
                                [(x + direction * 0.46, z), (x + direction * width * 0.21, z + dy)], 0.22
                            ),
                            0.09,
                            "ochre",
                        )
            round_light(face, x, 21.5, 1.05)
            face.opening(x, 23.1, width * 0.40, 3.2, style="round", infill="amber", trim="trim", frame=0.23)
        if abs(centre[0]) < 23 and d - b > 7 and c - a > 2.7:
            n = max(1, round((c - a) / 4.3))
            for x in row(a, c, n):
                face.opening(
                    x,
                    b + 1.0,
                    (c - a) / n * 0.66,
                    min(5, d - b - 2),
                    style="round",
                    infill="hall-glass",
                    trim="trim",
                )
        face.finish("ochre")


def clock_tower(mesh):
    # Repeated iron-and-glass bays on both rebuilt exhibition wings.
    for sign in (-1, 1):
        for y in (-26.42, 26.42):
            f = plane_at(mesh, (sign * 71.2, y), (1 if y < 0 else -1, 0), 95.4, 0.95, 9.20)
            a, b, c, d = f.shape.bounds
            for x in row(a, c, 15):
                f.opening(
                    x,
                    b + 0.50,
                    (c - a) / 15 * 0.82,
                    6.6,
                    style="round",
                    infill="hall-glass",
                    trim="trim",
                    frame=0.17,
                )
            f.ledge((a + c) / 2, d - 0.22, c - a, 0.25, 0.30, "metal")
            f.finish("ochre")
    cx, cy = -0.32, -31.55
    # Four braced corner posts hold the clock above the gable. Leave the belfry open.
    for side in range(4):
        angle = side * math.pi / 2
        n = np.array([math.sin(angle), -math.cos(angle)])
        v = np.array([math.cos(angle), math.sin(angle)])

        def pt(x, y, z):
            return np.array([*(np.array([cx, cy]) + v * x + n * y), z])

        rod(mesh, pt(-2.95, 2.95, 26.6), pt(-2.95, 2.95, 38.2), 0.31, "patina")
        for x in (-2.03, 2.03):
            rod(mesh, pt(x, 2.96, 26.6), pt(x, 2.96, 37.4), 0.15, "metal")
        for z in np.arange(28, 37, 1.5):
            for x in (-2.95, 2.03):
                rod(mesh, pt(x, 2.96, z), pt(x + 0.92, 2.96, z + 1.5), 0.12, "trim")
                rod(mesh, pt(x + 0.92, 2.96, z), pt(x, 2.96, z + 1.5), 0.12, "trim")
        # A shallow arch ties the paired lattice legs together beneath the dial.
        spring = 34.65
        arc = [(2.12 * math.cos(t), spring + 1.72 * math.sin(t)) for t in np.linspace(math.pi, 0, 13)]
        for (x, z), (x1, z1) in zip(arc, arc[1:]):
            mesh.face([pt(x, 2.96, z), pt(x1, 2.96, z1), pt(x1, 2.96, 37.2), pt(x, 2.96, 37.2)], "patina")
            rod(mesh, pt(x, 3.01, z), pt(x1, 3.01, z1), 0.12, "trim")
        f = plane_at(mesh, pt(0, 3.04, 0)[:2], v, 6.25, 37.4, 41.9)
        f.finish("metal")
        r = 1.76
        disk = Point(0, 0).buffer(r, quad_segs=12)
        x = (f.shape.bounds[0] + f.shape.bounds[2]) / 2
        f.fill(translate(disk, xoff=x, yoff=39.85), "dial", 0.12, (x - r, 39.85 - r, 2 * r, 2 * r))
    mesh.box(cx - 3.30, cy - 3.30, cx + 3.30, cy + 3.30, 37.15, 37.62, "trim")
    mesh.box(cx - 3.16, cy - 3.16, cx + 3.16, cy + 3.16, 41.85, 42.15, "metal")
    lathe(mesh, cx, cy, [(42.1, 3.72), (43.6, 3.20), (44.8, 1.85), (45.15, 1.35)], "patina", 12)
    lathe(
        mesh,
        cx,
        cy,
        [(45.0, 0.38), (46.1, 0.38), (46.2, 0.83), (47.2, 1.04), (47.6, 0.92), (48.25, 0.25)],
        "gold",
        12,
    )
    lathe(mesh, cx, cy, [(48.2, 0.18), (49.25, 0.18), (49.4, 0)], "gold", 8)
    rod(mesh, (cx - 0.42, cy, 48.93), (cx + 0.42, cy, 48.93), 0.105, "gold", 8)
