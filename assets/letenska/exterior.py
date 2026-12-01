"""Oettingenský palác, Letenská and Josefská.

Model metres east and north from (-4280, 3215), height above 192 m. The three
survey records share party walls. The narrow court, tram gallery, eastern
stable yard and adjoining St Thomas's church keep their original footprint.
"""

import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw
from scipy.optimize import brentq
from shapely import union_all
from shapely.geometry import LineString, Point, Polygon, box

from craft import rod
from ipr_buildings import CACHE, buildings, krovak_to_local
from masonry import Plane, polygons
from materials import SCALE
from osm_area import AREAS
from passages import ground, profile_at

HOSTS = {76033, 76158, 76298}
COLORS = {
    "op-peach": (216, 174, 147),
    "op-trim": (229, 191, 157),
    "op-shade": (181, 148, 127),
    "op-cream": (227, 217, 193),
    "op-return": (194, 187, 165),
    "op-base": (154, 147, 132),
    "op-sill": (197, 194, 174),
    "op-ochre": (207, 194, 166),
    "op-stone": (169, 157, 136),
    "op-edge": (144, 103, 80),
    "op-iron": (101, 105, 95),
    "op-dark": (78, 76, 67),
    "op-white": (226, 225, 209),
    "sandstone": (158, 148, 126),
}


def images():
    tex = {}
    y, x = np.mgrid[:120, :80]
    for i in range(3):
        value = 10 * np.cos(x / 27 + y / 65) + np.where(y > 32 + 6 * np.sin(x / 11 + i), -10, 7)
        glass = (88 + i * 4, 99 + i * 3, 103 + i * 3) + value[:, :, None]
        # Pale curtains behind partly reflecting casement glazing.
        curtain = (158, 154, 141) + (5 * np.cos(x / 1.1) + 3 * np.sin(y / 13))[:, :, None]
        glass = np.where((x < (10 + i * 7))[:, :, None], curtain, glass)
        pane = Image.fromarray(glass.astype("uint8"))
        d = ImageDraw.Draw(pane)
        for u in (1, 39, 77):
            d.rectangle((u, 0, u + 2, 120), fill=(217, 219, 207))
        for v in (1, 36, 85, 117):
            d.rectangle((0, v, 80, v + 2), fill=(209, 214, 204))
        tex[f"op-pane-{i}"] = pane
    y, x = np.mgrid[:128, :128]
    rng = np.random.default_rng(451)
    relief = 7 * np.cos(x * math.tau / 16) - 14 * (y % 16 < 2) + rng.normal(0, 2.4, x.shape)
    tex["op-roof"] = Image.fromarray(np.uint8(np.clip((169, 102, 76) + relief[:, :, None], 0, 255)))
    SCALE["op-roof"] = (2.8, 2.6)
    for key, base in [("op-lane", (188, 186, 166)), ("op-render", (224, 214, 190))]:
        n = rng.normal(0, 2.2, x.shape) + 2.4 * np.sin(y / 27 + x / 12) * np.cos(y / 16)
        tex[key] = Image.fromarray(np.uint8(np.clip(base + n[:, :, None], 0, 255)))
        SCALE[key] = (6, 5)
    timber = Image.new("RGB", (96, 128), (89, 92, 77))
    d = ImageDraw.Draw(timber)
    for x0 in (5, 50):
        for y0, y1 in ((9, 48), (54, 117)):
            d.rectangle((x0, y0, x0 + 40, y1), outline=(66, 69, 60), width=3)
            d.rectangle((x0 + 4, y0 + 4, x0 + 36, y1 - 4), outline=(113, 112, 92), width=2)
    d.line((48, 1, 48, 127), fill=(59, 62, 54), width=2)
    d.ellipse((41, 71, 45, 75), fill=(151, 141, 108))
    tex["op-door"] = timber
    return tex


