"""The Old Town Hall tower, astronomical clock and projecting chapel."""

import itertools
import math

import numpy as np
from craft import at, band, drum, edges, finial, lathe, panel, rect, rod
from hall_fronts import Plane, arch, cornice, surveyed_ranges
from shapely.geometry import Polygon


def wall(mesh, a, b, low, high):
    return Plane(mesh, np.array([at(a, low), at(b, low), at(b, high), at(a, high)]))


def disk(face, cx, z, radius, depth, image, surround):
    angle = np.linspace(0, math.tau, 80, endpoint=False)
    circle = np.column_stack((np.cos(angle), np.sin(angle)))

    def ring(r):
        return [cx, z] + r * circle

    for inner, outer, d1, d2, mat in surround:
        if mat != "carved-rim":
            face.strip(ring(outer * radius), ring(inner * radius), depth + d2, depth + d1, mat)
            continue
        for a, b in edges(circle):
            strip = [(a, outer, d2), (b, outer, d2), (b, inner, d1), (a, inner, d1)]
            pts = [face.lift([[cx, z] + v * r * radius], depth + d)[0] for v, r, d in strip]
            uv = [(0.5 + v[0] * r / 2.52, 0.5 - v[1] * r / 2.52) for v, r, _ in strip]
            face.mesh.face(pts, image + "-rim", uv)
    # A triangle fan puts the complete photograph on the circular dial without distortion.
    for a, b in edges(circle):
        face.mesh.face(
            face.lift([[cx, z], [cx, z] + radius * a, [cx, z] + radius * b], depth),
            image,
            [(0.5, 0.5), (0.5 + 0.5 * a[0], 0.5 - 0.5 * a[1]), (0.5 + 0.5 * b[0], 0.5 - 0.5 * b[1])],
        )


def tower(m):
    x, y = -1.18, -1.32
    for a, b in edges(rect(x, y, 9.70, 9.78)):
        face = wall(m, a, b, -0.16, 39.6)
        mid = (face.shape.bounds[0] + face.shape.bounds[2]) / 2
        for z in [19.9, 29.3]:
            face.opening(mid, z, 1.22, 3.54, frame=0.17, infill="glazing", trim="sandstone", depth=0.45)
            face.ledge(mid, z - 0.14, 1.48, 0.15, 0.19)
        face.finish("rubble")
    band(m, x, y, 10.18, 10.2, 39.34, 0.40)
    for a, b in edges(rect(x, y, 9.84, 9.87)):
        face = wall(m, a, b, 39.70, 46.63)
        mid = (face.shape.bounds[0] + face.shape.bounds[2]) / 2
        face.opening(mid, 39.93, 1.40, 1.25, style="round", infill="chapel-glass", frame=0.14)
        face.ledge(mid, 41.08, 4.76, 0.18, 0.17)
        disk(
            face,
            mid,
            43.55,
            2.18,
            0.12,
            "clock-face",
            [(1, 1.06, 0, 0.13, "carving"), (1.06, 1.10, 0.13, 0, "sandstone")],
        )
        for end, r, w in [(0.94, 1.76, 0.048), (-0.98, 1.17, 0.085)]:
            dx, dz = math.sin(end), math.cos(end)
            hand = [
                (mid - 0.10 * dx - w * dz, 43.55 - 0.10 * dz + w * dx),
                (mid + dx * r - w * dz * 0.4, 43.55 + dz * r + w * dx * 0.4),
                (mid + dx * (r + 0.09), 43.55 + dz * (r + 0.09)),
                (mid + dx * r + w * dz * 0.4, 43.55 + dz * r - w * dx * 0.4),
                (mid - 0.10 * dx + w * dz, 43.55 - 0.10 * dz - w * dx),
            ]
            face.relief(hand, 0.215, "gold", 0.173)
        face.finish("rubble")
    band(m, x, y, 10.12, 10.15, 46.55, 0.40)
    band(m, x, y, 10.75, 10.78, 46.92, 0.34, "sandstone")
    gallery = rect(x, y, 10.52, 10.54)
    drum(m, rect(x, y, 8.15, 8.20), 47.23, 49.70, "recess")
    for a, b in edges(gallery):
        face = wall(m, a, b, 47.25, 49.64)
        lo, _, hi, _ = face.shape.bounds
        for j in range(8):
            centre = lo + (j + 0.5) * (hi - lo) / 8
            hole = arch(centre, 47.25, 0.99, 1.92, "pointed")
            face.cuts.append(Polygon(hole))
            face.strip(hole, hole, 0, -0.24, "sandstone")
            face.ledge(centre, 47.28, 1.17, 0.23, 0.14)
            for dx in [-0.27, 0, 0.27]:
                face.ledge(centre + dx, 47.5, 0.075, 0.53, 0.04)
            face.ledge(centre, 48.01, 1.08, 0.12, 0.08)
            p = face.lift([[centre, 46.72]], -0.08)[0]
            m.turned(p[:2], [(46.30, 0.09), (46.55, 0.20), (46.83, 0.24)], "sandstone", 6)
        face.finish("coursed")
    band(m, x, y, 10.93, 10.96, 49.55, 0.3)
    # A steep hipped crown with a short ridge and a gilt finial at either end.
    bottom = rect(x, y, 10.55, 10.55)
    ridge = np.array([[x - 1.48, y, 59.6], [x + 1.48, y, 59.6]])
    m.face([at(bottom[0], 49.83), at(bottom[1], 49.83), ridge[1], ridge[0]], "slate")
    m.face([at(bottom[1], 49.83), at(bottom[2], 49.83), ridge[1]], "slate")
    m.face([at(bottom[2], 49.83), at(bottom[3], 49.83), ridge[0], ridge[1]], "slate")
    m.face([at(bottom[3], 49.83), at(bottom[0], 49.83), ridge[0]], "slate")
    for p in ridge:
        finial(m, *p, 1.55)
    for cx, cy in rect(x, y, 9.60, 9.60):
        lathe(
            m, cx, cy, [(46.8, 0.66), (47.5, 0.89), (49.85, 0.83), (50.15, 1.04), (54.45, 0.07)], "slate", 8
        )
        finial(m, cx, cy, 54.44, 1.22)

    # Small slate dormers break the long slopes above the gallery.
    for a, b in edges(rect(x, y, 8.86, 8.86)):
        mid = (a + b) / 2
        right = (b - a) / np.linalg.norm(b - a)
        out = np.array([right[1], -right[0]])
        tip = at(mid - 0.64 * out, 52.92)
        corners = [at(mid - 0.54 * right, 51.25), at(mid + 0.54 * right, 51.25), at(mid, 52.19)]
        m.face(corners, "dark-stone")
        m.face([corners[1], tip, corners[2]], "slate")
        m.face([corners[2], tip, corners[0]], "slate")


