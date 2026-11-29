"""Procedural surface samples for the castle's single-material landmark meshes."""

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

from craft import Atlas, COLORS as STONEWORK

SIZE = 192
# Physical width and height of each repeating sample in metres.
SCALE = {
    "garden-stone": (4.4, 3.1),
    "cloister-lime": (7.5, 6),
    "garden-plinth": (6.4, 5.0),
    "palace-slate": (3.25, 2.85),
    "weathered-ashlar": (1.14, 3.30),
    "spire-stone": (3.6, 2.6),
    "lozenge": (4.2, 4.2),
    "warm-lime": (10, 9),
    "sand-lime": (10, 9),
    "chapel-stucco": (10, 9),
    "imperial-lime": (10, 9),
    "apricot": (10, 9),
    "oxide": (6, 6),
    "buff-brick": (3.8, 1.9),
    "rusticated": (6.4, 3.2),
    "diamond-sgraffito": (3.75, 2.75),
    "ochre-sgraffito": (4.2, 2.85),
    "ashlar": (4.8, 3.0),
    "blocks": (5.0, 3.2),
    "slates": (3.2, 3.2),
    "pantiles": (3.2, 3.1),
    "verdigris": (3.6, 4.0),
    "plaster": (12, 10),
    "ivory": (12, 10),
    "vermilion": (4, 4),
}
COLORS = {
    "ashlar": (143, 132, 112),
    "blocks": (177, 161, 135),
    "slates": (68, 76, 80),
    "pantiles": (160, 77, 53),
    "verdigris": (95, 142, 128),
    "plaster": (222, 204, 174),
    "ivory": (228, 218, 192),
    "vermilion": (164, 72, 56),
}


