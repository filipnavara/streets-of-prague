"""Libeň's O2 arena. Run this file to rebuild only its GLB and print its placement."""

import json
import math
import sys
from itertools import pairwise
from pathlib import Path

import numpy as np
import shapely
from PIL import Image, ImageDraw, ImageFont
from pyproj import Transformer
from shapely.geometry import Point, Polygon, box
from shapely.geometry.polygon import orient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "assets/old-town-square"))
from craft import Atlas, Building, rod, square_crs
from landmark_colours import pack_glb, parse_glb

# The IPR sheet BD3_Prah_4-0 has both venues in solid _57377. Sections at
# 216.45 and 225.82 m give the gallery and dome radii; 234.74 m is the summit.
CENTRE = np.array([2004.15, 5018.55])
BASE = 201.0
GALLERY, DRUM = 85.42, 67.99
# Local -X points to the OSM "Sever" entrance at 14.4937503, 50.1054193.
ANGLE = math.radians(-97.6)
DOOR_X = -73.0
STEPS = dict(start=-81.2, end=DOOR_X, halfWidth=26.5, base=0.56, tread=0.44, rise=0.135, count=7)
N = 144  # four curtain-wall bays per main radial truss
ANGLES = np.linspace(0, math.tau, N + 1)
PALETTE = {
    "aluminium": (186, 191, 191), "chalk": (226, 228, 223), "cable": (137, 147, 151),
    "shadow": (54, 65, 69), "gasket": (43, 53, 56), "soffit": (155, 162, 162),
    "lobby": (181, 178, 162), "slab": (165, 168, 164), "door-glass": (70, 99, 104),
    "letter": (246, 245, 231), "letter-edge": (135, 148, 157), "stone": (158, 156, 149),
    "granite": (186, 184, 176), "deck": (218, 219, 211), "rib": (167, 168, 165),
}


def atlas():
    # One ribbed metal sheet and four adjacent samples of a single glazing unit.
    # Architectural members, floor edges and doors have their own geometry.
    y, x = np.mgrid[:96, :128]
    corrugations = 11 * np.cos(2 * np.pi * x / 16) - 13 * (x % 16 < 2)
    grain = np.random.default_rng(42).normal(0, 1.8, x.shape)
    metal = np.array([175, 175, 170]) + (corrugations + grain)[:, :, None]
    images = {"roof-sheet": Image.fromarray(metal.clip(0, 255).astype("uint8"))}
    y, x = np.mgrid[:96, :256]
    variation = 6 * np.sin(x / 45) + 7 * np.cos((x + 2 * y) / 58)
    pane = np.array([120, 157, 167]) + (18 * (1 - y / 95) + variation)[:, :, None]
    images["glass"] = Image.fromarray(pane.clip(0, 255).astype("uint8"))
    tag = Image.new("RGB", (192, 36), (39, 67, 87))
    ImageDraw.Draw(tag).text((96, 17), "VSTUP SEVER", fill=(243, 244, 238),
                             font=ImageFont.load_default(size=20), anchor="mm")
    images["north"] = tag
    return Atlas(512, images, PALETTE)


def point(angle, radius, height):
    return np.array([radius * math.cos(angle), radius * math.sin(angle), height])


def strip(mesh, a, b, low, high, material, uv=None):
    """One outward-facing bay, or a shelf if the inner ring is at the same height."""
    mesh.face([point(a, *low), point(b, *low), point(b, *high), point(a, *high)], material, uv)


def course(mesh, low, high, material):
    for a, b in pairwise(ANGLES):
        strip(mesh, a, b, low, high, material)


def roof_height(r):
    # Spherical cap on the circular inner drum, 9.3 m rise across the 135 m span.
    radius = (DRUM**2 + 9.3**2) / (2 * 9.3)
    return 33.74 - radius + math.sqrt(radius**2 - r**2)


