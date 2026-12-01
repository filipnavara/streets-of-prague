"""Rebuild Obecní dům and Prašná brána as one landmark on the two Prague maps."""

import sys
from pathlib import Path

import numpy as np
from shapely import union_all

ROOT = Path(__file__).resolve().parents[2]
for directory in ("pipeline", "assets/old-town-square", "assets/prague-castle", "assets/national-theatre"):
    sys.path.insert(0, str(ROOT / directory))

from craft import Atlas, Building
from landmark_colours import pack_glb, parse_glb
from masonry import polygons
import gate
import house


def outlines(shape):
    return [
        [np.round(ring.coords[:-1], 3).tolist() for ring in (poly.exterior, *poly.interiors)]
        for poly in polygons(shape)
    ]


def separate_canopy(mesh):
    """Keep the one vertex buffer and atlas, with the translucent pane indices last."""
    triangles = np.asarray(mesh.indices).reshape(-1, 3)
    uv = np.asarray(mesh.vertices)[:, 6:8]
    centres = uv[triangles].mean(axis=1)
    lo = mesh.atlas.uv("canopy-glass", (0, 0))
    hi = mesh.atlas.uv("canopy-glass", (1, 1))
    glass = np.all((centres >= lo) & (centres <= hi), axis=1)
    if not glass.any() or glass.all():
        raise ValueError("Expected canopy panes and opaque architecture")
    mesh.indices = np.concatenate((triangles[~glass], triangles[glass])).ravel()
    return int(3 * glass.sum())


if __name__ == "__main__":
    # Metres east and north from (-2708, 3070) on the full-city grid, height
    # above 194.6 m. Both buildings and the connecting gallery share this frame.
    atlas = Atlas(2048, {**gate.images(), **house.images()}, {**gate.COLORS, **house.COLORS})
    mesh = Building(atlas)
    gate.build(mesh)
    house.build(mesh)
    glass_count = separate_canopy(mesh)
    path = ROOT / "public/municipal-house.glb"
    mesh.save(
        path,
        "Municipal_House_and_Powder_Gate",
        "City survey © IPR Praha, CC BY 4.0. Mosaic texture adapted from Tony Hisgett, Municipal House 2, "
        "https://www.flickr.com/photos/hisgett/2550281667/ (https://creativecommons.org/licenses/by/2.0/). "
        "Cropped, perspective-corrected, masked and colour-adjusted. See assets/SOURCES.md.",
        extent=112,
    )
    doc, blob = parse_glb(path.read_bytes())
    opaque = doc["meshes"][0]["primitives"][0]
    indices = doc["accessors"][opaque["indices"]]
    indices["count"] -= glass_count
    size = {5123: 2, 5125: 4}[indices["componentType"]]
    doc["accessors"].append({**indices, "byteOffset": indices["count"] * size, "count": glass_count})
    doc["materials"].append(
        {
            "name": "Canopy glass",
            "alphaMode": "BLEND",
            "doubleSided": True,
            "pbrMetallicRoughness": {
                **doc["materials"][0]["pbrMetallicRoughness"],
                "baseColorFactor": [1, 1, 1, 0.39],
            },
        }
    )
    doc["meshes"][0]["primitives"].append({**opaque, "indices": len(doc["accessors"]) - 1, "material": 1})
    gate_walk, gate_walls = gate.walking_floor()
    entry_walk, entry_walls = house.walking_floor()
    walls = union_all([gate_walls, entry_walls])
    doc["nodes"][0]["extras"] = {
        "walkingFloor": {
            "pavement": outlines(union_all([gate_walk, entry_walk]).difference(walls)),
            "walls": outlines(walls),
        }
    }
    path.write_bytes(pack_glb(doc, blob))
