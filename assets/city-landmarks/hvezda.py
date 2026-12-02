"""Letohrádek Hvězda. Run this file with the pipeline Python to rebuild only the pavilion GLB."""

import math

if __name__ == "__main__":
    import json
    from build import build  # Also sets up the shared landmark authoring modules' search path.
    from craft import square_crs

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter
from shapely.geometry import Polygon

from craft import Atlas, at, edges, lathe, rod, unit
from masonry import Plane, arch, plane_at
from materials import SCALE


SITE = ("hvezda", "Letohrádek Hvězda", "9-1", [71899], (-9977.2, 2650.0), 0, 365.4)
COPYRIGHT = (
    "Survey © IPR Praha, CC BY 4.0. Map © OpenStreetMap contributors. Exterior and materials: Streets of Prague."
)

# Each wing tip and the two ends of the following splayed return, anticlockwise
# from the entrance. OSM way 9093338. The east vestibule fills the foot of bay 0.
BAYS = np.array(
    [
        [[14.62, -13.11], [11.77, -4.01], [12.49, -1.02]],
        [[18.72, 6.10], [9.10, 8.36], [7.42, 9.87]],
        [[4.43, 19.18], [-2.37, 11.97], [-4.58, 11.26]],
        [[-14.25, 13.06], [-11.56, 3.76], [-12.02, 1.59]],
        [[-18.74, -5.83], [-9.01, -8.24], [-7.45, -9.68]],
        [[-4.20, -19.03], [2.67, -11.86], [4.66, -11.25]],
    ]
)
EAVES = 383.60 - SITE[-1]
# The two mapped wall segments which close the central path between the lodges.
GATE_LINE = np.array([[25.16, -15.02], [27.20, -6.00], [29.19, 2.82]])


def textures():
    rng = np.random.default_rng(1556)

    def surface(color, size, grain, mottle):
        noise = rng.normal(size=(size, size))
        clouds = gaussian_filter(noise, size / 22, mode="wrap")
        value = grain * noise + mottle * clouds / clouds.std()
        return Image.fromarray(np.uint8(np.clip(np.array(color) + value[:, :, None], 0, 255)))

    lime = surface((225, 223, 212), 144, 3, 1.9)
    copper = surface((78, 86, 84), 192, 2.5, 1.8)
    d = ImageDraw.Draw(copper)
    for i in range(6):
        x = i * 32
        d.line((x, 0, x, 191), fill=(43, 49, 47), width=2)
        d.line((x + 2, 0, x + 2, 191), fill=(105, 110, 102))
        y = 31 + (73 * i) % 133
        d.line((x + 4, y, x + 31, y), fill=(65, 69, 64))
    shutters = surface((158, 57, 48), 96, 3, 3)
    d = ImageDraw.Draw(shutters)
    d.rectangle((0, 32, 95, 63), fill=(223, 219, 205))
    for x in (29, 65):
        d.line((x, 0, x, 95), fill=(114, 55, 46))
        d.line((x, 32, x, 63), fill=(192, 189, 176))
    glass = surface((54, 59, 57), 128, 1.5, 4)
    d = ImageDraw.Draw(glass)
    # Hexagonal leaded lights. The oak sash and transom stand in front of this pane.
    for j in range(-1, 10):
        for i in range(-1, 8):
            x, y = 24 * i + (j % 2) * 12, 16 * j
            d.line([(x - 12, y - 5), (x, y - 11), (x + 12, y - 5), (x + 12, y + 5)], fill=(140, 143, 132), width=1)
    timber = surface((67, 55, 44), 96, 3, 4)
    d = ImageDraw.Draw(timber)
    for x in range(6, 96, 12):
        d.line((x, 0, x, 95), fill=(45, 37, 31))
    cobbles = surface((154, 147, 132), 120, 5, 4)
    d = ImageDraw.Draw(cobbles)
    for j in range(12):
        y = j * 10
        d.line((0, y, 119, y), fill=(85, 82, 73))
        for x in range((j % 2) * 7, 120, 15):
            d.line((x, y, x - 1, y + 10), fill=(91, 87, 78))
    SCALE.update({"hv-lime": (4.8, 4.8), "hv-copper": (3.4, 4.5)})
    return Atlas(
        512,
        {
            "hv-lime": lime,
            "hv-copper": copper,
            "hv-shutter": shutters,
            "hv-glass": glass,
            "hv-timber": timber,
            "hv-setts": cobbles,
        },
        {
            "sandstone": (158, 149, 126),
            "hv-sill": (173, 165, 143),
            "hv-oak": (70, 55, 43),
            "hv-iron": (55, 55, 49),
            "hv-lead": (80, 83, 78),
            "hv-eaves": (187, 184, 169),
            "hv-gilt": (199, 157, 71),
            "hv-dark": (40, 35, 29),
            "hv-cap": (137, 83, 61),
            "hv-stone": (163, 156, 140),
            "hv-coping": (211, 207, 190),
        },
    )


