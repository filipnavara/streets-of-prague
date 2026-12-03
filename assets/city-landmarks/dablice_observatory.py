"""Ďáblice Observatory. Rebuild just the GLB and print its placement with
pipeline/.venv/bin/python assets/city-landmarks/dablice_observatory.py.
"""

import math
from itertools import pairwise

if __name__ == "__main__":
    import json
    from build import build
    from craft import square_crs

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial import cKDTree
from shapely import union_all
from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient

from craft import Atlas, ROOT, at, edges, lathe, rod, unit
from masonry import Plane, arch
from materials import SCALE

# The two pole vertices of IPR record 15128 define the centre line and rotation.
# The detached third dome, IPR 15176, is a separate building on the outcrop.
SHEET_BLOCK = "Krav"
SITE = ("dablice-observatory", "Hvězdárna Ďáblice", "5-8", [15128], (796.02056, 9035.77908), 22.090626, 325.0)
CENTRES = (-8.4827, 8.4827)
EAVES = 330.538 - SITE[-1]
FLOOR = 2.85
COPYRIGHT = "Survey © IPR Praha, CC BY 4.0. Entrance approach © OpenStreetMap contributors. Custom exterior and materials: Streets of Prague."


def textures():
    rng = np.random.default_rng(1956)
    # Periodic irregular, roughly coursed rubble with fine mortar and chipped arrises.
    w, h = 192, 144
    seeds = np.array(
        [
            (
                (i + (j % 2) * 0.5 + rng.uniform(-0.3, 0.3)) * w / 8 % w,
                (j + 0.5 + rng.uniform(-0.38, 0.38)) * h / 8,
            )
            for j in range(8)
            for i in range(8)
        ]
    )
    yy, xx = np.mgrid[:h, :w]
    sample = np.stack(
        [(xx + 1.4 * np.sin(yy * math.tau / 18)) % w, (yy + np.sin(xx * math.tau / 24)) % h], axis=-1
    )
    dist, ix = cKDTree(seeds, boxsize=(w, h)).query(sample, k=2)
    joint = dist[:, :, 1] - dist[:, :, 0]
    shades = np.array([[104, 98, 91], [136, 123, 108], [116, 113, 109], [146, 144, 136], [117, 101, 90]])
    stone = shades[rng.integers(len(shades), size=len(seeds))][ix[:, :, 0]]
    stone = np.where((joint < 1.05)[:, :, None], [158, 151, 135], stone)
    stone = np.uint8(np.clip(stone + rng.normal(0, 7, (h, w, 1)), 0, 255))
    yy, xx = np.mgrid[:96, :64]
    light = 25 * (1 - yy / 96) - 16 * np.exp(-(((yy - 66 - 8 * np.cos(xx / 24)) / 11) ** 2))
    glass = Image.fromarray(np.uint8([58, 76, 80] + light[:, :, None]))
    # Original interpretation of the astronomical notice board at the stair foot.
    poster = Image.new("RGB", (250, 184), (24, 41, 65))
    draw = ImageDraw.Draw(poster)
    for _ in range(280):
        draw.point((int(rng.integers(250)), int(rng.integers(184))), fill=(155, 176, 199))
    draw.ellipse((14, 53, 96, 135), fill=(188, 193, 184))
    for _ in range(70):
        x, y = rng.integers(18, 92), rng.integers(55, 132)
        if math.hypot(x - 55, y - 94) < 33:
            r = int(rng.integers(1, 5))
            draw.ellipse((x - r, y - r, x + r, y + r), fill=(151, 160, 157))
    font = ROOT / "trailer/media/DMSans-Medium.ttf"
    draw.text((10, 9), "HVĚZDÁRNA ĎÁBLICE", font=ImageFont.truetype(str(font), 22), fill="white")
    draw.text((117, 85), "planetum", font=ImageFont.truetype(str(font), 24), fill=(114, 198, 208))
    draw.rectangle((0, 163, 249, 183), fill=(44, 102, 117))
    notices = Image.new("RGB", (104, 64), (188, 192, 182))
    draw = ImageDraw.Draw(notices)
    for x, color in [(3, (236, 228, 202)), (37, (195, 220, 224)), (71, (234, 224, 215))]:
        draw.rectangle((x, 5, x + 29, 59), fill=color)
        draw.rectangle((x + 3, 10, x + 26, 19), fill=(100, 123, 136))
        for y in range(25, 50, 5):
            draw.line((x + 4, y, x + 23, y), fill=(154, 156, 151))
    planets = Image.new("RGB", (66, 112), (26, 44, 74))
    draw = ImageDraw.Draw(planets)
    draw.ellipse((17, 44, 48, 75), fill=(198, 180, 155))
    draw.arc((5, 47, 60, 70), 8, 193, fill=(232, 224, 206), width=3)
    draw.text((3, 8), "planetum", font=ImageFont.truetype(str(font), 13), fill=(122, 200, 201))
    SCALE.update({"dab-rubble": (3.4, 2.25), "dab-roughcast": (3.0, 3.0)})
    return Atlas(
        512,
        {
            "dab-rubble": Image.fromarray(stone),
            "glass": glass,
            "board": poster,
            "notices": notices,
            "planets": planets,
        },
        {
            "dab-roughcast": (228, 226, 214),
            "ochre": (207, 184, 142),
            "sash": (216, 218, 210),
            "iron": (65, 68, 64),
            "gutter": (82, 77, 70),
            "membrane": (163, 167, 162),
            "shell": (222, 226, 224),
            "seam": (188, 195, 196),
            "shutter": (231, 234, 232),
            "lining": (49, 52, 50),
            "steps": (165, 163, 154),
            "zinc": (146, 151, 147),
            "timber": (135, 107, 81),
            "telescope": (94, 116, 118),
            "lens": (54, 72, 81),
        },
    )


