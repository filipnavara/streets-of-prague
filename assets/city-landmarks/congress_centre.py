"""Kongresové centrum Praha. Build this site with the pipeline Python environment.

IPR's separate roof polygons preserve the angled foyer, stepped western wing and
auditorium heights. The survey closes the south colonnade and hotel link down
to ground level, so the public storeys and their collision floor are authored here.
"""

import json
import math
import sys
from pathlib import Path

import numpy as np
import shapely
from pyproj import Transformer
from shapely import affinity
from shapely.geometry import Point, Polygon, box
from shapely.geometry.polygon import orient

ROOT = Path(__file__).resolve().parents[2]
for lib in ["assets/old-town-square", "assets/prague-castle"]:
    sys.path.insert(0, str(ROOT / lib))
from craft import Building, at, edges, square_crs
from ipr_buildings import buildings, krovak_to_local
from landmark_colours import pack_glb, parse_glb
from masonry import Plane, polygons
from congress_materials import textures

NAME = "congress-centre"
TITLE = "Kongresové centrum Praha"
CENTRE = np.array([-2650, 270])
BASE = 240.0
LINK = 178


def survey(crs):
    transform = krovak_to_local(crs)
    for ident, faces in buildings(ROOT / "pipeline/.cache/ipr/BD3_Prah_7-2.gml"):
        if ident == "_126713":

            def local(points):
                xy = np.column_stack(transform.transform(*points[:, :2].T))
                return np.column_stack((xy - CENTRE, points[:, 2] - BASE))

            return [(kind, local(r), [local(h) for h in holes]) for kind, r, holes in faces]
    raise ValueError("IPR record _126713 missing from Prah_7-2")


def ring(shape):
    return np.asarray(orient(shape, 1).exterior.coords[:-1])


def horizontal(mesh, shape, z, mat, underside=False):
    for p in polygons(shape):
        for tri in shapely.get_parts(shapely.constrained_delaunay_triangles(p)):
            xy = ring(tri)
            mesh.face([at(v, z) for v in (xy[::-1] if underside else xy)], mat)


def offset(shape, distance):
    return shape.buffer(distance, join_style="mitre")


def porcelain(mesh, a, b, low, high, mat="enamel"):
    # Separate fired-enamel cassettes with a narrow joint; no stretched façade image.
    count = max(1, round(np.linalg.norm(b - a) / 3.0))
    for k in range(count):
        mesh.wall(a + (b - a) * k / count, a + (b - a) * (k + 1) / count, low, high, mat)


def window_wall(mesh, a, b, low, high, *, foyer_panes=None, doors=False):
    lobby = foyer_panes is not None
    delta = b - a
    length = np.linalg.norm(delta)
    right = delta / length
    out = np.array([right[1], -right[0]])
    pane_count = max(1, round(length / (1.55 if lobby else 1.85)))
    pitch = length / pane_count

    # Ground panels finish behind the entrance jambs. Upper glass is recessed
    # behind projecting bronze stiles and the folded white slab noses.
    def point(u, depth, h):
        return at(a + u * right + depth * out, h)

    def panel(l, r, bottom, top, depth, mat):
        corners = [
            point(l, depth, bottom),
            point(r, depth, bottom),
            point(r, depth, top),
            point(l, depth, top),
        ]
        if mat == "lobby":
            foyer_panes.append(corners)
        else:
            mesh.face(corners, mat)

    def stile(u, width, bottom, top, depth, back):
        l, r = u - width / 2, u + width / 2
        panel(l, r, bottom, top, depth, "frame-edge")
        for s, d1, d2 in [(l, back, depth), (r, depth, back)]:
            mesh.face(
                [point(s, d1, bottom), point(s, d2, bottom), point(s, d2, top), point(s, d1, top)], "mullion"
            )

    if lobby:
        panel(0, length, high - 0.43, high - 0.26, -1.30, "frame-edge")
        for u in np.arange(2.4, length, 9.0):
            mesh.turned(a + u * right - 1.65 * out, [(1.26, 0.25), (high, 0.25)], "interior-pier", 8)
    for i in range(pane_count):
        l, r = i * pitch, (i + 1) * pitch
        door = doors and i % 12 in (5, 6)
        back = -0.20 if door else 0
        mat = "lobby" if lobby else f"glass{(i + round(a[0] * 0.53)) % 8}"
        if door:
            head = min(low + 5.0, high - 0.2)
            panel(l, r, low, head, back, mat)
            panel(l, r, head, high, 0, "lobby")
            panel(l, r, head - 0.06, head + 0.06, 0.02, "mullion")
            stile((r - 0.19 if i % 12 == 5 else l + 0.19), 0.055, head - 1.6, head - 0.65, back + 0.10, back)
        else:
            panel(l, r, low, high, back, mat)
        stile(l + 0.032, 0.065 if i % 5 else 0.105, low, high, 0.10, back)