def surfaces(cathedral=False, palace=None):
    rng = np.random.default_rng(1344)
    images = {}
    for key, color in COLORS.items():
        noise = rng.normal(0, 3.2, (SIZE, SIZE))
        noise += gaussian_filter(rng.normal(0, 1, noise.shape), 8, mode="wrap") * 135
        y, x = np.mgrid[:SIZE, :SIZE]
        if key in ("ashlar", "blocks", "slates", "pantiles"):
            h, w = (24, 42) if key in ("ashlar", "blocks") else (12, 12)
            for row in range(SIZE // h):
                stagger = (row % 2) * w // 2
                xx = (x + stagger) % w
                yy = y % h
                mask = y // h == row
                joints = (yy < 1) | (xx < 1)
                if key == "pantiles":
                    noise[mask] += (9 * np.cos(xx * math.tau / w))[mask]
                noise[mask & joints] -= 20
                noise[mask & (yy == 1)] += 7
                for col in range(SIZE // w + 2):
                    noise[mask & ((x + stagger) // w == col)] += rng.uniform(-9, 9)
        if key == "verdigris":
            noise[:, ::32] -= 19
            noise[:, 1::32] += 12
            noise[::96, :] -= 8
        images[key] = Image.fromarray(np.uint8(np.clip(color + noise[:, :, None], 0, 255)))

    # Exterior glass reflects cool daylight; lead, timber and the small pieces of
    # coloured glass are visible between the modelled stone mullions.
    for key in ("leaded", "sash", "shutter", "oak"):
        im = Image.new("RGB", (96, 144), (47, 53, 52))
        d = ImageDraw.Draw(im)
        if key == "leaded":
            palette = [(63, 73, 78), (56, 63, 69), (69, 68, 75), (55, 65, 73), (81, 73, 64)]
            for j in range(-1, 13):
                for i in range(-1, 9):
                    x, y = 14 * i + 7 * (j % 2), 12 * j
                    d.polygon(
                        [(x, y - 12), (x + 7, y), (x, y + 12), (x - 7, y)],
                        fill=palette[rng.integers(5)],
                        outline=(44, 47, 48),
                    )
        elif key == "sash":
            for j in range(3):
                for i in range(2):
                    c = int(rng.integers(0, 13))
                    d.rectangle(
                        (i * 47 + 3, j * 47 + 3, i * 47 + 45, j * 47 + 44), fill=(51 + c, 61 + c, 65 + c)
                    )
            for x in (0, 46, 93):
                d.rectangle((x, 0, x + 2, 144), fill=(151, 142, 122))
            for y in (0, 47, 94, 142):
                d.rectangle((0, y, 96, y + 1), fill=(146, 137, 115))
        elif key == "shutter":
            for y in range(0, 144, 9):
                d.rectangle((0, y, 96, y + 5), fill=(68, 60, 49))
                d.line((0, y + 5, 96, y + 5), fill=(100, 87, 69))
        else:
            d.rectangle((0, 0, 96, 144), fill=(82, 60, 46))
            for j in range(3):
                for i in range(2):
                    x, y = i * 48 + 4, j * 48 + 3
                    d.rectangle((x, y, x + 40, y + 41), outline=(44, 37, 30), width=3)
                    d.rectangle((x + 4, y + 4, x + 37, y + 38), outline=(107, 84, 60), width=2)
        images[key] = im

    dial = Image.new("RGB", (192, 192), (46, 55, 55))
    d = ImageDraw.Draw(dial)
    for r in (93, 87, 66):
        d.ellipse((96 - r, 96 - r, 96 + r, 96 + r), outline=(210, 171, 94), width=2)
    for i in range(60):
        a = i * math.tau / 60

        def point(r):
            return (96 + math.sin(a) * r, 96 - math.cos(a) * r)

        d.line(
            (point(83), point(71 if i % 5 == 0 else 80)), fill=(224, 190, 109), width=3 if i % 5 == 0 else 1
        )
    d.line((96, 96, 142, 63), fill=(231, 202, 125), width=5)
    d.line((96, 96, 68, 71), fill=(231, 202, 125), width=7)
    images["clock"] = dial
    if not cathedral:
        for key, col in {
            "bluewash": (113, 161, 182),
            "ochrewash": (209, 167, 109),
            "sagewash": (159, 177, 146),
            "pinkwash": (192, 135, 122),
        }.items():
            images[key] = Image.new("RGB", (16, 16), col)
        plaque = Image.new("RGB", (64, 40), (115, 51, 43))
        d = ImageDraw.Draw(plaque)
        d.rectangle((2, 2, 61, 37), outline=(226, 212, 180))
        d.text((32, 20), "22", fill=(242, 230, 205), anchor="mm", font_size=25)
        images["house-number"] = plaque
    if cathedral:
        for unused in ("pantiles", "vermilion", "clock", "ivory"):
            images.pop(unused)
        # Surface finishes in the south elevation: grey sandstone, pale roof
        # slates and blue-green copper. Keep sunlight in the game lighting.
        stone = np.asarray(images["ashlar"], dtype=float).mean(2) - 129
        blocks = np.asarray(images["blocks"], dtype=float).mean(2) - 158

        def grain(rgb, detail):
            return Image.fromarray(np.uint8(np.clip(np.array(rgb) + detail[:, :, None], 0, 255)))

        images["ashlar"] = grain((145, 143, 138), stone * 0.81)
        images["blocks"] = grain((178, 172, 169), blocks * 0.70)
        images["weathered-ashlar"] = Image.open(Path(__file__).with_name("tower-masonry.webp")).convert("RGB")
        images["spire-stone"] = grain((104, 105, 109), stone * 0.85).resize(
            (96, 96), Image.Resampling.LANCZOS
        )
        copper = np.asarray(images["verdigris"], dtype=float).mean(2) - 122
        images["verdigris"] = grain((128, 169, 168), copper * 0.76)
        slates = np.asarray(images["slates"], dtype=float).mean(2) - 72
        images["slates"] = grain((115, 123, 130), slates * 0.75)
        images["lozenge"] = Image.open(Path(__file__).with_name("patterned-slate.webp")).convert("RGB")
        for name in (
            "bell-rosettes",
            "grisaille",
            "parler-grille",
            "parler-dial",
            "bronze-door",
            "tympanum",
            "cusps",
            "judgement-0",
            "judgement-1",
            "judgement-2",
        ):
            images[name] = Image.open(Path(__file__).with_name(name + ".webp")).convert("RGB")
    else:
        for name in ("leaded", "sash", "shutter", "oak"):
            images[name] = images[name].resize((72, 108), Image.Resampling.LANCZOS)
        for name in ("ashlar", "slates", "verdigris", "clock"):
            images.pop(name)
    if palace == "obelisk":
        images["monolith"] = Image.new("RGB", (16, 16), (178, 173, 163))
    elif palace:
        palace_materials(images, palace)
    if cathedral:
        for key in (
            "parler-grille",
            "bell-rosettes",
            "parler-dial",
            "grisaille",
            "judgement-0",
            "judgement-1",
            "judgement-2",
        ):
            im = np.asarray(images[key], dtype=float)
            grey = im @ np.array([0.26, 0.55, 0.19])
            strength = 0.61 if key in ("parler-grille", "bell-rosettes") else 0.83
            # Fine gilding is seen against ironwork and aged stone.
            corrected = (grey[:, :, None] + strength * (im - grey[:, :, None])) * (
                0.80 if key == "parler-grille" else 0.93
            )
            images[key] = Image.fromarray(np.uint8(np.clip(corrected, 0, 255)))
        return Atlas(
            1024,
            images,
            {
                **STONEWORK,
                "sandstone": (141, 138, 133),
                "carving": (178, 175, 169),
                "copper": (125, 164, 163),
                "seam": (69, 91, 93),
                "gold": (205, 177, 108),
                "recess": (40, 43, 46),
                "cream": (191, 188, 181),
            },
        )
    return Atlas(1024, images)


def palace_materials(images, site):
    rng = np.random.default_rng(1560)
    y, x = np.mgrid[:SIZE, :SIZE]
    noise = (
        rng.normal(0, 2, (SIZE, SIZE)) + gaussian_filter(rng.normal(0, 1, (SIZE, SIZE)), 6, mode="wrap") * 102
    )

    def sample(key, colour, variation=noise):
        images[key] = Image.fromarray(np.uint8(np.clip(np.array(colour) + variation[:, :, None], 0, 255)))

    for key, col in (
        ("warm-lime", (225, 214, 187)),
        ("imperial-lime", (226, 211, 175)),
        ("chapel-stucco", (232, 225, 205)),
        ("sand-lime", (221, 196, 155)),
        ("apricot", (211, 174, 132)),
        ("oxide", (158, 86, 69)),
    ):
        sample(key, col)
    images["palace-glass"] = (
        Image.open(Path(__file__).with_name("palace-sash.webp")).convert("RGB").crop((19, 24, 93, 165))
    )
    images["panel-door"] = images["oak"]
    if site in (
        "archbishop",
        "royal-palace",
        "old-provostry",
        "rosenberg",
        "lobkowicz",
        "salm",
        "tuscan",
        "sternberg",
    ):
        yy = y % 32
        xx = (x + 48 * ((y // 32) % 2)) % 96
        sample(
            "rusticated", (201, 193, 173), noise - 32 * ((yy <= 1) | (xx < 1)) + 14 * ((yy == 2) | (xx == 1))
        )
    if site == "castle-steps":
        sample("cloister-lime", (216, 199, 166), noise * 1.2)
        images["niche-plaster"] = Image.new("RGB", (24, 24), (188, 176, 147))
        images["coping"] = Image.new("RGB", (24, 24), (159, 149, 130))
        # Irregular coursed rubble with narrow pale mortar beds.
        stone = Image.new("RGB", (SIZE, SIZE), (167, 157, 136))
        draw = ImageDraw.Draw(stone)
        for row in range(9):
            yy = round(row * SIZE / 9)
            base = round((row + 1) * SIZE / 9) - 1
            xx = -int(rng.integers(9, 33))
            while xx < SIZE:
                width = int(rng.integers(18, 48))
                tone = int(rng.integers(-15, 16))
                colour = (150 + tone, 142 + tone, 124 + tone)
                draw.polygon(
                    [
                        (xx + 1, yy + 3),
                        (xx + 7, yy + 1),
                        (xx + width - 4, yy + 2),
                        (xx + width - 1, yy + 6),
                        (xx + width - 3, base - 1),
                        (xx + 5, base),
                    ],
                    fill=colour,
                )
                xx += width
        v = np.asarray(stone).astype(float)
        images["garden-stone"] = Image.fromarray(np.uint8(np.clip(v + noise[:, :, None] * 1.45, 0, 255)))
    if site == "royal-palace":
        # Dark overlapping slates and the lighter, weathered render of the
        # garden basement have a different scale from the clay and rustication.
        yy = y % 12
        xx = (x + 7 * ((y // 12) % 2)) % 16
        sample("palace-slate", (68, 73, 81), noise * 0.8 - 17 * ((yy < 1) | (xx < 1)) + 7 * (yy == 1))
        sample(
            "garden-plinth",
            (202, 192, 165),
            noise * 0.75 + gaussian_filter(rng.normal(0, 1, (SIZE, SIZE)), 10, mode="wrap") * 165,
        )
        images["pale-panel"] = Image.new("RGB", (24, 24), (223, 214, 189))
        for key, rows in (("tall-sash", 4), ("attic-sash", 2)):
            im = Image.new("RGB", (88, 128), (204, 201, 182))
            draw = ImageDraw.Draw(im)
            for col in range(2):
                for row in range(rows):
                    x0, x1 = (4, 42) if col == 0 else (46, 83)
                    y0, y1 = 3 + row * 122 // rows, (row + 1) * 122 // rows + 1
                    val = int(rng.integers(-7, 8))
                    draw.rectangle((x0, y0, x1, y1), fill=(59 + val, 69 + val, 70 + val))
                    draw.polygon(
                        [
                            (x0 + 2, y0 + 2),
                            (x1 - 1, y0 + 2),
                            (x1 - 1, y0 + (y1 - y0) * 0.32),
                            (x0 + 2, y0 + (y1 - y0) * 0.58),
                        ],
                        fill=(67 + val, 80 + val, 83 + val),
                    )
                    draw.line((x0, y1, x1, y1), fill=(141, 144, 131))
            images[key] = im
    if site in ("new-provostry", "deanery"):
        row = y // 8
        joints = (y % 8 < 1) | ((x + 12 * (row % 2)) % 24 < 1)
        sample("buff-brick", (195, 172, 137), noise - 21 * joints + 4 * (y % 8 == 1))
    if site in ("schwarzenberg", "martinic", "ball-game-hall"):
        key = "diamond-sgraffito" if site == "schwarzenberg" else "ochre-sgraffito"
        col = (206, 200, 179) if site == "schwarzenberg" else (207, 194, 162)
        im = Image.fromarray(np.uint8(np.clip(np.array(col) + noise[:, :, None], 0, 255)))
        d = ImageDraw.Draw(im)
        for row in range(6):
            for i in range(-1, 5):
                l = i * 48 + (row % 2) * 24
                t = row * 32
                d.rectangle((l, t, l + 47, t + 31), outline=(91, 86, 74), width=1)
                d.polygon([(l + 2, t + 3), (l + 24, t + 15), (l + 45, t + 3)], fill=(224, 218, 195))
                d.polygon([(l + 46, t + 4), (l + 26, t + 16), (l + 46, t + 29)], fill=(118, 109, 89))
                d.polygon([(l + 2, t + 29), (l + 24, t + 17), (l + 45, t + 29)], fill=(90, 87, 76))
                for k in range(5, 44, 4):
                    d.line((l + k, t + 28, l + 24 + (k - 24) * 0.45, t + 22), fill=(151, 145, 124), width=1)
        images[key] = im
        frieze = Image.new("RGB", (192, 46), (209, 203, 183))
        d = ImageDraw.Draw(frieze)
        for off in range(-48, 210, 48):
            tt = np.linspace(0, math.tau, 36)
            d.line(
                [(off + int(theta * 48 / math.tau), 23 + int(11 * math.sin(theta))) for theta in tt],
                fill=(74, 73, 63),
                width=2,
            )
            for cx, cy in [(off + 12, 13), (off + 33, 31)]:
                d.arc((cx - 8, cy - 7, cx + 8, cy + 7), 10, 315, fill=(89, 85, 70), width=2)
        images["graffito-frieze"] = frieze
    if site == "archbishop":
        for key in ("archiepiscopal-arms", "rococo-shell"):
            images[key] = Image.open(Path(__file__).with_name(key + ".webp")).convert("RGB")