def plank(face, cx, base, w, h, back, depth, material):
    outline = arch(cx, base, w, h, "square")
    face.strip(outline, outline, back, depth, "hv-oak")
    face.fill(Polygon(outline), material, depth, (cx - w / 2, base, w, h))


def window(face, x, z, *, short=False, grated=False):
    w, h = (1.20, 1.58) if short else (1.27, 1.88)
    if not face.opening(x, z, w, h, infill="hv-glass", trim="hv-sill", depth=0.24, frame=0.10):
        return
    face.ledge(x, z - 0.055, w + 0.13, 0.095, 0.14, "hv-sill")
    face.ledge(x, z + h - 0.025, w + 0.12, 0.09, 0.11, "hv-sill")
    # Two leaves open against the limewash, with pins and catches at their edges.
    for sign in (-1, 1):
        cx = x + sign * 0.72 * w
        plank(face, cx, z + 0.07, 0.42 * w, h - 0.12, 0.02, 0.09, "hv-shutter")
        for fraction in (0.12, 0.86):
            face.relief(arch(cx - sign * 0.16 * w, z + h * fraction, 0.085, 0.047, "square"), 0.12, "hv-iron", 0.09)
    for u, v, width, height in [(x, z + 0.09, 0.075, h - 0.18), (x, z + h * 0.49, w - 0.18, 0.088)]:
        face.relief(arch(u, v, width, height, "square"), -0.14, "hv-oak", -0.24)
    if grated:
        # Bowed wrought-iron bars with a lozenge between each pair.
        for dx in (-0.39, -0.13, 0.13, 0.39):
            path = [(x + dx, z + h * v) for v in (0.07, 0.34)]
            path.extend(
                (x + dx + (0.062 if dx in (-0.39, 0.13) else -0.062) * offset, z + h * v)
                for v, offset in [(0.42, 1), (0.50, 1), (0.57, 0), (0.67, 0), (0.76, 1), (0.92, 0)]
            )
            outline = [(u - 0.017, v) for u, v in path] + [(u + 0.017, v) for u, v in reversed(path)]
            face.fill(Polygon(outline), "hv-iron", -0.025)
        for v in (0.12, 0.84):
            face.relief(arch(x, z + h * v, w - 0.19, 0.035, "square"), -0.02, "hv-iron", -0.075)


def vent(face, x, z):
    if face.opening(x, z, 0.92, 0.72, frame=0.12, trim="hv-sill", infill="hv-dark"):
        for dx in (-0.20, 0, 0.20):
            face.relief(arch(x + dx, z + 0.09, 0.035, 0.54, "square"), -0.07, "hv-iron", -0.20)


