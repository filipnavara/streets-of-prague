"""Dejvice's National Technical Library. Run this file to build just the library and print its placement."""

import json
import math
import sys
from itertools import pairwise
from pathlib import Path

import numpy as np
import shapely
from PIL import Image, ImageDraw, ImageFont
from pyproj import Transformer
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter
from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient

ROOT = Path(__file__).resolve().parents[2]
for lib in ["assets/old-town-square", "assets/prague-castle", "assets/national-theatre"]:
    sys.path.insert(0, str(ROOT / lib))
from craft import Atlas, Building, at, square_crs
from ipr_buildings import buildings, krovak_to_local
from landmark_colours import pack_glb, parse_glb
from masonry import Plane
from materials import SCALE

NAME = "national-technical-library"
TITLE = "Národní technická knihovna"
CENTRE = np.array([-5362.71, 4928.05])
BASE = 215.97
ANGLE = math.radians(49.1735)  # along the short axis of the surveyed atrium lantern
AXES = np.array([[math.cos(ANGLE), -math.sin(ANGLE)], [math.sin(ANGLE), math.cos(ANGLE)]])
# NTK 1 (Technická), 2 (Thákurova), 3 (Flemingovo náměstí), 4 (Studentská),
# projected from the four named OSM entrance nodes into the building frame.
ENTRANCES = [(-37.12, -2.43), (-0.16, 37.14), (36.96, -13.51), (-12.60, -36.98)]
SOFFIT = 3.34
EAVES = 239.20 - BASE


def atlas():
    images = {}
    colors = {"jamb": (55, 62, 63), "door-frame": (125, 137, 137), "soffit": (151, 155, 151),
              "channel-edge": (109, 133, 138), "sill": (123, 136, 136), "letter": (239, 238, 220),
              "ruler": (218, 227, 216), "zinc": (159, 163, 159), "vent": (109, 120, 122),
              "coping": (181, 188, 184), "gravel": (159, 157, 145),
              "concrete": (192, 191, 181), "counter": (156, 165, 147),
              "yellow-green": (170, 192, 69), "light": (238, 231, 207)}
    rng = np.random.default_rng(20090909)
    y, x = np.mgrid[:96, :64]
    u, v = x / 63, y / 95
    for i in range(6):
        # A single pane of the *inner* ribbon window, sometimes partly shaded by a blind.
        tint = np.array([98, 120, 130]) + 13 * math.sin(i * 1.7)
        soft = 13 * (1 - v) + 10 * np.cos(u * 1.8 + v * 3.6 + i)
        glass = tint + soft[:, :, None]
        if i in (0, 3, 5):
            blind = np.array([144, 151, 149]) + (4 * np.cos(y * 2.2))[:, :, None]
            glass = np.where((v < (0.25 + 0.12 * i))[:, :, None], blind, glass)
        images[f"pane{i}"] = Image.fromarray(glass.astype("uint8"))
    backing = np.array([127, 141, 147]) + (8 * np.cos(v * math.pi) + 3 * np.cos(y * 1.4))[:, :, None]
    images["spandrel"] = Image.fromarray(backing.astype("uint8"))
    for i in range(4):
        # Street glazing has a warm interior at the head and a lower, cooler reflection.
        sky = 8 * np.cos(u * 2.4 + i * 0.8) + 11 * np.sin(v * 3 + i)
        tint = np.array([67, 87, 94]) + sky[:, :, None]
        tint[:17] += (19, 13, 4)
        images[f"lobby{i}"] = Image.fromarray(tint.astype("uint8"))
    sky = 13 * np.sin(u * 1.3 + v * 3.2) + 35 * np.tanh((0.58 - v) * 4)
    images["clear-glass"] = Image.fromarray((np.array([134, 158, 163]) + sky[:, :, None]).astype("uint8"))
    y, x = np.mgrid[:96, :128]
    # Four neighbouring U-glass sections. The two upright flanges catch different light.
    relief = 14 * np.exp(-((x % 32 - 4) / 2.5)**2) - 25 * np.exp(-((x % 32 - 1) / 1.7)**2)
    relief += 5 * np.cos(x * math.tau / 32) + 11 * (1 - y / 95)
    pane = np.array([154, 177, 182]) + relief[:, :, None]
    pane[7:9, 14:17] -= 29
    pane[87:89, 14:17] -= 29
    images["channel"] = Image.fromarray(pane.astype("uint8"))
    y, x = np.mgrid[:192, :192]
    raw = rng.normal(0, 1, x.shape)
    patch = gaussian_filter(raw, 7, mode="wrap") * 160 + gaussian_filter(raw, 2, mode="wrap") * 38
    sedum = np.array([132, 128, 92]) + patch[:, :, None] * [0.85, 0.49, 0.52] + raw[:, :, None] * 6
    images["sedum"] = Image.fromarray(sedum.clip(0, 255).astype("uint8"))
    SCALE["sedum"] = (11.8, 11.8)
    y, x = np.mgrid[:96, :96]
    joints = 5 * np.cos(x * math.tau / 32) - 19 * (x % 32 < 2) + rng.normal(0, 2, x.shape)
    images["duct-cap"] = Image.fromarray((np.array([161, 168, 167]) + joints[:, :, None]).astype("uint8"))
    slots = np.where(y % 12 < 3, -34, np.where(y % 12 < 5, 13, 0)) - 13 * (x % 94 < 2)
    images["louvres"] = Image.fromarray((np.array([130, 142, 144]) + slots[:, :, None]).astype("uint8"))
    SCALE.update({"duct-cap": (3.4, 3.4), "louvres": (1.7, 1.1)})
    return Atlas(512, images, colors)