def chapel(m):
    # The bay hangs above the pavement on a tapering stone corbel.
    east = 8.15
    a, b = np.array([4.3, -6.29]), np.array([east, -6.29])

    def lancet(a, b, w):
        face = wall(m, a, b, -0.13, 16.52)
        mid = (face.shape.bounds[0] + face.shape.bounds[2]) / 2
        face.opening(
            mid, 6.27, w, 7.50, style="pointed", frame=0.21, depth=0.34, lights=2, infill="chapel-glass"
        )
        face.opening(mid, 0.16, 1.1, 2.40, style="round", infill="oak-door")
        cornice(face, 15.78)
        face.finish("coursed")

    lancet(a, b, 2.0)
    for low, high in [(-6.29, -2.63), (1.54, 3.19)]:
        lancet(np.array([east, low]), np.array([east, high]), (high - low) * 0.72)
    roof = rect(6.11, -1.55, 4.17, 9.55)
    for a, b in edges(roof):
        m.face([at(a, 16.50), at(b, 16.50), (5.0, -0.75, 20.15)], "slate")
    centre = np.array([8.02, -0.55])
    angles = np.radians([-90, -54, -18, 18, 54, 90])
    outline = centre + 2.99 * np.column_stack((np.cos(angles), np.sin(angles)))
    for a, b in itertools.pairwise(outline):
        m.face([at(centre, 3.15), at(b, 6.25), at(a, 6.25)], "sandstone")
        face = wall(m, a, b, 6.25, 15.67)
        mid = (face.shape.bounds[0] + face.shape.bounds[2]) / 2
        face.opening(
            mid, 8.07, 1.50, 6.28, style="pointed", frame=0.13, depth=0.23, lights=2, infill="chapel-glass"
        )
        for z, h in [(6.33, 0.24), (7.7, 0.26), (14.43, 0.17), (15.29, 0.29)]:
            face.ledge(mid, z, np.linalg.norm(b - a) + 0.09, h, 0.14)
        # Carved escutcheon in the spandrel.
        face.relief(
            [(mid - 0.32, 7.47), (mid - 0.30, 6.99), (mid, 6.79), (mid + 0.30, 6.99), (mid + 0.32, 7.47)],
            0.16,
            "carving",
        )
        face.finish("coursed")
        m.face([at(a, 15.65), at(b, 15.65), at(centre, 21.5)], "slate")
        lathe(
            m,
            *a,
            [
                (6.3, 0.19),
                (6.64, 0.24),
                (7.78, 0.17),
                (13.79, 0.15),
                (14.27, 0.21),
                (15.52, 0.14),
                (16.40, 0.025),
            ],
            "carving",
            8,
        )
    finial(m, *centre, 21.4, 1.18)


