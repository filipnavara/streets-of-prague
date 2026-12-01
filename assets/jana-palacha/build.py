"""Rebuild both landmarks from the included IPR CityGML planes in their own local frames.

The survey snapshots contain building _74123 (Rudolfinum) and _76584 (Faculty of
Arts). Their placements combine the projected survey envelope with OSM way
30123527 / relation 49848. The square, quay and tram routes remain map geometry.
"""

import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for d in (
    "pipeline",
    "assets/old-town-square",
    "assets/prague-castle",
    "assets/national-theatre",
):
    sys.path.insert(0, str(ROOT / d))
from craft import Atlas, Building
from landmark_colours import pack_glb, parse_glb
from masonry import Plane
from detail import images, COLORS
import rudolfinum
import faculty


def build(site, stem, node, filename):
    atlas = Atlas(1024, images(), COLORS.copy())
    m = Building(atlas)
    data = json.loads((HERE / (stem + "-survey.json")).read_text())
    for i, (kind, ring, holes) in enumerate(data):
        if kind == 2:
            continue
        r = np.array(ring)
        delta = r - r[0]
        if np.linalg.norm(np.cross(delta, np.roll(delta, -1, axis=0)).sum(0)) < 0.001:
            continue
        f = Plane(m, r, [np.array(h) for h in holes])
        if f.shape.is_empty or f.shape.area < 0.015:
            continue
        if kind == 1:
            if f.normal[2] < 0:
                f = Plane(m, r[::-1], [np.array(h)[::-1] for h in holes])
            if site is rudolfinum:
                mat = (
                    "gallery-glass"
                    if i in (8, 9, 10, 11)
                    else "terrace"
                    if r[:, 2].mean() < 20 and np.ptp(r[:, 2]) < 0.25
                    else "patina"
                )
            else:
                mat = "terrace" if np.ptp(r[:, 2]) < 0.25 else "patina"
            if mat == "gallery-glass":
                f.fill(
                    f.shape,
                    mat,
                    uvbox=(
                        *f.shape.bounds[:2],
                        max(1, np.ptp(f.flat(r)[:, 0])),
                        max(1, np.ptp(f.flat(r)[:, 1])),
                    ),
                )
            else:
                f.finish(mat)
        elif kind == 0:
            site.face(m, f, r)
    site.detail(m)
    dest = ROOT / "public" / filename
    m.save(
        dest,
        node,
        "City survey © IPR Praha, CC BY 4.0. Map outlines and entrances © OpenStreetMap contributors, ODbL. Original architectural details: Streets of Prague.",
        extent=65,
    )
    if site is faculty:
        g, b = parse_glb(dest.read_bytes())
        g["nodes"][0]["extras"] = {"walkingFloor": faculty.floor_plan()}
        dest.write_bytes(pack_glb(g, b))


if __name__ == "__main__":
    build(rudolfinum, "rudolfinum", "Rudolfinum", "rudolfinum.glb")
    build(faculty, "faculty", "Faculty_of_Arts", "faculty-of-arts.glb")
