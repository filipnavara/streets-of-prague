"""Build the north portal of Žižkovský tunel, at the end of Thámova in Karlín.

Run with the pipeline Python from the repository root:

    uv run --project pipeline python assets/zizkov-portal/build.py

It writes public/zizkov-portal.glb. Metres in the portal's own frame: X along the face
(east-north-east, to the left seen from Thámova), Y out of the face towards the street, Z up from the
forecourt at the foot of the arch. src/customLandmark.ts puts the origin on the map.

The shape: a white rendered headwall up to the railway on Vítkov, a round granite arch
of rusticated voussoirs with a keystone, a short barrel-vaulted tube behind it that
darkens inwards, a funnel of rendered side walls with a dark plinth out to two cream
piers, a coping and a steel railing on top, and ivy on the wall either side.
Sizes from IPR's photo mesh (the face's foot and top, the headwall's width) and from
the reference photograph listed in assets/SOURCES.md (the arch, the funnel, the piers).
"""

import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline"))
from landmark_geometry import Building  # noqa: E402

# The arch: half the opening, the height of its upright sides, the ring's depth.
R, SPRING, RING = 1.95, 0.8, 0.62
RO = R + RING
VOUSSOIRS = 15  # the keystone in the middle
KEY_TOP = R + SPRING + 0.95
# The faces stand a little in front of the game's own wall at the step (Y = 0).
WALL, PROUD = 0.06, 0.14
HALF = 3.3  # the headwall between the side walls
TOP = 13.45  # the top of the game's wall here (199.85 m) over the forecourt (186.41 m)
COPING = 0.25
SIDE_TOP, PLINTH = 5.0, 0.35
PIER = (4.6, 5.5, 5.6, 6.5)  # inner and outer X, front and back Y
PIER_TOP = 5.4
# The face the game draws here, from the map (the step line's foot and top over the
# forecourt, along X): its forecourt level, a little higher on the right seen from Thámova.
FACE = np.array([(-16.2, -0.24, 11.28), (-14.3, -0.21, 12.79), (-12.4, -0.13, 13.56), (-10.5, -0.05, 13.73),
                 (-8.5, -0.01, 13.65), (-6.6, -0.02, 13.49), (-4.7, -0.04, 13.36), (-2.8, -0.04, 13.29), (-0.9, -0.02, 13.22),
                 (1.0, 0.02, 13.12), (2.9, 0.13, 12.97), (4.8, 0.37, 12.76), (6.8, 0.72, 12.59), (8.7, 1.21, 12.56),
                 (10.6, 1.86, 12.6), (12.5, 2.45, 12.54), (14.4, 2.73, 11.66), (16.3, 2.77, 9.10)])
EDGE = 16.1  # the face's ends
RUBBLE = (2.2, 3.4)  # the rubble walling under the ivy beyond the piers, how high
TUBE, TUBE_STEP = 40.0, 2.0
# The tunnel's floor in the game: 0.08 m over the forecourt at the face, then up 8.1 %.
FLOOR, SLOPE = 0.08, 0.081
RAIL = (12.0, 1.1, 1.6)  # half its length, height, post spacing
SIGNS_AT = (-5.75, 6.6)  # the pole by the right-hand pier (seen from Thámova)
FONT = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"


def foot(x):
    return float(np.interp(x, FACE[:, 0], FACE[:, 1]))


def crest(x):
    return float(np.interp(x, FACE[:, 0], FACE[:, 2]))


