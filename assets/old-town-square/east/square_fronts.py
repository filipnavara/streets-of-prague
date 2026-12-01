"""Street elevations of Kinský Palace, the Stone Bell and the old Týn School."""

import itertools

import numpy as np
from craft import lathe, rod
from masonry import arch
from shapely import union_all
from shapely.geometry import Polygon, box


def picture(face, shape, key, depth):
    x, y, r, t = shape.bounds
    face.fill(shape, key, depth, (x, y, r - x, t - y))


def cornice(f, x, z, w):
    for offset, h, d in [(0, 0.12, 0.17), (0.12, 0.17, 0.35), (0.29, 0.09, 0.43)]:
        f.ledge(x, z + offset, w, h, d, "cream")


def palace(f, idx):
    # The 41 m elevation bends at its midpoint, so IPR splits the 13 axes
    # into north and south wall planes. The centre window spans neither cut.
    lo, base, hi, top = f.shape.bounds
    w = hi - lo
    centres = (
        np.array([0.11, 0.26, 0.42, 0.57, 0.72, 0.88])
        if idx == 71
        else np.array([0.058, 0.18, 0.32, 0.47, 0.62, 0.77, 0.91])
    ) * w + lo
    portal = centres[3]
    for i, cx in enumerate(centres):
        if i == 3:
            f.opening(
                cx,
                base + 0.14,
                2.52,
                4.35,
                style="round",
                frame=0.20,
                depth=0.68,
                infill="palace-oak",
                trim="cream",
            )
            for dx in [-1.57, 1.57]:
                foot = f.lift([[cx + dx, base + 0.2]], 0.36)[0]
                lathe(
                    f.mesh,
                    *foot[:2],
                    [
                        (base + 0.18, 0.30),
                        (base + 0.45, 0.29),
                        (base + 0.62, 0.22),
                        (base + 4.14, 0.20),
                        (base + 4.38, 0.29),
                        (base + 4.64, 0.32),
                    ],
                    "cream",
                    10,
                )
        else:
            f.opening(cx, base + 1.23, 1.54, 2.31, frame=0.14, depth=0.29, infill="palace-sash", trim="cream")
            f.ledge(cx, base + 3.64, 1.83, 0.23, 0.21, "cream")
        for z, h in [(base + 6.05, 3.20), (base + 11.59, 2.72)]:
            f.opening(cx, z, 1.78, h, frame=0.14, depth=0.29, infill="palace-sash", trim="cream")
            f.ledge(cx, z - 0.16, 2.04, 0.18, 0.28, "cream")
            cap = Polygon(
                [
                    (cx - 1.11, z + h),
                    (cx + 1.11, z + h),
                    (cx + 0.99, z + h + 0.55),
                    (cx + 0.50, z + h + 0.87),
                    (cx, z + h + 1.12),
                    (cx - 0.48, z + h + 0.88),
                    (cx - 1.00, z + h + 0.56),
                ]
            )
            f.relief(np.array(cap.exterior.coords)[:-1], 0.19, "cream")
            picture(f, cap, "rococo-head", 0.202)
    for z in [base + 4.73, base + 5.33, base + 10.55, top - 0.43]:
        cornice(f, (lo + hi) / 2, z, w + 0.05)
    # Rusticated ground storey below the long balustraded balcony.
    f.bands.append((base, base + 4.7, "cream"))
    for j in np.arange(lo + 0.40, hi, 0.57):
        foot = f.lift([[j, base + 5.52]], 0.40)[0]
        lathe(
            f.mesh,
            *foot[:2],
            [(base + 5.53, 0.08), (base + 5.67, 0.11), (base + 5.88, 0.059), (base + 6.02, 0.089)],
            "cream",
            6,
        )
    f.ledge((lo + hi) / 2, base + 6.01, w, 0.14, 0.53, "cream")
    # Two sculpted triangular tympana sit directly over the entrance axes.
    span = 8.9
    half = span / 2
    shape = Polygon([(portal - half, top - 0.12), (portal + half, top - 0.12), (portal, top + 2.55)])
    f.relief(np.array(shape.exterior.coords)[:-1], 0.26, "cream")
    picture(f, shape, "tympanum", 0.27)
    for dx in [-half, half]:
        rod(
            f.mesh,
            f.lift([[portal + dx, top]], 0.34)[0],
            f.lift([[portal, top + 2.6]], 0.34)[0],
            0.14,
            "cream",
            8,
        )
    for dx in [-half + 1.22, half - 1.22]:
        foot = f.lift([[portal + dx, top + 0.52]], 0.11)[0]
        lathe(
            f.mesh,
            *foot[:2],
            [
                (top + 0.49, 0.18),
                (top + 0.84, 0.16),
                (top + 1.15, 0.22),
                (top + 1.54, 0.12),
                (top + 1.71, 0.15),
                (top + 1.88, 0.05),
            ],
            "cream",
            8,
        )