@lru_cache(maxsize=1)
def _survey():
    w, s, e, n = AREAS["praha"]
    crs = f"+proj=tmerc +lat_0={(s + n) / 2} +lon_0={(w + e) / 2} +ellps=WGS84 +units=m"
    tr = krovak_to_local(crs)

    def convert(points):
        xy = np.column_stack(tr.transform(*points[:, :2].T))
        return np.column_stack((xy - (-4280, 3215), points[:, 2] - 192.0))

    records = {}
    for bid, faces in buildings(CACHE / "BD3_Prah_7-1.gml"):
        ident = int(bid[1:])
        if ident in HOSTS:
            records[ident] = [
                (kind, convert(ring), [convert(h) for h in holes]) for kind, ring, holes in faces
            ]
        if len(records) == len(HOSTS):
            break
    if set(records) != HOSTS:
        raise ValueError(f"Missing Letenská IPR records {HOSTS - set(records)}")
    return records


def footprints():
    # Project actual roof and ground envelopes. Preserve every interior ring.
    parts = []
    for faces in _survey().values():
        for kind, ring, holes in faces:
            if kind in (1, 2):
                poly = Polygon(ring[:, :2], [h[:, :2] for h in holes]).buffer(0)
                if poly.area > 0.001:
                    parts.append(poly)
    # The source records independently round the two sides of a shared wall.
    return union_all(parts).buffer(0.004, join_style="mitre").buffer(-0.004, join_style="mitre")


def _xy(face, s):
    return face.origin[:2] + face.right[:2] * s


def _arch_cut(face, kind, low_x, high_x):
    # Intersect a longitudinal opening with each actual, sometimes skew, survey
    # wall. A single cut works for the exterior and each narrow-court return.
    a, b, c, d = face.shape.bounds
    edges = [a, c]
    if abs(face.right[0]) > 0.00001:
        for x in (low_x, high_x):
            s = (x - face.origin[0]) / face.right[0]
            if a < s < c:
                edges.append(s)

    def side(s, sign):
        x, y = _xy(face, s)
        mid, r, _, _ = profile_at(kind, float(x))
        return y - mid - sign * r

    chunks = []
    for left, right in zip(sorted(edges), sorted(edges)[1:]):
        if not low_x - 0.001 <= _xy(face, (left + right) / 2)[0] <= high_x + 0.001:
            continue
        limits = [left, right]
        for sign in (-1, 1):
            # A returned or tapered wall can enter/leave the same vault twice.
            probe = np.linspace(left, right, 9)
            for s, t in zip(probe, probe[1:]):
                if side(s, sign) * side(t, sign) < 0:
                    limits.append(brentq(lambda u: side(u, sign), s, t))
        for s, t in zip(sorted(limits), sorted(limits)[1:]):
            if t - s < 0.0001 or side((s + t) / 2, -1) < 0 or side((s + t) / 2, 1) > 0:
                continue
            head = []
            for u in np.linspace(s, t, 35):
                x, y = _xy(face, u)
                mid, r, spring, rise = profile_at(kind, float(x))
                h = spring + rise * math.sqrt(max(0, 1 - ((y - mid) / r) ** 2))
                head.append((u, h + 0.025))
            poly = Polygon([(s, min(-3, b - 0.05)), (t, min(-3, b - 0.05)), *head[::-1]])
            if poly.area > 0.00001:
                chunks.append(poly)
    return chunks


def _safe_relief(face, outline, depth, material):
    shape = Polygon(outline)
    if face.shape.covers(shape) and all(not cut.intersects(shape) for cut in face.cuts):
        face.relief(outline, depth, material)


def _line(face, x, z, width, height, depth, material):
    _safe_relief(
        face,
        [(x - width / 2, z), (x + width / 2, z), (x + width / 2, z + height), (x - width / 2, z + height)],
        depth,
        material,
    )


def _rosette(face, x, z, scale):
    for i in range(6):
        t = i * math.tau / 6
        dx, dy = math.cos(t) * scale, math.sin(t) * scale
        shape = [
            (x + 0.18 * dx, z + 0.18 * dy),
            (x + 0.65 * dx - 0.2 * dy, z + 0.65 * dy + 0.2 * dx),
            (x + dx, z + dy),
            (x + 0.65 * dx + 0.2 * dy, z + 0.65 * dy - 0.2 * dx),
        ]
        _safe_relief(face, shape, 0.15, "op-trim")