def aperture(face, cx, sill, width, height, door=False, panel=False):
    """Yellow reveal, recessed sash and a grille standing proud of the glass."""
    outline = arch(cx, sill, width, height, "square")
    throat = arch(cx, sill + 0.075, width - 0.15, height - 0.15, "square")
    pane = arch(cx, sill + 0.13, width - 0.27, height - 0.26, "square")
    face.cuts.append(Polygon(outline))
    face.strip(outline, throat, 0.016, 0.016, "ochre")
    face.strip(throat, throat, 0.016, -0.12, "ochre")
    face.strip(throat, pane, -0.12, -0.14, "sash")
    face.fill(Polygon(pane), "glass", -0.15, (cx - width / 2, sill, width, height))
    face.relief(arch(cx, sill + height * 0.57, width - 0.21, 0.055, "square"), -0.12, "sash", -0.15)
    if panel:
        face.relief(arch(cx, sill + 0.10, width - 0.17, height * 0.30, "square"), -0.11, "sash", -0.14)
    if door:
        handle = face.lift([(cx - width * 0.32, sill + 0.95), (cx - width * 0.32, sill + 1.13)], -0.045)
        rod(face.mesh, *handle, 0.021, "iron")
    else:
        for dx in np.linspace(-width / 2 + 0.17, width / 2 - 0.17, max(4, round(width / 0.19))):
            rod(
                face.mesh,
                *face.lift([(cx + dx, sill + 0.08), (cx + dx, sill + height - 0.08)], 0.028),
                0.012,
                "iron",
                5,
            )
        for z in [sill + 0.12, sill + height * 0.54, sill + height - 0.12]:
            rod(
                face.mesh,
                *face.lift([(cx - width / 2 + 0.05, z), (cx + width / 2 - 0.05, z)], 0.033),
                0.014,
                "iron",
                5,
            )
        face.ledge(cx, sill - 0.035, width + 0.05, 0.045, 0.087, "gutter")


def notice(face, cx, z, width, height, image):
    face.ledge(cx, z, width, height, 0.045, "zinc")
    face.fill(
        box(cx - width / 2 + 0.033, z + 0.035, cx + width / 2 - 0.033, z + height - 0.035),
        image,
        0.049,
        (cx - width / 2, z, width, height),
    )