def tile(base, noise=6, seed=1, size=128, blotch=0):
    rng = np.random.default_rng(seed)
    a = np.array(base, float)[None, None, :] + rng.normal(0, noise, (size, size, 1))
    if blotch:
        b = Image.fromarray(rng.normal(0, 1, (size // 8, size // 8)).astype(np.float32)).resize((size, size), Image.BICUBIC)
        a += np.asarray(b)[:, :, None] * blotch
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def granite(seed):
    # Rock-faced granite: a speckled grey, lighter in the middle of the block, darker at its edges.
    im = np.asarray(tile((150, 148, 142), 14, seed, 128, 10), float)
    y, x = np.mgrid[0:128, 0:128] / 127
    edge = np.minimum.reduce([x, 1 - x, y, 1 - y])
    im *= (0.72 + 0.28 * np.clip(edge / 0.12, 0, 1))[:, :, None]
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))


def ivy(seed):
    rng = np.random.default_rng(seed)
    im = Image.new("RGB", (256, 256), (38, 58, 30))
    d = ImageDraw.Draw(im)
    for _ in range(1400):
        x, y, r = rng.uniform(-8, 264), rng.uniform(-8, 264), rng.uniform(3, 9)
        g = rng.uniform(0.6, 1.25)
        d.ellipse((x - r, y - r * 0.8, x + r, y + r * 0.8), fill=tuple(int(c * g) for c in (62, 98, 44)))
    return im.filter(ImageFilter.GaussianBlur(0.6))


def rubble(seed):
    # Rough stone walling: irregular grey-brown stones in dark mortar.
    rng = np.random.default_rng(seed)
    im = Image.new("RGB", (256, 256), (58, 55, 50))
    d = ImageDraw.Draw(im)
    for y in range(-10, 266, 22):
        x = rng.uniform(-30, 0)
        while x < 266:
            w, h = rng.uniform(26, 52), rng.uniform(16, 24)
            c = rng.uniform(0.7, 1.15)
            d.rounded_rectangle((x, y + rng.uniform(-3, 3), x + w, y + h), radius=6,
                                fill=tuple(int(v * c) for v in (118, 112, 102)))
            x += w + rng.uniform(3, 6)
    return im.filter(ImageFilter.GaussianBlur(0.7))


def font(size):
    from PIL import ImageFont
    try:
        return ImageFont.truetype(FONT, size)
    except OSError:  # not on this machine: Pillow's own, which looks a little different
        return ImageFont.load_default(size)


def sign_limit():
    # The height limit over the arch: a white disc, red ring, "2,7 m".
    im = Image.new("RGB", (128, 128), (235, 235, 232))
    d = ImageDraw.Draw(im)
    d.ellipse((2, 2, 125, 125), fill=(200, 30, 36))
    d.ellipse((17, 17, 110, 110), fill=(240, 240, 238))
    d.polygon([(64, 22), (56, 34), (72, 34)], fill=(20, 20, 20))
    d.polygon([(64, 106), (56, 94), (72, 94)], fill=(20, 20, 20))
    d.text((64, 64), "2,7 m", font=font(26), fill=(20, 20, 20), anchor="mm")
    return im


def sign_zone():
    # The pedestrian zone sign: a blue plate, a white field with two walkers in a blue disc.
    blue, white = (22, 80, 160), (245, 245, 245)
    im = Image.new("RGB", (128, 176), blue)
    d = ImageDraw.Draw(im)
    d.rectangle((6, 6, 121, 169), outline=white, width=3)
    d.text((64, 24), "PĚŠÍ ZÓNA", font=font(15), fill=white, anchor="mm")
    d.rectangle((14, 40, 113, 160), fill=white)
    d.ellipse((24, 48, 104, 128), fill=blue)
    for cx, s in ((54, 1.0), (76, 0.75)):  # an adult and a child
        d.ellipse((cx - 6 * s, 62, cx + 6 * s, 62 + 12 * s), fill=white)
        d.line((cx, 76, cx, 100), fill=white, width=int(8 * s))
        d.line((cx, 100, cx - 9 * s, 120), fill=white, width=int(6 * s))
        d.line((cx, 100, cx + 9 * s, 120), fill=white, width=int(6 * s))
        d.line((cx - 10 * s, 92, cx + 10 * s, 84), fill=white, width=int(5 * s))
    d.ellipse((50, 140, 62, 152), outline=blue, width=2)
    d.ellipse((68, 140, 80, 152), outline=blue, width=2)
    d.line((56, 146, 64, 138, 74, 146), fill=blue, width=2)
    return im


def sign_name():
    blue, white = (22, 80, 160), (245, 245, 245)
    im = Image.new("RGB", (176, 112), blue)
    d = ImageDraw.Draw(im)
    d.rectangle((4, 4, 171, 107), outline=white, width=3)
    d.text((88, 30), "ŽIŽKOVSKÝ", font=font(22), fill=white, anchor="mm")
    d.text((88, 56), "TUNEL", font=font(22), fill=white, anchor="mm")
    d.text((88, 85), "Délka 303 m", font=font(17), fill=white, anchor="mm")
    return im


class Atlas:
    def __init__(self):
        self.image = Image.new("RGB", (1024, 1024), (200, 200, 196))
        self.tiles, self.cursor = {}, [4, 4, 0]
        panels = {
            "render": tile((224, 224, 218), 4, 2, 192, 5),
            "pier": tile((226, 214, 190), 4, 3, 128, 5),
            "plinth": tile((74, 74, 76), 5, 4, 128, 4),
            "coping": tile((168, 166, 160), 6, 5, 128, 6),
            "ivy": ivy(6),
            "rubble": rubble(8),
            "limit": sign_limit(),
            "zone": sign_zone(),
            "name": sign_name(),
            "vault": tile((176, 176, 170), 5, 7, 128, 6),
        }
        for k in range(VOUSSOIRS + 2):
            panels[f"granite{k}"] = granite(10 + k)
        for name, panel in sorted(panels.items(), key=lambda p: -p[1].height):
            self.add(name, panel)
        swatches = {"steel": (52, 55, 58), "joint": (92, 90, 86)}
        # The tube darkens inwards, a step at a time: no light reaches far in from the mouth.
        for k in range(int(TUBE / TUBE_STEP)):
            swatches[f"tube{k}"] = (int(150 * 0.62 ** (k + 1)),) * 3
        swatches["black"] = (4, 4, 4)
        for name, color in swatches.items():
            self.add(name, Image.new("RGB", (12, 12), color))

    def add(self, name, im):
        x, y, row = self.cursor
        w, h = im.size
        if x + w + 4 > self.image.width:
            x, y, row = 4, y + row + 8, 0
        if y + h + 4 > self.image.height:
            raise ValueError(f"{name} exceeds the atlas")
        a = np.pad(np.asarray(im), ((4, 4), (4, 4), (0, 0)), mode="edge")
        self.image.paste(Image.fromarray(a), (x - 4, y - 4))
        self.tiles[name] = np.array([x + 0.5, y + 0.5, w - 1, h - 1])
        self.cursor = [x + w + 8, y, max(row, h)]

    def uv(self, name, uv):
        x, y, w, h = self.tiles[name]
        return (x + w * uv[0]) / 1024, (y + h * uv[1]) / 1024


def P(x, y, z):
    return np.array([x, y, z], float)


def face(m, pts, mat, want, reps=(1, 1), plane=None, uv=None):
    """A planar face turned to look along `want` (a direction, or a callable of its middle).
    A quad's texture repeats reps times each way, by splitting it."""
    pts = [np.asarray(p, float) for p in pts]
    n = np.cross(pts[1] - pts[0], pts[2] - pts[0])
    w = want(np.mean(pts, 0)) if callable(want) else np.asarray(want, float)
    if np.dot(n, w) < 0:
        pts = pts[::-1]
        uv = uv[::-1] if uv is not None else None
    if uv is not None:
        m.face(pts, mat, uv=uv)
        return
    if plane:  # texture laid flat over a rectangle of the face (x0, x1, z0, z1), not per piece
        x0, x1, z0, z1 = plane
        m.face(pts, mat, uv=[((p[0] - x0) / (x1 - x0), (z1 - p[2]) / (z1 - z0)) for p in pts])
        return
    if len(pts) != 4 or reps == (1, 1):
        m.face(pts, mat, uv=None if len(pts) == 4 else [(0.5, 0.5)] * len(pts))
        return
    a, b, c, d = pts
    nu, nv = reps
    def at(s, t):
        return a + (b - a) * s + (d - a) * t + (c - b - d + a) * s * t
    for i in range(nu):
        for j in range(nv):
            s0, s1, t0, t1 = i / nu, (i + 1) / nu, j / nv, (j + 1) / nv
            m.face([at(s0, t0), at(s1, t0), at(s1, t1), at(s0, t1)], mat)


OUT_Y, UP = (0, 1, 0), (0, 0, 1)


def box(m, x0, x1, y0, y1, z0, z1, mat, top=True, bottom=False):
    mid = P((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    c = [P(x0, y0, z0), P(x1, y0, z0), P(x1, y1, z0), P(x0, y1, z0)]
    u = [p + (0, 0, z1 - z0) for p in c]
    out = lambda q: q - mid  # noqa: E731
    for i in range(4):
        j = (i + 1) % 4
        face(m, [c[i], c[j], u[j], u[i]], mat, out)
    if top:
        face(m, u, mat, UP)
    if bottom:
        face(m, c, mat, (0, 0, -1))


def arch(theta, r):
    return np.array([r * math.cos(theta), SPRING + r * math.sin(theta)])


def axis_at(q):
    # Towards the arch's axis: faces inside the tube look that way.
    return np.array([0.0, q[1], SPRING if q[2] > SPRING else q[2]]) - q


def headwall(m):
    # The wall round the ring's outside: a fan from the arch's centre out to the rectangle.
    corner = math.atan2(TOP - SPRING, HALF)
    angles = sorted(set(np.linspace(0, math.pi, 49).tolist()) | {corner, math.pi - corner})
    def boundary(t):
        c, s = math.cos(t), math.sin(t)
        k = min(HALF / abs(c) if abs(c) > 1e-9 else 1e9, (TOP - SPRING) / s if s > 1e-9 else 1e9)
        return np.array([c * k, SPRING + s * k])
    for t0, t1 in zip(angles, angles[1:]):
        a0, a1 = arch(t0, RO - 0.02), arch(t1, RO - 0.02)
        b0, b1 = boundary(t0), boundary(t1)
        face(m, [P(a0[0], WALL, a0[1]), P(b0[0], WALL, b0[1]), P(b1[0], WALL, b1[1]), P(a1[0], WALL, a1[1])], "render", OUT_Y,
             plane=(-HALF, HALF, 0, TOP))
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (RO - 0.02), sx * HALF))
        face(m, [P(x0, WALL, 0), P(x1, WALL, 0), P(x1, WALL, SPRING), P(x0, WALL, SPRING)], "render", OUT_Y,
             plane=(-HALF, HALF, 0, TOP))
        # The dark plinth along the foot, either side of the arch.
        x0, x1 = sorted((sx * RO, sx * HALF))
        box(m, x0, x1, WALL, WALL + 0.03, 0, PLINTH, "plinth")
    # Coping over the top, and the railing on it.
    box(m, -HALF - 0.15, HALF + 0.15, -0.5, WALL + 0.12, TOP, TOP + COPING, "coping", bottom=True)
    railing(m)


def bar(m, a, b, w, mat):
    # A square bar from a to b, w thick.
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    side = np.cross(d, (0, 0, 1)) if abs(d[2]) < 0.9 else np.array([1.0, 0, 0])
    side = side / np.linalg.norm(side) * w / 2
    up = np.cross(side / np.linalg.norm(side), d) * w / 2
    c = [side + up, -side + up, -side - up, side - up]
    mid = (a + b) / 2
    for i in range(4):
        j = (i + 1) % 4
        face(m, [a + c[i], a + c[j], b + c[j], b + c[i]], mat, lambda q: q - mid - np.dot(q - mid, d) * d)


def railing(m):
    # Along the wall's top: on the coping over the headwall, on the face's own top beside it.
    half, h, gap = RAIL
    n = round(2 * half / gap)
    xs = np.linspace(-half, half, n + 1)
    base = [TOP + COPING if abs(x) < HALF + 0.15 else crest(x) for x in xs]
    y = -0.1
    for x, z in zip(xs, base):
        bar(m, (x, y, z - 0.3), (x, y, z + h), 0.06, "steel")
    for k in range(n):
        for zr in (h * 0.5, h - 0.03):
            bar(m, (xs[k], y, base[k] + zr), (xs[k + 1], y, base[k + 1] + zr), 0.05, "steel")


def tiled(m, mat, x0, x1, lo, hi, y, tilesize=2.0):
    """Fill the face plane at y between x0 and x1, from lo(x) to hi(x) (straight between
    the two ends), in squares of the texture tilesize across, so it repeats at its scale."""
    za, zb, ta, tb = lo(x0), lo(x1), hi(x0), hi(x1)
    if max(ta - za, tb - zb) <= 0.01:
        return
    xb = tilesize * math.floor(min(x0, x1) / tilesize + 1e-9)
    k0, k1 = math.floor(min(za, zb) / tilesize), math.ceil(max(ta, tb) / tilesize)
    for k in range(k0, k1):
        c0, c1 = k * tilesize, (k + 1) * tilesize
        q = [(x0, max(za, c0)), (x1, max(zb, c0)), (x1, min(tb, c1)), (x0, min(ta, c1))]
        if q[3][1] - q[0][1] <= 0.005 and q[2][1] - q[1][1] <= 0.005:
            continue
        q[3] = (x0, max(q[3][1], q[0][1]))
        q[2] = (x1, max(q[2][1], q[1][1]))
        uv = [((x - xb) / tilesize, (c1 - z) / tilesize) for x, z in q]
        face(m, [P(x, y, z) for x, z in q], mat, OUT_Y, uv=uv)


def wavy(rng, n, lo, hi, smooth=4, strands=0.12):
    # An uneven edge: smoothed noise between lo and hi, with the odd longer strand.
    k = np.ones(smooth) / smooth
    v = np.convolve(rng.uniform(0, 1, n + smooth - 1), k, mode="valid")
    v = (v - v.min()) / max(np.ptp(v), 1e-9)
    v = lo + (hi - lo) * v
    long = rng.uniform(0, 1, n) < strands
    v[long] += rng.uniform(0.3, 0.8, long.sum())
    return v


def greenery(m):
    # Ivy over the face either side of the headwall, ragged at its edges and spilling
    # over the top; under it, beyond the piers, the rubble walling it grows on.
    rng = np.random.default_rng(21)
    for sx in (-1, 1):
        xs = np.unique(np.concatenate(([HALF], np.arange(3.5, EDGE, 0.5), [EDGE]))) * sx
        spill = wavy(rng, len(xs), 0.05, 0.35, strands=0)
        tops = [crest(x) + e for x, e in zip(xs, spill)]
        near, far = wavy(rng, len(xs), 0.2, 0.9), wavy(rng, len(xs), *RUBBLE, smooth=6, strands=0)
        lows = [SIDE_TOP - a if abs(x) < PIER[1] + 0.2 else foot(x) + b for x, a, b in zip(xs, near, far)]
        for i in range(len(xs) - 1):
            x0, x1 = xs[i], xs[i + 1]
            lo = lambda x, a=lows[i], b=lows[i + 1], x0=x0, x1=x1: a + (b - a) * (x - x0) / (x1 - x0)  # noqa: E731
            hi = lambda x, a=tops[i], b=tops[i + 1], x0=x0, x1=x1: a + (b - a) * (x - x0) / (x1 - x0)  # noqa: E731
            tiled(m, "ivy", x0, x1, lo, hi, WALL + 0.03, 2.5)
            if abs(x0) >= PIER[1] + 0.2 and abs(x1) >= PIER[1] + 0.2:
                tiled(m, "rubble", x0, x1, lambda x: foot(x) - 0.2, lambda x, lo=lo: lo(x) + 0.1, WALL + 0.02, 1.5)
    # Ivy hanging over the side walls into the forecourt, and over their tops.
    x0, _, y0, _ = PIER
    for sx in (-1, 1):
        A, B = np.array([sx * HALF, WALL]), np.array([sx * x0, y0 + 0.45])
        d = B - A
        length = np.linalg.norm(d)
        inward = np.array([-d[1], d[0]]) / length
        if np.dot(inward, -A) < 0:
            inward = -inward
        ts = np.linspace(0, 1, max(2, round(length / 0.4)) + 1)
        hang = list(SIDE_TOP - wavy(rng, len(ts), 0.3, 1.1))
        hang[0] = SIDE_TOP - 0.6  # where it meets the ivy on the face
        for i in range(len(ts) - 1):
            pa, pb = A + d * ts[i] + inward * 0.04, A + d * ts[i + 1] + inward * 0.04
            za, zb = hang[i], hang[i + 1]
            top = SIDE_TOP + 0.18
            sa, sb = ts[i] * length / 2.5, ts[i + 1] * length / 2.5
            base = math.floor(sa)
            sb = min(sb, base + 1.0)  # one tile at most: past it the atlas holds another texture
            face(m, [P(*pa, za), P(*pb, zb), P(*pb, top), P(*pa, top)], "ivy", (*inward, 0),
                 uv=[(sa - base, (top - za) / 2.5), (sb - base, (top - zb) / 2.5), (sb - base, 0), (sa - base, 0)])
            qa, qb = pa - inward * 0.48, pb - inward * 0.48
            face(m, [P(*pa, top), P(*pb, top), P(*qb, top), P(*qa, top)], "ivy", UP,
                 uv=[(sa - base, 0), (sb - base, 0), (sb - base, 0.2), (sa - base, 0.2)])


def signs(m):
    # The height limit over the arch, right of the keystone seen from Thámova.
    cx, cz, r = -0.85, 3.55, 0.27
    ring_pts = [(cx + r * math.cos(a), cz + r * math.sin(a)) for a in np.linspace(0, math.tau, 21)[:-1]]
    face(m, [P(x, WALL + 0.015, z) for x, z in ring_pts], "limit", OUT_Y,
         uv=[(0.5 - (x - cx) / (2 * r), 0.5 - (z - cz) / (2 * r)) for x, z in ring_pts])
    # The pole by the right-hand pier with the pedestrian zone sign and the tunnel's name.
    px, py = SIGNS_AT
    bar(m, (px, py, 0), (px, py, 3.95), 0.06, "steel")
    for mat, w, z0, z1 in (("zone", 0.56, 3.0, 3.77), ("name", 0.56, 2.56, 2.92)):
        y = py + 0.05
        corners = [P(px - w / 2, y, z0), P(px + w / 2, y, z0), P(px + w / 2, y, z1), P(px - w / 2, y, z1)]
        face(m, corners, mat, OUT_Y, uv=[(1, 1), (0, 1), (0, 0), (1, 0)])
        face(m, [c - (0, 0.01, 0) for c in corners], "steel", (0, -1, 0))


def ring(m):
    # Rock-faced voussoirs proud of the wall, a little apart, with the joints dark behind them.
    gap = 0.012
    for k in range(VOUSSOIRS):
        t0 = math.pi * k / VOUSSOIRS + gap
        t1 = math.pi * (k + 1) / VOUSSOIRS - gap
        key = k == VOUSSOIRS // 2
        i0, i1 = arch(t0, R), arch(t1, R)
        if key:
            o0, o1 = np.array([i0[0], KEY_TOP]), np.array([i1[0], KEY_TOP])
        else:
            o0, o1 = arch(t0, RO), arch(t1, RO)
        mat = f"granite{k}"
        y = PROUD + (0.05 if key else 0)
        mid = (i0 + i1 + o0 + o1) / 4
        face(m, [P(i0[0], y, i0[1]), P(i1[0], y, i1[1]), P(o1[0], y, o1[1]), P(o0[0], y, o0[1])], mat, OUT_Y)
        # Intrados into the hill (towards the axis), extrados, and the joints' sides.
        face(m, [P(i0[0], y, i0[1]), P(i1[0], y, i1[1]), P(i1[0], -0.5, i1[1]), P(i0[0], -0.5, i0[1])], mat, axis_at)
        face(m, [P(o0[0], y, o0[1]), P(o1[0], y, o1[1]), P(o1[0], WALL, o1[1]), P(o0[0], WALL, o0[1])], mat,
             lambda q: q - P(0, q[1], SPRING))
        for a, b in ((i0, o0), (i1, o1)):
            face(m, [P(a[0], y, a[1]), P(b[0], y, b[1]), P(b[0], WALL, b[1]), P(a[0], WALL, a[1])], mat,
                 lambda q, mid=mid: q - P(mid[0], q[1], mid[1]))
    # Behind the joints.
    for k in range(48):
        t0, t1 = math.pi * k / 48, math.pi * (k + 1) / 48
        a0, a1, b0, b1 = arch(t0, R), arch(t1, R), arch(t0, RO), arch(t1, RO)
        y = WALL + 0.02
        face(m, [P(a0[0], y, a0[1]), P(b0[0], y, b0[1]), P(b1[0], y, b1[1]), P(a1[0], y, a1[1])], "joint", OUT_Y)
    # And under them, in the arch's soffit.
    for k in range(48):
        t0, t1 = math.pi * k / 48, math.pi * (k + 1) / 48
        a0, a1 = arch(t0, R + 0.015), arch(t1, R + 0.015)
        face(m, [P(a0[0], PROUD, a0[1]), P(a1[0], PROUD, a1[1]), P(a1[0], -0.5, a1[1]), P(a0[0], -0.5, a0[1])], "joint", axis_at)
    # The jambs: one tall block each side, from the forecourt to the springing.
    for sx, k in ((-1, VOUSSOIRS), (1, VOUSSOIRS + 1)):
        x0, x1 = sorted((sx * R, sx * RO))
        box(m, x0, x1, -0.5, PROUD, 0, SPRING - 0.01, f"granite{k}")


def tube(m):
    # The barrel vault inside, facing in, darker every TUBE_STEP metres.
    sides = 24
    prof = [np.array([R, 0.0]), np.array([R, SPRING])]
    prof += [arch(math.pi * i / sides, R) for i in range(1, sides)]
    prof += [np.array([-R, SPRING]), np.array([-R, 0.0])]
    y, k = -0.5, 0
    while y > -TUBE + 1e-9:
        y1 = max(-TUBE, y - TUBE_STEP)
        mat = "vault" if k == 0 else f"tube{k - 1}"
        z0, z1 = FLOOR - y * SLOPE, FLOOR - y1 * SLOPE
        # The floor too, just over the game's own: a lit floor running into a black tube.
        face(m, [P(-R, y, z0 + 0.02), P(R, y, z0 + 0.02), P(R, y1, z1 + 0.02), P(-R, y1, z1 + 0.02)], mat, UP)
        for a, b in zip(prof, prof[1:]):
            face(m, [P(a[0], y, a[1] + z0), P(b[0], y, b[1] + z0), P(b[0], y1, b[1] + z1), P(a[0], y1, a[1] + z1)], mat,
                 lambda q: np.array([0.0, 0.0, SPRING + 0.5 * (z0 + z1) if q[2] > SPRING + 0.5 * (z0 + z1) else q[2]]) - q * (1, 0, 1))
        y, k = y1, k + 1
    # A black end: no daylight from the far end of a tube that stops in the hill.
    z = FLOOR + TUBE * SLOPE
    face(m, [P(p[0], -TUBE, p[1] + z) for p in prof], "black", OUT_Y)


def funnel(m):
    # Rendered side walls splaying out from the headwall to the piers, with their plinth.
    x0, x1, y0, y1 = PIER
    for sx in (-1, 1):
        A, B = np.array([sx * HALF, WALL]), np.array([sx * x0, y0 + 0.45])
        d = B - A
        inward = np.array([-d[1], d[0]]) / np.linalg.norm(d)
        if np.dot(inward, -A) < 0:  # towards the forecourt's middle
            inward = -inward
        win = (*inward, 0)
        face(m, [P(*A, PLINTH), P(*B, PLINTH), P(*B, SIDE_TOP), P(*A, SIDE_TOP)], "render", win, reps=(2, 2))
        q = inward * 0.03
        face(m, [P(*(A + q), 0), P(*(B + q), 0), P(*(B + q), PLINTH), P(*(A + q), PLINTH)], "plinth", win, reps=(3, 1))
        for E in (A, B):  # the plinth's ends
            face(m, [P(*E, 0), P(*(E + q), 0), P(*(E + q), PLINTH), P(*E, PLINTH)], "plinth", (*d, 0) if E is B else (*-d, 0))
        back = inward * -0.4
        face(m, [P(*(A + back), 0), P(*(B + back), 0), P(*(B + back), SIDE_TOP), P(*(A + back), SIDE_TOP)], "render", (*-inward, 0), reps=(2, 2))
        face(m, [P(*A, SIDE_TOP), P(*B, SIDE_TOP), P(*(B + back), SIDE_TOP), P(*(A + back), SIDE_TOP)], "coping", UP)
        # The pier.
        px0, px1 = sorted((sx * x0, sx * x1))
        box(m, px0, px1, y0, y1, 0, PIER_TOP, "pier")
        box(m, px0 - 0.06, px1 + 0.06, y0 - 0.06, y1 + 0.06, PIER_TOP, PIER_TOP + 0.12, "coping", bottom=True)
        box(m, px0 - 0.02, px1 + 0.02, y0 - 0.02, y1 + 0.02, 0, PLINTH, "plinth")


def main():
    m = Building(Atlas())
    headwall(m)
    ring(m)
    tube(m)
    funnel(m)
    greenery(m)
    signs(m)
    m.save(ROOT / "public" / "zizkov-portal.glb", "Žižkovský_tunel_north_portal",
           "Streets of Prague; modelled from IPR Praha's photo mesh (CC BY 4.0) and a reference photograph")


if __name__ == "__main__":
    main()
