"""Pack the Christmas market stalls' textures (christmasMarket.ts) into public/.
Run with pipeline/.venv/bin/python assets/market/build.py.

planks.webp, shingles.webp and wares.webp were generated with Codex from the briefs beside
them. The boards and shingles are made to tile and given a normal map worked out from
their shading; the four wares panels go into one atlas with the painted signs.
"""
from pathlib import Path
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy.ndimage import gaussian_filter, sobel

HERE = Path(__file__).resolve().parent
OUT = HERE.parent.parent / "public"
fonts = Path(os.environ.get("PRINT_FONT_DIR", "/System/Library/Fonts/Supplemental"))


def seamless(a, axis, band):
    """Cross-fade the last `band` pixels along `axis` into the start, then drop them."""
    a = np.moveaxis(a, axis, 0)
    n = a.shape[0] - band
    w = np.linspace(0, 1, band)[:, None, None] if a.ndim == 3 else np.linspace(0, 1, band)[:, None]
    head = a[:band] * w + a[n:] * (1 - w)
    return np.moveaxis(np.concatenate([head, a[band:n]]), 0, axis)


def normals(rgb, strength, blur=1.2):
    """A tangent-space normal map from the shading: dark grooves and gaps read as low."""
    h = gaussian_filter(rgb.mean(axis=2) / 255, blur, mode="wrap")
    h -= gaussian_filter(h, 24, mode="wrap")  # only the relief, not the broad tone
    dx, dy = sobel(h, 1, mode="wrap"), sobel(h, 0, mode="wrap")
    n = np.dstack([-dx * strength, dy * strength, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return Image.fromarray(np.uint8(np.clip((n * .5 + .5) * 255, 0, 255)))


def save(img, name, quality=88):
    img.save(OUT / name, quality=quality, method=6)
    print(OUT / name, (OUT / name).stat().st_size)


# Boards: six to a tile, their gaps already on the tile's edges; the grain is cross-faded
# top to bottom.
planks = np.asarray(Image.open(HERE / "planks.webp").convert("RGB"), float)
planks = seamless(planks, 0, 120)
img = Image.fromarray(np.uint8(planks)).resize((1024, 1024), Image.Resampling.LANCZOS)
save(img, "market-planks.webp")
save(normals(np.asarray(img, float), 7).resize((512, 512), Image.Resampling.LANCZOS), "market-planks-normal.webp", 88)

# Shingles: five whole courses (the rows between their lower edges), cross-faded side to side.
shingles = np.asarray(Image.open(HERE / "shingles.webp").convert("RGB"), float)[182:1083]
shingles = seamless(shingles, 1, 90)
img = Image.fromarray(np.uint8(shingles)).resize((1024, 1024), Image.Resampling.LANCZOS)
save(img, "market-shingles.webp")
save(normals(np.asarray(img, float), 9).resize((512, 512), Image.Resampling.LANCZOS), "market-shingles-normal.webp", 88)

# The goods: the four back walls (gingerbread, drinks, glass ornaments, toys and candles)
# in a 2x2 square, and under it the stalls' painted signs, one for each, two to a row.
wares = Image.open(HERE / "wares.webp").convert("RGB")
goods = Image.new("RGB", (1024, 1280), "#3a2617")
goods.paste(wares.resize((1024, 1024), Image.Resampling.LANCZOS), (0, 0))
SIGNS = ["PERNÍKY", "SVAŘÁK · MEDOVINA", "VÁNOČNÍ OZDOBY", "HRAČKY · SVÍČKY"]
rng = np.random.default_rng(12)
for i, text in enumerate(SIGNS):
    w, h = 512, 128
    sign = np.full((h, w, 3), (226, 212, 178), float)
    sign *= (1 + gaussian_filter(rng.normal(0, .05, (h, w)), (1, 14)))[..., None]  # brushed paint
    board = Image.fromarray(np.uint8(np.clip(sign, 0, 255)))
    d = ImageDraw.Draw(board)
    d.rectangle((5, 5, w - 6, h - 6), outline="#7b2a1c", width=4)
    size = 70
    face = ImageFont.truetype(str(fonts / "Georgia Bold.ttf"), size)
    while d.textlength(text, font=face) > w - 60:
        size -= 2
        face = ImageFont.truetype(str(fonts / "Georgia Bold.ttf"), size)
    d.text((w / 2, h / 2 + 2), text, font=face, fill="#6e2216", anchor="mm")
    board = board.filter(ImageFilter.GaussianBlur(.6))
    goods.paste(board, (i % 2 * 512, 1024 + i // 2 * 128))
save(goods, "market-goods.webp", 86)
