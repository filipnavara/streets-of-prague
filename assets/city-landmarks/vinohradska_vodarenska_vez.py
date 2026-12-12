"""Vinohradská vodárenská věž and its pump-house wings on Korunní.

Rebuild this site only and print its placement from the repository root:
    uv run --project pipeline python assets/city-landmarks/vinohradska_vodarenska_vez.py
"""

if __name__ == "__main__":
    import json
    from build import build
    from craft import square_crs

import math
from itertools import pairwise

import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, box

from craft import Atlas, at, band, lathe, rect, rod
from masonry import Plane, plane_at
from materials import SCALE
from statuary import sweep

# IPR sheet BD3_Prah_6-2, solid _107128. +Y looks onto Korunní.
SITE = ("vinohradska-vodarenska-vez", "Vinohradská vodárenská věž", "6-2", [107128], (-1180.85, 1730.92), 0.42, 268.19)


def clock_dial(face=(228, 223, 206), ink=(39, 43, 42)):
    """Draw the Roman chapter ring with radial strokes and serifs, independent of system fonts."""
    size = 512
    im = Image.new("RGB", (size, size), face)
    d = ImageDraw.Draw(im)
    for r, width in [(250, 5), (233, 2), (153, 2), (93, 2)]:
        d.ellipse((256 - r, 256 - r, 256 + r, 256 + r), outline=ink, width=width)
    for i in range(60):
        a = i * math.tau / 60
        r = 232 if i % 5 == 0 else 240
        d.line(
            [(256 + k * math.sin(a), 256 - k * math.cos(a)) for k in (r, 248)], fill=ink, width=4 if i % 5 == 0 else 2
        )
    strokes = {"I": [(0, 0, 0, 1)], "V": [(-1, 0, 0, 1), (1, 0, 0, 1)], "X": [(-1, 0, 1, 1), (1, 0, -1, 1)]}
    for i, roman in enumerate(("XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI")):
        a = i * math.tau / 12

        def p(u, v):
            radius = 222 - 62 * v
            return (256 + u * math.cos(a) + radius * math.sin(a), 256 + u * math.sin(a) - radius * math.cos(a))

        advances = [8 if char == "I" else 24 for char in roman]
        start = -sum(advances) / 2
        for char, advance in zip(roman, advances):
            mid = start + advance / 2
            for u, v, uu, vv in strokes[char]:
                d.line([p(mid + 10 * u, v), p(mid + 10 * uu, vv)], fill=ink, width=5 if u <= 0 else 3)
                for x, y in [(mid + 10 * u, v), (mid + 10 * uu, vv)]:
                    d.line([p(x - 4, y), p(x + 4, y)], fill=ink, width=2)
            start += advance
    return im.resize((224, 224), Image.Resampling.LANCZOS)


