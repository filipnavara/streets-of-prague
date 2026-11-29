"""Queen Anne's Belvedere and the long buildings on either side of the Royal Garden."""

import numpy as np
from shapely.geometry import Polygon, box

from craft import lathe, unit
from masonry import arch, plane_at
from palaces import axis_bays, bays, cornice, pilaster


def summer_palace(f, index):
    a, z, b, top = f.shape.bounds
    if index not in (1, 2, 3, 4):
        if index in (16, 17, 18, 19):
            count = 9 if b - a > 30 else 3
            bays(f, axis_bays(f, count), [(5.08, 3.06, 1.81, "square")], frame="carving", hoods=True)
            cornice(f, 9.43, a, b, 0.32)
            # The enclosed ground-floor hall is recessed behind the arcade.
            centre = f.lift([[(a + b) / 2, 0]])[0][:2]
            rear = plane_at(f.mesh, centre, f.right[:2], b - a, -4.20, 4.12)
            bays(rear, axis_bays(rear, count), [(-2.95, 2.72, 1.52, "round")])
            rear.finish("chapel-stucco")
        return "warm-lime"
    n = 13 if index in (1, 3) else 5
    floor = -4.20
    spring = -0.19
    pitch = (b - a) / n
    half = pitch / 2 - 0.24
    f.cuts.append(box(a - 0.1, floor, b + 0.1, spring + 0.02))
    for x in axis_bays(f, n):
        hole = arch(x, floor, 2 * half, spring - floor + half, "round")
        f.cuts.append(Polygon(hole))
        rim = arch(x, floor, 2 * half + 0.27, spring - floor + half + 0.21, "round")
        f.strip(rim, hole, 0.095, 0.14, "carving")
        # The intrados returns to the interior lip of the arcade.
        arc = hole[2:]
        for left, right in zip(arc[:-1], arc[1:]):
            f.mesh.face([*f.lift([left, right], 0.14), *f.lift([right, left], -0.66)], "sandstone")
    # One shaft at every junction, including just one of the two corner posts.
    for x in np.linspace(a, b, n + 1)[:-1]:
        xx, yy, _ = f.lift([[x, 0]], -0.28)[0]
        lathe(
            f.mesh,
            xx,
            yy,
            [
                (floor, 0.32),
                (floor + 0.16, 0.34),
                (floor + 0.29, 0.28),
                (floor + 0.42, 0.24),
                (spring - 0.52, 0.195),
                (spring - 0.42, 0.26),
                (spring - 0.36, 0.24),
                (spring - 0.22, 0.36),
                (spring, 0.37),
            ],
            "carving",
            12,
        )
        f.ledge(x, spring - 0.08, 0.74, 0.18, 0.16)
    # A stone deck and ceiling carry through to the walls of the inner hall.
    for level, up, mat in [(floor, True, "granite"), (2.52, False, "ivory")]:
        vs = [*f.lift([[a, level], [b, level]], 0.15), *f.lift([[b, level], [a, level]], -4.5)]
        f.mesh.face(vs if up else vs[::-1], mat)
    for level in (floor - 0.23, 2.50, 3.52):
        cornice(f, level, a, b, 0.28)
    # Stone balusters above the colonnade, with square dies over each column.
    for x in np.linspace(a, b, n + 1)[:-1]:
        f.ledge(x, 4.0, 0.59, 0.98, 0.18, "carving")
    for x in axis_bays(f, n):
        for off in (-0.34, -0.11, 0.11, 0.34):
            xx, yy, _ = f.lift([[x + pitch * off, 0]], -0.05)[0]
            lathe(
                f.mesh,
                xx,
                yy,
                [(4.04, 0.115), (4.18, 0.095), (4.34, 0.135), (4.48, 0.11), (4.65, 0.065), (4.83, 0.11)],
                "carving",
                6,
            )
    f.ledge((a + b) / 2, 4.82, b - a, 0.17, 0.21, "carving")
    return "warm-lime"


def hall(f, name, index, ground):
    a, z, b, top = f.shape.bounds
    w = b - a
    if w < 4.4 or top - z < 6:
        return "warm-lime"
    if name == "ball-game-hall":
        if index == 10:
            xs = axis_bays(f, 10, 3.35)
            for x in xs:
                f.opening(
                    x, ground + 0.5, 3.15, 7.52, style="round", infill="palace-glass", frame=0.28, depth=0.44
                )
                # A jointed arch with a carved keystone and sunken spandrels.
                f.relief(
                    [
                        (x - 0.26, ground + 7.84),
                        (x + 0.26, ground + 7.84),
                        (x + 0.37, ground + 8.44),
                        (x - 0.37, ground + 8.44),
                    ],
                    0.36,
                    "carving",
                )
            for x in np.linspace(a + 0.25, b - 0.25, 11):
                pilaster(f, x, ground + 0.1, top - ground - 0.6, 0.94, "carving")
            cornice(f, top - 0.6, a, b, 0.48)
        elif index == 4:
            bays(f, axis_bays(f, 10), [(top - 9.85, 5.38, 2.12, "round")])
        return "ochre-sgraffito"
    count = max(1, round(w / 6.1))
    bays(f, axis_bays(f, count), [(top - 7.1, 4.75, min(w / count * 0.49, 2.8), "round")])
    cornice(f, top - 0.65, a, b, 0.33)
    return "warm-lime"


