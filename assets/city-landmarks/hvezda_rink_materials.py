"""Surface materials and painted signs for the Vokovice ice rink."""

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from craft import Atlas
from materials import SCALE


def badge():
    """Paint the round wall sign, including its curved lettering and hockey stick."""
    yellow, red, blue = (243, 208, 122), (172, 58, 48), (73, 139, 176)
    im = Image.new("RGB", (192, 192), yellow)
    d = ImageDraw.Draw(im)
    d.ellipse((4, 4, 188, 188), outline=red, width=3)
    d.ellipse((41, 41, 151, 151), fill=blue, outline=red, width=4)
    d.ellipse((47, 47, 145, 145), outline=red, width=1)
    shield = [
        (65, 81),
        (83, 75),
        (96, 64),
        (109, 75),
        (127, 81),
        (122, 108),
        (110, 117),
        (96, 126),
        (82, 117),
        (70, 111),
    ]
    d.polygon(shield, fill=yellow, outline=red, width=3)
    font = ImageFont.load_default(size=20)
    d.text((82, 91), "H", anchor="mm", fill=red, font=font)
    d.text((108, 104), "C", anchor="mm", fill=red, font=font)
    d.line([(112, 78), (94, 106), (83, 110)], fill=red, width=4)
    for word, angles, lower in [
        ("HVĚZDA", np.linspace(-58, 58, 6), False),
        ("PRAHA", np.linspace(-46, 46, 5), True),
    ]:
        for ch, deg in zip(word, angles):
            tile = Image.new("RGBA", (40, 40))
            ImageDraw.Draw(tile).text(
                (20, 20), ch, font=ImageFont.load_default(size=24), anchor="mm", fill=red, stroke_width=1
            )
            t = math.radians(deg)
            x, y = 96 + 74 * math.sin(t), 96 + (1 if lower else -1) * 74 * math.cos(t)
            tile = tile.rotate(deg if lower else -deg, Image.Resampling.BICUBIC)
            im.paste(tile, (round(x - 20), round(y - 20)), tile)
    for x in (22, 170):
        d.ellipse((x - 3, 93, x + 3, 99), fill=red)
    return im


def textures():
    rng = np.random.default_rng(52537)
    images = {"badge": badge()}
    colors = {
        "plaster": (227, 229, 228),
        "frame": (202, 205, 197),
        "sandstone": (135, 139, 136),
        "iron": (63, 66, 64),
        "zinc": (144, 154, 150),
        "slat": (91, 73, 62),
        "concrete": (164, 162, 151),
        "granite": (152, 149, 139),
        "bronze": (66, 62, 55),
        "green-door": (80, 107, 71),
        "earth": (91, 84, 64),
    }
    yy, xx = np.mgrid[:96, :128]
    noise = rng.normal(0, 1.8, xx.shape)
    seam = np.take([1, 3, -1, 0], xx // 32) + 2.5 * np.sin(2 * np.pi * xx / 32) + noise
    seam[:, ::32] -= 18
    seam[:, 1::32] += 12
    images["roof-sheets"] = Image.fromarray(np.uint8([157, 165, 158] + seam[:, :, None]))
    images["roof-repair"] = Image.fromarray(np.uint8([149, 156, 151] + seam[:, :, None]))
    leaves = rng.normal(0, 9.0, xx.shape) + 6 * np.cos(xx / 6 + np.sin(yy / 9)) + 4 * np.sin(yy / 3)
    images["pine"] = Image.fromarray(np.uint8([86, 108, 66] + leaves[:, :, None]))
    ceiling = Image.new("RGB", (96, 96), (207, 208, 203))
    d = ImageDraw.Draw(ceiling)
    for i in range(0, 96, 24):
        d.line((i, 0, i, 95), fill=(147, 152, 149))
        d.line((0, i, 95, i), fill=(147, 152, 149))
    images["ceiling"] = ceiling
    for key, base, size in [
        ("green-ribs", (124, 149, 128), (2.1, 3)),
        ("wood-ribs", (155, 132, 115), (2.1, 3)),
        ("felt", (120, 123, 119), (5, 6)),
    ]:
        grain = noise.copy()
        interval = 32 if key == "felt" else 8
        grain[:, ::interval] -= 22
        grain[:, 1::interval] += 7
        images[key] = Image.fromarray(np.uint8(base + grain[:, :, None]))
        SCALE[key] = size
    # Small pieces of multicoloured stone on the restaurant and plant-room plinth.
    stone = Image.new("RGB", (128, 96), (163, 159, 146))
    d = ImageDraw.Draw(stone)
    for y in range(-10, 96, 9):
        x = int(rng.integers(-14, 0))
        while x < 128:
            w = int(rng.integers(6, 16))
            c = rng.choice([(146, 140, 124), (135, 147, 142), (170, 160, 137), (153, 144, 131)])
            d.polygon([(x + 1, y + 1), (x + w - 1, y), (x + w - 2, y + 8), (x, y + 9)], fill=tuple(c))
            x += w
    images["stone-chip"] = stone
    SCALE["stone-chip"] = (2.0, 1.5)
    glow = 34 * (1 - yy / 96) + 11 * np.cos(xx / 21 + yy / 28)
    glow += np.where(yy > 29 + 7 * np.sin(xx / 9) + 4 * np.cos(xx / 3), -13, 9)
    images["glass"] = Image.fromarray(np.uint8([90, 106, 112] + glow[:, :, None]))
    for key, base, ink, label in [
        ("skating", (230, 229, 212), (41, 84, 108), "BRUSLENÍ"),
        ("door-arrow", (47, 116, 94), (234, 237, 221), "↔"),
    ]:
        im = Image.new("RGB", (52, 64), base)
        d = ImageDraw.Draw(im)
        if key == "skating":
            d.rectangle((0, 0, 51, 17), fill=ink)
            d.text((26, 8), label, anchor="mm", font=ImageFont.load_default(size=9), fill=base)
            for y in range(26, 52, 5):
                d.line((6, y, 42 - y % 9, y), fill=ink)
        else:
            d.line((8, 32, 44, 32), fill=ink, width=4)
            d.line([(19, 21), (8, 32), (19, 43)], fill=ink, width=4)
            d.line([(33, 21), (44, 32), (33, 43)], fill=ink, width=4)
        images[key] = im
    panel = Image.new("RGB", (56, 88), (58, 68, 84))
    d = ImageDraw.Draw(panel)
    d.rectangle((0, 0, 55, 87), outline=(169, 169, 164), width=2)
    for x in range(2, 55, 9):
        d.line((x, 2, x, 85), fill=(99, 107, 115))
    for y in range(3, 87, 7):
        d.line((2, y, 53, y), fill=(89, 96, 106))
    images["pv"] = panel
    for key, label, base, ink in [
        ("kanada", "KANADA", (212, 208, 187), (60, 54, 46)),
        ("address", "NA ROZDÍLU", (154, 45, 37), (246, 232, 208)),
    ]:
        im = Image.new("RGB", (128, 30), base)
        d = ImageDraw.Draw(im)
        d.rectangle((2, 2, 125, 27), outline=ink)
        d.text((64, 15), label, font=ImageFont.load_default(size=17), anchor="mm", fill=ink)
        images[key] = im
    return Atlas(512, images, colors)