def survey(crs):
    tr = krovak_to_local(crs)

    def convert(points):
        xy = np.column_stack(tr.transform(*points[:, :2].T))
        return np.column_stack(((xy - CENTRE) @ AXES, points[:, 2] - BASE))

    sheet = ROOT / "pipeline/.cache/ipr/BD3_Prah_7-0.gml"
    for bid, faces in buildings(sheet):
        if bid == "_45209":
            return [(kind, convert(r), [convert(h) for h in holes]) for kind, r, holes in faces]
    raise ValueError(f"{TITLE} (IPR _45209) is missing from {sheet}")


class Envelope:
    """A closed curve through the surveyed eaves. Distance increases anticlockwise."""
    def __init__(self, ring):
        loop = np.array(orient(Polygon(ring), 1).exterior.coords)
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(loop, axis=0), axis=1))]
        self.length = s[-1]
        self.curve = CubicSpline(s, loop, bc_type="periodic")
        self.bays = np.linspace(0, self.length, 133)
        self.ring = self.xy(self.bays[:-1])

    def xy(self, s, inset=0):
        s = np.asarray(s) % self.length
        tangent = self.curve(s, 1)
        normal = np.stack((-tangent[..., 1], tangent[..., 0]), axis=-1)
        return self.curve(s) + inset * normal / np.linalg.norm(normal, axis=-1, keepdims=True)

    def point(self, s, inset, height):
        return at(self.xy(s, inset), height)

    def strip(self, mesh, a, b, low, high, mat):
        mesh.face([self.point(a, *low), self.point(b, *low), self.point(b, *high), self.point(a, *high)], mat)

    def nearest(self, point):
        stations = np.linspace(0, self.length, 2048, endpoint=False)
        return stations[np.argmin(np.linalg.norm(self.xy(stations) - point, axis=1))]


def roof(mesh, envelope, faces):
    ring = envelope.xy(envelope.bays[:-1], 0.48)
    deck = EAVES - 0.32
    Plane(mesh, np.array([at(p, deck) for p in ring])).finish("sedum")
    for a, b in pairwise(envelope.bays):
        envelope.strip(mesh, a, b, (0.0, EAVES), (0.19, EAVES), "coping")
        envelope.strip(mesh, a, b, (0.19, EAVES), (0.19, deck), "zinc")
        envelope.strip(mesh, a, b, (0.19, deck), (0.50, deck), "gravel")

    # Retain IPR's rooftop ductwork and housings, including the lantern's four walls.
    for i, (kind, r, holes) in enumerate(faces[:137]):
        if i == 31:
            continue
        mat = "duct-cap" if kind == 1 else "louvres" if 31 < i <= 35 or 67 < i <= 76 else "vent"
        Plane(mesh, r, holes).finish(mat)

    # The survey closes the atrium with one face. Its glazed lid is a shallow grid.
    r = faces[31][1]
    x0, y0 = r[:, :2].min(axis=0)
    x1, y1 = r[:, :2].max(axis=0)
    height = r[0, 2]
    for xa, xb in pairwise(np.linspace(x0, x1, 10)):
        for ya, yb in pairwise(np.linspace(y0, y1, 17)):
            corners = [np.array([x, y, height]) for x, y in [(xa, ya), (xb, ya), (xb, yb), (xa, yb)]]
            peak = np.mean(corners, axis=0) + (0, 0, 0.10)
            for k, (p, q) in enumerate(zip(corners, corners[1:] + corners[:1])):
                mesh.face([p, q, peak], f"pane{(1, 2, 4, 2)[k]}")
        mesh.box(xa - 0.036, y0, xa + 0.036, y1, height, height + 0.066, "coping")
    for y in np.linspace(y0, y1, 17):
        mesh.box(x0, y - 0.029, x1, y + 0.029, height, height + 0.057, "sill")


