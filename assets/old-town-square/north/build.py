"""Build the six north-frontage houses of Staromestske namesti.

The plan is deliberately read from the generated Prague OSM tiles, rather than
being redrawn by hand: these houses turn at Parizska and Dlouha and those short
return elevations are visible from the square.  The source mapping is kept in
TARGETS below and the command also refreshes placement.json.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from pyproj import Transformer
from shapely import get_parts, union_all
from shapely.geometry import Polygon

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "assets" / "old-town-square"))
from craft import Atlas, Building, square_crs, survey_buildings

sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "assets" / "prague-castle"))
from ipr_buildings import krovak_to_local
from masonry import Plane

# Address points identify the current, post-sanitation north frontage.  `id` is
# the exact OSM building whose outer footprint is used for the model and for
# hiding the ordinary generated building below it.
TARGETS = {
    "north-934": {
        "address": "Staromestske namesti 934/5",
        "title": "Schier House",
        "id": "way/34113021",
        "eaves": 14.3,
        "roof": 3.1,
        "colour": "ochre",
        "roof_colour": "slate",
        "floors": 4,
        "accent": "schier",
        "source": "Pařížská return and west end of the north frontage",
    },
    "north-932": {
        "address": "Staromestske namesti 932/6",
        "title": "Former Prague City Insurance Palace",
        "id": "way/34113022",
        "eaves": 15.0,
        "roof": 3.7,
        "colour": "insurance",
        "roof_colour": "slate",
        "floors": 4,
        "accent": "insurance",
        "source": "Secession neo-Baroque former Prague City Insurance frontage",
    },
    "north-930": {
        "address": "Staromestske namesti 930/7",
        "title": "Former Paulan Convent",
        "id": "way/34113018",
        "eaves": 14.0,
        "roof": 3.3,
        "colour": "plaster",
        "roof_colour": "tile",
        "floors": 4,
        "accent": "convent",
        "source": "Former Paulan convent, the surviving older north-side building",
    },
    "north-929": {
        "address": "Staromestske namesti 929/8",
        "title": "Dlouha Corner House",
        "id": "way/34113017",
        "eaves": 13.7,
        "roof": 3.1,
        "colour": "cream",
        "roof_colour": "tile",
        "floors": 4,
        "accent": "corner",
        "source": "Short Dlouha perimeter return at the north-east endpoint",
    },
    "north-609": {
        "address": "Staromestske namesti 609/9",
        "title": "House U Zlateho slona",
        "id": "way/34105754",
        "eaves": 13.5,
        "roof": 3.5,
        "colour": "plaster",
        "roof_colour": "tile",
        "floors": 4,
        "accent": "corner",
        "source": "Dlouha-side square corner between 929/8 and Kinsky Palace",
    },
    "north-608": {
        "address": "Staromestske namesti 608/10",
        "title": "House Zlaty kriz",
        "id": "way/34105751",
        "eaves": 13.8,
        "roof": 3.0,
        "colour": "cream",
        "roof_colour": "tile",
        "floors": 4,
        "accent": "oriel",
        "source": "Last mapped square-facing house before Kinsky Palace",
    },
}

COLOURS = {
    "stone": (181, 169, 145),
    "sandstone": (171, 157, 132),
    "plaster": (205, 194, 169),
    "cream": (220, 209, 183),
    "insurance": (211, 177, 95),
    "ochre": (198, 177, 126),
    "trim": (232, 220, 194),
    "shadow": (68, 65, 60),
    "glass": (75, 93, 99),
    "door": (56, 49, 40),
    "iron": (50, 48, 44),
    "slate": (72, 78, 82),
    "tile": (142, 72, 54),
    "copper": (86, 119, 108),
    "gold": (208, 166, 73),
    "plinth": (139, 132, 119),
}


# Matched against the exact OSM shells in the local 7-1 CityGML sheet. A single
# address may contain several LOD3 solids, especially the insurance palace.
IPR_IDS = {
    "north-934": ("_79003",),
    "north-932": ("_77912", "_78651"),
    "north-930": ("_78536",),
    "north-929": ("_78264",),
    "north-609": ("_78469",),
    "north-608": ("_78813",),
}


_TILE_BUILDINGS = None


def window_texture():
    """One sharp four-by-three sash: panes and lead crossbars read at pavement level."""
    size = (144, 192)
    image = Image.new("RGB", size, (42, 56, 61))
    draw = ImageDraw.Draw(image)
    for row in range(4):
        for column in range(3):
            left, top = 7 + column * 45, 7 + row * 45
            tint = (74 + 6 * row, 102 + 4 * column, 112 + 3 * row)
            draw.rectangle((left, top, left + 38, top + 36), fill=tint)
            draw.line((left + 2, top + 3, left + 34, top + 32), fill=(112, 133, 137), width=1)
    for x in (2, 48, 94, 140):
        draw.rectangle((x, 0, x + 4, size[1]), fill=(45, 42, 37))
    for y in (2, 48, 94, 140, 186):
        draw.rectangle((0, y, size[0], y + 4), fill=(45, 42, 37))
    return image


def atlas():
    # `glass` is deliberately an image, not a flat colour: the recurring sash
    # remains legible at ordinary walking distance without fake pointed tracery.
    image = Image.open(HERE / "insurance-cartouche.jpg").convert("RGB")
    palette = {name: value for name, value in COLOURS.items() if name != "glass"}
    return Atlas(1024, {"glass": window_texture(), "cartouche": image}, palette)


def tile_buildings():
    """The footprints straddle the 56/64 tile edge; deduplicate tile copies."""
    global _TILE_BUILDINGS
    if _TILE_BUILDINGS is not None:
        return _TILE_BUILDINGS
    seen = {}
    for path in sorted((ROOT / "public/data/praha_now/tiles").glob("5[5-7]_6[4-6].json")):
        for building in json.loads(path.read_text())["buildings"]:
            seen.setdefault(building["id"], building)
    _TILE_BUILDINGS = seen
    return _TILE_BUILDINGS


def ring_for(ident):
    building = tile_buildings().get(ident)
    if not building:
        raise RuntimeError(f"OSM building {ident} not found in the Prague survey tiles")
    ring = np.asarray(building["rings"][0], dtype=float)
    # The exterior wall normal must point outwards for the game's one-sided mesh.
    nxt = np.roll(ring, -1, axis=0)
    area = np.sum(ring[:, 0] * nxt[:, 1] - ring[:, 1] * nxt[:, 0]) / 2
    return ring if area > 0 else ring[::-1]


def survey_faces():
    """Read the matched LOD3 solids, retaining their real roof/facade planes."""
    project = krovak_to_local(square_crs())
    result = {name: [] for name in TARGETS}
    outlines = {name: [] for name in TARGETS}
    wanted = {ident for ids in IPR_IDS.values() for ident in ids}
    raw = survey_buildings(wanted)
    for name, ids in IPR_IDS.items():
        for ident in ids:
            faces = raw[ident]
            converted = []
            plans = []
            for kind, ring, holes in faces:
                xy = np.column_stack(project.transform(*ring[:, :2].T))
                converted_ring = np.column_stack((xy, ring[:, 2]))
                converted_holes = [
                    np.column_stack((np.column_stack(project.transform(*h[:, :2].T)), h[:, 2])) for h in holes
                ]
                converted.append((kind, converted_ring, converted_holes))
                if kind in (1, 2) and len(xy) >= 3:
                    plan = Polygon(xy, [h[:, :2] for h in converted_holes]).buffer(0)
                    if plan.area > 0.1:
                        plans.append(plan)
            if not plans:
                raise RuntimeError(f"IPR {ident} has no roof/ground outline")
            result[name].append((ident, converted))
            outlines[name].extend(plans)
    for name, found in result.items():
        if not found:
            raise RuntimeError(f"no IPR LOD3 building overlaps {name}")
        print(f"{name}: IPR " + ", ".join(ident for ident, _ in found), flush=True)
    # The IPR shell is very slightly inside the cadastral line.  A 40 cm buffer
    # hides every ordinary stock roof triangle while keeping genuine courtyards
    # as holes in the custom-landmark cutout.
    shapes = {name: union_all(parts).buffer(0.4, join_style="mitre") for name, parts in outlines.items()}
    return result, shapes


def decorate_plane(plane, floors, primary, accent):
    """Cut windows in real CityGML wall planes, preserving their profile and holes."""
    if abs(plane.normal[2]) > 0.24:
        return
    x0, y0, x1, y1 = plane.shape.bounds
    width, height = x1 - x0, y1 - y0
    if width < 2.7 or height < 3.1:
        return
    if primary and accent == "insurance":
        insurance_front(plane, x0, y0, x1, y1)
        return
    if primary and accent == "schier":
        schier_front(plane, x0, y0, x1, y1)
        return
    count = max(1, min(8, int(width / 2.25)))
    first = y0 + 0.38
    # CityGML plane height is the authority: a tall façade must gain extra rows,
    # not leave an unwindowed slab above a hard-coded four-storey band.
    floors = max(floors, min(8, round((y1 - first - 0.25) / 3.35)))
    level = (y1 - first - 0.25) / floors
    for floor in range(floors):
        base = first + floor * level
        if base + 1.35 > y1:
            break
        for bay in range(count):
            cx = x0 + width * (bay + 0.5) / count
            w = min(width / count * 0.61, 1.34)
            h = min(level * 0.66, 1.92)
            if primary and floor == 0 and bay == count // 2 and width > 7:
                plane.opening(
                    cx,
                    y0 + 0.12,
                    min(2.15, width / count * 0.78),
                    min(2.65, level * 0.94),
                    style="round",
                    infill="door",
                    trim="trim",
                    force=False,
                )
            else:
                plane.opening(cx, base, w, h, style="square", infill="glass", trim="trim", force=False)
    if primary and accent == "oriel" and width > 8:
        # Schier House's conspicuous stepped bay: a three-course limestone
        # surround projects from the genuine CityGML wall, with deep cut sash
        # openings behind it rather than a flat painted rectangle.
        cx, w = (x0 + x1) / 2, min(2.55, width * 0.22)
        for base in (y0 + height * 0.30, y0 + height * 0.51):
            plane.ledge(cx, base, w, 0.28, 0.24, "trim")
            plane.opening(
                cx, base + 0.31, w * 0.70, min(1.75, height * 0.22), infill="glass", trim="trim", force=False
            )


def schier_front(plane, x0, y0, x1, y1):
    """Schier House: a rigorously layered façade, not a repeated flat grid."""
    width, height = x1 - x0, y1 - y0
    cx = (x0 + x1) / 2
    levels = max(4, min(6, round((height - 0.8) / 3.2)))
    step = (height - 0.8) / levels
    # Deep projected belt courses give the long ochre face a readable scale.
    for level in range(1, levels + 1):
        plane.ledge(cx, y0 + 0.8 + level * step - 0.14, width * 0.98, 0.16, 0.18, "trim")
    # Alternating quoins stitch the facade corners into the limestone base.
    for level in range(levels * 2):
        z = y0 + 0.22 + level * step / 2
        h = min(step * 0.39, y1 - z - 0.05)
        shift = 0.10 if level % 2 else 0
        for side in (x0 + 0.20 + shift, x1 - 0.60 - shift):
            plane.relief(
                np.array([(side, z), (side + 0.40, z), (side + 0.40, z + h), (side, z + h)]),
                0.14,
                "sandstone",
            )
    # Three pilaster axes frame the central stacked bay. Capitals are tiered
    # projections rather than a texture painted over the CityGML wall.
    for px in (x0 + width * 0.18, cx, x1 - width * 0.18):
        plane.relief(
            np.array(
                [
                    (px - 0.15, y0 + 0.75),
                    (px + 0.15, y0 + 0.75),
                    (px + 0.15, y1 - 0.55),
                    (px - 0.15, y1 - 0.55),
                ]
            ),
            0.19,
            "trim",
        )
        for rise, spread in ((0.00, 0.34), (0.14, 0.47), (0.29, 0.38)):
            plane.relief(
                np.array(
                    [
                        (px - spread, y1 - 0.55 + rise),
                        (px + spread, y1 - 0.55 + rise),
                        (px + spread, y1 - 0.48 + rise),
                        (px - spread, y1 - 0.48 + rise),
                    ]
                ),
                0.25,
                "trim",
            )
    for row in range(levels):
        base = y0 + 0.28 + row * step
        bays = 5 if row < levels - 1 else 7
        for bay in range(bays):
            bx = x0 + width * (bay + 0.5) / bays
            central = bay == bays // 2
            w = min(width / bays * (0.58 if central else 0.50), 1.85)
            h = min(step * 0.66, 2.25)
            if row == 0 and central:
                plane.opening(
                    bx,
                    base + 0.05,
                    min(2.25, width * 0.14),
                    min(2.85, step * 0.88),
                    style="round",
                    infill="door",
                    trim="trim",
                    force=False,
                )
            else:
                plane.opening(bx, base + step * 0.18, w, h, infill="glass", trim="trim", force=False)
                if row in (1, levels - 1):
                    peak = base + step * 0.18 + h + 0.34
                    plane.relief(
                        np.array([(bx - w * 0.66, peak - 0.22), (bx + w * 0.66, peak - 0.22), (bx, peak)]),
                        0.17,
                        "trim",
                    )


def insurance_front(plane, x0, y0, x1, y1):
    """The Polivka insurance façade: broad portal, grouped bays and relief bands."""
    width, height = x1 - x0, y1 - y0
    cx = (x0 + x1) / 2
    # Rusticated ground floor: portal in the middle and broad shop/office arches.
    base = y0 + 0.16
    portal_w = min(3.4, width * 0.16)
    plane.opening(
        cx, base, portal_w, min(3.25, height * 0.18), style="round", infill="door", trim="trim", force=False
    )
    for dx in (-width * 0.29, width * 0.29):
        plane.opening(
            cx + dx,
            base + 0.05,
            min(2.45, width * 0.12),
            min(2.8, height * 0.16),
            style="round",
            infill="glass",
            trim="trim",
            force=False,
        )
    plane.ledge(cx, base + min(3.45, height * 0.20), width * 0.91, 0.22, 0.18, "plinth")
    # A small adapted Commons crop lives only in this framed cartouche. The
    # portal itself and every window remain genuinely cut, recessed mesh.
    cz = base + min(3.72, height * 0.22)
    cartouche = Polygon([(cx - 0.78, cz), (cx + 0.78, cz), (cx + 0.78, cz + 1.15), (cx - 0.78, cz + 1.15)])
    plane.relief(
        np.array(
            [(cx - 0.93, cz - 0.10), (cx + 0.93, cz - 0.10), (cx + 0.93, cz + 1.30), (cx - 0.93, cz + 1.30)]
        ),
        0.28,
        "trim",
    )
    plane.fill(cartouche, "cartouche", 0.30, uvbox=(cx - 0.78, cz, 1.56, 1.15))

    # Four differentiated upper rows, aligned to the actual CityGML eave rather
    # than a guessed floor cap. The large centre triplet reads as the glazed bay.
    upper0 = base + min(3.7, height * 0.22)
    storeys = max(3, min(5, round((y1 - upper0 - 0.35) / 3.25)))
    step = (y1 - upper0 - 0.24) / storeys
    for row in range(storeys):
        z = upper0 + row * step
        bays = 5 if row < storeys - 1 else 7
        for bay in range(bays):
            bx = x0 + width * (bay + 0.5) / bays
            is_centre = abs(bay - (bays - 1) / 2) < 0.6
            w = min(width / bays * (0.70 if is_centre else 0.59), 2.15)
            h = min(step * (0.74 if row < storeys - 1 else 0.61), 2.35)
            plane.opening(bx, z + step * 0.13, w, h, style="square", infill="glass", trim="trim", force=False)
            if row in (1, storeys - 1):
                # Triangular pediments and keystones are geometry, not a façade decal.
                peak = z + step * 0.13 + h + min(0.42, step * 0.15)
                plane.relief(
                    np.array([(bx - w * 0.62, peak - 0.30), (bx + w * 0.62, peak - 0.30), (bx, peak)]),
                    0.16,
                    "trim",
                )
    # Stylised relief statues either side of the central cartouche match the
    # paired sculptural verticals in the photographed Polivka façade.
    for dx in (-width * 0.18, width * 0.18):
        sx, sy = cx + dx, upper0 + step * 1.42
        outline = np.array(
            [
                (sx - 0.18, sy),
                (sx + 0.18, sy),
                (sx + 0.12, sy + 0.72),
                (sx + 0.26, sy + 0.98),
                (sx, sy + 1.30),
                (sx - 0.26, sy + 0.98),
                (sx - 0.12, sy + 0.72),
            ]
        )
        plane.relief(outline, 0.24, "sandstone")
    plane.ledge(cx, y1 - 0.52, width * 0.94, 0.28, 0.20, "trim")


def main_facade(survey):
    """Choose the broad exterior wall aimed at the open square, never a short OSM edge."""
    square = np.array([-3215.0, 3070.0])
    best = (float("-inf"), None)
    for ident, faces in survey:
        for index, (kind, ring, _) in enumerate(faces):
            if kind != 0 or len(ring) < 3:
                continue
            normal = np.cross(ring[1] - ring[0], ring[2] - ring[0])
            length = np.linalg.norm(normal)
            if length < 1e-5:
                continue
            normal /= length
            if abs(normal[2]) > 0.24:
                continue
            centre = ring.mean(axis=0)
            direction = square - centre[:2]
            direction /= np.linalg.norm(direction) or 1
            facing = max(0.0, float(normal[:2] @ direction))
            span = max(np.linalg.norm(a[:2] - b[:2]) for a in ring for b in ring)
            height = np.ptp(ring[:, 2])
            score = facing * span * height
            if span > 6 and height > 4 and score > best[0]:
                best = (score, (ident, index))
    if best[1] is None:
        raise RuntimeError("no broad square-facing CityGML wall")
    return best[1]


def model(name, origin, survey, elevation):
    spec = TARGETS[name]
    m = Building(atlas())
    primary = main_facade(survey)
    print(f"{name}: main CityGML facade {primary[0]} wall {primary[1]}", flush=True)
    for ident, faces in survey:
        for index, (kind, outer, holes) in enumerate(faces):
            local = outer.copy()
            local[:, :2] -= origin
            local[:, 2] -= elevation
            local_holes = []
            for hole in holes:
                h = hole.copy()
                h[:, :2] -= origin
                h[:, 2] -= elevation
                local_holes.append(h)
            plane = Plane(m, local, local_holes)
            if kind == 1:
                plane.finish(spec["roof_colour"])
            elif kind == 0:
                decorate_plane(plane, spec["floors"], (ident, index) == primary, spec["accent"])
                plane.finish(spec["colour"])
    return m


def geo(point):
    return Transformer.from_crs(square_crs(), 4326, always_xy=True).transform(*point)


def polygon_data(shape, origin):
    """CustomLandmark schema: polygons -> polygon -> ring -> [x, y]."""
    result = []
    for part in get_parts(shape):
        if part.geom_type != "Polygon" or part.area < 0.05:
            continue
        rings = [part.exterior, *part.interiors]
        result.append(
            [
                [
                    [round(float(x - origin[0]), 2), round(float(y - origin[1]), 2)]
                    for x, y in ring.coords[:-1]
                ]
                for ring in rings
            ]
        )
    return result


def build(names):
    surveys, outlines = survey_faces()
    elevations = {
        name: round(
            min(
                point[2]
                for _, faces in surveys[name]
                for _, ring, holes in faces
                for point in [*ring, *[p for h in holes for p in h]]
            ),
            3,
        )
        for name in TARGETS
    }
    placements = []
    for name in names:
        spec = TARGETS[name]
        source_ring = ring_for(spec["id"])
        origin = source_ring.mean(axis=0)
        out = ROOT / f"public/old-town-square/{name}.glb"
        model(name, origin, surveys[name], elevations[name]).save(
            out,
            spec["title"],
            "CC BY 4.0. Base roof and facade geometry: IPR Praha 3D model budov (CityGML LOD3); "
            "mapped cutout: OpenStreetMap; authored openings and relief: Streets of Prague. "
            "Sources: assets/old-town-square/north/SOURCES.md",
        )
        placements.append(
            {
                "name": name,
                "origin": [round(v, 9) for v in geo(origin)],
                "axis": [round(v, 9) for v in geo(origin + np.array([25.0, 0.0]))],
                "elevation": elevations[name],
                "polygons": polygon_data(outlines[name], origin),
            }
        )
    # Preserve all entries when rebuilding one model, so a narrow rebuild cannot
    # accidentally make the sibling north-frontage models vanish from placement.
    all_placements = []
    for name in TARGETS:
        ring = ring_for(TARGETS[name]["id"])
        origin = ring.mean(axis=0)
        existing = next((p for p in placements if p["name"] == name), None)
        all_placements.append(
            existing
            or {
                "name": name,
                "origin": [round(v, 9) for v in geo(origin)],
                "axis": [round(v, 9) for v in geo(origin + np.array([25.0, 0.0]))],
                "elevation": elevations[name],
                "polygons": polygon_data(outlines[name], origin),
            }
        )
    (HERE / "placement.json").write_text(json.dumps(all_placements, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="*", choices=TARGETS, help="models to rebuild (default: all)")
    build(parser.parse_args().names or list(TARGETS))
