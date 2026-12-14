import sys
from PIL import Image
import numpy as np
# Packs the three generated sheets beside this file (street-tags-1..3.webp, prompts in
# street-tags.txt) into public/street-tags.webp: 8 x 4 tags, then the throw-ups' outlines
# and, below them, their fills.  python assets/facades/street-tags.py public/street-tags.webp
import os
S = os.path.dirname(os.path.abspath(__file__)); out = sys.argv[1]
W, H = 2048, 1024
G = np.zeros((H, W), np.float32); B = np.zeros((H, W), np.float32)
def cells(img, cols, rows):
    a = np.asarray(img.convert('RGB')).astype(np.float32)
    h, w, _ = a.shape
    for r in range(rows):
        for c in range(cols):
            yield a[int(r * h / rows):int((r + 1) * h / rows), int(c * w / cols):int((c + 1) * w / cols)]
def fit(mask_for_box, layers, tw, th, margin):
    ys, xs = np.where(mask_for_box > .12)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    res = []
    k = min((tw - 2 * margin) / (x1 - x0), (th - 2 * margin) / (y1 - y0))
    nw, nh = max(1, round((x1 - x0) * k)), max(1, round((y1 - y0) * k))
    for layer in layers:
        im = Image.fromarray((np.clip(layer[y0:y1, x0:x1], 0, 1) * 255).astype(np.uint8)).resize((nw, nh), Image.LANCZOS)
        canvas = Image.new('L', (tw, th), 0); canvas.paste(im, ((tw - nw) // 2, (th - nh) // 2))
        res.append(np.asarray(canvas).astype(np.float32) / 255)
    return res
n = 0
for sheet in (1, 2):
    for cell in cells(Image.open(f'{S}/street-tags-{sheet}.webp'), 4, 4):
        ink = np.clip((255 - cell.mean(axis=2)) / 215, 0, 1)
        (g,) = fit(ink, [ink], 256, 128, 5)
        x, y = (n % 8) * 256, (n // 8) * 128
        G[y:y + 128, x:x + 256] = g; n += 1
n = 0
for i, cell in enumerate(cells(Image.open(f'{S}/street-tags-3.webp'), 2, 3)):
    if i == 2: continue  # reads as a rude word
    r, g, b = cell[..., 0], cell[..., 1], cell[..., 2]
    fill = np.clip((r - np.maximum(g, b)) / 190, 0, 1); line = np.clip((255 - r) / 225, 0, 1)
    gg, bb = fit(np.maximum(fill, line), [line, fill], 512, 256, 8)
    for slot in ([n] if n < 5 else []):
        x, y = (slot % 3) * 512, 512 + (slot // 3) * 256
        G[y:y + 256, x:x + 512] = gg; B[y:y + 256, x:x + 512] = bb
    n += 1
# the sixth throw-up cell repeats the first
G[768:1024, 1024:1536] = G[512:768, 0:512]; B[768:1024, 1024:1536] = B[512:768, 0:512]
tall = np.concatenate([G[:512], G[512:], B[512:]], axis=0)
Image.fromarray((tall * 255).astype(np.uint8)).save(out, quality=82, method=6)
