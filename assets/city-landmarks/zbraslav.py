"""Zbraslavský zámek, the convent (čp. 2) and the sala terrena across its open court.

Rebuild only this site with pipeline/.venv/bin/python assets/city-landmarks/zbraslav.py.
Local X follows the King's Hall façade, local Y points away from the courtyard.
The script prints the site's placement for assets/city-landmarks/placement.json.
"""

import math

if __name__ == "__main__":
    import json

    from build import build
    from craft import square_crs

import numpy as np
import shapely
from craft import Atlas, rod, unit
from masonry import arch, polygons
from materials import SCALE
from PIL import Image, ImageDraw
from shapely.geometry import Point, Polygon, box
from shapely.geometry.polygon import orient

SITE = ("zbraslavsky-zamek", "Zbraslavský zámek", "8-7", [220270, 220329], (-5286, -9095), 20.3, 198.0)
COPYRIGHT = "CityGML © IPR Praha, CC BY 4.0. Custom architecture and procedural materials: Streets of Prague."


def textures():
    rng = np.random.default_rng(220270)
    y, x = np.indices((192, 192))
    # Small overlapping plain tiles. Rounded tails cast a fine shadow over the next course.
    row = y // 12
    offset = x + 4 * (row % 2)
    tail = (y % 12) - (11 - 0.16 * (offset % 8 - 3.5) ** 2)
    grain = (
        rng.normal(0, 7, (16, 24))[row, offset // 8 % 24]
        + rng.normal(0, 2.4, x.shape)
        - 18 * (tail > -0.5)
        - 12 * (offset % 8 == 0)
        + 3 * (offset % 8 == 1)
    )
    images = {"zbraslav-tile": Image.fromarray(np.uint8(np.clip((169, 84, 62) + grain[:, :, None], 0, 255)))}
    SCALE["zbraslav-tile"] = (4.25, 4.55)
    for name, nx, ny in [("sash", 3, 5), ("cloister", 5, 9), ("hall", 4, 6), ("oculus", 2, 2)]:
        w, h = 88, 128
        y, x = np.indices((h, w))
        light = (
            42 * (1 - y / h)
            + 4 * np.cos(x / 14 - y / 22)
            + rng.uniform(-9, 9, (ny, nx))[y * ny // h, x * nx // w]
        )
        # Uneven old panes reflect sky in the upper lights and the court below.
        horizon = 0.53 + 0.07 * np.sin(7 * x / w) + 0.04 * np.sin(19 * x / w)
        sky = np.clip((horizon - y / h) * 9, 0, 1)
        tint = sky[:, :, None] * np.array([9, 21, 32])
        im = Image.fromarray(np.uint8(np.clip((52, 65, 66) + tint + light[:, :, None], 0, 255)))
        d = ImageDraw.Draw(im)
        timber = (66, 52, 43)
        d.rectangle((0, 0, w - 1, h - 1), outline=timber, width=4)
        for i in range(1, nx):
            d.line((w * i / nx, 0, w * i / nx, h), fill=timber, width=3 if i * 2 == nx else 2)
        for j in range(1, ny):
            d.line((0, h * j / ny, w, h * j / ny), fill=timber, width=4 if j == 2 else 2)
        images[name] = im
    return Atlas(
        512,
        images,
        {
            "yellow": (226, 190, 113),
            "saffron": (221, 175, 85),
            "lime": (241, 231, 207),
            "stone": (174, 158, 133),
            "sandstone": (170, 151, 124),
            "key": (172, 143, 104),
            "tile-edge": (151, 78, 60),
            "flue": (58, 52, 48),
            "lead": (90, 90, 86),
            "iron": (71, 65, 58),
        },
    )


def ledge(face, left, right, z, height, depth, mat="lime"):
    if right - left > 0.04:
        face.ledge((left + right) / 2, z, right - left, height, depth, mat)


def pilaster(f, x, z, top, width=0.5):
    f.ledge(x, z, width, top - z, 0.12, "lime")
    f.ledge(x, z, width + 0.12, 0.24, 0.18, "stone")
    f.ledge(x, top - 0.42, width + 0.12, 0.19, 0.17, "lime")
    f.ledge(x, top - 0.23, width + 0.28, 0.23, 0.25, "lime")


def keystone(f, x, z, w, h):
    f.relief(
        [(x - w * 0.32, z), (x + w * 0.32, z), (x + w * 0.55, z + h), (x - w * 0.55, z + h)], 0.21, "key"
    )


def sash(f, x, z, w, h, pane="sash", hood=False):
    if not f.opening(x, z, w, h, infill=pane, trim="lime", depth=0.29, frame=0.14):
        return
    f.ledge(x, z - 0.07, w + 0.18, 0.12, 0.18, "stone")
    if hood:
        f.ledge(x, z + h + 0.06, w + 0.37, 0.16, 0.24, "stone")
        f.ledge(x, z + h + 0.22, w + 0.52, 0.10, 0.31, "lime")
    else:
        keystone(f, x, z + h - 0.03, min(0.6, w * 0.28), 0.32)


def oval(f, x, base, w, h):
    theta = np.linspace(0, math.tau, 25)[:-1]
    loop = np.column_stack((np.cos(theta) * w / 2, np.sin(theta) * h / 2))
    centre = [x, base + h / 2]
    outer, inner = centre + loop, centre + loop * 0.79
    f.cuts.append(Polygon(outer))
    f.strip(outer, inner, 0, 0.13, "lime")
    f.strip(inner, inner, 0.13, -0.22, "sandstone")
    f.fill(Polygon(inner), "oculus", -0.22, (x - w / 2, base, w, h))
    # Broken curved eyebrow with the key between the two shoulders.
    arc = np.linspace(math.pi * 0.13, math.pi * 0.87, 11)
    outline = np.column_stack((np.cos(arc) * (w / 2 + 0.20), np.sin(arc) * (h / 2 + 0.23))) + centre
    f.relief(np.vstack((outline, outline[::-1] + [0, 0.18])), 0.23, "lime")
    keystone(f, x, base + h - 0.04, 0.56, 0.44)


def bays(left, right, count):
    return [left + (right - left) * (i + 0.5) / count for i in range(count)]


def cloister_profile(x, width, bottom, crown):
    theta = np.linspace(0, math.pi, 15)
    return np.vstack(
        (
            [[x - width / 2, bottom], [x + width / 2, bottom]],
            np.column_stack((x + width / 2 * np.cos(theta), crown - 0.8 + 0.8 * np.sin(theta))),
        )
    )


def cloister(f, left, right, count):
    # The cloister has glazed arches. Its roof terraces are set back in the survey.
    w = min(3.12, (right - left) / count * 0.68)
    for i, x in enumerate(bays(left, right, count)):
        # Shallow segmental heads with a keystone and swept stucco shoulders.
        # The dark timber and its glass sit behind the stone reveal.
        outer = cloister_profile(x, w, 1.08, 7.15)
        inner = cloister_profile(x, w - 0.31, 1.24, 6.99)
        f.cuts.append(Polygon(outer))
        f.strip(outer, inner, 0, 0.12, "stone")
        f.strip(inner, inner, 0.12, -0.32, "sandstone")
        f.fill(Polygon(inner), "cloister", -0.32, (x - w / 2, 1.08, w, 6.07))
        f.ledge(x, 0.97, w + 0.26, 0.16, 0.23, "stone")
        keystone(f, x, 7.02, w * 0.25, 0.75)
        for side in (-1, 1):
            # Two concave shoulders turn up from the jamb into the cornice.
            scroll = np.array(
                [
                    [0.49, 6.16],
                    [0.59, 6.44],
                    [0.64, 6.78],
                    [0.51, 7.06],
                    [0.37, 7.26],
                    [0.31, 7.53],
                    [0.30, 7.78],
                    [0.16, 7.78],
                    [0.17, 7.50],
                    [0.23, 7.17],
                    [0.40, 6.90],
                    [0.49, 6.64],
                ]
            )
            scroll[:, 0] = x + side * w * scroll[:, 0]
            f.relief(scroll, 0.17, "lime")
        if i:
            pilaster(f, x - (right - left) / (2 * count), 0.50, 7.92, 0.55)
    ledge(f, left, right, 7.89, 0.28, 0.23)
    ledge(f, left - 0.09, right + 0.09, 8.17, 0.27, 0.35)
    ledge(f, left - 0.12, right + 0.12, 8.44, 0.12, 0.39, "tile-edge")


def upper_hall(f, left, right, count):
    # Piano nobile windows with oval lights directly above them.
    for x in bays(left, right, count):
        sash(f, x, 9.12, 2.52, 4.24, pane="hall", hood=True)
        oval(f, x, 14.2, 1.7, 1.84)
    for x in np.linspace(left + 0.22, right - 0.22, count + 1):
        pilaster(f, x, 8.58, 16.75, 0.46)
    ledge(f, left, right, 16.68, 0.28, 0.3)


def gable(f, left, right, index, high):
    middle = (left + right) / 2
    head = 13.15 if index != 185 else 13.55
    ledge(f, left, right, head - 0.36, 0.21, 0.28)
    ledge(f, left - 0.08, right + 0.08, head - 0.15, 0.18, 0.37)
    for x in bays(left + 0.35, right - 0.35, 2):
        sash(f, x, 2.10, 1.38, 1.22)
        sash(f, x, 4.37, 1.56, 2.28)
        sash(f, x, 9.04, 1.67, 2.84)
    for x in [left + 0.42, right - 0.42]:
        pilaster(f, x, 1.35, head - 0.37, 0.66)
    oval(f, middle, head + 1.07, 1.37, 1.83)
    # Small temple pediment with stepped shoulders in front of the surveyed end gable.
    span = (right - left) * 0.28
    z = high - 2.85
    f.relief([(middle - span, z), (middle + span, z), (middle, high + 0.21)], 0.16, "saffron")
    for s in [-1, 1]:
        a, b = (middle + s * span, z), (middle, high + 0.21)
        f.relief([a, b, (b[0], b[1] + 0.17), (a[0], a[1] + 0.17)], 0.30, "lime")
        f.ledge(middle + s * (span - 0.20), head + 0.05, 0.37, z - head, 0.18, "lime")


def exterior(f, index):
    l, lo, r, _ = f.shape.bounds
    # The east and west elevations run across several roofs in the same CityGML wall.
    # Split their window rhythm at the two ends of the projecting high pavilion.
    if index in (165, 182):
        axis = f.right[1]
        ends = sorted((y - f.origin[1]) / axis for y in ((-8.1, 9.3) if index == 165 else (-6.9, 9.9)))
        stretches = [(l, ends[0]), (ends[0], ends[1]), (ends[1], r)]
    else:
        stretches = [(l, r)]
    for left, right in stretches:
        # Eaves on the surveyed roof may slope slightly. Sample the wall itself
        # on this stretch, avoiding triangular gable peaks and dormers.
        mid = (left + right) / 2
        section = f.shape.intersection(box(mid - 0.02, -4, mid + 0.02, 30))
        if section.is_empty:
            continue
        eave = section.bounds[3]
        count = max(1, round((right - left) / 4.3))
        if index in (166, 168, 171, 172, 174, 175, 179, 181, 183, 184, 186, 187):
            count = 0
        if count:
            for x in bays(left, right, count):
                sash(f, x, 2.36, 1.48, 2.27)
                sash(f, x, 8.28, 1.65, 2.82, hood=index == 173)
                if eave > 16:
                    sash(f, x, 13.43, 1.45, 2.31)
            for x in (left + 0.29, right - 0.29):
                if lo < 1:
                    pilaster(f, x, 1.1, eave - 0.51, 0.51)
        ledge(f, left, right, eave - 0.47, 0.20, 0.22)
        ledge(f, left, right, eave - 0.27, 0.15, 0.31)
    if lo < 1 and r - l > 2:
        ledge(f, l, r, 6.78, 0.21, 0.17)


# Horizontal caps of the roof stacks. Nearby triangular survey faces are dormers.
CHIMNEY_CAPS = (0, 5, 10, 15, 20, 31, 36, 52, 57, 72, 86, 94)

# Number of glazed ground-floor bays on the survey segments around the U.
COURT = {191: 4, 202: 2, 215: 4, 223: 1, 224: 4, 227: 2, 228: 2, 231: 2, 232: 2, 250: 2, 251: 1}


def convent(f, index):
    l, _, r, hi = f.shape.bounds
    if index < 99:
        if any(cap < index <= cap + 4 for cap in CHIMNEY_CAPS):
            ledge(f, l - 0.06, r + 0.06, hi - 0.18, 0.14, 0.10, "stone")
        f.finish("lime" if index not in (28, 46, 51) else "key")
        return
    if index in COURT:
        cloister(f, l, r, COURT[index])
    if index in (223, 224, 227, 228, 231, 232, 250, 251):
        # The low cloister roofs double as terraces; the rail has daylight between pickets.
        def rail(u, z):
            return f.lift([u, z], -0.13)

        for z in (8.82, 9.43):
            rod(f.mesh, rail(l, z), rail(r, z), 0.033, "iron", 4)
        for x in np.linspace(l + 0.12, r - 0.12, max(2, round((r - l) / 0.31))):
            rod(f.mesh, rail(x, 8.52), rail(x, 9.43), 0.023, "iron", 4)
    if index == 202:
        upper_hall(f, l, r, 2)
    elif index in (198, 207):
        # The hall's two projecting central bays have one slightly lower bay either side.
        hall_x = -5.0 if index == 198 else 12.15
        centre = (hall_x - f.origin[0]) / f.right[0]
        upper_hall(f, centre - 2.25, centre + 2.25, 1)
        if index == 198:
            x = (-11.8 - f.origin[0]) / f.right[0]
            sash(f, x, 9.05, 1.46, 2.64)
    elif index in (164, 167, 180, 185):
        gable(f, l, r, index, hi)
    elif index in (191, 215):
        for x in bays(l, r, 3):
            sash(f, x, 9.33, 1.71, 2.67)
            sash(f, x, 13.69, 1.54, 2.13)
        for x in np.linspace(l + 0.35, r - 0.35, 4):
            pilaster(f, x, 8.58, hi - 0.42)
        ledge(f, l, r, hi - 0.37, 0.25, 0.30)
    elif index in (190, 194, 196, 200, 205, 211, 213, 217, 219):
        for x in bays(l, r, max(1, round((r - l) / 4.5))):
            sash(f, x, 9.08, 1.52, 2.65)
            if hi > 16.5 and index not in (200, 205):
                sash(f, x, 13.75, 1.42, 2.13)
        ledge(f, l, r, min(hi - 0.32, 16.8), 0.2, 0.23)
    elif index == 188:
        # The southern part is exposed to the park. The rest overlooks the cloister roof.
        for x in bays(l, r, 8):
            sash(f, x, 2.3, 1.42, 2.62)
            sash(f, x, 9.0, 1.55, 2.8)
        ledge(f, l, r, hi - 0.42, 0.23, 0.23)
    elif 164 <= index <= 182 or 235 <= index <= 244:
        exterior(f, index)
    f.bands.append((-4, 0.95, "stone"))
    f.finish("saffron" if index in (198, 202, 207) else "yellow")


ARCADE_WIDTHS = (3.10, 3.10, 3.80, 3.10, 3.10)


def sala(f, index):
    l, lo, r, hi = f.shape.bounds
    if index in (9, 11):
        # Five arched openings face the park, five face the cloister. Build both
        # sides of the masonry and its thickness; the centre bay is the through route.
        end = f.lift([[l, lo], [r, lo]])[:, :2]
        f.mesh.sala_faces[index] = end
        centres = bays(l + 0.24, r - 0.24, 5)
        for x, w in zip(centres, ARCADE_WIDTHS):
            outer = arch(x, lo - 0.45, w, 5.04, "round")
            f.cuts.append(Polygon(outer))
            f.strip(outer, outer, 0, -0.66, "sandstone")
            mould = outer.copy()
            mould[:, 0] = x + (mould[:, 0] - x) * (1 + 0.39 / w)
            mould[2:, 1] += 0.18 * np.sin(np.linspace(0, math.pi, len(mould) - 2))
            f.strip(mould, outer, 0.14, 0.14, "lime")
            f.strip(mould, mould, 0, 0.14, "lime")
            f.strip(outer, outer, 0.14, 0, "stone")
            keystone(f, x, lo + 4.52, 0.61, 0.43)
        for x in np.linspace(l + 0.28, r - 0.28, 6):
            pilaster(f, x, lo, hi - 0.22, 0.46)
        # The darkened interior face is drawn from the nave looking out.
        for poly in polygons(f.shape.difference(shapely.union_all(f.cuts))):
            for tri in shapely.get_parts(shapely.constrained_delaunay_triangles(poly)):
                pts = np.array(orient(tri, 1).exterior.coords)[:3]
                f.mesh.face(f.lift(pts[::-1], -0.66), "lime")
    if index in (9, 10, 11, 12):
        ledge(f, l, r, hi - 0.25, 0.09, 0.22)
        ledge(f, l, r, hi - 0.16, 0.12, 0.28)
    if index == 3:
        f.relief([(l, lo), (r, lo), ((l + r) / 2, hi)], 0.13, "lime")
        f.relief([(l + 0.44, lo + 0.15), (r - 0.44, lo + 0.15), ((l + r) / 2, hi - 0.24)], 0.16, "key")
    f.bands.append((-1, 1.96, "stone"))
    f.finish("yellow")


def decorate(f, index, kind, ring, ident):
    mesh = f.mesh
    if not hasattr(mesh, "sala_faces"):
        mesh.sala_faces = {}
        mesh.zbraslav_roofs = {}
    if kind == 1:
        if f.normal[2] > 0.3:
            mesh.zbraslav_roofs[ident, index] = (Polygon(ring[:, :2]).buffer(0), f)
        if ident == 220270 and index in CHIMNEY_CAPS:
            f.finish("flue")
        elif f.normal[2] > 0.995:
            f.finish("lead")
        else:
            f.finish("zbraslav-tile")
            if ident == 220270 and index in (124, 125, 126, 129, 131, 133, 134, 140, 141, 144, 145, 146):
                # The upper pitched caps oversail the lower slopes on all three pavilions.
                downhill = unit(f.normal[:2])
                for a, b in zip(ring, np.roll(ring, -1, axis=0)):
                    if max(a[2], b[2]) - ring[:, 2].min() > 0.12 or np.linalg.norm(b - a) < 1:
                        continue
                    ends = np.array([a, b])
                    pitch = np.linalg.norm(f.normal[:2]) / f.normal[2]
                    outer = ends + [*(0.40 * downhill), 0.015]
                    upper = ends + [*(-0.65 * downhill), 0.65 * pitch + 0.03]
                    lip = outer - [0, 0, 0.18]
                    back = ends + [*(-0.20 * downhill), -0.12]
                    # The fascia and soffit close the projecting roof on the uphill
                    # side as well; from the court the eye is below this overhang.
                    mesh.face([outer[0], outer[1], upper[1], upper[0]], "tile-edge")
                    mesh.face([outer[1], outer[0], lip[0], lip[1]], "tile-edge")
                    mesh.face([lip[1], lip[0], back[0], back[1]], "key")
                    for i in range(2):
                        end_cap = [upper[i], outer[i], lip[i], back[i]]
                        mesh.face(end_cap if i else end_cap[::-1], "tile-edge")
    elif ident == 220329:
        sala(f, index)
    else:
        convent(f, index)


def dormer(mesh, ident, xy, width):
    # Each small shed dormer springs from the surveyed slope, facing downhill.
    p = Point(xy)
    hits = [f for (bid, _), (roof, f) in mesh.zbraslav_roofs.items() if bid == ident and roof.covers(p)]
    if not hits:
        return

    def roof_at(f):
        return f.origin[2] - np.dot(np.array(xy) - f.origin[:2], f.normal[:2]) / f.normal[2]

    f = max(hits, key=roof_at)
    if f.normal[2] > 0.98:
        return
    back = -unit(f.normal[:2])
    right = np.array([back[1], -back[0]])
    z = roof_at(f)
    rise = 0.73 if width < 1.6 else 0.94

    def v(x, y, h):
        return [*(np.array(xy) + x * right + y * back), z + h]

    a, b = -width / 2, width / 2
    length = rise / (np.linalg.norm(f.normal[:2]) / f.normal[2]) * 1.38

    # A recessed four-pane light, cheeks, and the half-hipped little tile hood.
    def rim(left, right, bottom, top, setback):
        return [
            v(left, setback, bottom),
            v(right, setback, bottom),
            v(right, setback, top),
            v(left, setback, top),
        ]

    frame = rim(a, b, -0.11, rise, 0)
    opening = rim(a + 0.12, b - 0.12, 0.12, rise - 0.10, 0)
    glass = rim(a + 0.12, b - 0.12, 0.12, rise - 0.10, 0.09)
    for i in range(4):
        j = (i + 1) % 4
        mesh.face([frame[i], frame[j], opening[j], opening[i]], "key")
        mesh.face([opening[i], opening[j], glass[j], glass[i]], "sandstone")
    mesh.face(glass, "oculus")

    def crown(x, y, h):
        return v(x, y, h + rise)

    for side in (-1, 1):
        x = side * b
        cheek = [v(x, 0, -0.10), crown(x, length, rise * 0.28), crown(x, 0, 0)]
        mesh.face(cheek if side == 1 else cheek[::-1], "key")
        eave = x + 0.16 * side
        roof = [
            crown(eave, -0.18, -0.02),
            crown(eave, length, 0.26),
            crown(0, length, 0.35),
            crown(0, 0.34, 0.34),
        ]
        mesh.face(roof if side == 1 else roof[::-1], "zbraslav-tile")
    mesh.face(
        [crown(a - 0.16, -0.18, -0.02), crown(b + 0.16, -0.18, -0.02), crown(0, 0.34, 0.34)], "zbraslav-tile"
    )


def finish(mesh):
    for x in (-12.3, -4.6, 1.1, 5.7, 11.9, 19.5):
        dormer(mesh, 220270, (x, 25.9 if x < -3 or x > 10 else 18.3), 1.45)
    for x in (-6.0, -0.5, 5.2, 11.0):
        dormer(mesh, 220329, (x, -35.7), 1.44)
        dormer(mesh, 220329, (x, -43.1), 1.44)
    for x in (-2.5, 3.3, 8.7):
        dormer(mesh, 220329, (x, -37.4), 1.12)
        dormer(mesh, 220329, (x, -41.7), 1.12)
    for x in (-28.0, -19.2, 25.0, 35.0):
        for y in (-34, -23, -13, 15, 28, 37):
            dormer(mesh, 220270, (x, y), 1.32)
    dormer(mesh, 220270, (3.52, 21.9), 1.16)
    rod(mesh, [3.45, 23.35, 24.38], [3.45, 23.35, 25.55], 0.034, "lead", 5)
    # The pavilion walls are slightly skewed in plan. Use both actual wall
    # edges for the arcade floor, the piers and the underside of the ceiling.
    north = mesh.sala_faces[9]
    south = mesh.sala_faces[11]
    north, south = (e[np.argsort(e[:, 0])] for e in (north, south))
    floor = np.array([south[0], south[1], north[1], north[0]])
    mesh.face([[*p, 6.04] for p in floor[::-1]], "lime")
    # Render end walls from within the open volume as well.
    for a, b in [(north[0], south[0]), (south[1], north[1])]:
        mesh.wall(b, a, 1.08, 6.05, "yellow")
    walls = []
    for end, other in [(south, north), (north, south)]:
        across = unit(end[1] - end[0])
        inward = unit(other.mean(0) - end.mean(0))
        length = np.linalg.norm(end[1] - end[0])
        centres = bays(0.24, length - 0.24, 5)
        openings = [(x - w / 2, x + w / 2) for x, w in zip(centres, ARCADE_WIDTHS)]
        for a, b in zip([0] + [r for _, r in openings], [l for l, _ in openings] + [length]):
            p, q = end[0] + a * across, end[0] + b * across
            walls.append(
                [[p.tolist(), q.tolist(), (q + 0.66 * inward).tolist(), (p + 0.66 * inward).tolist()]]
            )
    for i, side in enumerate((1, -1)):
        a, b = south[i], north[i]
        wall = [a, b, b + [side * 0.55, 0], a + [side * 0.55, 0]]
        walls.append([np.round(wall, 3).tolist()])
    pave = Polygon(floor).buffer(0.7, join_style="mitre")
    return {"walkingFloor": {"pavement": [[np.round(pave.exterior.coords[:-1], 3).tolist()]], "walls": walls}}


if __name__ == "__main__":
    print(json.dumps(build(SITE, textures(), square_crs()), separators=(",", ":")))
