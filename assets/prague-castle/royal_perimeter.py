"""The New Royal Palace from the south gardens and the Third Courtyard.

CityGML face IDs on sheet BD3_Prah_7-1. Bay centres are metres from the left
edge of each elevation, read from IPR's summer 2023 photographic survey.
"""

import math

import numpy as np
from shapely.geometry import Point, Polygon

from craft import lathe, rod, unit
from masonry import arch
from palaces import cornice, pediment


# The two long red ranges cross the courtyards. The north range, the south range
# and the southern return of the Court of Honour have dark slate. Short triangular
# hips at the intersections belong to the same cover as their slope.
SLATE_ROOFS = {
    *range(202, 205),
    206,
    *range(209, 212),
    *range(214, 232),
    *range(250, 285),
    308,
    311,
    *range(313, 330),
    *range(332, 336),
    340,
    342,
    *range(344, 376),
    *range(378, 381),
    *range(384, 408),
    409,
}


# These are chimney shells in the survey, complete down to the sloping flashing.
# The little conical section between them belongs to the Holy Cross Chapel.
def roof_material(index, f):
    if index < 202 and not 122 <= index <= 140 and f.normal[2] > 0.98:
        return "lead"
    if index in SLATE_ROOFS:
        return "palace-slate"
    return "pantiles"


BAYS = {
    436: (3.0, 5.9, 8.9, 11.8, 14.9),
    437: (1.1, 3.8, 6.7, 9.6, 12.5),
    439: (1.8, 5.0, 9.6, 14.5, 17.6),
    445: (0.9, 3.4, 6.4, 9.2, 14.1, 17.0),
    446: (2.2, 5.2, 10.4, 14.8, 18.1),
    448: (3.1, 6.1, 9.2, 12.2, 14.7),
    449: (3.1, 5.95, 8.82, 11.66, 14.54),
    450: (3.1, 6.02, 8.85, 11.73, 14.55, 17.22),
    451: (3.1, 6.00, 8.60),
    452: (2.45,),
    453: (3.55, 6.38, 9.30, 12.1, 14.88),
    454: (1.84,),
    455: (3.48, 6.80, 9.51, 12.51, 15.28, 18.37),
    456: (1.83, 5.0, 8.21, 11.78, 14.72, 17.75, 20.84),
    457: (
        1.35,
        4.68,
        7.99,
        11.23,
        15.05,
        18.53,
        22.49,
        25.62,
        28.70,
        31.80,
        35.04,
        38.1,
        41.39,
        44.94,
        48.56,
    ),
    458: (2.93, 6.30, 9.64, 13.0, 17.3, 20.8, 24.4, 27.9, 31.5, 35.6, 38.5, 42.1, 45.2, 48.9, 53.0),
    459: (1.63, 4.75, 9.25, 12.45),
    460: (5.14,),
    461: (1.55, 5.05, 8.12),
    470: (3.50, 8.78, 12.62, 17.07, 21.17, 24.83),
    473: (
        1.35,
        4.73,
        7.94,
        11.27,
        14.56,
        17.95,
        21.33,
        24.62,
        27.88,
        31.18,
        34.77,
        38.1,
        41.33,
        44.71,
        47.62,
    ),
    474: (1.56, 4.7, 7.98, 11.25, 14.5, 17.81, 21.04),
}
# Upper windows blocked up behind the original surrounds on the return toward
# Hradčanské Square. Further along the garden the blind openings are a lower tier.
BLIND = {450: {1: (0, 2, 4), 3: (2, 4)}, 455: {0: (1, 2, 3)}, 459: {1: (1, 2, 3)}, 461: {1: (1,)}}


def moulded_band(f, x, z, w, h, depth, mat):
    """A shallow plaster panel with its narrow bevel and a flat front."""
    outer = arch(x, z, w, h, "square")
    inner = arch(x, z + 0.055, w - 0.11, h - 0.11, "square")
    f.strip(outer, inner, 0.018, depth, mat)
    f.mesh.face(f.lift(inner, depth), mat)