def _josefska(face):
    a, b, c, d = face.shape.bounds
    # The seven axes extend over two adjoining survey records. Align the paired
    # middle bays and the two dormers to Josefská, rather than to record edges.
    for i, y in enumerate((2.72, -0.26, -4.40, -7.40, -10.90, -13.82, -17.78)):
        x = (y - face.origin[1]) / face.right[1]
        if not a + 0.70 < x < c - 0.70:
            continue
        for floor, z in enumerate((0.82, 5.69, 10.05)):
            height = (2.33, 2.57, 2.42)[floor]
            if not face.opening(
                x,
                z,
                1.52,
                height,
                trim="op-trim",
                infill=f"op-pane-{(i + floor) % 3}",
                frame=0.11,
                depth=0.21,
            ):
                continue
            _line(face, x, z - 0.13, 1.78, 0.13, 0.23, "op-trim")
            if floor == 0:
                continue
            # Rococo apron and relief horseshoe on either side of the cartouche.
            _safe_relief(
                face,
                [
                    (x - 0.78, z - 0.22),
                    (x + 0.78, z - 0.22),
                    (x + 0.64, z - 0.39),
                    (x + 0.26, z - 0.42),
                    (x + 0.14, z - 0.53),
                    (x - 0.30, z - 0.53),
                    (x - 0.49, z - 0.39),
                    (x - 0.73, z - 0.41),
                ],
                0.085,
                "op-trim",
            )
            if floor == 1:
                h = z + height
                _rosette(face, x, h + 0.55, 0.32)
                hood = [
                    (x - 0.94, h + 0.42),
                    (x - 0.50, h + 0.53),
                    (x - 0.14, h + 0.82),
                    (x + 0.10, h + 0.88),
                    (x + 0.55, h + 0.58),
                    (x + 0.93, h + 0.52),
                ]
                _safe_relief(face, hood + [(u, v + 0.13) for u, v in hood[::-1]], 0.24, "op-trim")
    for y in (4.11, -2.62, -9.41, -15.60, -18.68):
        x = (y - face.origin[1]) / face.right[1]
        _line(face, x, 4.87, 0.47, 7.77, 0.13, "op-trim")
        _line(face, x, 4.73, 0.64, 0.18, 0.21, "op-trim")
        _line(face, x, 12.58, 0.71, 0.20, 0.23, "op-trim")
    for z in np.arange(0.30, 4.53, 0.49):
        face.bands.append((z, z + 0.033, "op-shade"))
    for z, h, depth in ((4.42, 0.13, 0.18), (4.59, 0.22, 0.29), (12.98, 0.19, 0.32)):
        _line(face, (a + c) / 2, z, c - a - 0.02, h, depth, "op-trim")
    face.finish("op-peach")


def _other_wall(face, ident, i):
    a, b, c, d = face.shape.bounds
    width = c - a
    is_lane = ident == 76033 and i in (27, 25)
    gallery = ident == 76033 and i in (24, 26)
    courtyard = ident == 76033 and i in (30, 31, 32, 33, 37, 38)
    finish = "op-lane" if is_lane else "op-render"
    if courtyard:
        finish = "op-peach"
    if width > 1.3 and d - b > 2.42:
        n = 3 if gallery else max(1, round(width / (3.40 if is_lane else 3.12)))
        for j in range(n):
            x = a + (j + 0.5) * width / n
            levels = (0.95, 5.72, 10.08) if not courtyard else (0.80, 5.45, 9.82)
            for k, z in enumerate(levels):
                if z < b + 0.07 or z + 2.10 > d - 0.25:
                    continue
                # The piers between the three eastern portals have no ground-
                # floor windows. The decorated upper storeys continue across.
                if not k and ident == 76033 and i in (22, 24, 26, 27):
                    continue
                if not k and (
                    (ident == 76158 and i == 22 and j in (2, 5)) or (ident == 76298 and i == 46 and j == 2)
                ):
                    face.opening(
                        x,
                        b + 0.16,
                        min(2.49, width / n * 0.86),
                        3.12,
                        style="round",
                        trim="op-stone",
                        infill="op-door",
                        frame=0.15,
                        depth=0.34,
                    )
                    continue
                w = min(1.40, 0.65 * width / n)
                if face.opening(
                    x,
                    z,
                    w,
                    2.28 if k else 2.14,
                    trim="op-sill",
                    infill=f"op-pane-{(j + k + i) % 3}",
                    frame=0.11,
                    depth=0.20,
                ):
                    _line(face, x, z - 0.10, w + 0.22, 0.10, 0.17, "op-sill")
        for z, h, depth in ((4.70, 0.12, 0.15), (8.80, 0.13, 0.17), (12.98, 0.21, 0.29)):
            _line(face, (a + c) / 2, z, width - 0.02, h, depth, "op-cream")
        if ident == 76033 and i == 22:
            x = (3.88 - face.origin[1]) / face.right[1]
            _line(face, x, 0.08, 0.90, 3.54, 0.19, "op-ochre")
            for z, w, h, depth in (
                (2.64, 1.04, 0.23, 0.26),
                (3.34, 1.12, 0.35, 0.32),
                (3.71, 1.21, 0.14, 0.38),
            ):
                _line(face, x, z, w, h, depth, "op-sill")
    face.bands.append((b, 0.23, "op-base"))
    if is_lane:
        face.bands.append((0.23, 4.30, "op-cream"))
    face.finish(finish)


