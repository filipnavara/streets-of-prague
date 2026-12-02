"""Public terminal halls at Ruzyně. Rebuild only this site with python assets/city-landmarks/airport.py."""

import json
import math
import sys
from functools import partial
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from pyproj import Transformer
from shapely import union_all
from shapely.geometry import Polygon, box

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for lib in ["pipeline", "assets/old-town-square", "assets/prague-castle", "assets/national-theatre"]:
    sys.path.insert(0, str(ROOT / lib))

from craft import Atlas, Building, rod
from ipr_buildings import buildings, krovak_to_local
from landmark_colours import pack_glb, parse_glb
from masonry import Plane, polygons
from materials import SCALE

SHEET = "BD3_Klad_1-9"
CREDIT = "CityGML © IPR Praha, CC BY 4.0. Entrances and shelter outline © OpenStreetMap contributors. Custom exterior: Streets of Prague."
# Longitude, latitude, and elevation datum. Independent tile owners keep both
# façades visible from their respective drop-offs at normal overhead zoom.
TERMINALS = [
    ("prg-terminal-1", "Praha Ruzyně — Terminál 1", (14.26839, 50.10800), (25346, 27029)),
    ("prg-terminal-2", "Praha Ruzyně — Terminál 2", (14.26657, 50.10576), (27387, 28902)),
]
DATUM = 360.0
# Each façade starts at the left of the public elevation. Endpoints are vertices
# on that survey wall. Positive depth goes into the building.
FRONTS = {
    25346: (114, 0, 1),
    27029: (6, 1, 2),
    27387: (54, 0, 2),
    28902: (8, 0, 2),
}
# T1's departure hall shares a CityGML ID with two piers. Only these two
# contiguous roof/wall groups belong to the check-in hall and its marquee.
DEPARTURES = {*range(102, 116), *range(122, 128)}
PANELS = {
    "t1-name": ("TERMINÁL 1", (53, 65, 69)),
    "t1-depart": ("TERMINÁL 1   ODLETY  /  DEPARTURES", (40, 54, 65)),
    "t1-arrive": ("TERMINÁL 1   PŘÍLETY  /  ARRIVALS", (40, 54, 65)),
    "t2-depart": ("TERMINÁL 2   ODLETY  /  DEPARTURES", (48, 62, 70)),
    "t2-arrive": ("TERMINÁL 2   PŘÍLETY  /  ARRIVALS", (48, 62, 70)),
}


def atlas():
    patches = {}
    font_path = ROOT / "trailer/media/DMSans-Medium.ttf"
    for key, (title, background) in PANELS.items():
        font = ImageFont.truetype(str(font_path), 20)
        l, t, r, b = font.getbbox(title)
        im = Image.new("RGB", (r - l + 12, b - t + 10), background)
        ImageDraw.Draw(im).text((6 - l, 5 - t), title, font=font, fill=(243, 246, 245))
        patches[key] = im
    # A single glass unit, with separate physical glazing bars in the mesh.
    yy, xx = np.mgrid[0:80, 0:80] / 79
    for i in range(5):
        tone = 23 * (1 - yy) - 7 * np.exp(-(((yy - 0.64 + 0.06 * xx) / 0.16) ** 2))
        tone += 3 * np.sin(2.4 * xx + 0.7 * i) + 2.8 * (i - 2)
        patches[f"pane{i}"] = Image.fromarray(np.uint8([66, 94, 103] + tone[:, :, None]))
    for key, base, size in [
        ("ribbed-sheet", (181, 190, 193), (12, 12)),
        ("flat-sheet", (157, 165, 166), (16, 16)),
        ("silver-cassette", (184, 192, 194), (8, 4)),
    ]:
        im = Image.new("RGB", (192, 144), base)
        d = ImageDraw.Draw(im)
        for x in range(0, 192, 12 if key == "ribbed-sheet" else 48):
            d.line((x, 0, x, 143), fill=tuple(c - 23 for c in base))
            d.line((x + 1, 0, x + 1, 143), fill=tuple(c + 10 for c in base))
        for y in range(0, 144, 48 if key == "silver-cassette" else 144):
            d.line((0, y, 191, y), fill=tuple(c - 18 for c in base))
        patches[key] = im
        SCALE[key] = size
    return Atlas(
        1024,
        patches,
        {
            "bright": (209, 214, 214),
            "steel": (148, 157, 157),
            "soffit": (151, 160, 164),
            "reveal": (55, 66, 69),
            "base": (118, 129, 133),
            "rail": (73, 85, 90),
            "threshold": (160, 165, 164),
            "door-stripe": (196, 205, 200),
            "lobby": (157, 165, 165),
            "letter": (237, 241, 238),
        },
    )