def textures():
    images = {"clock": clock_dial()}
    rng = np.random.default_rng(107128)
    y, x = np.indices((96, 160))
    # The pump-house roof sheets run down the pitch. The observation deck is paved.
    for key, colour, lines, scale in [
        ("pump-zinc", (131, 121, 112), -20 * (x % 32 < 2) + 10 * (x % 32 == 2), (3.4, 4.0)),
        ("deck", (166, 156, 139), -20 * ((x % 40 < 1) | (y % 32 < 1)), (3.2, 2.4)),
        ("render", (224, 210, 177), 1.6 * np.sin(x / 17) * np.sin(y / 13), (4.2, 3.8)),
        ("base-stone", (191, 181, 154), 5 * np.sin(x / 22) * np.sin(y / 12) - 6 * (y / 96) ** 4, (2.9, 1.3)),
    ]:
        tone = lines + rng.normal(0, 2.2, (96, 160))
        images[key] = Image.fromarray(np.uint8(np.clip(colour + tone[:, :, None], 0, 255)))
        SCALE[key] = scale
    for key, cols, rows, frame in [("sash", 2, 3, (92, 66, 47)), ("workshop", 5, 5, (79, 71, 63))]:
        w, h = 80, 130
        yy, xx = np.indices((h, w))
        sky = 25 * (1 - yy / h) + 6 * np.cos(yy / 19 + xx / 32)
        im = Image.fromarray(np.uint8((77, 89, 97) + sky[:, :, None]))
        d = ImageDraw.Draw(im)
        for i in range(cols + 1):
            u = round(i * (w - 1) / cols)
            d.rectangle((u - 1, 0, u + 1, h - 1), fill=frame)
        for j in range(rows + 1):
            v = round(j * (h - 1) / rows)
            d.rectangle((0, v - 1, w - 1, v + 2), fill=frame)
        images[key] = im
    door = Image.new("RGB", (84, 150), (73, 61, 51))
    d = ImageDraw.Draw(door)
    for u in (6, 45):
        for v, h in [(8, 25), (40, 62), (111, 31)]:
            d.rectangle((u, v, u + 31, v + h), fill=(66, 58, 50), outline=(114, 92, 72), width=3)
        d.line((u + 2, 9, u + 2, 140), fill=(92, 76, 61))
    d.rectangle((35, 83, 39, 99), fill=(160, 146, 101))
    images["door"] = door
    for key, size, colour, lines in [
        ("street-plate", (144, 52), (139, 43, 36), [(24, "KORUNNI", 21), (41, "VINOHRADY - PRAHA 10", 8)]),
        ("number-plate", (46, 34), (47, 68, 96), [(17, "66", 22)]),
    ]:
        im = Image.new("RGB", size, colour)
        d = ImageDraw.Draw(im)
        d.rectangle((2, 2, size[0] - 3, size[1] - 3), outline=(241, 231, 207), width=1)
        for y, text, fontsize in lines:
            d.text((size[0] / 2, y), text, anchor="mm", font_size=fontsize, fill=(245, 235, 216))
            if text == "KORUNNI":
                # Pillow's bundled typeface lacks Í. Place the acute above its last stem.
                _, top, end, _ = d.textbbox((size[0] / 2, y), text, anchor="mm", font_size=fontsize)
                d.line((end - 3, top - 2, end, top - 5), fill=(245, 235, 216), width=2)
        images[key] = im
    # A single plaster swag between its rosettes, repeated on the frieze.
    im = Image.new("RGB", (110, 58), (215, 197, 158))
    d = ImageDraw.Draw(im)
    for i in range(37):
        u = i / 36
        x = 6 + 98 * u
        y = 12 + 27 * math.sin(math.pi * u) ** 0.80 + 2.2 * math.cos(29 * u)
        for side in (-1, 1):
            cx = x + rng.uniform(-2, 2)
            cy = y + side * rng.uniform(1, 5)
            d.ellipse((cx - 3, cy - 2, cx + 3, cy + 4), fill=(160, 139, 104))
            d.ellipse((cx - 3, cy - 3, cx + 2, cy + 1), fill=(240, 222, 183))
    for x in (4, 105):
        d.ellipse((x - 4, 5, x + 4, 15), fill=(173, 149, 110), outline=(235, 218, 180), width=2)
    images["swag"] = im
    # The medallion over the two arched lights carries the Vinohrady town arms.
    crest = Image.new("RGB", (96, 96), (183, 163, 124))
    d = ImageDraw.Draw(crest)
    d.ellipse((4, 4, 91, 91), fill=(110, 133, 147), outline=(219, 190, 126), width=3)
    for u, h in [(24, 22), (49, 31), (70, 20)]:
        d.rectangle((u - 6, 57 - h, u + 6, 63), fill=(208, 184, 121), outline=(130, 100, 69))
        d.polygon([(u - 8, 57 - h), (u, 45 - h), (u + 8, 57 - h)], fill=(152, 102, 77))
        d.rectangle((u - 2, 53 - h + 8, u + 2, 53 - h + 12), fill=(81, 78, 67))
    d.rectangle((20, 51, 76, 63), fill=(207, 183, 135))
    d.rectangle((35, 56, 60, 78), fill=(191, 168, 122))
    d.pieslice((39, 56, 57, 73), 180, 360, fill=(97, 78, 56))
    d.rectangle((39, 65, 57, 79), fill=(112, 84, 59))
    for x in range(40, 57, 4):
        d.line((x, 62, x, 76), fill=(169, 138, 84))
    for x in range(21, 76, 8):
        d.rectangle((x, 49, x + 4, 53), fill=(224, 203, 160))
    images["crest"] = crest
    return Atlas(
        512,
        images,
        {
            "warm": (218, 202, 166),
            "ivory": (238, 224, 190),
            "sandstone": (181, 162, 130),
            "iron": (61, 62, 54),
            "bronze": (78, 121, 105),
            "patina": (116, 155, 132),
            "bronze-dark": (52, 68, 61),
            "dial-ink": (40, 42, 37),
            "footing": (170, 161, 143),
            "pipe": (123, 112, 97),
            "bronze-fold": (91, 139, 119),
        },
    )