def entrance_storey(mesh, footprint, foyer_panes):
    # The mapped through-footway follows the southeast slab edge. Its full
    # width fits between the column line and the outer edge of the cantilever.
    floor = offset(footprint, -6.1).simplify(0.18)
    # A shallow foyer behind the glass gives the entrance doors, ceiling and
    # interior piers parallax when walking along the colonnade.
    inner = offset(floor, -3.4)
    for a, b in edges(ring(inner)):
        mesh.wall(a, b, -1.5, 6.15, "timber")
    horizontal(mesh, floor, 6.15, "soffit", underside=True)
    horizontal(mesh, floor.difference(inner), 1.29, "interior-pier")
    pillars = []
    for a, b in edges(ring(floor)):
        middle = (a + b) / 2
        doors = np.linalg.norm(b - a) > 17 and (middle[1] > 28 or middle[1] < -18)
        window_wall(mesh, a, b, -1.5, 6.15, foyer_panes=foyer_panes, doors=doors)
    for a, b in edges(ring(footprint)):
        d = b - a
        length = np.linalg.norm(d)
        if length < 13:
            continue
        along = d / length
        inward = np.array([-along[1], along[0]])
        count = round(length / 9)
        for k in range(count):
            centre = a + d * (k + 0.5) / count + inward * 4.75
            if not footprint.covers(Point(*centre)) or floor.distance(Point(*centre)) < 0.55:
                continue
            mesh.turned(centre, [(-1.5, 0.34), (5.8, 0.34), (6.15, 0.42)], "mullion", 8)
            pillars.append(Point(*centre).buffer(0.34, quad_segs=2))
    horizontal(mesh, footprint.difference(floor), 6.15, "soffit", underside=True)
    return floor, pillars


def public_storeys(mesh, roofs, foyer_panes):
    # Plan at each change of level, excluding the enclosed bridge to the hotel.
    def section(z):
        parts = [p for idx, (p, h) in roofs.items() if h > z and idx != LINK]
        return (
            shapely.union_all(parts, grid_size=0.02)
            .buffer(0.07, join_style="mitre")
            .buffer(-0.07, join_style="mitre")
            .simplify(0.16)
        )

    footprint = section(0)
    floor, pillars = entrance_storey(mesh, footprint, foyer_panes)
    heights = [6.15, *(roofs[i][1] for i in (171, 130, 117, 5))]
    levels = zip(heights, heights[1:])
    for low, high in levels:
        plan = section(low + 0.10)
        # Recess the panes. Keep the shiny folded fascia on the surveyed slab edge.
        glazing = offset(plan, -0.36)
        horizontal(mesh, plan.difference(offset(plan, -0.95)), high, "soffit", underside=True)
        for a, b in edges(ring(glazing)):
            mid = (a + b) / 2
            # The west stair core is opaque all the way up beside the hotel bridge.
            if mid[0] < -78 and mid[1] < -15:
                porcelain(mesh, a, b, low, high, "ribbed")
            else:
                window_wall(mesh, a, b, low, high)
        for a, b in edges(ring(plan)):
            mid = (a + b) / 2
            # Across the tall northern foyer the two upper levels read as a
            # continuous glass wall. Office strips continue towards the west.
            tall_foyer = mid[1] > 12 and mid[0] > -22
            dark_offices = mid[1] < -12 and low in heights[1:3]
            thin = (tall_foyer and low >= heights[2]) or dark_offices
            thickness = 0.16 if thin else (1.36 if low == 6.15 else 1.05)
            porcelain(mesh, a, b, low, low + thickness, "mullion" if thin else "enamel")
            delta = b - a
            inward = np.array([-delta[1], delta[0]]) / np.linalg.norm(delta)
            c, d = a + inward * 0.51, b + inward * 0.51
            mesh.face(
                [
                    at(a, low + thickness),
                    at(b, low + thickness),
                    at(d, low + thickness),
                    at(c, low + thickness),
                ],
                "cap",
            )
            mesh.face([at(c, low), at(d, low), at(b, low), at(a, low)], "soffit")
    return footprint, floor, pillars


def photovoltaic(mesh, roof, z):
    # Rows follow the long axis of the north foyer. Two service aisles interrupt
    # the ranks. Only complete six-module racks within the parapet are installed.
    angle = math.radians(28.7)
    along = np.array([math.cos(angle), math.sin(angle)])
    back = np.array([-along[1], along[0]])
    roof_xy = affinity.rotate(offset(roof, -1.05), -28.7, origin=(0, 0))
    x0, y0, x1, y1 = roof_xy.bounds
    for j, y in enumerate(np.arange(y0, y1, 2.38)):
        if j % 11 == 10:
            continue
        for x in np.arange(x0, x1, 6.34):
            if not roof_xy.covers(box(x, y, x + 6.21, y + 2.01)):
                continue
            a = x * along + y * back
            b = a + 6.21 * along
            c = b + 2.01 * back
            d = a + 2.01 * back
            mesh.face([at(a, z + 0.16), at(b, z + 0.16), at(c, z + 0.45), at(d, z + 0.45)], "pv")
            mesh.wall(c, d, z + 0.10, z + 0.45, "vent")


