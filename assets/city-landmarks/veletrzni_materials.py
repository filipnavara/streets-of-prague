"""Procedural stone, wired roof glass and steel-framed glazing for Veletržní palác."""

import numpy as np
from craft import Atlas
from materials import SCALE
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter


def textures():
    rng = np.random.default_rng(1928)
    images = {}
    colors = {
        "return": (139, 135, 127),
        "flashing": (154, 156, 153),
        "pale": (205, 201, 191),
        "steel": (73, 82, 86),
        "shadow": (54, 57, 57),
        "bronze": (140, 103, 70),
    }

    def grain(name, color, size, scale, joints=False):
        y, x = np.indices((size, size))
        noise = rng.normal(0, 1, (size, size))
        field = noise * 3.2 + gaussian_filter(noise, 7, mode="wrap") * 48
        if joints:
            field -= 7 * ((x % (size // 4) == 0) | (y % (size // 3) == 0))
        images[name] = Image.fromarray(np.uint8(np.clip(color + field[:, :, None], 0, 255)))
        SCALE[name] = scale

    grain("gallery-stone", [202, 198, 189], 192, (7.2, 4.5), True)
    grain("gallery-plinth", [141, 135, 127], 96, (8.4, 4.2), True)
    grain("gallery-gravel", [147, 145, 137], 96, (8, 8))

    # Each tile is one glazing unit. Adjacent units at a different angle to the sky
    # pick up different amounts of the warm buildings opposite and pale blue sky.
    for i in range(8):
        y, x = np.indices((80, 80)) / 79
        skyline = 0.52 + 0.13 * np.sin(i * 1.6 + x * 1.9) + 0.1 * (x > 0.6)
        facade = 1 / (1 + np.exp(-18 * (y - skyline)))
        sky = np.array([146, 166, 181]) + 13 * np.cos(i * 1.3) - 13 * y[:, :, None]
        reflected = np.array([92, 96, 94]) + 14 * np.sin(i * 1.8) + 10 * np.cos(x * 3 + i)[:, :, None]
        light = (1 - facade[:, :, None]) * sky + facade[:, :, None] * reflected
        for key, tint, cross in [("ribbon", 1, False), ("cross", 0.88, True), ("lobby", 0.70, True)]:
            pane = Image.fromarray(np.uint8(light * tint))
            d = ImageDraw.Draw(pane)
            d.rectangle((0, 0, 79, 79), outline=(68, 75, 78), width=2)
            d.line((2, 2, 77, 2), fill=(157, 162, 162))
            d.line((2, 39, 78, 39), fill=(72, 81, 87), width=2)
            d.line((2, 41, 78, 41), fill=(170, 172, 168))
            if cross:
                d.line((40, 0, 40, 79), fill=(68, 75, 78), width=2)
                d.line((42, 0, 42, 79), fill=(153, 159, 158))
            images[f"{key}{i}"] = pane

    roofglass = Image.new("RGB", (88, 64), (139, 155, 159))
    d = ImageDraw.Draw(roofglass)
    for x in range(0, 88, 11):
        d.rectangle(
            (x, 0, x + 10, 63), fill=(136 + x // 11 % 3 * 5, 151 + x // 11 % 3 * 4, 158 + x // 11 % 3 * 4)
        )
        d.line((x, 0, x, 63), fill=(84, 98, 102))
        d.line((x + 1, 0, x + 1, 63), fill=(187, 190, 185))
    d.line((0, 31, 87, 31), fill=(99, 108, 108))
    images["wired-glass"] = roofglass
    SCALE["wired-glass"] = (6.4, 3.2)

    # The gallery mark is split over two lines on the dark transom over the doors.
    sign = Image.new("RGB", (256, 96), (46, 49, 51))
    d = ImageDraw.Draw(sign)
    ink = (226, 225, 217)
    d.line([(12, 46), (12, 11), (46, 44), (46, 9)], fill=ink, width=6)
    d.arc((51, 7, 91, 47), 12, 333, fill=ink, width=6)
    d.line([(91, 46), (91, 29), (73, 29)], fill=ink, width=6)
    d.line([(12, 87), (12, 54), (32, 54)], fill=ink, width=6)
    d.arc((15, 51, 44, 75), 270, 90, fill=ink, width=6)
    d.line((13, 74, 30, 74), fill=ink, width=5)
    images["entry-mark"] = sign
    return Atlas(1024, images, colors)
