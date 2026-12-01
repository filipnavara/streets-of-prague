"""Public passages through the Oettingen Palace, east/north/up in local metres."""

import math
from itertools import pairwise

import numpy as np
from craft import rod
from PIL import Image, ImageDraw
from shapely import constrained_delaunay_triangles, get_parts, union_all
from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient

SIDE_CENTRES = (-14.0, -9.60, -5.20, -0.80, 5.15, 8.55, 11.95, 15.35)


# Sloping alignments are from the tile's footways, road and interlaced tracks.
def ground(x):
    return -0.02 - 0.022 * x


def profile_at(kind, x):
    """Return centre northing, half-width, spring elevation and semi-ellipse rise."""
    g = ground(x)
    if kind == "foot":
        half = np.interp(
            x,
            [-16.7, -14, -4, -2.75, 7.36, 9.3, 15.2, 17.65],
            [1.77, 1.96, 2.01, 2.0, 2.0, 1.93, 1.83, 1.67],
        )
        spring = np.interp(x, [-16.7, -14, -2.75, 7.36, 17.65], [2.28, 2.19, 2.14, 2.03, 1.93])
        rise = np.interp(x, [-16.7, -14, -2.75, 7.36, 17.65], [1.64, 1.40, 1.29, 1.38, 1.52])
        return -5.82, float(half), g + spring, float(rise)
    if kind == "road":
        rise = float(np.interp(x, [-17, -16.25, -14.5, 15, 17.5], [0, 0, 1.33, 1.15, 0.83]))
        return 0.600 + 0.0431 * x, 2.22, g + 3.72 - rise, rise
    if kind == "tram":
        t = float(np.clip((x - 3.38) / 13.28, 0, 1))
        return 7.76 + 0.096 * x, 2.52 + 0.52 * t, g + 1.94, 3.30
    raise ValueError(f"Unknown palace passage {kind!r}")


# Survey wall planes, in west-to-east order. A skewed portal is clipped along
# this x(y) line instead of extending a horizontal slice past a diagonal façade.
PLANES = {
    "west": ((-17.24, 4.36), (-16.46, -8.66)),
    "east": ((17.27, 5.77), (17.70, -7.21)),
    "court-west": ((-2.81, -3.74), (-2.68, -7.87)),
    "court-east": ((7.34, -3.42), (7.40, -7.55)),
    "gallery-west": ((3.22, 11.12), (3.51, 5.38)),
    "gallery-east": ((16.49, 12.79), (16.77, 5.79)),
}


def portal_x(plane, y):
    (a, b), (c, d) = PLANES[plane]
    return a + (y - b) * (c - a) / (d - b)


def arcade_edge(x):
    """South edge of the tram corridor: keep its surveyed piers clear of both swept paths."""
    rail = np.interp(x, [-18.16, -13.14, -5.49, -0.58, 4.21], [4.61, 5.32, 6.26, 6.87, 7.46])
    survey = 4.36 + (x + 17.24) * (5.38 - 4.36) / (3.51 + 17.24)
    return min(survey, float(rail) - 1.62)


PLASTER = "let-passage-lime"
STONE = "let-passage-grey"
MOSAIC = "let-passage-mosaic"
COLORS = {
    "let-passage-rib": (194, 187, 172),
    "let-passage-foot-rib": (222, 215, 198),
    "let-passage-lintel": (145, 146, 136),
    "let-passage-plinth": (155, 147, 129),
    "let-passage-kerb": (155, 151, 141),
    "let-passage-iron": (63, 61, 55),
    "let-passage-brass": (175, 148, 94),
    "let-passage-oak": (113, 80, 54),
    "let-passage-panel": (130, 94, 63),
    "let-passage-lamp": (236, 226, 194),
    "let-passage-dirt": (144, 137, 123),
}