def window(f, x, z, w, h, tier, blind=False):
    frame = 0.13 if tier != 0 else 0.10
    mat = "pale-panel" if blind else ("attic-sash" if tier in (0, 3) else "tall-sash")
    if not f.opening(x, z, w, h, infill=mat, trim="ivory", frame=frame, depth=0.20 if blind else 0.30):
        return
    f.ledge(x, z - 0.105, w + 0.27, 0.13, 0.23, "carving")
    if tier == 2:
        # The principal room windows have shallow segmental hoods on two corbels.
        pediment(f, x, z + h + 0.18, w + 0.46, 0.23, curved=True, mat="cream")
        for sign in (-1, 1):
            f.ledge(x + sign * w * 0.40, z + h + 0.015, 0.15, 0.22, 0.20, "carving")
    elif tier == 1:
        f.ledge(x, z + h + 0.045, w + 0.20, 0.10, 0.15, "cream")


def small_grille(f, x, z, w, h):
    if not f.opening(x, z, w, h, infill="recess", trim="sandstone", frame=0.105, depth=0.29):
        return
    for dx in (-0.29, 0, 0.29):
        f.relief(arch(x + dx * w, z + 0.11, 0.034, h - 0.22, "square"), -0.085, "iron", -0.12)
    f.relief(arch(x, z + h * 0.53, w - 0.22, 0.035, "square"), -0.075, "iron", -0.12)


def portico(f, index, ground):
    a, _, _, _ = f.shape.bounds
    east = index == 470
    centre = a + (18.15 if east else 38.3)
    half = 7.55 if east else 9.3
    left, right = centre - half, centre + half
    deck = 11.32 if east else 11.73
    perimeter = [
        (left, 0.0),
        (right, 0.0),
        (right, 4.62),
        (centre + 3.1, 4.62),
        (centre + 2.60, 3.43),
        (centre - 2.60, 3.43),
        (centre - 3.1, 4.62),
        (left, 4.62),
    ]

    # Tread, soffit and outer fascia around the returns of the balcony.
    def point(p, z):
        return f.lift([[p[0], z]], p[1])[0]

    for z, h, spread, mat in [
        (deck - 0.55, 0.34, 0, "sandstone"),
        (deck - 0.21, 0.15, 0.16, "carving"),
        (deck - 0.06, 0.12, 0.09, "granite"),
    ]:
        for p, q in zip(perimeter, np.roll(perimeter, -1, axis=0)):
            dp = (p[0], p[1] + spread)
            dq = (q[0], q[1] + spread)
            corners = [point(dp, z), point(dq, z), point(dq, z + h), point(dp, z + h)]
            # Direction of the perimeter in (along, outward) is clockwise from above.
            f.mesh.face(corners[::-1], mat)
    edge = perimeter[2:][::-1]
    for start, end in zip(edge, edge[1:]):
        for z, mat in ((deck - 0.55, "warm-lime"), (deck + 0.06, "granite")):
            pts = [point((start[0], 0), z), point((end[0], 0), z), point(end, z), point(start, z)]
            f.mesh.face(pts if z < deck else pts[::-1], mat)
    for sign in (-1, 1):
        for dist in (half - 0.55, 3.42):
            for offset in (-0.37, 0.37):
                x = centre + sign * dist + offset
                xx, yy, _ = f.lift([[x, ground]], 3.9)[0]
                lathe(
                    f.mesh,
                    xx,
                    yy,
                    [
                        (ground - 0.15, 0.40),
                        (ground + 0.15, 0.40),
                        (ground + 0.26, 0.33),
                        (ground + 0.39, 0.34),
                        (ground + 0.51, 0.28),
                        (deck - 1.20, 0.24),
                        (deck - 1.04, 0.31),
                        (deck - 0.85, 0.32),
                        (deck - 0.70, 0.43),
                        (deck - 0.53, 0.43),
                    ],
                    "sandstone",
                    12,
                )
    # Handrails follow the two projecting landings and the recessed centre.
    for p, q in zip(perimeter[1:], perimeter[2:] + perimeter[:1]):
        start, end = np.array(p), np.array(q)
        length = np.linalg.norm(end - start)
        for h in (0.13, 0.99):
            rod(
                f.mesh,
                point(start, deck + h),
                point(end, deck + h),
                0.091 if east else 0.048,
                "carving" if east else "iron",
                6,
            )
        count = max(2, round(length / (0.52 if east else 0.50)))
        for t in (np.arange(count) + 0.5) / count:
            along, out = start + (end - start) * t
            xx, yy, _ = point((along, out), deck)
            if east:
                lathe(
                    f.mesh,
                    xx,
                    yy,
                    [
                        (deck + 0.12, 0.12),
                        (deck + 0.22, 0.14),
                        (deck + 0.33, 0.090),
                        (deck + 0.49, 0.15),
                        (deck + 0.60, 0.13),
                        (deck + 0.79, 0.060),
                        (deck + 0.94, 0.12),
                    ],
                    "carving",
                    6,
                )
            else:
                rod(
                    f.mesh,
                    point((along, out), deck + 0.13),
                    point((along, out), deck + 0.99),
                    0.026,
                    "iron",
                    5,
                )
                # Gilt scrolls alternate with the dark verticals.
                t0 = np.linspace(0, math.tau, 13)
                s = (end - start) / length
                vs = [
                    point(
                        start + (end - start) * t + s * (0.18 * math.cos(th)),
                        deck + 0.55 + 0.29 * math.sin(th),
                    )
                    for th in t0
                ]
                for m, n in zip(vs, vs[1:]):
                    rod(f.mesh, m, n, 0.021, "gold", 4)
    for sign in (-1, 1):
        for off in (half - 0.30, 3.15):
            xx, yy, _ = point((centre + sign * off, 4.28), deck)
            lathe(
                f.mesh,
                xx,
                yy,
                [
                    (deck + 0.04, 0.27),
                    (deck + 1.04, 0.27),
                    (deck + 1.13, 0.34),
                    (deck + 1.23, 0.23),
                    (deck + 1.39, 0.12),
                    (deck + 1.50, 0.23),
                    (deck + 1.66, 0.27),
                    (deck + 1.90, 0.10),
                    (deck + 2.01, 0.045),
                ],
                "carving",
                8,
            )
    for n, x in enumerate((centre - 4.95, centre, centre + 4.95)):
        width = 2.28 if n == 1 else 1.64
        f.opening(
            x,
            ground + 0.03,
            width,
            3.65 if n == 1 else 3.14,
            infill="panel-door",
            trim="sandstone",
            frame=0.20,
            depth=0.54,
        )
    return left, right


