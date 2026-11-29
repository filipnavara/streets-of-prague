"""Pack the playable avatars' portraits for the character picker (src/characters.ts).

Each <id>.png here was generated with Codex's image tool from prompt.txt: three of the
loading screen's portraits for the style, and the avatar photographed in the game
(.agents/skills/update-avatars/capture.mjs, outfit and face) for who it is. This writes
public/portraits/avatars/<id>.webp (at most 900 px tall) and <id>-head.webp, a square
round the head for the small pictures, found from where the figure's alpha begins.

usage: uv run --no-project --with pillow --with numpy python assets/portraits/avatars/pack.py
"""
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).parent
OUT = HERE.parent.parent.parent / "public" / "portraits" / "avatars"
MAX_H = 900
HEAD = 256

OUT.mkdir(parents=True, exist_ok=True)
for src in sorted(HERE.glob("*.png")):
    im = Image.open(src).convert("RGBA")
    w, h = im.size
    big = im.resize((round(w * MAX_H / h), MAX_H), Image.LANCZOS) if h > MAX_H else im
    big.save(OUT / f"{src.stem}.webp", quality=86, method=6)

    # The head: the top of the figure, and the middle of what is opaque just below it.
    alpha = np.asarray(im)[:, :, 3] > 128
    top = int(np.argmax(alpha.any(1)))
    side = round(w * 0.5)
    band = alpha[top:top + round(side * 0.6)]
    xs = np.flatnonzero(band.any(0))
    cx = (xs[0] + xs[-1]) / 2 if len(xs) else w / 2
    x0 = int(min(max(cx - side / 2, 0), w - side))
    y0 = max(top - round(side * 0.06), 0)
    im.crop((x0, y0, x0 + side, y0 + side)).resize((HEAD, HEAD), Image.LANCZOS).save(OUT / f"{src.stem}-head.webp", quality=86, method=6)
    print(src.stem, f"head at x {x0} y {y0}")
