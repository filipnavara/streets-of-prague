"""Jindřišská věž, viewed from Jindřišská along the tram tracks.

Run this file to rebuild only the tower and print its placement. The bell chamber
and the outline of the hipped roof follow IPR BD3_Prah_6-1, building _85683.
"""

import json
import math
import sys
from itertools import pairwise
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from pyproj import Transformer
from scipy.ndimage import gaussian_filter
from shapely.geometry import Polygon, box

ROOT = Path(__file__).resolve().parents[2]
for folder in ("prague-castle", "old-town-square", "national-theatre"):
    sys.path.insert(0, str(ROOT / "assets" / folder))
from craft import Atlas, Building, at, edges, lathe, rect, rod, square_crs
from masonry import Plane, arch, plane_at
from materials import SCALE
from vinohradska_vodarenska_vez import clock_dial

NAME = "jindrisska-vez"
CENTRE = np.array([-2542.95, 2833.4])
ANGLE = math.radians(-43.8)
BASE = 194.78
WIDTH, DEPTH = 12.46, 10.86
FOOT = rect(0, 0, WIDTH, DEPTH)
GOLD = (249, 205, 103)


def masonry(rng):
    # A periodic field of quarry blocks. Keep the bed joints level but let
    # individual faces chip away from them, especially along the lower edge.
    n = 544
    im = Image.new("RGB", (n, n), (146, 136, 121))
    d = ImageDraw.Draw(im)
    courses = np.array([31, 27, 38, 22, 30, 26, 33, 24, 31, 35, 29, 22, 34, 24, 35, 28, 33, 26, 16])
    for y, h in zip(np.cumsum(courses) - courses, courses):
        count = rng.integers(8, 13)
        seams = np.rint(np.linspace(0, n, count + 1)).astype(int)
        seams[1:-1] += rng.integers(-12, 12, size=count - 1)
        seams -= rng.integers(0, 50)
        for a, b in pairwise(seams):
            tone = rng.normal(0, 10) + (23 if rng.random() < 0.063 else 0)
            colour = np.array([112, 104, 93]) + tone + rng.normal(0, 1.4, 3)
            for x in (a, a + n):
                r = x + b - a - 1
                pts = [(x + 2, y + 1), (r - 3, y + 1), (r, y + 3), (r - 1, y + h - 4),
                       (r - 4, y + h - 1), (x + 3, y + h - 2), (x + 1, y + h - 4)]
                d.polygon(pts, fill=tuple(colour.astype(int)))
                d.line(pts[0:2], fill=tuple((colour + 18).astype(int)))
                d.line(pts[3:6], fill=tuple((colour - 24).astype(int)))
    grain = rng.normal(size=(n, n))
    fleck = 6 * grain
    for sigma, amplitude in [(1.2, 4), (3.4, 4), (14, 3), ((56, 10), 2)]:
        blur = gaussian_filter(grain, sigma, mode="wrap")
        fleck += amplitude * blur / blur.std()
    return Image.fromarray(np.uint8(np.clip(np.asarray(im) + fleck[:, :, None], 0, 255)))


