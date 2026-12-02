"""Sandstone, slate borders, leaded glass and individual portal panels for Vyšehrad."""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

from craft import Atlas
from materials import SCALE

ASHLAR = "vysehrad-ashlar"
LIME = "vysehrad-lime"
SLATE = "vysehrad-slate"


def textures():
    rng = np.random.default_rng(121789)
    images = {}
    SCALE.update({ASHLAR: (4.8, 3.2), LIME: (6.0, 6.0), SLATE: (3.2, 3.2)})

    def grain(rgb, variation):
        return Image.fromarray(np.uint8(np.clip(rgb + variation[..., None], 0, 255)))

    # Coursed blocks on the west front, warm render on the long sides.
    y, x = np.indices((192, 256))
    row = y // 24
    stagger = x + 24 * (row % 2)
    joints = ((y % 24 == 0) | (stagger % 48 == 0))
    variation = rng.normal(0, 3.3, x.shape)
    variation += 82 * gaussian_filter(rng.normal(size=x.shape), 9, mode="wrap")
    stones = rng.normal(0, 6, (8, 7))
    images[ASHLAR] = grain((129, 121, 106), variation + stones[row, stagger // 48] - 14 * joints)
    images[LIME] = grain((207, 194, 164), variation * 0.7)

    # The ridge and eaves of the high roof have borders of pale slates laid
    # into the darker field. Each pixel group is an individual staggered shingle.
    def slates(rows, border):
        y, x = np.indices((rows * 8, 192))
        row = y // 8
        across = x + 6 * (row % 2)
        col = (across // 12) % 16
        variation = rng.normal(0, 3, x.shape) + rng.normal(0, 7, (rows, 16))[row, col]
        variation += np.where(y % 8 == 7, -13, np.where(y % 8 == 0, 6, 0))
        variation -= 10 * (across % 12 == 0)
        if border:
            k = np.minimum(row, rows - 1 - row)
            diagonal = abs(2 * col + row % 2 - 7) % 8
            motif = ((k == 1) | (k == 2) | ((k >= 4) & (k <= 11) & (abs(diagonal - abs(k - 7) * 2) <= 1))
                     | ((k == 7) & (col % 4 == 0)) | ((k == 13) & (col % 4 == 2)))
            variation += 51 * motif
        return grain((79, 87, 94), variation)

    images[SLATE] = slates(20, False)
    images["roof-border"] = slates(58, True)
    y, x = np.indices((200, 80))
    glass = rng.normal(0, 2, x.shape) + 60 * gaussian_filter(rng.normal(size=x.shape), 7)
    glass += 5 * np.sin(y * 0.053) + 4 * np.cos(x * 0.16 + y * 0.05)
    images["glass"] = grain((72, 81, 80), glass)
    draw = ImageDraw.Draw(images["glass"])
    for slope in (-1, 1):
        for start in range(-200, 300, 14):
            draw.line((start, 0, start + slope * 120, 200), fill=(51, 53, 49))
    for height in range(0, 201, 40):
        draw.line((0, height, 80, height), fill=(43, 42, 40), width=2)

    # Small mosaic busts of the two patrons beside the large west window.
    icon = Image.new("RGB", (72, 72), (168, 141, 86))
    d = ImageDraw.Draw(icon)
    d.ellipse((4, 4, 67, 67), outline=(91, 87, 67), width=3)
    d.ellipse((20, 7, 52, 39), fill=(214, 189, 113), outline=(139, 113, 62), width=2)
    d.polygon([(9, 56), (19, 42), (32, 38), (44, 38), (55, 44), (63, 58), (47, 66), (24, 64)],
              fill=(110, 108, 94))
    d.ellipse((27, 16, 45, 37), fill=(166, 134, 97))
    d.polygon([(28, 29), (36, 34), (45, 28), (43, 38), (36, 44), (30, 39)], fill=(100, 92, 75))
    d.line([(20, 43), (33, 54), (45, 44)], fill=(197, 174, 108), width=3)
    images["medallion"] = icon

    with Image.open(Path(__file__).with_name("vysehrad-portals.webp")) as sheet:
        for i, key in enumerate(("judgment", "alpha", "omega", "heraldry", "diamonds")):
            x, y = 320 * (i % 3), 256 * (i // 3)
            images[key] = sheet.crop((x, y, x + 320, y + 256))
    colors = {"sandstone": (144, 132, 112), "carving": (171, 153, 125), "edge": (119, 112, 99),
              "crown": (85, 82, 74), "cap": (103, 99, 87), "shadow": (61, 58, 51),
              "lead": (90, 100, 103), "copper": (73, 92, 83), "iron": (48, 47, 42),
              "gold": (198, 161, 85), "plinth": (155, 146, 127)}
    return Atlas(1024, images, colors)