def decorate(face, index, kind, ring, ident):
    if index != 0:
        return
    # The roof survey splits at both drums. Continue the hall inside the drums
    # and union their faceted walls so that each external jamb has clear depth.
    xy = ring[:, :2]
    hall = Polygon(
        [
            xy[0],
            xy[1],
            (CENTRES[0], 0),
            (CENTRES[0], xy[5, 1]),
            (CENTRES[1], xy[6, 1]),
            (CENTRES[1], 0),
            *xy[12:],
        ]
    )
    angles = np.arange(8) * math.tau / 8 + math.pi / 8
    octagon = 3.04 * np.column_stack((np.cos(angles), np.sin(angles)))
    outline = orient(union_all([hall, *(Polygon(octagon + [x, 0]) for x in CENTRES)]), 1)
    mesh = face.mesh
    for a, b in pairwise(np.array(outline.exterior.coords)):
        middle = (a + b) / 2
        wall = Plane(mesh, np.array([at(a, -0.90), at(b, -0.90), at(b, EAVES), at(a, EAVES)]))
        centre = wall.flat(np.array([at(middle, 0)]))[0, 0]
        width = np.linalg.norm(b - a)
        if width > 10 and middle[1] < 0:  # classroom and office facing the meadow
            for u in [-4.65, -2.95, 0.18, 2.70, 4.48]:
                aperture(wall, centre + u, 3.20, 1.05, 1.77)
            wall.ledge(centre - 0.98, 2.52, 0.16, 2.97, 0.024, "ochre")
        elif width > 10:  # north entrance at the top of the mapped flight
            door = wall.flat(np.array([[-0.35, middle[1], 0]]))[0, 0]
            aperture(wall, door, FLOOR, 1.15, 2.29, door=True, panel=True)
            notice(wall, door + 2.60, 3.00, 1.38, 0.82, "notices")
            notice(wall, door + 5.12, 3.03, 0.86, 1.55, "planets")
            wall.ledge(door, 5.26, 0.21, 0.095, 0.09, "sash")
        elif middle[1] > 4 and middle[0] < -7 and width > 2:
            notice(wall, centre, 2.78, 1.80, 1.78, "board")
        elif middle[0] > 9.8 and middle[1] > 3 and width > 4:
            aperture(wall, centre, 3.07, 1.24, 1.84)
        elif 2.1 < width < 2.5 and abs(middle[0]) > 6 and middle[1] < 3:
            east = middle[0] > 0
            balcony_door = east and middle[0] > 9 and middle[1] < -1
            aperture(
                wall,
                centre,
                FLOOR if east else 3.04,
                1.28,
                2.22 if east else 2.04,
                door=balcony_door,
                panel=east,
            )
            # Rendered piers run through the stone base of the lower western drum.
            lathe(mesh, *a, [(-0.90, 0.14), (EAVES - 0.13, 0.14)], "dab-roughcast", 10)
        wall.bands.append((-1.0, 2.53, "dab-rubble"))
        wall.finish("dab-roughcast")
    coping = orient(outline.buffer(0.11, join_style="mitre"), 1)
    for a, b in pairwise(coping.exterior.coords):
        mesh.wall(a, b, EAVES - 0.11, EAVES + 0.014, "gutter")
    Plane(mesh, np.array([at(p, EAVES + 0.014) for p in list(coping.exterior.coords)[:-1]])).finish("membrane")