def ground_floor(mesh, e, doors):
    floor_ring = []
    glazing = []
    # The door glass occupies the back of each recess. Its side walls and the
    # underside of the overhang join the outer storefront at the two ends.
    breaks = sorted({*e.bays, *(s + offset for s in doors for offset in (-4.65, -1.65, 0, 1.65, 4.65))})
    previous = 0.72
    for a, b in pairwise(breaks):
        distance = min(abs((a + b) / 2 - s) for s in doors)
        inset = 3.45 if distance < 4.65 else 0.72
        if previous != inset:
            floor_ring.append(e.xy(a, previous))
            mesh.wall(e.xy(a, previous), e.xy(a, inset), -0.75, SOFFIT, "jamb")
        floor_ring.append(e.xy(a, inset))
        previous = inset
        # Clear street glazing and concrete structure, with a second glazed
        # partition five metres behind. The display counters and ceiling lamps
        # remain visible through the glass as the viewer passes a mullion.
        glazing.append((a, b, inset))
        back = 8.6
        bay = int((a + b) / 2 / (e.length / 132))
        e.strip(mesh, a, b, (back, 0.04), (back, SOFFIT), f"lobby{(bay // 4) % 4}")
        e.strip(mesh, a, b, (back, SOFFIT), (0, SOFFIT), "soffit")
        e.strip(mesh, a, b, (inset, 0.09), (back, 0.09), "concrete")
        e.strip(mesh, a, b, (inset, -0.75), (inset, 0.20), "door-frame")
        if bay % 12 in (4, 5, 6):
            e.strip(mesh, a, b, (6.6, 0.08), (6.6, 1.01), "counter")
            e.strip(mesh, a, b, (6.6, 1.01), (7.4, 1.01), "concrete")
        if bay % 14 == 2:
            e.strip(mesh, a, b, (back - 0.045, 0.21), (back - 0.045, 2.67), "yellow-green")
        if bay % 4 in (0, 1):
            e.strip(mesh, a, b, (5.16, SOFFIT - 0.07), (5.06, SOFFIT - 0.07), "light")
        e.strip(mesh, a, b, (inset - 0.035, 2.58), (inset - 0.035, 2.64), "door-frame")
        e.strip(mesh, a, min(a + 0.059, b), (inset - 0.045, -0.7), (inset - 0.045, SOFFIT), "jamb")
        if distance < 1.65:
            e.strip(mesh, a, b, (inset - 0.04, 1.40), (inset - 0.04, 1.44), "coping")
            e.strip(mesh, a, min(a + 0.047, b), (inset - 0.05, 0.20), (inset - 0.05, 2.64), "door-frame")
    for s in e.bays[::4][:-1]:
        p = e.xy(s, 4.65)
        mesh.turned(p, [(-0.15, 0.26), (2.96, 0.26), (SOFFIT, 0.57)], "concrete", 10)
    for s in doors:
        for ds in (-0.21, 0.21):
            p = e.xy(s + ds, 3.33)
            mesh.turned(p, [(0.92, 0.033), (1.72, 0.033)], "coping", 6)
    return Polygon(floor_ring), glazing