def elevation(f, index, ground, ground_at):
    if index not in BAYS:
        return None
    a, z, b, top = f.shape.bounds
    xs = np.array(BAYS[index]) + a
    # The belt below the main storeys stays level across the entire south front.
    # Its exposed height changes by over twelve metres between stairs and garden.
    f.bands.append((z - 0.1, top - 17.45, "garden-plinth"))
    f.bands.append((top - 17.45, top - 13.42, "warm-lime"))
    porch = portico(f, index, ground) if index in (470, 473) else None
    rows = [
        (top - 2.5, 1.56, 1.49),
        (top - 7.36, 2.66, 1.46),
        (top - 12.53, 3.53, 1.62),
        (top - 16.64, 2.02, 1.46),
    ]
    for j, x in enumerate(xs):
        base = ground_at(x)
        for tier, (sill, h, w) in enumerate(rows):
            if sill + 0.15 < base or (porch and tier == 3 and porch[0] - 0.25 < x < porch[1] + 0.25):
                continue
            window(f, x, sill, w, h, tier, j in BLIND.get(index, {}).get(tier, ()))
        if index in (456, 457, 458, 459, 461):
            if index == 456 or (index == 457 and j < 4):
                small_grille(f, x, 5.23, 1.28, 1.68)
                if j not in (0, 3, 5) and base < 2.5:
                    small_grille(f, x, 2.35, 0.79, 1.10)
            elif 2.35 > base:
                # Filled-in, white-painted basement frames visible from the Ramparts.
                f.opening(
                    x, 2.55, 1.48, 2.87, infill="pale-panel", trim="chapel-stucco", frame=0.115, depth=0.095
                )
                if j % 4 == 2 and base + 0.48 < 1.8:
                    small_grille(f, x, base + 0.48, 0.59, 0.62)
    for j in range(1, len(xs)):
        x = (xs[j] + xs[j - 1]) / 2
        # Recessed bays are separated by broad, lightly projecting bands of stucco.
        if index >= 456 or j in (1, len(xs) - 1):
            moulded_band(f, x, top - 16.98, 0.52, 13.86, 0.09, "chapel-stucco")
    for level, depth in [(top - 17.45, 0.27), (top - 8.84, 0.13), (top - 3.09, 0.44), (top - 0.53, 0.36)]:
        cornice(f, level, a, b, depth, "cream")
    # Square consoles in the attic frieze align with window axes below.
    for x in (xs[:-1] + xs[1:]) / 2:
        f.ledge(x, top - 1.03, 0.47, 0.61, 0.185, "carving")
    # Downpipes run across courses and terminate at the actual grade of this bay.
    if b - a > 17:
        for x in [a + 0.40] + ([a + 0.535 * (b - a)] if b - a > 42 else []):
            low = ground_at(x) + 0.16
            high = top - 0.18
            pipe = lambda s, h: f.lift([[s, h]], 0.27)[0]
            rod(f.mesh, pipe(x, low + 0.34), pipe(x, high - 1.03), 0.079, "seam", 7)
            rod(f.mesh, pipe(x, high - 1.03), pipe(x + 0.24, high - 0.75), 0.08, "seam", 7)
            rod(f.mesh, pipe(x + 0.24, high - 0.75), pipe(x + 0.24, high), 0.08, "seam", 7)
            rod(f.mesh, pipe(x, low + 0.34), f.lift([[x, low]], 0.47)[0], 0.08, "seam", 7)
    return "imperial-lime"