class Front:
    """Metres along and in from the survey edge, height above the model datum."""

    def __init__(self, mesh, faces, ident, glazing):
        idx, left, right = FRONTS[ident]
        wall = faces[idx][1]
        self.o = wall[left, :2]
        delta = wall[right, :2] - self.o
        self.length = np.linalg.norm(delta)
        self.u = delta / self.length
        self.v = np.array([-self.u[1], self.u[0]])
        self.mesh = mesh
        self.glazing = glazing

    def point(self, x, d, z):
        return np.array([*(self.o + self.u * x + self.v * d), z])

    def face(self, coords, mat, uv=None):
        self.mesh.face([self.point(*p) for p in coords], mat, uv)

    def panel(self, left, right, d, low, high, mat):
        self.face([(left, d, low), (right, d, low), (right, d, high), (left, d, high)], mat)

    def bar(self, left, right, d, back, low, high, mat):
        self.panel(left, right, d, low, high, mat)
        self.face([(left, d, high), (right, d, high), (right, back, high), (left, back, high)], mat)
        self.face([(left, back, low), (right, back, low), (right, d, low), (left, d, low)], mat)
        for x, near, far in [(left, d, back), (right, back, d)]:
            self.face([(x, near, low), (x, near, high), (x, far, high), (x, far, low)], mat)

    def tube(self, a, b, radius, mat="steel"):
        rod(self.mesh, self.point(*a), self.point(*b), radius, mat, sides=6)


def curtain(f, depth, low, high, bays, entrances=()):
    """Mullions stand proud of the individual panes. Each vestibule has a real recess."""
    width = f.length / bays
    # A shallow model of the public vestibule gives the transparent curtain
    # depth from an oblique angle. All its fittings stay behind the door line.
    inner = depth + 5.2
    f.panel(0, f.length, inner + 1.4, low, high, "lobby")
    # From the lower curb a passenger looks up through the top lights.
    # Close the vestibule overhead and at its ends, beneath the outer roof.
    f.face(
        [(0, depth, high), (0, inner + 1.4, high), (f.length, inner + 1.4, high), (f.length, depth, high)],
        "soffit",
    )
    for x, near, far in [(0, depth, inner + 1.4), (f.length, inner + 1.4, depth)]:
        f.face([(x, near, low), (x, far, low), (x, far, high), (x, near, high)], "lobby")
    for z in sorted({p[1] for p in entrances}):
        f.bar(0, f.length, depth + 0.72, inner + 1.4, z - 0.24, z, "threshold")
        for i in range(0, bays, 2):
            x = i * width + 0.5
            f.panel(x, x + width * 1.37, inner + 1.36, z + 0.15, z + 2.55, "pane0")
            f.bar(x, x + 0.10, inner, inner + 1.4, z, z + 2.76, "bright")
            f.bar(x, x + width * 1.35, inner + 0.25, inner + 1.37, z + 2.68, z + 2.81, "rail")
    for i in range(1, bays, 2):
        x = i * width
        f.tube((x, depth + 2.1, low), (x, depth + 2.1, high), 0.19, "bright")
        f.tube((x, depth + 2.1, high - 1.6), (x + width, inner, high - 0.12), 0.10)
        f.bar(x - 0.9, x + 0.9, depth + 1.7, inner, high - 0.28, high - 0.16, "letter")
    floors = sorted(set([low, high, *[p[1] for p in entrances], *[p[1] + 3.4 for p in entrances]]))
    rows = [low]
    for z, h in zip(floors, floors[1:]):
        rows.extend(np.linspace(z, h, max(1, round((h - z) / 2.55)) + 1)[1:])
    for bay in range(bays):
        l, r = bay * width, (bay + 1) * width
        for row, (z, h) in enumerate(zip(rows, rows[1:])):
            entry = next((p for p in entrances if bay == p[0] and p[1] <= z < p[1] + 3.39), None)
            if entry:
                continue
            f.glazing.append(partial(f.panel, l, r, depth, z, h, f"pane{(bay * 7 + row // 2) % 5}"))
            # A narrow glazing bead divides the broad structural bays.
            f.panel((l + r) / 2 - 0.025, (l + r) / 2 + 0.025, depth - 0.045, z, h, "steel")
        if bay < bays - 1:
            f.bar(r - 0.065, r + 0.065, depth - 0.18, depth, low, high, "steel")
    for h in rows[1:-1]:
        gaps = [p[0] for p in entrances if p[1] < h < p[1] + 3.39]
        segments = [0, *[v for i in sorted(gaps) for v in (i * width, (i + 1) * width)], f.length]
        for l, r in zip(segments[::2], segments[1::2]):
            f.bar(l, r, depth - 0.12, depth, h - 0.045, h + 0.045, "steel")
    for bay, sill, sign in entrances:
        l, r = bay * width, (bay + 1) * width
        split = (l + r) / 2
        f.bar(l, r, depth - 0.35, depth + 0.65, sill + 2.72, sill + 3.4, "bright")
        f.panel(l + 0.07, r - 0.07, depth - 0.36, sill + 2.78, sill + 3.34, sign)
        for edge in [l, r - 0.14]:
            f.bar(edge, edge + 0.14, depth - 0.18, depth + 0.65, sill, sill + 2.72, "steel")
        f.face(
            [(l, depth, sill), (r, depth, sill), (r, depth + 0.66, sill), (l, depth + 0.66, sill)],
            "threshold",
        )
        for a, b in [(l, split), (split, r)]:
            f.glazing.append(partial(f.panel, a, b, depth + 0.65, sill, sill + 2.72, "pane0"))
            f.panel(a, b, depth + 0.63, sill + 1.25, sill + 1.31, "door-stripe")
        f.bar(split - 0.045, split + 0.045, depth + 0.55, depth + 0.65, sill, sill + 2.72, "rail")