def disc(f, x, z, r, depth, mat):
    a = np.linspace(0, math.tau, 49)[:-1]
    outline = np.column_stack((x + r * np.cos(a), z + r * np.sin(a)))
    f.fill(Polygon(outline), mat, depth, (x - r, z - r, 2 * r, 2 * r))


def mould(f, x, z, outer, inner, low, high, t0=0, t1=math.tau):
    """Extruded circular or semicircular moulding, with a bevel toward the opening."""
    arc = np.linspace(t0, t1, 33 if t1 - t0 > math.pi else 21)
    profile = [
        (outer, low),
        (outer, high - 0.04),
        (outer - 0.05, high),
        (inner + 0.04, high),
        (inner, high - 0.055),
        (inner, low),
    ]
    for (r, a), (s, b) in pairwise(profile):
        for t, u in pairwise(arc):

            def pt(rad, angle, depth):
                return f.lift((x + rad * math.cos(angle), z + rad * math.sin(angle)), depth)

            f.mesh.face([pt(r, t, a), pt(r, u, a), pt(s, u, b), pt(s, t, b)], "ivory")


def collar(mesh, profile, cut=0.30):
    # Profiles follow the short clipped corners; their near-horizontal faces catch the sun.
    def ring(r, z):
        c = cut
        return np.array(
            [
                [x, y, z]
                for x, y in [
                    (-r + c, -r),
                    (r - c, -r),
                    (r, -r + c),
                    (r, r - c),
                    (r - c, r),
                    (-r + c, r),
                    (-r, r - c),
                    (-r, -r + c),
                ]
            ]
        )

    for (z, r, _), (h, s, mat) in pairwise(profile):
        low, high = ring(r, z), ring(s, h)
        for i in range(8):
            j = (i + 1) % 8
            mesh.face([low[i], low[j], high[j], high[i]], mat)


def cornice(mesh, z, r, projection):
    collar(
        mesh,
        [
            (z, r, "warm"),
            (z + 0.11, r + 0.10, "sandstone"),
            (z + 0.19, r + 0.10, "warm"),
            (z + 0.34, r + 0.24, "ivory"),
            (z + 0.41, r + projection, "sandstone"),
            (z + 0.57, r + projection, "ivory"),
            (z + 0.64, r + projection - 0.05, "warm"),
            (z + 0.67, r, "ivory"),
        ],
    )


def pediment(f, x, z):
    for w, h, base, dep, mat in [
        (2.72, 0.60, z, 0.15, "sandstone"),
        (2.60, 0.53, z + 0.07, 0.23, "ivory"),
        (1.98, 0.34, z + 0.09, 0.26, "warm"),
    ]:
        f.relief([(x - w / 2, base), (x + w / 2, base), (x, base + h)], dep, mat)
    f.ledge(x, z - 0.12, 2.78, 0.17, 0.27, "ivory")


