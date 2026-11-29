"""Procedural surface samples for the castle's single-material landmark meshes."""

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

from craft import Atlas

SIZE = 192
# Physical width and height of each repeating sample in metres.
SCALE = {
    "lozenge": (4.2, 4.2),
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


def surfaces(cathedral=False):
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
        # Slate fields with pale and green diagonal bands on the high roofs.
        y, x = np.mgrid[:SIZE, :SIZE]
        lines = np.minimum((x + y) % 96, (x - y) % 96)
        v = np.asarray(images["slates"]).astype(float)
        v[lines < 10] = v[lines < 10] * 0.78 + [33, 44, 37]
        v[(lines >= 10) & (lines < 14)] = v[(lines >= 10) & (lines < 14)] * 0.75 + [58, 62, 55]
        images["lozenge"] = Image.fromarray(np.uint8(np.clip(v, 0, 255)))
        for name in ("bronze-door", "tympanum", "cusps", "judgement-0", "judgement-1", "judgement-2"):
            images[name] = Image.open(Path(__file__).with_name(name + ".webp")).convert("RGB")
    else:
        for name in ("leaded", "sash", "shutter", "oak"):
            images[name] = images[name].resize((72, 108), Image.Resampling.LANCZOS)
        for name in ("ashlar", "slates", "verdigris", "clock"):
            images.pop(name)
    return Atlas(1024, images)
