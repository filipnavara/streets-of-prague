"""Smooth indexed shafts, figures and narrow metal bars for the museum."""

import math
import numpy as np
from craft import Building, unit


class Museum(Building):
    def face(self, points, material, uv=None, normals=None):
        # Shared positions on a single stone course must have the same UV.
        # The small colour swatches supply the edge pieces on mouldings.
        if uv is None and material in {
            "shadow",
            "darkstone",
            "trim",
            "reveal",
            "carving",
            "stone",
            "iron",
            "gilt",
            "gold",
            "bronze",
        }:
            uv = [(0.5, 0.5)] * len(points)
        super().face(points, material, uv, normals)

    def turned(self, centre, profile, material, sides=10):
        # Share smooth radial normals around each ring. The top cap retains
        # its separate upward normal where the rim meets the flat surface.
        circle = np.array(
            [(math.cos(i * math.tau / sides), math.sin(i * math.tau / sides)) for i in range(sides)]
        )
        rings = []
        for i, (z, r) in enumerate(profile):
            a = profile[max(0, i - 1)]
            b = profile[min(len(profile) - 1, i + 1)]
            points = [(*(centre + r * u), z) for u in circle]
            normals = [unit(np.array([*(u * (b[0] - a[0])), a[1] - b[1]])) for u in circle]
            rings.append((points, normals))
        for (lo, nl), (hi, nh) in zip(rings, rings[1:]):
            for i in range(sides):
                j = (i + 1) % sides
                self.face(
                    [lo[i], lo[j], hi[j], hi[i]], material, [(0.5, 0.5)] * 4, [nl[i], nl[j], nh[j], nh[i]]
                )
        self.face(rings[-1][0], material)


def rod(m, a, b, r, mat, sides=6):
    a, b = np.array(a), np.array(b)
    axis = unit(b - a)
    u = unit(np.cross(axis, (0, 0, 1) if abs(axis[2]) < 0.9 else (0, 1, 0)))
    v = np.cross(axis, u)
    normals = [u * math.cos(i * math.tau / sides) + v * math.sin(i * math.tau / sides) for i in range(sides)]
    for i, f in enumerate(normals):
        g = normals[(i + 1) % sides]
        m.face([a + r * f, a + r * g, b + r * g, b + r * f], mat, [(0.5, 0.5)] * 4, [f, g, g, f])