def upper_floors(mesh, e):
    for i, (a, b) in enumerate(pairwise(e.bays)):
        e.strip(mesh, a, b, (0, SOFFIT), (0, SOFFIT + 0.11), "sill")
        for floor, (base, top) in enumerate(pairwise(np.linspace(SOFFIT, EAVES, 6))):
            sill = base + (1.15 if floor < 2 else 1.0)
            # Structural slab and sill project in front of the inner curtain wall.
            e.strip(mesh, a, b, (0.68, base), (0.68, sill), "spandrel")
            e.strip(mesh, a, b, (0.68, sill), (0.84, sill), "sill")
            variant = (i // 4 + (i // 11) * 2 + floor * 3) % 6
            e.strip(mesh, a, b, (0.84, sill), (0.84, top), f"pane{variant}")
            e.strip(mesh, a, b, (0.84, top), (0.68, top), "soffit")
            e.strip(mesh, a, a + 0.063, (0.73, sill), (0.73, top), "jamb")
            e.strip(mesh, a, b, (0.045, top - 0.052), (0.045, top), "channel-edge")
        # Narrow outer flanges stand off the reading-room glazing. Oblique views
        # can see their returns, while the translucent profiled faces link the ribs.
        for s in (a, (a + b) / 2):
            mesh.face([e.point(s, 0.14, SOFFIT), e.point(s, 0.011, SOFFIT),
                       e.point(s, 0.011, EAVES), e.point(s, 0.14, EAVES)], "channel-edge")
        e.strip(mesh, a, b, (-0.02, 11.02), (-0.02, 11.16), "ruler")


def inscription(mesh, e, text, s, z, height, vertical=False):
    # Thin applied letters follow the curvature, leaving the glass visible between strokes.
    font = ImageFont.truetype(str(ROOT / "trailer/media/DMSans-Medium.ttf"), 96)
    rect = font.getbbox(text, stroke_width=2)
    mask = Image.new("1", (rect[2] - rect[0], rect[3] - rect[1]))
    ImageDraw.Draw(mask).text((-rect[0], -rect[1]), text, font=font, fill=1, stroke_width=2)
    runs = []
    for y, row in enumerate(np.asarray(mask, dtype=int)):
        changes = np.flatnonzero(np.diff(np.pad(row, 1)))
        runs.extend(box(l, mask.height - y - 1, r, mask.height - y) for l, r in changes.reshape(-1, 2))
    outlines = shapely.union_all(runs).buffer(0.55).buffer(-0.55).simplify(0.62)
    for poly in shapely.get_parts(outlines):
        for tri in shapely.get_parts(shapely.constrained_delaunay_triangles(poly)):
            xy = np.asarray(orient(tri, 1).exterior.coords)[:3] * (height / mask.height)
            x, y = xy.T
            along = x - mask.width * height / mask.height / 2
            ss, zz = (s - y, z + along) if vertical else (s + along, z + y)
            mesh.face([e.point(station, -0.096, h) for station, h in zip(ss, zz)], "letter")


def export(mesh, e, floor, glazing):
    # Two draws share one atlas. Glass blends over the lobby and the upper inner wall.
    opaque_count = len(mesh.indices)
    for a, b, inset in glazing:
        e.strip(mesh, a, b, (inset, 0.20), (inset, SOFFIT), "clear-glass")
    for a, b in pairwise(e.bays):
        e.strip(mesh, a, b, (0, SOFFIT + 0.11), (0, EAVES), "channel")
    outer = Polygon(e.ring).buffer(1.45).simplify(0.07)
    def as_ring(poly):
        return np.round(poly.exterior.coords[:-1], 3).tolist()

    extras = {"walkingFloor": {"pavement": [[as_ring(outer)]], "walls": [[as_ring(floor.simplify(0.035))]]}}
    path = ROOT / "public/city-landmarks" / f"{NAME}.glb"
    mesh.save(path, TITLE, "City model © IPR Praha, CC BY 4.0. Entrance locations © OpenStreetMap contributors. "
              "Custom exterior and materials: Streets of Prague.", extent=50, extras=extras)
    doc, blob = parse_glb(path.read_bytes())
    opaque = doc["meshes"][0]["primitives"][0]
    indices = doc["accessors"][opaque["indices"]]
    size = {5123: 2, 5125: 4}[indices["componentType"]]
    doc["accessors"].append({**indices, "byteOffset": opaque_count * size, "count": indices["count"] - opaque_count})
    indices["count"] = opaque_count
    pbr = doc["materials"][0]["pbrMetallicRoughness"]
    doc["materials"].append({"name": "Profiled channel glass", "alphaMode": "BLEND",
                             "pbrMetallicRoughness": {**pbr, "baseColorFactor": [1, 1, 1, 0.35]}})
    doc["meshes"][0]["primitives"].append({**opaque, "indices": len(doc["accessors"]) - 1, "material": 1})
    path.write_bytes(pack_glb(doc, blob))
    return as_ring(outer)


def build(crs):
    faces = survey(crs)
    envelope = Envelope(faces[137][1][:, :2])
    mesh = Building(atlas())
    roof(mesh, envelope, faces)
    doors = [envelope.nearest(p) for p in ENTRANCES]
    floor, glazing = ground_floor(mesh, envelope, doors)
    upper_floors(mesh, envelope)
    for n, s in enumerate(doors, start=1):
        inscription(mesh, envelope, f"NTK {n}" + ("   " + TITLE if n == 1 else ""), s, SOFFIT + 0.21, 0.93)
    corner = envelope.nearest((-30, -32))
    inscription(mesh, envelope, "263 m", corner, 11.58, 1.12)
    for corner in [(-31, 31), (31, 31)]:
        s = envelope.nearest(corner)
        envelope.strip(mesh, s, s + 0.12, (-0.027, SOFFIT), (-0.027, EAVES), "ruler")
        inscription(mesh, envelope, "21 m", s - 0.25, 16.3, 0.63, vertical=True)
    mask = export(mesh, envelope, floor, glazing)
    geo = Transformer.from_crs(crs, 4326, always_xy=True)
    return dict(name=NAME, origin=np.round(geo.transform(*CENTRE), 9).tolist(),
                axis=np.round(geo.transform(*(CENTRE + 100 * AXES[:, 0])), 9).tolist(),
                elevation=BASE, polygons=[[mask]])


if __name__ == "__main__":
    print(json.dumps(build(square_crs()), separators=(",", ":")))
