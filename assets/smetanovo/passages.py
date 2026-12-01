"""Both traffic vaults and the riverside Karlovy lázně passage. +Y points to the square."""

import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import union_all
from shapely.geometry import LineString, Polygon
from craft import rod, lathe
from masonry import plane_at

# Heights relative to 191 m. The floor rises gently through the covered block;
# the grade continues outside both doors to join the pavement on each Prague map.
GRADE = [
    (-55, -1.92),
    (-47, -1.85),
    (-30, -1.72),
    (-22, -1.47),
    (-10, -0.97),
    (0, -0.55),
    (10, 0.13),
    (16, 0.54),
    (21, 0.79),
    (26, 0.87),
    (31, 0.83),
]


def foot_ground(y):
    return float(np.interp(y, *np.array(GRADE).T))


def road_ground(y):
    return 0.25 + 0.021 * (y - 17)


# Lateral centre and width of each opening in the rotated survey frame.
def profile(kind, y):
    if kind == "foot":
        x = float(np.interp(y, [-52, -23, -5, 9.7, 20, 27], [-5.15, -5.15, -5.05, -4.75, -5.33, -5.58]))
        r = 1.69 if y < 9.5 else 1.56
        return x, r, foot_ground(y) + 2.52, 0.47 if y < 10 else 0.55
    if kind == "west":
        return 1.19 + 0.017 * (y - 17), 2.75, road_ground(y) + 4.04, 1.94
    return 7.55 + 0.088 * (y - 17), 2.63, road_ground(y) + 4.10, 1.83


# Ends follow the actual, slightly skew survey walls: V as a function of U.
def ends(kind, x):
    if kind == "foot":
        return -50.50 + 0.150 * (x + 2.55), 26.52 + 0.049 * (x + 8.32)
    if kind == "west":
        return 16.60 + 0.028 * (x + 1.6), 26.52 + 0.049 * (x + 8.32)
    return 16.80 + 0.041 * (x - 4.6), 27.2 + 0.156 * (x - 4.9)


def boundary(kind, t, side):
    # Intersect an offset side of the tunnel with the skew portal at each end.
    y = (1 - t) * ends(kind, 0)[0] + t * ends(kind, 0)[1]
    for _ in range(3):
        x, r, _, _ = profile(kind, y)
        x += side * r
        low, high = ends(kind, x)
        y = (1 - t) * low + t * high
    centre, r, spring, rise = profile(kind, y)
    return np.array([centre + side * r, y, spring + rise * math.sqrt(max(0, 1 - side**2))])


def aperture(face, kind):
    # Clip any surveyed wall crossing a passage, including inter-building
    # partitions and oblique reveals. Work in that wall's own coordinates.
    lo, b, hi, _ = face.shape.bounds

    def coords(s):
        return (face.origin + face.right * s)[:2]

    def inside(s):
        x, y = coords(s)
        c, r, _, _ = profile(kind, y)
        a, e = ends(kind, x)
        return a - 0.22 <= y <= e + 0.22 and abs(x - c) <= r + 0.014

    count = max(4, math.ceil((hi - lo) / 0.27))
    grid = np.linspace(lo - 0.002, hi + 0.002, count + 1)
    cuts = []
    begin = grid[0] if inside(grid[0]) else None
    for s, t in zip(grid, grid[1:]):
        if inside(s) == inside(t):
            continue
        a, e = s, t
        for _ in range(17):
            m = (a + e) / 2
            if inside(m) == inside(s):
                a = m
            else:
                e = m
        edge = (a + e) / 2
        if begin is None:
            begin = edge
        else:
            cuts.append((begin, edge))
            begin = None
    if begin is not None:
        cuts.append((begin, grid[-1]))
    for a, e in cuts:
        if e - a < 0.004:
            continue
        cap = []
        # Denser samples at the springing, where the outline is steep.
        for theta in np.linspace(0, math.pi, 49):
            s = a + (e - a) * (0.5 - 0.5 * math.cos(theta))
            x, y = coords(s)
            c, r, z, h = profile(kind, y)
            cap.append((s, z + h * math.sqrt(max(0, 1 - ((x - c) / r) ** 2)) + 0.012))
        face.cuts.append(Polygon([(a, min(b, -5) - 0.1), (e, min(b, -5) - 0.1), *cap[::-1]]))