def facade(mesh, a, b, valley, bay, stair):
    # The upper storey reaches the re-entrant corner. Below it a shallow,
    # windowed flat face bridges the valley and ends in a copper saddle.
    face = plane_at(mesh, (a + b) / 2, unit(b - a), np.linalg.norm(b - a), -4, EAVES)
    mid = face.flat(at((a + b) / 2, 0))[0]
    # The bay lies roughly five metres from the tip. Stair flights put the
    # entrance wing's two lower landings at different levels from the chambers.
    toward_tip = unit((b if np.linalg.norm(b) > np.linalg.norm(a) else a) - valley)
    x = face.flat(at(valley + toward_tip * 6.25, 0))[0]
    window(face, x, 13.82, short=True)
    window(face, x, 9.58 if stair else 6.87)
    window(face, x, 3.46 if stair else 0.99, grated=True)
    if bay != 0 or stair:
        vent(face, x, -0.01)
    face.finish("hv-lime")
    lo, _, hi, _ = face.shape.bounds
    face.ledge(mid, EAVES - 0.25, hi - lo, 0.23, 0.14, "hv-eaves")


def walls(mesh):
    for i, (tip, a, b) in enumerate(BAYS):
        end = BAYS[(i + 1) % 6, 0]
        u, v = unit(a - tip), unit(b - end)
        # Intersect the two straight upper walls to recover the sharp notch.
        s = np.linalg.solve(np.column_stack((u, -v)), end - tip)[0]
        valley = tip + s * u
        facade(mesh, tip, valley, valley, i, False)
        # The stair wing is the northern flank of the entrance.
        facade(mesh, valley, end, valley, i, i == 0)
        return_wall = plane_at(mesh, (a + b) / 2, unit(b - a), np.linalg.norm(b - a), -4, 11.82)
        x = np.mean(return_wall.shape.bounds[::2])
        # On the entrance axis the sill sits just above the vestibule's copper ridge.
        window(return_wall, x, 5.67 if i == 0 else 6.87)
        if i:
            window(return_wall, x, 0.99, grated=True)
            vent(return_wall, x, -0.01)
        return_wall.finish("hv-lime")
        # A slim plaster flue rises from the two sloping flashing pieces.
        neck_a, neck_b = valley + 0.34 * (a - valley), valley + 0.34 * (b - valley)
        neck = plane_at(
            mesh, (neck_a + neck_b) / 2, unit(b - a), np.linalg.norm(neck_b - neck_a), 11.8, EAVES + 0.92
        )
        neck.finish("hv-lime")
        saddle = np.array([at(a, 11.82), at(b, 11.82), at(valley, 12.34)])
        mesh.face(saddle, "hv-lead")
        upper = np.array([neck_a, neck_b, valley])
        for p, q in edges(upper):
            mesh.wall(p, q, EAVES - 0.02, EAVES + 0.94, "hv-coping")
            mesh.wall(p, q, EAVES + 0.94, EAVES + 1.05, "hv-lead")
            mesh.face([at(p, EAVES + 1.05), at(q, EAVES + 1.05), at(upper.mean(0), EAVES + 1.24)], "hv-lead")
        # At each projecting point the gutter runs into a downpipe.
        edge = unit(tip)
        centre = tip + 0.07 * edge
        rod(mesh, at(centre, -2.5), at(centre, EAVES - 0.36), 0.077, "hv-lead", 8)
        rod(mesh, at(centre, EAVES - 0.36), at(centre + 0.45 * edge, EAVES - 0.02), 0.105, "hv-lead", 8)