def images():
    from scipy.ndimage import gaussian_filter

    rng = np.random.default_rng(1948)
    noise = rng.normal(size=(96, 96))
    wear = gaussian_filter(noise, 4, mode="wrap") * 20 + noise * 0.6
    # U records the loss of daylight into each room; V rises up the coating.
    # Every adjoining face samples the same field, independent of triangulation.
    shade = np.linspace(0, 1, 96)[None, :, None]
    daylight, deep = np.array([222, 216, 203]), np.array([112, 107, 98])
    plaster = Image.fromarray(
        np.uint8(np.clip(daylight + (deep - daylight) * shade + wear[:, :, None], 0, 255))
    )
    lower_noise = gaussian_filter(noise, (7, 2), mode="wrap")
    tide = 22 * np.clip(lower_noise * 6 + np.linspace(-0.2, 0.8, 96)[:, None], 0, 1.3)
    grey = Image.fromarray(np.uint8(np.clip([174, 170, 155] + (wear * 1.8 - tide)[:, :, None], 0, 255)))
    # The field and its single bands are both mixed marble cubes; the pattern
    # comes from their average colour, without a dark outline around each square.
    size = 168
    mosaic = Image.new("RGB", (size, size), (148, 147, 140))
    draw = ImageDraw.Draw(mosaic)
    for row in range(28):
        for col in range(28):
            value = int(rng.normal(0, 12))
            dark = row < 3 or col < 3
            color = (151, 151, 147) if dark else (181, 179, 172)
            x, y = col * 6, row * 6
            draw.rectangle(
                (x, y, x + 5, y + 5),
                fill=tuple(c + value for c in color),
            )
            draw.line((x, y, x + 2, y), fill=tuple(c + value - 12 for c in color))
            draw.point((x + 1, y + 1), fill=tuple(c + value + 10 for c in color))
    mosaic = Image.fromarray(
        np.uint8(np.clip(np.asarray(mosaic) + rng.normal(0, 5, (size, size, 1)), 0, 255))
    )
    return {
        PLASTER: plaster,
        STONE: grey,
        MOSAIC: mosaic,
    }


def bounds_at(kind, plane, t):
    # Solve the intersection of the radial sample with the slanted survey wall.
    (a, _b), (c, _d) = PLANES[plane]
    x = (a + c) * 0.5
    for _ in range(3):
        cy, r, _, _ = profile_at(kind, x)
        x = portal_x(plane, cy + t * r)
    return x


def linings(kind):
    if kind == "foot":
        return (("west", "court-west"), ("court-east", "east"))
    if kind == "road":
        return (("west", "east"),)
    return (("gallery-west", "gallery-east"),)


SIDE_WIDTH = 2.30
SIDE_SPRING = 2.10
SIDE_RISE = 1.20


def arc_hole(x, width, rise, spring, lo):
    angles = np.linspace(0, math.pi, 19)
    return Polygon(
        [
            (x - width / 2, lo),
            (x + width / 2, lo),
            *((x + width * math.cos(t) / 2, spring + rise * math.sin(t)) for t in angles),
        ]
    )


def triangles(poly):
    for part in get_parts(constrained_delaunay_triangles(poly)):
        if part.area > 0.00001:
            yield np.array(orient(part, 1).exterior.coords)[:3]


def coat(mesh, points, kind, span, *, normals=None, offset=0):
    falloff, strength = {"foot": (3.1, 0.87), "road": (4.0, 1.0), "tram": (3.5, 0.77)}[kind]
    left, right = span
    uv = []
    for x, _y, z in points:
        distance = max(0, min(x - left, right - x))
        darkness = strength * (1 - math.exp(-distance / falloff))
        uv.append(
            (
                np.clip(darkness + offset, 0, 1),
                np.clip((z - ground(x) + 0.4) / 6.0, 0, 1),
            )
        )
    mesh.face(points, PLASTER, uv, normals)


