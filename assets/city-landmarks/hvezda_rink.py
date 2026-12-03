"""HC Hvězda Praha ice rink. Run this file to rebuild just the Vokovice site."""

import json
import math
from itertools import pairwise

if __name__ == "__main__":
    from build import build
    from craft import square_crs

import numpy as np
from scipy.interpolate import RBFInterpolator
from shapely.geometry import Polygon, box

from craft import rect, rod, unit
from hvezda_rink_materials import textures
from masonry import plane_at

# Local +X follows the rink towards the eastern entrance and +Y the path towards Za Lány.
HALL, CLUB, PLANT, STORE = 52537, 52362, 52814, 52706
SITE = (
    "hvezda-rink",
    "Zimní stadion Hvězda",
    "8-0",
    [HALL, CLUB, PLANT, STORE],
    (-7305.0, 4011.0),
    19.8,
    274.0,
)
SOFFIT = 4.55
LANDING = 1.52


def flat_x(face, x):
    return (x - face.origin[0]) / face.right[0]


def sign(face, u, z, width, height, image):
    shape = box(u - width / 2, z - height / 2, u + width / 2, z + height / 2)
    face.fill(shape, image, 0.045, (u - width / 2, z - height / 2, width, height))


def crest(face, x):
    u, z, radius = flat_x(face, x), 6.85, 1.01
    angles = np.arange(48) * math.tau / 48
    outline = np.column_stack((u + radius * np.cos(angles), z + radius * np.sin(angles)))
    face.relief(outline, 0.032, "granite")
    face.fill(Polygon(outline), "badge", 0.044, (u - radius, z - radius, 2 * radius, 2 * radius))
    origin, tip = face.lift([u, z + 1.08], 0.05), face.lift([u, z + 1.32], 0.67)
    rod(face.mesh, origin, tip, 0.022, "iron")
    rod(face.mesh, tip, tip + np.array([0, 0, -0.13]), 0.09, "iron")


def glazing(face, u, z, width, height, lights=1, depth=0.16):
    if face.opening(u, z, width, height, frame=0.07, infill="glass", depth=depth, trim="frame"):
        for i in range(1, lights):
            centre = u - width / 2 + i * width / lights
            face.ledge(centre, z + 0.07, 0.065, height - 0.14, 0.015, "frame")


def upper_floor(face, index):
    if index == 8:  # East end. The balcony is recessed behind a deep plaster frame.
        left, _, right, _ = face.shape.bounds
        face.shape = face.shape.intersection(box(left - 1, SOFFIT, right + 1, 15))
        u = (left + right) / 2
        w = right - left - 1.10
        aperture = box(u - w / 2, 5.32, u + w / 2, 8.53)
        border = np.array(aperture.exterior.coords)[:4]
        face.cuts.append(aperture)
        face.strip(border, border, 0, -1.17, "sandstone")
        face.fill(aperture, "plaster", -1.17)
        for i in range(4):
            centre = u + (i - 1.5) * w / 4
            pane = box(centre - w / 8 + 0.13, 5.40, centre + w / 8 - 0.13, 8.24)
            face.fill(pane, "glass", -1.155, (centre - w / 8, 5.4, w / 4, 2.84))
            face.relief(
                list(box(centre - 0.035, 5.4, centre + 0.035, 8.24).exterior.coords)[:-1],
                -1.10,
                "frame",
                -1.16,
            )
        for i in range(5):
            post = u - w / 2 + 0.06 + i * (w - 0.12) / 4
            face.ledge(post, 5.32, 0.065, 1.13, 0.01, "iron")
        for i in range(6):
            face.relief(
                list(box(u - w / 2, 5.4 + i * 0.17, u + w / 2, 5.54 + i * 0.17).exterior.coords)[:-1],
                -0.035,
                "slat",
                -0.095,
            )
    else:
        # The survey closes the passage all the way down to the ground.
        ends = sorted([flat_x(face, 49.23), flat_x(face, 62)])
        face.shape = face.shape.difference(box(ends[0], -5, ends[1], SOFFIT))
        north = index == 9
        for x in [46.2, 48.8, 51.1, 53.1] if north else [48.5, 51.4]:
            glazing(face, flat_x(face, x), 6.3 if north else 5.95, 0.82, 1.65 if north else 2.37)
        crest(face, 57.8 if north else 56.9)
        if not north:
            sign(face, flat_x(face, 60.0), 5.07, 0.85, 0.29, "address")
    face.bands.append((SOFFIT, SOFFIT + 0.13, "zinc"))
    face.finish("plaster")


