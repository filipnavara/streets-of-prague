"""Build the Pražský Semmering's lower (south-east) viaduct in Hlubočepy.

Run with the pipeline Python from the repository root:

    uv run --project pipeline python assets/semmering-viaduct/build.py

It writes public/semmering-viaduct.glb. Metres in the viaduct's own frame: X along it
(east, from Smíchov's side towards Žvahov's), Y to its left (north), Z up from 200 m above
sea level. src/customLandmark.ts puts the origin on the map (placement.json).

The viaduct (1870–1872, Buštěhradská dráha) is stone: three arches west of a steel span
over Hlubočepská and four east of it, on piers with buttresses that rise past the deck as
pillars, an impost band where each arch springs, a cornice under the parapet. The span
between the two big piers was a wrought-iron lattice girder, replaced with steel in
2018–2019. The game draws the deck itself (a level of the map, its parapet and the
railway on it); this is everything under the deck's edge.

Plan, heights and the piers from IPR Praha's 3D model of bridges (mosty_shp, building
1000181, CC BY 4.0), which flattens each arch to its crown: the arches here are round
(the reference photograph in assets/SOURCES.md), under IPR's crowns. The deck's height,
its outline and the ground under it are the map's (praha, built 4 December 2026), so the
model meets them: re-measure them if the deck moves (see `DECK`).
"""

import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline"))
from landmark_geometry import Building  # noqa: E402

BASE = 200.0  # Z = 0 (placement.json's elevation)
# The map's deck (level 2) along the viaduct's middle, every 2 m (u, m a.s.l.).
DECK = np.array([(-86, 226.6), (-84, 226.79), (-82, 227.09), (-80, 227.26), (-78, 227.34), (-74, 227.35), (-70, 227.29),
                 (-60, 227.15), (-50, 227.0), (-40, 226.86), (-30, 226.72), (-20, 226.57), (-10, 226.42), (-6, 226.33),
                 (-2, 226.22), (2, 226.1), (6, 226.05), (12, 226.01), (18, 225.95), (20, 225.95), (22, 226.04),
                 (24, 226.11), (30, 226.04), (38, 225.94), (40, 225.95), (42, 226.29), (44, 226.62), (46, 226.62)])
# The lowest ground the map has beside and under it (u, m a.s.l.).
GROUND = np.array([(-86, 227.0), (-84, 226.4), (-82, 226.0), (-80, 224.5), (-78, 222.9), (-76, 221.3), (-74, 219.6),
                   (-72, 217.8), (-70, 215.4), (-68, 213.1), (-66, 210.8), (-64, 208.5), (-62, 205.5), (-60, 204.2),
                   (-50, 204.6), (-40, 204.4), (-34, 204.0), (-32, 203.4), (-28, 202.5), (-26, 200.9), (-24, 200.2),
                   (-22, 200.9), (-18, 202.8), (-16, 203.7), (-12, 204.4), (-6, 204.6), (0, 205.4), (4, 205.5),
                   (10, 205.1), (22, 205.0), (24, 204.8), (28, 205.7), (30, 206.8), (32, 207.6), (36, 207.9),
                   (38, 210.5), (40, 213.4), (42, 215.1), (46, 215.7)])
# The deck's outline in the map (its two edges, u and v), which the deck's fascia follows.
NORTH = np.array([(-86, 4.1), (-84.73, 4.07), (-59.98, 2.97), (-32.71, 2.08), (-6.89, 0.56), (17.52, 0.52), (41.97, 2.01),
                  (69.59, 6.30)])
SOUTH = np.array([(-86, -2.25), (-85.07, -2.21), (-8.40, -5.15), (8.99, -5.17), (22.17, -4.89), (46.18, -2.52),
                  (71.37, 1.44)])

