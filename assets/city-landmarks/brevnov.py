"""Basilica of St Margaret, Břevnov. Local +X follows the nave towards the apse."""

import math

if __name__ == "__main__":
    import json

    from build import build
    from craft import square_crs

import itertools

import numpy as np
from craft import Atlas, lathe, rod
from landmark_geometry import inset
from ludmila_materials import clock, courses
from masonry import Plane, arch, plane_at, polygons
from materials import SCALE
from PIL import Image, ImageDraw
from shapely.geometry import LineString, Polygon
from shapely.geometry.polygon import orient
from statuary import figure

SITE = (
    "brevnov-basilica",
    "Bazilika svaté Markéty",
    "8-1",
    [74821],
    (-7813, 2794),
    9,
    325,
)
EAVE = 21.2
RIDGE = 31.9
BELL = np.array([20.0, 11.3])


def textures():
    rng = np.random.default_rng(1715)
    y, x = np.indices((192, 192))
    row = y // 16
    u = (x + (row % 2) * 8) % 16
    shoulder = (y + 3 * ((u - 7.5) / 8) ** 2) % 16
    tone = rng.normal(0, 7, (12, 12))[row, (x // 16 + (row % 2) * (u < 8)) % 12]
    tone += rng.normal(0, 2, x.shape) - 21 * (shoulder < 2) - 9 * (u == 0) + 3 * np.cos(u * math.tau / 16)
    tile = Image.fromarray(np.uint8(np.clip([164, 79, 56] + tone[:, :, None], 0, 255)))
    glass = Image.new("RGB", (96, 160))
    draw = ImageDraw.Draw(glass)
    for i in range(4):
        for j in range(8):
            shade = int(5 * math.cos(j + i * 0.6) + 2 * math.sin(j - i))
            draw.rectangle(
                (24 * i, 20 * j, 24 * i + 23, 20 * j + 19),
                fill=(65 + shade, 74 + shade, 77 + shade),
                outline=(43, 48, 47),
            )
    draw.line((48, 0, 48, 159), fill=(49, 45, 40), width=3)
    draw.line((0, 100, 95, 100), fill=(51, 46, 40), width=3)
    oak = Image.new("RGB", (96, 144), (83, 58, 46))
    draw = ImageDraw.Draw(oak)
    for x0 in (4, 50):
        for y0, h in ((4, 49), (60, 26), (93, 46)):
            draw.rectangle((x0, y0, x0 + 41, y0 + h), outline=(44, 35, 32), width=3)
            draw.rectangle((x0 + 4, y0 + 4, x0 + 37, y0 + h - 4), outline=(106, 79, 59), width=2)
    draw.line((48, 0, 48, 143), fill=(42, 34, 30), width=2)
    draw.ellipse((41, 79, 45, 84), fill=(181, 148, 88))
    SCALE.update({"brevnov-tiles": (3.15, 2.44), "brevnov-plinth": (4.8, 2.2)})
    return Atlas(
        512,
        {
            "brevnov-tiles": tile,
            "dial": clock(),
            "glass": glass,
            "oak": oak,
            "brevnov-plinth": courses(rng, np.array([168, 151, 127]), 4, 5, -17, 7).resize(
                (128, 128), Image.Resampling.LANCZOS
            ),
        },
        {
            "lime": (235, 230, 217),
            "trim": (247, 241, 225),
            "shade": (205, 199, 183),
            "sandstone": (158, 143, 121),
            "grit": (130, 116, 95),
            "statuary": (103, 99, 87),
            "recess": (49, 46, 42),
            "slat": (70, 67, 57),
            "copper": (85, 117, 107),
            "bright-copper": (100, 130, 118),
            "rib": (64, 89, 84),
            "gold": (213, 176, 90),
            "ridge": (153, 74, 51),
        },
    )


def oval(x, z, w, h):
    a = np.arange(32) * math.tau / 32
    return np.column_stack((x + w / 2 * np.cos(a), z + h / 2 * np.sin(a)))


def oculus(f, x, z, w, h, infill, depth=0.32):
    outer, inner = oval(x, z, w + 0.38, h + 0.38), oval(x, z, w, h)
    f.cuts.append(Polygon(outer))
    f.strip(outer, inner, 0.02, 0.12, "trim")
    f.strip(inner, inner, 0.12, -depth, "shade")
    f.fill(Polygon(inner), infill, -depth, (x - w / 2, z - h / 2, w, h))
    if infill == "recess":
        for dz in np.arange(-h / 2 + 0.16, h / 2, 0.21):
            half = w / 2 * math.sqrt(1 - (dz / (h / 2)) ** 2) * 0.97
            f.mesh.face(
                f.lift(
                    [
                        (x - half, z + dz - 0.045),
                        (x + half, z + dz - 0.045),
                        (x + half, z + dz + 0.035),
                        (x - half, z + dz + 0.035),
                    ],
                    -0.15,
                ),
                "slat",
            )


def order(f, x, width=0.97, rounded=False):
    """Ionic order on a raised stylobate, with projecting volutes and abacus."""
    f.ledge(x, 1.15, width + 0.22, 3.18, 0.28, "lime")
    f.ledge(x, 4.12, width + 0.40, 0.30, 0.38, "grit")
    if rounded:
        cx, cy = f.lift([[x, 0]], 0.12)[0, :2]
        r = width * 0.52
        lathe(
            f.mesh,
            cx,
            cy,
            [
                (4.42, r * 1.14),
                (4.62, r * 1.17),
                (4.82, r),
                (5.10, r * 0.94),
                (17.75, r * 0.84),
                (18.00, r),
                (18.17, r * 1.04),
            ],
            "trim",
            14,
        )
    else:
        f.ledge(x, 4.43, width + 0.19, 0.32, 0.32, "trim")
        f.relief(
            [
                (x - width / 2, 4.75),
                (x + width / 2, 4.75),
                (x + width * 0.43, 18.1),
                (x - width * 0.43, 18.1),
            ],
            0.22,
            "trim",
        )
    depth = 0.85 if rounded else 0.36
    f.ledge(x, 17.98, width + 0.18, 0.31, depth, "trim")
    for sign in (-1, 1):
        cx = x + sign * width * 0.48
        f.relief(oval(cx, 18.16, 0.53, 0.45), depth + 0.06, "shade")
        f.relief(oval(cx, 18.16, 0.35, 0.31), depth + 0.09, "trim", depth + 0.06)
        f.relief(oval(cx, 18.16, 0.14, 0.13), depth + 0.11, "shade", depth + 0.09)
    f.ledge(x, 18.33, width + 0.50, 0.22, depth + 0.10, "trim")


def nave_window(f, x, w=2.9, base=9.35, h=8.15):
    f.opening(
        x,
        base,
        w,
        h,
        style="round",
        infill="glass",
        trim="trim",
        frame=0.16,
        depth=0.44,
    )
    f.ledge(x, base - 0.13, w + 0.18, 0.15, 0.22, "sandstone")


def portal(f, x, west):
    w, h = (2.90, 6.1) if west else (2.55, 5.85)
    f.opening(x, -0.18, w, h, infill="oak", trim="sandstone", frame=0.18, depth=0.40)
    for sign in (-1, 1):
        xp = x + sign * (w / 2 + 0.13)
        f.ledge(xp, -0.16, 0.39, h, 0.31, "sandstone")
        f.ledge(xp, h - 0.44, 0.63, 0.31, 0.43, "grit")
    # Broken segmental pediment over the carved coat of arms / foundation tablet.
    for sign in (-1, 1):
        rim = [(x + sign * t * w, h + 0.22 + 0.86 * math.cos(t * 2.7)) for t in np.linspace(0.10, 0.69, 9)]
        f.relief(rim + [(u, z + 0.24) for u, z in reversed(rim)], 0.47, "sandstone")
    f.relief(oval(x, h + 0.25, 1.48 if west else 1.24, 1.28 if west else 0.74), 0.38, "grit")
    if west:
        for sign in (-1, 1):
            f.relief(
                [
                    (x + sign * 0.08, h + 0.76),
                    (x + sign * 0.59, h + 0.73),
                    (x + sign * 0.52, h + 0.20),
                    (x + sign * 0.29, h - 0.02),
                    (x + sign * 0.11, h + 0.22),
                ],
                0.45,
                "sandstone",
                0.37,
            )
        f.relief(
            [
                (x - 0.22, h + 0.78),
                (x + 0.22, h + 0.78),
                (x + 0.19, h + 1.11),
                (x, h + 1.34),
                (x - 0.19, h + 1.11),
            ],
            0.46,
            "sandstone",
        )
    else:
        oculus(f, x, 7.88, 0.93, 1.01, "recess")


def belfry_face(f, wide):
    lo, _, hi, _top = f.shape.bounds
    mid, w = (lo + hi) / 2, hi - lo
    if wide:
        f.opening(
            mid,
            24.9,
            2.85,
            4.55,
            style="round",
            trim="trim",
            infill="recess",
            depth=0.48,
        )
        for z in np.arange(25.24, 29.13, 0.29):
            span = min(2.40, 2 * math.sqrt(max(0, 1.26**2 - max(0, z - 28.0) ** 2)))
            f.relief(
                [
                    (mid - span / 2, z),
                    (mid + span / 2, z),
                    (mid + span / 2, z + 0.14),
                    (mid - span / 2, z + 0.14),
                ],
                -0.11,
                "slat",
                -0.43,
            )
        f.ledge(mid, 24.76, 3.24, 0.20, 0.28, "sandstone")
        oculus(f, mid, 31.0, 2.52, 2.52, "dial", 0.10)
    f.ledge(mid, 23.75, w + 0.14, 0.24, 0.25, "sandstone")
    # The tower cornice arches up over each dial. Fold copper flashing from
    # the outer lip to the springing of the bulb, closing all eight corners.
    xs = np.linspace(lo, hi, 13) if wide else [lo, hi]
    lifted = [
        (u, 32.15 + (0.76 * math.cos(math.pi * min(1, abs((u - mid) / 2.75)) / 2) ** 2 if wide else 0))
        for u in xs
    ]
    for dz, thick, depth, mat in [
        (0, 0.25, 0.27, "shade"),
        (0.25, 0.25, 0.45, "trim"),
        (0.50, 0.14, 0.53, "sandstone"),
    ]:
        band = [(u, z + dz) for u, z in lifted]
        f.relief(band + [(u, z + thick) for u, z in reversed(band)], depth, mat)
    for a, b in itertools.pairwise(lifted):
        rim = f.lift([(a[0], a[1] + 0.64), (b[0], b[1] + 0.64)], 0.53)
        f.mesh.face([*rim, [*BELL, 34.65]], "rib")
    f.finish("lime")


def decorate(f, index, kind, ring, ident):
    # The eight actual tower walls meet the abbey roof at differing heights.
    # The nave, gables and onion replace the survey's simplified solids.
    if index in (131, 133, 135, 137, 138, 139, 140, 141):
        belfry_face(f, index in (131, 135, 138, 140))


# Ground plan simplified along each architectural bay. The east bays follow the
# round presbytery; the west end and southwest entrance turn inward independently.
PLAN = np.array(
    [
        (-30.38, -5.75),
        (-30.8, -7.65),
        (-29.35, -10.0),
        (-27.2, -11.45),
        (-25.10, -11.65),
        (-24.63, -10.35),
        (-19.75, -10.38),
        (-19.45, -11.92),
        (-16.96, -11.70),
        (-16.90, -12.89),
        (1.43, -12.37),
        (1.39, -11.56),
        (4.06, -12.08),
        (4.37, -9.96),
        (8.02, -9.96),
        (8.44, -12.25),
        (11.16, -11.96),
        (13.63, -10.45),
        (18.27, -10.48),
        (23.55, -10.25),
        (27.68, -8.70),
        (30.43, -4.89),
        (31.34, -0.13),
        (30.47, 4.49),
        (27.36, 8.32),
        (24.89, 9.21),
        (14.84, 9.77),
        (3.48, 9.83),
        (1.70, 12.25),
        (-24.4, 12.25),
        (-27.8, 11.06),
        (-30.06, 9.14),
        (-30.94, 6.6),
        (-30.34, 5.62),
    ]
)


def footprint_face(mesh, a, b, low=-2.2, high=EAVE):
    ring = np.array([[*a, low], [*b, low], [*b, high], [*a, high]])
    return Plane(mesh, ring)


def facade(mesh, i, a, b):
    f = footprint_face(mesh, a, b)
    lo, _, hi, _ = f.shape.bounds
    x, w = (lo + hi) / 2, hi - lo
    doorway = i in (5, 33)
    if i == 33:  # west front
        portal(f, x, True)
        nave_window(f, x, 3.45, 9.64, 7.77)
        for off in (-4.60, 4.60):
            order(f, x + off, 1.08)
    elif i in (5, 13):  # southwest daily entrance and the Vintíř memorial bay
        nave_window(f, x, min(w - 0.38, 3.05))
        if doorway:
            portal(f, x, False)
        else:
            f.ledge(x, 0.38, 2.16, 4.00, 0.13, "sandstone")
            f.relief(oval(x, 2.62, 1.23, 2.06), 0.20, "grit", 0.13)
            f.ledge(x, 4.27, 2.40, 0.19, 0.25, "grit")
    elif i == 9:  # paired windows and blind oval panels below the south clock gable
        for off in (-0.242 * w, 0.242 * w):
            nave_window(f, x + off, 3.12)
            oculus(f, x + off, 6.82, 1.98, 3.42, "lime", 0.065)
        for off in (-w / 2 + 0.63, -1.23, 1.23, w / 2 - 0.63):
            order(f, x + off, 0.94)
    elif i in range(17, 25):
        if w > 3.1:
            nave_window(f, x, 2.10, 6.56, 6.34)
            oculus(f, x, 16.20, 2.24, 3.29, "glass", 0.39)
        order(f, lo + 0.27, 0.85)
    elif i in (1, 30, 32):
        order(f, x, 0.90)
    elif i in (3, 7, 11, 15):
        order(f, x, 1.13, rounded=True)
    elif i in (26, 28):
        for pos in np.linspace(lo + 3.1, hi - 3.1, 2 if i == 26 else 4):
            nave_window(f, pos, 2.48, 10.6, 6.85)
    f.bands.append((-2.2, 1.34, "brevnov-plinth"))
    f.finish("lime")
    # Continuous plinth and Ionic entablature, interrupted at the two portals.
    sections = [(lo, hi)] if not doorway else [(lo, x - 1.67), (x + 1.67, hi)]
    for left, right in sections:
        if right > left:
            for z, h, d, mat in [
                (4.00, 0.15, 0.13, "grit"),
                (4.15, 0.22, 0.23, "sandstone"),
            ]:
                f.ledge((left + right) / 2, z, right - left, h, d, mat)
    for z, h, d, mat in [
        (18.58, 0.22, 0.19, "shade"),
        (18.80, 0.24, 0.28, "trim"),
        (19.04, 0.74, 0.19, "lime"),
        (19.78, 0.24, 0.36, "shade"),
        (20.02, 0.37, 0.49, "trim"),
        (20.39, 0.28, 0.62, "lime"),
        (20.67, 0.33, 0.72, "trim"),
    ]:
        f.ledge(x, z, w + 0.045, h, d, mat)


# Centres are on the outside of each parapet, with the right axis as seen
# from the pavement. The same planes trim the adjoining main roof.
GABLES = [
    ((-30.47, -0.10), (0, -1), 22.2, 11.50, "west"),
    ((-7.75, -12.85), (1, 0.028), 18.3, 10.96, "clock"),
    ((-22.15, -10.50), (1, 0), 7.3, 7.17, "dormer"),
    ((6.20, -10.16), (1, 0), 7.3, 7.17, "dormer"),
]


def tiled(mesh, points, parapets=()):
    f = Plane(mesh, np.array(points))
    # Cut the pitch behind the pediment. Otherwise the overhanging tiles
    # project through the plaster and cover its lower mouldings.
    for mask in parapets:
        dz = -((mask - f.origin[:2]) @ f.normal[:2]) / f.normal[2]
        clip = Polygon(f.flat(np.column_stack((mask, f.origin[2] + dz))))
        if clip.intersects(f.shape):
            f.cuts.append(clip)
            # Close the cheeks where the interrupted pitch meets the flat apron.
            on_plan = Polygon(np.asarray(points)[:, :2])
            for a, b in zip(mask, np.roll(mask, -1, axis=0)):
                cut = LineString([a, b]).intersection(on_plan)
                if cut.geom_type != "LineString" or cut.is_empty or cut.length < 0.01:
                    continue
                edge = np.array(cut.coords)
                top = f.origin[2] - ((edge - f.origin[:2]) @ f.normal[:2]) / f.normal[2]
                bottom_a, bottom_b = [*edge[0], EAVE], [*edge[-1], EAVE]
                top_a, top_b = [*edge[0], top[0]], [*edge[-1], top[-1]]
                mesh.face([bottom_a, bottom_b, top_b], "lime")
                mesh.face([bottom_a, top_b, top_a], "lime")
    f.finish("brevnov-tiles")


def nave_roof(mesh):
    # Bridge the pilasters and recessed portals with uninterrupted roof slopes.
    # The main ridge stops above the centre of the round presbytery.
    eaves = inset(
        PLAN[[0, 1, 2, 3, 4, 9, 10, 16, 17, 19, 20, 21, 22, 23, 24, 25, 26, 28, 29, 30, 31, 32, 33]], -0.75
    )
    parapets = []
    roof_plan = Polygon(eaves)
    for xy, right, w, _, _kind in GABLES:
        centre = np.array(xy)
        right = np.array(right) / np.linalg.norm(right)
        normal = np.array([right[1], -right[0]])
        mask = np.array(
            [
                centre + right * u + normal * v
                for u, v in [(-w / 2, -0.12), (w / 2, -0.12), (w / 2, 4.0), (-w / 2, 4.0)]
            ]
        )
        parapets.append(mask)
        # Horizontal apron at the foot of the parapet covers the eaves below.
        for patch in polygons(roof_plan.intersection(Polygon(mask))):
            points = np.array(orient(patch, 1).exterior.coords[:-1])
            tiled(mesh, np.column_stack((points, np.full(len(points), EAVE + 0.01))))
    for a, b in zip(eaves, np.roll(eaves, -1, axis=0)):
        ra = [np.clip(a[0], -27.8, 21.8), -0.24, RIDGE]
        rb = [np.clip(b[0], -27.8, 21.8), -0.24, RIDGE]
        tiled(mesh, [[*a, EAVE], [*b, EAVE], rb], parapets)
        if abs(ra[0] - rb[0]) > 0.001 and abs(a[1] + 0.24) > 0.001:
            tiled(mesh, [[*a, EAVE], rb, ra], parapets)
        mesh.wall(a, b, 20.98, EAVE, "ridge")
    rod(mesh, (-27.8, -0.24, RIDGE), (21.8, -0.24, RIDGE), 0.13, "ridge", 10)
    # Low eyebrow vents: hoods rise gently out of the tiled pitch.
    for sign in (-1, 1):
        for x in (-19, -0.4, 12.5):
            if sign < 0 and x < 0:
                continue
            y = 5.2 * sign
            # Fit the hoods to the pitch on each side.
            # The north eave narrows at the choir, while the ridge stays level.
            eave_y = (12.95 if x < 2 else 10.55) if sign > 0 else -11.2
            z = RIDGE - (RIDGE - EAVE) * (y + 0.24) / (eave_y + 0.24)
            front = [
                np.array([x + t, y, z + 0.55 * (1 - (t / 0.86) ** 2)]) for t in np.linspace(-0.86, 0.86, 7)
            ]
            for a, b in itertools.pairwise(front):
                inner = np.array([x, y - sign * 0.65, z + 0.62])
                pts = [a, b, inner] if sign < 0 else [b, a, inner]
                mesh.face(pts, "ridge")
                mesh.face([a, b, [b[0], y, z - 0.16], [a[0], y, z - 0.16]][::sign], "recess")


def cubic(a, b, c, d, steps):
    return [
        (1 - t) ** 3 * np.array(a)
        + 3 * (1 - t) ** 2 * t * np.array(b)
        + 3 * (1 - t) * t * t * np.array(c)
        + t**3 * np.array(d)
        for t in np.linspace(0, 1, steps)
    ]


def gable(mesh, centre, right, width, height, face_kind):
    """Swept plaster shoulders, swept cornice and a roof running back to the nave."""
    right = np.array(right, dtype=float)
    normal = np.array([right[1], -right[0]])
    base = 20.99

    def point(dx, z, depth=0):
        return [*(centre + right * dx + normal * depth), z]

    # The crest rises in the middle and levels out at its projecting ends.
    shoulder = cubic((-1, 0.19), (-0.74, 0.19), (-0.68, 0.37), (-0.64, 0.82), 9)
    crest = cubic((-0.68, 0.83), (-0.26, 0.81), (-0.37, 1), (0, 1), 12)
    full_crest = [*crest, *[(-u, v) for u, v in reversed(crest[:-1])]]
    left = [(-1, 0), *shoulder, *crest]
    contour = [*left, *[(-u, v) for u, v in reversed(left[:-1])]]
    pts = np.array([point(u * width * 0.5, base + v * height) for u, v in reversed(contour)])
    front = Plane(mesh, pts)
    centre_x = front.flat(np.array([point(0, base)]))[0, 0]
    opening_z = base + height * 0.52
    if face_kind == "clock":
        oculus(front, centre_x, opening_z, width * 0.174, height * 0.37, "dial", 0.14)
    else:
        oculus(
            front,
            centre_x,
            opening_z,
            width * (0.18 if face_kind == "west" else 0.23),
            height * 0.40,
            "recess",
        )
    front.finish("lime")
    # Back and reveals enclose the parapet above the pitched roof.
    depth = 0.85 if face_kind == "dormer" else 1.24
    rear = pts - np.r_[normal * depth, 0]
    back = Plane(mesh, rear[::-1])
    back.finish("lime")
    for a, b, c, d in zip(pts, np.roll(pts, -1, axis=0), np.roll(rear, -1, axis=0), rear):
        mesh.face([b, a, d, c], "trim")
    for u0, v0 in ((0.035, 0.13), (0.15, 0.16), (0.30, 0.22)):
        band = [(centre_x + u * width * (0.50 + u0 * 0.012), base + height * v + u0) for u, v in full_crest]
        front.relief(
            band + [(x, z + v0) for x, z in reversed(band)],
            u0 + 0.09,
            "trim" if u0 != 0.15 else "shade",
        )
    # A recessed panel with moulded shoulders around the clock/oculus.
    for sign in (-1, 1):
        line = cubic((0.93, 0.085), (0.61, 0.11), (0.56, 0.36), (0.50, 0.73), 11)
        line += cubic((0.50, 0.73), (0.32, 0.72), (0.18, 0.78), (0, 0.88), 9)[1:]
        band = [(centre_x + sign * u * width / 2, base + v * height) for u, v in line]
        front.relief(band + [(x, z + 0.10) for x, z in reversed(band)], 0.11, "shade")
    # The intersecting cross-pitch sits behind the raised parapet.
    half = 0.47 * width
    run = 10.5 if face_kind == "clock" else 6.3 if face_kind == "dormer" else 5.6
    peak = base + height * 0.87
    for s in (-1, 1):
        corners = [
            point(s * half, base, -0.50),
            point(s * half, base, -run),
            point(0, peak, -run),
            point(0, peak, -0.50),
        ]
        if s < 0:
            corners.reverse()
        tiled(mesh, corners)
    if face_kind != "dormer":
        for sign in (-1, 1):
            where = point(sign * 0.94 * width / 2, base + height * 0.19, 0.01)
            front.ledge(
                centre_x + sign * 0.94 * width / 2,
                where[2],
                1.06,
                0.22,
                0.11,
                "sandstone",
            )
            figure(
                mesh,
                np.array(where) + [0, 0, 0.20],
                1.07 if face_kind == "west" else 1.00,
                int(sign > 0),
                "statuary",
            )


def onion(mesh):
    cx, cy = BELL
    corners = np.array(
        [
            (16.1, 6.4),
            (24.3, 6.5),
            (25.0, 7.3),
            (25.1, 15.2),
            (24.0, 16.2),
            (15.9, 15.8),
            (14.9, 14.8),
            (14.8, 7.4),
        ]
    )
    mesh.course(corners, (32.53, 0.42), (32.65, 0.52), "rib")
    # Eight roof ribs divide the curved copper bulb into hammered sheet gores.
    bulb = [
        (32.55, 5.08),
        (33.00, 4.87),
        (33.44, 4.31),
        (33.86, 3.98),
        (34.55, 4.28),
        (35.55, 4.88),
        (36.62, 5.29),
        (37.70, 5.39),
        (38.75, 5.23),
        (39.68, 4.85),
        (40.65, 4.16),
        (41.32, 3.35),
        (41.90, 2.50),
    ]
    sides = 32
    for (z, r), (h, s) in itertools.pairwise(bulb):
        for i in range(sides):
            a, b = np.arange(i, i + 2) * math.tau / sides

            def p(t, radius, level):
                return np.array([cx + radius * math.cos(t), cy + radius * math.sin(t), level])

            mesh.face(
                [p(a, r, z), p(b, r, z), p(b, s, h), p(a, s, h)],
                "bright-copper" if i % 8 in (2, 3) else "copper",
            )
            if i % 4 == 0:
                rod(mesh, p(a, r + 0.025, z), p(a, s + 0.025, h), 0.063, "rib", 5)
    lathe(
        mesh,
        cx,
        cy,
        [(41.84, 2.45), (42.10, 2.67), (42.40, 2.66), (42.67, 2.29)],
        "rib",
        8,
        math.pi / 8,
    )
    # Build the lantern lights through the octagon. The opposite sky and inner
    # cornice stay visible between the eight posts when the tower is silhouetted.
    for i in range(8):
        ang = i * math.tau / 8
        n = np.array([math.cos(ang), math.sin(ang)])
        right = np.array([-n[1], n[0]])
        f = plane_at(mesh, BELL + n * 2.15, right, 2 * 2.15 * math.tan(math.pi / 8), 42.55, 45.30)
        mid = (f.shape.bounds[0] + f.shape.bounds[2]) / 2
        opening = arch(mid, 42.59, 1.30, 2.49, "round")
        f.cuts.append(Polygon(opening))
        f.strip(opening, opening, 0, -0.28, "rib")
        f.finish("copper")
        # Give the inside of the lantern the same open arches.
        rear = Plane(mesh, f.lift(np.array(f.shape.exterior.coords[:-1]), -0.28))
        rear.cuts.append(Polygon(rear.flat(f.lift(opening, -0.28))))
        rear.finish("rib")
    lathe(
        mesh,
        cx,
        cy,
        [
            (45.25, 2.47),
            (45.55, 2.81),
            (45.84, 2.83),
            (46.22, 2.31),
            (46.80, 1.60),
            (47.60, 1.03),
            (49.18, 0.52),
            (49.80, 0.44),
            (50.05, 0.60),
            (50.36, 0.54),
            (50.70, 0.22),
            (52.65, 0.10),
        ],
        "copper",
        8,
        math.pi / 8,
    )
    lathe(
        mesh,
        cx,
        cy,
        [(52.52, 0.05), (52.69, 0.28), (52.95, 0.36), (53.21, 0.25), (53.33, 0.07)],
        "gold",
        14,
    )
    rod(mesh, (cx, cy, 53.27), (cx, cy, 56.06), 0.068, "gold", 8)
    rod(mesh, (cx - 0.64, cy, 55.15), (cx + 0.64, cy, 55.15), 0.067, "gold", 8)


def benedict_cross(mesh):
    # A gilded sunburst, raised above the ridge at the head of the choir.
    cx, cy, z = 21.8, -0.24, 34.06
    rod(mesh, (cx, cy, RIDGE), (cx, cy, z + 1.23), 0.064, "gold", 8)
    rod(mesh, (cx - 0.67, cy, z + 0.22), (cx + 0.67, cy, z + 0.22), 0.060, "gold", 8)
    for i in range(24):
        a, b = np.arange(i, i + 2) * math.tau / 24
        at = lambda t, r: (cx + r * math.cos(t), cy, z + r * math.sin(t))
        rod(mesh, at(a, 0.87), at(b, 0.87), 0.049, "gold", 5)
        rod(mesh, at(a, 0.86), at(a, 1.29 + 0.17 * (i % 2)), 0.039, "gold", 5)


def finish(mesh):
    for i, (a, b) in enumerate(zip(PLAN, np.roll(PLAN, -1, axis=0))):
        facade(mesh, i, a, b)
    nave_roof(mesh)
    for xy, right, w, h, kind in GABLES:
        gable(mesh, np.array(xy), right, w, h, kind)
    onion(mesh)
    benedict_cross(mesh)


if __name__ == "__main__":
    print(json.dumps(build(SITE, textures(), square_crs()), separators=(",", ":")))
