"""Build the four square-facing houses on the east side of Staromestske namesti.

The footprints come directly from the generated Prague OSM tile.  The model is
authored in the same projected metres as that tile, then each GLB gets a small
local coordinate system and a matching customLandmark placement record.
"""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from pyproj import Transformer
from shapely import union_all
from shapely.geometry import Polygon

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "assets/old-town-square"))
sys.path.insert(0, str(ROOT / "assets/prague-castle"))
sys.path.insert(0, str(ROOT / "pipeline"))
import square_fronts
from craft import Atlas, Building, square_crs, survey_buildings
from ipr_buildings import krovak_to_local
from masonry import Plane, arch
from materials import SCALE

TILE = ROOT / "public/data/praha_now/tiles/56_64.json"
OUT = ROOT / "public/old-town-square"

# In order from Dlouha to Celetna.  The lower surrounding buildings are kept
# out: their primary frontages are on the south side of the square or side
# streets, rather than this named east run.
SITES = (
    ("east-kinsky", "Palac Kinskych", "relation/127987", "kinsky", 19.4),
    ("east-stone-bell", "Dum U kamenneho zvonu", "relation/10437481", "bell", 17.8),
    ("east-tyn-school", "Tynska skola", "way/30825032", "school", 16.1),
    ("east-white-unicorn", "Dum U Bileho jednorožce", "way/30825030", "unicorn", 19.4),
)

COLOURS = {
    "pink": (206, 158, 136),
    "cream": (224, 211, 180),
    "gothic": (139, 132, 116),
    "ochre": (204, 178, 132),
    "white": (221, 215, 197),
    "terracotta": (150, 73, 54),
    "slate": (72, 78, 83),
    "lead": (102, 106, 105),
    "shadow": (49, 53, 54),
    "glass": (66, 91, 101),
    "frame": (188, 178, 154),
    "gold": (208, 166, 74),
    "mural": (183, 129, 106),
    "green": (91, 116, 97),
}


def patterned(size=96):
    """Small crisp materials rather than a photo draped across an elevation."""
    images = {}
    rng = np.random.default_rng(605)
    for name, colour in COLOURS.items():
        noise = rng.normal(0, 3, (size, size, 1))
        images[name] = Image.fromarray(np.uint8(np.clip(np.array(colour) + noise, 0, 255)))
    roof = np.array(images["terracotta"])
    roof[::12, :, :] = np.clip(roof[::12, :, :] - 27, 0, 255)
    roof[:, ::16, :] = np.clip(roof[:, ::16, :] - 17, 0, 255)
    images["terracotta"] = Image.fromarray(roof)
    slate = np.array(images["slate"])
    slate[::12, :, :] = np.clip(slate[::12, :, :] + 18, 0, 255)
    images["slate"] = Image.fromarray(slate)
    im = Image.new("RGB", (96, 144), (201, 194, 172))
    draw = ImageDraw.Draw(im)
    for i in range(2):
        for j in range(3):
            c = int(rng.integers(-7, 7)) + 12 * (2 - j)
            draw.rectangle((4 + 47 * i, 4 + 47 * j, 45 + 47 * i, 45 + 47 * j), fill=(59 + c, 71 + c, 78 + c))
    images["palace-sash"] = im
    im = Image.new("RGB", (96, 144), (82, 64, 48))
    draw = ImageDraw.Draw(im)
    for i in range(2):
        for j in range(3):
            draw.rectangle((i * 48 + 3, j * 48 + 4, i * 48 + 45, j * 48 + 44), outline=(125, 98, 68), width=3)
    images["palace-oak"] = im
    for key in ["rococo-head", "tympanum", "assumption"]:
        images[key] = Image.open(HERE / (key + ".webp")).convert("RGB")
    images["palace-lime"] = Image.new("RGB", (48, 48), (227, 208, 175))
    stone = Image.open(HERE.parent / "clock-ashlar.webp").convert("L")
    images["bell-masonry"] = Image.merge(
        "RGB",
        (
            stone.point(lambda v: v * 0.91 + 6),
            stone.point(lambda v: v * 0.80 + 13),
            stone.point(lambda v: v * 0.67 + 20),
        ),
    ).resize((256, 256))
    SCALE.update({"terracotta": (3.2, 3.2), "bell-masonry": (5.1, 4.65)})
    return images


