"""Old Town Hall houses and chapel, cut into the original IPR wall and roof planes."""

import math
import sys

import numpy as np
from craft import COLORS, FRAMES, HERE, ROOT, Atlas, rod, square_crs, survey_buildings
from ipr_buildings import krovak_to_local
from PIL import Image, ImageDraw
from shapely.geometry import Polygon

sys.path.insert(0, str(ROOT / "assets/prague-castle"))
import itertools

from masonry import Plane, arch
from materials import SCALE


def textures():
    images = {
        key: Image.open(HERE / f"{key}.webp").convert("RGB")
        for key in (
            "astrolabe",
            "calendar",
            "clock-carving",
            "calendar-rim",
            "astrolabe-rim",
            "gothic-portal",
        )
    }
    rng = np.random.default_rng(1338)
    y, x = np.indices((384, 384))
    for mat, base, size in [
        ("clay", (155, 78, 54), (20, 17)),
        ("roof-slate", (71, 76, 80), (27, 21)),
    ]:
        h, w = size
        # The sample wraps on both axes at staggered, half-lapped courses.
        rows, cols = round(384 / h), round(384 / w)
        yy = y * rows / 384
        xx = x * cols / 384 + (yy.astype(int) % 2) * 0.5
        yyf, xxf = yy % 1, xx % 1
        grain = rng.normal(0, 3.8, x.shape)
        grain += rng.uniform(-12, 12, (rows, cols))[yy.astype(int), xx.astype(int) % cols]
        grain -= (yyf < 0.05) * 22 + (xxf < 0.027) * 15
        grain += ((yyf >= 0.05) & (yyf < 0.09)) * 7
        if mat == "clay":
            grain += 9 * np.cos(xxf * math.tau)
        images[mat] = Image.fromarray(np.uint8(np.clip(base + grain[:, :, None], 0, 255))).resize(
            (192, 192), Image.Resampling.LANCZOS
        )
    images["coursed"] = (
        Image.open(HERE / "clock-ashlar.webp").convert("RGB").resize((384, 384), Image.Resampling.LANCZOS)
    )
    # Rubble and mortar from a small patch of the shaft, repeated at masonry scale.
    images["rubble"] = Image.open(HERE / "hall-masonry.webp").convert("RGB")
    SCALE.update(
        {"coursed": (5.1, 4.65), "rubble": (1.85, 1.7), "clay": (3.4, 3.5), "roof-slate": (3.8, 3.1)}
    )
    for mat, col in [
        ("chalk", (219, 208, 186)),
        ("terracotta", (186, 114, 85)),
        ("parchment", (228, 213, 176)),
    ]:
        images[mat] = Image.fromarray(np.uint8(np.clip(col + rng.normal(0, 2.8, (192, 192, 1)), 0, 255)))
        SCALE[mat] = (2.8, 2.8)
    for name in ("glazing", "chapel-glass", "oak-door", "council-glass"):
        im = Image.new("RGB", (192, 256))
        draw = ImageDraw.Draw(im)
        if name == "oak-door":
            for j in range(4):
                for i in range(2):
                    a, b = 96 * i, 64 * j
                    draw.rectangle((a, b, a + 95, b + 63), fill=(73, 52, 39))
                    for k, colour in [(5, (102, 78, 55)), (8, (49, 37, 31)), (11, (88, 63, 46))]:
                        draw.rectangle((a + k, b + k, a + 95 - k, b + 63 - k), outline=colour, width=2)
            draw.ellipse((82, 133, 87, 139), fill=(186, 145, 66))
        else:
            cols, rows = (3, 5) if name == "glazing" else (7, 10)
            for j in range(rows):
                for i in range(cols):
                    value = int(rng.integers(-9, 9)) + 12 * (1 - j / rows)
                    c = (69, 81, 89) if name == "glazing" else (77, 80, 84)
                    a, b = i * 192 / cols, j * 256 / rows
                    draw.rectangle(
                        (a, b, a + 192 / cols, b + 256 / rows),
                        fill=tuple(int(v + value) for v in c),
                        outline=(62, 54, 46),
                        width=3,
                    )
                    if name == "council-glass" and (i + j) % 3 == 0:
                        draw.polygon([(a - 3, b), (a, b - 5), (a + 3, b), (a, b + 5)], fill=(216, 184, 114))
        images[name] = im
    kriz = Image.open(HERE / "kriz-house.webp")
    images["arms"] = kriz.crop((167, 202, 241, 266))
    images["inscription"] = kriz.crop((142, 282, 265, 311))
    images["frieze"] = kriz.crop((5, 12, 145, 52))
    apostles = Image.open(HERE / "apostles.webp")
    images["apostle-shutter"] = apostles.crop((51, 74, 102, 125))
    images["angel"] = apostles.crop((121, 61, 186, 128))
    images["clock-face"] = Image.open(HERE / "tower-dial.webp").convert("RGB")
    images["effigies"] = Image.open(HERE / "effigies.webp").convert("RGB")
    return Atlas(
        2048,
        images,
        {
            **COLORS,
            "dark-stone": (88, 80, 67),
            "oak": (85, 66, 52),
            "flag-blue": (56, 83, 121),
            "flag-red": (176, 46, 45),
        },
    )