def t1_departures(f):
    # Nine paired roof frames span eight scallops. The bottom chord and
    # diagonal tubes are visible through each open edge of the marquee.
    n = 8
    # Standing ribs across the arched departure hall meet each paired canopy
    # frame. These stations follow the survey's southern lip to its rear eave.
    roof_section = [
        (0, 10.02),
        (2.7, 12.82),
        (5.6, 14.82),
        (10.1, 16.82),
        (16.3, 17.82),
        (22.5, 17.62),
        (27, 17.22),
        (32.6, 16.42),
    ]
    for x in np.linspace(0.22, f.length - 0.22, n + 1):
        for (d0, z0), (d1, z1) in zip(roof_section, roof_section[1:]):
            f.face(
                [
                    (x - 0.14, d0, z0 + 0.05),
                    (x + 0.14, d0, z0 + 0.05),
                    (x + 0.14, d1, z1 + 0.05),
                    (x - 0.14, d1, z1 + 0.05),
                ],
                "steel",
            )
    for j in range(n):
        for k in range(6):

            def section(t):
                x = f.length * (j + t) / n
                arch = math.sin(math.pi * t)
                return (x, -17.1 + 1.0 * arch, 9.84 + 0.94 * arch)

            a, b = section(k / 6), section((k + 1) / 6)
            f.face([a, b, (b[0], 0, 9.98), (a[0], 0, 9.98)], "bright")
            f.face(
                [(a[0], 0, 9.72), (b[0], 0, 9.72), (b[0], b[1], b[2] - 0.16), (a[0], a[1], a[2] - 0.16)],
                "soffit",
            )
            f.face([(a[0], a[1], a[2] - 0.16), (b[0], b[1], b[2] - 0.16), b, a], "steel")
    for x in np.linspace(0.25, f.length - 0.25, n + 1):
        for dx in [-0.22, 0.22]:
            f.tube((x + dx, -17.0, 9.69), (x + dx, 0, 9.69), 0.095, "bright")
        f.tube((x, -16.9, 9.66), (x, -6.4, 8.45), 0.13)
        f.tube((x, -6.4, 8.45), (x, -0.2, 9.72), 0.13)
        for d in [-14, -11.1, -8.3, -5.3, -2.7]:
            f.tube((x, d - 1.35, 9.72), (x, d, 8.62 + 0.07 * abs(d + 7)), 0.055)
        f.tube((x, -9.0, 1.1), (x, -9.0, 8.75), 0.21, "bright")
    curtain(f, -7.65, -2.5, 9.72, 26, [(6, 2.05, "t1-depart"), (20, 2.05, "t1-depart")])
    f.panel(45.75, 53.25, -7.92, 6.43, 7.72, "t1-name")
    for x, sign in [(0, -1), (f.length, 1)]:
        pts = [(x, -7.65, -2.5), (x, 0, -2.5), (x, 0, 9.72), (x, -7.65, 9.72)]
        f.face(pts if sign == 1 else pts[::-1], "pane3")