def rings_for(ident):
    for building in json.loads(TILE.read_text(encoding="utf-8"))["buildings"]:
        if building["id"] == ident:
            return [np.array(r, dtype=float) for r in building["rings"]]
    raise ValueError(f"missing mapped footprint {ident}")


def face_material(style, face, kind):
    """Keep CityGML's actual slopes/roofs; only select their physical finish."""
    vertical = abs(face.normal[2]) < 0.08
    if not vertical:
        return "slate" if style == "bell" else "terracotta"
    return {"kinsky": "pink", "bell": "gothic", "school": "cream", "unicorn": "ochre"}[style]


def unicorn_front(f):
    a, z, b, h = f.shape.bounds
    count = 6
    dx = (b - a) / count
    for i in range(count):
        x = a + (i + 0.5) * dx
        if i % 2 == 0:
            hole = arch(x + dx * 0.5, z - 0.03, dx * 2 - 0.55, 4.8, "round")
            f.cuts.append(Polygon(hole))
            f.strip(hole, hole, 0, -1.85, "sandstone")
        for bottom in [z + 6.01, z + 10.06, z + 13.72]:
            f.opening(x, bottom, 1.52, 2.1, infill="palace-sash", frame=0.15)
            f.ledge(x, bottom - 0.15, 1.80, 0.16, 0.23)
    for height in [z + 5.25, z + 9.13, h - 0.40]:
        square_fronts.cornice(f, (a + b) / 2, height, b - a)


def side_glazing(face, style):
    """Keep back/side returns legible without adding false arcade entrances."""
    left, base, right, top = face.shape.bounds
    width, height = right - left, top - base
    if width < 2.4 or height < 4.0:
        return
    bays = max(1, min(5, round(width / 3.0)))
    for row in range(2):
        z = base + height * (0.25 + row * 0.32)
        for col in range(bays):
            face.opening(
                left + width * (col + 0.5) / bays,
                z,
                min(1.15, width / bays * 0.52),
                min(1.45, height * 0.20),
                infill="palace-sash",
                trim="cream",
                frame=0.10,
                depth=0.23,
            )


