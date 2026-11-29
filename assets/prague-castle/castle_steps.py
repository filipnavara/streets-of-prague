"""The Theatine monastery and the Paradise Garden wall beside Zámecké schody."""

import math

import numpy as np

from craft import unit
from masonry import Plane
from palaces import bays, axis_bays, cornice, portal

# The shared line between the garden and the upper flight, from OpenStreetMap.
# It ends where the wall turns round Matthias's pavilion.
LINE = [
    (14.3990269, 50.0895173),
    (14.3990858, 50.0895014),
    (14.3991763, 50.0894768),
    (14.3992758, 50.0894818),
    (14.3992945, 50.0894807),
    (14.3996151, 50.0894380),
    (14.3997744, 50.0894084),
    (14.4000024, 50.0893665),
    (14.4001278, 50.0893400),
    (14.4003431, 50.0892815),
]

# Distances and elevations traced on the vertical section of the IPR photomesh.
# The coping descends in short steps, then stays level as the stairs drop further.
PROFILE = np.array(
    [
        (0, 256.8, 261.5),
        (5, 255.0, 260.6),
        (10, 254.0, 259.7),
        (15, 252.7, 258.3),
        (20, 251.9, 257.1),
        (25, 250.3, 256.5),
        (30, 250.0, 255.7),
        (35, 248.1, 255.0),
        (40, 247.2, 254.1),
        (45, 246.0, 252.8),
        (50, 245.8, 252.0),
        (55, 244.3, 250.9),
        (60, 243.1, 250.2),
        (65, 241.3, 249.5),
        (70, 240.5, 248.7),
        (76, 239.1, 248.1),
        (84, 237.9, 248.1),
        (92, 236.2, 248.1),
        (99, 234.2, 248.1),
    ]
)


def garden_wall(m, line, elevation):
    direction = np.diff(line, axis=0)
    lengths = np.linalg.norm(direction, axis=1)
    direction = direction / lengths[:, None]
    outs = np.column_stack((direction[:, 1], -direction[:, 0]))
    # Miter the bends to close the wall and its coping at both faces.
    miters = [outs[0]]
    for first, second in zip(outs, outs[1:]):
        bisector = unit(first + second)
        miters.append(bisector / np.dot(bisector, first))
    miters.append(outs[-1])
    stations = np.r_[0, np.cumsum(lengths)]
    bottom = lambda s: np.interp(s, PROFILE[:, 0], PROFILE[:, 1]) - elevation - 0.84
    top = lambda s: np.interp(s, PROFILE[:, 0], PROFILE[:, 2]) - elevation
    previous = None
    for i, (a, b) in enumerate(zip(line, line[1:])):
        length = lengths[i]
        s0, s1 = stations[i : i + 2]

        def at(s, offset, z):
            t = (s - s0) / length
            return np.array([*((1 - t) * (a + offset * miters[i]) + t * (b + offset * miters[i + 1])), z])

        inside = np.arange(math.ceil(s0 / 2.55) * 2.55, s1 - 0.08, 2.55)
        breaks = np.r_[s0, inside[inside > s0 + 0.12], s1]
        heights = [top((s + t) / 2) for s, t in zip(breaks, breaks[1:])]
        # Each run has a single vertical plane. Cut the blind arches into it
        # before adding the stepped coping so a niche may cross a coping joint.
        for side in (1, -1):
            d = 0.48 * side
            contour = [at(s0, d, bottom(s0)), at(s1, d, bottom(s1))]
            for j in reversed(range(len(heights))):
                contour.extend((at(breaks[j + 1], d, heights[j]), at(breaks[j], d, heights[j])))
            face = Plane(m, np.array(contour if side == 1 else contour[::-1]))
            if side == 1:
                for s in (50.3, 55.4, 60.25, 65.4, 70.35):
                    if not s0 + 0.75 < s < s1 - 0.75:
                        continue
                    x, z = face.flat([at(s, d, bottom(s) + 0.98)])[0]
                    face.opening(
                        x,
                        z,
                        1.86,
                        3.14,
                        style="round",
                        infill="niche-plaster",
                        trim="carving",
                        frame=0.16,
                        depth=0.32,
                    )
            face.finish("garden-stone")
        for s, t, h in zip(breaks, breaks[1:], heights):
            front, back = 0.59, -0.59
            m.face(
                [
                    at(s, front, h - 0.08),
                    at(t, front, h - 0.08),
                    at(t, front, h + 0.14),
                    at(s, front, h + 0.14),
                ],
                "carving",
            )
            m.face(
                [at(t, back, h - 0.08), at(s, back, h - 0.08), at(s, back, h + 0.14), at(t, back, h + 0.14)],
                "carving",
            )
            m.face(
                [
                    at(s, front, h + 0.14),
                    at(t, front, h + 0.14),
                    at(t, back, h + 0.14),
                    at(s, back, h + 0.14),
                ],
                "coping",
            )
            if previous is not None and abs(previous - h) > 0.005:
                section = [
                    at(s, front, h + 0.14),
                    at(s, back, h + 0.14),
                    at(s, back, previous + 0.14),
                    at(s, front, previous + 0.14),
                ]
                m.face(section if previous > h else section[::-1], "carving")
            previous = h


def buildings(f, bid, index, ground):
    a, z, b, top = f.shape.bounds
    w = b - a
    if w < 2.3 or top - z < 3.1:
        return "cloister-lime"
    if bid == 73346 and index == 24:
        # The long range along the flight has high, small barred windows.
        bays(f, axis_bays(f, 5, 3.3), [(top - 2.5, 0.99, 0.78, "square")], frame="sandstone")
    else:
        n = max(1, round(w / (3.7 if bid == 73346 else 3.25)))
        xs = axis_bays(f, n)
        if bid == 73346 and index == 53:
            portal(f, (a + b) / 2, ground, 2.45, 3.58)
        for level, h in [(top - 3.2, 1.95), (top - 7.1, 2.22), (top - 11.0, 1.66)]:
            if level + 0.3 < ground:
                continue
            bays(f, xs, [(level, h, min(1.30, w / n * 0.60), "square")], frame="carving")
    if w > 4.2:
        cornice(f, top - 0.59, a, b, 0.24)
        if top - ground > 7.2:
            cornice(f, top - 4.61, a, b, 0.16)
    return "cloister-lime"
