"""Bake timber, aggregate, foliage and the phone's printed face into one shared atlas.
Run with pipeline/.venv/bin/python assets/furniture/build.py.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter, distance_transform_edt

HERE = Path(__file__).resolve().parent
rng = np.random.default_rng(2841)
atlas = Image.new("RGBA", (512, 512), "white")

# Grain runs along the slat. Slowly bending growth rings survive the mip levels;
# the pore marks and silver weathering are visible only from a few steps away.
y, x = np.mgrid[:128, :512]
fibres = gaussian_filter(rng.normal(size=x.shape), (0.45, 9))
knots = 6 * np.exp(-((x-318)/39)**2 - ((y-47)/12)**2) + 3 * np.exp(-((x-100)/22)**2 - ((y-99)/9)**2)
rings = (y + 2.2*np.sin(x/98+y/32) + knots) * 1.5
grain = 227 - 19*np.maximum(0, np.cos(rings))**6 + 21*fibres + 5*np.sin(rings/3) + rng.normal(0, 3, x.shape)
def neutral(a):
    return Image.fromarray(np.uint8(np.clip(a, 0, 255))).convert("RGBA")
atlas.paste(neutral(grain), (0, 0))

grit = rng.normal(230, 7, (118, 512))
grit[rng.random(grit.shape) < .045] -= 24
atlas.paste(neutral(grit), (0, 132))
leaf = Image.open(HERE.parent / "trees" / "leaf.webp").convert("RGBA").resize((256, 256), Image.Resampling.LANCZOS)
a = np.array(leaf)
outside = a[:, :, 3] < 32
yy, xx = distance_transform_edt(outside, return_distances=False, return_indices=True)
a[outside, :3] = a[yy[outside], xx[outside], :3]
atlas.paste(Image.fromarray(a), (0, 256))

# One printed enamel fascia and the inset keypad. Markings are generic.
d = ImageDraw.Draw(atlas)
font = ImageFont.load_default(size=35)
d.rectangle((262, 260, 509, 315), fill='#f2c34b')
d.text((385, 286), 'TELEFON', font=font, fill='#192d38', anchor='mm', stroke_width=1)
d.rectangle((264, 327, 426, 501), fill='#9ca5a5')
d.rounded_rectangle((275, 337, 412, 377), 3, fill='#343e3e', outline='#d4d7d3', width=2)
d.rectangle((283, 344, 405, 371), fill='#8b9d87')
d.text((344, 357), 'VLOŽTE KARTU', font=ImageFont.load_default(size=13), fill='#36423a', anchor='mm')
for i, label in enumerate('123456789*0#'):
    cx, cy = 286 + i % 3 * 45, 398 + i // 3 * 26
    d.rounded_rectangle((cx-13, cy-10, cx+14, cy+9), 4, fill='#d3d4cd', outline='#6a6f70', width=2)
    d.text((cx, cy-1), label, font=ImageFont.load_default(size=15), fill='#242a2b', anchor='mm')
# The atlas is laid out in 512 pixels (furnitureParts.ts) and saved at twice that, with the
# timber and the aggregate from photographic textures generated with Codex (slat.webp,
# aggregate.webp, briefs beside them). Their colour is divided out to a neutral grey with a
# little of its own variation left, since every part is tinted by its vertex colour.
from scipy.ndimage import sobel
big = np.asarray(atlas.convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS), float)
def neutral_photo(name, box, mean, keep, contrast, scale, mirror=True):
    w, h = box[2] - box[0], box[3] - box[1]
    # The photograph shows about 0.6 m of wood or stone; the strip is about 1.9 m by 0.5 m
    # (a bench slat's length), so it is laid end to end, the timber's every other copy
    # mirrored (the stone tiles as it is), the joins cross-faded.
    tile = np.asarray(Image.open(HERE / name).convert("RGB").resize((scale, scale), Image.Resampling.LANCZOS), float)
    top = (scale - h) // 2
    tile = tile[top:top + h]
    fade = 32
    a = tile.copy()
    k = 1
    while a.shape[1] < w:
        nxt = tile[:, ::-1] if k % 2 and mirror else tile
        ramp = np.linspace(0, 1, fade)[None, :, None]
        a = np.concatenate([a[:, :-fade], a[:, -fade:] * (1 - ramp) + nxt[:, :fade] * ramp, nxt[:, fade:]], 1)
        k += 1
    a = a[:, :w]
    lum = a.mean(2, keepdims=True)
    tint = a / np.maximum(lum, 1) / (a.reshape(-1, 3).mean(0) / lum.mean())
    out = (1 + contrast * (lum / lum.mean() - 1)) * mean * (1 + keep * (tint - 1))
    big[box[1]:box[3], box[0]:box[2]] = np.clip(out, 0, 255)
    return lum[..., 0]
heights = np.zeros((1024, 1024))
heights[0:256] = neutral_photo("slat.webp", (0, 0, 1024, 256), 205, .3, .6, 520) * .25  # (planed: hardly any relief)
heights[264:500] = neutral_photo("aggregate.webp", (0, 264, 1024, 500), 210, .5, .8, 300, False) * .7
big = Image.fromarray(np.uint8(big)).convert("RGBA")
out = HERE.parent.parent / 'public' / 'furniture-surfaces.webp'
big.save(out, quality=88, method=6, exact=True)
print(out, out.stat().st_size)

# Its relief, from the same shading: the slats' checks and grain, the aggregate's stones;
# flat everywhere else.
h = gaussian_filter(heights / 255, .8)
h -= gaussian_filter(h, 12)
n = np.dstack([-sobel(h, 1) * 3.5, sobel(h, 0) * 3.5, np.ones_like(h)])
n /= np.linalg.norm(n, axis=2, keepdims=True)
flat = heights == 0
n[flat] = (0, 0, 1)
normal = HERE.parent.parent / 'public' / 'furniture-normal.webp'
Image.fromarray(np.uint8((n * .5 + .5) * 255)).save(normal, quality=88, method=6)
print(normal, normal.stat().st_size)