def dormer(mesh, ring, u, v, upper):
    # Place both rows on the actual survey slope. The shed's cheek triangles
    # disappear into the roof and the dark vent sits beneath its overhanging lip.
    a, b, p = ring
    middle = ((1 - u) * a + u * b) * (1 - v) + v * p
    right = unit(b[:2] - a[:2])
    inward = np.array([-right[1], right[0]])
    n = np.cross(b - a, p - a)
    pitch = -np.dot(n[:2], inward) / n[2]
    width, rise = (1.05, 0.59) if upper else (1.25, 0.72)

    def point(dx, back, up):
        return at(middle[:2] + dx * right + back * inward, middle[2] + back * pitch + up)

    reach = rise / (pitch - 0.28)
    for side in (-1, 1):
        x = side * width / 2
        cheek = [point(x, 0, 0), point(x, reach, 0), point(x, 0, rise)]
        mesh.face(cheek if side == 1 else cheek[::-1], "hv-lead")
    front = [
        point(-width / 2, 0, -0.02),
        point(width / 2, 0, -0.02),
        point(width / 2, 0, rise),
        point(-width / 2, 0, rise),
    ]
    mesh.face(front, "hv-dark")
    for h in (0.18, 0.34):
        mesh.face(
            [
                point(-width * 0.45, -0.016, h),
                point(width * 0.45, -0.016, h),
                point(width * 0.45, -0.016, h + 0.035),
                point(-width * 0.45, -0.016, h + 0.035),
            ],
            "hv-lead",
        )
    mesh.face(
        [
            point(-width * 0.57, -0.11, rise + 0.14),
            point(width * 0.57, -0.11, rise + 0.14),
            point(width * 0.57, reach + 0.13, 0.015),
            point(-width * 0.57, reach + 0.13, 0.015),
        ],
        "hv-lead",
    )


def decorate(face, index, kind, ring, ident):
    if index < 12:
        face.textured(face.shape, "hv-copper")
        dormer(face.mesh, ring, 0.54, 0.12, False)
        dormer(face.mesh, ring, 0.48, 0.55, True)
        a, b = ring[:2]
        # Close the soffit between the projecting survey roof and OSM walls.
        ea, eb = at(a[:2], a[2] - 0.11), at(b[:2], b[2] - 0.11)
        face.mesh.face([ea, eb, b, a], "hv-lead")
        face.mesh.face([eb, ea, at(0.91 * a[:2], ea[2]), at(0.91 * b[:2], eb[2])], "hv-eaves")
    elif 25 <= index <= 28:
        face.textured(face.shape, "hv-copper")
    elif index >= 29 and kind == 0:
        if index == 31:
            porch(face)
        face.finish("hv-lime")
        a, _, b, top = face.shape.bounds
        face.ledge((a + b) / 2, top - 0.17, b - a, 0.18, 0.11, "hv-lead")


def porch(face):
    a, _, b, top = face.shape.bounds
    x = (a + b) / 2
    sill = 0.52
    for corner in (a + 0.065, b - 0.065):
        rod(face.mesh, face.lift((corner, -0.3), 0.07), face.lift((corner, top - 0.18), 0.07), 0.06, "hv-lead", 8)
        face.ledge(corner, top - 0.33, 0.16, 0.19, 0.15, "hv-lead")
    face.opening(x, sill, 1.58, 2.24, infill="hv-dark", trim="hv-sill", frame=0.13, depth=0.42)
    # Open timber leaves, with the plank grain behind the strapwork.
    for sign in (-1, 1):
        cx = x + sign * 1.07
        plank(face, cx, sill + 0.035, 0.66, 2.14, 0.02, 0.12, "hv-timber")
        for h in (0.21, 1.08, 1.91):
            face.ledge(cx, sill + h, 0.56, 0.07, 0.155, "hv-oak")
        face.ledge(cx - sign * 0.23, sill + 1.18, 0.075, 0.14, 0.16, "hv-iron")
    face.ledge(x, 2.81, 0.61, 0.16, 0.046, "hv-sill")
    # Shallow concentric steps with cut-stone nosings and inset paving.
    for width, run, z in [(3.72, 1.34, 0.19), (3.36, 1.04, 0.36), (3.02, 0.76, sill)]:
        angles = np.linspace(math.pi, 0, 31)
        arc = np.array([face.lift((x + width / 2 * math.cos(t), z), run * math.sin(t) - 0.03) for t in angles])
        for p, q in zip(arc[:-1], arc[1:]):
            face.mesh.wall(p[:2], q[:2], -0.40, z, "hv-stone")
        centre = face.lift((x, z), -0.035)
        for p, q in zip(arc[:-1], arc[1:]):
            xy = [centre, p, q]
            uv = [((pt[0] - centre[0]) / 4 + 0.5, (pt[1] - centre[1]) / 4 + 0.5) for pt in xy]
            face.mesh.face(xy, "hv-setts", uv)


