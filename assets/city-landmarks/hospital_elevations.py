"""Street-facing survey planes. All heights are relative to the exit pavement."""

import numpy as np
from andel_karlovo import ribbon
from craft import rod
from masonry import arch
from PIL import Image, ImageDraw
from shapely.geometry import Polygon

COLOURS = {
    "pink-stone": (166, 143, 128),
    "bronze-metal": (105, 79, 56),
    "butter-render": (227, 206, 149),
    "ivory-render": (239, 231, 207),
    "pearl-stone": (202, 199, 192),
    "joint-stone": (148, 145, 139),
    "blue-metal": (72, 126, 167),
    "pewter-metal": (193, 198, 199),
    "umber-metal": (62, 60, 55),
    "oxblood-tile": (127, 75, 66),
    "buff-render": (218, 201, 169),
    "ochre-render": (206, 162, 100),
    "gate-render": (185, 165, 155),
    "straw-brick": (198, 144, 82),
    "white-metal": (232, 230, 218),
}


def textures(name, images, font):
    def label(key, lines, bg, ink, w, h):
        im = Image.new("RGB", (w, h), bg)
        d = ImageDraw.Draw(im)
        for i, line in enumerate(lines):
            size = int(min(0.87 * h / len(lines), font.size * (w - 10) / font.getlength(line)))
            d.text(
                (w / 2, (i + 0.5) * h / len(lines)),
                line,
                font=font.font_variant(size=size),
                anchor="mm",
                fill=ink,
            )
        images[key] = im

    if name == "vfn":
        label("entrance-sign", ["VŠEOBECNÁ", "FAKULTNÍ", "NEMOCNICE"], "#d2cdc3", "#634533", 244, 156)
        label(
            "tablet",
            ["FUNDAVIT JOSEPHUS II. LEOPOLDUS II.", "AUXIT ET AMPLIFICAVIT FRANCISCUS I."],
            "#373432",
            "#dfcc98",
            460,
            64,
        )
        label("address", ["2"], "#244564", "white", 56, 42)
    if name == "na-frantisku":
        label("entrance-sign", ["NEMOCNICE NA FRANTIŠKU"], "#796355", "#f6e8cd", 496, 58)
        im = Image.new("RGB", (80, 144), "#454644")
        d = ImageDraw.Draw(im)
        for x in range(3, 80, 10):
            d.line((x, 0, x, 144), fill="#ded8c4", width=2)
        for y in range(2, 144, 11):
            d.line((0, y, 80, y), fill="#dbd6c6", width=2)
        images["grille-glass"] = im
    if name == "na-homolce":
        label("entrance-sign", ["NEMOCNICE", "NA HOMOLCE"], "#363937", "#e0ce9f", 320, 98)
        im = Image.new("RGB", (96, 96), "#363937")
        d = ImageDraw.Draw(im)
        for x in [9, 20, 61, 72]:
            d.rectangle((x, 9, x + 9, 86), outline="#d7c6a0", width=3)
        d.rectangle((29, 41, 61, 54), outline="#d7c6a0", width=3)
        images["monogram"] = im
    if name == "vinohrady-hospital":
        label(
            "dedication",
            ["FAKULTNÍ NEMOCNICE", "KRÁLOVSKÉ VINOHRADY", "✚", "FAKULTNÍ", "NEMOCNICE"],
            "#4c3830",
            "#e6d5aa",
            206,
            226,
        )
        label("address", ["50"], "#203d68", "white", 70, 46)
    if name == "thomayerova":
        label(
            "entrance-sign",
            ["FAKULTNÍ THOMAYEROVA       NEMOCNICE PRAHA - KRČ"],
            "#f1eede",
            "#304779",
            740,
            46,
        )
        label("chemist", ["LÉKÁRNA  +"], "#f5f2e7", "#247151", 224, 52)
        label("desk", ["INFORMAČNÍ SLUŽBA"], "#b9a499", "#165373", 296, 44)
        im = Image.new("RGB", (96, 64), "#f8f6e8")
        d = ImageDraw.Draw(im)
        d.rectangle((20, 13, 70, 51), fill="#3e5282")
        d.text((44, 31), "H", font=font, anchor="mm", fill="white")
        images["hospital-flag"] = im
    if name == "motol":
        label("entrance-sign", ["FAKULTNÍ NEMOCNICE V MOTOLE"], "#366997", "white", 600, 55)
    if name == "uvn":
        label("entrance-sign", ["CHIRURGICKÝ PAVILON"], "#eeebdd", "#38444a", 436, 52)
        for key in ["CH2", "CH1"]:
            label(key, [key], "#ca652e", "white", 96, 62)
        label("urgent", ["EMERGENCY  →"], "#a53132", "white", 228, 48)
        im = Image.new("RGB", (92, 92), "#f0ebdd")
        d = ImageDraw.Draw(im)
        d.ellipse((4, 4, 88, 88), fill="#318761")
        d.text((46, 45), "3", font=font.font_variant(size=62), anchor="mm", fill="white")
        images["number"] = im
    # Narrow frames, curtains and paired lights specific to each hospital.
    modern = name in ("motol", "na-homolce", "uvn")
    for i in range(4):
        im = Image.new("RGB", (112, 136))
        d = ImageDraw.Draw(im)
        for y in range(136):
            c = int(16 * (1 - y / 135) + 6 * i)
            d.line((0, y, 111, y), fill=(43 + c, 52 + c, 58 + c))
        if i and not modern:
            for x in range(4, 18 + i * 6):
                d.line((x, 6, x, 132), fill=("#bdb9ac", "#cbc7b9", "#d9d4c6")[x % 3])
        frame = "#393c42" if name == "motol" else "#eee9da"
        d.rectangle((0, 0, 111, 135), outline=frame, width=4)
        if not modern:
            d.rectangle((53, 0, 58, 136), fill=frame)
            d.rectangle((0, 34, 112, 39), fill=frame)
            if name == "vfn":
                d.rectangle((0, 84, 112, 89), fill=frame)
        if name == "uvn":
            d.rectangle((53, 0, 58, 136), fill=frame)
            d.rectangle((0, 28, 112, 32), fill=frame)
        images[f"pane{i}"] = im
    im = Image.new("RGB", (96, 200), "#344348")
    d = ImageDraw.Draw(im)
    for y in range(200):
        c = int(36 * (1 - y / 200))
        d.line((0, y, 96, y), fill=(35 + c, 47 + c, 50 + c))
    d.rectangle((0, 0, 95, 199), outline="#3b3631" if name == "vfn" else "#535754", width=4)
    d.rectangle((4, 180, 91, 195), fill="#969896")
    if modern:
        for x in range(9, 94, 17):
            d.ellipse((x - 3, 105, x + 3, 111), fill="#f7f4df")
    images["entry-glass"] = im