def banner(pale):
    paper, ink = ((213, 201, 168), (61, 65, 68)) if pale else ((170, 73, 42), (252, 227, 181))
    im = Image.new("RGB", (136, 408), paper)
    d = ImageDraw.Draw(im)
    for x in (5, 130):
        d.line((x, 0, x, 407), fill=ink, width=2)
    d.line((11, 27, 125, 27), fill=ink, width=2)
    # A simplified bell with a scalloped lip, and the five spires above it.
    for x, h in ((36, 90), (68, 43), (100, 90)):
        d.polygon([(x - 6, 133), (x, h), (x + 6, 133)], fill=ink)
        d.ellipse((x - 2, h - 3, x + 2, h + 1), fill=ink)
    d.polygon([(37, 134), (68, 70), (99, 134)], fill=ink)
    d.rectangle((31, 131, 105, 173), fill=ink)
    for x in (48, 74):
        d.rounded_rectangle((x, 137, x + 14, 164), 6, fill=paper)
    lines = (("RESTAURACE", 14), ("ZVONICE", 22)) if pale else (("JINDRISSKA", 16), ("VEZ", 35))
    for (label, size), y in zip(lines, (210, 243)):
        d.text((68, y), label, fill=ink, font_size=size, anchor="mm")
    if not pale:
        # Draw the carons and the acute missing from Pillow's embedded face.
        for x, y, w in [(59, 202, 3), (74, 202, 3), (68, 226, 5), (89, 226, 5)]:
            d.line([(x - w, y - 3), (x, y), (x + w, y - 3)], fill=ink, width=2)
        d.line((108, 202, 112, 198), fill=ink, width=2)
    d.line((13, 280, 123, 280), fill=ink, width=2)
    d.ellipse((61, 338, 75, 352), fill=ink)
    d.polygon([(40, 342), (49, 329), (52, 310), (60, 300), (76, 300), (84, 310),
               (87, 329), (96, 342)], fill=ink)
    return im


def plaque(bell):
    ink = (226, 194, 129)
    im = Image.new("RGB", (128, 180), (42, 39, 36))
    d = ImageDraw.Draw(im)
    d.rectangle((4, 4, 123, 175), outline=ink, width=2)
    if bell:
        d.ellipse((54, 100, 74, 120), fill=ink)
        d.polygon([(24, 106), (35, 91), (41, 54), (59, 39), (69, 39),
                   (87, 54), (93, 91), (104, 106)], fill=ink)
        d.line((34, 96, 95, 96), fill=(42, 39, 36), width=3)
        d.text((64, 144), "ZVONICE", font_size=20, anchor="mm", fill=ink)
    else:
        d.text((64, 34), "1476", font_size=30, anchor="mm", fill=ink)
        d.line((14, 57, 114, 57), fill=ink, width=2)
        d.ellipse((29, 75, 99, 145), outline=ink, width=3)
        for a in np.arange(12) * math.pi / 6:
            d.line([(64 + r * math.cos(a), 110 + r * math.sin(a)) for r in (26, 34)], fill=ink, width=2)
        d.line([(50, 93), (64, 110), (83, 98)], fill=ink, width=4)
    return im


def textures():
    rng = np.random.default_rng(85683)
    slate = Image.new("RGB", (240, 240), (38, 40, 44))
    d = ImageDraw.Draw(slate)
    for i, y in enumerate(range(0, 240, 10)):
        for x in range(-10 * (i % 2), 240, 20):
            c = np.array([77, 80, 84]) + int(rng.normal(0, 7))
            d.rectangle((x, y, x + 18, y + 8), fill=tuple(c))
            d.line((x + 1, y + 7, x + 18, y + 7), fill=tuple(c + 10))
    glass = Image.new("RGB", (96, 144), (39, 43, 42))
    d = ImageDraw.Draw(glass)
    for i in range(-144, 100, 24):
        d.line((i, 0, i + 144, 144), fill=(85, 91, 87), width=2)
        d.line((i, 144, i + 144, 0), fill=(85, 91, 87), width=2)
    metal = Image.new("RGB", (100, 200), (83, 115, 103))
    d = ImageDraw.Draw(metal)
    for x in (25, 75):
        d.polygon([(x - 19, 185), (x - 19, 54), (x, 15), (x + 19, 54), (x + 19, 185)],
                  fill=(55, 80, 73), outline=(143, 162, 137), width=4)
        d.ellipse((x - 13, 51, x + 13, 77), outline=(112, 140, 123), width=4)
        d.line((x, 78, x, 184), fill=(114, 139, 119), width=4)
    SCALE.update({"jindrich-slate": (3.84, 4.12)})
    stone = masonry(rng)
    skirt = np.array(stone.crop((0, 0, 416, 108)), dtype=float)
    skirt *= np.linspace(.92, .57, 108)[:, None, None]
    return Atlas(1024, {
        "stonework": stone, "plinth": Image.fromarray(skirt.astype(np.uint8)),
        "jindrich-slate": slate, "panels": metal, "bell": plaque(True), "date": plaque(False),
        "clock": clock_dial((26, 35, 33), GOLD), "quarries": glass,
        "restaurant": banner(True), "tower": banner(False),
    }, {
        "sandstone": (94, 86, 74), "stone": (137, 126, 109), "light": (169, 155, 132), "soot": (76, 69, 60),
        "reveal": (84, 77, 68), "shadow": (26, 23, 21), "iron": (48, 45, 40),
        "wood": (73, 53, 39), "oak": (102, 74, 48), "boards": (58, 46, 37),
        "gold": GOLD, "brass": (177, 137, 73), "lead": (68, 72, 76),
        "copper": (87, 123, 111), "rim": (119, 147, 126), "seam": (53, 77, 71),
    })


