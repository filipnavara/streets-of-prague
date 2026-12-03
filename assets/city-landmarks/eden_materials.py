"""Small surface samples and signs for Slavia's stadium, painted at build time."""

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from craft import Atlas


def textures():
    palette = {
        "concrete": (190, 186, 178),
        "riser": (141, 139, 134),
        "white": (228, 224, 211),
        "metal": (168, 177, 175),
        "frame": (82, 91, 94),
        "dark": (49, 56, 59),
        "red": (168, 32, 45),
        "lamp": (239, 236, 212),
        "shell": (210, 204, 189),
    }
    rng = np.random.default_rng(1892)
    y, x = np.mgrid[:96, :160]

    def sample(base, pattern):
        grain = rng.normal(0, 1.8, x.shape)
        return Image.fromarray((np.array(base) + (grain + pattern)[:, :, None]).clip(0, 255).astype("uint8"))

    images = {
        "clay": sample(
            (172, 65, 53), 5 * np.sin(y * 0.7) - 25 * (y % 8 == 0) - 18 * ((x + 40 * (y // 8 % 2)) % 80 == 0)
        ),
        "cedar": sample((157, 111, 73), 5 * np.cos((x + 2 * np.sin(y / 30)) / 2) - 23 * (x % 10 == 0)),
        "zinc": sample((192, 193, 184), -25 * (x % 16 == 0) + 10 * (x % 16 == 1)),
        "skylight": sample((183, 197, 194), -32 * (x % 20 < 2) - 12 * (y % 48 == 0)),
        "cells": sample((62, 73, 90), 23 * (x % 20 < 1) + 23 * (y % 16 < 1) + 5 * ((x // 20 + y // 16) % 3)),
        "pane": sample((81, 103, 113), 22 * (1 - y / 96) + 7 * np.sin((x + y * 0.6) / 31)),
    }
    # Sixteen seat shells per sample. The mesh models the rake, tread and the
    # raised seat backs. Their cut-outs and hinges stay in these small UV islands.
    for key, base in [("seats", (181, 41, 54)), ("directors", (104, 110, 108))]:
        seats = Image.new("RGB", (384, 44), (127, 123, 117))
        draw = ImageDraw.Draw(seats)
        for i in range(16):
            l = 24 * i
            tint = int(rng.integers(-9, 10))
            c = tuple(v + tint for v in base)
            draw.rounded_rectangle((l + 1, 3, l + 22, 43), radius=5, fill=c, outline=tuple(v - 23 for v in c))
            draw.line((l + 4, 5, l + 19, 5), fill=tuple(v + 27 for v in c))
            draw.rounded_rectangle((l + 7, 9, l + 17, 12), radius=2, fill=(87, 67, 65))
        images[key] = seats

    def sign(name, label, size, bg, fg):
        im = Image.new("RGB", size, bg)
        draw = ImageDraw.Draw(im)
        font = ImageFont.load_default(size=int(size[1] * 0.64))
        draw.text((size[0] / 2, size[1] / 2), label, font=font, anchor="mm", fill=fg, stroke_width=0)
        images[name] = im

    for i in range(1, 5):
        sign(f"gate{i}", f"VSTUP {i}  /  ENTRANCE {i}", (320, 38), (158, 36, 44), (249, 242, 226))
    for k, s in [
        ("museum", "SLAVIA MUSEUM"),
        ("shop", "FANSHOP"),
        ("hotel", "IRIS HOTEL EDEN"),
        ("arena", "FORTUNA  ARENA"),
    ]:
        sign(k, s, (288, 44), (54, 51, 52) if k != "arena" else (160, 37, 46), (245, 239, 225))

    # Original club-colour pennants mounted on the Madden stand. The point of
    # Slavia's five-pointed star faces down.
    for i, label in enumerate(["SK SLAVIA", "EDEN", "1892"]):
        im = Image.new("RGB", (120, 144), (225, 219, 205))
        d = ImageDraw.Draw(im)
        d.polygon([(0, 111), (120, 69), (120, 144), (0, 144)], fill=(144, 30, 43))
        d.polygon(
            [
                (
                    60 + (32 if j % 2 == 0 else 13) * math.cos(math.pi / 2 + j * math.pi / 5),
                    43 + (32 if j % 2 == 0 else 13) * math.sin(math.pi / 2 + j * math.pi / 5),
                )
                for j in range(10)
            ],
            fill=(174, 36, 48),
        )
        d.text((60, 120), label, anchor="mm", font=ImageFont.load_default(size=20), fill=(248, 239, 224))
        images[f"banner{i}"] = im
    return Atlas(1024, images, palette)
