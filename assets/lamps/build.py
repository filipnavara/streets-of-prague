"""Packs galvanised.webp (a Codex-made photo of weathered zinc, brief in galvanised.txt)
into public/galvanised.webp: the lamp shafts' zinc (src/zinc.ts). Made to tile (blended
with itself shifted by half, faded in towards the edges), grey with a mean of 0.5 so it
multiplies the paint's colour without changing it on average, 512 px.

    pipeline/.venv/bin/python assets/lamps/build.py
"""
from pathlib import Path
import numpy as np
from PIL import Image

HERE = Path(__file__).parent
OUT = HERE.parent.parent / "public" / "galvanised.webp"
SIZE = 512
CONTRAST = 2.2  # of the photo's own spread round its mean

img = Image.open(HERE / "galvanised.webp").convert("L").resize((SIZE, SIZE), Image.Resampling.LANCZOS)
a = np.asarray(img, np.float32)
# Seamless: inside, the photo; towards each edge, the copy shifted by half (whose middle meets there).
t = np.abs(np.linspace(-1, 1, SIZE))
w = np.clip((t - 0.6) / 0.4, 0, 1)
w = np.maximum(w[:, None], w[None, :]) ** 2
a = a * (1 - w) + np.roll(a, (SIZE // 2, SIZE // 2), (0, 1)) * w
a = 128 + (a - a.mean()) * CONTRAST
Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGB").save(OUT, quality=90, method=6)
print(OUT, OUT.stat().st_size, round(float(a.mean()), 1), round(float(a.std()), 1))
