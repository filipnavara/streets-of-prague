"""Chodovská tvrz in survey metres (east, north, up).

Run with the pipeline Python to rebuild only this GLB and print its placement.
"""

import itertools
import math

if __name__ == "__main__":
    import json

    from build import build  # Registers the shared survey and mesh authoring modules.
    from craft import square_crs

import numpy as np
from craft import Atlas, at, rod, unit
from landmark_geometry import FULL
from masonry import Plane, arch, plane_at
from materials import SCALE
from PIL import Image, ImageDraw
from shapely.geometry import LineString, Point, Polygon

SITE = ("chodovska-tvrz", "Chodovská tvrz", "5-4", [177157], (2394.0, -2781.63), 0, 286.685)
COPYRIGHT = "CityGML © IPR Praha, CC BY 4.0. Gate plan © OpenStreetMap contributors. Model: Streets of Prague."
# The northwest gate is open. The separate west portal meets the mapped footbridge.
EAVE = 8.77
COURT = 0.72
PORTAL = (-15.5, -4.85)


def textures():
    rng = np.random.default_rng(177157)
    size = 192
    y, x = np.indices((size, size))
    # Weathered split shingles. Across-grain variation and the shadow under the
    # butt end repeat in staggered courses of individual, differently toned boards.
    row = y // 16
    col = ((x + 8 * (row % 2)) // 16) % 12
    across = (x + 8 * (row % 2)) % 16
    grain = rng.normal(0, 2.4, (12, size))[row, x] + rng.normal(0, 2, x.shape)
    light = rng.normal(0, 6, (12, 12))[row, col] + grain - 21 * (across == 0) - 25 * (y % 16 == 15)
    images = {"tvrz-shingles": Image.fromarray(np.uint8(np.clip((99, 99, 102) + light[:, :, None], 0, 255)))}
    SCALE["tvrz-shingles"] = (2.05, 2.32)

    # The courtyard arcade is glazed. Its oak joinery sits behind a deep plaster reveal.
    for name in ("sash", "arcade-glass", "portal-door"):
        width, height = 88, 112
        im = Image.new("RGB", (width, height))
        draw = ImageDraw.Draw(im)
        for j in range(height):
            for i in range(width):
                reflection = 9 * math.sin(i / 16 + j / 21) + 34 * (1 - j / height) + 6 * (i > width / 2)
                if name == "portal-door":
                    v = 7 * math.sin(i * 3.3) - 23 * (i % 11 == 0)
                    color = (90 + v, 64 + v, 49 + v)
                else:
                    color = (75 + reflection, 85 + reflection, 91 + reflection)
                draw.point((i, j), tuple(int(c) for c in color))
        if name != "portal-door":
            timber = (58, 44, 37)
            draw.rectangle((0, 0, width - 1, height - 1), outline=timber, width=5)
            lights = (0.25, 0.5, 0.75) if name == "arcade-glass" else (0.5,)
            for u in lights:
                draw.line((int(width * u), 0, int(width * u), height), fill=timber, width=3)
            for v in (0.38, 0.63, 0.9) if name == "arcade-glass" else (0.49,):
                draw.line((0, int(height * v), width, int(height * v)), fill=timber, width=4)
        images[name] = im
    colors = {
        "lime": (237, 224, 201),
        "salmon": (201, 140, 122),
        "sandstone": (174, 158, 135),
        "sill": (199, 186, 164),
        "plinth": (187, 176, 156),
        "iron": (53, 56, 55),
        "ridge": (81, 80, 80),
        "clay": (150, 83, 61),
        "timber": (87, 67, 51),
        "stack": (224, 219, 205),
        "flash": (112, 108, 108),
        "vent": (85, 84, 78),
    }
    return Atlas(512, images, colors)


def decorate(face, index, kind, ring, ident):
    # The GML splits a single bay across several facets. Retain the directed
    # survey edges to set out complete window bays around each curved elevation.
    mesh = face.mesh
    if not hasattr(mesh, "tvrz_walls"):
        mesh.tvrz_walls = {}
        mesh.tvrz_roofs = []
        mesh.tvrz_ridges = set()
    if kind == 0:
        along = ring @ face.right
        mesh.tvrz_walls[index] = (ring[along.argmin(), :2], ring[along.argmax(), :2])
        return
    # Some survey quads twist. Keep all four original corner heights so seams
    # between adjacent roof facets stay shut.
    for j in range(1, len(ring) - 1):
        Plane(mesh, ring[[0, j, j + 1]]).finish("tvrz-shingles")
    mesh.tvrz_roofs.append((Polygon(ring[:, :2]), ring[0], face.normal))
    for a, b in zip(ring, np.roll(ring, -1, axis=0)):
        if min(a[2], b[2]) > 12:
            key = tuple(sorted((tuple(a), tuple(b))))
            if key not in mesh.tvrz_ridges:
                mesh.tvrz_ridges.add(key)
                rod(mesh, a, b, 0.078, "ridge", 8)


def window(face, x, z, width=1.18, height=2.03):
    face.opening(x, z, width, height, trim="lime", frame=0.105, depth=0.20, infill="sash")
    face.ledge(x, z - 0.055, width + 0.11, 0.085, 0.13, "sill")


def cornice(face, court=False):
    a, _, b, top = face.shape.bounds
    width, mid = b - a, (a + b) / 2
    for z, h, depth, mat in [
        (top - 0.42, 0.12, 0.12, "lime"),
        (top - 0.30, 0.20, 0.23, "lime"),
        (top - 0.10, 0.11, 0.28, "ridge"),
        (4.38, 0.12, 0.075, "lime"),
    ]:
        face.ledge(mid, z, width + 0.025, h, depth, mat)
    if court:
        for x in np.linspace(a, b, max(2, round(width / 0.92)) + 1)[:-1]:
            face.ledge(x + 0.27, top - 0.63, 0.19, 0.25, 0.13, "lime")


def round_window(face, x, z):
    angle = np.linspace(0, math.tau, 33)[:-1]
    circle = np.column_stack((np.cos(angle), np.sin(angle)))
    outer, inner = (x, z) + circle * 0.58, (x, z) + circle * 0.45
    face.cuts.append(Polygon(outer))
    face.strip(outer, inner, 0, 0.075, "lime")
    face.strip(inner, inner, 0.075, -0.19, "sandstone")
    face.fill(Polygon(inner), "sash", -0.19, (x - 0.45, z - 0.45, 0.90, 0.90))


def front_panel(face, x, width, base, height):
    # Flat, salmon-coloured limewash panels within a cream field and pilaster strips.
    panel = Polygon(arch(x, base, width, height, "square"))
    for cut in face.cuts:
        panel = panel.difference(cut)
    face.fill(panel.intersection(face.shape), "salmon", 0.018)


class CurvedWall:
    """Wrap developed masonry around the survey, including reveals crossing a facet."""

    def __init__(self, mesh, coords):
        self.mesh = mesh
        self.xy = np.asarray(coords)
        edges = np.diff(self.xy, axis=0)
        lengths = np.linalg.norm(edges, axis=1)
        self.stations = np.r_[0, np.cumsum(lengths)]
        normals = edges[:, [1, 0]] * np.array([1, -1]) / lengths[:, None]
        # Miter the courses at each turn so mouldings meet on both sides.
        joins = normals[:-1] + normals[1:]
        self.offset = np.vstack([normals[0], joins / (joins * normals[:-1]).sum(axis=1)[:, None], normals[-1]])

    @staticmethod
    def clip(vertices, station, keep_right):
        clipped = []
        prev = vertices[-1]
        for vertex in vertices:
            if (prev[0] < station < vertex[0]) or (vertex[0] < station < prev[0]):
                clipped.append(prev + (vertex - prev) * ((station - prev[0]) / (vertex[0] - prev[0])))
            inside = vertex[0] >= station if keep_right else vertex[0] <= station
            if inside:
                clipped.append(vertex)
            prev = vertex
        return clipped

    def face(self, points, material, uv=None):
        if uv is None:
            uv = FULL if len(points) == 4 else [(0.5, 0.5)] * len(points)
        verts = np.column_stack((points, uv))
        lo, hi = verts[:, 0].min(), verts[:, 0].max()
        last = len(self.stations) - 2
        first, end = np.clip(np.searchsorted(self.stations, [lo, hi], side="right") - 1, 0, last)
        for i in range(first, end + 1):
            part = verts
            if i > first:
                part = self.clip(part, self.stations[i], True)
            if i < end:
                part = self.clip(part, self.stations[i + 1], False)
            if len(part) < 3:
                continue
            u, depth, z, tex_u, tex_v = np.asarray(part).T
            t = ((u - self.stations[i]) / (self.stations[i + 1] - self.stations[i]))[:, None]
            xy = self.xy[i] * (1 - t) + self.xy[i + 1] * t
            xy -= depth[:, None] * (self.offset[i] * (1 - t) + self.offset[i + 1] * t)
            self.mesh.face(np.column_stack((xy, z)), material, np.column_stack((tex_u, tex_v)))


def curved_elevation(mesh, indices, courtyard):
    ends = [mesh.tvrz_walls[i] for i in indices]
    line = LineString([a for a, _ in ends] + [ends[-1][1]])
    count = 10 if courtyard else 15
    breaks = np.linspace(0, line.length, count + 1)
    if not courtyard:
        # Keep the surviving pointed portal on the footbridge's actual axis.
        pos = line.project(Point(PORTAL))
        bay = np.searchsorted(breaks, pos) - 1
        breaks[bay : bay + 2] += pos - np.mean(breaks[bay : bay + 2])
    wall = CurvedWall(mesh, line.coords)
    for i, (start, end) in enumerate(itertools.pairwise(breaks)):
        width = end - start
        face = plane_at(wall, ((start + end) / 2, 0), (1, 0), width, -0.45, EAVE)
        x = np.mean(face.shape.bounds[::2])
        cornice(face, courtyard)
        if courtyard:
            face.opening(
                x,
                COURT + 0.12,
                width * 0.77,
                3.16,
                style="round",
                trim="lime",
                frame=0.09,
                depth=0.25,
                infill="arcade-glass",
            )
            window(face, x, 5.03, 1.21, 2.0)
            face.bands.append((-0.45, COURT + 0.16, "plinth"))
        else:
            is_portal = i == bay
            paired = i in (0, 4, 8, 14)
            if is_portal:
                face.opening(
                    x,
                    0.52,
                    2.48,
                    3.69,
                    style="pointed",
                    trim="sandstone",
                    frame=0.26,
                    depth=0.38,
                    infill="portal-door",
                )
            elif i in (0, 1, 2, 13, 14):
                for dx in (-0.84, 0.84) if paired else (0,):
                    window(face, x + dx, 1.49, 1.07, 2.10)
            else:
                window(face, x, 2.26, 1.16, 0.85)
            for dx in (-0.86, 0.86) if paired else (0,):
                window(face, x + dx, 5.06, 1.21, 2.05)
            main = width * (0.74 if paired else 0.54)
            for base, height in ((0.94, 3.15), (4.75, 3.05)):
                front_panel(face, x, main, base, height)
                for side in (-1, 1):
                    strip_w = (width - main) / 2 - 0.29
                    front_panel(face, x + side * (main / 2 + 0.16 + strip_w / 2), strip_w, base, height)
            face.bands.append((-0.45, 0.75, "plinth"))
        face.finish("lime")
    return wall.xy.tolist()


def entrance_returns(mesh):
    for i in (109, 110, 131, 132):
        a, b = mesh.tvrz_walls[i]
        width = np.linalg.norm(b - a)
        face = plane_at(mesh, (a + b) / 2, unit(b - a), width, -0.45, EAVE)
        x = np.mean(face.shape.bounds[::2])
        if i in (110, 131):
            round_window(face, x, 6.13)
        else:
            window(face, x, 5.05, 1.16, 2.05)
            if i == 132:
                window(face, x - 0.42, 2.18, 1.05, 1.14)
        cornice(face, True)
        face.finish("lime")


def gate(mesh):
    # The OSM way traces the two low screens out from the ends of the high wings.
    # Measure posts and gate opening on that arc. The iron leaves stand open inside it.
    walls = []
    tips = [mesh.tvrz_walls[132][1], mesh.tvrz_walls[109][0]]
    for tip, bend, post in zip(tips, [(-9.8, 13.00), (-1.6, 16.20)], [(-7.23, 14.45), (-3.64, 15.69)]):
        post = np.array(post)
        for a, b in zip([tip, np.array(bend)], [np.array(bend), post]):
            direction = unit(b - a)
            out = np.array([-direction[1], direction[0]])
            footprint = Polygon([a + out * 0.23, a - out * 0.23, b - out * 0.23, b + out * 0.23])
            walls.append([list(footprint.exterior.coords)[:-1]])
            for side in (-1, 1):
                face = plane_at(
                    mesh, (a + b) / 2 + side * out * 0.23, -side * direction, np.linalg.norm(b - a), 0, 4.12
                )
                lo, _, hi, _ = face.shape.bounds
                front_panel(face, (lo + hi) / 2, hi - lo - 0.30, 1.03, 2.70)
                face.finish("lime")
            for sign in (-1, 1):
                pts = [at(a + out * sign * 0.31, 4.11), at(b + out * sign * 0.31, 4.11), at(b, 4.24), at(a, 4.24)]
                if np.cross(pts[1] - pts[0], pts[2] - pts[0])[2] < 0:
                    pts.reverse()
                mesh.face(pts, "clay")
        px, py = post
        for half, h0, h1, mat in ((0.48, 0, 4.25, "lime"), (0.54, 4.22, 4.41, "sill"), (0.58, 4.41, 4.54, "lime")):
            mesh.box(px - half, py - half, px + half, py + half, h0, h1, mat)
        corners = post + np.array([[-0.65, -0.65], [0.65, -0.65], [0.65, 0.65], [-0.65, 0.65]])
        for a, b in zip(corners, np.roll(corners, -1, axis=0)):
            mesh.face([at(a, 4.52), at(b, 4.52), at(post, 4.80)], "clay")
        walls.append([corners.tolist()])
        mesh.box(px - 0.21, py + 0.476, px + 0.21, py + 0.50, 2.03, 2.37, "iron")
        hinge = post + np.array([0.49 if px < -6 else -0.49, -0.16])
        end = hinge + np.array([0.50, -1.62])
        for z in (0.86, 1.28, 3.39):
            rod(mesh, at(hinge, z), at(end, z), 0.041, "iron")
        for t in np.linspace(0, 1, 9):
            pt = hinge * (1 - t) + end * t
            rod(mesh, at(pt, 0.86), at(pt, 3.48), 0.024, "iron")
    return walls


def roof_height(mesh, xy):
    pt = Point(xy)
    for outline, p, normal in mesh.tvrz_roofs:
        if outline.covers(pt):
            return p[2] - np.dot(xy - p[:2], normal[:2]) / normal[2]
    raise ValueError(f"Roof fitting outside the surveyed surface at {xy}")


def roof_fittings(mesh):
    # Stagger the plaster chimney stacks on both pitches, including paired flues.
    for x, y, w, d, h in [
        (4.8, 8.5, 0.75, 0.66, 1.45),
        (9.5, 5.9, 0.60, 0.69, 1.30),
        (12.3, 1.4, 0.61, 0.71, 2.08),
        (11.8, -1.55, 0.66, 0.68, 1.68),
        (7.7, -9.6, 0.79, 0.69, 2.05),
        (1.6, -10.0, 0.62, 0.65, 1.62),
        (-1.0, -11.65, 0.62, 0.63, 1.42),
        (-7.1, -7.2, 0.82, 0.71, 1.86),
        (-9.9, -4.8, 0.66, 0.64, 1.59),
        (-10.9, 0.15, 0.71, 0.67, 1.69),
        (-9.2, 3.4, 0.62, 0.65, 1.48),
    ]:
        xy = np.array([x, y])
        z = roof_height(mesh, xy)
        mesh.box(x - w * 0.57, y - d * 0.57, x + w * 0.57, y + d * 0.57, z - 0.50, z + 0.25, "flash")
        mesh.box(x - w / 2, y - d / 2, x + w / 2, y + d / 2, z - 0.18, z + h, "stack")
        mesh.box(x - w * 0.53, y - d * 0.53, x + w * 0.53, y + d * 0.53, z + h, z + h + 0.065, "ridge")
        mesh.box(x - w * 0.28, y - d * 0.50 - 0.008, x + w * 0.28, y - d * 0.50, z + h - 0.40, z + h - 0.15, "vent")
    # Low eyebrow vents spring from the roof. Each arched lip returns upslope
    # into the shingles, with a timber grille underneath the projecting hood.
    for angle, radius in [
        (28, 13.7),
        (68, 8.5),
        (-19, 13.7),
        (-55, 8.5),
        (-83, 13.3),
        (-112, 8.8),
        (-140, 13.2),
        (-174, 8.5),
        (153, 13.5),
    ]:
        direction = np.array([math.cos(math.radians(angle)), math.sin(math.radians(angle))])
        xy = radius * direction
        out = direction if radius > 10 else -direction
        right = np.array([-out[1], out[0]])
        lip, tail, bottom = [], [], []
        for u in np.linspace(-1, 1, 13):
            front = xy + right * u * 0.86
            rear = front - out * (1.05 - 0.35 * abs(u))
            z = roof_height(mesh, front)
            lip.append(at(front, z + 0.05 + 0.34 * (1 - u * u)))
            bottom.append(at(front, z + 0.017))
            tail.append(at(rear, roof_height(mesh, rear) + 0.018))
        for a, b, c, d, e, f in zip(lip, lip[1:], tail[1:], tail, bottom, bottom[1:]):
            u = np.dot(a[:2] - lip[0][:2], right) / 2.05
            v = np.dot(b[:2] - lip[0][:2], right) / 2.05
            mesh.face([a, b, c, d], "tvrz-shingles", [(u, 0.72), (v, 0.72), (v, 0.14), (u, 0.14)])
            mesh.face([e, f, b, a], "timber")
        rod(mesh, lip[2] - (0, 0, 0.13), lip[-3] - (0, 0, 0.13), 0.04, "vent")
    for x, y in [(1.85, 13.52), (2.28, 13.53), (-8.1, 5.95), (-8.50, 5.82), (6.3, -10.5)]:
        xy = np.array([x, y])
        z = roof_height(mesh, xy)
        mesh.turned(xy, [(z - 0.18, 0.095), (z + 0.75, 0.095), (z + 0.76, 0.14), (z + 0.81, 0.14)], "flash", 8)


def finish(mesh):
    outside = curved_elevation(mesh, [*range(133, 155), *range(98, 109)], False)
    inside = curved_elevation(mesh, range(111, 131), True)
    entrance_returns(mesh)
    walls = gate(mesh)
    roof_fittings(mesh)
    # OSM also includes the two screens in the building outline. Give the
    # collision grid the clear gate and court, then stamp the actual wall bases.
    seam = mesh.tvrz_walls
    shell = [*outside, seam[109][1].tolist(), *inside, seam[131][1].tolist()]
    court = [
        seam[109][0].tolist(),
        seam[109][1].tolist(),
        *inside,
        seam[131][1].tolist(),
        seam[132][1].tolist(),
        [-9.8, 13.0],
        [-7.23, 14.45],
        [-3.64, 15.69],
        [-1.6, 16.20],
    ]
    return {"walkingFloor": {"pavement": [[court]], "walls": [[shell], *walls]}}


if __name__ == "__main__":
    print(json.dumps(build(SITE, textures(), square_crs()), separators=(",", ":")))