def dome(mesh, x, radius, heading, open_slit):
    # The shutter tracks run in parallel planes, maintaining their separation at
    # the crown. Each side of the slit has a real cut edge and a dark inner skin.
    foot = EAVES + 0.27
    rise = 333.429 - SITE[-1] - foot - 0.085
    front = np.array([math.cos(heading), math.sin(heading), 0.0])
    across = np.array([-front[1], front[0], 0.0])
    up = np.array([0.0, 0.0, 1.0])
    centre = np.array([x, 0.0, foot])
    slit = math.asin(0.53 / radius)

    def surface(a, b, offset):
        normal = front * (math.cos(a) * math.cos(b)) + across * math.sin(a) + up * (math.cos(a) * math.sin(b))
        normal[2] *= radius / rise
        normal = unit(normal)
        p = (
            centre
            + front * (radius * math.cos(a) * math.cos(b))
            + across * (radius * math.sin(a))
            + up * (rise * math.cos(a) * math.sin(b))
        )
        return p + normal * offset, normal

    def patch(a0, a1, b0, b1, offset, material, na, nb, reverse=False):
        for al, ar in pairwise(np.linspace(a0, a1, na + 1)):
            for bl, br in pairwise(np.linspace(b0, b1, nb + 1)):
                corners = [(al, bl), (ar, bl), (ar, br), (al, br)]
                if ar > math.pi / 2 - 1e-6:
                    corners.pop(2)
                if al < -math.pi / 2 + 1e-6:
                    corners.pop(3)
                if reverse:
                    corners.reverse()
                p, n = zip(*(surface(a, b, offset) for a, b in corners))
                mesh.face(p, material, normals=-np.array(n) if reverse else n)

    lathe(
        mesh,
        x,
        0,
        [
            (EAVES + 0.015, radius - 0.04),
            (foot - 0.19, radius + 0.08),
            (foot - 0.16, radius + 0.11),
            (foot - 0.03, radius + 0.11),
            (foot, radius),
        ],
        "shell",
        48,
    )
    # A dark observing floor and the actual instrument can be seen through the east shutter.
    lathe(mesh, x, 0, [(foot + 0.006, radius - 0.05), (foot + 0.012, radius - 0.05)], "lining", 48)
    for left, right in [(-math.pi / 2, -slit), (slit, math.pi / 2)]:
        patch(left, right, 0, math.pi, 0.0, "shell", 13, 30)
        if open_slit:
            patch(left, right, 0, math.pi, -0.075, "lining", 9, 18, True)
    for a in [-slit, slit]:
        for b, c in pairwise(np.linspace(0, math.pi, 32)):
            pts = [surface(a, t, depth)[0] for t, depth in [(b, 0), (c, 0), (c, -0.085), (b, -0.085)]]
            mesh.face(pts if a < 0 else pts[::-1], "zinc")
    # The pressed metal gores have thin raised lap seams which stop at the shutter.
    for az in np.arange(1, 24) * math.tau / 24:
        if abs(math.sin(az)) * radius < 0.59:
            continue
        top = math.acos(0.56 / (radius * abs(math.sin(az))))
        for lo, hi in pairwise(np.linspace(0, top, 9)):
            pts = []
            for theta, elev in [(az - 0.004, lo), (az + 0.004, lo), (az + 0.004, hi), (az - 0.004, hi)]:
                radial = front * math.cos(theta) + across * math.sin(theta)
                pts.append(
                    centre
                    + radial * ((radius + 0.015) * math.cos(elev))
                    + up * ((rise + 0.015) * math.sin(elev))
                )
            mesh.face(pts, "seam")
    # Raised sliding leaves park either side of the slot on the eastern shell.
    for side in (-1, 1):
        lo, hi = sorted(
            (side * (slit * 0.66 if open_slit else 0.0), side * slit * (1.76 if open_slit else 1.08))
        )
        patch(lo, hi, 0, math.pi * 0.57, 0.086, "shutter", 3, 22)
        for a in [lo, hi]:
            for b, c in pairwise(np.linspace(0, math.pi * 0.57, 19)):
                pts = [surface(a, t, d)[0] for t, d in [(b, 0.018), (b, 0.086), (c, 0.086), (c, 0.018)]]
                mesh.face(pts if a == lo else pts[::-1], "seam")
    if not open_slit:
        # Folded lip over the closed leaves, sealing the crown between their tracks.
        patch(-0.012, 0.012, 0, math.pi * 0.57, 0.101, "shutter", 1, 22)
    patch(-slit, slit, math.pi * 0.56, math.pi, 0.026, "shell", 5, 17)
    for end in (-1, 1):
        p = centre + end * (radius + 0.05) * front
        rod(mesh, p - across * 0.87, p + across * 0.87, 0.044, "zinc", 6)
    if open_slit:
        axis = front * 0.72 + up * 0.69
        pivot = centre + up * 0.40
        rod(mesh, centre, pivot, 0.22, "iron", 12)
        rod(mesh, pivot - axis * 0.48, pivot + axis * 1.72, 0.18, "telescope", 16)
        rod(mesh, pivot + axis * 1.72, pivot + axis * 1.80, 0.19, "lens", 16)