def _west(y, depth, z):
    # Positive depth projects toward Josefská. The adjoining survey records
    # differ by less than a centimetre along this continuous front.
    x = -17.2405 + (y - 4.3618) * (-0.7851 / 13.0171)
    return np.array([x - 0.9982 * depth, y - 0.0602 * depth, z])


def _projected_front(mesh, outline, depth, material):
    points = np.array([_west(y, depth, z) for y, z in outline])
    f = Plane(mesh, points)
    if f.normal[0] > 0:
        f = Plane(mesh, points[::-1])
    f.fill(f.shape, material)
    for (y, z), (yy, zz) in zip(outline, np.roll(outline, -1, axis=0)):
        a, b = _west(y, depth, z), _west(yy, depth, zz)
        c, d = _west(yy, -1.7, zz), _west(y, -1.7, z)
        mesh.face([a, b, c, d], material)
        mesh.face([d, c, b, a], material)


def _gable(mesh):
    center = -5.83
    w = 3.91
    outline = [(center - w, 13.07), (center + w, 13.07), (center, 15.92)]
    _projected_front(mesh, outline, 0.28, "op-trim")
    for p, q in zip(outline, np.roll(outline, -1, axis=0)):
        rod(mesh, _west(p[0], 0.38, p[1]), _west(q[0], 0.38, q[1]), 0.115, "op-trim", 6)
    for y in (1.55, -13.21):
        # Paired attic dormers flank the central projecting gable. Their
        # curled shoulders stand proud of the tiled roof with a round oculus.
        outline = [
            (y - 1.6, 13.12),
            (y + 1.6, 13.12),
            (y + 1.38, 13.41),
            (y + 0.97, 13.52),
            (y + 0.76, 14.30),
            (y + 0.74, 14.78),
            (y + 0.48, 15.12),
            (y, 15.32),
            (y - 0.48, 15.12),
            (y - 0.74, 14.78),
            (y - 0.76, 14.30),
            (y - 0.97, 13.52),
            (y - 1.38, 13.41),
        ]
        _projected_front(mesh, outline, 0.07, "op-trim")
        ts = np.linspace(0, math.tau, 25)[:-1]
        glass = [_west(y + 0.43 * math.cos(t), 0.105, 14.17 + 0.55 * math.sin(t)) for t in ts]
        mesh.face(glass, "op-dark")
        mesh.face(glass[::-1], "op-dark")
        for a, b in zip(glass, np.roll(glass, -1, axis=0)):
            rod(mesh, a, b, 0.08, "op-shade", 6)
    # A downpipe follows the edge of the projecting two-bay centrepiece.
    for y in (-2.62, -9.41):
        pts = [_west(y, 0.30, z) for z in (0.32, 4.36, 4.50, 12.92)]
        for a, b in zip(pts, pts[1:]):
            rod(mesh, a, b, 0.057, "op-edge", 8)