# Along the viaduct (u): the abutments, arches and piers. IPR's, with the four eastern
# arches evened out (its piers there are 1.9–3.3 m thick, its arches all 9.2–9.7 m).
WEST, EAST = (-85.0, -74.2), (39.7, 44.0)
ARCHES = [(-74.2, -65.1), (-61.3, -52.0), (-47.5, -38.4), (-6.5, 2.8), (5.8, 15.1), (18.1, 27.4), (30.4, 39.7)]
BIG = [(-38.4, -32.1), (-12.7, -6.5)]  # the piers either side of the steel span
GIRDER = (-32.1, -12.7)
CROWN = 222.6  # IPR's (all seven)
BIG_HALF = 4.3  # the big piers' half-width (IPR: 8.6 m across)

OUT = 0.04  # the stone's face, out of the deck's edge
BUTTRESS = 0.32  # how far a pier's buttress stands out of the face
RING = 0.7  # the voussoirs
CELL = 2.0  # one texture repeat, metres


def deck(u):
    return float(np.interp(u, DECK[:, 0], DECK[:, 1])) - BASE


def ground(u):
    return float(np.interp(u, GROUND[:, 0], GROUND[:, 1])) - BASE - 1.2  # into it


def edge(u, side):
    e = NORTH if side > 0 else SOUTH
    return float(np.interp(u, e[:, 0], e[:, 1]))


def middle(u):
    return (edge(u, 1) + edge(u, -1)) / 2


def half(u):
    return (edge(u, 1) - edge(u, -1)) / 2


def arch_of(u):
    for a in ARCHES:
        if a[0] <= u <= a[1]:
            return a
    return None


def springing(a):
    return CROWN - BASE - (a[1] - a[0]) / 2


def intrados(u, a):
    c, r = (a[0] + a[1]) / 2, (a[1] - a[0]) / 2
    return springing(a) + math.sqrt(max(r * r - (u - c) ** 2, 0.0))


def P(u, v, z):
    return np.array([u, v, z], float)


# ---- textures ------------------------------------------------------------------------

def ashlar(seed, size=496, base=(146, 138, 120), courses=4):
    """Squared stone in courses, CELL metres a side: blocks a little different each,
    darker mortar joints, weathering in streaks down the face."""
    rng = np.random.default_rng(seed)
    a = np.zeros((size, size, 3))
    row = size // courses
    for k in range(courses):
        x = -rng.uniform(0, row * 2)
        while x < size:
            w = rng.uniform(1.6, 2.8) * row
            tint = np.array(base) + rng.normal(0, 9) + rng.normal(0, 4, 3)
            y0, x0, x1 = k * row, max(int(x), 0), min(int(x + w), size)
            if x1 <= x0:
                x += w
                continue
            yy, xx = np.mgrid[0:row, 0:x1 - x0]
            # Rock-faced: lighter in the middle of the block, darker towards its edges.
            d = np.minimum.reduce([xx + (x0 - x), x + w - (xx + x0), yy, row - yy]) / row
            a[y0:y0 + row, x0:x1] = tint + np.clip(d * 40, 0, 10)[:, :, None]
            a[y0:y0 + row, x0:min(x0 + 3, x1)] = (96, 92, 84)
            x += w
        a[k * row:k * row + 3] = (96, 92, 84)
    a += rng.normal(0, 6, (size, size, 1))
    streaks = Image.fromarray(rng.normal(0, 1, (8, 48)).astype(np.float32)).resize((size, size), Image.BICUBIC)
    a -= np.clip(np.asarray(streaks), 0, None)[:, :, None] * 16
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))


def voussoir(seed):
    im = np.asarray(ashlar(seed, 128, (160, 152, 134), 1), float)
    im[:, :4] = (100, 96, 88)
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))


def plain(color, noise, seed, size=128):
    rng = np.random.default_rng(seed)
    a = np.array(color, float)[None, None, :] + rng.normal(0, noise, (size, size, 1))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