def rows(face, centres, base, width, height, style="square", **kwargs):
    lo, _, hi, _ = face.shape.bounds
    for fraction in centres:
        cx = lo + fraction * (hi - lo)
        if face.opening(cx, base, width, height, style=style, **kwargs):
            face.ledge(cx, base - 0.12, width + 0.24, 0.16, 0.21, "carving")


def cornice(face, z, depth=0.30):
    lo, _, hi, _ = face.shape.bounds
    for dz, h, d in [(0, 0.12, 0.12), (0.12, 0.15, depth), (0.27, 0.10, depth + 0.07)]:
        face.ledge((lo + hi) / 2, z + dz, hi - lo + 0.05, h, d)


def flag(face, s):
    p = lambda x, z, d: face.lift([(x, z)], d)[0]
    rod(face.mesh, p(s, 9.3, 0.03), p(s, 11.4, 0.95), 0.038, "oak")
    # Two stripes share their seam as the banner folds out from the staff.
    mast = np.array(
        [
            [s, 11.38, 0.94],
            [s + 0.13, 10.88, 1.0],
            [s + 0.18, 10.34, 0.86],
            [s + 0.32, 9.78, 0.97],
            [s + 0.25, 9.20, 0.83],
        ]
    )
    hem = np.array(
        [
            [0.09, -0.48, -0.17],
            [0.24, -0.38, -0.16],
            [0.27, -0.28, -0.04],
            [0.24, -0.28, 0.08],
            [0.14, -0.37, 0.13],
        ]
    )
    for i, material in enumerate(["gold", "flag-red"]):
        edge = mast + hem * i
        for j in range(len(edge) - 1):
            q = [p(*point) for point in (edge[j], edge[j + 1], edge[j + 1] + hem[j + 1], edge[j] + hem[j])]
            face.mesh.face(q, material)
            face.mesh.face(q[::-1], material)


def gothic_portal(face, cx):
    # Profiles trace the four nested archivolts in the close-up. The separate
    # profiles, canopy and door leaf preserve their depth from an oblique view.
    profiles = [
        (192, 154, 245, 404, 0.11),
        (173, 190, 259, 407, 0.28),
        (149, 214, 278, 416, 0.18),
        (130, 237, 295, 424, 0.34),
        (102, 274, 319, 407, 0.20),
    ]

    def trace(width, apex, bend, spring):
        left = np.array(
            [
                (200 - width, 560),
                (200 - width, spring),
                (200 - width * 0.96, spring - 55),
                (200 - width * 0.82, bend + 23),
                (200 - width * 0.60, bend - 5),
                (200 - width * 0.33, apex + 29),
                (200, apex),
            ]
        )
        return np.vstack((left, np.column_stack((400 - left[-2::-1, 0], left[-2::-1, 1]))))

    def coord(q):
        return np.column_stack((cx + (q[:, 0] - 200) * 0.0107, 1.58 + (560 - q[:, 1]) * 0.0108))

    def uv(q):
        return np.column_stack((q[:, 0] / 402, (q[:, 1] - 15) / 545)).clip(0, 1)

    inner = trace(*profiles[-1][:4])
    door = coord(inner)
    base = 0.16
    opening = Polygon([[door[0, 0], base], *door, [door[-1, 0], base]])
    face.cuts.append(opening)
    for (w, a, b, spring, d), (w2, a2, b2, spring2, d2) in itertools.pairwise(profiles):
        p = trace(w, a, b, spring)
        q = trace(w2, a2, b2, spring2)
        for i in range(len(p) - 1):
            # The crown is traversed clockwise in elevation.
            pixels = np.array([p[i + 1], p[i], q[i], q[i + 1]])
            xyz = np.vstack((face.lift(coord(pixels[:2]), d), face.lift(coord(pixels[2:]), d2)))
            face.mesh.face(xyz, "gothic-portal", uv(pixels))
    centre = np.array([200, 520])
    for i in range(len(inner) - 1):
        q = np.array([centre, inner[i + 1], inner[i]])
        face.mesh.face(face.lift(coord(q), -0.36), "gothic-portal", uv(q))
    q = np.array([centre, inner[0], inner[-1]])
    face.mesh.face(face.lift(coord(q), -0.36), "gothic-portal", uv(q))
    jamb = np.array(opening.exterior.coords)[-2::-1]
    face.strip(jamb, jamb, 0.20, -0.36, "dark-stone")
    door_w = door[-1, 0] - door[0, 0]
    face.fill(
        Polygon(arch(cx, base, door_w, 1.58 - base, "square")),
        "oak-door",
        -0.36,
        (cx - door_w / 2, base, door_w, 1.58 - base),
    )
    for sign in (-1, 1):
        p = cx + sign * 1.63
        face.ledge(p, base, 0.85, 1.45, 0.22, "sandstone")
        face.ledge(cx + sign * 1.87, 3.54, 0.21, 2.52, 0.25, "dark-stone")
    # Central pinnacle with a leafy cap and the little spires on either side.
    for u, v, w, h in [(200, 91, 0.59, 1.45), (49, 201, 0.24, 1.10), (353, 201, 0.24, 1.10)]:
        x, z = coord(np.array([[u, v]]))[0]
        outline = np.array(
            [
                [-0.48, -0.5],
                [0.48, -0.5],
                [0.36, -0.10],
                [0.5, 0.12],
                [0.23, 0.20],
                [0.10, 0.42],
                [0, 0.5],
                [-0.10, 0.42],
                [-0.23, 0.20],
                [-0.5, 0.12],
                [-0.36, -0.10],
            ]
        ) * [w, h] + [x, z]
        shape = Polygon(outline)
        face.relief(outline, 0.29, "dark-stone")
        face.fill(shape, "gothic-portal", 0.30, (cx - 2.14, 1.58, 4.3014, 5.886))


