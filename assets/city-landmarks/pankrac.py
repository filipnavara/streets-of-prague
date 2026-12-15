"""Soudní entrance and adjoining wing of the Pankrác prison."""

import math

import numpy as np
from craft import COLORS, Atlas, rect, rod
from masonry import arch
from PIL import Image, ImageDraw
from shapely.geometry import Polygon


def atlas(font, colour):
    images = {}

    def canvas(key, w, h, bg):
        images[key] = Image.new("RGB", (w, h), bg)
        return ImageDraw.Draw(images[key])

    for i in range(4):
        d = canvas(f"pane{i}", 144, 120, (63 + i * 6, 77 + i * 6, 82 + i * 6))
        for y in range([0, 13, 35, 81][i]):
            d.line((0, y, 143, y), fill="#d4d2c8" if y % 3 else "#b8b7b2")
        d.rectangle((0, 0, 143, 119), outline="#dcdad0", width=5)
        d.rectangle((69, 0, 75, 119), fill="#dfded4")
    d = canvas("door-glass", 96, 216, "#253435")
    for y in range(216):
        c = int(16 * math.cos(y / 21))
        d.line((0, y, 95, y), fill=(49 + c, 57 + c, 54 + c))
    d.rectangle((0, 0, 95, 215), outline="#c4c5be", width=5)
    d.rectangle((0, 193, 95, 215), fill="#949690")
    d = canvas("cz", 180, 120, "white")
    d.rectangle((0, 60, 180, 120), fill="#cd2533")
    d.polygon([(0, 0), (90, 60), (0, 120)], fill="#164782")
    d = canvas("eu", 180, 120, "#153d8a")
    for a in np.arange(12) * math.tau / 12:
        d.regular_polygon((90 + 40 * math.sin(a), 60 + 40 * math.cos(a), 5), 5, fill="#f6cf31")
    for key, label, bg, size in [
        ("address", "1672", "#a03931", 42),
        ("street", "1a", "#1c3659", 46),
        ("office", "VĚZEŇSKÁ SLUŽBA ČR", "#1e3453", 22),
    ]:
        w = 300 if key == "office" else 140
        d = canvas(key, w, 88, bg)
        d.rectangle((4, 4, w - 5, 83), outline="white", width=2)
        d.text(
            (w / 2, 28 if key == "office" else 42),
            label,
            font=font.font_variant(size=size),
            fill="white",
            anchor="mm",
        )
        if key == "office":
            d.text(
                (150, 59),
                "Vazební věznice Praha Pankrác",
                font=font.font_variant(size=17),
                anchor="mm",
                fill="white",
            )
    d = canvas("fan", 128, 90, "#c4c3b9")
    d.ellipse((6, 6, 84, 84), fill="#787976")
    for r in range(4, 40, 4):
        d.ellipse((45 - r, 45 - r, 45 + r, 45 + r), outline="#d8d6ca", width=2)
    for x in range(93, 120, 4):
        d.line((x, 20, x, 70), fill="#94968f", width=2)
    d = canvas("notices", 192, 132, "#344c62")
    for x in [9, 69, 129]:
        d.rectangle((x, 14, x + 53, 115), fill="#e2ded1")
        for y in range(22, 108, 5):
            d.line((x + 4, y, x + 44 + y % 6, y), fill="#8d8a82", width=2)
    return Atlas(
        1024,
        images,
        {
            **COLORS,
            "render": colour,
            "base-render": (161, 82, 65),
            "aluminium": (198, 199, 192),
            "white-metal": (223, 222, 210),
            "mat": (39, 42, 44),
        },
    )


def flag(f, x, side):
    base = f.lift([x, 3.98], 1.38)
    top = base + np.array([0.18 * side, -0.17, 2.18])
    rod(f.mesh, base, top, 0.025, "aluminium")

    # Fold both sides of the cloth over the same rippled surface.
    def point(u, v):
        return top + np.array(
            [
                u * (1.12 if side < 0 else 0.7) - v * 0.08,
                -0.42 * u + 0.13 * math.sin(10 * u + v) * u,
                -0.9 * v - 0.86 * u - 0.08 * math.sin(7 * u),
            ]
        )

    for i in range(12):
        for j in range(4):
            uv = [((i + a) / 12, (j + b) / 4) for a, b in [(0, 0), (1, 0), (1, 1), (0, 1)]]
            pts = [point(*p) for p in uv]
            for k in (1, -1):
                f.mesh.face(pts[::k], "cz" if side < 0 else "eu", uv[::k])