def surround(f, x, base, width, height, courses, mat):
    """Cut one opening. Each course steps in towards the clear span."""
    last = None
    for inset, depth, colour in courses:
        opening = arch(x, base + inset, width - 2 * inset, height - 2 * inset, "pointed")
        if last is None:
            f.cuts.append(Polygon(opening))
        else:
            f.strip(last, opening, previous, depth, colour)
        last, previous = opening, depth
    if mat == "quarries":
        for i in (-1, 0):
            for j in range(3):
                u, z = x + i * 1.18, base + j * 2
                f.fill(Polygon(last).intersection(box(u, z, u + 1.18, z + 2)), mat, depth, (u, z, 1.18, 2))
    else:
        f.fill(Polygon(last), mat, depth)
    return last


def louvres(f, x):
    outline = surround(f, x, 25.07, 3.37, 8.54, [
        (0, 0, None), (.09, .055, "stone"), (.18, .055, "light"),
        (.25, -.07, "soot"), (.29, -.48, "reveal"), (.34, -.65, "iron"),
    ], "shadow")
    # The upper ends of the slats follow the pointed head, including its cusp.
    for z in np.arange(25.47, 33.14, .25):
        half = np.interp([z, z + .16], outline[2:9, 1], outline[2:9, 0] - x)
        a, b = [v - .015 for v in half]
        f.mesh.face([*f.lift([(x - a, z), (x + a, z)], -.31),
                     *f.lift([(x + b, z + .16), (x - b, z + .16)], -.52)], "boards")
    f.relief(arch(x, 25.35, .115, 7.7, "square"), -.21, "wood", -.54)
    for z in (25.41, 27.1, 29.5, 31.12):
        f.relief(arch(x, z, 2.8, .14, "square"), -.19, "wood", -.34)
    f.ledge(x, 24.9, 3.6, .18, .22, "stone")


def bars(f, x, z, w, h):
    f.opening(x, z, w, h, frame=.135, depth=.27, infill="quarries", trim="light")
    f.ledge(x, z - .12, w + .26, .14, .22, "stone")
    for u in np.linspace(x - w / 2 + .24, x + w / 2 - .24, 5):
        rod(f.mesh, f.lift((u, z + .1)), f.lift((u, z + h - .1)), .022, "iron", 4)
    for v in (z + .34 * h, z + .68 * h):
        rod(f.mesh, f.lift((x - w / 2 + .1, v)), f.lift((x + w / 2 - .1, v)), .026, "iron", 4)