def belvedere_roof(m, faces):
    # Local long axis from the surveyed east wall. Curved copper sheets turn
    # out at the foot and meet at a straight ridge between the two hipped ends.
    from craft import rod, finial

    ends = faces[17][1]
    edges = np.roll(ends[:, :2], -1, axis=0) - ends[:, :2]
    along = unit(edges[np.argmax(np.linalg.norm(edges, axis=1))])
    across = np.array([along[1], -along[0]])
    corners = np.vstack([faces[i][1][:, :2] for i in (16, 17, 18, 19)])
    origin = (
        np.array(
            [
                (corners @ across).min() + (corners @ across).max(),
                (corners @ along).min() + (corners @ along).max(),
            ]
        )
        / 2
    )
    mid = origin[0] * across + origin[1] * along

    def local(u, v, z):
        return [*(mid + across * u + along * v), z]

    profile = [
        (6.65, 23.25, 10.13),
        (6.63, 23.25, 10.42),
        (6.28, 22.90, 10.75),
        (5.88, 22.5, 11.13),
        (5.46, 22.05, 11.92),
        (4.8, 21.42, 13.03),
        (3.82, 20.4, 14.35),
        (2.67, 19.28, 15.45),
        (1.34, 17.95, 16.18),
        (0.07, 16.64, 16.49),
    ]
    for (w, l, z), (v, k, h) in zip(profile, profile[1:]):
        lower = [local(u, r, z) for u, r in [(-w, -l), (w, -l), (w, l), (-w, l)]]
        upper = [local(u, r, h) for u, r in [(-v, -k), (v, -k), (v, k), (-v, k)]]
        for i in range(4):
            j = (i + 1) % 4
            m.face([lower[i], lower[j], upper[j], upper[i]], "copper")
        for sign in (-1, 1):
            for r in np.linspace(-l, l, 49):
                rod(
                    m,
                    local(sign * (w + 0.016), r, z),
                    local(sign * (v + 0.016), r * k / l, h),
                    0.029,
                    "seam",
                    4,
                )
            for u in np.linspace(-w * 0.8, w * 0.8, 11):
                rod(m, local(u, sign * l, z + 0.02), local(u * v / w, sign * k, h + 0.02), 0.026, "seam", 4)
    rod(m, local(0, -16.66, 16.49), local(0, 16.66, 16.49), 0.085, "seam", 8)
    for sign in (-1, 1):
        x, y, z = local(0, sign * 16.67, 16.50)
        finial(m, x, y, z, 1.10)


def dormer_fronts(m, faces):
    # CityGML divides each dormer and both stair gables into triangular
    # surfaces. One continuous front per gable allows a real window in the seam.
    from shapely.ops import unary_union
    from masonry import Plane

    for ids, dormer in [((3, 4), True), ((9, 10), True), ((15, 16), True), ((20, 21), False)]:
        rings = [faces[i][1] for i in ids]
        f = Plane(m, rings[0])
        f.shape = unary_union([Polygon(f.flat(r)).buffer(0) for r in rings]).buffer(0.025).buffer(-0.025)
        a, z, b, top = f.shape.bounds
        cx = (a + b) / 2
        w = b - a
        if dormer:
            f.opening(cx, z + 0.09, w * 0.64, (top - z) * 0.66, style="round", infill="shutter", frame=0.12)
        else:
            for j in (-1, 0, 1):
                f.opening(
                    cx + j * 0.96,
                    z + 0.18,
                    0.68,
                    1.64 if j == 0 else 1.38,
                    style="round",
                    infill="palace-glass",
                    frame=0.10,
                )
            f.opening(cx, z + 3.40, 0.64, 0.87, style="round", infill="shutter", frame=0.11)
        for sign in (-1, 1):
            # Verge stones cap the rising rake, lifted above the outer face.
            f.relief(
                [
                    (cx + sign * w * 0.5, z + 0.06),
                    (cx, top + 0.06),
                    (cx, top - 0.13),
                    (cx + sign * (w * 0.5 - 0.16), z + 0.05),
                ],
                0.15,
                "carving",
            )
        f.finish("buff-brick")