def decorate(face, index, kind, ring, ident):
    if ident == HALL and index <= 46:
        # The survey cut the doubly curved skin into large triangles. Keep its actual
        # spot heights to form one smoothly lit surface, independent of those seams.
        if index == 0:
            face.mesh.rink_roof = []
        face.mesh.rink_roof.extend(ring.tolist())
        return
    if ident == CLUB and index in (8, 9, 11):
        upper_floor(face, index)
        return
    if kind == 1:
        face.finish("felt")
        return
    left, low, right, high = face.shape.bounds
    width = right - left
    if ident == CLUB:
        if index in (4, 5):
            for u in np.linspace(left + 1.6, right - 1.6, max(2, round(width / 3.5))):
                glazing(face, u, 2.45, 2.18, 1.42, 2)
            face.bands.append((4.6, 6.2, "wood-ribs"))
        if index in (15, 16):
            for u in np.linspace(left + 1.55, right - 1.55, round(width / 2.5)):
                glazing(face, u, 3.54, 2.10, 1.55, 2)
            face.bands.append((-3, 4.87, "stone-chip"))
        face.finish("plaster")
    elif ident == HALL and 47 <= index <= 53:
        face.bands += [(-2, 3.35, "plaster"), (3.35, 4.95, "wood-ribs")]
        face.finish("green-ribs")
    else:
        if (
            width > 9
            and high - low > 3
            and (ident, index) in ((HALL, 57), (PLANT, 9), (PLANT, 10), (PLANT, 17), (PLANT, 18))
        ):
            for u in np.linspace(left + 2.35, right - 2.35, max(2, round(width / 5.5))):
                glazing(face, u, high - 2.15, 2.3, 1.04, 2)
        face.bands.append((high - 0.30, high + 0.05, "zinc"))
        if ident == PLANT and index == 17:
            face.opening((left + right) / 2, 3.28, 4.1, 3.2, frame=0.10, infill="green-door", trim="iron")
        face.finish("wood-ribs" if ident == HALL and index == 57 else "plaster")