def stairs(mesh):
    # OSM's two short flights and landing run east alongside the north wall.
    y0, y1 = 5.37, 7.00
    treads = []

    def slab(x0, x1, z):
        # The exposed cheek is rubble masonry with a thin concrete tread on top.
        mesh.box(x0, y0, x1, y1, -0.45, z, "steps")
        cheek = Plane(
            mesh,
            np.array(
                [
                    (x1, y1 + 0.008, -0.45),
                    (x0, y1 + 0.008, -0.45),
                    (x0, y1 + 0.008, z - 0.14),
                    (x1, y1 + 0.008, z - 0.14),
                ]
            ),
        )
        cheek.finish("dab-rubble")
        treads.append([z, [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]])

    x = -7.52
    heights = []
    flights = [(0.29, 4, 0.163), (1.12, 1, 0.0), (0.26, 11, 0.163), (2.70, 1, 0.0)]
    height = FLOOR - sum(count * rise for _, count, rise in flights)
    for length, count, rise in flights:
        for _ in range(count):
            height += rise
            slab(x, x + length, height)
            heights.append((x, height))
            x += length
    for y in (y0 + 0.095, y1 - 0.085):
        # Outer rail continues along the landing. The inner rail ends before the door.
        positions = [heights[i] for i in (0, 3, 4, 5, 10, 15)] + ([(x - 0.13, FLOOR)] if y > 6 else [])
        for u, z in positions:
            rod(mesh, (u, y, z), (u, y, z + 0.92), 0.025, "iron", 6)
        for (u, z), (v, h) in pairwise(positions):
            for dz in (0.48, 0.92):
                rod(mesh, (u, y, z + dz), (v, y, h + dz), 0.026, "iron", 6)
    return treads


def east_landing(mesh):
    # The timber platform projects from the south-east facet of the east drum.
    n = np.array([1.0, -1.0]) / math.sqrt(2)
    right = np.array([-n[1], n[0]])
    start = np.array([CENTRES[1], 0]) + n * (3.04 * math.cos(math.pi / 8) - 0.015)

    def board(a, b, low, high, material):
        u0, v0 = a
        u1, v1 = b
        ring = [start + right * u + n * v for u, v in [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]]
        for first, last in edges(np.array(ring)):
            mesh.wall(first, last, low, high, material)
        mesh.face([at(q, high) for q in ring], material)
        return np.array(ring).tolist()

    plan = board((-1.08, 0), (1.08, 1.52), FLOOR - 0.23, FLOOR, "timber")
    for u in [-1.03, 1.03]:
        for v in [0.04, 1.46]:
            board((u - 0.048, v - 0.048), (u + 0.048, v + 0.048), 0.3, FLOOR + 0.91, "timber")
        for z in [0.26, 0.54, 0.82]:
            board((u - 0.038, 0.02), (u + 0.038, 1.52), FLOOR + z, FLOOR + z + 0.12, "timber")
    for z in [0.26, 0.54, 0.82]:
        board((-1.08, 1.44), (1.08, 1.52), FLOOR + z, FLOOR + z + 0.12, "timber")
    return [FLOOR, plan]


def finish(mesh):
    dome(mesh, CENTRES[0], 2.56, math.radians(155), False)
    dome(mesh, CENTRES[1], 2.70, math.radians(-38), True)
    # Roof-mounted ventilation and the slim aerial seen from the north entrance.
    mesh.box(0.9, 0.6, 1.71, 1.06, EAVES + 0.02, EAVES + 0.64, "sash")
    for i in range(8):
        mesh.box(1.0, 0.585, 1.59, 0.608, EAVES + 0.15 + i * 0.053, EAVES + 0.17 + i * 0.053, "iron")
    for x, y in [(2.4, 2.4), (-4.3, 1.8)]:
        lathe(mesh, x, y, [(EAVES + 0.02, 0.13), (EAVES + 0.45, 0.13), (EAVES + 0.51, 0.18)], "zinc", 10)
    rod(mesh, (2.1, 3.8, EAVES), (2.1, 3.8, EAVES + 2.25), 0.024, "iron")
    flight = stairs(mesh)
    landing = east_landing(mesh)
    flight_plan = union_all([Polygon(ring) for _, ring in flight]).envelope
    return {
        "landmarkTreads": [*flight, landing],
        "walkingFloor": {
            "pavement": [[list(flight_plan.exterior.coords)[:-1]], [landing[1]]],
            "walls": [],
        },
    }


if __name__ == "__main__":
    print(json.dumps(build(SITE, textures(), square_crs()), separators=(",", ":")))