def t1_arrivals(f):
    d = 11.45
    curtain(f, d, -1.95, 12.2, 32, [(7, 2.0, "t1-arrive"), (20, 2.0, "t1-arrive"), (29, 2.0, "t1-arrive")])
    f.bar(0, f.length, -0.04, d + 0.1, 11.5, 13.62, "bright")
    for x in np.linspace(1.0, f.length - 1, 19):
        f.bar(x - 0.13, x + 0.13, 1.6, 2.05, 1.7, 11.5, "bright")
        f.bar(x - 0.12, x + 0.12, 0.05, d, 11.34, 11.54, "steel")
    f.panel(47.75, 56.25, -0.08, 11.67, 13.13, "t1-name")


def arrivals_shelter(f):
    # OSM way 893795901 on the waiting island. Including its own outline stops
    # the ordinary building renderer from enclosing the long, open shelter.
    left, right = -1.5, 141.9
    front, back = -18.5, -14.75
    profile = [
        (front + (back - front) * s, 5.32 + 0.63 * math.sin(math.pi * s)) for s in np.linspace(0, 1, 7)
    ]
    for (d0, h0), (d1, h1) in zip(profile, profile[1:]):
        pane = [(left, d0, h0), (right, d0, h0), (right, d1, h1), (left, d1, h1)]
        f.glazing.append(partial(f.face, pane, "bright"))
        f.glazing.append(partial(f.face, pane[::-1], "bright"))
    for x in np.linspace(left + 0.08, right - 0.08, 37):
        for (d0, h0), (d1, h1) in zip(profile, profile[1:]):
            f.tube((x, d0, h0), (x, d1, h1), 0.047, "bright")
    for x in np.linspace(left + 0.35, right - 0.35, 19):
        for d in (front + 0.17, back - 0.17):
            f.tube((x, d, 1.35), (x, d, 5.46), 0.087, "steel")
    for d in (front, back):
        f.bar(left, right, d - 0.05, d + 0.05, 5.19, 5.33, "bright")
    footprints = [box(left, front, right, back)]
    for a, b in [(17.5, 21.2), (95.5, 99.3)]:
        f.bar(a, b, -22.1, front, 5.12, 5.28, "bright")
        for x in (a + 0.12, b - 0.12):
            f.tube((x, -21.95, 1.4), (x, -21.95, 5.12), 0.075)
        footprints.append(box(a, -22.1, b, front))
    return Polygon([f.point(x, d, 0)[:2] for x, d in union_all(footprints).exterior.coords])


def airport_letters(f):
    # Raised individual letters: glass and mullions remain visible between them.
    title = "VÁCLAV HAVEL AIRPORT PRAGUE"
    font = ImageFont.truetype(str(ROOT / "trailer/media/DMSans-Medium.ttf"), 58)
    l, t, r, b = font.getbbox(title)
    bitmap = Image.new("1", (r - l, b - t))
    ImageDraw.Draw(bitmap).text((-l, -t), title, font=font, fill=1)
    runs = []
    for y, row in enumerate(np.asarray(bitmap, dtype=int)):
        for a, b in np.flatnonzero(np.diff(np.pad(row, 1))).reshape(-1, 2):
            runs.append(box(a, -y - 1, b, -y))
    letters = union_all(runs).buffer(0.6).buffer(-0.6).simplify(0.85)
    w, h = bitmap.size
    m = 1.38 / h
    for poly in polygons(letters):

        def place(ring):
            return np.array(
                [f.point((f.length - w * m) / 2 + u * m, 12.86, 15.1 + v * m) for u, v in ring.coords[:-1]]
            )

        ring = place(poly.exterior)
        # Viewed from the curb the outside ring must run counterclockwise.
        wall = Plane(
            f.mesh, ring[::-1] if not poly.exterior.is_ccw else ring, [place(hole) for hole in poly.interiors]
        )
        wall.fill(wall.shape, "letter")


