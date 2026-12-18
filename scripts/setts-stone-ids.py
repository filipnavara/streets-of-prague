"""Give each stone of the setts scan (public/street-setts.webp) its own random number,
in the alpha channel (128 to 255; 0 to 100 in the joints), so that what lies on the setts can wear stone by stone: paint on
a crossing flakes off one sett and stays on the next (pPaint in src/webgpu.ts).

The scan is laid in rows, 15 of them down the texture, a little wavy; the joints are
sometimes dark and sometimes light sand, so they are found as lines of strong change: the
joints between the rows in the stones' reflectance, in bands down the texture, then,
along each row, the joints between its stones where the scan's normals tilt most. The texture tiles, and a stone
across its edge keeps one number.

Run from pipeline/ (for numpy and scipy):
  uv run python ../scripts/setts-stone-ids.py ../public/street-setts.webp [preview.png]
It rewrites the file in place, keeping its colour channels (run it on the scan without
an alpha channel, after the scan is replaced); a preview colours each stone.
"""
import sys

import numpy as np
from PIL import Image
from scipy import ndimage, signal

ROWS = 15  # rows of stones down the texture
BAND = 128  # px: the width of the bands the row joints are found in
STONE_MIN = 40  # px: no stone is narrower than this
# Of the strongest joint along a row, how strong a line must be to count as a joint (weaker
# ones are veins and pits in the stone).
JOINT_SHARE = 0.2

path = sys.argv[1]
rgba = np.array(Image.open(path).convert('RGBA'))
r = rgba[..., 0].astype(np.float32) / 255
n = r.shape[0]
soft = ndimage.gaussian_filter(r, 1.2, mode='wrap')
gy = np.abs(ndimage.sobel(soft, axis=0, mode='wrap'))
# (Along a row the stones' edges show best in the scan's normals: how far the surface tilts.)
tilt = np.abs(rgba[..., 1].astype(np.float32) / 255 - 0.5) + np.abs(rgba[..., 2].astype(np.float32) / 255 - 0.5)


def peaks(profile, distance, count=None, share=0.0):
    """Positions of the strongest lines in a profile that wraps round."""
    p3 = ndimage.gaussian_filter1d(np.tile(profile, 3), 1.2)
    found, props = signal.find_peaks(p3, distance=distance, prominence=0.005)
    keep = [(int(f) - n, props['prominences'][i]) for i, f in enumerate(found) if n <= f < 2 * n]
    if share:
        top = max(k[1] for k in keep)
        keep = [k for k in keep if k[1] >= share * top]
    if count is not None:
        keep = sorted(keep, key=lambda k: -k[1])[:count]
    return np.array(sorted(k[0] for k in keep))


# Joints between the rows, per band, matched band to band by nearness.
centres = np.arange(BAND // 2, n, BAND)
joints = []
for c in centres:
    j = peaks(gy[:, c - BAND // 2:c + BAND // 2].mean(axis=1), 45, ROWS)
    if len(j) != ROWS:
        sys.exit(f'band at x={c}: {len(j)} row joints, not {ROWS}')
    if joints:
        prev = joints[-1]
        shift = min(range(ROWS), key=lambda s: np.abs(((np.roll(j, -s) - prev + n / 2) % n) - n / 2).sum())
        j = np.roll(j, -shift)
        j = prev + ((j - prev + n / 2) % n) - n / 2  # unwrapped next to the band before
    joints.append(j.astype(np.float64))
joints = np.array(joints)  # [band, row]
# (Round the texture: the first band's joints after the last band's.)
last, first = joints[-1], joints[0]
wrap = min(range(ROWS), key=lambda s: np.abs(((np.roll(first, -s) - last + n / 2) % n) - n / 2).sum())
first_next = last + ((np.roll(first, -wrap) - last + n / 2) % n) - n / 2
xs = np.concatenate([centres, [centres[0] + n]])
table = np.vstack([joints, first_next])
x = np.arange(n)
xq = np.where(x < centres[0], x + n, x)
row_y = np.array([np.interp(xq, xs, table[:, k]) for k in range(ROWS)])  # [row, x], unwrapped

# Which row each pixel is in: how many row joints lie above it.
yy = np.arange(n)[:, None].astype(np.float64)
rel = (yy - row_y[0][None, :]) % n
tops = (row_y - row_y[0][None, :]) % n  # [row, x]
row = (rel[None, :, :] >= tops[:, None, :]).sum(axis=0) - 1  # [y, x]

# Joints between the stones along each row, from the middle of the row.
stone = np.zeros((n, n), dtype=np.int32)
count = 0
for k in range(ROWS):
    inside = row == k
    top = (yy - row_y[k][None, :]) % n
    height = (row_y[(k + 1) % ROWS] - row_y[k]) % n
    middle = inside & (top > height[None, :] * 0.25) & (top < height[None, :] * 0.75)
    profile = (tilt * middle).sum(axis=0) / np.maximum(middle.sum(axis=0), 1)
    cuts = peaks(profile, STONE_MIN, share=JOINT_SHARE)
    seg = np.searchsorted(cuts, x, side='right') % len(cuts)  # before the first cut: the last stone
    stone[inside] = (count + seg[None, :].repeat(n, 0))[inside]
    count += len(cuts)

rng = np.random.default_rng(7)
# (Kept to the upper half, 128 to 255: an image with nearly transparent pixels can lose its
# colours' precision on the way to the GPU, if the browser holds it premultiplied.)
value = rng.integers(128, 256, size=count, dtype=np.uint8)
# The joints, for what lies on the setts (paint) to keep out of: alpha rising from 0 on the
# stones' borders to 100 at JOINT_HALF from them (a pixel is 2.4 mm), so that the shader can
# make them as wide as it likes up to some 3 cm, varying along them.
border = np.zeros((n, n), dtype=bool)
for axis in (0, 1):
    border |= stone != np.roll(stone, 1, axis=axis)
tiled = np.tile(~border, (3, 3))
near = ndimage.distance_transform_edt(tiled)[n:2 * n, n:2 * n]
JOINT_HALF = 6  # px
rgba[..., 3] = np.where(near < JOINT_HALF, np.round(near / JOINT_HALF * 100), value[stone]).astype(np.uint8)
Image.fromarray(rgba, 'RGBA').save(path, 'WEBP', quality=92, alpha_quality=100, method=6)
print(f'{count} stones in {ROWS} rows in {path}')
if len(sys.argv) > 2:
    colour = rng.integers(40, 256, size=(count, 3), dtype=np.uint8)
    shade = (0.55 + 0.45 * r)[..., None]
    Image.fromarray((colour[stone] * shade).astype(np.uint8)).save(sys.argv[2])
