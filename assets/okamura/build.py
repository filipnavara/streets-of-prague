"""Rebuild House Okamura with: uv run --project pipeline python assets/okamura/build.py"""

import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.spatial import Delaunay
from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "assets/old-town-square")]
from craft import Atlas, Building, at

# Local east, north, outer radius, coping height and roof recess in metres.
# The plan is registered to the 16 roof circles in IPR's 2023 survey. Heights
# are relative to 351 m above sea level. The deeper wells are open terraces.
DRUMS = [
    (-1.95, 5.61, 2.03, 12.26, 0.21),
    (2.85, 6.90, 1.62, 9.72, 1.20),
    (0.26, 3.48, 1.43, 12.00, 0.20),
    (4.09, 3.30, 2.86, 14.15, 0.20),
    (-2.78, 1.62, 2.52, 12.34, 0.20),
    (0.93, 0.79, 1.56, 13.23, 0.20),
    (-6.24, -0.17, 1.80, 9.75, 1.32),
    (3.27, -0.72, 1.57, 13.60, 0.20),
    (7.00, -0.20, 2.28, 9.64, 1.22),
    (0.19, -1.68, 1.39, 12.57, 0.20),
    (-3.36, -2.75, 1.64, 11.83, 0.20),
    (4.97, -2.67, 1.39, 10.48, 1.12),
    (2.37, -3.59, 1.74, 12.15, 0.20),
    (-6.54, -3.75, 2.33, 9.16, 0.23),
    (-0.84, -4.64, 1.99, 9.77, 1.18),
    (4.94, -6.12, 2.63, 12.89, 0.20),
]

# Each opening has its own bearing (east = 0), sill, width and height.
# The sills and heads step with the rooms behind them. Read on the exposed
# arcs of the city mesh, then checked against the architect's exterior photos.
OPENINGS = {
    0: [
        (106, 2.45, 0.78, 1.40),
        (196, 2.45, 0.78, 1.40),
        (48, 6.07, 0.78, 1.4),
        (157, 6.07, 0.82, 1.4),
        (96, 9.46, 1.02, 1.75),
        (207, 9.46, 0.92, 1.75),
    ],
    1: [(130, 2.35, 0.76, 1.4), (24, 5.95, 0.76, 1.45), (111, 5.95, 0.76, 1.45)],
    2: [(77, 1.25, 1.02, 2.25), (85, 5.8, 0.66, 1.3)],
    3: [
        (26, 1.45, 1.02, 2.35),
        (16, 6.45, 0.85, 1.35),
        (350, 6.45, 0.7, 1.35),
        (22, 9.44, 1.42, 3.0),
        (299, 9.6, 0.96, 2.32),
    ],
    4: [(133, 2.3, 0.82, 1.58), (140, 5.84, 1.26, 1.63), (123, 9.45, 1.04, 1.78)],
    6: [(180, 2.25, 0.97, 1.46), (135, 5.75, 0.88, 1.38)],
    7: [(16, 10.25, 0.75, 1.52)],
    8: [(78, 2.4, 0.88, 1.55), (288, 5.72, 1.12, 1.55)],
    10: [(243, 1.43, 1.02, 2.25), (260, 5.95, 0.82, 1.4), (263, 9.25, 0.68, 1.4)],
    11: [(332, 1.49, 1.02, 2.25), (345, 5.86, 0.86, 1.45)],
    12: [(267, 9.28, 0.74, 1.52)],
    13: [(151, 2.4, 0.92, 1.52), (193, 5.85, 0.90, 1.60), (326, 2.4, 0.8, 1.5)],
    14: [(228, 2.48, 0.85, 1.46), (311, 5.98, 0.86, 1.47)],
    15: [
        (295, 2.3, 0.95, 1.66),
        (44, 5.75, 0.88, 1.65),
        (230, 5.75, 0.88, 1.65),
        (323, 5.75, 0.9, 1.65),
        (20, 9.34, 1.03, 2.0),
        (232, 9.34, 1.14, 2.0),
    ],
}