def portal(f, x):
    m = f.mesh
    surround(f, x, -.13, 3.44, 5.79, [
        (0, 0, None), (.04, .23, "stone"), (.14, .3, "light"), (.21, .29, "stone"),
        (.3, .11, "reveal"), (.37, .16, "light"), (.45, .05, "stone"),
        (.5, -.11, "soot"), (.54, -.28, "reveal"), (.6, -.28, "oak"),
        (.63, -.36, "wood"),
    ], "quarries")
    for s in (-1, 1):
        cx = x + s * .55
        f.relief(arch(cx, .38, 1.095, 2.64, "square"), -.275, "wood", -.36)
        for z, h in ((.53, .59), (1.24, 1.62)):
            frame = box(cx - .423, z, cx + .423, z + h)
            f.fill(frame, "quarries" if z > 1 else "boards", -.266, (cx - .423, z, .846, h))
            outer = arch(cx, z - .039, .923, h + .078, "square")
            inner = arch(cx, z, .846, h, "square")
            f.strip(outer, inner, -.275, -.215, "oak")
            f.strip(inner, inner, -.215, -.27, "wood")
        for a in (-.14, .14):
            f.relief(arch(cx + a, 1.24, .034, 1.62, "square"), -.221, "wood", -.27)
        handle = x + s * .109
        rod(m, f.lift((handle, 1.36), -.156), f.lift((handle, 1.78), -.156), .028, "brass")
        for z in (1.39, 1.75):
            rod(m, f.lift((handle, z), -.28), f.lift((handle, z), -.156), .021, "brass")
        # Paired lancets above the transom and the moulded archivolt on each jamb.
        top = arch(cx, 2.99, 1.03, 1.16, "pointed")[2:]
        for p, q in pairwise(top):
            rod(m, f.lift(p, -.28), f.lift(q, -.28), .043, "oak", 5)
        u, v = f.lift((x + s * 1.57, 0), .28)[:2]
        lathe(m, u, v, [(.09, .25), (.98, .25), (1.12, .164), (2.79, .164),
                        (2.83, .21), (2.98, .25), (3.08, .2), (3.13, .22),
                        (3.24, .17), (4.52, .12), (5.24, 0)], "light", 8)
        f.ledge(x + 2.55 * s, 1.39, .75, .99, .088, "brass")
        u = x + 2.55 * s - .34
        f.fill(box(u, 1.43, u + .68, 2.34), "bell" if s > 0 else "date", .102, (u, 1.43, .68, .91))
    f.relief(arch(x, 2.94, 2.28, .14, "square"), -.19, "oak", -.34)
    f.relief(arch(x, 3.07, .085, 1.92, "square"), -.24, "oak", -.32)
    f.ledge(x, -.02, 2.98, .36, .74, "stone")
    f.ledge(x, .32, 3.12, .12, .85, "light")
    m.box(-1.16, -DEPTH / 2, 1.16, -DEPTH / 2 + .38, .18, .44, "stone")
    u, v = f.lift((x, 0), .16)[:2]
    lathe(m, u, v, [(5.33, .13), (5.69, .18), (5.8, .26), (5.95, .19),
                    (6.02, .1), (6.56, 0)], "light", 8)
    for s in (-1, 1):
        rod(m, (u, v, 5.79), (u + .32 * s, v, 5.96), .071, "stone")


def hanging(f, x, mat, phase):
    # Use the same UV field across all folds, clipping it at the notched hem.
    top, w, h = 24.79, 2.9, 8.52
    def seam(t):
        u = x + w * (t - .5)
        low = top - h + .53 * (1 - 2 * abs(t - .5))
        depth = .34 + .07 * math.sin(phase + 8 * math.pi * t)
        return f.lift((u, low), depth), f.lift((u, top), .26), (top - low) / h

    rod(f.mesh, f.lift((x - 1.65, top), .26), f.lift((x + 1.65, top), .26), .057, "iron")
    for a, b in pairwise(np.linspace(0, 1, 17)):
        p, q, v = seam(a)
        r, s, t = seam(b)
        f.mesh.face([p, r, s, q], mat, [(a, v), (b, t), (b, 0), (a, 0)])