def roof(mesh):
    # Work in concentric courses. Panel flutes converge towards the central cap.
    for outer, inner in pairwise([DRUM, 62, 54, 45, 35, 25, 16, 7.1]):
        course(mesh, (outer, roof_height(outer)), (inner, roof_height(inner)), "roof-sheet")
    mesh.face([point(a, 7.1, roof_height(7.1) + 0.06) for a in ANGLES[:-1]], "aluminium")
    for r in [7.1, 38.5, 58.2, 66.7]:
        z = roof_height(r) + 0.12
        course(mesh, (r + 0.10, z), (r - 0.10, z + 0.02), "rib")
    course(mesh, (DRUM, 23.88), (DRUM, roof_height(DRUM)), "chalk")
    # Panelled drum and the strip of clerestory glazing just below the cornice.
    for i, (a, b) in enumerate(pairwise(ANGLES)):
        strip(mesh, a, b, (DRUM - 0.2, 14.50), (DRUM - 0.2, 23.92), "aluminium")
        if i % 36 in range(3, 12):
            strip(mesh, a, b, (DRUM - 0.12, 21.75), (DRUM - 0.12, 23.20), "door-glass")
        strip(mesh, a, a + 0.0015, (DRUM, 15.0), (DRUM, 23.9), "rib")
    course(mesh, (GALLERY, 15.45), (DRUM - 0.3, 15.02), "deck")
    course(mesh, (GALLERY, 14.25), (GALLERY, 15.45), "aluminium")
    course(mesh, (GALLERY + 0.08, 15.27), (GALLERY + 0.08, 15.54), "chalk")
    # Pairs of ties above the annular gallery. The main trusses are inside the dome.
    for i in range(72):
        a = i * math.tau / 72
        peak = point(a, 75.5, 19.65)
        rod(mesh, point(a, 76.1, 15.18), peak, 0.115, "chalk")
        rod(mesh, point(a, DRUM, 16.35), peak, 0.085, "cable", 5)
        for side in (-1, 1):
            foot = point(a + side * math.pi / 72, 83.8, 15.5)
            rod(mesh, peak, foot, 0.081, "cable", 5)
        if i % 3 == 0:
            vent = point(a + 0.023, 80.4, 15.6)
            mesh.turned(vent[:2], [(15.45, 0.92), (15.82, 0.92), (16.20, 0.54)], "soffit", 8)


def gallery(mesh):
    # The upper concourse can be seen through the outer glazing. Full slabs
    # and braces give the glass depth when the player walks around the rim.
    course(mesh, (70.8, 5.2), (GALLERY, 5.2), "soffit")  # underside faces down
    for z in [5.24, 9.85, 14.04]:
        course(mesh, (84.35, z), (84.35, z + 0.30), "slab")
        course(mesh, (84.35, z + 0.30), (71.0, z + 0.30), "slab")
    course(mesh, (71, 5.15), (71, 14.44), "lobby")
    course(mesh, (GALLERY, 5.14), (GALLERY, 5.72), "shadow")
    for z in [7.73, 10.02, 12.23, 14.06]:
        course(mesh, (85.20, z), (85.20, z + 0.095), "aluminium")
    for i, (a, b) in enumerate(pairwise(ANGLES)):
        # Projecting mullion flanges outside the pane and deeper fins inside.
        strip(mesh, a, a + 0.0015, (85.18, 5.65), (85.18, 14.26), "aluminium")
        mesh.face([point(a, 84.92, 5.68), point(a, 85.18, 5.68),
                   point(a, 85.18, 14.26), point(a, 84.92, 14.26)], "gasket")
        if i % 2 == 0:
            rod(mesh, point(a, 81.7, 5.4), point(a, 81.7, 14.33), 0.20, "slab", 8)
            rod(mesh, point(a, 83.3, 5.6), point(b, 83.3, 9.87), 0.093, "chalk", 5)
            rod(mesh, point(b, 83.3, 9.92), point(a, 83.3, 14.03), 0.093, "chalk", 5)
        strip(mesh, a, b, (71.12, 6.12), (71.12, 8.82), "door-glass")
        strip(mesh, a, b, (71.12, 10.75), (71.12, 13.28), "door-glass")