class Atlas:
    def __init__(self):
        self.image = Image.new("RGB", (1024, 1024), (140, 134, 120))
        self.tiles, self.cursor = {}, [4, 4, 0]
        panels = {
            "ashlar": ashlar(1),
            "lower": ashlar(2, base=(128, 121, 106)),  # the piers' feet, darker with damp and soot
            "coping": plain((168, 162, 148), 7, 3),
            "soffit": plain((118, 108, 96), 8, 4),  # the arches' brick-lined barrels, in shade
            "steel": plain((84, 94, 92), 4, 5),
            "steel_dark": plain((54, 60, 60), 3, 6),
        }
        for k in range(4):
            panels[f"voussoir{k}"] = voussoir(10 + k)
        for name, panel in sorted(panels.items(), key=lambda p: -p[1].height):
            self.add(name, panel)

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
        # A clipped row at a sloping edge can collapse to one point beyond
        # its cell. Keep even this vertex inside the assigned atlas tile.
        u, v = (min(1, max(0, t)) for t in uv)
        return (x + w * u) / 1024, (y + h * v) / 1024


# ---- geometry ------------------------------------------------------------------------

def face(m, pts, mat, want, uv=None):
    """A planar face turned to look along `want` (a direction, or a callable of its middle)."""
    pts = [np.asarray(p, float) for p in pts]
    n = np.cross(pts[1] - pts[0], pts[2] - pts[0])
    w = want(np.mean(pts, 0)) if callable(want) else np.asarray(want, float)
    if np.dot(n, w) < 0:
        pts, uv = pts[::-1], (uv[::-1] if uv is not None else None)
    m.face(pts, mat, uv=uv)


def cuts(u0, u1, step=0.6, extra=()):
    """Where to cut u0..u1: at each texture repeat, and often enough for a curve."""
    pts = {u0, u1, *[c for c in extra if u0 < c < u1]}
    k = math.floor(u0 / CELL) + 1
    while k * CELL < u1:
        pts.add(k * CELL)
        k += 1
    n = max(1, math.ceil((u1 - u0) / step))
    pts.update(u0 + (u1 - u0) * i / n for i in range(n))
    return sorted(pts)


def wall(m, u0, u1, lo, hi, side, off, mat, absolute=False, step=0.6):
    """A vertical face along u, at `off` out of the deck's edge on `side` (or at `off`
    from the middle, absolute), between heights lo(u) and hi(u), textured in CELL squares."""
    def at(u, z):
        v = middle(u) + side * (off if absolute else half(u) + off)
        return P(u, v, z)
    us = cuts(u0, u1, step)
    for a, b in zip(us, us[1:]):
        col = math.floor((a + b) / 2 / CELL) * CELL
        la, lb, ha, hb = lo(a), lo(b), hi(a), hi(b)
        if max(ha - la, hb - lb) <= 1e-3:
            continue
        r0, r1 = math.floor(min(la, lb) / CELL), math.ceil(max(ha, hb) / CELL)
        for r in range(r0, r1):
            bot, top = r * CELL, (r + 1) * CELL
            za0, za1 = max(la, bot), min(ha, top)
            zb0, zb1 = max(lb, bot), min(hb, top)
            if za1 <= za0 + 1e-3 and zb1 <= zb0 + 1e-3:
                continue
            za1, zb1 = max(za1, za0), max(zb1, zb0)
            uv = [((a - col) / CELL, (top - za0) / CELL), ((b - col) / CELL, (top - zb0) / CELL),
                  ((b - col) / CELL, (top - zb1) / CELL), ((a - col) / CELL, (top - za1) / CELL)]
            face(m, [at(a, za0), at(b, zb0), at(b, zb1), at(a, za1)], mat, (0, side, 0), uv)


def end(m, u, v0, v1, z0, z1, toward, mat):
    """A vertical face across the viaduct at u (v from the middle), looking along ±u."""
    vs = sorted({v0, v1, *[k * CELL for k in range(math.floor(v0 / CELL) + 1, math.ceil(v1 / CELL))]})
    for a, b in zip(vs, vs[1:]):
        col = math.floor((a + b) / 2 / CELL) * CELL
        for r in range(math.floor(z0 / CELL), math.ceil(z1 / CELL)):
            bot, top = max(z0, r * CELL), min(z1, (r + 1) * CELL)
            if top <= bot:
                continue
            uv = [((a - col) / CELL, ((r + 1) * CELL - bot) / CELL), ((b - col) / CELL, ((r + 1) * CELL - bot) / CELL),
                  ((b - col) / CELL, ((r + 1) * CELL - top) / CELL), ((a - col) / CELL, ((r + 1) * CELL - top) / CELL)]
            c = middle(u)
            face(m, [P(u, c + a, bot), P(u, c + b, bot), P(u, c + b, top), P(u, c + a, top)], mat, (toward, 0, 0), uv)