def course(f, z, h, d, key):
    a, _, b, _ = f.shape.bounds
    if f.shape.covers(Polygon(arch((a + b) / 2, z, b - a - 0.06, h, "square"))):
        f.ledge((a + b) / 2, z, b - a, h, d, key)


def historic(f, x, vfn):
    a, low, b, high = f.shape.bounds
    stone = "pearl-stone" if vfn else "pink-stone"
    line = 5.28 if vfn else 4.02
    f.bands.append((low, 0.59, "granite"))
    # Cut the joints into the same bands as the reveals, including over the gate.
    for z in np.arange(0.59, line, 0.53 if vfn else 0.61):
        f.bands.append((z, z + 0.034, "joint-stone" if vfn else "bronze-metal"))
    f.bands.append((0.59, line, stone))
    for z, h, d, key in [
        (line - 0.18, 0.14, 0.18, stone),
        (line - 0.04, 0.09, 0.26, "carving"),
        (high - 0.48, 0.21, 0.23, stone),
        (high - 0.27, 0.17, 0.4, "cream"),
    ]:
        course(f, z, h, d, key)
    if vfn:
        for j in range(-31, 26):
            cx = x + j * 3.46
            if not a + 0.8 < cx < b - 0.8:
                continue
            for i, z in enumerate([1.54, 6.12, 10.36, 14.48]):
                if not i and -2.95 < cx - x < 6.85:
                    continue
                if f.opening(
                    cx, z, 1.24, 2.1 if i else 1.94, frame=0.045, trim=stone, infill=f"pane{(i + j) % 4}"
                ):
                    f.ledge(cx, z - 0.09, 1.34, 0.09, 0.16, "lead")
        for dx in [-18.9, 8.52, 44.1]:
            rod(f.mesh, *f.lift([[x + dx, 0.18], [x + dx, high]], 0.14), 0.075, "lead")
        f.finish("pearl-stone")
    else:
        for j in range(-7, 8):
            cx = x + j * 3.22
            if abs(j) >= 2:
                for offset in (-0.68, 0.68):
                    f.opening(cx + offset, 0.94, 0.88, 1.63, frame=0.05, trim=stone, infill="grille-glass")
            for i, z in enumerate([4.94, 8.84, 12.76]):
                w = 1.12 if j % 2 == 0 else 1.97
                if f.opening(cx, z, w, 2.23, frame=0.07, trim="bronze-metal", infill=f"pane{(i + j) % 4}"):
                    f.ledge(cx, z - 0.078, w + 0.12, 0.085, 0.14, "bronze-metal")
        f.finish("butter-render")


