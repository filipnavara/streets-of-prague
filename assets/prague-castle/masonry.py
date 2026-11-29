"""Cut openings in surveyed planes and build their stone surrounds and reveals."""

import math

import numpy as np
import shapely
from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient

from craft import unit
from materials import SCALE


def arch(cx, base, width, height, style):
    r = width / 2
    if style == "square":
        return np.array([(cx - r, base), (cx + r, base), (cx + r, base + height), (cx - r, base + height)])
    rise = min(height * 0.53, r * (1.63 if style == "pointed" else 1))
    ts = np.linspace(0, math.pi, 13)
    crown = [
        (
            cx + r * math.cos(t),
            base
            + height
            - rise
            + rise
            * (
                math.sin(t)
                if style == "round"
                else math.sqrt(max(0, 1 - ((1 + abs(math.cos(t))) / 2) ** 2)) / math.sqrt(0.75)
            ),
        )
        for t in ts
    ]
    return np.array([(cx - r, base), (cx + r, base), *crown])


def polygons(shape):
    for part in shapely.get_parts(shape):
        if part.geom_type == "Polygon" and part.area > 0.00005:
            yield part


class Plane:
    def __init__(self, mesh, ring, holes=()):
        self.mesh = mesh
        self.origin = ring[0]
        shifted = ring - self.origin
        normal = np.cross(shifted, np.roll(shifted, -1, axis=0)).sum(0)
        self.normal = unit(normal)
        horizontal = np.cross((0, 0, 1), self.normal)
        self.right = (
            unit(horizontal)
            if np.linalg.norm(horizontal) > 0.005
            else unit(shifted[np.linalg.norm(shifted, axis=1).argmax()])
        )
        self.up = np.cross(self.normal, self.right)
        # The height of a window on a vertical face is in model coordinates.
        self.origin = self.origin - self.up * np.dot(self.origin, self.up)
        self.basis = np.stack((self.right, self.up))
        self.shape = Polygon(self.flat(ring), [self.flat(h) for h in holes]).buffer(0)
        self.cuts = []
        self.bands = []

    def flat(self, points):
        return (points - self.origin) @ self.basis.T

    def lift(self, points, depth=0):
        return self.origin + np.array(points) @ self.basis + depth * self.normal

    def fill(self, shape, mat, depth=0, uvbox=None):
        for poly in polygons(shape):
            for tri in shapely.get_parts(shapely.constrained_delaunay_triangles(poly)):
                pts = np.array(orient(tri, 1).exterior.coords)[:3]
                uv = None
                if uvbox:
                    x, y, w, h = uvbox
                    uv = np.column_stack(((pts[:, 0] - x) / w, 1 - (pts[:, 1] - y) / h))
                self.mesh.face(self.lift(pts, depth), mat, uv)

    def finish(self, material):
        shape = self.shape.difference(shapely.union_all(self.cuts)) if self.cuts else self.shape
        for low, high, mat in self.bands:
            a, _, b, _ = self.shape.bounds
            zone = box(a - 1, low, b + 1, high)
            self.textured(shape.intersection(zone), mat)
            shape = shape.difference(zone)
        self.textured(shape, material)

    def textured(self, shape, material):
        if shape.is_empty or shape.area < 0.00005:
            return
        if material not in SCALE:
            self.fill(shape, material)
            return
        w, h = SCALE[material]
        x0, y0, x1, y1 = shape.bounds
        phase_x, phase_y = self.basis @ self.origin
        for i in range(math.floor((x0 + phase_x) / w), math.ceil((x1 + phase_x) / w)):
            for j in range(math.floor((y0 + phase_y) / h), math.ceil((y1 + phase_y) / h)):
                x, y = i * w - phase_x, j * h - phase_y
                piece = shape.intersection(box(x, y, x + w, y + h))
                self.fill(piece, material, uvbox=(x, y, w, h))

    def strip(self, outer, inner, front, back, mat):
        for i in range(len(outer)):
            j = (i + 1) % len(outer)
            self.mesh.face([*self.lift(outer[[i, j]], front), *self.lift(inner[[j, i]], back)], mat)

    def relief(self, outline, depth, mat, back=0):
        pts = np.array(orient(Polygon(outline), 1).exterior.coords)[:-1]
        self.strip(pts, pts, back, depth, mat)
        self.fill(Polygon(pts), mat, depth)

    def ledge(self, cx, base, width, height, depth, mat="carving"):
        self.relief(arch(cx, base, width, height, "square"), depth, mat)

    def opening(
        self,
        cx,
        base,
        w,
        h,
        *,
        style="square",
        infill="sash",
        trim="carving",
        frame=0.14,
        depth=0.28,
        lights=0,
        force=False,
    ):
        outer = arch(cx, base, w, h, style)
        opening = Polygon(outer)
        if not force and (not self.shape.covers(opening) or any(c.intersects(opening) for c in self.cuts)):
            return False
        self.cuts.append(opening)
        inner = arch(cx, base + frame, w - 2 * frame, h - 2 * frame, style)
        self.strip(outer, inner, 0, frame * 0.75, trim)
        self.strip(inner, inner, frame * 0.75, -depth, "sandstone")
        self.fill(Polygon(inner), infill, -depth, (cx - w / 2, base, w, h))
        if lights:
            # Forked mullions bound smaller lancets under the single outer arch.
            clear = w - 2 * frame
            head = base + h - 1.7 * frame
            spring = head - min(h * 0.48, clear * 0.69)
            for n in range(1, lights):
                x = cx + clear * (n / lights - 0.5)
                self.relief(arch(x, base + frame, frame * 0.75, spring - base, "square"), -0.04, trim, -depth)
            for n in range(lights):
                x = cx + clear * ((n + 0.5) / lights - 0.5)
                span = clear / lights
                top = arch(x, spring - 0.3, span, span * 0.89, "pointed")[2:]
                lower = top.copy()
                lower[:, 1] -= frame * 0.78
                for a, b, c, d in zip(lower, lower[1:], top[1:], top):
                    self.mesh.face(self.lift([d, c, b, a], -0.045), trim)
        return True


def plane_at(mesh, centre, right, width, z0, z1):
    right = np.array(right, dtype=float)
    centre = np.array(centre, dtype=float)
    a, b = centre - right * width / 2, centre + right * width / 2
    return Plane(mesh, np.array([[*a, z0], [*b, z0], [*b, z1], [*a, z1]]))
