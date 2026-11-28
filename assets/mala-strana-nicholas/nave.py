"""The long elevations, courtyard wings, roof carpentry and small eastern lantern."""

from itertools import pairwise

import numpy as np
from bays import STONE, Bay
from craft import at, rod, unit


def courses(bay, levels):
    for z in levels:
        w = bay.width / 2
        bay.band(-w, w, z - 0.33, z - 0.16, 0.20, "sandstone")
        bay.band(-w, w, z - 0.16, z + 0.08, 0.34, STONE)


def stone_base(bay, vent):
    # Staggered courses of dressed stone. Split the blocks at the rectangular
    # cellar opening and run its jambs back to the iron grille.
    w = bay.width / 2
    bottom, head = 0.59, 2.22
    half = 0.55
    hole = [(vent - half, bottom), (vent + half, bottom), (vent + half, head), (vent - half, head)]
    for i in range(4):
        a, b = hole[i], hole[(i + 1) % 4]
        bay.m.face([bay.p(*a, 0.02), bay.p(*b, 0.02), bay.p(*b, -0.36), bay.p(*a, -0.36)], "sandstone")
    bay.face(hole, "louvre", -0.36)
    for x in np.linspace(vent - 0.44, vent + 0.44, 5):
        bay.rail([(x, bottom, -0.19), (x, head, -0.19)], 0.031, "iron")
    for row, (lo, hi) in enumerate(pairwise([-0.28, bottom, 1.41, head, 3.00, 3.81, 4.65])):
        spans = [(-w, vent - half), (vent + half, w)] if bottom <= lo < head else [(-w, w)]
        for l, r in spans:
            bay.face([(l, lo), (r, lo), (r, hi), (l, hi)], "sandstone")
            cuts = np.arange(-w + (0.65 if row % 2 else 1.48), w, 1.51)
            for x, y in pairwise([l, *cuts[(cuts > l + 0.08) & (cuts < r - 0.08)], r]):
                # The recessed joints expose their stone backing.
                bay.band(x + 0.013, y - 0.013, lo + 0.013, hi - 0.013, 0.032, "base-stone")


def south(m):
    # Window centres measured on the rectified south survey elevation.
    centres = np.array([-33.40, -28.60, -20.10, -11.60, -3.10, 4.90, 11.40, 17.30])
    limits = [-38.62, *((centres[:-1] + centres[1:]) / 2), 20.20]

    def foot(x):
        return np.array([x, -13.72 - (x + 38.62) * 0.0328])

    for x, left, right in zip(centres, limits, limits[1:]):
        # Fit the window to its measured axis even where the end bay is unequal.
        width = 2 * min(x - left, right - x)
        a, b = foot(x - width / 2), foot(x + width / 2)
        bay = Bay(m, a, b)
        top = 27.63 - 0.021 * (x + 38.62)
        bay.opening(4.65, 15.42, 7.45, 10.95, 1.04, 0.90)
        bay.opening(15.42, top, 18.75, 22.92, 1.25, 0.92, depth=0.68)
        for l, r in [(foot(left), a), (b, foot(right))]:
            if np.linalg.norm(r - l) > 0.002:
                m.wall(l, r, 4.65, top, "plaster")
        full = Bay(m, foot(left), foot(right))
        stone_base(full, np.dot(bay.mid - full.mid, full.along))
        u = -full.width / 2 + 0.64
        for z, h in [(4.65, 15.24), (15.62, top - 0.32)]:
            full.pilaster(u, z, h, 1.04, paired=full.width > 6.8)
        courses(full, [4.72, 15.47, top])


