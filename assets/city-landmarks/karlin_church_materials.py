"""Sandstone, slate, bronze door panels and glazing for the Karlín basilica."""

from pathlib import Path

import numpy as np
from craft import Atlas
from ludmila_materials import clock, courses
from materials import SCALE
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter


def ashlar(rng):
    # Alternating block lengths and occasional light replacement stones are visible
    # across the dark sandstone front. A tile covers 10.8 x 8.1 metres of wall.
    size = 384
    x = np.arange(size)
    layer = np.zeros((size, size, 3))
    for j in range(24):
        widths = rng.uniform(0.72, 1.35, 14)
        ends = np.cumsum(widths) * size / widths.sum()
        u = (x + int(rng.integers(size))) % size
        col = np.searchsorted(ends, u)
        shade = rng.normal(0, 10, 14) + (rng.random(14) < 0.08) * 31
        color = np.array([132, 124, 109]) + shade[:, None] * [1.06, 1, 0.83]
        band = layer[16 * j : 16 * (j + 1)]
        band[:] = color[col]
        band[:, (u - np.r_[0, ends[:-1]][col]) < 1.3] -= 18
        band[0] -= 19
        band[1] += 5
    grain = rng.normal(0, 6, (size, size))
    grain += 49 * gaussian_filter(rng.normal(size=grain.shape), 2.4, mode="wrap")
    return Image.fromarray(np.uint8(np.clip(layer + grain[:, :, None], 0, 255)))


def bronze_door():
    im = Image.new("RGB", (192, 256), (49, 66, 59))
    d = ImageDraw.Draw(im)
    for leaf in range(2):
        x = leaf * 96
        for pad, col in [(3, "#817e65"), (6, "#2c3831"), (9, "#798577")]:
            d.rectangle((x + pad, pad, x + 96 - pad, 256 - pad), outline=col, width=2)
        for i in range(4):
            y = 34 + i * 62
            for r, col in [(28, "#938871"), (26, "#33453e"), (23, "#6f7a69")]:
                d.polygon(
                    [
                        (x + 48, y - r),
                        (x + 48 + r, y),
                        (x + 48, y + r),
                        (x + 48 - r, y),
                    ],
                    outline=col,
                    width=2,
                )
            d.ellipse((x + 44, y - 12, x + 52, y - 4), fill="#a19879")
            d.polygon(
                [(x + 46, y - 4), (x + 51, y - 4), (x + 59, y + 13), (x + 38, y + 13)],
                fill="#798575",
            )
        handle = x + (77 if leaf == 0 else 19)
        d.ellipse((handle - 3, 136, handle + 3, 144), outline="#c1a477", width=2)
        for y in range(13, 249, 12):
            for u in (13, 83):
                d.arc((x + u - 4, y - 5, x + u + 4, y + 5), 30, 308, fill="#7b8072", width=1)
        for i in range(4):
            y = 34 + i * 62
            d.ellipse((x + 33, y - 16, x + 63, y + 16), outline="#8b8b76", width=2)
            for u in (19, 77):
                d.ellipse((x + u - 4, y - 4, x + u + 4, y + 4), fill="#55685c", outline="#88917e")
    patina = gaussian_filter(np.random.default_rng(42).normal(size=(256, 192)), 2) * 33
    return Image.fromarray(np.uint8(np.clip(np.asarray(im) + patina[:, :, None], 0, 255)))


def braid():
    """Two interlaced cords cut into a narrow sandstone archivolt."""
    tile = Image.new("RGB", (144, 36), "#9c8d75")
    d = ImageDraw.Draw(tile)
    for x0 in range(-36, 144, 36):
        for sign in (-1, 1):
            points = [(x, 18 + sign * 9 * np.sin((x - x0) * np.pi / 36)) for x in range(x0, x0 + 37)]
            d.line(points, fill="#645b4e", width=7)
            d.line([(x, z - 1) for x, z in points], fill="#cbbba0", width=4)
    return tile


def textures():
    rng = np.random.default_rng(1863)
    glass = Image.new("RGB", (112, 192), "#526164")
    d = ImageDraw.Draw(glass)
    for row in range(-1, 17):
        for col in range(-1, 10):
            x, y = col * 16 + row % 2 * 8, row * 12
            light = int(rng.integers(-13, 14))
            d.polygon(
                [(x, y - 12), (x + 8, y), (x, y + 12), (x - 8, y)],
                fill=(77 + light, 85 + light, 85 + light),
                outline="#353f42",
            )
    # Frieze of small corbel arches under the nave and apse cornices.
    frieze = Image.new("RGB", (128, 48), "#8f8674")
    d = ImageDraw.Draw(frieze)
    for x in range(0, 128, 32):
        d.pieslice((x + 2, 11, x + 30, 39), 180, 360, fill="#554f44")
        d.rectangle((x + 2, 25, x + 30, 47), fill="#554f44")
        d.arc((x, 8, x + 32, 40), 180, 360, fill="#c4b8a0", width=3)
    SCALE.update(
        {
            "karlin-ashlar": (10.8, 8.1),
            "karlin-slates": (5.6, 4.8),
            "karlin-frieze": (2.1, 0.69),
        }
    )
    reliefs = Image.open(Path(__file__).with_name("karlin-reliefs.webp"))
    panels = {
        name: reliefs.crop((0, i * 192, 384, (i + 1) * 192))
        for i, name in enumerate(("patrons", "eden", "annunciation"))
    }
    return Atlas(
        1024,
        {
            **panels,
            "interlace": braid(),
            "karlin-ashlar": ashlar(rng),
            "karlin-slates": courses(rng, np.array([87, 94, 98]), 23, 18, -22, 6),
            "karlin-frieze": frieze,
            "leaded": glass,
            "door": bronze_door(),
            "dial": clock(),
        },
        {
            "sandstone": (150, 138, 116),
            "carving": (186, 168, 139),
            "pale": (209, 195, 164),
            "shadow": (74, 67, 55),
            "recess": (117, 106, 88),
            "plaster": (224, 214, 188),
            "plinth": (130, 123, 108),
            "trim": (145, 137, 122),
            "lead": (83, 87, 86),
            "bronze": (72, 78, 64),
            "louvre": (57, 55, 47),
            "gold": (216, 179, 90),
            "granite": (161, 155, 141),
            "iron": (75, 79, 74),
        },
    )