def side_mesh(mesh, shape, y_at, sign, kind=None, span=None, plinth=False):
    # Develop the inside face in (east, height above pavement); its width drifts
    # with the survey and it descends with the street.
    for tri in triangles(shape):
        if sign < 0:
            tri = tri[::-1]
        pts = [(x, y_at(x), ground(x) + z) for x, z in tri]
        if kind:
            coat(mesh, pts, kind, span, offset=0.11 if plinth else 0)
        else:
            # The open-air arcade has grime at the foot of the wall.
            lo, hi = shape.bounds[0], shape.bounds[2]
            uv = [((x - lo) / max(hi - lo, 0.01), 1 - np.clip(z / 3.6, 0, 1)) for x, z in tri]
            mesh.face(pts, STONE, uv)


def local_bounds(kind, sign, x):
    cy, r, _, _ = profile_at(kind, x)
    return cy + sign * r


def pier_face(mesh, kind, sign, plane0, plane1):
    x0 = bounds_at(kind, plane0, sign)
    x1 = bounds_at(kind, plane1, sign)
    xs = sorted(
        {
            x0,
            x1,
            *[x for x in (-16.25, -14.5, 15) if x0 < x < x1],
            *np.linspace(x0, x1, max(2, math.ceil((x1 - x0) / 2))),
        }
    )
    top = [(x, profile_at(kind, x)[2] - ground(x)) for x in xs]
    poly = Polygon([(x0, -1.2), (x1, -1.2), *top[::-1]])
    y_at = lambda x: local_bounds(kind, sign, x)
    # The photographed openings continue through the wall shared by the road
    # and tram. Inside the tram vault their heads cut into the curved ceiling.
    if (kind == "road" and sign == 1) or (kind == "tram" and sign == -1):
        poly = poly.difference(
            union_all([arc_hole(c, SIDE_WIDTH, SIDE_RISE, SIDE_SPRING, -1.3) for c in SIDE_CENTRES])
        )
    if kind == "foot" and sign == 1 and x0 < 0:
        poly = poly.difference(box(-5.66, -1.3, -4.10, 2.44))
    for a, b in pairwise(xs):
        segment = poly.intersection(box(a, -1.3, b, 6))
        if segment.area < 0.0001:
            continue
        plinth_height = 0.35 if kind == "foot" else 0.42
        base = box(a, -1.3, b, plinth_height)
        side_mesh(mesh, segment.intersection(base), y_at, sign, kind, (x0, x1), plinth=True)
        side_mesh(mesh, segment.difference(base), y_at, sign, kind, (x0, x1))


def side_stonework(mesh):
    # Transverse arched openings between the tram lane and road. The ceiling
    # and both jambs span the thickness between the two inner wall faces.
    for c in SIDE_CENTRES:
        h = SIDE_WIDTH / 2
        pts = [(c - h, -1.2)]
        for t in np.linspace(math.pi, 0, 19):
            pts.append((c + h * math.cos(t), SIDE_SPRING + SIDE_RISE * math.sin(t)))
        pts.append((c + h, -1.2))

        def outer(x, z, open_lane=c < 3.4):
            if open_lane:
                return arcade_edge(x)
            return junction("tram", x, z, -1)

        for (x, z), (q, k) in pairwise(pts):
            a = junction("road", x, z, 1)
            b = junction("road", q, k, 1)
            pts3 = [
                (x, a, z + ground(x)),
                (x, outer(x, z), z + ground(x)),
                (q, outer(q, k), k + ground(q)),
                (q, b, k + ground(q)),
            ]
            coat(mesh, pts3, "tram", (-17, 17), offset=-0.16 if c < 3.4 else 0.03)
    # Recessed arcade replaces the CityGML solid wall under the cornice.
    x0, x1 = -17.24, 3.51
    voids = union_all([arc_hole(c, SIDE_WIDTH, SIDE_RISE, SIDE_SPRING, -1.3) for c in SIDE_CENTRES[:4]])
    shape = box(x0, -1.2, x1, 3.60).difference(voids)
    ys = lambda x: 4.36 + (x + 17.24) * (5.38 - 4.36) / 20.75
    for a, b in pairwise(np.linspace(x0, x1, 15)):
        strip = shape.intersection(box(a, -1.3, b, 3.61))
        if not strip.is_empty:
            side_mesh(mesh, strip, arcade_edge, -1)
        mesh.face(
            [
                (a, arcade_edge(a), ground(a) + 3.6),
                (a, ys(a), ground(a) + 3.6),
                (b, ys(b), ground(b) + 3.6),
                (b, arcade_edge(b), ground(b) + 3.6),
            ],
            "let-passage-rib",
        )