def courtyard(m):
    # The end gables abut the college. The exposed middle wall has four bays
    # and turns around the little polygonal stair at the eastern end.
    def line(x):
        return [x, 17.10 - (x + 20.7) * 0.019]

    for left, right in [(5.8, 1.2), (1.2, -7.0), (-7.0, -15.1), (-15.1, -20.7)]:
        bay = Bay(m, line(left), line(right))
        if left == -7.0:
            bay.opening(-0.20, 5.15, 1.66, 3.95, 0.94, 0.62, depth=0.64, fill="door", hood=False)
            bay.band(-1.27, 1.27, 4.75, 4.95, 0.37)
        else:
            bay.opening(-0.20, 5.15, 0.79, 3.30, 0.64, 0.46, fill="vent", hood=False)
        bay.opening(5.15, 16.6, 8.0, 12.48, 1.02, 0.89, depth=0.48, hood=False)
        bay.opening(16.6, 27.63, 18.75, 22.93, 1.12, 0.98, depth=0.58, hood=False)
        courses(bay, [5.15, 27.64])
    stair = [[11.8, 19.9], [10.2, 20], [8.2, 19.9], [7.1, 19.4], [5.9, 17.7], line(5.8)]
    for i, (a, b) in enumerate(pairwise(stair)):
        bay = Bay(m, a, b)
        if i == 1:
            for base, top in [(-0.25, 9.8), (9.8, 18.8), (18.8, 29)]:
                bay.opening(base, top, base + 1.65, base + 3.82, 0.42, 0.33, fill="vent", hood=False)
        else:
            m.wall(np.array(a), np.array(b), -0.25, 29, "plaster")
        courses(bay, [5.2, 29])
    peak = at([9.5, 16.3], 30.27)
    for a, b in pairwise(stair):
        m.face([at(a, 29.05), at(b, 29.05), peak], "lead")
        rod(m, at(a, 29.05), peak, 0.036, "seam", 5)

    # Blind party gables, including the short return between the setback and
    # the upper square. Each gable ridge follows the surveyed cross roof.
    for a, r, b in [
        ([28.91, 19.72], [19.4, 19.86], [11.8, 19.9]),
        ([-20.7, 19.2], [-29.5, 19.4], [-38.42, 19.30]),
    ]:
        h = 27.70
        bay = Bay(m, a, b)
        m.wall(np.array(a), np.array(b), -0.25, h, "plaster")
        m.face([at(a, h), at(b, h), at(r, 34.15)], "plaster")
        courses(bay, [h])
    m.wall(np.array([-20.7, 17.1]), np.array([-20.7, 19.2]), -0.25, 27.7, "plaster")
    m.wall(np.array([-38.42, 19.30]), np.array([-38.42, 17.4]), -0.25, 27.7, "plaster")