def door(f, x):
    outline = arch(x, 0.06, 2.94, 3.23, "square")
    if not f.shape.covers(Polygon(outline)):
        raise ValueError("Pankrác door outside survey")
    f.cuts.append(Polygon(outline))
    f.strip(outline, outline, 0, -0.32, "render")
    for j in range(4):
        cx = x + (j - 1.5) * 0.735
        for z, h in [(0.06, 2.48), (2.54, 0.75)]:
            f.mesh.face(f.lift(arch(cx, z, 0.735, h, "square"), -0.32), "door-glass")
    for dx in [-0.735, 0, 0.735]:
        f.relief(arch(x + dx, 0.06, 0.062, 3.23, "square"), -0.23, "aluminium", -0.32)
    f.relief(arch(x, 2.51, 2.94, 0.13, "square"), -0.21, "white-metal", -0.32)
    for side in (-1, 1):
        cx = x + 0.13 * side
        rod(f.mesh, *f.lift([[cx, 0.91], [cx, 1.44]], -0.12), 0.026, "aluminium")
        flag(f, x + side * 1.72, side)
    f.ledge(x, -0.1, 3.09, 0.16, 0.74, "granite")
    f.ledge(x, 0.045, 1.58, 0.04, 0.89, "mat")
    f.ledge(x, 3.42, 3.84, 0.5, 1.55, "render")
    f.ledge(x, 3.92, 3.91, 0.068, 1.6, "lead")
    for key, dx, z, w, h in [
        ("address", -1.82, 2.72, 0.38, 0.24),
        ("street", -1.82, 2.43, 0.30, 0.21),
        ("office", 2.08, 2.17, 0.78, 0.28),
    ]:
        f.ledge(x + dx, z, w, h, 0.036, "lead")
        f.mesh.face(f.lift(arch(x + dx, z, w, h, "square"), 0.045), key)
    for dx, z, d in [(-4.3, 0.77, 0.39), (-0.28, 3.98, 1.06)]:
        f.ledge(x + dx, z, 0.87, 0.59, d, "aluminium")
        f.mesh.face(f.lift(arch(x + dx, z, 0.87, 0.59, "square"), d + 0.01), "fan")


def decorate(f, x, entry, ident, index):
    a, low, b, high = f.shape.bounds
    width = b - a
    if entry:
        door(f, x)
    corner = ident == 136697 and index == 1
    if width > 1.3 and high - low > 3:
        if entry:
            # The stairwell occupies the last bay before the taller return.
            centers = [x - 3.18 * i for i in range(22)]
            for base, h in [(0.77, 1.14), (3.36, 3.86), (8.64, 1.79)]:
                f.opening(x + 3.26, base, 1.94, h, frame=0.065, infill="pane1", trim="cream")
            for z in [4.52, 5.91, 9.82]:
                f.relief(arch(x + 3.26, z, 1.85, 0.069, "square"), -0.12, "white-metal", -0.21)
            for dx in [-4.94, -23.9, -46.2, -65.4]:
                rod(f.mesh, *f.lift([[x + dx, low], [x + dx, high]], 0.082), 0.064, "aluminium")
        else:
            count = max(1, round(width / 3.25))
            centers = [a + width * (i + 0.5) / count for i in range(count)]
        for i, cx in enumerate(centers):
            for j, z in enumerate([1.66, 5.12, 8.62]):
                if entry and i == j == 0:
                    continue
                w = min(2.42 if entry else 2.03, width - 0.32)
                if corner and j:
                    z -= 0.44
                h = 2.31 if corner and j else 1.94
                if not f.opening(
                    cx,
                    z,
                    w,
                    h,
                    frame=0.05,
                    depth=0.22,
                    trim="cream",
                    infill=f"pane{(i * 7 + j) % (3 if entry else 4)}",
                ):
                    continue
                f.ledge(cx, z - 0.052, w + 0.08, 0.061, 0.095, "aluminium")
                if corner:
                    top = z + (0.87 if j else h)
                    for dx in np.linspace(-0.91, 0.91, 9):
                        rod(f.mesh, *f.lift([[cx + dx, z], [cx + dx, top]], 0.065), 0.021, "white-metal")
                    for level in [top, top - 0.24]:
                        f.ledge(cx, level, w, 0.052, 0.09, "white-metal")
        f.ledge((a + b) / 2, high - 0.35, width, 0.22, 0.21, "render")
        f.ledge((a + b) / 2, high - 0.13, width, 0.13, 0.28, "lead")
        if ident == 136697 and index in (2, 3, 12, 26):
            f.ledge((a + b) / 2, 4.14, width, 0.16, 0.16, "carving")
    if low < 0.65:
        f.bands.append((low, 0.65, "base-render"))
    f.finish("render")


def approach(mesh, setback):
    # The lawn slopes away from the door. Keep the existing mapped footpath.
    walls = []
    for x in (-1.84, 1.84):
        walls.append([rect(x, setback - 5.3, 0.24, 10.6).tolist()])
        for distance in np.arange(0.08, 10.6, 0.15):
            y = setback - distance
            z = 0.94 - 0.04 * distance
            mesh.box(x - 0.028, y - 0.05, x + 0.028, y + 0.05, z - 1.24, z, "lead")
        for height in (0.21, 0.72):
            rod(mesh, [x, setback, height], [x, setback - 10.6, height - 0.424], 0.038, "lead")
    for distance in (2.45, 5.25, 8.05):
        mid = setback - distance
        base = 1.02 - 0.04 * distance
        for y in (mid - 0.61, mid + 0.61):
            mesh.box(1.86, y - 0.031, 1.93, y + 0.031, base - 1.34, base + 1.02, "aluminium")
        mesh.box(1.82, mid - 0.74, 1.94, mid + 0.74, base, base + 1.02, "white-metal")
        mesh.face(
            [
                (1.81, y, z)
                for y, z in [
                    (mid + 0.68, base + 0.05),
                    (mid - 0.68, base + 0.05),
                    (mid - 0.68, base + 0.97),
                    (mid + 0.68, base + 0.97),
                ]
            ],
            "notices",
        )
    return {"walkingFloor": {"pavement": [], "walls": walls}}