def chimney_cap(mesh, ring):
    # Keep the whole surveyed shaft. Its stone lip overhangs the four walls,
    # with the dark flue slot just below the metal cover on the long sides.
    from shapely.geometry.polygon import orient

    p = np.array(orient(Polygon(ring[:, :2]), 1).exterior.coords[:-1])
    if len(p) != 4:
        return
    z = float(ring[:, 2].mean())
    dirs = np.roll(p, -1, axis=0) - p
    lengths = np.linalg.norm(dirs, axis=1)
    if min(lengths) < 0.4 or max(lengths) > 5:
        return
    centre = p.mean(0)
    cap = centre + (p - centre) * (1 + 0.18 / min(lengths))
    for n, (a, b) in enumerate(zip(cap, np.roll(cap, -1, axis=0))):
        mesh.wall(a, b, z - 0.16, z + 0.065, "granite")
        if lengths[n] < max(lengths) * 0.80:
            continue
        left, right = p[n], p[(n + 1) % len(p)]
        out = unit(np.array([dirs[n, 1], -dirs[n, 0]])) * 0.014
        mesh.wall(
            0.89 * left + 0.11 * right + out, 0.11 * left + 0.89 * right + out, z - 0.49, z - 0.23, "recess"
        )
    mesh.face([[*v, z + 0.065] for v in cap], "lead")


def slate_vents(f):
    # Low hooded attic vents, photographed close to the foot of each slope.
    if not 0.40 < f.normal[2] < 0.97:
        return
    a, b, c, d = f.shape.bounds
    eave = 24.84
    along = f.right[:2]
    out = unit(f.normal[:2])
    for height in (eave + 1.6, eave + 6.4):
        # The higher row belongs to the taller north range.
        if height > 30 and f.lift([[0, d]])[0, 2] < 35.5:
            continue
        v = (height - f.origin[2]) / f.up[2]
        if not b < v < d:
            continue
        phase = f.origin @ f.right
        pitch = 8.75
        for n in range(math.floor((a + phase) / pitch), math.ceil((c + phase) / pitch)):
            u = (n + 0.45) * pitch - phase
            front = f.lift([[u, v]])[0]

            if not f.shape.covers(Point(u, v)):
                continue

            def pt(x, y, z):
                return [*(front[:2] + along * x + out * y), front[2] + z]

            # Rolled zinc cheeks and a low projecting cap follow the roof pitch.
            lo, hi = -0.11, 0.65
            left, right = pt(-0.46, 0, lo), pt(0.46, 0, lo)
            shoulder_r, shoulder_l = pt(0.41, 0, 0.44), pt(-0.41, 0, 0.44)
            crest = pt(0, 0.025, hi)
            f.mesh.face([left, right, shoulder_r, crest, shoulder_l], "recess")
            back = pt(0, -1.12, 0.78)
            f.mesh.face([left, shoulder_l, back], "lead")
            f.mesh.face([shoulder_r, right, back], "lead")
            f.mesh.face([shoulder_l, crest, back], "slate")
            f.mesh.face([crest, shoulder_r, back], "slate")