def materials():
    rng = np.random.default_rng(2503)
    y, x = np.indices((256, 256))
    # Eight stretchers by thirty-two courses, laid in half bond.
    row = y // 8
    offset = x + (row % 2) * 16
    variation = rng.normal(0, 7, (32, 8))[row, offset // 32 % 8]
    grit = rng.normal(0, 3, x.shape)
    brick = np.array([189, 124, 94]) + (variation + grit)[:, :, None]
    joint = (y % 8 == 7) | (offset % 32 == 31)
    brick[joint] = np.array([201, 164, 132]) + grit[joint, None]
    roof = np.array([186, 183, 174]) + rng.normal(0, 12, (*x.shape, 1))
    boards = np.array([159, 111, 74]) + (grit + 4 * np.sin(x * 0.31) - 25 * (x % 16 == 0))[:, :, None]
    glass = np.array([75, 91, 94]) + (31 * (1 - y / 255) - 6 * np.cos(x / 110 + y / 180))[:, :, None]
    images = {
        k: Image.fromarray(np.uint8(np.clip(v, 0, 255)))
        for k, v in [
            ("brick", np.tile(brick, (3, 1, 1))),
            ("gravel", roof),
            ("boards", boards),
            ("glass", glass[::2, ::2]),
        ]
    }
    return Atlas(
        1024,
        images,
        {
            "coping": (177, 175, 166),
            "frame": (61, 53, 47),
            "reveal": (127, 74, 55),
            "concrete": (161, 154, 140),
        },
    )


def direction(a):
    return np.array([math.cos(a), math.sin(a)])


def opening(model, centre, radius, angles, low, high):
    """Cut face follows the round wall; join it to one flat, inset window."""
    left, right = angles[0], angles[-1]
    normal = direction((left + right) / 2)
    across = np.array([-normal[1], normal[0]])
    ends = [centre + direction(a) * radius for a in (left, right)]
    back = (ends[0] + ends[1]) / 2 - 0.23 * normal
    frame = [p - 0.23 * normal for p in ends]

    def inner(a):
        return back + across * ((direction(a) * radius) @ across)

    for a, b in zip(angles, angles[1:]):
        p, q = (centre + direction(k) * radius for k in (a, b))
        model.face([at(p, low), at(q, low), at(inner(b), low), at(inner(a), low)], "reveal")
        model.face([at(q, high), at(p, high), at(inner(a), high), at(inner(b), high)], "reveal")
    for p, q in [(ends[0], frame[0]), (frame[1], ends[1])]:
        model.wall(p, q, low, high, "reveal")
    outer = [at(frame[0], low), at(frame[1], low), at(frame[1], high), at(frame[0], high)]
    pane = [
        pt + at(across * d - normal * 0.028, dz)
        for pt, d, dz in zip(outer, [0.048, -0.048, -0.048, 0.048], [0.055, 0.055, -0.055, -0.055])
    ]
    for i in range(4):
        j = (i + 1) % 4
        model.face([outer[i], outer[j], pane[j], pane[i]], "frame")
    model.face(pane, "glass")


def drum(m, i):
    x, y, radius, top, recess = DRUMS[i]
    centre = np.array([x, y])
    repeats = round(math.tau * radius / 2.08)
    # A seam away from the apertures keeps every recessed opening continuous.
    holes = OPENINGS.get(i, [])
    seam = next(a for a in range(360) if all(abs((a - deg + 180) % 360 - 180) > 40 for deg, *_ in holes))
    start = math.radians(seam)
    spans = []
    cuts = set(np.linspace(0, math.tau, repeats * 6 + 1))
    for deg, sill, width, height in holes:
        mid = (math.radians(deg) - start) % math.tau
        half = math.asin(width / (2 * radius))
        spans.append((mid - half, mid + half, sill, sill + height))
        cuts.update((mid - half, mid + half))
    angles = sorted(cuts)
    for a, b in zip(angles, angles[1:]):
        da, db = direction(a + start), direction(b + start)
        p, q = centre + radius * da, centre + radius * db
        u0, u1 = np.array([a, b]) * repeats / math.tau - math.floor((a + b) / 2 * repeats / math.tau)
        windows = sorted((lo, hi) for l, r, lo, hi in spans if l < (a + b) / 2 < r)
        bottoms = [-1, *(head for _, head in windows)]
        tops = [*(sill for sill, _ in windows), top - 0.13]
        for lo, hi in zip(bottoms, tops):
            # Restart the tile on mortar courses, preserving brick size across openings.
            pitch = 3 * 32 * 0.07  # three repeats of 32 courses
            heights = [
                lo,
                *(n * pitch for n in range(math.floor(lo / pitch) + 1, math.ceil(hi / pitch))),
                hi,
            ]
            for z, h in zip(heights, heights[1:]):
                tile = math.floor((z + h) / (2 * pitch))
                v0, v1 = 1 - z / pitch + tile, 1 - h / pitch + tile
                m.face(
                    [at(p, z), at(q, z), at(q, h), at(p, h)],
                    "brick",
                    [(u0, v0), (u1, v0), (u1, v1), (u0, v1)],
                    [at(da, 0), at(db, 0), at(db, 0), at(da, 0)],
                )
        # Folded metal cap over the parapet. Timber terraces have a brick lining.
        profile = [
            (radius, top - 0.13),
            (radius + 0.025, top - 0.13),
            (radius + 0.025, top),
            (radius - 0.18, top),
            (radius - 0.18, top - 0.13),
            (radius - 0.18, top - recess),
        ]
        for k, ((r, z), (s, h)) in enumerate(zip(profile, profile[1:])):
            m.face(
                [
                    at(centre + r * da, z),
                    at(centre + r * db, z),
                    at(centre + s * db, h),
                    at(centre + s * da, h),
                ],
                "reveal" if k == 4 else "coping",
            )
    disk = [direction(a + start) for a in angles[:-1]]
    m.face(
        [at(centre + (radius - 0.18) * d, top - recess) for d in disk],
        "boards" if recess > 1 else "gravel",
        [0.5 + 0.49 * d for d in disk],
    )
    for l, r, lo, hi in spans:
        opening(m, centre, radius, [a + start for a in angles if l <= a <= r], lo, hi)


def links(m):
    # The small service spaces between drums are enclosed. Stop each roof just
    # below its lowest neighbour and leave the three entrance recesses open.
    points = np.array([d[:2] for d in DRUMS])
    perimeter = Polygon(points[[0, 2, 1, 3, 8, 11, 15, 14, 10, 13, 6, 4]])
    sides = {}
    for ids in Delaunay(points).simplices:
        triangle = points[ids]
        if not perimeter.covers(Polygon(triangle)):
            continue
        z = min(DRUMS[i][3] - DRUMS[i][4] for i in ids) - 0.12
        m.face([at(p, z) for p in triangle], "gravel", [(0, 0), (1, 0), (0.5, 1)])
        for i, j in zip(ids, np.roll(ids, -1)):
            sides[i, j] = z
    for (i, j), z in sides.items():
        low = sides.get((j, i), -1)
        if z > low:
            m.wall(points[i], points[j], low, z, "reveal")
    for i, bearing, floor in [(2, 77, 1.25), (10, 243, 1.43), (11, 332, 1.49)]:
        normal = direction(math.radians(bearing))
        side = np.array([-normal[1], normal[0]])
        p = points[i] + normal * (DRUMS[i][2] - 0.45)
        ring = [
            p - side * 1.25,
            p - side * 1.25 + normal * 1.62,
            p + side * 1.25 + normal * 1.62,
            p + side * 1.25,
        ]
        m.course(np.array(ring), (floor + 2.36, 0), (floor + 2.53, 0), "concrete")
        m.face([at(q, floor + 2.36) for q in reversed(ring)], "concrete")


if __name__ == "__main__":
    m = Building(materials())
    links(m)
    for i in range(len(DRUMS)):
        drum(m, i)
    # Low metal roof vents and the rectangular cover on the east terrace.
    for i in [3, 5, 7, 9, 10, 12]:
        x, y, _, top, recess = DRUMS[i]
        m.turned(
            np.array([x + 0.38, y - 0.28]),
            [(top - recess, 0.085), (top + 0.055, 0.085), (top + 0.055, 0.13), (top + 0.1, 0.13)],
            "coping",
        )
    m.box(6.75, -0.58, 7.88, 0.18, 8.42, 8.83, "coping")
    m.save(
        ROOT / "public/okamura.glb", "House_Okamura", "Survey dimensions: IPR Praha, CC BY 4.0", extent=16
    )