def _hoist(mesh):
    # The historic Letenská roof dormer contains a small exterior hoist.
    x, y, z = -7.7, 3.54, 14.74
    front = Plane(
        mesh,
        np.array(
            [
                (x + 0.90, y, z),
                (x - 0.90, y, z),
                (x - 0.90, y, z + 1.50),
                (x, y, z + 2.01),
                (x + 0.90, y, z + 1.50),
            ]
        ),
    )
    a, b, c, d = front.shape.bounds
    front.opening((a + c) / 2, z + 0.04, 1.02, 1.19, trim="op-edge", infill="op-door", frame=0.09, depth=0.20)
    front.finish("op-render")
    for sign in (-1, 1):
        eave = x + sign * 1.03
        roof = [
            (eave, y + 0.15, z + 1.47),
            (eave, y - 1.96, z + 1.47),
            (x, y - 1.96, z + 2.09),
            (x, y + 0.15, z + 2.09),
        ]
        mesh.face(roof[::-1] if sign > 0 else roof, "op-roof", [(0, 1), (1, 1), (1, 0), (0, 0)])
    rod(mesh, (x, y - 0.12, z + 1.38), (x, y + 0.52, z + 1.38), 0.065, "op-dark", 6)
    rod(mesh, (x, y + 0.48, z + 1.32), (x, y + 0.48, z + 1.03), 0.023, "op-iron", 6)


def _portal_rim(face):
    # Restore the original stone carriage portal now used by pedestrians.
    from passages import portal_x

    yc, r, spring, rise = profile_at("foot", -16.8)

    def fp(y, z):
        return tuple(face.flat(np.array([[portal_x("west", y), y, z]]))[0])

    for y in (yc - r - 0.33, yc + r + 0.33):
        x, z = fp(y, spring)
        profile = [(x - 0.26, -0.57), (x + 0.26, -0.57), (x + 0.26, z), (x - 0.26, z)]
        face.relief(profile, 0.21, "op-stone")
        for h in (spring - 0.10, spring + 0.03):
            _line(face, x, h, 0.72, 0.11, 0.31, "op-trim")
    for i in range(23):
        a, b = i * math.pi / 23, (i + 1) * math.pi / 23

        def arc(t, off):
            return fp(yc + (r + off) * math.cos(t), spring + (rise + off) * math.sin(t))

        face.relief(
            [arc(a, 0.045), arc(a, 0.38), arc(b, 0.38), arc(b, 0.045)], 0.18 if i % 2 else 0.20, "op-trim"
        )
    # Outer curved hood and central cartouche above the original arch.
    for off, depth in ((0.43, 0.25), (0.54, 0.30)):
        path = [
            face.lift([fp(yc + (r + off) * math.cos(t), spring + (rise + off) * math.sin(t))], depth)[0]
            for t in np.linspace(0.15, math.pi - 0.15, 31)
        ]
        for a, b in zip(path, path[1:]):
            rod(face.mesh, a, b, 0.085, "op-trim", 6)
    xx, zz = fp(yc, spring + rise + 0.30)
    _rosette(face, xx, zz, 0.26)
    # The square car lintel beside the old portal has exposed mottled masonry.
    rng = np.random.default_rng(501)
    yc, half, spring, _ = profile_at("road", -17)
    xx, zz = fp(yc, spring)
    xs = np.linspace(xx - half + 0.06, xx + half - 0.06, 21)
    upper = [
        (x, zz + 0.095 + rng.uniform(0.03, 0.12) + 0.23 * math.sin(math.pi * i / 20))
        for i, x in enumerate(xs)
    ]
    face.relief([(xs[0], zz + 0.05), (xs[-1], zz + 0.05), *upper[::-1]], 0.035, "op-stone")
    for j in range(22):
        x = rng.uniform(xs[0] + 0.12, xs[-1] - 0.12)
        z = zz + 0.09 + rng.uniform(0, 0.07)
        radius = rng.uniform(0.035, 0.10)
        _safe_relief(
            face,
            [
                (x - radius, z),
                (x, z - radius * 0.32),
                (x + radius, z + radius * 0.23),
                (x, z + radius * 0.52),
            ],
            0.045,
            "op-base",
        )


