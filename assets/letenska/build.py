"""Export the Letenská passage landmark, its local floor plan and its map placement."""

import json
import sys
from pathlib import Path

import numpy as np
from pyproj import Transformer

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for directory in ("pipeline", "assets/old-town-square", "assets/prague-castle", "assets/national-theatre"):
    sys.path.insert(0, str(ROOT / directory))

from craft import Atlas, Building
from landmark_colours import pack_glb, parse_glb
from masonry import polygons
import exterior
import passages
import frontage_signs


def rings(shape):
    return [
        [np.round(ring.coords[:-1], 3).tolist() for ring in (poly.exterior, *poly.interiors)]
        for poly in polygons(shape)
    ]


def write_placement():
    idx = json.loads((ROOT / "public/data/praha_now/index.json").read_text(encoding="utf-8"))
    w, s, e, n = idx["bbox_wgs84"]
    tr = Transformer.from_crs(
        f"+proj=tmerc +lat_0={(s + n) / 2} +lon_0={(w + e) / 2} +ellps=WGS84 +units=m", 4326, always_xy=True
    )
    mask = exterior.footprints()
    site = dict(
        name="letenska",
        origin=tr.transform(-4280, 3215),
        axis=tr.transform(-4180, 3215),
        elevation=192.0,
        polygons=rings(mask.buffer(0.38, join_style="mitre").simplify(0.09)),
    )
    (HERE / "placement.json").write_text(json.dumps(site, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parts = (exterior, passages, frontage_signs)
    images = {key: image for part in parts for key, image in part.images().items()}
    colours = {key: rgb for part in parts for key, rgb in part.COLORS.items()}
    mesh = Building(Atlas(1024, images, colours))
    for part in parts:
        part.build(mesh)
    path = ROOT / "public/letenska.glb"
    mesh.save(
        path,
        "Letenska_passages",
        "City survey © IPR Praha, CC BY 4.0. Custom architecture: Streets of Prague. See assets/SOURCES.md.",
        extent=80,
    )
    doc, blob = parse_glb(path.read_bytes())
    pavement, walls = passages.walking_floor()
    doc["nodes"][0]["extras"] = {
        "walkingFloor": {"pavement": rings(pavement.difference(walls)), "walls": rings(walls)}
    }
    path.write_bytes(pack_glb(doc, blob))
    write_placement()
