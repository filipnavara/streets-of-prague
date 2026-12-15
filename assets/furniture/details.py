"""Packs the street furniture's photographic surfaces (src/triplanar.ts) from Codex-made
photos, briefs beside them: moulded.webp (scuffed recycling-container plastic) into
public/plastic-scuffs.webp and paintedsteel.webp (a street cabinet's worn powder coat)
into public/painted-steel.webp. Each is made to tile (blended with itself shifted by
half towards the edges), grey with a mean of 0.5, 512 px.

    pipeline/.venv/bin/python assets/furniture/details.py
"""
from pathlib import Path
import numpy as np
from PIL import Image

HERE = Path(__file__).parent
PUBLIC = HERE.parent.parent / "public"
SIZE = 512


def pack(src, out, contrast):
    img = Image.open(HERE / src).convert("L").resize((SIZE, SIZE), Image.Resampling.LANCZOS)
    a = np.asarray(img, np.float32)
    t = np.abs(np.linspace(-1, 1, SIZE))
    w = np.clip((t - 0.6) / 0.4, 0, 1)
    w = np.maximum(w[:, None], w[None, :]) ** 2
    a = a * (1 - w) + np.roll(a, (SIZE // 2, SIZE // 2), (0, 1)) * w
    a = 128 + (a - a.mean()) * contrast
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGB").save(PUBLIC / out, quality=90, method=6)
    print(out, (PUBLIC / out).stat().st_size, round(float(a.std()), 1))


pack("moulded.webp", "plastic-scuffs.webp", 3.2)
pack("paintedsteel.webp", "painted-steel.webp", 2.6)
