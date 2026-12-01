"""Portal surrounds, street plates and entrance glazing at the two ends of the passage."""

import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import passages


def lettering(text, size, background, ink, border=None):
    im = Image.new("RGB", size, background)
    d = ImageDraw.Draw(im)
    w, h = size
    if border:
        d.rectangle((2, 2, w - 3, h - 3), outline=border, width=2)
    font = ImageFont.load_default(size=round(h * 0.56))
    d.text((w / 2, h / 2), text, anchor="mm", font=font, fill=ink)
    return im


def images():
    return {
        "name-salamoun": lettering("U ŠALAMOUNA", (232, 38), (46, 57, 51), (216, 193, 142), (141, 127, 99)),
        "name-lazne": lettering("KARLOVY LÁZNĚ", (220, 32), (50, 56, 51), (216, 209, 179)),
        "address": lettering("194", (50, 38), (133, 45, 43), (238, 219, 196), (222, 197, 174)),
    }


def plaque(mesh, cx, cy, z, w, h, sign, material):
    # Right of the square-facing front (looking south) is model west.
    side = 1 if sign > 0 else 0
    slope = passages.ends("foot", cx + 1)[side] - passages.ends("foot", cx)[side]
    axis = -sign * np.array([1.0, slope]) / math.hypot(1.0, slope)
    middle = np.array([cx, cy])
    a, b = [middle + axis * w / 2 * direction for direction in (-1, 1)]
    mesh.face([[*a, z], [*b, z], [*b, z + h], [*a, z + h]], material)


def entrance(mesh, side):
    centre, r, _, _ = passages.profile("foot", -51 if side == 0 else 26.6)
    y = passages.ends("foot", centre)[side]
    ground = passages.foot_ground(y)
    outer = 2 * side - 1

    # Fall back very slightly along the slant of the actual survey street wall.
    def face_y(x, depth):
        return passages.ends("foot", x)[side] + outer * depth

    mat = "recess" if side else "stone"
    for sign in (-1, 1):
        x = centre + sign * (r + 0.10)
        mesh.box(
            x - 0.105, face_y(x, 0) - 0.12, x + 0.105, face_y(x, 0) + 0.16, ground - 0.3, ground + 3.45, mat
        )
    for z, ht, dep in [(3.14, 0.18, 0.13), (3.32, 0.19, 0.22)]:
        xa, xb = centre - r - 0.21, centre + r + 0.21
        p = [(xa, face_y(xa, -0.06)), (xb, face_y(xb, -0.06)), (xb, face_y(xb, dep)), (xa, face_y(xa, dep))]
        if outer < 0:
            p = p[::-1]
        for (u, v), (q, s) in zip(p, p[1:] + p[:1]):
            mesh.wall((u, v), (q, s), ground + z, ground + z + ht, mat)
        mesh.face([[u, v, ground + z + ht] for u, v in p], mat)
    key = "name-salamoun" if side else "name-lazne"
    plaque(mesh, centre, face_y(centre, 0.26), ground + 3.33, 2.50, 0.24, outer, key)
    if side:
        plaque(
            mesh,
            centre + r + 0.59,
            face_y(centre + r + 0.59, 0.20),
            ground + 2.55,
            0.29,
            0.21,
            outer,
            "address",
        )


def stones(mesh, kind, end):
    # Radial ashlar courses visible above the square portals. Leave a narrow
    # recess between neighbouring blocks around the curve of the arch.
    sign = 2 * end - 1
    for i in range(19):
        pts = []
        for j in (i + 0.04, i + 0.96):
            a = math.pi * j / 19
            p = passages.boundary(kind, end, math.cos(a))
            p[1] += 0.092 * sign
            height = 0.81 if i == 9 else 0.63
            pts.extend(
                [
                    p + np.array([0.22 * math.cos(a), 0, 0.26 * math.sin(a)]),
                    p + np.array([height * math.cos(a), 0, height * math.sin(a)]),
                ]
            )
        a, b, c, d = pts
        p = [a, b, d, c]
        mesh.face(p if end == 0 else p[::-1], "ashlar" if i % 4 == 0 else "light-stone")


def build(mesh):
    for side in (0, 1):
        entrance(mesh, side)
    for k in ("west", "east"):
        stones(mesh, k, 1)