def roof(mesh):
    points = np.unique(np.round(mesh.rink_roof, 3), axis=0)
    curve = RBFInterpolator(points[:, :2], points[:, 2], smoothing=0.05)
    # A sheet runs across the crown from eave to eave. Match the texture across every
    # grid line, with four standing seams in a 3.7 m strip and no painted triangles.
    xs, ys = np.linspace(-31.23, 31.16, 18), np.linspace(-24.18, 24.64, 13)
    xx, yy = np.meshgrid(xs, ys)
    xy = np.column_stack((xx.ravel(), yy.ravel()))
    heights = curve(xy)
    dx = (curve(xy + [0.05, 0]) - curve(xy - [0.05, 0])) / 0.10
    dy = (curve(xy + [0, 0.05]) - curve(xy - [0, 0.05])) / 0.10
    normals = np.column_stack((-dx, -dy, np.ones(len(xy))))
    normals /= np.linalg.norm(normals, axis=1)[:, None]
    pts = np.column_stack((xy, heights))
    for j in range(len(ys) - 1):
        for i in range(len(xs) - 1):
            k = j * len(xs) + i
            corners = [k, k + 1, k + len(xs) + 1, k + len(xs)]
            # Darker replacement sheets appear in broad rectangular runs in the orthophoto.
            patched = (3 <= i <= 7 and j >= 8) or (8 <= i <= 11 and 1 <= j <= 4) or (i == 1 and 4 <= j <= 6)
            mesh.face(pts[corners], "roof-repair" if patched else "roof-sheets", normals=normals[corners])
    perimeter = [
        *range(len(xs)),
        *range(2 * len(xs) - 1, len(xy), len(xs)),
        *range(len(xy) - 2, len(xy) - len(xs) - 1, -1),
        *range(len(xy) - 2 * len(xs), 0, -len(xs)),
        0,
    ]
    for i, j in pairwise(perimeter):
        mesh.face([pts[i] - [0, 0, 0.24], pts[j] - [0, 0, 0.24], pts[j], pts[i]], "zinc")
    for y, row in [
        (9.3, [-10, -7, -4, 2, 5, 8]),
        (3.2, [-5, -2, 1, 4]),
        (-4.2, [-5, -2, 1, 4]),
        (-11, [-10, -7, -4, 2, 5, 8]),
    ]:
        for x in row:
            z = float(curve([[x, y]])[0])
            mesh.turned(
                (x, y), [(z - 0.13, 0.15), (z + 0.21, 0.13), (z + 0.24, 0.25), (z + 0.31, 0.23)], "zinc", 8
            )
    # Lengthwise raised strip on the north slope, and two solar banks on the plant wing.
    for x0, x1 in pairwise(np.linspace(-12, 12, 9)):
        strip = np.array([[x0, 12.05], [x1, 12.05], [x1, 12.40], [x0, 12.40]])
        mesh.face(np.column_stack((strip, curve(strip) + [0.12, 0.12, 0.19, 0.19])), "zinc")
    for x in (-45.18, -43.98, -38.1, -36.9):
        for y in np.arange(18.25, 32.1, 1.80):
            mesh.face(
                [(x, y, 9.57), (x + 1.15, y, 9.57), (x + 1.15, y + 1.74, 9.77), (x, y + 1.74, 9.77)], "pv"
            )
    for y in (-18.1, -13.6, -8.8, 0.4):
        mesh.box(-43.8, y - 0.5, -42.85, y + 0.5, 7.18, 7.72, "concrete")
        mesh.box(-43.90, y - 0.6, -42.75, y + 0.6, 7.70, 7.82, "slat")
    for x in (-17.5, -5.3, 10.1, 15.6):
        mesh.turned((x, 25.22), [(5.38, 0.29), (5.92, 0.29), (6.02, 0.43), (6.15, 0.18)], "zinc", 8)


def skater(mesh, x, y, z):
    # Small crouching bronze at the top of the south flight. Axes here follow the plinth.
    def oval(p, q, width, depth, material):
        a, b = np.array(p), np.array(q)
        axis = unit(b - a)
        right = unit(np.cross(axis, (0, 1, 0)))
        back = np.cross(axis, right)
        circle = np.arange(12) * math.tau / 12
        offsets = np.outer(np.cos(circle) * depth, right) + np.outer(np.sin(circle) * width, back)
        rows = [
            a + (b - a) * t + offsets * r + [x, y, z]
            for t, r in [(0, 0.20), (0.14, 0.76), (0.46, 1), (0.72, 0.91), (0.91, 0.65), (1, 0.19)]
        ]
        for lo, hi in pairwise(rows):
            for i in range(12):
                j = (i + 1) % 12
                mesh.face([lo[i], lo[j], hi[j], hi[i]], material)
        mesh.face(rows[-1], material)

    for side in (-1, 1):
        ankle = (0.22 + side * 0.10, side * 0.17, 0.14)
        knee = (-0.13 + side * 0.11, side * 0.23, 0.66)
        hip = (0.15, side * 0.16, 0.92)
        oval((ankle[0] - 0.19, ankle[1], 0.095), (ankle[0] + 0.15, ankle[1], 0.13), 0.10, 0.10, "bronze")
        oval(ankle, knee, 0.10, 0.12, "bronze")
        oval(knee, hip, 0.14, 0.15, "bronze")
        shoulder = (-0.26, side * 0.19, 1.25)
        elbow = (-0.47 + side * 0.16, side * 0.27, 1.10)
        hand = (-0.46 + side * 0.24, side * 0.29, 0.88)
        oval(shoulder, elbow, 0.11, 0.13, "bronze")
        oval(elbow, hand, 0.092, 0.10, "bronze")
        oval(hand, (hand[0] + 0.02, hand[1], hand[2] - 0.12), 0.10, 0.088, "bronze")
    oval((0.19, 0, 0.89), (-0.28, 0, 1.28), 0.25, 0.18, "bronze")
    oval((-0.30, 0, 1.25), (-0.42, 0, 1.54), 0.12, 0.14, "bronze")
    oval((-0.42, 0, 1.39), (-0.42, 0.002, 1.62), 0.146, 0.146, "bronze")


