"""Recessed bays in the museum's outer walls. Dimensions are local metres."""

import math
import numpy as np
from castings import rod


class Wall:
    def __init__(self, m, centre, normal):
        self.m = m
        self.c = np.array(centre, float)
        self.n = np.array(normal, float)
        self.u = np.array([-normal[1], normal[0]], float)

    def p(self, u, z, d=0):
        x, y = self.c + self.u * u + self.n * d
        return np.array([x, y, z])

    def panel(self, a, b, z, h, mat, d=0):
        if b - a < 0.0001 or h - z < 0.0001:
            return
        self.m.face([self.p(a, z, d), self.p(b, z, d), self.p(b, h, d), self.p(a, h, d)], mat)

    def block(self, a, b, z, h, d, mat="trim", base=0):
        # The back is set into the wall. Include the soffit of every projecting course.
        p = self.p
        self.panel(a, b, z, h, mat, d)
        self.m.face([p(a, z, base), p(a, z, d), p(a, h, d), p(a, h, base)], mat)
        self.m.face([p(b, z, d), p(b, z, base), p(b, h, base), p(b, h, d)], mat)
        self.m.face([p(a, h, d), p(b, h, d), p(b, h, base), p(a, h, base)], mat)
        self.m.face([p(a, z, base), p(b, z, base), p(b, z, d), p(a, z, d)], "shadow")

    def cornice(self, a, b, z, d=0.42):
        # A continuous section, without the hidden faces between three slabs.
        profile = [(0, 0), (0.146, 0.57 * d), (0.249, d), (0.394, d), (0.451, 0)]
        for (h, p), (k, q), mat in zip(profile, profile[1:], ("shadow", "carving", "trim", "stone")):
            self.m.face(
                [self.p(a, z + h, p), self.p(b, z + h, p), self.p(b, z + k, q), self.p(a, z + k, q)], mat
            )
        for x, s in [(a, 1), (b, -1)]:
            self.m.face([self.p(x, z + h, q) for h, q in profile[::s]], "stone")

    def opening(
        self, a, b, lo, hi, z, h, w, wall="stone", arch=True, depth=0.34, finish=None, rich=False, offset=0
    ):
        # Fill the spandrels round a real hole. Cut the glass, intrados
        # and projecting stone surround from the same sampled curve.
        p = self.p
        x = (a + b) * 0.5 + offset
        r = w * 0.5
        l = x - r
        u = x + r
        y = h - r if arch else h
        self.panel(a, b, lo, z, wall)
        self.panel(a, l, z, h, wall)
        self.panel(u, b, z, h, wall)
        self.panel(a, b, h, hi, wall)
        ends = [(l, z), (u, z)]
        if arch:
            arc = [
                (x + r * math.cos(t), y + r * math.sin(t)) for t in np.linspace(0, math.pi, 9 if rich else 7)
            ]
            for (x0, y0), (x1, y1) in zip(arc, arc[1:]):
                pts = [p(x1, y1), p(x0, y0), p(x0, h), p(x1, h)]
                if h - y0 < 0.0001:
                    pts.pop(2)
                if h - y1 < 0.0001:
                    pts.pop()
                self.m.face(pts, wall)
            ends += arc
        else:
            ends += [(u, h), (l, h)]
        tex = finish or ("arch" if arch else "sash") + str(int(abs(x) * 3.7) % 2)
        # A single pane behind the stone arch. The spandrels clip its corners.
        self.panel(l, u, z, h, tex, -depth)
        for k, ((x0, y0), (x1, y1)) in enumerate(zip(ends, ends[1:] + ends[:1])):
            self.m.face(
                [p(x0, y0), p(x1, y1), p(x1, y1, -depth), p(x0, y0, -depth)],
                "reveal" if k < 2 or k == len(ends) - 1 else "shadow",
            )
        if not rich:
            return
        # An archivolt with a projecting keystone on the piano nobile.
        for cx in [l - 0.11, u + 0.11]:
            self.block(cx - 0.107, cx + 0.107, z, y, 0.124, "carving")
        self.block(l - 0.27, u + 0.27, z - 0.148, z, 0.257, "trim")
        if not arch:
            self.block(l - 0.25, u + 0.25, h, h + 0.159, 0.196, "trim")
            return
        for j, (aa, bb) in enumerate(zip(arc, arc[1:])):
            a0, b0 = aa
            a1, b1 = bb

            def outer(xx, yy):
                return x + (xx - x) * (1 + 0.211 / r), y + (yy - y) * (1 + 0.211 / r)

            a2, b2 = outer(a0, b0)
            a3, b3 = outer(a1, b1)
            self.m.face(
                [p(a0, b0, 0.136), p(a2, b2, 0.136), p(a3, b3, 0.136), p(a1, b1, 0.136)],
                "trim" if j % 2 else "carving",
            )
            self.m.face([p(a0, b0), p(a0, b0, 0.136), p(a1, b1, 0.136), p(a1, b1)], "reveal")
        self.block(x - 0.168, x + 0.168, h - 0.116, h + 0.326, 0.227, "trim")

    def pediment(self, x, z, w, rise, d=0.3):
        p = self.p
        a, b = x - w * 0.5, x + w * 0.5
        self.block(a - 0.12, b + 0.12, z - 0.185, z, 0.16 + d, "trim")
        self.m.face([p(a, z, d), p(b, z, d), p(x, z + rise, d)], "darkstone")
        for lo, hi in [((a, z), (x, z + rise)), ((x, z + rise), (b, z))]:
            x0, h0 = lo
            x1, h1 = hi
            self.m.face(
                [p(x0, h0, d + 0.1), p(x1, h1, d + 0.1), p(x1, h1 + 0.16, d + 0.1), p(x0, h0 + 0.16, d + 0.1)],
                "trim",
            )
            self.m.face(
                [p(x0, h0 + 0.16, d + 0.1), p(x1, h1 + 0.16, d + 0.1), p(x1, h1 + 0.16), p(x0, h0 + 0.16)],
                "stone",
            )

    def balcony(self, x, z, width):
        self.block(x - width / 2 - 0.066, x + width / 2 + 0.066, z - 0.111, z, 0.437)
        self.block(x - width / 2 - 0.044, x + width / 2 + 0.044, z + 0.574, z + 0.653, 0.381, "carving")
        for pos in np.linspace(x - width / 2 + 0.077, x + width / 2 - 0.077, max(4, round(width / 0.336))):
            # Open balusters. The cap and sill already close their ends.
            self.spindle(pos, z, 0.577, 0.331)

    def spindle(self, x, z, h, d):
        for s in [-1, 1]:
            a, b, c = (
                self.p(x + s * 0.092, z, d),
                self.p(x + s * 0.051, z + h * 0.66, d),
                self.p(x + s * 0.083, z + h, d),
            )
            self.m.face(
                [a, b, c, self.p(x + s * 0.077, z + h, d - 0.182), self.p(x + s * 0.091, z, d - 0.182)][::s],
                "darkstone",
            )
        for lo, hi, r, t in [(0, 0.66, 0.092, 0.051), (0.66, 1, 0.051, 0.083)]:
            self.m.face(
                [
                    self.p(x - r, z + h * lo, d),
                    self.p(x + r, z + h * lo, d),
                    self.p(x + t, z + h * hi, d),
                    self.p(x - t, z + h * hi, d),
                ],
                "carving",
            )

    def column(self, x, z, h, r, d):
        p = self.p(x, z, d)
        self.block(x - r * 1.35, x + r * 1.35, z, z + 0.35, d + 1.24 * r, "stone")
        self.m.turned(
            p[:2],
            [
                (z + 0.35, r * 1.28),
                (z + 0.53, r * 1.28),
                (z + 0.69, r),
                (h - 0.79, r * 0.849),
                (h - 0.631, r * 1.04),
                (h - 0.552, r * 1.04),
                (h - 0.19, r * 1.3),
            ],
            "carving",
            10,
        )
        self.block(x - r * 1.39, x + r * 1.39, h - 0.19, h, d + 1.36 * r, "trim")

    def balustrade(self, a, b, z):
        self.block(a, b, z, z + 0.165, 0.249, "carving")
        self.block(a, b, z + 1.045, z + 1.196, 0.248, "trim")
        span = b - a
        for i in np.linspace(a + 0.09, b - 0.09, round(span / 0.552)):
            self.panel(i - 0.093, i + 0.093, z + 0.165, z + 1.045, "carving", 0.174)
            self.m.face(
                [
                    self.p(i + 0.093, z + 0.165, 0.174),
                    self.p(i + 0.093, z + 0.165, -0.04),
                    self.p(i + 0.093, z + 1.045, -0.04),
                    self.p(i + 0.093, z + 1.045, 0.174),
                ],
                "reveal",
            )

    def bay(self, a, b, face="front", door=False):
        x = (a + b) / 2
        w = min(2.121, (b - a) * 0.602)
        self.panel(a, b, -2.16, 3.54, "plinth")
        if not door:
            self.opening(a, b, 3.54, 7.218, 3.958, 6.451, w * 0.781, "ashlar", False, 0.29)
        self.opening(
            a,
            b,
            3.54 if door else 7.218,
            13.858,
            4.44 if door else 7.727,
            11.947,
            w,
            "ashlar",
            True,
            0.376,
            "gate" if door else None,
        )
        self.opening(a, b, 13.858, 20.077, 14.481, 18.994, w, "stone", True, 0.396, rich=face == "front")
        self.opening(a, b, 20.077, 26.24, 21.242, 25.213, w, "stone", face == "front", 0.345)
        if face == "front":
            self.balcony(x, 13.938, w + 0.19)
            self.arcade(x, (b - a) * 0.5)
        if face == "rear":
            self.block(x - w * 0.55, x + w * 0.55, 20.99, 21.236, 0.194, "trim")
        self.panel(a, b, 26.24, 28.36, "stone")

    def arcade(self, x, r):
        # The colossal order encloses both upper storeys. Dark inner
        # returns give each window bay depth even in the shade of the square.
        p = self.p
        inner = r - 0.328
        a = x - r
        self.block(a - 0.285, a + 0.285, 13.724, 24.074, 0.656, "carving")
        self.block(a - 0.353, a + 0.353, 13.817, 14.379, 0.799)
        self.block(a - 0.368, a + 0.368, 23.574, 24.112, 0.797)
        self.block(a - 0.415, a + 0.415, 24.061, 24.238, 0.827, "stone")
        self.panel(a - 0.119, a + 0.119, 14.628, 23.417, "stone", 0.666)
        self.block(x - inner + 0.16, x + inner - 0.16, 19.339, 20.799, 0.229, "carving")
        self.panel(x - inner + 0.29, x + inner - 0.29, 19.459, 20.683, "darkstone", 0.235)
        self.panel(x - inner + 0.39, x + inner - 0.39, 19.546, 20.59, "stone", 0.246)

        def point(t, r, d):
            return p(x + r * math.cos(t), 24.088 + r * math.sin(t), d)

        for j in range(10):
            u, v = math.pi * j / 10, math.pi * (j + 1) / 10
            self.m.face(
                [point(u, inner, 0.632), point(u, r, 0.632), point(v, r, 0.632), point(v, inner, 0.632)],
                "carving",
            )
            self.m.face(
                [point(u, inner, 0), point(u, inner, 0.632), point(v, inner, 0.632), point(v, inner, 0)],
                "reveal",
            )
        self.block(x - 0.168, x + 0.168, 25.495, 26.274, 0.752, "trim")

    def storeys(self, span, count, face="front"):
        a, b = -span / 2, span / 2
        for i in range(count):
            self.bay(a + span * i / count, a + span * (i + 1) / count, face, face == "door" and i == count // 2)
        self.block(a, b, 3.376, 3.605, 0.146, "grey")
        if face == "door":
            for sign in (-1, 1):
                self.block(*sorted((a * sign, 1.274 * sign)), 6.936, 7.166, 0.164, "stone")
        else:
            self.block(a, b, 6.936, 7.166, 0.164, "stone")
        self.cornice(a, b, 13.256, 0.437)
        self.block(a, b, 19.921, 20.084, 0.11, "carving")
        self.block(a, b, 25.94, 26.344, 0.821 if face == "front" else 0.258, "carving")
        self.cornice(a - 0.19, b + 0.19, 27.353, 0.946 if face == "front" else 0.642)
        self.block(a - 0.155, b + 0.155, 27.851, 28.366, 0.378, "trim")
        self.balustrade(a, b, 28.366)
        for i in range(count + 1):
            x = a + i * span / count
            self.block(x - 0.211, x + 0.211, 28.4, 29.638, 0.256, "carving")


def figure(w, x, z, h, d, pose=1):
    """A draped figure, leg and two bent arms. Kept small for roof groups."""

    def pt(i, j, k):
        return w.p(x + i * h, z + k * h, d + j * h)

    center = pt(0, 0, 0)
    w.m.turned(
        center[:2],
        [
            (z, 0.142 * h),
            (z + h * 0.409, 0.108 * h),
            (z + h * 0.62, 0.082 * h),
            (z + h * 0.796, 0.14 * h),
            (z + h * 0.861, 0.047 * h),
        ],
        "carving",
        6,
    )
    w.m.turned(
        center[:2],
        [(z + 0.85 * h, 0.057 * h), (z + 0.925 * h, 0.076 * h), (z + 0.996 * h, 0.034 * h)],
        "trim",
        6,
    )
    for s in (-1, 1):
        a, b, c = pt(0.094 * s, 0, 0.783), pt(s * 0.156, 0.036, 0.607), pt(0.065 * s, 0.097, 0.526)
        if s == pose:
            b, c = pt(s * 0.186, 0.072, 0.745), pt(s * 0.206, 0.129, 0.892)
        rod(w.m, a, b, 0.039 * h, "carving", 5)
        rod(w.m, b, c, 0.031 * h, "carving", 5)