def oriel(f, x, z):
    for i, width in enumerate((1.09, 1.38, 1.62, 1.91)):
        f.ledge(x, z + .22 * i, width, .24, .23 + i * .24, "stone" if i % 2 else "light")
    f.ledge(x, z + .9, 1.68, 2.46, .88, "stone")
    f.ledge(x, z + 3.32, 1.9, .18, 1.03, "light")
    for s in (-1, 1):
        a = x + s * .35
        f.fill(box(a - .262, z + 1.18, a + .262, z + 3.12), "quarries", .901,
               (a - .262, z + 1.18, .524, 1.94))
    cap = [f.lift((x + u, z + 3.49), d) for u, d in [(-1, 1.11), (1, 1.11), (1, 0), (-1, 0)]]
    for a, b in edges(cap):
        f.mesh.face([a, b, f.lift((x, z + 4.65), 0)], "copper")


def shaft(mesh):
    for i, (a, b) in enumerate(edges(FOOT)):
        w = np.linalg.norm(b - a)
        x = w / 2
        f = plane_at(mesh, (a + b) / 2, (b - a) / w, w, -1.2, 36.68)
        if i == 0:
            portal(f, x)
            hanging(f, x - 1.94, "restaurant", .17)
            hanging(f, x + 1.94, "tower", 1.83)
        if i == 1:
            oriel(f, x - 3.91, 14.5)
        bars(f, x, 9.07, 1.23, 1.77)
        if i % 2:
            louvres(f, x)
        else:
            for offset in (-1.94, 1.94):
                louvres(f, x + offset)
        # Stagger the texture origin at course boundaries without breaking the horizontal joints.
        wall = f.shape
        for j in range(5):
            z = j * 8.25
            start = (j * 3.27 + i * 2.5) % 8.35
            for u in np.arange(-start, w, 8.35):
                section = wall.intersection(box(u, z, u + 8.35, z + 8.25))
                for cut in f.cuts:
                    section = section.difference(cut)
                f.fill(section, "stonework", uvbox=(u, z, 8.35, 8.25))
        for side in (-1, 1):
            # Leave a gap in the splayed plinth under the west portal.
            gap = 1.74 if i == 0 else 0
            length = x - gap + .17
            mid = x + side * (gap + length / 2)
            f.ledge(mid, -1.15, length, 1.84, .17, "reveal")
            u = mid - length / 2
            f.fill(box(u, -.89, u + length, .69), "plinth", .175, (u, -.89, length, 1.58))
            f.ledge(mid, .69, length, .22, .185, "stone")
            f.ledge(mid, .91, length, .098, .103, "light")
    for base, depth in ((12.1, .235), (23.86, .23), (34.77, .31), (35.89, .41)):
        profile = [(base, 0), (base + .085, depth * .7), (base + .185, depth),
                   (base + .28, depth), (base + .46, 0)]
        for (lower, upper), mat in zip(pairwise(profile), ("soot", "stone", "light", "lead")):
            mesh.course(FOOT, lower, upper, mat, cap=False)
    # The arcade's roof rises to a party wall on the irregular surveyed tower
    # footprint. Close its two exposed ends behind the square stone shaft.
    for a, b in [((-5.56, 6.74, 10.02), (-3.61, 5.3, 12.02)),
                 ((-1.32, 5.46, 14.43), (3.82, 5.63, 12.27))]:
        mesh.face([(*a[:2], -.1), (*b[:2], -.1), b, a], "stone")
    mesh.face([at(p, 36.68) for p in FOOT], "lead")


def finial(mesh, x, y, z, height, vane=False):
    r = .083 * height
    rod(mesh, (x, y, z), (x, y, z + height), .25 * r, "iron")
    lathe(mesh, x, y, [(z + .34 * height + a * r, b * r) for a, b in
                       [(-1, .2), (-.68, .84), (0, 1), (.68, .84), (1, .2)]], "gold", 8)
    if vane:
        a = z + .8 * height
        flag = [(x, y, a - 2 * r), (x + .58 * height, y, a + r), (x, y, a + 2 * r)]
        mesh.face(flag, "brass")
        mesh.face(flag[::-1], "brass")