def t2_departures(f):
    d = 13.2
    curtain(
        f,
        d,
        -0.22,
        18.5,
        40,
        [(i, z, sign) for i in (5, 15, 20, 32) for z, sign in ((2.65, "t2-arrive"), (8.75, "t2-depart"))],
    )
    for a, b in zip(np.linspace(0, f.length, 23), np.linspace(0, f.length, 23)[1:]):
        f.panel(a, b, d - 0.1, 18.5, 23.98, "silver-cassette")
    # Two-level public face beneath the curved roof. The upper landing
    # terminates inside the eave, before the existing road and bridge geometry.
    f.bar(0.15, f.length - 0.15, 0.95, d + 0.2, 8.28, 8.75, "threshold")
    for x in np.linspace(1.8, f.length - 1.8, 18):
        f.tube((x, 2.3, -0.1), (x, 2.3, 8.28), 0.26, "bright")
    airport_letters(f)
    # Inverted triangular cantilevers, twin top chords and crossed webbing.
    for x in np.linspace(0.7, f.length - 0.7, 16):
        for side in (-1, 1):
            top = (x + side * 0.56, d, 23.4)
            tip = (x + side * 0.18, 0.18, 19.35)
            f.tube(top, tip, 0.13)
            for s in (2.0, 5.0, 8.0, 11.0):
                f.tube(
                    (x + side * 0.52, s, 19.33 + 0.32 * s),
                    (x, s + 1.7, 19.15 + 0.095 * (s + 1.7)),
                    0.078,
                    "rail",
                )
        f.tube((x, 0.18, 19.35), (x, d, 20.48), 0.15)
    for d0 in (0.0, 3.4, 6.8, 10.1):
        h = 19.55 + d0 * 0.35
        f.tube((0, d0, h), (f.length, d0, h), 0.095, "bright")


def link(f):
    curtain(f, 0.18, -2.45, 12.5, 25, [(8, 2.0, "t1-arrive"), (19, 2.0, "t2-arrive")])
    for bay in (8, 19):
        x = f.length * (bay + 0.5) / 25
        f.bar(x - 4.1, x + 4.1, -3.1, 0.17, 5.85, 5.98, "pane4")
        for dx in (-3.5, 3.5):
            f.tube((x + dx, -2.9, 5.85), (x + dx, 0.1, 7.55), 0.052)


def trim_front(ring, frame, depth):
    """Clip the surveyed end walls behind the glazing, leaving the eaves open."""
    result = []
    for a, b in zip(ring, np.roll(ring, -1, axis=0)):
        da = (a[:2] - frame.o) @ frame.v - depth
        db = (b[:2] - frame.o) @ frame.v - depth
        if da >= 0:
            result.append(a)
        if da * db < 0:
            result.append(a + (b - a) * (da / (da - db)))
    return np.array(result)


def survey_surface(mesh, kind, ring, holes, ident, i):
    if (
        len(ring) < 3
        or np.linalg.norm(np.cross(ring - ring[0], np.roll(ring - ring[0], -1, axis=0)).sum(0)) < 0.001
    ):
        return
    face = Plane(mesh, ring, holes)
    if face.shape.is_empty:
        return
    if kind == 1:
        roof = "ribbed-sheet" if ident == 25346 or ident == 28902 and i < 7 else "flat-sheet"
        face.textured(face.shape, roof)
        return
    # Secondary elevations: continuous aluminium spandrels, recessed window
    # ribbons between them, solid panelled housings above the halls.
    l, z, r, h = face.shape.bounds
    if h - z < 4.8 or r - l < 3.2:
        face.finish("silver-cassette")
        return
    remaining = face.shape
    for sill in (2.65, 8.65, 14.65, 20.65):
        band = face.shape.intersection(box(l - 0.1, sill, r + 0.1, sill + 3.55))
        if band.is_empty:
            continue
        remaining = remaining.difference(band)
        for x in np.arange(l, r, 3.0):
            end = min(x + 3.0, r)
            piece = band.intersection(box(x, sill, end, sill + 3.55))
            face.fill(piece, "pane2", -0.09, (x, sill, 3, 3.55))
            face.fill(piece.intersection(box(x, sill, x + 0.09, sill + 3.55)), "steel")
        for y in (sill, sill + 3.55):
            shape = band.intersection(box(l - 0.1, y - 0.07, r + 0.1, y + 0.07))
            face.fill(shape, "steel")
    face.textured(remaining, "silver-cassette")