def flat(m, u0, u1, v0, v1, z, up, mat, absolute=False, side=1):
    """A horizontal face (a cap or an underside), v as for `wall`."""
    def v(u, t):
        return middle(u) + (t if absolute else side * (half(u) + t))
    us = cuts(u0, u1, 2.0)
    for a, b in zip(us, us[1:]):
        face(m, [P(a, v(a, v0), z), P(b, v(b, v0), z), P(b, v(b, v1), z), P(a, v(a, v1), z)], mat, (0, 0, up))


def block(m, u0, u1, off0, off1, z0, z1, mat, cap="coping", bottom=False):
    """A block standing out of both faces of the viaduct, off0..off1 out of the deck's edge."""
    for side in (1, -1):
        wall(m, u0, u1, lambda u: z0, lambda u: z1, side, off1, mat, step=4)
        for u, toward in ((u0, -1), (u1, 1)):
            c, h = middle(u), half(u)
            pts = [P(u, c + side * (h + off0), z0), P(u, c + side * (h + off1), z0),
                   P(u, c + side * (h + off1), z1), P(u, c + side * (h + off0), z1)]
            face(m, pts, mat, (toward, 0, 0))
        flat(m, u0, u1, off0, off1, z1, 1, cap, side=side)
        if bottom:
            flat(m, u0, u1, off0, off1, z0, -1, cap, side=side)


def spandrels(m):
    """The stone faces from the arches (or the ground) up to the deck's edge, both sides."""
    for u0, u1 in [(WEST[0], GIRDER[0]), (GIRDER[1], EAST[1])]:
        def lo(u):
            a = arch_of(u)
            return intrados(u, a) if a else ground(u)
        hi = lambda u: deck(u) - 0.04  # noqa: E731
        stops = [c for a in ARCHES for c in a]
        for side in (1, -1):
            us = cuts(u0, u1, 0.6, stops)
            for a, b in zip(us, us[1:]):
                wall(m, a, b, lo, hi, side, OUT, "ashlar", step=10)
    # The abutments' far ends, into the embankments.
    for u, toward in ((WEST[0], -1), (EAST[1], 1)):
        h = half(u) + OUT
        end(m, u, -h, h, ground(u), deck(u) - 0.04, toward, "ashlar")


def arches(m):
    for a in ARCHES:
        c, r = (a[0] + a[1]) / 2, (a[1] - a[0]) / 2
        z0 = springing(a)
        n = 16
        pts = [(c - r * math.cos(math.pi * k / n), z0 + r * math.sin(math.pi * k / n)) for k in range(n + 1)]
        centre = lambda q: np.array([c, q[1], z0]) - q  # noqa: E731
        # The barrel, across from face to face.
        for (ua, za), (ub, zb) in zip(pts, pts[1:]):
            for t0, t1 in ((-1, -1 / 3), (-1 / 3, 1 / 3), (1 / 3, 1)):
                def v(u, t):
                    return middle(u) + t * (half(u) + OUT)
                face(m, [P(ua, v(ua, t0), za), P(ub, v(ub, t0), zb), P(ub, v(ub, t1), zb), P(ua, v(ua, t1), za)],
                     "soffit", centre)
        # The voussoirs, a ring standing a little out of each face.
        for side in (1, -1):
            for k, ((ua, za), (ub, zb)) in enumerate(zip(pts, pts[1:])):
                ta, tb = math.pi * k / n, math.pi * (k + 1) / n
                oa = (c - (r + RING) * math.cos(ta), z0 + (r + RING) * math.sin(ta))
                ob = (c - (r + RING) * math.cos(tb), z0 + (r + RING) * math.sin(tb))
                def at(u, z, d):
                    return P(u, middle(u) + side * (half(u) + d), z)
                mat = f"voussoir{k % 4}"
                face(m, [at(ua, za, OUT + 0.07), at(ub, zb, OUT + 0.07), at(*ob, OUT + 0.07), at(*oa, OUT + 0.07)],
                     mat, (0, side, 0))
                face(m, [at(ua, za, OUT), at(ub, zb, OUT), at(ub, zb, OUT + 0.07), at(ua, za, OUT + 0.07)],
                     mat, centre)
                face(m, [at(*oa, OUT), at(*ob, OUT), at(*ob, OUT + 0.07), at(*oa, OUT + 0.07)],
                     mat, lambda q: q - np.array([c, q[1], z0]))