STATIONS = {
    "foot": [-14.45, -10.65, -7.12, -3.18, 7.88, 11.46, 15.10],
    "road": [-14.20, -10.54, -6.84, -3.06, 0.70, 4.42, 8.15, 11.85, 15.44],
    "tram": [],
}


def vault_bulge(kind, x):
    if kind == "tram":
        return 0.0
    a, b = next(
        (p for p in linings(kind) if x <= bounds_at(kind, p[1], 0) + 0.4),
        linings(kind)[-1],
    )
    lo, hi = bounds_at(kind, a, 0), bounds_at(kind, b, 0)
    bays = [lo, *[v for v in STATIONS[kind] if lo < v < hi], hi]
    i = int(np.clip(np.searchsorted(bays, x) - 1, 0, len(bays) - 2))
    return 0.19 * math.sin(math.pi * np.clip((x - bays[i]) / (bays[i + 1] - bays[i]), 0, 1))


def junction(kind, x, z, sign):
    cy, r, spring, rise = profile_at(kind, x)
    lift = z - (spring - ground(x))
    if lift <= 0 or rise < 0.1:
        return cy + sign * r
    bulge = vault_bulge(kind, x)
    q = 2 * lift / (rise + math.sqrt(rise * rise + 4 * bulge * lift))
    return cy + sign * r * math.sqrt(max(0, 1 - q * q))