def tower_face(mesh, normal, front):
    right = np.array([-normal[1], normal[0]])

    def wall(radius, bottom, top):
        f = plane_at(mesh, normal * radius, right, 2 * radius, bottom, top)
        return f, f.shape.centroid.x

    f, c = wall(6.43, -0.75, 28.30)
    if front:
        f.opening(c + 1.57, -0.16, 1.51, 3.34, frame=0.10, depth=0.34, trim="warm", infill="door")
        f.opening(c - 1.94, 2.59, 0.66, 0.55, frame=0.07, depth=0.18, infill="workshop", trim="warm")
        for x, z, w, h, mat in [
            (c + 1.58, 3.38, 0.33, 0.23, "number-plate"),
            (c + 5.25, 2.99, 1.12, 0.39, "street-plate"),
        ]:
            f.ledge(x, z, w, h, 0.13, "iron")
            bounds = (x - w / 2, z, w, h)
            f.fill(box(x - w / 2, z, x + w / 2, z + h), mat, 0.139, bounds)
    for x in (c - 1.82, c + 1.82):
        for z, w, h, style in [
            (6.70, 1.63, 2.76, "square"),
            (11.16, 1.79, 2.91, "square"),
            (16.29, 1.87, 3.19, "square"),
            (21.22, 2.25, 3.88, "round"),
        ]:
            f.opening(x, z, w, h, style=style, frame=0.135, depth=0.26, trim="ivory", infill="sash")
            f.ledge(x, z - 0.15, w + 0.24, 0.17, 0.24, "ivory")
            if z in (11.16, 16.29):
                f.ledge(x, z + h - 0.03, w + 0.36, 0.15, 0.22, "ivory")
            if z == 16.29:
                pediment(f, x, z + h + 0.22)
            if z == 21.22:
                mould(f, x, z + h - w / 2, 1.35, 1.12, -0.02, 0.16, 0, math.pi)
            if z in (16.29, 21.22):
                for sign in (-1, 1):
                    f.ledge(x + sign * (w / 2 + 0.065), z, 0.14, h - (w / 2 if style == "round" else 0), 0.15, "ivory")
            if z == 16.29:
                # The short balustrade below each pedimented window.
                for u in (-0.61, -0.30, 0, 0.30, 0.61):
                    xy = f.lift((x + u, z - 0.47), 0.13)[:2]
                    lathe(
                        mesh,
                        *xy,
                        [(z - 0.47, 0.080), (z - 0.43, 0.085), (z - 0.34, 0.053), (z - 0.26, 0.077), (z - 0.16, 0.062)],
                        "ivory",
                        8,
                    )
    # A single blind arch encloses both upper windows and the circular terracotta arms.
    mould(f, c, 23.38, 4.06, 3.78, 0, 0.22, 0, math.pi)
    disc(f, c, 25.79, 0.72, 0.10, "crest")
    mould(f, c, 25.79, 0.87, 0.71, 0, 0.21)
    for i in range(10):
        x = c - 6.1 + i * 1.22
        f.fill(box(x, 27.50, x + 1.22, 28.02), "swag", 0.12, (x, 27.50, 1.22, 0.52))
    for z in (27.43, 27.98):
        f.ledge(c, z, 12.6, 0.07, 0.17, "ivory")
    for s in (-1, 1):
        f.ledge(c + s * 3.92, 16.08, 0.27, 7.36, 0.16, "ivory")
        for z in np.arange(1.38, 27.87, 0.60):
            f.ledge(c + s * 5.25, z, 2.33, 0.55, 0.09, "warm")
        for z, w, h in [(15.16, 2.46, 0.21), (23.16, 2.62, 0.16), (23.32, 2.76, 0.18)]:
            f.ledge(c + s * 5.25, z, w, h, 0.23, "ivory")
    for z in np.arange(1.31, 10.06, 0.58):
        # Joints in the rusticated entrance storey stop at the actual reveals.
        joint = box(c - 6.43, z, c + 6.43, z + 0.030)
        for opening in f.cuts:
            joint = joint.difference(opening)
        f.fill(joint, "sandstone", 0.012)
    f.bands.extend([(-0.75, 1.13, "base-stone"), (1.13, 10.1, "render")])
    f.finish("render")
    f, c = wall(6.57, 28.30, 34.02)
    for x in (c - 3.30, c + 3.30):
        f.opening(x, 29.03, 1.53, 3.18, style="round", frame=0.16, depth=0.28, infill="sash", trim="ivory")
        mould(f, x, 31.445, 0.91, 0.77, 0, 0.15, 0, math.pi)
    for s in (-1, 1):
        for z in np.arange(28.92, 33.73, 0.46):
            f.ledge(c + s * 5.40, z, 2.28, 0.42, 0.065, "warm")
    cz = 30.91
    f.ledge(c, cz - 1.83, 3.80, 3.68, 0.12, "warm")
    disc(f, c, cz, 1.55, 0.18, "clock")
    mould(f, c, cz, 1.69, 1.55, 0.12, 0.23)
    for angle, length, width in [(-math.pi / 3, 0.96, 0.095), (math.pi / 3, 1.38, 0.065)]:
        direction = np.array([math.sin(angle), math.cos(angle)])
        across = np.array([direction[1], -direction[0]])
        pts = [
            np.array([c, cz]) + u * direction + v * across
            for u, v in [
                (-0.22, 0),
                (0.09, width),
                (0.50 * length, width * 0.85),
                (length, 0),
                (0.50 * length, -width * 0.85),
                (0.09, -width),
            ]
        ]
        f.relief(pts, 0.255, "dial-ink", 0.185)
    disc(f, c, cz, 0.12, 0.265, "dial-ink")
    # Frieze beneath the crown: pairs of stone modillions cast individual shadows.
    for x in np.linspace(c - 5.92, c + 5.92, 17):
        f.ledge(x, 33.45, 0.21, 0.38, 0.20, "ivory")
        f.ledge(x, 33.66, 0.31, 0.24, 0.31, "warm")
    f.finish("render")
    for x in np.linspace(c - 5.9, c + 5.9, 17):
        f.ledge(x, 28.06, 0.34, 0.32, 0.50, "ivory")