def piers(m):
    small = [(ARCHES[i][1], ARCHES[i + 1][0]) for i in range(len(ARCHES) - 1) if ARCHES[i + 1][0] - ARCHES[i][1] < 5]
    for u0, u1 in small:
        z0 = min(ground(u0), ground(u1), ground((u0 + u1) / 2))
        spring = springing(arch_of(u0 - 0.1))
        top = max(deck(u0), deck(u1))
        for u, toward in ((u0, 1), (u1, -1)):  # into the arch openings
            h = half(u) + OUT
            end(m, u, -h, h, z0, spring, toward, "ashlar")
        block(m, u0 + 0.45, u1 - 0.45, OUT, OUT + BUTTRESS, z0, top + 0.95, "ashlar")  # the buttresses
        block(m, u0 + 0.35, u1 - 0.35, OUT, OUT + BUTTRESS + 0.1, top + 0.95, top + 1.2, "coping")
        block(m, u0 - 0.3, u1 + 0.3, OUT, OUT + BUTTRESS + 0.3, z0, z0 + 2.6, "lower")  # the plinth
        for u, toward in ((u0 - 0.3, 1), (u1 + 0.3, -1)):
            h = half(u) + OUT
            end(m, u, -h, h, z0, z0 + 2.6, toward, "lower")
        block(m, u0 - 0.12, u1 + 0.12, OUT, OUT + BUTTRESS + 0.12, spring - 0.4, spring, "coping", bottom=True)
        for u, toward in ((u0 - 0.12, 1), (u1 + 0.12, -1)):  # the impost band across the openings
            h = half(u) + OUT
            end(m, u, -h, h, spring - 0.4, spring, toward, "coping")
    for u0, u1 in BIG:
        z0 = min(ground(u0), ground(u1), ground((u0 + u1) / 2))
        top = deck(u0) - 0.04
        for side in (1, -1):
            wall(m, u0, u1, lambda u: z0, lambda u: top, side, BIG_HALF, "ashlar", absolute=True, step=4)
            wall(m, u0 - 0.4, u1 + 0.4, lambda u: z0, lambda u: z0 + 2.6, side, BIG_HALF + 0.4, "lower",
                 absolute=True, step=4)
            # Above the deck's edge, either side of it: a pillar at the parapet's height.
            wall(m, u0, u1, lambda u: top, lambda u: top + 1.2, side, BIG_HALF, "ashlar", absolute=True, step=4)
            flat(m, u0, u1, side * (half(u0) + OUT), side * BIG_HALF, top + 1.2, 1, "coping", absolute=True)
            flat(m, u0 - 0.4, u1 + 0.4, side * BIG_HALF, side * (BIG_HALF + 0.4), z0 + 2.6, 1, "coping", absolute=True)
            for u, toward in ((u0, -1), (u1, 1)):
                c, h = middle(u), half(u) + OUT
                ins, outs = side * h, side * BIG_HALF
                face(m, [P(u, c + ins, top), P(u, c + outs, top), P(u, c + outs, top + 1.2), P(u, c + ins, top + 1.2)],
                     "ashlar", (toward, 0, 0))
        for u, toward in ((u0, -1), (u1, 1)):
            end(m, u, -BIG_HALF, BIG_HALF, z0, top, toward, "ashlar")
            end(m, u + 0.4 * toward, -BIG_HALF - 0.4, BIG_HALF + 0.4, z0, z0 + 2.6, toward, "lower")


