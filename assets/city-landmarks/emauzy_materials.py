"""Surface samples for Emauzy. All ornament and glazing here is drawn for the game."""

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

from craft import Atlas
from materials import SCALE


def textures():
    rng = np.random.default_rng(1347)
    size = 160
    y, x = np.indices((size, size))
    images = {}
    for key, rgb in [
        ("emauzy-lime", (217, 204, 175)),
        ("emauzy-foot", (163, 154, 134)),
        ("emauzy-ashlar", (195, 185, 164)),
        ("emauzy-tile", (134, 76, 62)),
    ]:
        grain = rng.normal(0, 3, x.shape)
        grain += gaussian_filter(rng.normal(size=x.shape), 9, mode="wrap") * (
            145 if key == "emauzy-lime" else 63
        )
        if key != "emauzy-lime":
            rows, cols = (5, 6) if key != "emauzy-tile" else (12, 14)
            row = y * rows // size
            col_x = (x * cols / size + 0.5 * (row % 2)) % cols
            grain += rng.normal(0, 4.1, (rows, cols))[row, col_x.astype(int)]
            grain -= 15 * (((y * rows % size) < rows) | (col_x % 1 < 0.085))
            if key == "emauzy-tile":
                grain += 9 * np.cos(col_x * 2 * np.pi)
        images[key] = Image.fromarray(np.uint8(np.clip(rgb + grain[:, :, None], 0, 255)))
    SCALE.update(
        {
            "emauzy-lime": (6, 6),
            "emauzy-foot": (3.4, 1.8),
            "emauzy-ashlar": (5.0, 2.3),
            "emauzy-tile": (3.1, 3.2),
        }
    )

    # Board impressions and the larger shuttering lifts on the shell. One swatch
    # spans its full height, so the courses stay horizontal as the surface twists.
    y, x = np.indices((512, 288))
    grain = rng.normal(0, 2.5, x.shape) + 2.9 * np.sin(y * 2 * np.pi / 3.67)
    grain += gaussian_filter(rng.normal(size=x.shape), 4, mode="wrap") * 55
    grain -= 8 * (y % 26 == 0) + 6 * ((x + 29 * (y // 26 % 2)) % 83 == 0)
    images["shuttering"] = Image.fromarray(np.uint8(np.clip((220, 216, 205) + grain[:, :, None], 0, 255)))

    panes = Image.new("RGB", (96, 192))
    d = ImageDraw.Draw(panes)
    for j in range(192):
        sky = (1 - j / 192) * 19
        for i in range(0, 96, 12):
            light = sky + 2.5 * np.sin(i * 0.19 + j // 32)
            col = tuple(int(c + light) for c in (86, 108, 121))
            d.line((i, j, i + 11, j), fill=col)
    images["glazing"] = panes
    door = Image.new("RGB", (96, 140), (61, 55, 46))
    d = ImageDraw.Draw(door)
    for i in range(0, 96, 8):
        d.line((i, 0, i, 140), fill=(49, 44, 37))
    for j in (20, 72, 131):
        d.rectangle((4, j, 91, j + 2), fill=(52, 50, 46))
    d.line((47, 0, 47, 140), fill=(32, 30, 28), width=2)
    d.ellipse((41, 79, 45, 85), outline=(161, 133, 77), width=2)
    images["door"] = door

    # Painted bust of Christ over the west door. Geometry supplies the stone arch.
    im = Image.new("RGB", (192, 144), (92, 99, 71))
    d = ImageDraw.Draw(im)
    d.ellipse((54, 18, 139, 101), fill=(194, 163, 89), outline=(79, 68, 48), width=3)
    for r in (38, 40):
        d.arc((96 - r, 59 - r, 96 + r, 59 + r), 0, 360, fill=(225, 195, 114))
    d.line([(96, 22), (96, 59), (57, 59)], fill=(144, 98, 56), width=4)
    d.line([(96, 59), (134, 59)], fill=(144, 98, 56), width=4)
    d.polygon(
        [(34, 144), (41, 107), (69, 87), (94, 82), (124, 87), (150, 103), (162, 144)],
        fill=(134, 81, 57),
        outline=(83, 62, 47),
    )
    d.polygon([(48, 144), (57, 110), (74, 94), (88, 88), (96, 113), (87, 144)], fill=(161, 130, 80))
    d.polygon([(92, 144), (106, 106), (116, 87), (136, 95), (154, 144)], fill=(130, 143, 132))
    for i in range(3):
        d.line([(54 + i * 8, 143), (68 + i * 4, 106), (78 + i * 3, 98)], fill=(193, 159, 100), width=2)
    d.ellipse((76, 35, 115, 93), fill=(79, 55, 37))
    d.polygon(
        [(81, 51), (89, 46), (96, 48), (108, 48), (109, 61), (106, 77), (98, 84), (90, 81), (83, 70)],
        fill=(197, 158, 111),
    )
    for xx in (86, 100):
        d.line([(xx, 57), (xx + 5, 56), (xx + 7, 58)], fill=(80, 60, 46), width=2)
    d.line([(96, 58), (93, 68), (97, 69)], fill=(155, 110, 75), width=2)
    d.polygon([(83, 69), (91, 75), (98, 75), (106, 69), (104, 79), (96, 87), (87, 81)], fill=(95, 65, 44))
    d.line([(92, 76), (100, 76)], fill=(176, 125, 92))
    d.ellipse((61, 93, 72, 111), fill=(194, 154, 107))
    d.line([(65, 100), (63, 83)], fill=(200, 159, 109), width=3)
    d.line([(68, 99), (69, 85)], fill=(207, 165, 115), width=3)
    d.polygon(
        [(109, 111), (126, 109), (137, 108), (135, 133), (123, 134), (111, 137)],
        fill=(205, 190, 149),
        outline=(107, 89, 62),
    )
    images["tympanum"] = im
    return Atlas(
        1024,
        images,
        {
            "carving": (193, 184, 159),
            "sandstone": (158, 149, 130),
            "coping": (130, 126, 115),
            "recess": (49, 53, 53),
            "lead": (100, 105, 103),
            "gold": (238, 193, 83),
            "terrace": (154, 146, 132),
            "terracotta": (148, 83, 62),
            "statue": (142, 134, 116),
        },
    )