def orloj(m):
    cx, fy = -1.1, -8.04
    face = wall(m, (-5.95, fy), (3.72, fy), -0.19, 16.65)
    centre = cx + 5.95  # Plane's horizontal coordinates start at its first corner.
    face.opening(centre, 0.02, 1.05, 2.02, style="pointed", depth=0.26, frame=0.17, infill="oak-door")
    for offset in [-1.00, 1.00]:
        face.opening(
            centre + offset, 10.40, 0.98, 1.32, depth=0.18, infill="apostle-shutter", trim="sandstone"
        )
    face.finish("coursed")
    for xx in [-5.95, 3.72]:
        a, b = [(xx, fy), (xx, -5.7)]
        wall(m, a if xx > cx else b, b if xx > cx else a, -0.16, 16.6).finish("coursed")
    m.box(-6.03, fy - 0.10, 3.79, -5.83, 16.52, 16.75, "carving")
    # Two independent dial plates on their carved, stepped circular surrounds.
    mouldings = [
        (1, 1.025, 0, 0.04, "carved-rim"),
        (1.025, 1.08, 0.04, 0.02, "carved-rim"),
        (1.08, 1.14, 0.02, 0.15, "carved-rim"),
        (1.14, 1.17, 0.15, 0.13, "carved-rim"),
        (1.17, 1.23, 0.13, -0.09, "carved-rim"),
        (1.23, 1.23, -0.09, -0.23, "dark-stone"),
    ]
    for z, r, key in [(3.67, 1.66, "calendar"), (7.67, 1.82, "astrolabe")]:
        disk(face, centre, z, r, 0.23, key, mouldings)
        for t in np.linspace(0, math.tau, 44, endpoint=False):
            u, v = math.cos(t), math.sin(t)
            p = face.lift([[centre + 1.12 * r * u, z + 1.12 * r * v]], 0.35)[0]
            m.turned(p[:2], [(p[2] - 0.047, 0.044), (p[2], 0.067), (p[2] + 0.057, 0.022)], "dark-stone", 5)
    # Project the carved spandrels onto the shallow case behind each separate
    # ring. Their mouldings join the cornice and the vertical stone staves.
    for z, r, name in [(3.67, 1.66, "calendar"), (7.67, 1.82, "astrolabe")]:
        width = 2.46 * r
        crop = (centre - 1.26 * r, z - 1.26 * r, 2.52 * r, 2.52 * r)
        outer = Polygon(arch(centre, z - 1.21 * r, width, 2.43 * r, "square"))
        face.fill(outer, name + "-rim", 0.12, crop)
    for x in (cx - 3.75, cx + 3.86):
        ledge = wall(m, (x - 0.86, fy - 0.15), (x + 0.86, fy - 0.15), -0.16, 6.42)
        ledge.finish("coursed")
        cornice(ledge, 6.24, 0.30)
    for dx, col in [(-0.42, "flag-blue"), (0.42, "flag-red")]:
        x = centre + 3.60 + dx
        face.relief(
            [(x - 0.26, 8.76), (x + 0.26, 8.76), (x + 0.22, 8.36), (x, 8.14), (x - 0.22, 8.36)], 0.17, col
        )
    for offset in [-2.60, -2.37, 2.37, 2.60]:
        lathe(
            m,
            cx + offset,
            fy - 0.21,
            [
                (0, 0.16),
                (1.08, 0.17),
                (1.18, 0.13),
                (5.54, 0.12),
                (5.67, 0.20),
                (6.22, 0.13),
                (9.43, 0.11),
                (9.65, 0.21),
                (9.88, 0.12),
                (12.47, 0.10),
            ],
            "dark-stone",
            8,
        )
    for side in (-1, 1):
        for centre_z in (4.11, 8.57):
            u = cx + side * 2.44
            for dx in [-0.27, 0.27]:
                lathe(
                    m,
                    u + dx,
                    fy - 0.26,
                    [
                        (centre_z - 0.66, 0.089),
                        (centre_z + 0.58, 0.071),
                        (centre_z + 0.70, 0.12),
                        (centre_z + 0.89, 0.022),
                    ],
                    "dark-stone",
                    6,
                )
    for z, w in [(1.48, 4.28), (1.70, 4.12), (5.67, 5.47), (9.84, 4.42), (10.16, 3.89)]:
        m.box(cx - w / 2, fy - 0.45, cx + w / 2, fy + 0.02, z, z + 0.13, "dark-stone")
    panel(m, cx - 2.70, cx + 2.70, fy - 0.46, 5.48, 5.78, "clock-carving")
    for dx in [-2.49, -1.7, -0.85, 0, 0.85, 1.7, 2.49]:
        x = cx + dx
        m.face(
            [
                (x - 0.13, fy - 0.45, 5.53),
                (x + 0.13, fy - 0.45, 5.53),
                (x + 0.10, fy - 0.10, 5.18),
                (x - 0.10, fy - 0.10, 5.18),
            ][::-1],
            "dark-stone",
        )
    # Carved figures flank the dials. Each keeps its photographed robes on a
    # convex silhouette, which casts its own shadow onto the masonry behind it.
    for row, (base, height) in enumerate([(2.69, 1.52), (8.07, 1.24)]):
        for j, offset in enumerate([-2.81, -2.18, 2.19, 2.82]):
            figure(m, cx + offset, fy - 0.42, base, height, j + 4 * row)
    for xx in np.linspace(cx - 2.65, cx + 2.65, 13):
        rod(m, (xx, fy - 0.60, 5.79), (xx, fy - 0.60, 6.38), 0.020, "iron", 5)
    rod(m, (cx - 2.67, fy - 0.60, 6.38), (cx + 2.67, fy - 0.60, 6.38), 0.034, "iron")
    for xx in [cx - 2.65, cx + 2.65]:
        rod(m, (xx, fy - 0.60, 6.38), (xx, fy - 0.03, 6.38), 0.034, "iron")
    # Ogee copper canopy with a gold lip, ribs and a dark underside.
    pts = []
    for t in np.linspace(-1, 1, 39):
        z = 11.87 + 1.62 * (1 - abs(t) ** 1.4) ** 1.55 + 0.27 * math.exp(-abs(t) * 13)
        pts.append((cx + 2.89 * t, z))
    for (a, z), (b, q) in itertools.pairwise(pts):
        p = [(a, fy + 0.12, z + 0.14), (a, fy - 1.11, z), (b, fy - 1.11, q), (b, fy + 0.12, q + 0.14)]
        m.face(p, "copper")
        m.face(p[::-1], "dark-stone")
        rod(m, p[1], p[2], 0.057, "gold", 6)
    for xx in [cx - 2.63, cx + 2.63]:
        rod(m, (xx, fy - 0.12, 10.15), (xx, fy - 0.98, 11.92), 0.10, "sandstone")
    panel(m, cx - 0.48, cx + 0.48, fy - 0.24, 10.27, 11.28, "angel")
    lathe(
        m,
        cx,
        fy + 0.27,
        [(13.50, 0.46), (13.72, 0.56), (13.93, 0.44), (14.9, 0.37), (15.15, 0.49), (18.66, 0.08)],
        "copper",
        4,
        math.pi / 4,
    )
    finial(m, cx, fy + 0.27, 18.64, 0.8)