def angel(mesh, sx, sy):
    # Outward-facing bronze Victory with folded drapery, raised wings and a flared trumpet.
    out = np.array([sx, sy, 0]) / math.sqrt(2)
    side = np.array([-out[1], out[0], 0])
    up = np.array([0, 0, 1])
    base = np.array([sx * 6.70, sy * 6.70, 28.88])

    def p(x, y, z):
        return base + side * x + out * y + up * z

    def sculpt(points, widths, depths=None, mat="bronze", fold=0):
        sweep(mesh, [p(*pt) for pt in points], widths, depths or widths, mat, 8, fold)

    sculpt(
        [(0, 0, 0), (-0.04, -0.04, 0.18), (0.05, -0.04, 0.92), (0.12, 0, 1.42), (0.08, 0.02, 1.94), (0, 0, 2.07)],
        [0.43, 0.46, 0.32, 0.24, 0.37, 0.15],
        [0.34, 0.33, 0.23, 0.22, 0.24, 0.13],
        fold=0.14,
    )
    sculpt([(0, 0.02, 1.99), (0.03, 0.07, 2.15), (0.02, 0.07, 2.31), (0, 0.03, 2.42)], [0.12, 0.20, 0.205, 0.09])
    sculpt([(0.01, 0.18, 2.30), (0.01, 0.27, 2.22)], [0.07, 0.043])
    # Gathered cloth breaks across a bent knee and trails into the heavy hem.
    for i in range(7):
        a = i * math.tau / 7

        def fold(z, r, turn):
            return (r * math.cos(a + turn) + 0.05, r * 0.78 * math.sin(a + turn), z)

        sculpt(
            [fold(0.13, 0.41, 0), fold(0.42, 0.37, 0.09), fold(0.78, 0.32, 0.20), fold(1.13, 0.25, 0.34)],
            [0.050, 0.058, 0.054, 0.030],
            mat="bronze-fold",
        )
    sculpt(
        [(0.24, 0.09, 0.18), (0.22, 0.15, 0.44), (0.22, 0.27, 0.87), (0.13, 0.17, 1.25)],
        [0.10, 0.13, 0.16, 0.13],
        mat="bronze-fold",
    )
    for s in (-1, 1):
        sculpt(
            [(s * 0.11, -0.10, 2.38), (s * 0.18, -0.07, 2.26), (s * 0.15, -0.04, 2.13)],
            [0.08, 0.078, 0.050],
            mat="bronze-dark",
        )
    for s in (-1, 1):
        sculpt(
            [(s * 0.27, 0.02, 1.88), (s * 0.36, 0.26, 1.67), (s * 0.13, 0.47 + (s + 1) * 0.14, 2.27 + (s + 1) * 0.025)],
            [0.135, 0.105, 0.08],
        )
        outline = [
            (0.15, -0.06, 1.63),
            (0.65, -0.30, 1.76),
            (1.02, -0.52, 2.22),
            (1.14, -0.59, 2.92),
            (0.95, -0.57, 2.71),
            (0.68, -0.46, 2.48),
            (0.34, -0.21, 2.25),
            (0.17, -0.12, 2.08),
        ]
        for j in range(len(outline)):
            a, b = outline[j], outline[(j + 1) % len(outline)]
            aa = p(s * a[0], a[1], a[2])
            bb = p(s * b[0], b[1], b[2])
            if s == -1:
                aa, bb = bb, aa
            mid = p(s * 0.62, -0.33, 2.20)
            mesh.face([aa, bb, mid + out * 0.10], "patina")
            mesh.face([bb, aa, mid - out * 0.10], "bronze")
        for i in range(4):
            k = i / 4
            rod(
                mesh,
                p(s * (0.29 + k * 0.34), -0.22 - k * 0.15, 1.91 + k * 0.17),
                p(s * (0.80 + 0.30 * k), -0.46 - 0.14 * k, 2.18 + 0.65 * k),
                0.039,
                "bronze",
                5,
            )
    sculpt(
        [(0, 0.19, 2.20), (0, 0.81, 2.40), (0, 1.10, 2.50), (0, 1.22, 2.54)], [0.052, 0.052, 0.095, 0.16], mat="patina"
    )


