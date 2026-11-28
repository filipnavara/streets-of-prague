"""Masonry and real apertures for the nave, crossing drum and municipal belfry.

Each elevation runs left to right as viewed from outside. Windows use metres
along the wall and absolute model heights, so their floors follow the square.
"""

import math
from itertools import pairwise

import numpy as np
from craft import at, rod

STONE = "carving"


class Bay:
    def __init__(self, m, left, right):
        self.m = m
        left, right = np.array(left), np.array(right)
        self.width = np.linalg.norm(right - left)
        self.along = (right - left) / self.width
        self.out = np.array([self.along[1], -self.along[0]])
        self.mid = (left + right) / 2

    def p(self, u, z, d=0):
        return at(self.mid + u * self.along + d * self.out, z)

    def face(self, profile, material, d=0, uv=None):
        self.m.face([self.p(u, z, d) for u, z in profile], material, uv)

    def band(self, left, right, z, h, depth, material=STONE):
        corners = [(left, z), (right, z), (right, h), (left, h)]
        self.face(corners, material, depth)
        for (u, v), (x, y) in zip(corners, corners[1:] + corners[:1]):
            self.m.face([self.p(u, v), self.p(x, y), self.p(x, y, depth), self.p(u, v, depth)], material)

    def rail(self, points, r, mat):
        for start, end in pairwise(points):
            rod(self.m, self.p(*start), self.p(*end), r, mat, 6)

    def pilaster(self, u, base, top, width, paired=False):
        # Engaged shafts with a moulded base, carved capitals and projecting abaci.
        shifts = (-width * 0.32, width * 0.32) if paired else (0,)
        half = width * (0.27 if paired else 0.5)
        for shift in shifts:
            x = u + shift
            for z0, z1, w, d, mat in [
                (base, base + 0.34, half + 0.15, 0.32, "sandstone"),
                (base + 0.34, base + 0.54, half + 0.12, 0.41, STONE),
                (base + 0.54, top - 0.69, half, 0.26, "plaster"),
                (top - 0.69, top - 0.52, half + 0.06, 0.34, STONE),
                (top - 0.52, top - 0.16, half + 0.13, 0.39, STONE),
                (top - 0.16, top, half + 0.20, 0.50, STONE),
            ]:
                self.band(x - w, x + w, z0, z1, d, mat)
            # Ionian scrolls and foliage from the matching south-elevation capital.
            w = half + 0.12
            self.face(
                [(x - w, top - 0.51), (x + w, top - 0.51), (x + w, top - 0.17), (x - w, top - 0.17)],
                "nave-capital",
                0.395,
            )

    def opening(
        self,
        bottom,
        top,
        sill,
        spring,
        radius,
        rise,
        *,
        depth=0.53,
        fill="glass",
        hood=True,
    ):
        """Build this wall course around its opening, down the reveal to its filling."""
        w = self.width / 2
        angles = np.linspace(0, math.pi, 15)

        def outline(r, b, s, h):
            return [(-r, b), (r, b), *((r * math.cos(a), s + h * math.sin(a)) for a in angles)]

        edge = outline(radius, sill, spring, rise)
        # The side piers, spandrels and apron close up to the arch, including
        # the entire thickness of the reveal. No wall crosses the aperture.
        self.face([(-w, bottom), (w, bottom), (w, sill), (-w, sill)], "plaster")
        self.face([(-w, sill), (-radius, sill), (-radius, top), (-w, top)], "plaster")
        self.face([(radius, sill), (w, sill), (w, top), (radius, top)], "plaster")
        for (u, z), (x, h) in pairwise(edge[2:]):
            self.face([(x, h), (u, z), (u, top), (x, top)], "plaster")

        def rim(r, b, s, h, d):
            return [self.p(x, z, d) for x, z in outline(r, b, s, h)]

        rings = [
            rim(radius + 0.27, sill - 0.18, spring, rise + 0.27, -0.015),
            rim(radius + 0.27, sill - 0.18, spring, rise + 0.27, 0.16),
            rim(radius + 0.18, sill - 0.12, spring, rise + 0.18, 0.27),
            rim(radius, sill, spring, rise, 0.16),
            rim(radius - 0.09, sill + 0.055, spring, rise - 0.07, -depth),
        ]
        for outer, inner in pairwise(rings):
            for i in range(len(inner)):
                j = (i + 1) % len(inner)
                self.m.face([outer[i], outer[j], inner[j], inner[i]], STONE)
        r = radius - 0.09
        floor = sill + 0.055
        apex = spring + rise - 0.07
        if fill == "bell":
            # Individual pitched boards leave gaps into the chamber.
            for z in np.arange(floor + 0.23, apex - 0.10, 0.39):
                h = z + 0.19
                half = r * math.sqrt(max(0, 1 - (max(0, h - spring) / (apex - spring)) ** 2))
                self.m.face(
                    [
                        self.p(-half, z, -depth + 0.12),
                        self.p(half, z, -depth + 0.12),
                        self.p(half, h, -depth - 0.08),
                        self.p(-half, h, -depth - 0.08),
                    ],
                    "louvre",
                )
                self.m.face(
                    [
                        self.p(-half, h, -depth - 0.08),
                        self.p(half, h, -depth - 0.08),
                        self.p(half, h + 0.045, -depth - 0.08),
                        self.p(-half, h + 0.045, -depth - 0.08),
                    ],
                    "oak",
                )
            self.rail([(0, floor, -depth + 0.17), (0, apex, -depth + 0.17)], 0.055, "iron")
        else:
            bounds = {
                "glass": ("drum-bay", (0.39, 0.28, 0.61, 0.84)),
                "watch": ("watch-room", (0.34, 0.18, 0.65, 0.78)),
                "door": ("oak", (0, 0, 1, 1)),
                "vent": ("watch-room", (0.34, 0.25, 0.65, 0.68)),
            }
            tex, (u0, v0, u1, v1) = bounds[fill]
            back = outline(r, floor, spring, rise - 0.07)
            self.m.face(
                rings[-1],
                tex,
                [
                    (u0 + (x / r + 1) * 0.5 * (u1 - u0), v1 - (z - floor) / (apex - floor) * (v1 - v0))
                    for x, z in back
                ],
            )
            if fill == "door":
                for sign in (-1, 1):
                    for z in (floor + 0.3, spring - 0.88):
                        x = sign * r * 0.5
                        hw = r * 0.36
                        self.face(
                            [(x - hw, z), (x + hw, z), (x + hw, z + 0.67), (x - hw, z + 0.67)],
                            "oak-bead",
                            -depth + 0.045,
                        )
                    self.rail(
                        [
                            (sign * 0.14, floor + 1.04, -depth + 0.12),
                            (sign * 0.14, floor + 1.28, -depth + 0.12),
                        ],
                        0.042,
                        "gold",
                    )
                self.rail([(0, floor, -depth + 0.04), (0, spring, -depth + 0.04)], 0.032, "oak-bead")
            else:
                for frac in (-0.44, 0.44) if r > 1 else (0,):
                    x = frac * r
                    self.rail(
                        [
                            (x, floor, -depth + 0.04),
                            (x, spring + (apex - spring) * math.sqrt(1 - frac**2), -depth + 0.04),
                        ],
                        0.034,
                        "iron",
                    )
                for z in np.arange(floor + 0.95, spring + 0.01, 1.12):
                    self.rail([(-r, z, -depth + 0.05), (r, z, -depth + 0.05)], 0.035, "iron")
        self.band(-radius - 0.34, radius + 0.34, sill - 0.22, sill - 0.055, 0.37)
        if hood:
            # Fill the tympanum between the curved drip mould and the arch.
            # Follow the curve with a stepped, solid stone cornice.
            xs = np.linspace(-radius * 1.26, radius * 1.26, 13)
            crown = spring + rise + 0.29 + 0.68 * (1 - (xs / (radius * 1.26)) ** 2)
            for (x, z), (u, h) in pairwise(zip(xs, crown)):
                self.face(
                    [(x, spring + rise + 0.22), (u, spring + rise + 0.22), (u, h), (x, z)],
                    "nave-hood",
                    0.12,
                    [
                        (0.5 + x / (radius * 2.52), 1),
                        (0.5 + u / (radius * 2.52), 1),
                        (0.5 + u / (radius * 2.52), 1 - (h - spring - rise - 0.22)),
                        (0.5 + x / (radius * 2.52), 1 - (z - spring - rise - 0.22)),
                    ],
                )
                for (v, d), (vv, dd) in pairwise(
                    [(-0.12, 0.11), (-0.09, 0.29), (0.0, 0.41), (0.10, 0.41), (0.14, -0.03)]
                ):
                    self.m.face(
                        [
                            self.p(x, z + v, d),
                            self.p(u, h + v, d),
                            self.p(u, h + vv, dd),
                            self.p(x, z + vv, dd),
                        ],
                        STONE,
                    )
            self.face(
                [(-0.15, apex - 0.04), (0.15, apex - 0.04), (0.25, apex + 0.49), (-0.25, apex + 0.49)],
                "sandstone",
                0.295,
            )