def entrance(mesh):
    # From the south street, the path passes under the first floor and continues
    # to Za Lány. The automatic doors face east from the *back* of that passage.
    pavement, walls, treads = [], [], []

    def block(x0, y0, x1, y1, bottom, top, mat, collision=None):
        mesh.box(x0, y0, x1, y1, bottom, top, mat)
        ring = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
        if collision == "floor":
            pavement.append([ring])
            treads.append([top, ring])
        elif collision == "wall":
            walls.append([ring])

    block(49.19, -10.7, 62.2, 4.9, -1, LANDING, "concrete", "floor")
    stair_top = 0.90
    for i in range(6):
        y = -21.18 + i * 0.44
        block(51.5, y, 60.2, y + 0.44, -0.92, stair_top - (5 - i) * 0.179, "concrete", "floor")
    for i in range(3):
        y = 4.9 + i * 0.385
        block(53.8, y, 60.2, y + 0.385, 0.63, LANDING - (i + 1) * 0.12, "concrete", "floor")
    # The forecourt rises gently beyond the south steps. The side ramps and the
    # forecourt share one surface with the player's feet and visible side returns.
    for x0, x1, y0, y1, z0, z1 in [
        (49.19, 62.2, -18.54, -10.7, stair_top, LANDING),
        (60.2, 61.35, -21.62, -18.54, -0.20, stair_top),
        (60.2, 61.70, 4.9, 7.10, LANDING, LANDING - 0.36),
    ]:
        mesh.face([(x0, y0, z0), (x1, y0, z0), (x1, y1, z1), (x0, y1, z1)], "concrete")
        for a, b in pairwise([(x0, y0, z0), (x1, y0, z0), (x1, y1, z1), (x0, y1, z1), (x0, y0, z0)]):
            mesh.face([(*a[:2], -1), (*b[:2], -1), b, a], "concrete")
        for i in range(10):
            a, b = y0 + (y1 - y0) * i / 10, y0 + (y1 - y0) * (i + 1) / 10
            ring = [[x0, a], [x1, a], [x1, b], [x0, b]]
            treads.append([z0 + (z1 - z0) * (i + 0.5) / 10, ring])
            pavement.append([ring])
    door = plane_at(mesh, [49.25, -3.53], [0, 1], 10.42, -0.8, SOFFIT)
    centre = -3.53 - door.origin[1]
    glazing(door, centre, LANDING + 0.022, 5.7, 2.55, 4, 0.145)
    door.ledge(centre, LANDING + 2.55, 5.81, 0.16, 0.13, "frame")
    door.ledge(centre, LANDING + 2.55, 0.28, 0.10, 0.15, "iron")
    for i, sticker in enumerate(["skating", "door-arrow", "door-arrow", "skating"]):
        u = centre + (i - 1.5) * 1.425
        strip = box(u - 0.64, LANDING + 0.78, u + 0.64, LANDING + 0.87)
        door.fill(strip, "frame", -0.137)
        z = LANDING + (1.68 if i in (0, 3) else 1.37)
        w, h = (0.26, 0.36) if sticker == "skating" else (0.17, 0.13)
        door.fill(
            box(u - w / 2, z - h / 2, u + w / 2, z + h / 2), sticker, -0.13, (u - w / 2, z - h / 2, w, h)
        )
    door.finish("plaster")
    walls.append([rect(49.06, -3.53, 0.39, 10.43).tolist()])
    # Explicit downward winding lets the player see the soffit from underneath.
    for x0, x1 in pairwise(np.linspace(49.19, 61.16, 6)):
        for y0, y1 in pairwise(np.linspace(-8.68, 1.76, 5)):
            mesh.face([(x0, y1, SOFFIT), (x1, y1, SOFFIT), (x1, y0, SOFFIT), (x0, y0, SOFFIT)], "ceiling")
    for y in (-7.15, 0.42):
        block(57.0, y - 0.22, 57.46, y + 0.22, LANDING, SOFFIT, "granite", "wall")
    for x in (51.7, 55.0):
        mesh.face(
            [
                (x, -5.1, SOFFIT - 0.02),
                (x, -3.9, SOFFIT - 0.02),
                (x + 0.19, -3.9, SOFFIT - 0.02),
                (x + 0.19, -5.1, SOFFIT - 0.02),
            ],
            "plaster",
        )

    # Concrete retaining beds step down alongside the outer stairs.
    for x0, x1 in [(49.55, 51.25), (61.8, 63.85)]:
        for i in range(4):
            y = -23.0 + i * 2.7
            z = 0.31 + i * 0.30
            block(x0, y, x1, y + 2.68, -1.25, z, "concrete", "wall")
            block(x0 - 0.18, y - 0.15, x1 + 0.18, y + 2.68, z, z + 0.28, "concrete")
            block(x0 + 0.12, y + 0.14, x1 - 0.12, y + 2.49, z + 0.28, z + 0.31, "earth")
            for j in range(3):
                cx, cy = (x0 + x1) / 2 + (j % 2 - 0.5) * 0.51, y + 0.42 + j * 0.79
                for dx, dy, height, r in [
                    (-0.22, 0.13, 0.69, 0.36),
                    (0.25, 0.03, 0.63, 0.40),
                    (0.05, -0.25, 0.78, 0.31),
                ]:
                    mesh.turned(
                        (cx + dx, cy + dy),
                        [
                            (z + 0.27, 0.12),
                            (z + 0.47, r),
                            (z + height + j * 0.05, r * 0.57),
                            (z + height + 0.07 + j * 0.05, 0.035),
                        ],
                        "pine",
                        9,
                    )
    # Granite skater pedestal and its small bronze top plate.
    block(56.10, -15.73, 57.05, -14.78, stair_top, 3.68, "granite", "wall")
    block(56.15, -15.68, 57.0, -14.83, 3.68, 3.76, "bronze")
    skater(mesh, 56.59, -15.26, 3.76)

    # Open steel stair to the Kanada restaurant, with two runs and an intermediate landing.
    z = LANDING
    x = 56.2
    for run in range(2):
        for _ in range(10):
            z += (5.82 - LANDING) / 20
            block(x - 0.285, -10.65, x, -9.20, z - 0.10, z, "iron", "floor")
            x -= 0.285
        length = 0.85 if run == 0 else 0.60
        block(x - length, -10.65, x, -9.20, z - 0.13, z, "iron", "floor")
        x -= length
    for y in (-10.66, -9.18):
        for a, b, lo, hi in [
            (56.2, 53.35, LANDING, 3.67),
            (53.35, 52.5, 3.67, 3.67),
            (52.5, 49.65, 3.67, 5.82),
            (49.65, 49.05, 5.82, 5.82),
        ]:
            rod(mesh, (a, y, lo + 1), (b, y, hi + 1), 0.032, "iron")
            rod(mesh, (a, y, lo - 0.12), (b, y, hi - 0.12), 0.085, "iron")
            for t in np.linspace(0, 1, max(2, round((a - b) / 0.38)), endpoint=False):
                px, pz = a + (b - a) * t, lo + (hi - lo) * t
                rod(mesh, (px, y, pz), (px, y, pz + 1), 0.018, "iron", 5)
    # Two sides of the timber terrace screen; the outside staircase meets the open end.
    for z in np.arange(5.86, 6.8, 0.19):
        mesh.box(34.56, -20.90, 49.5, -20.79, z, z + 0.157, "slat")
        mesh.box(49.40, -20.8, 49.52, -10.75, z, z + 0.157, "slat")
    for x in (34.7, 38.2, 42.1, 46, 49.4):
        mesh.box(x - 0.04, -20.88, x + 0.04, -20.76, 5.7, 6.93, "iron")
    board = plane_at(mesh, [48.6, -10.0], [0, 1], 2.55, 7.47, 7.98)
    left, _, right, _ = board.shape.bounds
    sign(board, (left + right) / 2, 7.72, 2.55, 0.50, "kanada")
    for y in (-11.26, -8.74):
        rod(mesh, (48.6, y, 5.73), (48.6, y, 7.74), 0.045, "iron")
    return {"walkingFloor": {"pavement": pavement, "walls": walls}, "landmarkTreads": treads}


def finish(mesh):
    roof(mesh)
    return entrance(mesh)


if __name__ == "__main__":
    print(json.dumps(build(SITE, textures(), square_crs()), separators=(",", ":")))