def roof(mesh):
    # The flat observation deck surrounds the open top of the original central flue.
    top = 35.07
    r = 6.49
    Plane(mesh, np.array([at(p, top) for p in rect(0, 0, 2 * r, 2 * r)])).finish("deck")
    for normal in [(0, -1), (1, 0), (0, 1), (-1, 0)]:
        n = np.array(normal)
        right = np.array([-n[1], n[0]])
        along = bool(n[1])
        w, d = (13.34, 0.36) if along else (0.36, 13.34)
        for z, h, mat, extra in [(34.55, 0.90, "warm", 0), (35.45, 0.12, "ivory", 0.13)]:
            band(mesh, *(n * 6.46), w + extra, d + extra, z, h, mat)
        for u in (-3.88, -1.30, 1.30, 3.88):
            band(mesh, *(n * 6.46 + right * u), 0.36, 0.36, 35.04, 0.49, "ivory")
    lathe(
        mesh,
        0,
        0,
        [(top, 0.85), (top + 0.22, 0.83), (top + 1.25, 0.68), (top + 1.28, 0.77), (top + 1.43, 0.77)],
        "pipe",
        24,
    )
    lathe(mesh, 0, 0, [(top + 1.44, 0.55), (top + 1.45, 0.55)], "bronze-dark", 24)
    band(mesh, -3.3, -1.8, 2.25, 3.45, top, 1.02, "warm")
    band(mesh, -3.3, -1.8, 2.39, 3.6, top + 1.02, 0.10, "pipe")
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * 5.98, sy * 5.98
            for z, w, h, m in [
                (34.64, 1.73, 0.78, "warm"),
                (35.42, 1.85, 0.13, "ivory"),
                (35.55, 1.56, 0.31, "warm"),
                (35.86, 1.67, 0.11, "ivory"),
            ]:
                band(mesh, x, y, w, w, z, h, m)
            lathe(
                mesh,
                x,
                y,
                [
                    (35.96, 0.68),
                    (36.08, 0.70),
                    (36.28, 0.53),
                    (37.03, 0.47),
                    (37.36, 0.58),
                    (37.57, 0.60),
                    (37.77, 0.49),
                    (37.91, 0.24),
                    (38.04, 0.074),
                ],
                "bronze-dark",
                16,
            )
            lathe(mesh, x, y, [(38.03, 0.052), (38.26, 0.045), (38.31, 0.064), (38.94, 0)], "iron", 8)
            # Sculptures stand on the diagonal corners of the clock ledge.
            band(mesh, sx * 6.54, sy * 6.54, 1.55, 1.55, 28.30, 0.46, "warm")
            band(mesh, sx * 6.54, sy * 6.54, 1.67, 1.67, 28.76, 0.12, "ivory")
            angel(mesh, sx, sy)