def export(mesh, glazing, name, title):
    opaque_count = len(mesh.indices)
    for draw_pane in glazing:
        draw_pane()
    out = ROOT / "public/city-landmarks" / f"{name}.glb"
    mesh.save(out, title, CREDIT, extent=280)
    # The game's custom loader preserves GLB alpha. Use two draws sharing the
    # same geometry buffers and atlas, as at Podolí's swimming hall.
    doc, blob = parse_glb(out.read_bytes())
    opaque = doc["meshes"][0]["primitives"][0]
    indices = doc["accessors"][opaque["indices"]]
    stride = {5123: 2, 5125: 4}[indices["componentType"]]
    doc["accessors"].append(
        {**indices, "byteOffset": opaque_count * stride, "count": indices["count"] - opaque_count}
    )
    indices["count"] = opaque_count
    doc["materials"].append(
        {
            "name": "Vestibule glass",
            "alphaMode": "BLEND",
            "pbrMetallicRoughness": {
                **doc["materials"][0]["pbrMetallicRoughness"],
                "baseColorFactor": [1, 1, 1, 0.48],
            },
        }
    )
    doc["meshes"][0]["primitives"].append({**opaque, "indices": len(doc["accessors"]) - 1, "material": 1})
    out.write_bytes(pack_glb(doc, blob))


def build(crs):
    source = ROOT / f"pipeline/.cache/ipr/{SHEET}.gml"
    expected = {ident for *_, ids in TERMINALS for ident in ids}
    survey = {}
    for bid, faces in buildings(source):
        ident = int(bid.lstrip("_"))
        if ident in expected:
            survey[ident] = faces
        if len(survey) == len(expected):
            break
    if survey.keys() != expected:
        raise ValueError(f"{source} missing terminal solids {expected - survey.keys()}")
    xy = krovak_to_local(crs)
    project = Transformer.from_crs(4326, crs, always_xy=True)
    geo = Transformer.from_crs(crs, 4326, always_xy=True)
    placements = []
    textures = atlas()
    for name, title, origin, ids in TERMINALS:
        centre = np.array(project.transform(*origin))
        mesh = Building(textures)
        outline = []
        glazing = []

        def local(ring):
            return np.column_stack(
                (np.column_stack(xy.transform(*ring[:, :2].T)) - centre, ring[:, 2] - DATUM)
            )

        for ident in ids:
            faces = [(k, local(r), [local(h) for h in holes]) for k, r, holes in survey[ident]]
            f = Front(mesh, faces, ident, glazing)
            for i, (kind, ring, holes) in enumerate(faces):
                if kind == 2 or ident == 25346 and i not in DEPARTURES:
                    continue
                if kind == 1:
                    outline.append(Polygon(ring[:, :2], [h[:, :2] for h in holes]).buffer(0))
                # Replace the GML's solid envelope across each open forecourt.
                if i == FRONTS[ident][0] or ident == 25346 and 122 <= i <= 126:
                    continue
                if ident == 28902 and i in (7, 9):
                    ring = trim_front(ring, f, 13.2)
                if ident == 27029 and i in (7, 9):
                    ring = trim_front(ring, f, 11.45)
                survey_surface(mesh, kind, ring, holes, ident, i)
                # The public side of T2's overhanging roof is visible from below.
                if ident == 28902 and i in (2, 3):
                    underside = Plane(mesh, ring[::-1] - (0, 0, 0.14))
                    underside.textured(underside.shape, "flat-sheet")
            {25346: t1_departures, 27029: t1_arrivals, 27387: link, 28902: t2_departures}[ident](f)
            if ident == 27029:
                outline.append(arrivals_shelter(f))

        outline = union_all(outline).buffer(0.26, join_style="mitre").simplify(0.09)
        export(mesh, glazing, name, title)
        placements.append(
            dict(
                name=name,
                origin=list(origin),
                axis=np.round(geo.transform(*(centre + [100, 0])), 9).tolist(),
                elevation=DATUM,
                polygons=[
                    [
                        np.round(r.coords[:-1], 2).tolist()
                        for r in (p.exterior, *p.interiors)
                        if Polygon(r).area > 0.5
                    ]
                    for p in polygons(outline)
                ],
            )
        )
    return placements


if __name__ == "__main__":
    from craft import square_crs

    additions = build(square_crs())
    path = HERE / "placement.json"
    previous = json.loads(path.read_text())
    updated = {p["name"]: p for p in additions}
    entries = [updated.pop(p["name"], p) for p in previous] + list(updated.values())
    if entries != previous:
        path.write_text(json.dumps(entries, separators=(",", ":")) + "\n", encoding="utf-8")
