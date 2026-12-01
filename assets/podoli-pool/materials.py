"""Small original surface samples for the concrete, glass, deck, water and entrance sign."""

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter
from pathlib import Path

COLOURS = {
    "ivory": (226, 225, 214),
    "concrete": (189, 189, 179),
    "shadow": (98, 102, 101),
    "soffit": (151, 158, 158),
    "alloy": (171, 183, 183),
    "rail": (219, 224, 219),
    "bench": (99, 138, 158),
    "bench-edge": (144, 171, 179),
    "frame": (95, 106, 109),
    "asphalt": (118, 122, 119),
    "window": (81, 102, 110),
    "cream": (217, 211, 191),
    "tile": (211, 220, 207),
    "cobalt": (53, 95, 131),
    "lane": (47, 104, 119),
    "beam": (197, 200, 190),
    "door": (70, 87, 92),
    "lamp": (225, 229, 205),
    "wood": (159, 146, 121),
    "metal": (133, 140, 136),
}


def samples():
    rng = np.random.default_rng(1165)
    y, x = np.mgrid[:256, :256]
    # The ripples are elongated caustics over the pale tiled bottom. Keep the
    # large pools blue-green at overhead zoom and give the swim lanes real floats.
    noise = gaussian_filter(rng.normal(size=(256, 256)), 4.5, mode="wrap") * 7
    waves = np.sin(2 * np.pi * (x * 4 + y * 7) / 256 + noise) + np.sin(
        2 * np.pi * (x * 2 - y * 5) / 256 + noise * 1.6
    )
    light = np.maximum(0, 1 - abs(waves) * 3.2) * 15 + noise * 4
    water = np.clip(np.array([73, 176, 191]) + light[..., None], 0, 255).astype("uint8")
    y, x = np.mgrid[:192, :192]
    deck = np.full((192, 192, 3), (205, 201, 181), dtype=np.float64)
    deck += rng.normal(0, 2, (192, 192, 1))
    deck[(x % 16 < 1) | (y % 16 < 1)] *= 0.85
    deck[(x < 10) | (y < 10)] = [93, 121, 140]
    deck[((abs(x - 29) < 5) & (y < 34)) | ((abs(y - 29) < 5) & (x < 34))] = [
        93,
        121,
        140,
    ]
    y, x = np.mgrid[:96, :160]
    n = gaussian_filter(rng.normal(size=(96, 160)), 6, mode="wrap") * 15
    reflection = np.maximum(0, y - 54 - 5 * np.sin(x / 12) - n * 6) / 42
    glass = np.clip(
        np.array([101, 136, 157]) + (n * 2 - 44 * reflection)[..., None], 0, 255
    ).astype("uint8")
    street_glass = np.clip(
        np.array([119, 148, 159]) + (n * 2 - 51 * reflection - 14 * y / 96)[..., None],
        0,
        255,
    ).astype("uint8")
    rope = Image.new("RGB", (256, 24), (230, 228, 208))
    dr = ImageDraw.Draw(rope)
    for x in range(0, 256, 8):
        dr.rectangle(
            (x, 2, x + 6, 21),
            fill=("#cc6054" if x < 96 else "#517e99" if x < 160 else "#e6e2cb"),
        )
        dr.line((x, 4, x + 5, 4), fill="#dddcc5")
    sign = Image.new("RGB", (512, 60), (170, 202, 210))
    d = ImageDraw.Draw(sign)
    fontfile = Path(__file__).resolve().parents[2] / "trailer/media/DMSans-Medium.ttf"
    d.text(
        (256, 30),
        "PLAVECKÝ STADION PODOLÍ",
        font=ImageFont.truetype(fontfile, 34),
        anchor="mm",
        fill=(32, 75, 103),
    )
    rehab = Image.fromarray(street_glass).resize((352, 32))
    dr = ImageDraw.Draw(rehab)
    for i, letter in enumerate("REHABILITACE"):
        dr.text(
            (16 + i * 32, 17),
            letter,
            anchor="mm",
            font=ImageFont.truetype(fontfile, 23),
            fill=(34, 71, 91),
        )
    return {
        "water": Image.fromarray(water),
        "deck": Image.fromarray(deck.astype("uint8")),
        "hall-glass": Image.fromarray(glass),
        "wing-pane": Image.fromarray(street_glass),
        "rehab-letters": rehab,
        "rope": rope,
        "stadium-sign": sign,
    }