def clock(f, x):
    m = f.mesh
    z = 38.45
    outline = np.array([(x - 1.99, 36.34), (x + 1.99, 36.34), (x + 1.99, 39.33),
                        (x, 42.12), (x - 1.99, 39.33)])
    f.relief(outline, .66, "copper", -1.02)
    # Copper cheeks and ridge flashing run back until they enter the sloping roof.
    for sign in (-1, 1):
        a = x + sign * 2.13
        hood = [f.lift((u, h), d) for u, h, d in
                [(a, 39.3, .92), (x, 42.31, .92), (x, 42.31, -1.99), (a, 39.3, -1.99)]]
        m.face(hood[::sign], "seam")
        m.face(hood[::-sign], "copper")
        for drop, size, mat in ((0, .079, "rim"), (.21, .049, "seam")):
            rod(m, f.lift((a, 39.3 - drop), .88), f.lift((x, 42.31 - drop), .88), size, mat)
        rod(m, f.lift((x + sign * 1.92, 36.39), .68), f.lift((x + sign * 1.92, 39.55), .68),
            .095, "rim", 6)
    finial(m, *f.lift((x, 42.31), .82), 1.18)

    def circle(r):
        angles = np.arange(48) * math.tau / 48
        return np.column_stack((x + r * np.cos(angles), z + r * np.sin(angles)))

    for (r, d), (s, e), mat in [
        ((1.85, .66), (1.79, .79), "rim"), ((1.79, .79), (1.7, .82), "seam"),
        ((1.7, .82), (1.67, .82), "brass"), ((1.67, .82), (1.67, .72), "iron"),
    ]:
        f.strip(circle(r), circle(s), d, e, mat)
    dial = circle(1.67)
    m.face(f.lift(dial, .72), "clock", .5 + (dial - (x, z)) * (1, -1) / 3.34)
    rod(m, f.lift((x, z), .72), f.lift((x, z), .9), .11, "gold", 12)


def hands(f, x):
    # Store the two flat hands at noon in one contiguous vertex range.
    # Pivot and right vector are in glTF coordinates, in metres after node scale.
    m = f.mesh
    for period, length, depth, width in ((720, .91, .78, .106), (60, 1.36, .82, .069)):
        outline = np.array([[0, -.33], [width, -.23], [.32 * width, .16],
                            [width, length * .73], [0, length],
                            [-width, length * .73], [-.32 * width, .16], [-width, -.23]])
        first = len(m.vertices)
        f.fill(Polygon((x, 38.45) + outline), "gold", depth)
        u, v, h = f.lift((x, 38.45), depth)
        yield dict(first=first, count=len(m.vertices) - first, period=period,
                   pivot=[u, h, -v], right=[f.right[0], -f.right[1]])


def arcade(mesh, x, y, radius, bottom, top, open_work):
    phase = math.pi / 8
    for i in range(8):
        normal = np.array([math.cos(i * math.pi / 4), math.sin(i * math.pi / 4)])
        right = normal[::-1] * [-1, 1]
        w = 2 * radius * math.sin(phase)
        f = plane_at(mesh, (x, y) + normal * radius * math.cos(phase), right, w, bottom, top)
        clear = arch(w / 2, bottom, w * .74, top - bottom - .105, "pointed")
        f.cuts.append(Polygon(clear))
        f.finish("copper")
        inset = -.115 if open_work else -.29
        f.strip(clear, clear, 0, inset, "seam")
        if open_work:
            for a, b in pairwise(clear[2:]):
                mesh.face(f.lift([a, b, (w / 2, top)], inset), "seam")
        else:
            f.fill(Polygon(clear), "shadow", inset)
            f.ledge(w / 2, bottom, w, .096, .075, "rim")
        rod(mesh, f.lift((0, bottom)), f.lift((0, top)), .056, "rim", 5)
    lathe(mesh, x, y, [(top, radius), (top + .13, radius + .12), (top + .21, radius + .12)],
          "rim", 8, phase)