def chamber(mesh, kind, first, last):
    begin, end = bounds_at(kind, first, 0), bounds_at(kind, last, 0)
    interior = STATIONS[kind]
    stations = [begin, *[x for x in interior if begin + 0.15 < x < end - 0.15], end]

    # The two observed walking passages have transverse arches separating slightly
    # swelling bays. The longer tram gallery is a continuous white barrel vault.
    def shell(x, t):
        cy, r, spring, rise = profile_at(kind, x)
        z = spring + rise * math.sqrt(max(0, 1 - t * t))
        if kind != "tram" and rise > 0.1:
            i = int(np.clip(np.searchsorted(stations, x) - 1, 0, len(stations) - 2))
            u = np.clip((x - stations[i]) / (stations[i + 1] - stations[i]), 0, 1)
            z += 0.19 * math.sin(math.pi * u) * max(0, 1 - t * t)
        return cy + r * t, z

    # Side openings in the thick north wall enter the crown of the cross-vault
    # at its shoulders; omit only the small pieces occupied by a transverse arch.
    def trim(x, t):
        if kind == "foot":
            return t
        cy, r, _, _ = profile_at(kind, x)
        c = min(SIDE_CENTRES, key=lambda c: abs(c - x))
        fraction = 2 * (x - c) / SIDE_WIDTH
        if abs(fraction) >= 1:
            return t
        cap = SIDE_SPRING + SIDE_RISE * math.sqrt(1 - fraction * fraction)
        sign = 1 if kind == "road" else -1
        limit = (junction(kind, x, cap, sign) - cy) / r
        if sign * t > 0:
            return t * abs(limit)
        return t

    xs = sorted(
        {
            *np.linspace(begin, end, math.ceil((end - begin) / 0.70) + 1),
            *stations,
            *[x for x in (-16.25, -14.50, 15.0) if begin < x < end],
            *[
                v
                for c in SIDE_CENTRES
                for v in c + SIDE_WIDTH / 2 * np.cos(np.linspace(0, math.pi, 19))
                if kind != "foot" and begin < v < end
            ],
        }
    )
    angles = np.linspace(-math.pi / 2, math.pi / 2, 19)
    ts = np.sin(angles)

    def pt(x, t):
        if abs(x - begin) < 0.001:
            x = bounds_at(kind, first, t)
        elif abs(x - end) < 0.001:
            x = bounds_at(kind, last, t)
        y, z = shell(x, t)
        return np.array([x, y, z])

    def roof_row(x):
        _cy, r, _spring, rise = profile_at(kind, x)
        crown_swell = vault_bulge(kind, x) if rise > 0.1 else 0
        row = []
        for sample in ts:
            t = trim(x, sample)
            q = math.sqrt(max(0, 1 - t * t))
            # The normal follows the ellipse through adjacent strips. Flat
            # face normals made the smoothly plastered vault appear to be planks.
            ny = -(rise + 2 * crown_swell * q) * t
            normal = (
                np.array([0.022 * r * q - 0.045 * ny, ny, -r * q])
                if rise > 0.01
                else np.array([-0.022, 0, -1])
            )
            row.append((pt(x, t), normal / np.linalg.norm(normal)))
        return row

    for left, right in pairwise(roof_row(x) for x in xs):
        for a, b, c, d in zip(left, left[1:], right, right[1:]):
            points, normals = zip(a, b, d, c)
            coat(mesh, points, kind, (begin, end), normals=normals)
    for sign in (-1, 1):
        pier_face(mesh, kind, sign, first, last)
    for x in stations[1:-1]:
        thickness = 0.17 if kind == "road" else 0.13
        inner = []
        for sign in (-1, 1):
            xx = x + sign * thickness
            cy, r, spring, rise = profile_at(kind, xx)
            inner.append(
                np.column_stack(
                    (
                        np.full_like(ts, xx),
                        cy + (r - 0.11) * ts,
                        spring + (rise - 0.085) * np.sqrt(1 - ts**2) - 0.09,
                    )
                )
            )
            for t, v, p, q in zip(ts, ts[1:], inner[-1], inner[-1][1:]):
                pts = [pt(xx, t), pt(xx, v), q, p]
                coat(mesh, pts[::sign], kind, (begin, end), offset=0.045)
        for p, q, v, w in zip(inner[0], inner[0][1:], inner[1], inner[1][1:]):
            coat(mesh, [p, q, w, v], kind, (begin, end), offset=0.025)
        for sign in (-1, 1):
            cy, r, spring, _ = profile_at(kind, x)
            # Do not place an isolated pier in the middle of a lateral opening.
            if kind == "road" and sign == 1 and min(abs(x - c) for c in SIDE_CENTRES) < SIDE_WIDTH * 0.52:
                continue
            y = cy + sign * (r - 0.055)
            plan = [
                (x - thickness, y - 0.064),
                (x + thickness, y - 0.064),
                (x + thickness, y + 0.064),
                (x - thickness, y + 0.064),
            ]
            low, high = ground(x) - 1, spring - 0.04
            for a, b in zip(plan, plan[1:] + plan[:1]):
                coat(
                    mesh,
                    [(*a, low), (*b, low), (*b, high), (*a, high)],
                    kind,
                    (begin, end),
                    offset=0.035,
                )
            coat(mesh, [(*p, high) for p in plan], kind, (begin, end), offset=0.035)


def corridor(kind, first, last, extra=0.0):
    edges = []
    for sign in (-1, 1):
        x0 = bounds_at(kind, first, sign) - extra
        x1 = bounds_at(kind, last, sign) + extra
        side = [(x, local_bounds(kind, sign, x)) for x in np.linspace(x0, x1, 16)]
        edges.extend(side if sign == -1 else side[::-1])
    return Polygon(edges)


