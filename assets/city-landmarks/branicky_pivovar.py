"""Branický pivovar, Údolní. Local +Y faces the railway and Údolní.

Rebuild just the brewery with
    uv run --project pipeline python assets/city-landmarks/branicky_pivovar.py
The numbered faces are from BD3_Prah_7-4. Heights are metres above 201 m Bpv.
"""

import itertools
import json
import math
from pathlib import Path

if __name__ == "__main__":
    from build import build
    from craft import square_crs

import numpy as np
import shapely
from craft import Atlas, lathe
from masonry import Plane
from materials import SCALE
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial import cKDTree
from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient

MALT, BREWHOUSE, OFFICE, STACK = 175295, 175119, 174885, 175411
SITE = (
    "branicky-pivovar",
    "Branický pivovar",
    "7-4",
    [MALT, BREWHOUSE, OFFICE, STACK],
    (-4020, -3390),
    37.1,
    201,
)
COPYRIGHT = (
    "Survey © IPR Praha, CC BY 4.0. Cartouche adapted from Hynek Moravec (Krokodyl), "
    "Branik brewery detail 1082.JPG, CC BY 2.5. Custom exterior: Streets of Prague."
)
HERE = Path(__file__).resolve().parent


def textures():
    rng = np.random.default_rng(MALT)
    y, x = np.indices((192, 256))
    row = y // 6
    offset = x + 12 * (row % 2)
    brick = rng.normal(0, 5, (32, 12))[row, offset // 24] + rng.normal(0, 2.4, x.shape)
    brick += 5 * (y % 6 == 1) - 6 * (y % 6 == 5)
    body = np.array([111, 63, 53]) + brick[:, :, None]
    body[(offset % 24 == 0) | (y % 6 == 0)] = [129, 106, 92]
    images = {
        "branik-brick": Image.fromarray(np.tile(body.astype("uint8"), (2, 2, 1))),
        "guild-arms": Image.open(HERE / "branik-cartouche.webp").convert("RGB"),
    }
    SCALE["branik-brick"] = (5.98, 4.80)  # 28 cm stretchers, 7.5 cm courses

    # A rusticated plaster course, a staggered clay tile and a roll of bituminous felt.
    grain = rng.normal(0, 2.0, x.shape)
    images["branik-base"] = Image.fromarray(
        np.uint8([207, 202, 187] + (grain - 38 * (y % 48 < 3) + 10 * (y % 48 == 4))[:, :, None])
    )
    SCALE["branik-base"] = (5.0, 1.76)
    u = (x + 8 * ((y // 12) % 2)) % 16
    tile = (
        rng.normal(0, 5, (16, 17))[y // 12, (x + 8 * ((y // 12) % 2)) // 16]
        + grain
        - 18 * (u == 0)
        - 23 * ((y % 12) >= 11 - ((u - 7.5) / 6) ** 2)
    )
    images["branik-clay"] = Image.fromarray(np.uint8([143, 88, 67] + tile[:, :, None]))
    SCALE["branik-clay"] = (3.20, 3.84)
    felt = grain + 2.3 * np.sin(y / 21) - 15 * (x % 32 < 2)
    images["branik-felt"] = Image.fromarray(np.uint8([112, 115, 111] + felt[:, :, None]))
    SCALE["branik-felt"] = (7.2, 8)
    # Periodic irregular fieldstone with recessed mortar, in courses of differing heights.
    sy, sx = np.indices((6, 11))
    seeds = np.column_stack(
        (
            (sx.ravel() + rng.uniform(0.08, 0.92, sx.size)) * 256 / 11,
            (sy.ravel() + rng.uniform(0.08, 0.92, sy.size)) * 192 / 6,
        )
    )
    distances, neighbours = cKDTree(seeds, boxsize=(256, 192)).query(
        np.column_stack(
            (
                (x + 2.6 * np.sin(y * np.pi / 24) + 1.4 * np.sin(y * np.pi / 8)).ravel(),
                (y + 2 * np.sin(x * np.pi / 16)).ravel(),
            )
        ),
        k=2,
    )
    joints = (distances[:, 1] - distances[:, 0]).reshape(y.shape)
    shade = rng.normal(0, 13, len(seeds))[neighbours[:, 0]].reshape(y.shape) + grain * 1.7
    rock = np.array([103, 99, 87]) + shade[:, :, None]
    rock[joints < 1.35] = [145, 138, 121]
    images["branik-rubble"] = Image.fromarray(np.uint8(rock))
    SCALE["branik-rubble"] = (4.5, 2.1)
    for name, columns, rows, frame in [("sash", 2, 2, (82, 64, 51)), ("ironlight", 5, 9, (54, 59, 57))]:
        im = Image.new("RGB", (78, 100))
        draw = ImageDraw.Draw(im)
        for j in range(rows):
            for i in range(columns):
                tone = 18 * (1 - j / rows) + 5 * math.sin(i + j * 0.6)
                draw.rectangle(
                    (i * 78 / columns, j * 100 / rows, (i + 1) * 78 / columns, (j + 1) * 100 / rows),
                    fill=tuple(int(v + tone) for v in (53, 65, 69)),
                    outline=frame,
                    width=3,
                )
        images[name] = im
    im = Image.new("RGB", (116, 144), (83, 55, 42))
    d = ImageDraw.Draw(im)
    for x0 in (5, 61):
        for y0, y1 in [(4, 33), (40, 93), (101, 138)]:
            d.rectangle((x0, y0, x0 + 49, y1), fill=(109, 76, 52), outline=(52, 39, 31), width=3)
            d.rectangle((x0 + 5, y0 + 5, x0 + 44, y1 - 4), outline=(151, 110, 75), width=2)
    d.rectangle((56, 0, 59, 143), fill=(51, 41, 36))
    images["oak-doors"] = im
    sign = Image.new("RGB", (442, 52), (108, 65, 54))
    draw = ImageDraw.Draw(sign)
    font = ImageFont.truetype(str(HERE.parents[1] / "trailer/media/CormorantGaramond-Italic.ttf"), 18)
    for z, line in [(13, "SPOLEČENSKÝ PIVOVAR PRAŽSKÝCH SLÁDKŮ"), (35, "V PRAZE")]:
        draw.text((221, z), line, font=font, anchor="mm", fill=(238, 230, 202))
    images["guild-name"] = sign
    colours = {
        "cream": (234, 221, 193),
        "lip": (197, 181, 152),
        "sandstone": (158, 146, 127),
        "wood": (101, 54, 45),
        "iron": (75, 74, 67),
        "soot": (55, 52, 50),
        "firebrick": (134, 73, 52),
        "buff": (200, 154, 77),
        "slate": (85, 88, 86),
        "glass": (57, 68, 71),
        "brass": (177, 144, 78),
    }
    # Single-colour mouldings share corner vertices across their coplanar faces.
    images.update({key: Image.new("RGB", (6, 6), rgb) for key, rgb in colours.items()})
    return Atlas(1024, images, {})


def segment(x, z, width, height, rise):
    t = np.linspace(0, math.pi, 7)
    head = [(x + width / 2 * math.cos(v), z + height - rise + rise * math.sin(v)) for v in t]
    return np.array([(x - width / 2, z), (x + width / 2, z), *head])


def opening(f, x, z, width, height, *, door=False, tall=False):
    """Segmental masonry head, stepped jamb, sill, recessed sash or panelled leaves."""
    rise = min(0.42, width * 0.15)
    pts = segment(x, z, width, height, rise)
    shape = Polygon(pts)
    if not f.shape.covers(shape) or any(shape.intersects(cut) for cut in f.cuts):
        return
    f.cuts.append(shape)
    r = 0.17 if tall or door else 0.125
    inner = segment(x, z + r, width - 2 * r, height - 2 * r, max(0.06, rise - r / 2))
    depth = 0.66 if door else 0.31
    f.strip(pts, inner, 0.02, 0.14, "cream")
    f.strip(inner, inner, 0.14, -depth, "sandstone")
    f.fill(
        Polygon(inner),
        "oak-doors" if door else "ironlight" if tall else "sash",
        -depth,
        (x - width / 2 + r, z + r, width - 2 * r, height - 2 * r),
    )
    f.ledge(x, z - 0.09, width + 0.20, 0.12, 0.22, "lip")
    if door:
        bar = box(x - width / 2 + r, z + height * 0.77, x + width / 2 - r, z + height * 0.77 + 0.12)
        f.relief(bar.exterior.coords[:-1], -depth + 0.12, "wood", -depth)
        for sign in (-1, 1):
            handle = x + sign * 0.12
            plate = box(handle - 0.023, z + 1, handle + 0.023, z + 1.22)
            f.relief(plate.exterior.coords[:-1], -depth + 0.16, "brass", -depth)
    elif not tall:
        f.relief(
            [
                (x - width * 0.37, z - 0.08),
                (x - width * 0.25, z - 0.23),
                (x, z - 0.31),
                (x + width * 0.25, z - 0.23),
                (x + width * 0.37, z - 0.08),
            ],
            0.08,
            "cream",
        )


def strip_across(f, z, height, depth, material):
    """Stop the string course at each actual end or interruption of this survey face."""
    a, _, b, _ = f.shape.bounds
    shape = f.shape.intersection(box(a - 0.1, z, b + 0.1, z + height))
    if shape.geom_type == "Polygon" and shape.area > 0.02:
        f.relief(list(shape.exterior.coords)[:-1], depth, material)


def arched_frieze(f, start, end, eaves, bays):
    """The white heads of the blind arcade under the eaves; brick shows between the drops."""
    pitch = (end - start) / bays
    for i in range(bays):
        left = start + i * pitch
        t = np.linspace(math.pi, 0, 11)
        edge = [(left + pitch * (0.5 + 0.5 * math.cos(v)), eaves - 1.42 + 1.17 * math.sin(v)) for v in t]
        f.relief([*edge, (left + pitch, eaves), (left, eaves)], 0.15, "cream")
        f.ledge(left + 0.08, eaves - 1.52, 0.16, 0.18, 0.17, "cream")
    f.ledge((start + end) / 2, eaves - 0.07, end - start + 0.5, 0.20, 0.43, "lip")


def cartouche(f, cx):
    # The outer edge clips the photographic detail to the raised scrollwork.
    outline = [
        (0, 0.48),
        (0.05, 0.46),
        (0.04, 0.18),
        (0.10, 0.18),
        (0.08, 0.02),
        (0.12, 0),
        (0.16, 0.05),
        (0.37, 0.05),
        (0.39, 0.01),
        (0.59, 0.01),
        (0.62, 0.06),
        (0.83, 0.06),
        (0.87, 0.02),
        (0.90, 0.05),
        (0.88, 0.20),
        (0.93, 0.20),
        (0.94, 0.44),
        (1, 0.48),
        (1, 0.52),
        (0.93, 0.54),
        (0.95, 0.79),
        (0.91, 0.80),
        (0.91, 0.99),
        (0.77, 0.99),
        (0.76, 0.96),
        (0.27, 0.96),
        (0.26, 1),
        (0.13, 1),
        (0.13, 0.80),
        (0.06, 0.81),
        (0.06, 0.57),
        (0.01, 0.56),
    ]
    width, height, base = 6.35, 3.68, 15.62
    pts = np.array([(cx + (u - 0.5) * width, base + (1 - v) * height) for u, v in outline])
    f.relief(pts, 0.24, "cream")
    f.fill(Polygon(pts), "guild-arms", 0.25, (cx - width / 2, base, width, height))
    for sign in (-1, 1):
        m = cx + sign * 4.55
        shield = [(m - 0.63, 18.42), (m + 0.63, 18.42), (m + 0.50, 17.04), (m, 16.76), (m - 0.50, 17.04)]
        f.relief(shield, 0.18, "lip")
        f.relief([(m + (x - m) * 0.84, 17.65 + (z - 17.65) * 0.84) for x, z in shield], 0.2, "iron")
        for d in (-1, 1):
            f.relief(
                [(m - d * 0.31, 17.15), (m + d * 0.41, 18.05), (m + d * 0.24, 18.16), (m - d * 0.37, 17.2)],
                0.22,
                "brass",
            )
    f.fill(box(cx - 5.7, 14.58, cx + 5.7, 15.48), "guild-name", 0.04, (cx - 5.7, 14.58, 11.4, 0.90))


def gable(f, cx, width, base, height, round_light=False):
    # A parapet of scrolled shoulders with small pier caps and a central attic.
    half = [
        (0, 1.0),
        (0.31, 1.0),
        (0.31, 0.91),
        (0.36, 0.88),
        (0.36, 0.72),
        (0.43, 0.64),
        (0.55, 0.59),
        (0.68, 0.56),
        (0.78, 0.51),
        (0.83, 0.43),
        (0.85, 0.33),
        (0.85, 0.27),
        (0.96, 0.27),
        (0.96, 0.18),
        (1, 0.17),
        (1, 0),
    ]
    profile = [(cx - s * width / 2, base + h * height) for s, h in half[:0:-1]]
    profile += [(cx + s * width / 2, base + h * height) for s, h in half]
    pts = np.array(profile)
    # The back is visible above the roof; close both sides of the parapet.
    f.relief(pts, 0.28, "cream", -0.27)
    for tri in shapely.get_parts(shapely.constrained_delaunay_triangles(Polygon(pts))):
        q = np.array(orient(tri, -1).exterior.coords)[:3]
        f.mesh.face(f.lift(q, -0.27), "lip")
    f.ledge(cx, base + height * 0.14, width, 0.19, 0.4, "lip")
    f.ledge(cx, base + height * 0.93, width * 0.38, 0.20, 0.40, "lip")
    # Cap the curved shoulders, then flank the attic light with shallow panelled piers.
    contour = pts[1:-1]
    for v, w in itertools.pairwise(contour):
        if abs(w[0] - v[0]) > 0.02:
            f.relief([v, w, w + [0, -0.12], v + [0, -0.12]], 0.38, "lip", 0.26)
    for side in (-1, 1):
        for fraction, h in [(0.15, 0.83), (0.44, 0.26)]:
            x = cx + side * width * fraction
            f.ledge(x, base + 0.30, 0.25, height * h - 0.30, 0.36, "cream")
            f.ledge(x, base + height * h - 0.20, 0.38, 0.16, 0.42, "lip")
    for s in (-1, 1):
        for frac, z in [(0.92, 0.27), (0.29, 1.00)]:
            p = f.lift([(cx + s * width * frac / 2, base + z * height)])[0]
            lathe(
                f.mesh,
                *p[:2],
                [
                    (p[2], 0.32),
                    (p[2] + 0.16, 0.33),
                    (p[2] + 0.22, 0.13),
                    (p[2] + 0.40, 0.23),
                    (p[2] + 0.64, 0.12),
                    (p[2] + 0.77, 0),
                ],
                "lip",
                8,
            )
    z = base + height * 0.6
    if round_light:
        ts = np.linspace(0, math.tau, 24, endpoint=False)
        ring = np.column_stack((cx + 0.89 * np.cos(ts), z + 0.89 * np.sin(ts)))
        inner = (ring - [cx, z]) * 0.77 + [cx, z]
        f.strip(ring, inner, 0.38, 0.32, "lip")
        f.fill(Polygon(inner), "glass", 0.30)
        f.ledge(cx, z - 0.64, 0.07, 1.28, 0.34, "iron")
    else:
        for s in (-1, 1):
            f.fill(box(cx + s * 0.61 - 0.39, z - 0.50, cx + s * 0.61 + 0.39, z + 0.50), "glass", 0.29)


def decorate(f, i, kind, ring, building):
    # The two chimney terminals and the office roof lantern have profiles finer than the survey.
    if building == STACK or (building == MALT and i >= 81) or (building == OFFICE and i >= 64):
        return
    if kind == 1:
        f.finish("branik-felt" if abs(f.normal[2]) > 0.975 else "branik-clay")
        return
    a, lo, b, hi = f.shape.bounds
    span = b - a
    if f.normal[2] > 0.2 or f.normal[2] < -0.2 or span < 1.6 or hi - lo < 1.2:
        f.finish("cream" if building == OFFICE else "firebrick")
        return
    if building == OFFICE:
        office_wall(f, i, a, b, lo, hi)
    elif building == MALT:
        malt_wall(f, i, a, b, lo, hi)
    else:
        brew_wall(f, i, a, b, lo, hi)


def malt_wall(f, i, a, b, lo, hi):
    width, cx = b - a, (a + b) / 2
    f.bands.extend([(-1, 4.78, "branik-base")])
    if i in (32, 33, 56, 57):
        count = {32: 3, 33: 6, 56: 2, 57: 3}[i]
        centres = np.linspace(a + width / (2 * count), b - width / (2 * count), count)
        if i == 56:
            centres = [cx - 2.0, cx + 2.0]
        rows = [(0.57, 3.40), (5.07, 2.40), (8.64, 2.40), (12.28, 2.40), (15.94, 1.76)]
        for j, (z, h) in enumerate(rows):
            if i == 56 and j >= 3:
                continue
            for k, x in enumerate(centres):
                opening(f, x, z, 1.66 if i == 56 or j == 0 else 2.06, h, door=i == 32 and j == 0 and k == 0)
        if i == 56:  # the third storey has the same two windows below the guild arms
            for x in centres:
                opening(f, x, 11.88, 1.65, 2.19)
            cartouche(f, cx)
        for z in [4.67, 8.05, 11.70, 15.35]:
            if i != 56 or z < 12:
                strip_across(f, z, 0.18, 0.12, "cream")
        eaves = 21.0 if i in (56, 57) else 18.70
        for x in (a + 0.55, b - 0.55):
            f.ledge(x, 4.82, 1.06, eaves - 4.82, 0.10, "cream")
            for z in np.arange(5.18, eaves - 0.2, 0.46):
                f.ledge(x, z, 1.08, 0.026, 0.13, "lip")
        arched_frieze(f, a + 1.05, b - 1.05, eaves, 5 if i == 56 else count * 2)
        if i in (32, 56):
            gable(f, cx, width + 0.38, eaves, 6.70 if i == 56 else 5.26, i == 56)
    else:
        # Malt floors in the flat-roofed return have regularly spaced paired sashes.
        count = round(width / 4.55) if width >= 2.8 else 0
        for j in range(count):
            x = a + (j + 0.5) * width / count
            for z in (0.66, 5.25, 8.88, 12.49, 16.08):
                opening(f, x, z, min(1.70, width * 0.58), 2.42, door=(i in (24, 71) and j == 1 and z < 1))
        if width > 3.5:
            for z in (4.72, 8.23, 11.82, 15.44, 19.5):
                strip_across(f, z, 0.14, 0.12, "cream")
    f.finish("branik-brick")


def brew_wall(f, i, a, b, lo, hi):
    width = b - a
    f.bands.append((-1, 3.95, "branik-base"))
    if i == 10:
        # Place openings by their X position on the full north elevation across the gable joint.
        def at(x):
            return float(f.flat([[x, 14.65, 1]])[0, 0])

        for x in (10.4, 15.5, 20.6):
            u = at(x)
            opening(f, u, 4.25, 3.16, 5.25, tall=True)
            for s in (-1, 1):
                opening(f, u + s * 0.77, 10.36, 1.46, 2.77)
            opening(f, u, 0.59, 2.04, 3.05, door=(x == 20.6))
        for x in (26.4, 31.0, 35.6, 40.0):
            u = at(x)
            opening(f, u, 0.62, 1.76, 3.06, door=(x == 31))
            opening(f, u, 4.57, 2.05, 3.62, tall=True)
            opening(f, u, 9.52, 1.90, 2.80)
        for x in (7.9, 12.95, 18.05, 23.1):
            f.ledge(at(x), 3.94, 0.76, 10.66, 0.15, "cream")
        for z in (3.91, 9.75):
            strip_across(f, z, 0.23, 0.15, "cream")
        gable(f, at(15.53), 16.6, 14.62, 6.85)
        arched_frieze(f, at(23.4), at(7.7), 14.60, 6)
    else:
        count = max(1, round(width / 3.9))
        if width > 2.65:
            for j in range(count):
                x = a + (j + 0.5) * width / count
                for z, h in [(0.57, 3.28), (4.36, 3.14), (9.0, 3.21), (14.41, 2.77)]:
                    opening(
                        f,
                        x,
                        z,
                        min(width * 0.53, 2.12),
                        h,
                        tall=(z == 4.36),
                        door=(i in (11, 49, 68, 69, 101) and j == count // 2 and z < 1),
                    )
        for z in (3.9, 8.44, 13.50, 18.77):
            strip_across(f, z, 0.16, 0.13, "cream")
        if i in (12, 49):
            gable(f, (a + b) / 2, width, 14.45 if i == 12 else 10.50, 6.4 if i == 12 else 7.8)
    f.finish("branik-brick")


def office_wall(f, i, a, b, lo, hi):
    width = b - a
    f.bands.extend([(-2, 0.07, "sandstone"), (0.07, 4.8, "branik-base")])
    if width > 2.7:
        count = max(1, round(width / 3.32))
        for k in range(count):
            x = a + (k + 0.5) * width / count
            opening(f, x, -0.05, min(1.65, width * 0.47), 3.29, door=i in (13, 23, 31, 60) and k == 0)
            opening(f, x, 5.46, min(1.78, width * 0.56), 3.73)
        for z, h, d in [(4.68, 0.22, 0.21), (9.74, 0.19, 0.16), (10.77, 0.25, 0.35)]:
            strip_across(f, z, h, d, "cream")
    if i in (3, 6, 31):
        gable(f, (a + b) / 2, width + 0.2, 11.06, hi - 10.57)
    f.finish("cream")


def bridge(mesh):
    # The covered timber link spans the lane at second-floor level.
    for y, reverse in [(9.7, False), (12.48, True)]:
        ends = [(0.56, y), (7.41, y)]
        if reverse:
            ends.reverse()
        pts = np.array([[*ends[0], 10.47], [*ends[1], 10.47], [*ends[1], 13.86], [*ends[0], 13.86]])
        f = Plane(mesh, pts)
        a, _, b, _ = f.shape.bounds
        for frac in (0.27, 0.73):
            u = a + (b - a) * frac
            f.opening(u, 11.31, 1.10, 1.62, trim="wood", frame=0.10, depth=0.17)
        f.finish("wood")
        for u in np.arange(a + 0.10, b, 0.24):
            if all(abs(u - (a + (b - a) * frac)) > 0.57 for frac in (0.27, 0.73)):
                f.ledge(u, 10.48, 0.027, 3.35, 0.028, "firebrick")
    for z, rev, mat in [(10.47, True, "wood"), (13.86, False, "slate")]:
        pts = [(0.51, 9.52, z), (7.47, 9.52, z), (7.47, 12.67, z), (0.51, 12.67, z)]
        mesh.face(pts[::-1] if rev else pts, mat)


def kiln_cowl(mesh):
    # The turning cap is asymmetric. Its slanted oval mouth is visible from Údolní.
    x, y = -31.64, 8.48
    lathe(
        mesh, x, y, [(25.1, 1.67), (30.62, 1.67), (30.75, 1.78), (31.03, 1.78), (31.16, 1.63)], "firebrick", 28
    )
    for z in (27.55, 28.76, 29.88, 30.50):
        lathe(mesh, x, y, [(z, 1.69), (z + 0.075, 1.69)], "iron", 28)
    t = np.linspace(0, math.tau, 28, endpoint=False)
    rings = []
    for z, r, dy, pitch in [
        (31.16, 1.64, 0, 0),
        (31.62, 1.65, 0, 0),
        (32.76, 1.54, 0.18, 0.39),
        (33.79, 1.38, 0.54, 0.79),
    ]:
        rings.append(np.column_stack((x + r * np.cos(t), y + dy + r * np.sin(t), z + pitch * np.sin(t))))
    for lower, upper in itertools.pairwise(rings):
        for i in range(len(t)):
            j = (i + 1) % len(t)
            mesh.face([lower[i], lower[j], upper[j], upper[i]], "slate")
    rim = rings[-1]
    inside = rim.mean(0) + (rim - rim.mean(0)) * 0.89
    for i in range(len(t)):
        j = (i + 1) % len(t)
        mesh.face([rim[i], rim[j], inside[j], inside[i]], "iron")
    mesh.face(inside, "soot")


def malt_roof(mesh):
    # Two low dormer lights on the street slope flank the iron exhausts at the ridge.
    for x in (-17.9, -5.7):
        y = 12.99
        arch = segment(0, 0, 1.56, 1.08, 0.64)[2:]
        loop = np.vstack(([[-0.87, 0], [0.87, 0]], arch))
        pts = np.column_stack((x - loop[:, 0], np.full(len(loop), y), 19.51 + loop[:, 1]))
        f = Plane(mesh, pts)
        lo, _, hi, _ = f.shape.bounds
        opening(f, (lo + hi) / 2, 19.58, 0.99, 0.73)
        f.finish("wood")
        along = np.array([0, -1.69, 0.75])
        for a, b in zip(pts, np.roll(pts, -1, axis=0)):
            mesh.face([a, a + along, b + along, b], "slate")
    for x, z in [(-20.0, 1.24), (-12.15, 1.98), (-10.8, 1.35), (-2.10, 1.04)]:
        lathe(
            mesh, x, 7.99, [(22.56, 0.32), (22.91 + z, 0.32), (23.00 + z, 0.49), (23.16 + z, 0.06)], "soot", 10
        )


def chimney(mesh):
    # The boiler stack has a yellow diamond band immediately below its projecting head.
    x, y = 30.85, -31.97
    lathe(
        mesh,
        x,
        y,
        [(0.40, 2.88), (2.36, 2.88), (2.67, 2.45), (3.04, 2.30), (3.31, 2.12), (12.4, 1.93), (45.49, 1.32)],
        "firebrick",
        32,
    )
    for z in np.arange(11, 45, 3.0):
        r = np.interp(z, [3.31, 12.4, 45.49], [2.12, 1.93, 1.32])
        lathe(mesh, x, y, [(z, r + 0.018), (z + 0.075, r + 0.018)], "iron", 32)
    lathe(
        mesh,
        x,
        y,
        [(45.49, 1.32), (47.68, 1.28), (47.83, 1.43), (48.08, 1.43)],
        "buff",
        32,
    )
    for i in range(12):

        def p(angle, z):
            r = 1.35 - (z - 45.5) * 0.019
            return (x + r * math.cos(angle), y + r * math.sin(angle), z)

        angle = i * math.tau / 12
        mesh.face(
            [p(angle, 45.54), p(angle + math.pi / 12, 46.6), p(angle, 47.62), p(angle - math.pi / 12, 46.6)],
            "firebrick",
        )
    lathe(
        mesh,
        x,
        y,
        [(48.0, 1.47), (48.21, 1.49), (48.35, 1.58), (49.31, 1.58), (49.31, 1.06), (48.57, 1.06)],
        "soot",
        32,
    )


def street_wall(mesh):
    # OSM way 141250386. The gate at its southern end stays open. The fieldstone
    # cheek descends to Údolní; the ironwork and piers sit on the level terrace.
    line = np.array(
        [[-39.27, 22.09], [-38.04, 42.82], [-32.91, 50.23], [-15.91, 60.92], [-11.33, 61.58], [16.52, 61.77]]
    )
    walls = []
    for idx, (p, q) in enumerate(itertools.pairwise(line)):
        dist = np.linalg.norm(q - p)
        along = (q - p) / dist
        across = np.array([-along[1], along[0]])
        # Both faces and the coping extend past the survey terrain at the toe.
        poly = [
            (p - across * 0.42).tolist(),
            (q - across * 0.42).tolist(),
            (q + across * 0.42).tolist(),
            (p + across * 0.42).tolist(),
        ]
        walls.append([poly])
        for a, b in [(p - across * 0.42, q - across * 0.42), (q + across * 0.42, p + across * 0.42)]:
            f = Plane(mesh, np.array([[*a, -4.4], [*b, -4.4], [*b, 1.08], [*a, 1.08]]))
            f.finish("branik-rubble")
        mesh.course(np.array(poly), (1.08, 0.04), (1.23, 0.04), "lip")
        bays = round(dist / 4.15)
        for k in range(bays + (idx == len(line) - 2)):
            at = p + (q - p) * k / bays
            ring = np.array(
                [
                    at + along * x + across * y
                    for x, y in [(-0.29, -0.29), (0.29, -0.29), (0.29, 0.29), (-0.29, 0.29)]
                ]
            )
            mesh.course(ring, (1.22, 0), (2.89, 0), "firebrick")
            mesh.course(ring, (2.87, 0.07), (3.01, 0.07), "lip")
        # Narrow square-section bars and two continuous rails leave gaps from either side.
        for u in np.arange(0.18, dist - 0.1, 0.21):
            x, y = p + along * u
            mesh.box(x - 0.023, y - 0.023, x + 0.023, y + 0.023, 1.21, 2.65, "iron")
        for z in (1.55, 2.43):
            rail = np.array([p - across * 0.034, q - across * 0.034, q + across * 0.034, p + across * 0.034])
            mesh.course(rail, (z, 0), (z + 0.065, 0), "iron")
    return line.tolist(), walls


def finish(mesh):
    bridge(mesh)
    malt_roof(mesh)
    kiln_cowl(mesh)
    chimney(mesh)
    # The office's central ogee lantern has an open neck and a slender finial.
    lathe(
        mesh,
        27.09,
        55.58,
        [
            (18.21, 2.17),
            (21.72, 2.0),
            (22.18, 2.32),
            (22.44, 2.36),
            (23.0, 1.86),
            (23.73, 1.52),
            (24.4, 1.10),
            (25.06, 0.87),
            (25.22, 0.93),
        ],
        "wood",
        4,
        math.pi / 4,
    )
    for dx in (-0.54, 0.54):
        for dy in (-0.54, 0.54):
            mesh.box(
                27.09 + dx - 0.09, 55.58 + dy - 0.09, 27.09 + dx + 0.09, 55.58 + dy + 0.09, 25.17, 26.24, "wood"
            )
    lathe(
        mesh,
        27.09,
        55.58,
        [(26.22, 0.99), (26.42, 1.10), (26.65, 0.97), (27.35, 0.57), (27.90, 0.17), (28.30, 0.16), (28.70, 0)],
        "wood",
        8,
        math.pi / 8,
    )
    line, walls = street_wall(mesh)
    return {
        "walkingFloor": {
            "pavement": [[[[0.74, 9.66], [7.20, 9.66], [7.20, 12.51], [0.74, 12.51]]]],
            "walls": walls,
            "replacedWalls": [line],
        }
    }


if __name__ == "__main__":
    print(json.dumps(build(SITE, textures(), square_crs()), separators=(",", ":")))