def turret(mesh, x, y):
    phase = math.pi / 8
    # The stone bracket grows out of the corner in offset courses.
    previous = None
    for z, r, offset in [(32.88, .61, .44), (33.37, .7, .39), (33.48, .8, .35),
                         (34.09, .93, .26), (34.21, 1.08, .23), (34.8, 1.15, .16),
                         (34.94, 1.28, .12), (35.67, 1.42, .04), (35.83, 1.56, 0), (36.21, 1.56, 0)]:
        ring = np.array([(x - math.copysign(offset, x) + r * math.cos(a),
                          y - math.copysign(offset, y) + r * math.sin(a), z)
                         for a in phase + np.arange(8) * math.pi / 4])
        if previous is not None:
            for (p, q), (s, t) in zip(edges(previous), edges(ring)):
                mesh.face([p, q, t, s], "stone" if z - p[2] > .2 else "light")
        previous = ring
    lathe(mesh, x, y, [(36.21, 1.56), (36.4, 1.64), (36.52, 1.53)], "seam", 8, phase)
    ring = [(x + 1.53 * math.cos(a), y + 1.53 * math.sin(a)) for a in phase + np.arange(8) * math.pi / 4]
    for a, b in edges(ring):
        mesh.wall(a, b, 36.52, 38.02, "panels")
        rod(mesh, at(a, 36.48), at(a, 38.09), .051, "rim", 4)
    lathe(mesh, x, y, [(38.02, 1.53), (38.13, 1.62), (38.21, 1.59), (38.41, 1.35)],
          "copper", 8, phase)
    arcade(mesh, x, y, 1.35, 38.41, 40.12, False)
    lathe(mesh, x, y, [(40.33, 1.48), (40.68, 1.26), (45.86, .083)], "lead", 8, phase)
    for a in np.arange(8) * math.pi / 4 + phase:
        c, s = math.cos(a), math.sin(a)
        rod(mesh, (x + c * 1.26, y + s * 1.26, 40.68), (x + c * .083, y + s * .083, 45.86),
            .038, "seam", 4)
    finial(mesh, x, y, 45.81, 1.9, True)


def lantern(mesh):
    y = -.54
    phase = math.pi / 8
    lathe(mesh, 0, y, [(49.41, 1.18), (51.34, 1.18), (52.67, 1.52), (53.29, 1.52),
                       (53.46, 1.66), (53.66, 1.44)], "copper", 8, phase)
    arcade(mesh, 0, y, 1.44, 53.66, 55.96, True)
    lathe(mesh, 0, y, [(56.17, 1.56), (56.71, 1.21), (63.01, .111)], "seam", 8, phase)
    for a in np.arange(8) * math.pi / 4 + phase:
        c, s = math.cos(a), math.sin(a)
        rod(mesh, (c * 1.21, y + s * 1.21, 56.71), (c * .111, y + s * .111, 63.01), .05, "rim", 4)
        for t in np.arange(.08, .98, .139):
            r, z = 1.21 - t * 1.099, 56.71 + t * 6.3
            rod(mesh, (c * r, y + s * r, z), (c * (r + .16), y + s * (r + .16), z + .23),
                .065, "copper", 4)
    finial(mesh, 0, y, 62.94, 2.76)
    rod(mesh, (-.44, y, 65.12), (.44, y, 65.12), .052, "iron")