def houses(face, index):
    lo, _, hi, ztop = face.shape.bounds
    span = hi - lo
    mid = (lo + hi) / 2
    if index == 49:  # Wolflin house with the late Gothic portal beside the clock.
        for z, h in [(8.0, 2.95), (12.97, 2.62)]:
            rows(face, [0.13, 0.37, 0.62, 0.86], z, 1.53, h, trim="dark-stone", infill="glazing")
        rows(face, [0.16], 0.15, 2.68, 4.0, "round", depth=0.45, infill="oak-door")
        rows(face, [0.49], 1.2, 2.12, 3.8, infill="glazing", trim="dark-stone")
        # Carved window surround, iron grille and the heraldic shields on the entrance floor.
        window = lo + 0.49 * span
        for dx in [-1.12, 1.12]:
            face.ledge(window + dx, 1.13, 0.20, 3.98, 0.24, "dark-stone")
            face.ledge(window + dx, 4.76, 0.39, 0.27, 0.32, "carving")
        face.ledge(window, 4.99, 2.77, 0.22, 0.33, "dark-stone")
        for dx in np.linspace(-0.81, 0.81, 7):
            face.ledge(window + dx, 1.45, 0.027, 3.26, -0.09, "iron")
        for zz in np.linspace(1.58, 4.51, 7):
            face.ledge(window, zz, 1.86, 0.029, -0.08, "iron")
        for f, mat in [(0.10, "gold"), (0.28, "flag-red"), (0.63, "carving")]:
            x = lo + f * span
            face.relief(
                [(x - 0.22, 5.31), (x + 0.22, 5.31), (x + 0.20, 5.03), (x, 4.89), (x - 0.20, 5.03)], 0.10, mat
            )
        face.bands.append((0, 0.48, "coursed"))
        cx = lo + 0.81 * span
        gothic_portal(face, cx)
        for f in [0.25, 0.75]:
            flag(face, lo + span * f)
        cornice(face, 16.75)
        return "chalk"
    if index == 48:  # Kříž house. The large three-light Renaissance window has gilded grilles.
        for f in (0.35, 0.65):
            rows(face, [f], 0.25, 2.30, 3.16, "round", infill="oak-door", trim="sandstone")
        rows(face, [0.10, 0.90], 1.1, 1.34, 1.78, infill="glazing")
        rows(face, [0.125, 0.375, 0.625, 0.875], 11.34, 1.69, 3.62, infill="glazing")
        for dx, w, h in [(-2.01, 1.48, 2.62), (0, 2.30, 3.25), (2.01, 1.48, 2.62)]:
            face.opening(mid + dx, 4.92, w, h, frame=0.19, depth=0.27, infill="council-glass")
        face.ledge(mid, 4.68, 6.34, 0.24, 0.31)
        face.ledge(mid, 8.17, 3.24, 0.72, 0.24)
        face.fill(
            Polygon(arch(mid, 8.28, 2.9, 0.45, "square")), "inscription", 0.25, (mid - 1.45, 8.28, 2.9, 0.45)
        )
        face.relief(arch(mid, 8.94, 3.31, 1.43, "round"), 0.18, "carving")
        face.fill(Polygon(arch(mid, 9.03, 1.34, 1.18, "round")), "arms", 0.20, (mid - 0.67, 9.03, 1.34, 1.18))
        for dx in [-3.02, 3.02, -1.69, 1.69]:
            face.ledge(mid + dx, 4.8, 0.17, 3.36, 0.28)
            face.relief([(mid + dx - 0.16, 8.14), (mid + dx + 0.16, 8.14), (mid + dx, 8.9)], 0.18, "carving")
        for i in range(8):
            w = span / 8
            x = lo + w * i
            face.fill(
                Polygon(arch(x + w / 2, 15.95, w, 0.68, "square")), "frieze", 0.035, (x, 15.95, w, 0.68)
            )
        cornice(face, 16.74)
        return "terracotta"
    if index == 70:  # The taller, pale house with the grouped tripartite windows.
        rows(face, [0.18, 0.46, 0.78], 0.15, 3.56, 4.8, "pointed", infill="oak-door", depth=0.52)
        rows(face, [0.17, 0.35, 0.68, 0.85], 6.65, 1.48, 2.96, infill="glazing")
        for f in [0.26, 0.74]:
            cx = lo + span * f
            for dx in [-1.22, 0, 1.22]:
                face.opening(cx + dx, 11.48, 1.30, 4.64, frame=0.10, infill="glazing")
            face.ledge(cx, 11.32, 4.21, 0.20, 0.27)
            face.ledge(cx, 16.20, 4.31, 0.27, 0.39)
        for z in [18.1, 20.55]:
            cornice(face, z)
        return "chalk"
    if index in (81, 86):
        rows(face, [0.52], 0.15, 2.92, 4.10, "round", infill="oak-door")
        for z in [6.8, 11.5]:
            rows(face, [0.29, 0.72], z, 1.3, 1.96, infill="glazing")
        rows(face, [0.5], 16.8, 0.88, 1.0, infill="glazing")
        cornice(face, 15.43)
        return "parchment"
    if index in (8, 12, 19, 54, 55, 63, 64):
        z = 17.91 if index in (8, 12, 19) else 21.6
        rows(face, [0.29, 0.71], z, 0.72, 1.68, "round", infill="glazing", trim="sandstone")
    elif span > 2.8 and ztop > 7:
        n = max(1, round(span / 3.3))
        for z in (1.15, 6.65, 11.45, 16.68):
            if z + 2.35 < ztop:
                rows(
                    face,
                    (np.arange(n) + 0.5) / n,
                    z,
                    min(1.63, span / n * 0.54),
                    2.52,
                    "pointed" if index == 45 else "square",
                    infill="glazing",
                )
    return "terracotta" if index == 12 else "chalk"


