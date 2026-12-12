"""One padded atlas for the National Museum. No external images or fonts."""

import math
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter
from craft import Atlas

COLORS = {
    "stone": (208, 192, 162),
    "trim": (231, 214, 178),
    "darkstone": (146, 131, 110),
    "shadow": (103, 91, 77),
    "plinth": (150, 143, 131),
    "sky": (117, 154, 179),
    "slate": (65, 75, 83),
    "lead": (105, 111, 114),
    "seam": (47, 54, 59),
    "bronze": (82, 73, 55),
    "gold": (218, 169, 74),
    "gilt": (249, 202, 99),
    "recess": (35, 32, 28),
    "carving": (218, 199, 164),
    "spill": (143, 177, 177),
    "pool": (62, 107, 110),
    "paving": (165, 153, 138),
    "iron": (56, 52, 43),
    "oak": (92, 59, 39),
    "reveal": (133, 118, 98),
    "grey": (169, 162, 150),
}


def noise(im, scale=3):
    rng = np.random.default_rng(108)
    a = np.asarray(im).astype(float)
    g = rng.normal(size=a.shape[:2])
    grain = (
        g * scale
        + gaussian_filter(g, 3, mode="wrap") * scale * 6
        + gaussian_filter(g, 13, mode="wrap") * scale * 26
    )
    return Image.fromarray(np.uint8(np.clip(a + grain[:, :, None], 0, 255)))


def joints():
    im = Image.new("RGB", (256, 256), (195, 181, 157))
    draw = ImageDraw.Draw(im)
    rng = np.random.default_rng(313)
    for row in range(8):
        y = row * 32
        for x in range(-64 if row % 2 else 0, 256, 128):
            v = int(rng.integers(-6, 7))
            draw.rectangle((x, y, x + 127, y + 31), fill=tuple(i + v for i in (193, 179, 156)))
            draw.line((x, y + 31, x, y, x + 127, y), fill=(113, 100, 84), width=2)
            draw.line((x + 2, y + 2, x + 127, y + 2), fill=(224, 206, 176), width=2)
            draw.line((x + 3, y + 30, x + 126, y + 30), fill=(160, 145, 124))
            draw.line((x + 2, y + 3, x + 2, y + 29), fill=(214, 202, 178))
    return noise(im, 5)


def pane(arched, seed):
    # Recessed frames carry a lower pair of casements and a glazed transom.
    w, h = 128, 224
    im = Image.new("RGB", (w, h), (46, 53, 56))
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(seed)
    top = (85, 104, 121) if seed % 2 else (73, 89, 101)
    for y in range(h):
        d.line((0, y, w, y), fill=tuple(int(c * (1 - 0.59 * y / h)) for c in top))
    for i in range(-15, 135, 22):
        y = int(rng.integers(93, 151))
        d.polygon([(i, y), (i + 23, y - 13), (i + 23, 224), (i, 224)], (53, 56, 55))
        for k in range(y + 13, 211, 28):
            d.rectangle((i + 4, k, i + 9, k + 13), (37, 42, 45))
    dark = (49, 41, 31)
    light = (125, 104, 77)

    def line(p, w=4):
        d.line([(x + 2, y + 1) for x, y in p], fill=light, width=w)
        d.line(p, fill=dark, width=w)

    for x in (4, 124):
        line([(x, 0), (x, 224)], 8)
    d.rectangle((0, 0, 127, 223), outline=dark, width=4)
    head = 64 if arched else 54
    for y in (head, head + 9, head + 72, 216):
        line([(0, y), (128, y)], 6 if y == head else 3)
    for x in [32, 64, 96]:
        line([(x, head if arched else 1), (x, 222)], 6 if x == 64 else 3)
    if arched:
        for i in range(1, 6):
            a = math.pi * i / 6
            line([(64, head), (64 + 64 * math.cos(a), head - 64 * math.sin(a))], 3)
        for r in [23, 47, 61]:
            d.arc((64 - r, head - r, 64 + r, head + r), 180, 360, fill=dark, width=4)
    if not arched:
        for y in range(17):
            d.line((0, y, w, y), fill=(41 + y, 44 + y, 46 + y))
    return noise(im, 2)


def doors():
    im = Image.new("RGB", (192, 384), (51, 37, 29))
    d = ImageDraw.Draw(im)
    for x in (5, 98):
        d.rectangle((x, 119, x + 87, 380), fill=(91, 60, 37), outline=(150, 106, 65), width=3)
        for y, ht in [(131, 138), (285, 80)]:
            d.rectangle((x + 9, y, x + 79, y + ht), fill=(45, 39, 34), outline=(166, 121, 73), width=3)
            d.rectangle(
                (x + 15, y + 6, x + 73, y + ht - 6),
                fill=(51, 64, 62) if y < 200 else (113, 73, 43),
                outline=(34, 30, 27),
                width=4,
            )
        for u in [29, 45, 61]:
            d.line((x + u, 139, x + u, 261), fill=(48, 39, 31), width=4)
        d.line((x + 11, 198, x + 80, 198), fill=(44, 36, 29), width=5)
    d.pieslice((6, 11, 186, 192), 180, 360, fill=(44, 52, 53), outline=(125, 92, 55), width=5)
    for i in range(13):
        a = math.pi * i / 12
        d.line((96, 102, 96 + 89 * math.cos(a), 102 - 90 * math.sin(a)), fill=(151, 114, 64), width=3)
    for x in (84, 107):
        d.rounded_rectangle((x - 2, 255, x + 3, 295), radius=2, fill=(213, 161, 75))
    d.rectangle((2, 108, 190, 114), fill=(138, 100, 56))
    return noise(im, 4)


def glass(colour, rows, cols):
    im = Image.new("RGB", (192, 192), colour)
    d = ImageDraw.Draw(im)
    for j in range(rows):
        for i in range(cols):
            x, y = i * 192 // cols, j * 192 // rows
            v = 7 * math.sin(i * 1.356 + j * 3.1)
            d.rectangle(
                (x, y, (i + 1) * 192 // cols - 1, (j + 1) * 192 // rows - 1),
                fill=tuple(int(c + v) for c in colour),
                outline=(63, 76, 79),
                width=2,
            )
            d.line((x + 2, y + 2, (i + 1) * 192 // cols - 2, y + 2), fill=(165, 184, 184))
    return noise(im, 3)


def atlas():
    images = {
        "ashlar": joints(),
        "gate": doors(),
        "crown": glass((125, 157, 174), 3, 4),
        "rooflight": glass((86, 116, 131), 8, 8),
        "zinc": glass((83, 88, 89), 1, 12),
    }
    for seed in range(2):
        images[f"arch{seed}"] = pane(True, seed)
        images[f"sash{seed}"] = pane(False, seed)
    return Atlas(1024, images, COLORS)