def survey_models(transform):
    """Register the complete surveyed buildings and their cadastral footprints."""
    source = {name: rings_for(ident) for name, _, ident, _, _ in SITES}
    footprints = {name: Polygon(rings[0], rings[1:]).buffer(0.18) for name, rings in source.items()}
    tr = krovak_to_local(square_crs())
    records = survey_buildings(["_78900", "_79642", "_79966", "_80000", "_80254"])
    entries = []
    for name, title, ident, style, _ in SITES:
        footprint = footprints[name]
        chosen = []
        ids = {
            "kinsky": ("_78900",),
            "bell": ("_79642",),
            "school": ("_79966", "_80000"),
            "unicorn": ("_80254",),
        }[style]
        # Survey-to-cadastral overlap was measured on IPR ground footprints.
        # Take every face of each matched solid: clipping individual faces was
        # what made the façade planes overlap and cut roofs away in the game.
        for bid in ids:
            for index, (kind, raw, raw_holes) in enumerate(records[bid]):
                r = np.column_stack((*tr.transform(raw[:, 0], raw[:, 1]), raw[:, 2]))
                hs = [np.column_stack((*tr.transform(h[:, 0], h[:, 1]), h[:, 2])) for h in raw_holes]
                chosen.append((kind, r, hs, bid, index))
        if not chosen:
            raise ValueError(f"No CityGML faces overlap {name}'s mapped footprint")
        # The IPR renderer hides walls by triangle centroid. Roof projections
        # and a small tolerance also cover vertical faces on a surveyed edge.
        envelopes = [footprint]
        for kind, r, hs, _, _ in chosen:
            if kind in (1, 2):
                shape = Polygon(r[:, :2], [h[:, :2] for h in hs]).buffer(0)
                if shape.area > 0.01:
                    envelopes.append(shape)
        survey_outline = union_all(envelopes).buffer(0.40, join_style="mitre").simplify(0.05)
        origin = np.array(survey_outline.centroid.coords[0])
        # CityGML carries absolute survey heights; robustly take the lowest base
        # surface, avoiding a low roof/furniture face in the selected building.
        bases = [r[:, 2].min() for kind, r, _, _, _ in chosen if kind == 2]
        if not bases:
            bases = [r[:, 2].min() for _, r, _, _, _ in chosen]
        elevation = round(float(np.median(bases)), 3)
        mesh = Building(Atlas(1024, patterned()))
        for kind, r, holes, bid, index in chosen:
            # Ground footprints select the CityGML building, but must not cap
            # its courtyards or create a solid sheet across an open arcade.
            if kind == 2:
                continue
            ring = np.column_stack((r[:, :2] - origin, r[:, 2] - elevation))
            cut_holes = [np.column_stack((h[:, :2] - origin, h[:, 2] - elevation)) for h in holes]
            shift = ring - ring[0]
            if np.linalg.norm(np.cross(shift, np.roll(shift, -1, axis=0)).sum(0)) < 0.001:
                continue
            f = Plane(mesh, ring, cut_holes)
            if f.shape.is_empty:
                continue
            vertical = abs(f.normal[2]) < 0.08
            material = face_material(style, f, kind)
            if style == "bell" and vertical:
                material = "bell-masonry"
            if style == "kinsky" and vertical:
                material = "palace-lime"
            if bid == "_78900" and index in (71, 72):
                square_fronts.palace(f, index)
            elif bid == "_79966" and index == 5:
                square_fronts.school(f)
            elif bid == "_79642" and index == 38:
                square_fronts.stone_bell(f)
            elif bid == "_80254" and index == 34:
                unicorn_front(f)
            elif vertical:
                side_glazing(f, style)
            f.finish(material)
        OUT.mkdir(parents=True, exist_ok=True)
        mesh.save(
            OUT / f"{name}.glb",
            title,
            "IPR Praha CityGML survey (CC BY 4.0); OpenStreetMap footprint (ODbL); "
            "Carved detail crops: Tadeáš Gregor (CC BY-SA 4.0); school fresco: Jiří Novák (CC BY-SA 3.0). See assets/old-town-square/east/SOURCES.md.",
        )
        components = survey_outline.geoms if survey_outline.geom_type == "MultiPolygon" else (survey_outline,)
        polygons = []
        for component in components:
            rings = []
            for ring in (component.exterior, *component.interiors):
                points = np.round(np.asarray(ring.coords[:-1]) - origin, 2)
                # Snap before filtering: an IPR pinhole can round to a one- or
                # two-point ring and is invalid to customLandmark's polygon parser.
                points = np.array(list(dict.fromkeys(map(tuple, points))))
                if len(points) >= 3 and abs(Polygon(points).area) > 0.5:
                    rings.append(points.tolist())
            if rings:
                polygons.append(rings)
        entries.append(
            {
                "name": name,
                "origin": np.round(transform.transform(*origin), 9).tolist(),
                "axis": np.round(transform.transform(*(origin + (100, 0))), 9).tolist(),
                "elevation": elevation,
                "polygons": polygons,
            }
        )
    return entries


def main():
    crs = square_crs()
    transform = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    placements = survey_models(transform)
    (HERE / "placement.json").write_text(
        json.dumps(placements, separators=(",", ":")) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