def walking_floor():
    # Continue a short distance outside each façade so coordinate rounding in
    # the survey hull cannot leave a millimetre-wide barrier across its mouth.
    foot = corridor("foot", "west", "east", 0.55)
    yard = Polygon([(-2.81, -3.74), (7.34, -3.42), (7.40, -7.77), (-2.68, -7.97)])
    road = corridor("road", "west", "east", 0.55)
    gallery = corridor("tram", "gallery-west", "gallery-east", 0.55)
    xx = np.linspace(-18.05, 3.53, 29)
    north = lambda x: float(np.interp(x, [-18.16, -13.07, -0.6, 4.19], [4.61, 5.69, 7.04, 7.55])) + 1.64
    lane = Polygon([(x, arcade_edge(x)) for x in xx] + [(x, north(x)) for x in xx[::-1]])
    interlinks = []
    for c in SIDE_CENTRES:
        south = local_bounds("road", 1, c)
        north_edge = arcade_edge(c) if c < 3.4 else local_bounds("tram", -1, c)
        interlinks.append(box(c - SIDE_WIDTH / 2, south - 0.14, c + SIDE_WIDTH / 2, north_edge + 0.18))
    passage = union_all([foot, yard, road, gallery, lane, *interlinks])
    # Restrict the replacement to the palace's two passages, side piers, and
    # southern side of the tram corridor. The existing church stands across the tracks.
    patch = Polygon(
        [
            (-16.46, -8.66),
            (17.70, -7.95),
            (17.27, 5.77),
            (16.77, 5.79),
            (16.49, 12.79),
            (3.22, 11.12),
            (3.51, 5.38),
            (-17.24, 4.36),
        ]
    )
    return passage, patch.difference(passage)


# DTM lattice samples under the mosaic and its margins. The two sides of the
# street slope differently, especially beside the courtyard.
PAVING_HEIGHTS = np.array(
    [
        [0.5, 0.5, 0.6, 0.8, 1.0, 1.1, 0.7, 0.4, 0.1, -0.4, -0.9, -0.7],
        [0.4, 0.4, 0.3, 0.1, 0.0, 0.0, -0.1, -0.2, -0.2, -0.1, -0.4, -0.4],
        [0.4, 0.3, 0.3, 0.3, 0.3, 0.3, 0.9, 0.7, 0.4, 0.0, -0.4, -0.4],
        [0.4, 0.3, 0.3, 0.3, 0.3, 0.3, -0.1, -0.2, -0.2, -0.3, -0.4, -0.4],
        [0.5, 0.3, 0.3, 0.3, 0.3, -0.1, -0.1, -0.2, -0.2, -0.3, -0.4, -0.5],
    ]
)


def paving_height(x, y):
    u, v = (
        np.clip((x + 21.7432) / 4.03226, 0, 10.99),
        np.clip((y + 10.13645) / 4.03226, 0, 3.99),
    )
    i, j = int(u), int(v)
    u -= i
    v -= j
    lo, hi = PAVING_HEIGHTS[j : j + 2, i : i + 2]
    return (lo[0] * (1 - u) + lo[1] * u) * (1 - v) + (hi[0] * (1 - u) + hi[1] * u) * v


