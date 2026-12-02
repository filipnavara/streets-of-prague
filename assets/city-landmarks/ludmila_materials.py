"""Surface samples for St Ludmila. The architectural openings are in the mesh."""

import math
from pathlib import Path

import numpy as np
from craft import Atlas
from materials import SCALE
from PIL import Image, ImageDraw


def courses(rng, rgb, rows, columns, mortar, variation):
    size = 256
    y, x = np.indices((size, size))
    row = y * rows // size
    shifted = x + (row % 2) * size // (2 * columns)
    col = shifted * columns // size % columns
    grain = rng.normal(0, 3.2, (size, size))
    grain += rng.normal(0, variation, (rows, columns))[row, col]
    joints = ((y * rows % size) < rows) | ((shifted * columns % size) < columns)
    grain[joints] += mortar
    return Image.fromarray(np.uint8(np.clip(rgb + grain[:, :, None], 0, 255)))


def clock():
    im = Image.new("RGB", (192, 192), (40, 41, 39))
    draw = ImageDraw.Draw(im)
    gold = (238, 216, 151)
    for r in (91, 85):
        draw.ellipse((96 - r, 96 - r, 96 + r, 96 + r), outline=gold, width=2)
    # Roman numerals follow the rim. Draw the strokes so the build needs no system font.
    strokes = {
        "I": [[(0, -7), (0, 7)]],
        "V": [[(-4, -7), (0, 7), (4, -7)]],
        "X": [[(-4, -7), (4, 7)], [(4, -7), (-4, 7)]],
    }
    for hour, label in enumerate(("XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI")):
        a = hour * math.tau / 12
        for j, glyph in enumerate(label):
            for stroke in strokes[glyph]:
                pts = []
                for x, y in stroke:
                    u, v = x + (j - (len(label) - 1) / 2) * 9, y - 70
                    pts.append((96 + u * math.cos(a) - v * math.sin(a), 96 + u * math.sin(a) + v * math.cos(a)))
                draw.line(pts, fill=gold, width=3)
    draw.polygon([(49, 62), (98, 91), (104, 100), (95, 102)], fill=gold)
    draw.polygon([(155, 64), (103, 99), (90, 101), (96, 93)], fill=gold)
    draw.ellipse((90, 90, 102, 102), fill=gold)
    return im


def textures():
    rng = np.random.default_rng(1893)
    brick = courses(rng, np.array([157, 150, 135]), 32, 13, -19, 8)
    slate = courses(rng, np.array([93, 98, 101]), 16, 16, -24, 6)
    ashlar = courses(rng, np.array([146, 137, 121]), 8, 6, -21, 4)
    glass = Image.new("RGB", (96, 160))
    draw = ImageDraw.Draw(glass)
    for j in range(-1, 21):
        for i in range(-1, 10):
            x, y = 12 * i + 6 * (j % 2), 9 * j
            col = int(rng.integers(10))
            draw.polygon(
                [(x - 6, y), (x, y - 9), (x + 6, y), (x, y + 9)],
                fill=(69 + col, 78 + col, 87 + col),
                outline=(46, 51, 53),
            )
    oak = Image.new("RGB", (96, 144), (62, 43, 35))
    draw = ImageDraw.Draw(oak)
    for row in range(6):
        for col in range(4):
            x, y = col * 24 + 3, row * 24 + 3
            draw.rectangle((x, y, x + 18, y + 18), outline=(115, 86, 62), width=2)
            draw.polygon([(x + 3, y + 9), (x + 9, y + 3), (x + 15, y + 9), (x + 9, y + 15)], fill=(81, 60, 46))
    draw.line((48, 0, 48, 144), fill=(36, 31, 29), width=2)
    # Punched quatrefoils in the terracotta frieze under the nave and tower cornices.
    frieze = Image.new("RGB", (128, 40), (144, 130, 109))
    draw = ImageDraw.Draw(frieze)
    for x in range(16, 128, 32):
        for dx, dy in ((0, -5), (-5, 0), (5, 0), (0, 5)):
            draw.ellipse((x + dx - 5, 20 + dy - 5, x + dx + 5, 20 + dy + 5), fill=(73, 65, 56))
    SCALE.update(
        {
            "vinohrady-brick": (3.9, 2.56),
            "vinohrady-slate": (4, 3.2),
            "steeple": (2.8, 3.5),
            "basement": (4.2, 2.4),
            "frieze": (1.7, 0.53),
        }
    )
    reliefs = {
        key: Image.open(Path(__file__).with_name(f"ludmila-{key}.webp")).convert("RGB")
        for key in ("tympanum", "medallion")
    }
    return Atlas(
        1024,
        {
            **reliefs,
            "vinohrady-brick": brick,
            "vinohrady-slate": slate,
            "basement": ashlar,
            "steeple": courses(rng, np.array([142, 127, 106]), 14, 8, -15, 5),
            "frieze": frieze,
            "oak": oak,
            "leaded": glass,
            "dial": clock(),
        },
        {
            "sandstone": (158, 145, 124),
            "carving": (197, 181, 151),
            "portal": (211, 196, 163),
            "flashing": (85, 82, 75),
            "iron": (62, 58, 51),
            "shutter": (78, 69, 57),
            "shadow": (45, 42, 38),
            "copper": (99, 129, 119),
            "granite": (148, 143, 134),
            "edge-stone": (162, 157, 150),
            "gold": (190, 159, 94),
            "shaft": (124, 116, 110),
        },
    )