def school(f):
    lo, base, hi, _top = f.shape.bounds
    w = hi - lo
    eave = base + 10.85
    # Each Venetian gable has a semicircular crown over three rising steps.
    # Retain the surveyed roof behind the screen and follow its two ridge peaks.
    body = box(lo, base, hi, eave)
    lobes = []
    for half in [0, 1]:
        for j, rise in enumerate([0.70, 2.28, 3.9, 2.28, 0.70]):
            span = w / 10
            cx = lo + (half * 5 + j + 0.5) * span
            z = eave + rise
            silhouette = Polygon(arch(cx, eave - 0.15, span + 0.025, z - eave + span * 0.49 + 0.15, "round"))
            lobes.append(silhouette)
            f.ledge(cx - span / 2 + 0.03, eave, 0.13, rise, 0.20, "cream")
            crown = arch(cx, z - 0.05, span, span * 0.55, "round")[2:]
            for p, q in itertools.pairwise(crown):
                rod(f.mesh, f.lift([p], 0.16)[0], f.lift([q], 0.16)[0], 0.084, "cream", 6)
            if j in (1, 2, 3):
                f.opening(cx, eave + 0.28, 0.62, 0.82, frame=0.08, force=True, infill="palace-sash")
    f.shape = union_all([body, *lobes]).buffer(0)
    for j in range(5):
        cx = lo + (j + 0.50) * w / 5
        archway = arch(cx, base - 0.03, w / 5 - 0.48, 4.17, "round")
        f.cuts.append(Polygon(archway))
        f.strip(archway, archway, 0.08, -2.36, "cream")
    for x in [0.07, 0.23, 0.38, 0.62, 0.77, 0.93]:
        cx = lo + w * x
        f.opening(cx, base + 6.38, 1.65, 2.55, infill="palace-sash", trim="cream", frame=0.17)
        f.ledge(cx, base + 6.24, 1.85, 0.13, 0.19)
    cx = (lo + hi) / 2
    panel = Polygon(arch(cx, base + 5.79, 2.56, 4.09, "round"))
    f.relief(np.array(panel.exterior.coords)[:-1], 0.15, "cream")
    picture(f, panel, "assumption", 0.161)
    for z in [base + 4.70, eave - 0.25]:
        cornice(f, cx, z, w)


def stone_bell(f):
    lo, base, hi, top = f.shape.bounds
    w = hi - lo
    for frac in [0.165, 0.50, 0.83]:
        cx = lo + frac * w
        f.opening(
            cx,
            base + 0.14,
            2.22,
            4.70,
            style="pointed",
            frame=0.25,
            infill="palace-oak",
            trim="cream",
            depth=0.49,
        )
        for z, h in [(base + 6.1, 4.32), (base + 12.42, 4.39)]:
            f.opening(
                cx,
                z,
                2.42,
                h,
                style="pointed",
                frame=0.19,
                depth=0.40,
                lights=2,
                infill="palace-sash",
                trim="cream",
            )
            p = arch(cx, z - 0.02, 2.59, h + 0.37, "pointed")
            for a, b in itertools.pairwise(p):
                rod(f.mesh, f.lift([a], 0.16)[0], f.lift([b], 0.16)[0], 0.077, "cream", 6)
            f.ledge(cx, z - 0.13, 2.60, 0.14, 0.26)
    for z in [base + 5.52, base + 11.78, top - 0.5]:
        cornice(f, (lo + hi) / 2, z, w)
    bell = f.lift([[lo + 0.37, base + 5.18]], 0.23)[0]
    lathe(
        f.mesh,
        *bell[:2],
        [
            (bell[2] - 0.43, 0.31),
            (bell[2] - 0.35, 0.34),
            (bell[2] - 0.23, 0.24),
            (bell[2] + 0.08, 0.14),
            (bell[2] + 0.15, 0.06),
        ],
        "gothic",
        16,
    )