def _west_tram_arch(mesh):
    from passages import arcade_edge

    # The western prampouch is a thin tiled transverse arch over open rails;
    # the long roofed gallery stands at the opposite end of the lane.
    west = -17.12
    east = -16.36
    left = arcade_edge(west) - 0.02
    right = 8.91
    mid = (left + right) / 2
    radius = (right - left) / 2
    spring = ground(west) + 2.22
    rise = 3.12
    crown = spring + rise + 0.31
    soffits = []
    for x, sign in ((west, -1), (east, 1)):
        pts = [
            (x, left - 0.44, -0.6),
            (x, right + 0.22, -0.6),
            (x, right + 0.22, crown),
            (x, left - 0.44, crown),
        ]
        f = Plane(mesh, np.array(pts if sign > 0 else pts[::-1]))
        opening = [(x, left, -1.2), (x, right, -1.2)]
        curve = [
            (x, mid + radius * math.cos(t), spring + rise * math.sin(t)) for t in np.linspace(0, math.pi, 31)
        ]
        opening.extend(curve)
        f.cuts.append(Polygon(f.flat(np.array(opening))))
        f.finish("op-render")
        soffits.append(curve)
    for a, b, c, d in zip(soffits[0], soffits[0][1:], soffits[1][1:], soffits[1]):
        mesh.face([a, b, c, d], "op-return")
        mesh.face([d, c, b, a], "op-return")
    for x in (west - 0.09, east + 0.09):
        q = [
            (x, left - 0.49, crown),
            (x, right + 0.26, crown),
            ((west + east) / 2, right + 0.26, crown + 0.21),
            ((west + east) / 2, left - 0.49, crown + 0.21),
        ]
        mesh.face(q if x > west else q[::-1], "op-roof", [(0, 1), (1, 1), (1, 0), (0, 0)])


def build(mesh):
    from passages import arcade_edge

    for ident, faces in _survey().items():
        for i, (kind, ring, holes) in enumerate(faces):
            if kind == 2:
                continue
            edges = ring - ring[0]
            if np.linalg.norm(np.cross(edges, np.roll(edges, -1, axis=0)).sum(0)) < 0.0001:
                continue
            f = Plane(mesh, ring, holes)
            if f.shape.is_empty:
                continue
            if kind == 1 or abs(f.normal[2]) > 0.27:
                f.textured(f.shape, "op-roof")
                continue
            if ring[:, 2].min() < 6:
                for lane, start, end in (
                    ("foot", -17.55, 18.05),
                    ("road", -17.55, 18.05),
                    ("tram", 3.1, 17.92),
                ):
                    if lane == "foot" and (ident, i) == (76298, 37):
                        # The lane reaches this oblique party wall inside the
                        # eastern vault, but crosses open sky in the lightwell.
                        # Keep the south façade between the two portal returns.
                        from passages import portal_x

                        west = portal_x("court-west", -7.87)
                        east = portal_x("court-east", -7.55)
                        f.cuts.extend(_arch_cut(f, lane, start, west))
                        f.cuts.extend(_arch_cut(f, lane, east, end))
                        continue
                    f.cuts.extend(_arch_cut(f, lane, start, end))
                if ident == 76033 and i == 27:
                    a, b, c, d = f.shape.bounds
                    f.cuts.append(
                        Polygon(
                            [
                                (a - 0.01, b - 0.1),
                                (c + 0.01, b - 0.1),
                                (c + 0.01, ground(_xy(f, c)[0]) + 3.60),
                                (a - 0.01, ground(_xy(f, a)[0]) + 3.60),
                            ]
                        )
                    )
                if ident == 76033 and i == 28:
                    # At the Josefská corner the lower façade returns onto the
                    # recessed arcade piers, clear of the actual swept rail path.
                    a, b, c, d = f.shape.bounds
                    y = arcade_edge(-17.24)
                    joint = (y - f.origin[1]) / f.right[1]
                    north = a if _xy(f, a)[1] > _xy(f, c)[1] else c
                    f.cuts.append(
                        box(
                            min(joint, north) - 0.004,
                            b - 0.1,
                            max(joint, north) + 0.004,
                            ground(-17.24) + 3.60,
                        )
                    )
            if (ident, i) in ((76033, 28), (76298, 39)):
                _josefska(f)
                if i == 28:
                    _portal_rim(f)
            else:
                _other_wall(f, ident, i)
    _gable(mesh)
    _hoist(mesh)
    _west_tram_arch(mesh)