def cornice(m):
    for u0, u1 in [(WEST[0], BIG[0][0]), (BIG[1][1], EAST[1])]:
        for side in (1, -1):
            lo, hi = lambda u: deck(u) - 0.55, lambda u: deck(u) - 0.12  # noqa: E731
            wall(m, u0, u1, lo, hi, side, OUT + 0.16, "coping", step=4)
            us = cuts(u0, u1, 4)
            for a, b in zip(us, us[1:]):
                for z, up in ((lambda u: deck(u) - 0.12, 1), (lambda u: deck(u) - 0.55, -1)):
                    def at(u, d):
                        return P(u, middle(u) + side * (half(u) + d), z(u))
                    face(m, [at(a, OUT), at(b, OUT), at(b, OUT + 0.16), at(a, OUT + 0.16)], "coping", (0, 0, up))


def girder(m):
    """The steel span over Hlubočepská: a plate girder under each edge of the deck,
    stiffened every 1.6 m, and the deck's steel underside between them."""
    u0, u1 = GIRDER
    lo = lambda u: deck(u) - 1.45  # noqa: E731
    hi = lambda u: deck(u) - 0.04  # noqa: E731
    for side in (1, -1):
        wall(m, u0, u1, lo, hi, side, OUT, "steel", step=4)
        wall(m, u0, u1, lo, lambda u: lo(u) + 0.05, side, OUT + 0.22, "steel_dark", step=4)
        flat(m, u0, u1, OUT, OUT + 0.22, deck(u0) - 1.45, -1, "steel_dark", side=side)
        flat(m, u0, u1, OUT, OUT + 0.22, deck(u0) - 1.40, 1, "steel_dark", side=side)
        u = u0 + 0.8
        while u < u1 - 0.5:
            block(m, u - 0.06, u + 0.06, OUT, OUT + 0.14, deck(u) - 1.4, deck(u) - 0.1, "steel_dark")
            u += 1.6
    us = cuts(u0, u1, 2)
    for a, b in zip(us, us[1:]):
        for t0, t1 in ((-1, 0), (0, 1)):
            def v(u, t):
                return middle(u) + t * (half(u) + OUT)
            face(m, [P(a, v(a, t0), lo(a)), P(b, v(b, t0), lo(b)), P(b, v(b, t1), lo(b)), P(a, v(a, t1), lo(a))],
                 "steel_dark", (0, 0, -1))


# Geographic origin (the outline's middle), a point 100 m along +X, and Z = 0.
ORIGIN, AXIS = [14.396665181, 50.038412219], [14.398060488, 50.038438324]


def footprints():
    """The piers on the ground, in the viaduct's frame: they stand in the way."""
    small = [(ARCHES[i][1], ARCHES[i + 1][0]) for i in range(len(ARCHES) - 1) if ARCHES[i + 1][0] - ARCHES[i][1] < 5]
    rings = []
    for u0, u1, out in [(u0 - 0.3, u1 + 0.3, None) for u0, u1 in small] + [(u0 - 0.4, u1 + 0.4, BIG_HALF + 0.4) for u0, u1 in BIG]:
        def side(u, s):
            return round(middle(u) + s * (out if out else half(u) + OUT + BUTTRESS + 0.3), 3)
        rings.append([[[round(u0, 3), side(u0, -1)], [round(u1, 3), side(u1, -1)], [round(u1, 3), side(u1, 1)],
                       [round(u0, 3), side(u0, 1)]]])
    return rings


def main():
    (Path(__file__).parent / "placement.json").write_text(json.dumps(dict(
        name="semmering-viaduct", origin=ORIGIN, axis=AXIS, elevation=BASE, solid=True, polygons=footprints())) + "\n")
    m = Building(Atlas())
    spandrels(m)
    arches(m)
    piers(m)
    cornice(m)
    girder(m)
    m.save(ROOT / "public" / "semmering-viaduct.glb", "Pražský_Semmering_lower_viaduct",
           "Streets of Prague; modelled from IPR Praha's 3D model of bridges (CC BY 4.0) and a reference photograph")


if __name__ == "__main__":
    main()