def decorate(f, index, kind, ring, ident):
    # The survey keeps both gabled halls and the lower cross-roof at the rear.
    # Its tower is a plain square prism, rebuilt by finish() all the way round.
    if 16 <= index <= 24:
        return
    if kind == 1:
        f.finish("pump-zinc")
        return
    lo, _, hi, zmax = f.shape.bounds
    span = hi - lo
    mid = (lo + hi) / 2
    if span < 3 or zmax < 5:
        f.finish("warm")
        return
    if index in (2, 5, 6, 10, 11, 12, 27):
        count = 5 if span > 21 else 3
        for j, x in enumerate(np.linspace(lo + span / (2 * count), hi - span / (2 * count), count)):
            if (index, j) in [(5, 1), (27, 1)]:
                f.opening(x, 0.35, 3.44, 4.25, frame=0.13, depth=0.24, infill="door", trim="sandstone")
            else:
                f.opening(
                    x, 2.06, 2.06, 2.78, style="round", frame=0.17, depth=0.25, infill="workshop", trim="sandstone"
                )
                f.ledge(x, 1.92, 2.23, 0.14, 0.18, "ivory")
        if index in (6, 11):
            disc(f, mid, 8.52, 0.60, 0.014, "workshop")
            mould(f, mid, 8.52, 0.77, 0.59, 0, 0.15)
    if span > 5:
        f.ledge(mid, 5.75, span, 0.17, 0.13, "ivory")
        f.ledge(mid, 6.52, span, 0.18, 0.23, "warm")
    f.bands.append((-0.20, 1.25, "footing"))
    f.finish("render")


def finish(mesh):
    for n in [(0, 1), (-1, 0), (0, -1), (1, 0)]:
        tower_face(mesh, np.array(n), n == (0, 1))
    for z, r, p in [(10.00, 6.43, 0.21), (14.95, 6.43, 0.48), (27.95, 6.43, 0.67), (33.79, 6.57, 0.48)]:
        cornice(mesh, z, r, p)
    collar(mesh, [(28.3, 6.43, "warm"), (28.93, 6.57, "warm")])
    collar(mesh, [(34.46, 6.57, "warm"), (35.07, 6.48, "warm")])
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * 6.36, sy * 6.36
            lathe(
                mesh,
                x,
                y,
                [
                    (23.52, 0.36),
                    (23.68, 0.37),
                    (23.85, 0.29),
                    (27.50, 0.24),
                    (27.62, 0.37),
                    (27.77, 0.40),
                    (28.02, 0.36),
                ],
                "ivory",
                12,
            )
    roof(mesh)


if __name__ == "__main__":
    print(json.dumps(build(SITE, textures(), square_crs()), separators=(",", ":")))