def avenue_gate(mesh):
    # Draw the arch on the mapped enclosure, with the two iron leaves folded
    # back into the court. Only the width of the arch is cleared for walking.
    a, centre, b = GATE_LINE
    right = unit(b - a)
    outward = np.array([right[1], -right[0]])
    along = np.dot(b - a, right)
    width, top = 2.56, 3.63
    front = plane_at(mesh, centre + 0.30 * outward, right, along, -0.55, top)
    back = plane_at(mesh, centre - 0.30 * outward, -right, along, -0.55, top)
    for f in (front, back):
        mid = np.mean(f.shape.bounds[::2])
        cut = arch(mid, -0.60, width, 3.54, "round")
        f.cuts.append(Polygon(cut))
        # The rendered side walls meet the existing enclosure either side of the arch.
        for sign in (-1, 1):
            wing = arch(mid + sign * (along / 2 + 2.25) / 2, 2.50, (along / 2 - 2.25), top - 2.49, "square")
            f.cuts.append(Polygon(wing))
        f.finish("hv-lime")
        if f is front:
            f.strip(cut, cut, 0, -0.60, "hv-stone")
    for lo, hi, z in [(-along / 2, -2.25, 2.50), (-2.25, 2.25, top), (2.25, along / 2, 2.50)]:
        for side in (-1, 1):
            pts = [
                at(centre + u * right + v * outward, h)
                for u, v, h in [(lo, side * 0.42, z), (hi, side * 0.42, z), (hi, 0, z + 0.21), (lo, 0, z + 0.21)]
            ]
            mesh.face(pts if side == 1 else pts[::-1], "hv-cap")
        if z == top:
            for u, sign in [(lo, -1), (hi, 1)]:
                profile = [
                    at(centre + u * right + v * outward, h)
                    for v, h in [(-0.30, 2.48), (0.30, 2.48), (0.30, z), (0, z + 0.21), (-0.30, z)]
                ]
                mesh.face(profile if sign == -1 else profile[::-1], "hv-lime")
    for sign in (-1, 1):
        hinge = centre + sign * 1.28 * right - 0.25 * outward
        for d in np.linspace(0.035, 1.23, 9):
            pt = hinge - d * outward
            rod(mesh, at(pt, 0.04), at(pt, 2.08 + 0.25 * math.sin(math.pi * d / 1.26)), 0.021, "hv-iron", 5)
        for z in (0.17, 0.97, 2.07):
            rod(mesh, at(hinge, z), at(hinge - 1.25 * outward, z), 0.027, "hv-iron", 5)
    passage = [
        list(centre + u * right + v * outward)
        for u, v in [(-1.27, -1.30), (1.27, -1.30), (1.27, 1.30), (-1.27, 1.30)]
    ]
    return {"walkingFloor": {"pavement": [[passage]], "walls": [], "replacedWalls": [GATE_LINE.tolist()]}}


def finish(mesh):
    walls(mesh)
    apex = 399.001 - SITE[-1]
    lathe(mesh, -0.02, -0.02, [(apex - 0.23, 0.13), (apex + 0.76, 0.092)], "hv-lead", 10)
    lathe(
        mesh,
        -0.02,
        -0.02,
        [
            (apex + 0.68, 0.09),
            (apex + 0.83, 0.24),
            (apex + 0.99, 0.32),
            (apex + 1.15, 0.26),
            (apex + 1.24, 0.088),
            (apex + 1.48, 0.055),
            (apex + 1.90, 0),
        ],
        "hv-gilt",
        16,
    )
    return avenue_gate(mesh)


if __name__ == "__main__":
    print(json.dumps(build(SITE, textures(), square_crs()), separators=(",", ":")))