def floor_details(mesh):
    # The road and the live rails already supply cobbles. Only the foot corridor
    # carries continuous small stone cubes with the dark border crossing the yard.
    footprint = union_all(
        [
            corridor("foot", "west", "east"),
            # The south wall of the yard is IPR 76298 face 37. Run the
            # cubes a little under all four walls to close the paving seam.
            Polygon([(-2.81, -3.74), (7.34, -3.42), (7.40, -7.55), (-2.68, -7.87)]).buffer(
                0.10, join_style="mitre"
            ),
        ]
    )
    unit = 1.16
    for i in range(-16, 17):
        for j in range(-8, -2):
            x0, y0 = i * unit, j * unit
            tile = footprint.intersection(box(x0, y0, x0 + unit, y0 + unit))
            for tri in triangles(tile):
                mesh.face(
                    [(x, y, paving_height(x, y) + 0.085) for x, y in tri],
                    MOSAIC,
                    [((x - x0) / unit, 1 - (y - y0) / unit) for x, y in tri],
                )
    for sign in (-1, 1):
        for x, nx in pairwise(np.linspace(-16.9, 17.42, 32)):
            y = local_bounds("road", sign, x)
            ny = local_bounds("road", sign, nx)
            lip = y - sign * 0.24
            nlim = ny - sign * 0.24
            pts = [
                (x, y, paving_height(x, y) + 0.125),
                (nx, ny, paving_height(nx, ny) + 0.125),
                (nx, nlim, paving_height(nx, nlim) + 0.125),
                (x, lip, paving_height(x, lip) + 0.125),
            ]
            mesh.face(pts[::-sign], "let-passage-kerb")
            a, b = pts[2:]
            mesh.face(
                [a, b, (b[0], b[1], b[2] - 0.18), (a[0], a[1], a[2] - 0.18)][::sign],
                "let-passage-plinth",
            )


def door_and_lantern(mesh):
    # Panelled door beside the courtyard, cut into its own deep jamb.
    x0, x1 = -5.66, -4.10
    front = local_bounds("foot", 1, (x0 + x1) / 2)
    back = front + 0.21
    z = ground((x0 + x1) / 2)
    for x in (x0, x1):
        mesh.box(
            x - 0.034,
            front - 0.035,
            x + 0.034,
            back,
            z - 0.2,
            z + 2.45,
            "let-passage-oak",
        )
    mesh.box(x0, front - 0.04, x1, back, z + 2.38, z + 2.46, "let-passage-oak")
    mesh.box(x0, back - 0.08, x1, back, z - 0.52, z + 2.41, "let-passage-oak")
    for x in (x0 + 0.38, x1 - 0.38):
        for base, h in ((0.18, 0.38), (0.69, 0.76), (1.60, 0.59)):
            mesh.box(
                x - 0.28,
                back - 0.14,
                x + 0.28,
                back - 0.08,
                z + base,
                z + base + h,
                "let-passage-panel",
            )
    rod(
        mesh,
        (-4.99, back - 0.18, z + 1.00),
        (-5.09, back - 0.18, z + 1.00),
        0.025,
        "let-passage-brass",
    )
    # Wrought bracket and tapered four-pane lantern on the north courtyard wall.
    x, y = 1.58, -3.65
    z = 3.10 + ground(x)
    for a, b in [
        ((x, y, z), (x, y - 0.54, z + 0.03)),
        ((x, y, z - 0.24), (x, y - 0.33, z + 0.02)),
        ((x, y - 0.50, z + 0.02), (x, y - 0.50, z + 0.22)),
    ]:
        rod(mesh, a, b, 0.033, "let-passage-iron")
    centre = np.array([x, y - 0.5])
    corners = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]])
    rings = [
        np.column_stack((centre + corners * r, np.full(4, z + h)))
        for r, h in [(0.064, 0.20), (0.15, 0.58), (0.17, 0.62), (0.035, 0.73)]
    ]
    for j, (lo, hi) in enumerate(pairwise(rings)):
        for i in range(4):
            k = (i + 1) % 4
            mesh.face(
                [lo[i], lo[k], hi[k], hi[i]],
                "let-passage-lamp" if j == 0 else "let-passage-iron",
            )
            if j == 0:
                rod(mesh, lo[i], hi[i], 0.014, "let-passage-iron", 4)


def build(mesh):
    for kind in ("foot", "road", "tram"):
        for first, last in linings(kind):
            chamber(mesh, kind, first, last)
    side_stonework(mesh)
    door_and_lantern(mesh)
    floor_details(mesh)