def rectangle(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def podium(mesh):
    ring = Polygon([point(a, 83.1, 0)[:2] for a in ANGLES[:-1]])
    core = orient(ring.intersection(box(DOOR_X, -90, 90, 90)), 1)
    for a, b in pairwise(core.exterior.coords):
        if abs(a[0] - DOOR_X) < 0.01 and abs(b[0] - DOOR_X) < 0.01:
            continue
        mesh.wall(a, b, -1.6, 0.83, "stone")
        mesh.wall(a, b, 0.83, 4.92, "door-glass")
        mesh.wall(a, b, 4.92, 5.33, "aluminium")
        rod(mesh, (*a, 0.8), (*a, 5.21), 0.094, "aluminium", 5)

    # Recessed ticket doors in a chord behind the circular gallery. Local -X
    # faces the plaza; local -Y is the spectator's right when looking at them.
    landing = STEPS["base"] + STEPS["count"] * STEPS["rise"]
    half_chord = math.sqrt(83.1**2 - DOOR_X**2)
    mesh.box(DOOR_X, -half_chord, DOOR_X + 0.45, half_chord, -1.3, 5.35, "shadow")
    for i in range(18):
        cy = (i - 8.5) * 2.85
        for offset in (-0.64, 0.64):
            y = cy + offset
            mesh.box(DOOR_X - 0.13, y - 0.56, DOOR_X, y + 0.56, landing + 0.08, landing + 2.17, "door-glass")
            mesh.box(DOOR_X - 0.20, y - 0.55, DOOR_X - 0.125, y + 0.55, landing + 0.88, landing + 0.95, "aluminium")
            mesh.box(DOOR_X - 0.16, y - 0.56, DOOR_X - 0.13, y + 0.56, landing, landing + 0.17, "soffit")
        mesh.box(DOOR_X - 0.22, cy - 1.33, DOOR_X, cy + 1.33, landing + 2.18, landing + 2.28, "aluminium")
        mesh.box(DOOR_X - 0.22, cy + 1.24, DOOR_X, cy + 1.33, landing, 4.61, "aluminium")
    for side in (-1, 1):
        for centre in (28.5, 32.7, 36.9):
            y = side * centre
            mesh.box(DOOR_X - 0.04, y - 1.65, DOOR_X, y + 1.65, 1.56, 3.40, "door-glass")
            mesh.box(DOOR_X - 0.40, y - 1.72, DOOR_X, y + 1.72, 1.48, 1.59, "aluminium")
            mesh.box(DOOR_X - 0.10, y - 0.035, DOOR_X, y + 0.035, 1.59, 3.40, "aluminium")
    for y in (-18, 0, 18):
        x = DOOR_X - 0.28
        mesh.face([(x, y + 3.25, 3.94), (x, y - 3.25, 3.94),
                   (x, y - 3.25, 4.83), (x, y + 3.25, 4.83)], "north")
    for i in range(STEPS["count"]):
        x0 = STEPS["start"] + i * STEPS["tread"]
        z = STEPS["base"] + (i + 1) * STEPS["rise"]
        x1 = STEPS["end"] if i == STEPS["count"] - 1 else x0 + STEPS["tread"]
        mesh.box(x0, -STEPS["halfWidth"], x1, STEPS["halfWidth"], -1.25, z, "granite")
    for y in [-22.8, -8.55, 8.55, 22.8]:
        for x, z in [(-81.05, 0.72), (-78.30, landing)]:
            rod(mesh, (x, y, z), (x, y, z + 0.89), 0.045, "aluminium")
        rod(mesh, (-81.34, y, 1.57), (-78.05, y, landing + 0.90), 0.054, "aluminium")

    columns = []
    for y in [-34, -26.9, -13.6, 13.6, 26.9, 34]:
        x = -math.sqrt(81.8**2 - y*y)
        mesh.turned(np.array([x, y]), [(-1.0, 0.48), (4.72, 0.48), (5.24, 0.69)], "slab", 12)
        columns.append(list(Point(x, y).buffer(0.49, quad_segs=4).exterior.coords)[:-1])
    # Override only the recessed apron. OSM and IPR both have solid ground
    # beneath the projecting glass façade. The plaza beyond stays on its terrain.
    apron = ring.buffer(3).intersection(box(-90, -half_chord, DOOR_X + 0.1, half_chord))
    return {"entranceSteps": STEPS, "walkingFloor": {
        "pavement": [[list(apron.exterior.coords)[:-1]]],
        "walls": [[rectangle(DOOR_X - 0.04, -half_chord, DOOR_X + 1, half_chord)],
                  *[[c] for c in columns]],
    }}


def lettering():
    # Outline the individual characters so the sky shows through their counters.
    mask = Image.new("1", (360, 90))
    draw = ImageDraw.Draw(mask)
    draw.ellipse((4, 2, 62, 65), fill=1)
    draw.ellipse((14, 11, 52, 56), fill=0)
    draw.text((61, 43), "2", fill=1, font=ImageFont.load_default(size=40), anchor="lt")
    draw.text((89, 15), "arena", fill=1, font=ImageFont.load_default(size=57), anchor="lt")
    runs = []
    for y, row in enumerate(np.asarray(mask, dtype=int)):
        changes = np.flatnonzero(np.diff(np.pad(row, 1)))
        runs.extend(box(left, -y - 1, right, -y) for left, right in changes.reshape(-1, 2))
    shape = shapely.union_all(runs).buffer(0.66).buffer(-0.66).simplify(0.78)
    return list(shape.geoms)


def sign(mesh, letters, a, r, base):
    normal = np.array([math.cos(a), math.sin(a), 0])
    right = np.array([-normal[1], normal[0], 0])
    origin = point(a, r, base + 5.1) - 7.9 * right

    def lift(xy, depth):
        xy = np.asarray(xy)
        p = origin + right * xy[:, 0:1] * 0.073 + normal * depth
        p[:, 2] += xy[:, 1] * 0.073
        return p

    for p in letters:
        p = orient(p, 1)
        for tri in shapely.get_parts(shapely.constrained_delaunay_triangles(p)):
            xy = np.asarray(orient(tri, 1).exterior.coords)[:3]
            mesh.face(lift(xy, 0.17), "letter")
            mesh.face(lift(xy[::-1], -0.07), "letter-edge")
        for ring in [p.exterior, *p.interiors]:
            for l, h in pairwise(ring.coords):
                mesh.face([*lift([l, h], -0.07), *lift([h, l], 0.17)], "aluminium")
    for offset in [-6.0, 0.0, 5.8]:
        foot = point(a, r - 0.4, base - 0.05) + right * offset
        rod(mesh, foot, foot + (0, 0, 3.2), 0.10, "cable", 5)
        rod(mesh, foot - normal * 2, foot + (0, 0, 2.7), 0.075, "cable", 5)


def export(mesh, out, extras):
    # Append the translucent glazing last. Both primitives reuse the same
    # vertex streams, atlas, and index buffer. Everything behind it stays opaque.
    opaque_count = len(mesh.indices)
    for i, (a, b) in enumerate(pairwise(ANGLES)):
        u = (i % 4) / 4
        strip(mesh, a, b, (85.02, 5.69), (85.02, 14.26), "glass",
              [(u, 1), (u + 0.25, 1), (u + 0.25, 0), (u, 0)])
    extras["glassUV"] = [*mesh.atlas.uv("glass", (0, 0)), *mesh.atlas.uv("glass", (1, 1))]
    mesh.save(out, "O2 arena", "Survey © IPR Praha, CC BY 4.0. Entrance position © OpenStreetMap contributors. "
              "Custom exterior and materials: Streets of Prague.", extent=90, extras=extras)
    doc, blob = parse_glb(out.read_bytes())
    opaque = doc["meshes"][0]["primitives"][0]
    indices = doc["accessors"][opaque["indices"]]
    glass_count = indices["count"] - opaque_count
    indices["count"] = opaque_count
    stride = {5123: 2, 5125: 4}[indices["componentType"]]
    doc["accessors"].append({**indices, "byteOffset": opaque_count * stride, "count": glass_count})
    pbr = doc["materials"][0]["pbrMetallicRoughness"]
    doc["materials"].append({"name": "Concourse glazing", "alphaMode": "BLEND",
                             "pbrMetallicRoughness": {**pbr, "baseColorFactor": [1, 1, 1, 0.63]}})
    doc["meshes"][0]["primitives"].append({**opaque, "indices": len(doc["accessors"]) - 1, "material": 1})
    out.write_bytes(pack_glb(doc, blob))


def build(crs):
    mesh = Building(atlas())
    roof(mesh)
    gallery(mesh)
    extras = podium(mesh)
    letters = lettering()
    sign(mesh, letters, math.pi, 85.00, 15.95)
    for a in (math.pi / 2, -math.pi / 2):
        sign(mesh, letters, a, 66.6, roof_height(66.6))
    export(mesh, ROOT / "public/city-landmarks/o2-arena.glb", extras)
    geo = Transformer.from_crs(crs, 4326, always_xy=True)
    along = np.array([math.cos(ANGLE), math.sin(ANGLE)])
    ring = [np.round(point(a, GALLERY + 0.48, 0)[:2], 2).tolist() for a in ANGLES[:-1:2]]
    return dict(name="o2-arena", origin=np.round(geo.transform(*CENTRE), 9).tolist(),
                axis=np.round(geo.transform(*(CENTRE + 100 * along)), 9).tolist(),
                elevation=BASE, polygons=[[ring]])


if __name__ == "__main__":
    print(json.dumps(build(square_crs()), separators=(",", ":")))