def surveyed_ranges(mesh):
    # The town hall is a single 290-face CityGML building. Keep its dormers,
    # offset roof ridges, northern returns and irregular courtyard elevations.
    project = krovak_to_local(square_crs())
    x, y, _, angle = FRAMES["radnice"]
    a = math.radians(angle)
    basis = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])

    def local(q):
        return np.column_stack(
            ((np.column_stack(project.transform(*q[:, :2].T)) - [x, y]) @ basis, q[:, 2] - 192)
        )

    faces = survey_buildings(["_80697"])["_80697"]
    for i, (kind, ring, holes) in enumerate(faces):
        # The alternative tower, clock case and projecting chapel have their own
        # closed geometry. The red return facing the square is part of the survey.
        if kind == 2 or not (i <= 97 or 131 <= i <= 145 or 189 <= i <= 195):
            continue
        p = local(ring)
        if np.linalg.norm(np.cross(p, np.roll(p, -1, axis=0)).sum(0)) < 0.001:
            continue
        face = Plane(mesh, p, [local(h) for h in holes])
        if face.shape.is_empty:
            continue
        if kind == 1:
            face.finish("clay" if p[:, 2].mean() > 13 else "roof-slate")
        elif i == 90:
            for z in [0.65, 7.48, 14.48]:
                rows(face, [0.26, 0.74], z, 2.40, 4.6, infill="glazing", trim="granite")
                cornice(face, z + 4.72)
            face.finish("terracotta")
        else:
            face.finish(houses(face, i))
