"""Hähnel's Charles IV, the faculty allegories, Gothic niches and octagonal rail."""

import math
import numpy as np

from sculpture import Cast, head, standing
from craft import drum, rect, rod


def octagon(radius):
    a = (np.arange(8) + 0.5) * math.tau / 8
    return radius * np.column_stack((np.cos(a), np.sin(a)))


def seated(c, book):
    # Knees project beyond the shoulders. The dress pools over the forward foot.
    c.rings(
        [
            (0, 0.17, 0.03, 0.29, 0.26),
            (0.02, 0.18, 0.15, 0.30, 0.253),
            (0.01, 0.17, 0.42, 0.26, 0.23),
            (0, 0.135, 0.58, 0.273, 0.23),
            (0, -0.045, 0.72, 0.206, 0.17),
            (0, -0.08, 0.91, 0.168, 0.135),
            (0, -0.083, 1.14, 0.239, 0.156),
            (0, -0.079, 1.24, 0.104, 0.104),
        ],
        "cloth",
        32,
        0.095,
    )
    c.oval((0, -0.076, 1.26), (0.082, 0.08, 0.102))
    head(Cast(c, (0, -0.071, 1.43)), 0, "veil")
    for s in (-1, 1):
        wrist = (s * 0.21, 0.19, 0.80 if book else 0.70)
        c.limb([(s * 0.19, -0.05, 1.17), (s * 0.27, 0.013, 0.89), wrist], [0.107, 0.10, 0.060])
        c.oval(wrist, (0.058, 0.092, 0.057), "edge")
        c.oval((s * 0.143, 0.34, 0.087), (0.085, 0.156, 0.064))
    if book:
        c.face([(-0.24, 0.28, 0.74), (0, 0.31, 0.74), (0, 0.155, 0.88), (-0.22, 0.13, 0.90)], "edge")
        c.face([(0, 0.31, 0.74), (0.22, 0.27, 0.76), (0.21, 0.12, 0.91), (0, 0.155, 0.88)], "edge")


def gothic_face(c, index):
    # Two engaged shafts and a pointed canopy frame each seated faculty.
    for s in (-1, 1):
        x = s * 0.48
        rod(c, (x, 0.78, 0.70), (x, 0.78, 3.18), 0.073, "edge", 10)
        for z, r, h in [(1.17, 0.102, 0.09), (2.92, 0.109, 0.13), (3.10, 0.134, 0.09)]:
            c.limb([(x, 0.78, z), (x, 0.78, z + h)], [r, r], mat="edge")
        arch = [(s * 0.47, 0.82, 2.77), (s * 0.39, 0.82, 2.97), (s * 0.22, 0.82, 3.12), (0, 0.82, 3.31)]
        c.limb(arch, [0.055, 0.052, 0.044, 0.038], mat="edge")
        for i in range(1, 5):
            f = i / 5
            c.oval((s * 0.46 * f, 0.833, 3.33 - 0.47 * f), (0.038, 0.040, 0.060), "edge", 8)
    c.limb([(0, 0.84, 3.26), (0, 0.84, 3.49)], [0.061, 0.008], mat="edge")
    c.limb([(0, 0.98, 1.11), (0, 0.98, 1.21)], [0.62, 0.65], [0.40, 0.41], mat="edge", sides=18)
    seated(Cast(c, (0, 1.02, 1.22), 1.01), index % 2 == 0)
    if index == 0:
        c.face(
            [(0.45, 0.805, 3.44), (-0.45, 0.805, 3.44), (-0.45, 0.805, 3.80), (0.45, 0.805, 3.80)],
            "dedication",
        )


def build(m):
    ring = octagon(3.21)
    drum(m, ring, -0.38, 0.13, "step")
    drum(m, octagon(2.33), 0.13, 0.37, "stone")
    drum(m, octagon(1.71), 0.37, 0.60, "stone")
    for a, b in zip(ring, np.roll(ring, -1, axis=0)):
        for z in (0.54, 0.91):
            rod(m, (*a, z), (*b, z), 0.023, "iron", 6)
        for i in range(12):
            x, y = a + (b - a) * i / 12
            r = 0.055 if i == 0 else 0.015
            top = 1.19 if i == 0 else 1.03
            rod(m, (x, y, 0.13), (x, y, top), r, "iron", 6)
            m.turned((x, y), [(top, 0.018), (top + 0.035, r + 0.01), (top + 0.103, 0.003)], "iron", 6)
    for w, z, h in [
        (2.27, 0.60, 0.71),
        (1.72, 0.71, 1.13),
        (1.84, 1.13, 1.24),
        (1.51, 1.24, 3.34),
        (1.70, 3.34, 3.44),
        (1.59, 3.44, 3.83),
        (1.75, 3.83, 3.92),
        (1.56, 3.92, 4.00),
    ]:
        m.course(rect(0, 0, w, w), (z, 0), (h, 0), "bronze" if h - z > 0.15 else "edge")
    for i, angle in enumerate([0, 90, 180, 270]):
        gothic_face(Cast(m, (0, 0, 0), angle=angle), i)
        a = math.radians(angle + 45)
        x, y = 1.09 * math.sin(-a), 1.09 * math.cos(a)
        m.turned((x, y), [(0.61, 0.21), (1.34, 0.16), (1.44, 0.235), (1.52, 0.23)], "edge")
        standing(Cast(m, (x, y, 1.52), 0.61, angle + 45), ["bishop", "monk", "bishop", "monk"][i], i % 2)
        m.turned(
            (x, y),
            [
                (2.75, 0.235),
                (2.87, 0.26),
                (2.95, 0.19),
                (3.29, 0.115),
                (3.4, 0.09),
                (3.49, 0.105),
                (3.7, 0.015),
            ],
            "edge",
            8,
        )
        for z in (3.06, 3.18, 3.31):
            m.turned((x, y), [(z, 0.12), (z + 0.026, 0.15), (z + 0.065, 0.072)], "edge", 8)
    standing(Cast(m, (0, 0, 4.0), 2.055), "king")