def bulovka(f, entry):
    a, low, b, high = f.shape.bounds
    width = b - a
    f.bands.append((low, 0.58, "granite"))
    for j in range(6):
        z = 0.86 + j * 3.51
        if z + 2.01 > high:
            break
        count = round(width / 3.35)
        for i in range(count):
            cx = a + width * (i + 0.5) / count
            if entry and not j and abs(cx - (a + b) / 2) < 3:
                continue
            w = width / count * 0.80
            for side in (-1, 1):
                f.opening(
                    cx + side * w * 0.25,
                    z,
                    w * 0.5 - 0.045,
                    2.01,
                    frame=0.046,
                    depth=0.17,
                    trim="ivory-render",
                    infill=f"pane{(i + j) % 4}",
                )
            f.ledge(cx, z - 0.074, w + 0.09, 0.08, 0.14, "lead")
        if j in (0, 1, 3, 4, 5):
            course(f, z + 2.30, 0.16, 0.29, "ochre-render")
            course(f, z + 2.46, 0.06, 0.33, "lead")
    f.finish("render")


def modern_wall(f, x, name, index):
    a, low, b, high = f.shape.bounds
    if name == "motol":
        if index == 155:
            ribbon(f, a + 1, b - 1, -4.39, -1.23, "pane", 1.33)
            f.bands.append((-1.23, 0, "blue-metal"))
            f.finish("pewter-metal")
            return
        for z in [1.01, 4.89, 8.47, 12.05, 15.63]:
            r = 8 if z < 4 else 1.32
            for l, u in [(a + 0.42, x - r), (x + r, b - 0.42)]:
                ribbon(f, l, u, z, z + 1.93, "pane", 1.24)
            if z > 4:
                f.opening(x, z, 1.72, 3.44, frame=0.072, trim="blue-metal", infill="pane1")
            course(f, z - 0.11, 0.11, 0.14, "blue-metal")
        for side in (-1, 1):
            f.ledge(x + side * 1.14, 4.12, 0.48, high - 4.12, 0.11, "blue-metal")
        f.bands.extend([(low, 0.82, "blue-metal"), (17.56, high, "blue-metal")])
        f.finish("pewter-metal")
    elif name == "uvn":
        for z in [1, 4.68, 8.08]:
            for i in range(round((b - a) / 3.46)):
                cx = a + 1.87 + i * 3.46
                if z == 1 and abs(cx - x) < 6:
                    continue
                if f.opening(cx, z, 2.19, 1.75, frame=0.075, trim="white-metal", infill=f"pane{i % 4}"):
                    f.ledge(cx, z - 0.09, 2.32, 0.09, 0.18, "carving")
            course(f, z + 1.95, 0.11, 0.13, "ivory-render")
        f.bands.append((low, 0.64, "granite"))
        f.finish("buff-render")
    elif index == 194:
        for z in [5, 8.65]:
            ribbon(f, a + 0.9, b - 0.9, z, z + 1.79, "pane", 1.73)
        f.finish("oxblood-tile")
    else:
        if index != 183:
            ribbon(f, a + 0.05, b - 0.05, 0.06, 2.76, "pane", 1.21)
        for cx in np.arange(a + 0.05, b, 0.16):
            f.ledge(cx, 2.81, 0.044, 1.04, 0.057, "umber-metal")
        course(f, 3.83, 0.07, 0.095, "lead")
        f.bands.extend([(low, 0.04, "granite"), (2.78, high, "umber-metal")])
        f.finish("white-metal")


def elevation(f, x, name, index, ident, entry):
    if entry and name in ("vfn", "na-frantisku"):
        historic(f, x, name == "vfn")
    elif name == "bulovka" and index in (276, 287, 300, 310, 330, 334, 337):
        bulovka(f, entry)
    elif (
        (name == "motol" and index in (66, 155))
        or (name == "na-homolce" and index in (182, 183, 184, 194))
        or (name == "uvn" and index in (110, 122))
    ):
        modern_wall(f, x, name, index)
    elif name == "thomayerova" and (ident, index) in ((178021, 12), (178367, 11)):
        a, _, b, _ = f.shape.bounds
        cx = (a + b) / 2
        if ident == 178021:
            f.opening(cx, 0.13, 1.56, 2.74, trim="bronze-metal", infill="entry-glass")
            f.mesh.face(f.lift(arch(cx, 3.06, 3.35, 0.49, "square"), 0.035), "desk")
        else:
            f.opening(cx, 1.22, 2.16, 1.6, trim="cream", infill="pane1")
            for u in np.linspace(-0.97, 0.97, 10):
                rod(f.mesh, *f.lift([[cx + u, 1.25], [cx + u, 2.78]], 0.07), 0.022, "white-metal")
            f.mesh.face(f.lift(arch(cx, 4.48, 2.75, 0.65, "square"), 0.035), "chemist")
        course(f, 6.62, 1.6, 0.18, "accent")
        course(f, 8.22, 0.16, 0.24, "carving")
        f.finish("gate-render")
    else:
        return False
    return True
