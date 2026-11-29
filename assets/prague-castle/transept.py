"""The nine lights and branching tracery of the great south transept window."""

import math

import numpy as np
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

from craft import rod
from masonry import arch, polygons


def window(f):
    # The survey face is not rectangular: its east pier takes up the final
    # 1.9 m until just below the eaves. Measure the clear span at the sill.
    sill = 17.90
    a, _, b, _ = f.shape.intersection(box(-120, sill, 120, sill + 0.30)).bounds
    x = (a + b) / 2
    w = (b - a) - 0.58
    h = 18.40
    outer = arch(x, sill, w, h, "pointed")
    inner = arch(x, sill + 0.22, w - 0.58, h - 0.64, "pointed")
    f.cuts.append(Polygon(outer))
    f.strip(outer, inner, 0, 0.27, "carving")
    f.strip(inner, inner, 0.27, -0.69, "sandstone")
    clear = Polygon(inner)
    left, base, right, peak = clear.bounds
    span = right - left
    height = peak - base
    paths = []

    def curve(points, thickness):
        pts = np.array(points) * [span, height] + [left, base]
        paths.append(LineString(pts).buffer(thickness, cap_style="flat", join_style="round"))

    def bezier(a, b, c, d, r):
        t = np.linspace(0, 1, 15)[:, None]
        s = 1 - t
        curve(s**3 * a + 3 * s * s * t * b + 3 * s * t * t * c + t**3 * d, r)

    def pointed(cx, z, r, rise):
        for sign in (-1, 1):
            bezier(
                np.array([cx + sign * r, z]),
                np.array([cx + sign * r, z + rise * 0.46]),
                np.array([cx + sign * r * 0.42, z + rise * 0.90]),
                np.array([cx, z + rise]),
                0.074,
            )

    n = 9
    for i in range(1, n):
        u = i / n
        curve([(u, 0), (u, 0.58 if i in (3, 6) else 0.49)], 0.087 if i in (3, 6) else 0.055)
    for i in range(n):
        pointed((i + 0.5) / n, 0.458, 1 / (2 * n), 0.072)
    # Three much larger pointed heads interlace above the individual lancets.
    for centre, rise in [(1 / 6, 0.25), (0.5, 0.32), (5 / 6, 0.25)]:
        pointed(centre, 0.49, 0.162, rise)
    for sign in (-1, 1):
        bezier(
            np.array([0.5 + 0.17 * sign, 0.51]),
            np.array([0.5 + 0.18 * sign, 0.68]),
            np.array([0.5 + 0.31 * sign, 0.71]),
            np.array([0.5 + 0.37 * sign, 0.72]),
            0.104,
        )
        bezier(
            np.array([0.5, 0.79]),
            np.array([0.5 + 0.04 * sign, 0.85]),
            np.array([0.5 + 0.12 * sign, 0.90]),
            np.array([0.5 + 0.12 * sign, 0.95]),
            0.078,
        )
    for cx, z, rx, rz, lobes in [
        (0.50, 0.84, 0.114, 0.086, 4),
        (0.25, 0.739, 0.089, 0.058, 4),
        (0.75, 0.739, 0.089, 0.058, 4),
        (0.50, 0.655, 0.136, 0.094, 5),
        (1 / 6, 0.606, 0.069, 0.054, 3),
        (5 / 6, 0.606, 0.069, 0.054, 3),
    ]:
        tt = np.linspace(0, math.tau, 49)
        scale = 0.82 + 0.18 * np.cos(lobes * tt)
        curve(np.column_stack((cx + rx * scale * np.cos(tt), z + rz * scale * np.sin(tt))), 0.067)
    bars = unary_union(paths).intersection(clear)
    for poly in polygons(bars):
        f.fill(poly, "carving", 0.025)
        for rim in (poly.exterior, *poly.interiors):
            points = np.array(rim.coords)[:-1]
            f.strip(points, points, 0.025, -0.20, "sandstone")
    # The grisaille catches the sky behind the stone. Each strip is one
    # physical light, with dark saddle bars separating its glass panels.
    for i in range(n):
        l = left + i * span / n
        strip = clear.intersection(box(l, base, l + span / n, peak))
        for z in np.arange(base, peak, 3.15):
            pane = strip.intersection(box(l, z, l + span / n, z + 3.15))
            f.fill(pane, "grisaille", -0.70, (l, z, span / n, 3.15))
    a, _, b, top = f.shape.bounds
    for dx in np.linspace(a + 0.25, b - 0.28, 13):
        f.ledge(dx, 36.60, 0.16, 1.03, 0.24, "carving")
    f.ledge((a + b) / 2, 37.6, b - a, 0.25, 0.40, "carving")
    # Cusped gables step up to the central finial above the window head.
    for side in (-1, 1):
        line = np.array([[x + side * w * 0.58, 37.82], [x, 42.42]])
        ends = f.lift(line, 0.18)
        rod(f.mesh, *ends, 0.17, "carving", 6)
        for t in (0.18, 0.36, 0.54, 0.72, 0.88):
            start = (1 - t) * ends[0] + t * ends[1]
            end = start + np.array([0, 0, 0.57])
            rod(f.mesh, start, end, 0.10, "carving", 5)