def roof(m, tris):
    # Use the survey roof planes for the irregular hips and the intersections
    # over the chapel/college walls. Replace all aerial roof colour, including
    # shadows and photographed dormers that would duplicate the new carpentry.
    p = tris[:, :, :3].copy()
    p[:, :, 0][(p[:, :, 0] < -38.3) & (p[:, :, 2] > 41)] = -28.2
    normals = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    slope = (
        (normals[:, 2] > 0.12 * np.linalg.norm(normals, axis=1))
        & (p[:, :, 2].min(1) > 24)
        & (p[:, :, 2].max(1) < 42)
    )
    skin = list(p[slope])
    skin.append(np.array([[-38.39, 17.45, 27.68], [-38.62, -13.72, 27.60], [-28.2, 1.6, 41.4]]))
    # Tile courses follow the slope. Map continuous horizontal coordinates
    # across coplanar triangles so the rows also line up at the large seams.
    for tri in skin:
        n = unit(np.cross(tri[1] - tri[0], tri[2] - tri[0]))
        if abs(n[0]) > abs(n[1]):
            u = (tri[:, 1] + 21) / 43
        else:
            u = (tri[:, 0] + 40) / 75
        m.face(tri, "roof-tiles", np.column_stack([u, (42.4 - tri[:, 2]) / 19.0]))
    # The ridges keep their rolled tile caps and the west hip meets the gable.
    for a, b in [
        ((-28.2, 1.6, 41.4), (-5.1, 1.1, 41.1)),
        ((-38.42, 17.4, 27.70), (-28.2, 1.6, 41.4)),
        ((-38.62, -13.72, 27.60), (-28.2, 1.6, 41.4)),
        ((-29.5, 19.4, 33.8), (-29.6, 10.5, 33.5)),
        ((19.4, 19.86, 34.17), (19.35, 9.2, 34.0)),
    ]:
        rod(m, a, b, 0.115, "tile", 8)

    # Place each dormer on its roof plane. The two northern cross roofs also
    # have dormers; the little round tower occupies the eastern cross ridge.
    for x, y, side in [
        (-29.0, -3.0, -1),
        (-21.1, -3.0, -1),
        (-15.2, -3.0, -1),
        (-29.3, -10.4, -1),
        (-20.5, -10.4, -1),
        (-15.2, -10.4, -1),
        (-6.2, -10.4, -1),
        (-32.7, 3.65, 1),
        (-26.0, 3.65, 1),
        (-19.6, 3.65, 1),
        (-11.2, 3.65, 1),
        (-23.5, 9.3, 1),
        (-15.2, 9.3, 1),
        (-7.9, 9.3, 1),
        (-19.2, 14.1, 1),
        (-10.8, 14.1, 1),
        (-3, 14.1, 1),
        (24.7, 17.2, 1),
    ]:
        # Interpolate the exact z at the window's foot.
        for tri in skin:
            ab = (tri[1:, :2] - tri[0, :2]).T
            if abs(np.linalg.det(ab)) < 1e-7:
                continue
            weights = np.linalg.solve(ab, [x, y] - tri[0, :2])
            if min(weights) >= -1e-5 and sum(weights) <= 1.00001:
                z = tri[0, 2] + weights @ (tri[1:, 2] - tri[0, 2])
                dormer(m, np.array([x, y]), side, z)
                break


def dormer(m, xy, side, z):
    # Vertical cheeks taper back into the slope. Each gabled cap spans the
    # cheeks and the dark square opening sits behind the lip of the frame.
    along = np.array([-side, 0.0])
    inward = np.array([0.0, -side])

    def p(u, back, h):
        return at(xy + u * along + back * inward, z + h)

    w = 0.55
    h = 0.96
    depth = 1.72
    left, right = p(-w, 0, -0.44), p(w, 0, -0.44)
    l, r = p(-w, 0, h), p(w, 0, h)
    for a, b in [(left, l), (r, right)]:
        m.face([a, b, b + [*inward * depth, 0], a + [*inward * depth, 0]], "tile")
    bay = Bay(m, left[:2], right[:2])
    hole = [(-0.36, z + 0.14), (0.36, z + 0.14), (0.36, z + 0.80), (-0.36, z + 0.80)]
    frame = [(-w, z - 0.44), (w, z - 0.44), (w, z + h), (-w, z + h)]
    for i in range(4):
        j = (i + 1) % 4
        bay.face([frame[i], frame[j], hole[j], hole[i]], "sandstone")
        m.face([bay.p(*hole[i]), bay.p(*hole[j]), bay.p(*hole[j], -0.15), bay.p(*hole[i], -0.15)], "carving")
    bay.face(hole, "louvre", -0.15)
    bay.rail([(0, z + 0.14, -0.09), (0, z + 0.80, -0.09)], 0.028, "lead")
    m.face([l, r, p(0, 0, h + 0.38)], "carving")
    for a, b in [(-w - 0.14, 0), (0, w + 0.14)]:
        ha = h + 0.41 if a == 0 else h + 0.025
        hb = h + 0.41 if b == 0 else h + 0.025
        m.face(
            [p(a, -0.19, ha), p(b, -0.19, hb), p(b, depth, hb + 0.18), p(a, depth, ha + 0.18)],
            "roof-tiles",
            [(0.11, 0.16), (0.124, 0.16), (0.124, 0.226), (0.11, 0.226)],
        )