def dormer(f, x, distance):
    z = 45.85
    p = lambda u, h, d: f.lift((x + u, z + h), d - distance)
    gable = [p(-.52, 0, 0), p(.52, 0, 0), p(0, 1.76, 0)]
    f.mesh.face(gable, "seam")
    f.mesh.face([p(-.32, .14, .016), p(.32, .14, .016), p(0, 1.27, .016)], "shadow")
    for s in (-1, 1):
        a, b = p(.62 * s, -.05, .06), p(0, 1.86, .06)
        f.mesh.face([a, b, p(0, 1.86, -1.33), p(.62 * s, -.05, -1.33)][::s], "copper")
        rod(f.mesh, a, b, .067, "rim")
    finial(f.mesh, *p(0, 1.83, .06), .61)


def crown(mesh):
    ridge = [(-2.28, -.54, 53.26), (2.19, -.54, 53.26)]
    dials = []
    for i, (a, b) in enumerate(edges(FOOT)):
        w = np.linalg.norm(b - a)
        f = plane_at(mesh, (a + b) / 2, (b - a) / w, w, 36.25, 38.04)
        x = w / 2
        f.ledge(x, 36.22, w, .29, .32, "seam")
        f.ledge(x, 38, w, .19, .29, "rim")
        for j in range(10):
            u, v = w * j / 10, w * (j + 1) / 10
            mesh.face(f.lift([(u, 36.51), (v, 36.51), (v, 38), (u, 38)], .21), "panels")
        clock(f, x)
        dials.append((f, x))
        # One ridge, two hips. Project the slate courses into each roof pitch.
        hip = [ridge[0], ridge[1], ridge[1], ridge[0]]
        slope = [at(a, 36.68), at(b, 36.68), hip[(i + 1) % 4]]
        if i % 2 == 0:
            slope.append(hip[i])
        Plane(mesh, np.array(slope)).finish("jindrich-slate")
        rod(mesh, at(a, 36.68), hip[i], .097, "lead")
        if i % 2:
            dormer(f, x - .54 * f.right[1], 2.01)
        else:
            for offset in (-1.89, 1.89):
                dormer(f, x + offset, 2.41 + .31 * f.normal[1])
        turret(mesh, *a)
    rod(mesh, *ridge, .14, "copper", 8)
    for p in ridge:
        finial(mesh, *p, 2.17, True)
    lantern(mesh)
    return [hand for f, x in dials for hand in hands(f, x)]


def build(crs):
    mesh = Building(textures())
    shaft(mesh)
    clock_hands = crown(mesh)
    # Only replace the parts of the survey footprint that overhang the pavement.
    # Leave the mapped through passage north of the tower alone.
    pavement = [[[-7.87, -7.5], [7.6, -7.5], [7.6, 5.38], [-7.87, 5.38]]]
    plinth = rect(0, 0, WIDTH + .34, DEPTH + .34)
    door = rect(0, -5.8, 3.47, .94)
    mesh.save(
        ROOT / f"public/city-landmarks/{NAME}.glb",
        "Jindřišská věž",
        "Survey © IPR Praha, CC BY 4.0. Footprint © OpenStreetMap contributors. "
        "Exterior and procedural materials: Streets of Prague.",
        extent=68,
        extras={"clockHands": clock_hands, "walkingFloor": {
            "pavement": [pavement], "walls": [[plinth.tolist()], [door.tolist()]]}},
    )
    geo = Transformer.from_crs(crs, 4326, always_xy=True)
    along = 100 * np.array([math.cos(ANGLE), math.sin(ANGLE)])
    # Include the four overhanging turrets in the visual replacement mask.
    return dict(
        name=NAME,
        origin=np.round(geo.transform(*CENTRE), 9).tolist(),
        axis=np.round(geo.transform(*(CENTRE + along)), 9).tolist(),
        elevation=BASE,
        polygons=[[[[-7.84, -7.4], [7.6, -7.4], [8.2, 7.84], [5.8, 7.84],
                    [3.78, 5.8], [-3.61, 5.55], [-5.56, 6.99], [-7.84, 6.99]]]],
    )


if __name__ == "__main__":
    print(json.dumps(build(square_crs()), separators=(",", ":")))