def figure(m, x, y, z, h, idx):
    # Width profile in fractions of the figure height. A convex front gives
    # the drapery and face volume even when seen from the neighbouring bay.
    rows = [
        (0, 0.15),
        (0.10, 0.18),
        (0.43, 0.16),
        (0.61, 0.19),
        (0.69, 0.17),
        (0.73, 0.09),
        (0.77, 0.085),
        (0.87, 0.098),
        (0.98, 0.065),
        (1, 0.024),
    ]
    for (a, wa), (b, wb) in itertools.pairwise(rows):
        for left, right in [(-1, -0.53), (-0.53, 0), (0, 0.53), (0.53, 1)]:
            strip = [(a, wa, left), (a, wa, right), (b, wb, right), (b, wb, left)]
            pts = [
                (x + s * w * h, y - 0.14 * h * math.sqrt(max(0, 1 - s * s)), z + v * h) for v, w, s in strip
            ]
            uv = [((idx % 4 + 0.5 + s * w / 0.43) / 4, (idx // 4 + 1 - v) / 2) for v, w, s in strip]
            m.face(pts, "effigies", uv)
    lathe(m, x, y, [(z - 0.36, 0.09), (z - 0.19, 0.20), (z - 0.06, 0.24), (z, 0.22)], "dark-stone", 8)


def build(m):
    surveyed_ranges(m)
    tower(m)
    chapel(m)
    orloj(m)