def shop_tiles():
    """Original close-range merchandise and placard art for individual racks and shelves."""
    images = {}
    rng = np.random.default_rng(216)
    colors = [(142, 68, 51), (84, 121, 127), (157, 125, 68), (118, 137, 108)]

    def print_card(d, x, y, w, h, style):
        ink = [(70, 83, 91), (111, 73, 63), (78, 107, 103), (94, 90, 113)][style % 4]
        d.rectangle((x, y, x + w, y + h), fill=(223, 212, 182), outline=(169, 156, 129))
        sky = [(159, 182, 183), (186, 190, 166), (195, 165, 144), (157, 174, 189)][style % 4]
        d.rectangle((x + 2, y + 2, x + w - 2, y + h - 5), fill=sky)
        d.ellipse((x + w - 7, y + 3, x + w - 4, y + 6), fill=(222, 200, 151))
        horizon = int(y + h * 0.49)
        d.polygon(
            [
                (x + 2, horizon + 3),
                (x + w // 3, horizon - 1),
                (x + w // 2, horizon + 1),
                (x + w - 2, horizon - 3),
                (x + w - 2, y + h - 5),
                (x + 2, y + h - 5),
            ],
            fill=ink,
        )
        tower = x + w // 3 + (style % 3) * 2
        d.rectangle((tower, horizon - 4, tower + 2, horizon + 2), fill=ink)
        d.polygon(
            [
                (tower - 1, horizon - 4),
                (tower + 1, horizon - 9),
                (tower + 3, horizon - 4),
            ],
            fill=ink,
        )
        if style % 3 == 0:
            for i in range(3):
                ax = x + 3 + i * w // 4
                d.arc(
                    (ax, horizon + 2, ax + w // 5, horizon + 7),
                    180,
                    360,
                    fill=(210, 191, 153),
                )
            d.line((x + 3, y + h - 7, x + w - 3, y + h - 8), fill=(145, 169, 170))
        elif style % 3 == 1:
            for i in range(3):
                ax = x + 2 + i * w // 4
                roof = horizon + 5 - i % 2 * 3
                d.rectangle((ax, roof, ax + 5, y + h - 6), fill=(191 - i * 8, 168 - i * 4, 136))
                d.polygon(
                    [(ax - 1, roof), (ax + 3, roof - 4), (ax + 6, roof)],
                    fill=(152, 91, 67),
                )
                d.line((ax + 2, roof + 2, ax + 2, roof + 4), fill=ink)
        else:
            mx = x + w // 2
            my = horizon + 2
            d.ellipse(
                (mx - 5, my - 5, mx + 5, my + 5),
                fill=(115, 124, 119),
                outline=(205, 179, 128),
            )
            d.line((mx - 3, my + 1, mx, my, mx + 2, my - 3), fill=(222, 206, 165))
        d.line((x + 3, y + h - 3, x + w // 2, y + h - 3), fill=ink)

    rack = Image.new("RGB", (208, 160), (66, 66, 59))
    d = ImageDraw.Draw(rack)
    for j in range(5):
        for i in range(8):
            x, y = i * 26 + 2, j * 32 + 2
            print_card(d, x, y, 22, 28, int(rng.integers(0, 7)))
        d.line((0, j * 32 + 29, 207, j * 32 + 29), fill=(172, 172, 157), width=1)
    images["arcade-postcards"] = rack

    shelf = Image.new("RGB", (240, 94), (95, 91, 78))
    d = ImageDraw.Draw(shelf)
    for row in range(3):
        base = 30 + row * 31
        d.line((0, base, 239, base), fill=(191, 181, 155), width=2)
        for col in range(14):
            x = col * 17 + 2
            h = int(rng.integers(14, 24))
            glaze = [(176, 189, 190), (201, 191, 162), (153, 168, 171)][(row + col // 4) % 3]
            d.rounded_rectangle(
                (x, base - h, x + 11, base - 3),
                radius=2,
                fill=glaze,
                outline=(101, 115, 116),
            )
            d.arc((x + 8, base - h + 3, x + 15, base - 6), 260, 110, fill=glaze, width=2)
            d.ellipse(
                (x, base - h - 1, x + 11, base - h + 3),
                outline=(209, 206, 181),
                fill=(95, 107, 105),
            )
            d.line((x + 2, base - 7, x + 9, base - 7), fill=(65, 90, 120))
            d.arc((x + 2, base - h + 5, x + 9, base - 8), 0, 360, fill=(73, 100, 126))
    images["arcade-ceramics"] = shelf

    magnets = Image.new("RGB", (150, 120), (54, 62, 60))
    d = ImageDraw.Draw(magnets)
    for j in range(7):
        for i in range(10):
            x, y = i * 15 + 2, j * 17 + 2
            if j % 2:
                d.ellipse(
                    (x, y, x + 12, y + 12),
                    fill=(208, 201, 180),
                    outline=(155, 150, 132),
                )
                d.arc(
                    (x + 2, y + 2, x + 10, y + 11),
                    25,
                    310,
                    fill=colors[(i + j) % 4],
                    width=2,
                )
                d.polygon(
                    [(x + 3, y + 8), (x + 6, y + 4), (x + 7, y + 6), (x + 9, y + 8)],
                    fill=colors[(i + j + 1) % 4],
                )
            else:
                d.rounded_rectangle(
                    (x, y, x + 12, y + 11),
                    radius=2,
                    fill=colors[(i // 3 + j) % 4],
                    outline=(179, 172, 148),
                )
                d.line(
                    [
                        (x + 2, y + 8),
                        (x + 3, y + 6),
                        (x + 6, y + 6),
                        (x + 7, y + 3),
                        (x + 8, y + 7),
                        (x + 10, y + 7),
                    ],
                    fill=(211, 209, 187),
                )
    images["arcade-magnets"] = magnets

    shutter = Image.new("RGB", (64, 128), (155, 155, 145))
    d = ImageDraw.Draw(shutter)
    for y in range(0, 128, 5):
        d.line((0, y, 63, y), fill=(110, 112, 107))
        d.line((0, y + 1, 63, y + 1), fill=(181, 181, 169))
    images["arcade-shutter"] = shutter
    labels = Image.new("RGB", (96, 24), (230, 223, 186))
    d = ImageDraw.Draw(labels)
    for i, price in enumerate(["95 Kč", "160 Kč", "290 Kč"]):
        d.text(
            (i * 32 + 2, 6),
            price,
            font=ImageFont.load_default(size=9),
            fill=(65, 61, 51),
        )
    images["arcade-prices"] = labels
    font = ImageFont.load_default(size=20)
    for key, label, tone in [
        ("glass", "ČESKÉ SKLO", (76, 92, 102)),
        ("prints", "POHLEDNICE  ·  PRAHA", (116, 87, 68)),
        ("ceramics", "BOHEMIA  CRYSTAL", (74, 95, 84)),
        ("souvenirs", "SUVENÝRY", (129, 76, 59)),
        ("north", "KŘIŽOVNICKÉ NÁMĚSTÍ", (66, 83, 86)),
        ("south", "SMETANOVO NÁBŘEŽÍ", (66, 83, 86)),
    ]:
        im = Image.new("RGB", (260, 32), tone)
        d = ImageDraw.Draw(im)
        d.line((2, 29, 258, 29), fill=tuple(c + 25 for c in tone))
        d.text((130, 15), label, font=font, fill=(226, 221, 199), anchor="mm")
        images["arcade-sign-" + key] = im
    return images


def surfaces():
    rng = np.random.default_rng(42)
    images = shop_tiles()
    # A repeat of tiny offset ceramic tesserae, visible on both sides of the
    # shallow vault. Draw the grout in physical proportions.
    for key, base in [("floor-tiles", (175, 159, 127))]:
        size = 128
        arr = np.zeros((size, size, 3)) + np.array(base) * 0.74
        for j in range(8):
            for i in range(-1, 17):
                x = i * 8 + (j % 2) * 4
                left = max(0, x + 1)
                right = min(size, x + 8)
                if right <= left:
                    continue
                arr[j * 16 + 1 : (j + 1) * 16, left:right] = np.array(base) + rng.normal(0, 8, (1, 1, 1))
        images[key] = Image.fromarray(np.uint8(np.clip(arr + rng.normal(0, 2, (size, size, 1)), 0, 255)))
    # One repeat spans the entire vault so its tiny offset tiles stay about the
    # same size at the springing and crown. The coves brighten above each strip.
    ch, cw = 120, 360
    arr = np.zeros((ch, cw, 3)) + [212, 216, 205]
    for j in range(20):
        for i in range(-1, 61):
            x = i * 6 + (j % 2) * 3
            left = max(0, x + 1)
            right = min(cw, x + 6)
            if right > left:
                arr[j * 6 + 1 : j * 6 + 6, left:right] = [228, 231, 218] + rng.normal(0, 5, (1, 1, 1))
    x = np.arange(cw)
    edge = np.exp(-np.minimum(x, cw - 1 - x) / 27) * 11
    images["ceiling-tiles"] = Image.fromarray(np.uint8(np.clip(arr + edge[None, :, None], 0, 255)))
    for i, base in enumerate(((77, 97, 96), (92, 97, 99), (97, 107, 105))):
        y, x = np.mgrid[:120, :96]
        images[f"street-glass-{i}"] = Image.fromarray(
            np.uint8(
                np.clip(
                    base + (15 * np.cos(x / 27) - 0.13 * y + 8 * np.sin(x / 17 + y / 23))[:, :, None],
                    0,
                    255,
                )
            )
        )
    return images


COLORS = {
    "trim": (212, 202, 178),
    "stone": (173, 160, 137),
    "light-stone": (217, 207, 181),
    "vault": (166, 158, 143),
    "vault-edge": (183, 177, 156),
    "iron": (60, 64, 61),
    "rail-brass": (143, 123, 78),
    "tile-red": (146, 93, 72),
    "wood": (87, 65, 48),
    "cabinet": (121, 110, 93),
    "paper": (211, 199, 170),
    "glassware": (144, 178, 180),
    "book-red": (142, 64, 58),
    "book-blue": (65, 92, 115),
    "book-green": (90, 119, 90),
    "lamp": (245, 231, 184),
    "case-frame": (79, 81, 75),
    "case-brass": (158, 148, 112),
    "case-lining": (166, 160, 143),
    "case-reflection": (175, 193, 184),
    "case-edge": (144, 166, 156),
    "crystal-clear": (182, 204, 206),
    "crystal-cut": (213, 224, 217),
    "crystal-blue": (112, 163, 182),
    "crystal-green": (118, 161, 142),
    "porcelain": (200, 206, 191),
    "porcelain-blue": (99, 123, 147),
    "tube-white": (251, 250, 231),
    "ceiling-rail": (161, 166, 153),
}


def vault(mesh, kind):
    # Intrados faces point into the passage. Smooth normals follow the ellipse.
    length = ends(kind, 0)[1] - ends(kind, 0)[0]
    sections = math.ceil(length / (0.95 if kind == "foot" else 1.6))
    bands = 16 if kind == "foot" else 24
    angles = np.linspace(0, math.pi, bands + 1)
    for k in range(sections):
        t, n = k / sections, (k + 1) / sections
        for a, b in zip(angles, angles[1:]):
            p, q, s, r = (
                boundary(kind, t, math.cos(a)),
                boundary(kind, n, math.cos(a)),
                boundary(kind, n, math.cos(b)),
                boundary(kind, t, math.cos(b)),
            )

            def normal(pt, alpha):
                _, radius, _, rise = profile(kind, pt[1])
                v = np.array([-math.cos(alpha) / radius, 0, -math.sin(alpha) / rise])
                return v / np.linalg.norm(v)

            mesh.face(
                [p, r, s, q],
                "ceiling-tiles" if kind == "foot" else "vault",
                [(a / math.pi, 1), (b / math.pi, 1), (b / math.pi, 0), (a / math.pi, 0)]
                if kind == "foot"
                else [(0, 1), (1, 1), (1, 0), (0, 0)],
                [normal(p, a), normal(r, b), normal(s, b), normal(q, a)],
            )
        for sign in (-1, 1):
            p, q = boundary(kind, t, sign), boundary(kind, n, sign)
            if kind == "foot":
                continue
            base = road_ground((p[1] + q[1]) / 2)
            v = [[p[0], p[1], base - 0.75], [q[0], q[1], base - 0.75], q, p]
            mesh.face(v if sign < 0 else v[::-1], "vault-edge" if k in (0, sections - 1) else "vault")
    if kind != "foot":
        # The archivolts follow each differently pitched portal plane.
        for end in (0, 1):
            for a, b in zip(angles, angles[1:]):
                p, q = boundary(kind, end, math.cos(a)), boundary(kind, end, math.cos(b))
                delta = np.array([0, 0.045 * (2 * end - 1), 0])
                pa = p + delta
                qa = q + delta
                va = pa + np.array([0.31 * math.cos(a), 0, 0.41 * math.sin(a)])
                vb = qa + np.array([0.31 * math.cos(b), 0, 0.41 * math.sin(b)])
                vs = [pa, va, vb, qa]
                mesh.face(vs if end == 0 else vs[::-1], "stone")


def sidewalk(mesh):
    # Each strip follows the same level used by the collision surface.
    for y, h in zip(np.arange(-50.85, 26.35, 0.8), np.arange(-50.85, 26.35, 0.8) + 0.8):
        for i in range(6):

            def corner(v, j):
                c, r, _, _ = profile("foot", v)
                return [c - r + (2 * r) * j / 6, v, foot_ground(v) + 0.032]

            mesh.face(
                [corner(y, i), corner(y, i + 1), corner(h, i + 1), corner(h, i)],
                "tile-red" if i in (0, 5) else "floor-tiles",
            )


def shopfronts(mesh):
    # All fittings sit behind the surveyed aisle edge, including the hinged
    # postcard panels which are seen in profile when approaching a shop.
    def plane(f, x, z, width, height, depth, material, uv=None, tilt=0):
        local = [
            (x - width / 2, z),
            (x + width / 2, z),
            (x + width / 2, z + height),
            (x - width / 2, z + height),
        ]
        pts = f.lift(local, depth)
        if tilt:
            pts[2:] += f.normal * tilt
        mesh.face(pts, material, uv or [(0, 1), (1, 1), (1, 0), (0, 0)])

    def solid(f, x, z, width, height, front, back, material):
        coords = np.array(
            [
                (x - width / 2, z),
                (x + width / 2, z),
                (x + width / 2, z + height),
                (x - width / 2, z + height),
            ]
        )
        f.strip(coords, coords, back, front, material)
        mesh.face(f.lift(coords, front), material)

    def cut_glass(f, x, z, depth, style, material, size):
        xy = f.lift([(x, z)], depth)[0, :2]
        shapes = [
            [
                (0, 0.049),
                (0.014, 0.051),
                (0.028, 0.014),
                (0.109, 0.015),
                (0.135, 0.045),
                (0.191, 0.054),
                (0.211, 0.051),
            ],
            [
                (0, 0.050),
                (0.018, 0.054),
                (0.092, 0.066),
                (0.148, 0.057),
                (0.19, 0.023),
                (0.27, 0.025),
                (0.294, 0.031),
            ],
            [
                (0, 0.037),
                (0.015, 0.046),
                (0.047, 0.054),
                (0.085, 0.062),
                (0.147, 0.058),
                (0.158, 0.055),
            ],
            [
                (0, 0.035),
                (0.018, 0.051),
                (0.042, 0.083),
                (0.079, 0.094),
                (0.093, 0.089),
            ],
        ]
        shape = shapes[style % 4]
        lathe(mesh, *xy, [(z + h * size, r * size) for h, r in shape], material, 8)
        # A few cut facets catch the light; a thin foot and lip keep a goblet
        # recognisable even when two glasses overlap in the window.
        if style % 4 in (0, 1):
            lo, r0 = shape[-4]
            hi, r1 = shape[-2]
            for i in (0, 3, 6):
                a = i * math.tau / 8

                def facet(h, r, angle):
                    return [
                        xy[0] + size * r * math.cos(angle),
                        xy[1] + size * r * math.sin(angle),
                        z + size * h,
                    ]

                mesh.face(
                    [
                        facet(lo, r0 + 0.001, a),
                        facet(hi, r1 + 0.001, a + 0.20),
                        facet(hi, r1 + 0.002, a),
                    ],
                    "crystal-cut",
                )

    def platter(f, x, z, depth, r, style):
        aa = np.arange(20) * math.tau / 20
        unit = np.stack((np.cos(aa), np.sin(aa)), axis=1)
        centre = np.array([x, z])
        rim = centre + r * unit
        inner = centre + r * 0.84 * unit
        f.strip(rim, inner, depth + 0.027, depth, "porcelain-blue")
        mesh.face(f.lift(inner, depth), "porcelain")
        for t in np.arange(6) * math.tau / 6:
            c = centre + np.array([math.cos(t), math.sin(t)]) * r * 0.54
            mesh.face(f.lift(c + unit[::4] * r * 0.09, depth + 0.003), "porcelain-blue")
        motif = np.array(
            [
                [-0.30, -0.24],
                [-0.30, -0.03],
                [-0.14, -0.06],
                [-0.08, 0.24],
                [0.0, 0.38],
                [0.08, 0.06],
                [0.20, 0.12],
                [0.29, -0.21],
            ]
        )
        mesh.face(
            f.lift(centre + motif * r, depth + 0.004),
            "porcelain-blue" if style % 2 else "case-brass",
        )

    def cabinet(f, x, low, width, height, style, design, rng):
        # Shelf brackets, front edges and jambs are independent of the backed
        # drawers. Printed stock sits on inclined racks, out in front of this plane.
        rear = -0.52
        plane(
            f,
            x,
            low,
            width,
            height,
            rear,
            "case-lining" if style != "glass" else "street-glass-0",
        )
        solid(f, x, low + 0.01, width, 0.055, -0.075, rear, "wood")
        for xx in (x - width / 2 + 0.065, x + width / 2 - 0.065):
            solid(f, xx, low, 0.075, height, -0.026, rear, "case-frame")
        # A slim fluorescent fitting is visible in the top of the case.
        rod(
            mesh,
            *f.lift(
                [
                    (x - width * 0.44, low + height - 0.09),
                    (x + width * 0.44, low + height - 0.09),
                ],
                -0.23,
            ),
            0.017,
            "tube-white",
            5,
        )
        if style in ("prints", "magnets"):
            count = 3 if width > 3.5 else 2
            for n in range(count):
                cx = x + ((n + 0.5) / count - 0.5) * width
                ww = width / count - 0.10
                bottom = low + 0.11 + (n % 2) * 0.13
                key = "arcade-postcards" if (n + design) % 3 != 0 else "arcade-magnets"
                plane(f, cx, bottom, ww, height * 0.73, -0.17, key, tilt=-0.10)
                for side in (-1, 1):
                    solid(
                        f,
                        cx + side * ww / 2,
                        bottom,
                        0.024,
                        height * 0.74,
                        -0.146,
                        -0.28,
                        "case-brass",
                    )
                solid(f, cx, bottom - 0.04, ww + 0.04, 0.05, -0.13, -0.30, "case-frame")
            return
        if style == "ceramics":
            # Back rows of little lidded steins, with blue-and-white plates
            # standing in front on two real shelves.
            for j in range(3):
                zz = low + 0.12 + j * height * 0.30
                solid(f, x, zz, width - 0.14, 0.035, -0.08, rear, "case-edge")
                v = (2 - j) / 3
                plane(
                    f,
                    x,
                    zz + 0.05,
                    width - 0.20,
                    height * 0.26,
                    rear + 0.035,
                    "arcade-ceramics",
                    [(0, v + 0.325), (1, v + 0.325), (1, v + 0.007), (0, v + 0.007)],
                )
                for n in range(2 if j == 2 else 4):
                    cx = x + width * ((n + 0.5) / (2 if j == 2 else 4) - 0.5)
                    r = float(rng.uniform(0.084, 0.145))
                    if (n + j) % 3:
                        platter(f, cx, zz + 0.045 + r, -0.19, r, design + n)
                    else:
                        cut_glass(f, cx, zz + 0.038, -0.18, 2, "porcelain", 1.01)
                u = (j % 3) / 3
                plane(
                    f,
                    x + width * (0.23 if j % 2 else -0.30),
                    zz + 0.025,
                    0.115,
                    0.056,
                    -0.05,
                    "arcade-prices",
                    [(u, 0.99), (u + 0.33, 0.99), (u + 0.33, 0.01), (u, 0.01)],
                )
            return
        for j in range(4):
            zz = low + 0.08 + j * height * 0.235
            solid(f, x, zz, width - 0.15, 0.025, -0.067, rear, "case-edge")
            # Leave room between groups; cluster sets of two or three sizes.
            for group in range(3):
                anchor = x + width * ((group + 0.5) / 3 - 0.5)
                count = 2 + int((group + j + design) % 3 == 0)
                color = ("crystal-clear", "crystal-blue", "crystal-green")[(design + group + j // 2) % 3]
                for n in range(count):
                    cx = anchor + (n - (count - 1) / 2) * 0.136 + rng.uniform(-0.015, 0.015)
                    cut_glass(
                        f,
                        cx,
                        zz + 0.028,
                        -0.17 - 0.10 * (n % 2),
                        (j + group + design) % 4,
                        color,
                        float(rng.uniform(0.65, 1.08)),
                    )
            if j in (0, 2):
                u = (design % 3) / 3
                plane(
                    f,
                    x + width * 0.24,
                    zz + 0.013,
                    0.105,
                    0.052,
                    -0.057,
                    "arcade-prices",
                    [(u, 0.99), (u + 0.33, 0.99), (u + 0.33, 0.01), (u, 0.01)],
                )
        # Narrow bevel of the glazed case, without an opaque pane across its contents.
        solid(
            f,
            x,
            low + height - 0.055,
            width - 0.14,
            0.035,
            -0.032,
            -0.19,
            "case-reflection",
        )
        for xx in (x - width * 0.25, x + width * 0.25):
            solid(f, xx, low + 0.025, 0.020, height - 0.08, -0.035, -0.065, "case-edge")

    def door(f, x, low, width, height, design):
        plane(f, x, low, width, height, -0.49, "street-glass-" + str(design % 3))
        # Narrow glazed entrance leaf and transom beside the larger shop window.
        leaf = min(1.0, width * 0.60)
        cx = x - width * 0.17
        for xx in (cx - leaf / 2, cx + leaf / 2):
            solid(f, xx, low, 0.047, height - 0.19, -0.17, -0.48, "case-frame")
        solid(f, cx, low + height - 0.24, leaf, 0.052, -0.17, -0.48, "case-frame")
        solid(f, cx + leaf * 0.33, low + 0.81, 0.036, 0.34, -0.10, -0.17, "case-brass")
        plane(f, cx, low + height * 0.61, 0.18, 0.23, -0.16, "paper")
        plane(f, cx, low + height * 0.61 + 0.09, 0.15, 0.029, -0.15, "book-blue")

    pattern = (
        "glass",
        "prints",
        "door",
        "ceramics",
        "magnets",
        "door",
        "prints",
        "glass",
        "shutter",
        "magnets",
        "ceramics",
        "prints",
        "door",
        "glass",
        "ceramics",
        "door",
        "magnets",
        "prints",
    )
    sign_for = {
        "prints": "prints",
        "ceramics": "ceramics",
        "glass": "glass",
        "magnets": "souvenirs",
    }
    rng = np.random.default_rng(194)
    for sign in (-1, 1):
        stops = np.linspace(0, 1, 19 if sign < 0 else 21)
        for i, (start, end) in enumerate(zip(stops, stops[1:])):
            p, q = boundary("foot", start, sign), boundary("foot", end, sign)
            if sign < 0:
                p, q = q, p
            vx = q[:2] - p[:2]
            w = np.linalg.norm(vx)
            right = vx / w
            if np.array([right[1], -right[0]])[0] * sign > 0:
                right = -right
                p, q = q, p
            mid = (p[:2] + q[:2]) / 2
            z = foot_ground(mid[1])
            top = (p[2] + q[2]) / 2
            f = plane_at(mesh, mid, right, w, z - 0.55, top + 0.035)
            a, _, b, _ = f.shape.bounds
            x = (a + b) / 2
            design = i + (5 if sign > 0 else 0)
            style = pattern[design % len(pattern)]
            width = w - (0.25 if i % 4 else 0.48)
            low = z + (0.03 if style in ("door", "shutter") else 0.23)
            high = z + 2.17
            rect = Polygon(
                [
                    (x - width / 2, low),
                    (x + width / 2, low),
                    (x + width / 2, high),
                    (x - width / 2, high),
                ]
            )
            f.cuts.append(rect)
            edge = np.array(rect.exterior.coords[:-1])
            f.strip(edge, edge, 0, -0.52, "wood" if design % 3 else "case-frame")
            f.finish(("light-stone", "trim", "light-stone", "case-lining")[design % 4])
            if style == "shutter":
                plane(f, x, low, width, high - low, -0.10, "arcade-shutter")
                solid(f, x, low + 0.03, width, 0.06, -0.06, -0.13, "case-frame")
            elif style == "door":
                dw = width * 0.44
                door(f, x - width / 2 + dw / 2, low, dw, high - low, design)
                cabinet(
                    f,
                    x + dw / 2,
                    low + 0.17,
                    width - dw - 0.05,
                    high - low - 0.17,
                    "prints" if design % 2 else "ceramics",
                    design,
                    rng,
                )
            else:
                cabinet(f, x, low, width, high - low, style, design, rng)
            if style in sign_for:
                plane(
                    f,
                    x,
                    high + 0.035,
                    min(2.6, width - 0.1),
                    0.238,
                    0.012,
                    "arcade-sign-" + sign_for[style],
                )
    # Small recessed discs and a line of directional spotlights like the
    # original aisle. The housings follow the rising pavement.
    for y in np.arange(-47, 26, 5.55):
        c, _, z, h = profile("foot", y)
        mesh.turned((c, y), [(z + h - 0.031, 0.139), (z + h - 0.007, 0.146)], "ceiling-rail", 16)
        mesh.face(
            [
                [c + 0.126 * math.cos(a), y + 0.126 * math.sin(a), z + h - 0.034]
                for a in np.linspace(math.tau, 0, 17)[:-1]
            ],
            "tube-white",
        )
        if y < 22:
            sign = -1 if int(y) % 2 else 1
            base = np.array([c, y + 1.6, z + h + 0.025])
            tip = base + [sign * 0.085, 0.030, -0.13]
            rod(mesh, base, tip, 0.037, "ceiling-rail", 8)
            rod(mesh, tip, tip + [sign * 0.055, 0.010, -0.047], 0.057, "tube-white", 8)
    for y in np.arange(-49, 25, 4.0):
        lo, hi = y, min(y + 3.90, 25.9)
        for side in (-1, 1):
            pts = []
            for v in (lo, hi):
                c, r, z, _ = profile("foot", v)
                pts.append([c + side * (r - 0.10), v, z + 0.065])
            rod(mesh, *pts, 0.031, "tube-white", 6)
        for v in (lo, hi):
            c, _, z, rise = profile("foot", v)
            track = [c + 0.22, v, z + rise - 0.012]
            if v == lo:
                begin = track
            else:
                rod(mesh, begin, track, 0.014, "ceiling-rail", 5)
    for y, side, label in [(-48.7, 1, "north"), (24.8, -1, "south")]:
        c, _, z, h = profile("foot", y)
        f = plane_at(mesh, (c, y), (side, 0), 1.53, z + 0.02, z + 0.27)
        a, b, d, e = f.shape.bounds
        f.fill(f.shape, "arcade-sign-" + label, 0, (a, b, d - a, e - b))
        f.fill(f.shape, "case-frame", -0.025)
        for u in (a + 0.12, d - 0.12):
            rod(mesh, *f.lift([(u, e), (u, z + h - 0.03)]), 0.012, "ceiling-rail", 5)


def floor_plan():
    open_paths = []
    shell = []
    for kind in ("foot", "west", "east"):
        verts = [boundary(kind, t, -1)[:2] for t in np.linspace(0, 1, 25)]
        verts += [boundary(kind, t, 1)[:2] for t in np.linspace(1, 0, 25)]
        p = Polygon(verts).buffer(0)
        open_paths.append(p)
        shell.append(LineString(verts[:25]).buffer(0.28, cap_style="flat"))
        shell.append(LineString(verts[25:]).buffer(0.28, cap_style="flat"))
    return union_all(open_paths), union_all(shell)


def build(mesh):
    for kind in ("west", "east", "foot"):
        vault(mesh, kind)
    sidewalk(mesh)
    shopfronts(mesh)
    # Rounded nose of the shared masonry pier at the south approach.
    lathe(
        mesh,
        4.58,
        16.9,
        [
            (-0.1, 0.64),
            (0.65, 0.73),
            (0.91, 0.67),
            (1.05, 0.56),
            (9.05, 0.53),
            (9.27, 0.68),
            (9.53, 0.61),
            (9.72, 0.28),
        ],
        "stone",
        28,
    )