def roofscape(mesh, faces, roofs):
    # Retain IPR's rooftop faces, inside parapets and auditorium walls. The
    # lower roofs are already the exact exposed strips between our storeys.
    eaves = roofs[5][1]
    for i, (kind, points, holes) in enumerate(faces):
        if kind == 2 or i == LINK or (kind == 0 and points[:, 2].max() <= eaves + 0.01):
            continue
        face = Plane(mesh, points, holes)
        if face.shape.is_empty:
            continue
        if kind == 1:
            face.fill(face.shape, "service-roof" if i in (5, 20, 43, 108, 140, 0) else "cap")
            continue
        # Some parapets and the west stair core extend to grade in CityGML.
        # Keep only the part above the authored curtain wall's head.
        lo, z0, hi, z1 = face.shape.bounds
        z0 = max(z0, eaves)
        material = "enamel" if z1 <= roofs[46][1] + 0.02 else "ribbed"
        for x in np.arange(lo, hi, 3.2):
            for z in np.arange(z0, z1, 2.2):
                cladding = face.shape.intersection(box(x, z, x + 3.2, z + 2.2))
                face.fill(cladding, material, uvbox=(x, z, 3.2, 2.2))
    # Solar panels also occupy the west wing, which has a lower, narrower roof.
    for i in (20, 43, 108):
        p, z = roofs[i]
        photovoltaic(mesh, p, z)
    for i in (0, 140):
        p, z = roofs[i]
        centre = np.array(p.centroid.coords[0])
        for shift in (-4, 0, 4):
            x, y = centre + [shift * 0.25, shift]
            mesh.box(x - 1.1, y - 0.80, x + 1.1, y + 0.80, z, z + 0.75, "vent")
            mesh.turned((x, y), [(z + 0.75, 0.59), (z + 0.90, 0.62)], "seal", 12)


def build(crs):
    mesh = Building(textures())
    faces = survey(crs)
    roofs = {
        i: (Polygon(r[:, :2], [h[:, :2] for h in holes]).buffer(0), float(r[0, 2]))
        for i, (kind, r, holes) in enumerate(faces)
        if kind == 1
    }
    foyer_panes = []
    footprint, floor, pillars = public_storeys(mesh, roofs, foyer_panes)
    roofscape(mesh, faces, roofs)
    bridge, z = roofs[LINK]
    for a, b in edges(ring(bridge)):
        window_wall(mesh, a, b, z - 4.1, z)
        porcelain(mesh, a, b, z - 4.1, z - 3.68)
    horizontal(mesh, bridge, z, "membrane")
    horizontal(mesh, bridge, z - 4.1, "soffit", underside=True)

    def outlines(shape):
        return [
            [np.round(r.coords[:-1], 3).tolist() for r in (p.exterior, *p.interiors)] for p in polygons(shape)
        ]

    mask = offset(footprint.union(bridge), 0.55).simplify(0.10)
    path = ROOT / "public/city-landmarks" / f"{NAME}.glb"
    opaque_count = len(mesh.indices)
    for pane in foyer_panes:
        mesh.face(pane, "lobby")
    mesh.save(
        path,
        TITLE,
        "Survey © IPR Praha, CC BY 4.0. Custom architecture and procedural materials: Streets of Prague.",
        extent=110,
        extras={
            "walkingFloor": {
                "pavement": outlines(mask),
                "walls": outlines(shapely.union_all([floor, *pillars])),
            }
        },
    )
    # Keep the glazed entrance in a second draw so the lobby piers are visible
    # through the doors. The opaque upper floors and roof still share one draw.
    doc, blob = parse_glb(path.read_bytes())
    opaque = doc["meshes"][0]["primitives"][0]
    indices = doc["accessors"][opaque["indices"]]
    width = {5123: 2, 5125: 4}[indices["componentType"]]
    doc["accessors"].append(
        {**indices, "byteOffset": opaque_count * width, "count": indices["count"] - opaque_count}
    )
    indices["count"] = opaque_count
    pbr = doc["materials"][0]["pbrMetallicRoughness"]
    doc["materials"].append(
        {
            "name": "Bronze entrance glass",
            "alphaMode": "BLEND",
            "pbrMetallicRoughness": {**pbr, "baseColorFactor": [1, 1, 1, 0.46]},
        }
    )
    doc["meshes"][0]["primitives"].append({**opaque, "indices": len(doc["accessors"]) - 1, "material": 1})
    path.write_bytes(pack_glb(doc, blob))
    geo = Transformer.from_crs(crs, 4326, always_xy=True)
    return dict(
        name=NAME,
        origin=np.round(geo.transform(*CENTRE), 9).tolist(),
        axis=np.round(geo.transform(*(CENTRE + [100, 0])), 9).tolist(),
        elevation=BASE,
        polygons=outlines(mask),
    )


if __name__ == "__main__":
    print(json.dumps(build(square_crs()), separators=(",", ":")))
