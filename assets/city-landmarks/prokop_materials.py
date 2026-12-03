"""Brick, slate, leadwork and two rectified tympanum panels for St Procopius."""

from pathlib import Path

import numpy as np
from craft import Atlas
from ludmila_materials import clock, courses
from materials import SCALE
from PIL import Image, ImageDraw


def textures():
    rng = np.random.default_rng(1903)
    # Mixed buff, grey-fired and occasional russet bricks on the public elevations.
    brick = np.asarray(courses(rng, np.array([161, 152, 134]), 32, 13, -19, 9)).astype(float)
    y, x = np.indices(brick.shape[:2])
    row = y * 32 // 256
    col = ((x + (row % 2) * 256 // 26) * 13 // 256) % 13
    russet = rng.choice([0, 0.4, 1], (32, 13), p=[0.78, 0.16, 0.06])[row, col]
    brick += russet[:, :, None] * [20, -8, -20]
    glass = Image.new("RGB", (96, 192), (82, 98, 102))
    draw = ImageDraw.Draw(glass)
    for j in range(-1, 21):
        for i in range(-1, 10):
            x, y = 12 * i + 6 * (j % 2), 10 * j
            v = int(rng.integers(-10, 12))
            draw.polygon(
                [(x - 6, y), (x, y - 10), (x + 6, y), (x, y + 10)],
                fill=(81 + v, 97 + v, 104 + v),
                outline=(54, 60, 58),
            )
    for y in range(18, 192, 34):
        draw.line((0, y, 96, y), fill=(42, 48, 47), width=2)
    door = Image.new("RGB", (112, 160), (60, 49, 40))
    draw = ImageDraw.Draw(door)
    for i in range(-15, 20):
        for dx in (-1, 1):
            draw.line((i * 16, 0, i * 16 + dx * 160, 160), fill=(108, 91, 67), width=2)
    draw.line((56, 0, 56, 160), fill=(37, 33, 30), width=2)
    for x in (48, 63):
        draw.ellipse((x - 2, 89, x + 2, 94), outline=(186, 152, 85), width=1)

    SCALE.update({"prokop-brick": (3.9, 2.56), "prokop-slate": (3.0, 3.5), "prokop-base": (4, 2.1)})
    with Image.open(Path(__file__).with_name("prokop-tympana.webp")) as panel:
        relief = panel.crop((0, 0, 256, 192))
        west_glass = panel.crop((256, 0, 512, 192))
    return Atlas(
        1024,
        {
            "prokop-brick": Image.fromarray(np.uint8(np.clip(brick, 0, 255))),
            "prokop-slate": courses(rng, np.array([77, 80, 83]), 18, 13, -17, 7),
            "prokop-base": courses(rng, np.array([110, 108, 98]), 7, 5, -24, 8),
            "dial": clock(),
            "north-relief": relief,
            "west-tracery": west_glass,
            "glass": glass,
            "door": door,
        },
        {
            "sandstone": (158, 145, 123),
            "carving": (191, 176, 149),
            "ochre": (179, 147, 99),
            "redstone": (143, 111, 90),
            "trim": (133, 129, 117),
            "paving": (153, 149, 138),
            "lead": (71, 74, 74),
            "iron": (51, 49, 44),
            "shadow": (49, 49, 46),
            "copper": (105, 149, 132),
            "gold": (211, 176, 101),
        },
    )
