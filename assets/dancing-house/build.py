"""Rebuild Tančící dům and its pavement collision outlines in the full-city survey frame."""

import sys
from pathlib import Path

import numpy as np
from shapely import union_all
from shapely.geometry import LineString, Point, Polygon

ROOT = Path(__file__).resolve().parents[2]
for directory in ("pipeline", "assets/old-town-square", "assets/prague-castle", "assets/national-theatre"):
    sys.path.insert(0, str(ROOT / directory))

from craft import Atlas, Building
from landmark_colours import pack_glb, parse_glb
from masonry import polygons
import fred
import ginger


def rings(shape):
    return [
        [np.round(ring.coords[:-1], 3).tolist() for ring in (poly.exterior, *poly.interiors)]
        for poly in polygons(shape)
    ]


def walking_floor():
    # Both frontages are traced with the public pavement on the left. Restrict
    # changes to the arcade, leaving the joined survey buildings behind it alone.
    fronts = [LineString(part.FRONT) for part in (fred, ginger)]
    piers = [Point(x, y).buffer(r, quad_segs=12) for x, y, r in (*fred.FEET, *ginger.FEET)]
    patch = union_all(
        [line.buffer(8.0, single_sided=True) for line in fronts]
        + [line.buffer(0.55, cap_style="flat") for line in fronts]
        + piers
    )
    walls = union_all([Polygon(fred.CORE), Polygon(ginger.CORE), *piers]).intersection(patch)
    return {"pavement": rings(patch.difference(walls)), "walls": rings(walls)}


if __name__ == "__main__":
    atlas = Atlas(1024, {**fred.images(), **ginger.images()}, {**fred.COLORS, **ginger.COLORS})
    mesh = Building(atlas)
    fred.build(mesh)
    ginger.build(mesh)
    path = ROOT / "public/dancing-house.glb"
    mesh.save(
        path,
        "Dancing_House",
        "Survey © IPR Praha, CC BY 4.0. Custom architecture: Streets of Prague.",
        extent=48,
    )
    doc, blob = parse_glb(path.read_bytes())
    # glTF uses top-left texture coordinates. Store the glass swatch and the
    # matching floor plan with the mesh so a survey fallback retains its own grid.
    x, y, w, h = atlas.tiles["ginger-glass"]
    doc["nodes"][0]["extras"] = {
        "glassUV": [
            x / atlas.image.width,
            y / atlas.image.height,
            (x + w) / atlas.image.width,
            (y + h) / atlas.image.height,
        ],
        "walkingFloor": walking_floor(),
    }
    path.write_bytes(pack_glb(doc, blob))
