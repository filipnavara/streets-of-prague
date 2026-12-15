"""Rebuild Prague landmark exteriors from cached IPR CityGML and their authored details."""

import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from pyproj import Transformer
from shapely import union_all
from shapely.geometry import Polygon

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for lib in ["pipeline", "assets/old-town-square", "assets/prague-castle", "assets/national-theatre"]:
    sys.path.insert(0, str(ROOT / lib))
from craft import Atlas, Building
from ipr_buildings import buildings, krovak_to_local
from masonry import Plane, polygons
from materials import SCALE
from exteriors import palace, entrance_hall, waterworks, tower, clock_tower, river_figures, tower_details
import national_technical_library
import emauzy_church
import congress_centre
import airport
import jindrisska_vez
import barrandovske_terasy
import branicky_pivovar
import jinonice
import brevnov
import troja
import vitkov
import ambrozova
import chodovska_tvrz
import dablice_observatory
import hotel
import hvezda
import hvezda_rink
import invalidovna
import kbely_hangar_vi
import stresovice_vozovna
import ludmila
import libensky_zamek
import karlin_church
import letohradek_kinskych
import veletrzni_palac
import vinohradska_trznice
import vinohradska_vodarenska_vez
import vrsovicka_vodarna
import eden_arena
import o2_arena
import rangherka
import sacred_heart
import svaty_prokop
import vysehrad
import zbraslav
import andel_karlovo
from recovery import ENTRANCES, RECOVERY_BUILDINGS

# Horizontal axes follow the façades. Origins are in the full-city tile projection.
SITES = [
    *andel_karlovo.SITES,
    *(entry.site for entry in RECOVERY_BUILDINGS),
    ("zizkov", "Žižkov Television Tower", "6-2", [95923], (-1034.965, 2378.725), 0, 253.706),
    ("prumyslovy-palac", "Průmyslový palác", "6-0", [45845, 46428], (-2557.55, 5219.87), 24.093, 190.604),
    ("podolska-vodarna", "Podolská vodárna", "7-3", [136116, 133575], (-3277.10, -349.57), 79.856, 193.463),
    branicky_pivovar.SITE,
    vysehrad.SITE,
    zbraslav.SITE,
    jinonice.SITE,
    chodovska_tvrz.SITE,
    dablice_observatory.SITE,
    troja.SITE,
    vitkov.SITE,
    rangherka.SITE,
    hotel.SITE,
    sacred_heart.SITE,
    svaty_prokop.SITE,
    ambrozova.SITE,
    invalidovna.SITE,
    kbely_hangar_vi.SITE,
    stresovice_vozovna.SITE,
    hvezda.SITE,
    hvezda_rink.SITE,
    ludmila.SITE,
    libensky_zamek.SITE,
    karlin_church.SITE,
    letohradek_kinskych.SITE,
    brevnov.SITE,
    veletrzni_palac.SITE,
    vinohradska_trznice.SITE,
    vinohradska_vodarenska_vez.SITE,
]
DESIGNS = {module.SITE[0]: module for module in (chodovska_tvrz, hotel, sacred_heart, ambrozova, hvezda, ludmila)}
DESIGNS.update({entry.name: entry for entry in RECOVERY_BUILDINGS})
DESIGNS.update({site[0]: andel_karlovo for site in andel_karlovo.SITES})
DESIGNS[branicky_pivovar.SITE[0]] = branicky_pivovar
DESIGNS[hvezda_rink.SITE[0]] = hvezda_rink
DESIGNS[invalidovna.SITE[0]] = invalidovna
DESIGNS[libensky_zamek.SITE[0]] = libensky_zamek
DESIGNS[karlin_church.SITE[0]] = karlin_church
DESIGNS[letohradek_kinskych.SITE[0]] = letohradek_kinskych
DESIGNS[kbely_hangar_vi.SITE[0]] = kbely_hangar_vi
DESIGNS[stresovice_vozovna.SITE[0]] = stresovice_vozovna
DESIGNS[dablice_observatory.SITE[0]] = dablice_observatory
DESIGNS[vysehrad.SITE[0]] = vysehrad
DESIGNS[zbraslav.SITE[0]] = zbraslav
DESIGNS[svaty_prokop.SITE[0]] = svaty_prokop
DESIGNS[troja.SITE[0]] = troja
DESIGNS[jinonice.SITE[0]] = jinonice
DESIGNS[brevnov.SITE[0]] = brevnov
DESIGNS[vitkov.SITE[0]] = vitkov
DESIGNS[rangherka.SITE[0]] = rangherka
DESIGNS[veletrzni_palac.SITE[0]] = veletrzni_palac
DESIGNS[vinohradska_trznice.SITE[0]] = vinohradska_trznice
DESIGNS[vinohradska_vodarenska_vez.SITE[0]] = vinohradska_vodarenska_vez
PALETTE = {
    "ivory-stone": (223, 215, 196),
    "trim": (234, 224, 199),
    "sandstone": (158, 150, 131),
    "ochre": (207, 183, 135),
    "metal": (126, 151, 139),
    "tin": (151, 156, 153),
    "patina": (94, 126, 112),
    "gold": (202, 164, 88),
    "white-metal": (201, 202, 202),
    "shadow": (61, 68, 71),
    "carbon": (54, 51, 52),
    "bronze": (125, 114, 94),
    "plinth": (163, 159, 151),
    "roof": (134, 139, 139),
    "crown-red": (124, 57, 48),
}


def atlas():
    # Individual glazing units, with the fine leadwork below mesh resolution.
    images = {}
    for key, cols, rows, frame in [
        ("sash", 4, 10, (193, 195, 183)),
        ("hall-glass", 5, 6, (153, 158, 143)),
        ("pod-glass", 1, 1, (74, 83, 87)),
        ("amber", 5, 7, (117, 106, 77)),
    ]:
        w, h = 100, 144
        im = Image.new("RGB", (w, h))
        draw = ImageDraw.Draw(im)
        for j in range(rows):
            for i in range(cols):
                light = 12 * math.sin(0.7 * i + j * 0.32) + 10 * (1 - j / rows)
                color = (153, 135, 85) if key == "amber" else (87, 107, 118)
                draw.rectangle(
                    (i * w / cols, j * h / rows, (i + 1) * w / cols, (j + 1) * h / rows),
                    fill=tuple(int(c + light) for c in color),
                    outline=frame,
                    width=2,
                )
        images[key] = im
    for key, base in [("zinc-seams", (148, 153, 151)), ("copper-seams", (108, 139, 125))]:
        size = 96
        noise = np.random.default_rng(42).normal(0, 1.8, (size, size, 1))
        grain = np.zeros((size, size, 1))
        grain[:, ::24] = -21
        grain[:, 1::24] = 13
        grain[0, :24] -= 13
        grain[48, 24:48] -= 13
        grain[24, 48:72] -= 13
        grain[72, 72:] -= 13
        images[key] = Image.fromarray(np.uint8(np.clip(base + grain + noise, 0, 255)))
        SCALE[key] = (3.4, 5.2)
    im = Image.new("RGB", (128, 128), (175, 193, 184))
    draw = ImageDraw.Draw(im)
    draw.ellipse((4, 4, 124, 124), outline=(153, 117, 62), width=7)
    for i in range(60):
        a = i * math.tau / 60
        r = 43 if i % 5 == 0 else 51
        draw.line(
            [(64 + r * math.sin(a), 64 - r * math.cos(a)), (64 + 55 * math.sin(a), 64 - 55 * math.cos(a))],
            fill=(45, 50, 49),
            width=4 if i % 5 == 0 else 1,
        )
    draw.line([(43, 48), (64, 64), (89, 39)], fill=(37, 43, 41), width=5)
    images["dial"] = im
    return Atlas(512, images, PALETTE)


def build(site, textures, crs):
    name, title, sheet, ids, centre, angle, elevation = site
    design = DESIGNS.get(name)
    mesh = Building(textures)
    tr = krovak_to_local(crs)
    geo = Transformer.from_crs(crs, 4326, always_xy=True)
    ca, sa = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    axes = np.array([[ca, -sa], [sa, ca]])
    projected = []
    found = set()

    def local(points):
        xy = np.column_stack(tr.transform(*points[:, :2].T))
        return np.column_stack(((xy - centre) @ axes, points[:, 2] - elevation))

    block = getattr(design, "SHEET_BLOCK", "Prah")
    for bid, faces in buildings(ROOT / f"pipeline/.cache/ipr/BD3_{block}_{sheet}.gml"):
        if bid is None:  # Prah_7-2 also includes buildings without a gml:id.
            continue
        ident = int(bid.lstrip("_"))
        if ident not in ids:
            continue
        found.add(ident)
        for index, (kind, ring, holes) in enumerate(faces):
            ring = local(ring)
            holes = [local(h) for h in holes]
            footprint = Polygon(ring[:, :2], [h[:, :2] for h in holes]).buffer(0)
            if footprint.area > 0.005:
                projected.append(footprint)
            if kind == 2 and (name != "zizkov" or ring[:, 2].mean() < 5):
                continue
            if np.linalg.norm(np.cross(ring, np.roll(ring, -1, axis=0)).sum(0)) < 0.0001:
                continue
            face = Plane(mesh, ring, holes)
            if face.shape.is_empty:
                continue
            if design:
                design.decorate(face, index, kind, ring, ident)
            elif name == "zizkov":
                tower(face, index, kind, ring)
            elif ident == 46428:
                entrance_hall(face, kind, ring)
            elif name == "prumyslovy-palac":
                palace(face, index, kind, ring)
            else:
                waterworks(face, kind, ring)
    if found != set(ids):
        raise ValueError(f"{title} missing survey records {set(ids) - found}")
    extras = None
    if design:
        extras = design.finish(mesh)
        if extras:
            floor = extras["walkingFloor"]
            projected.extend(Polygon(rings[0], rings[1:]) for rings in floor["pavement"] + floor["walls"])
    elif name == "zizkov":
        tower_details(mesh)
    elif name == "prumyslovy-palac":
        clock_tower(mesh)
    else:
        river_figures(mesh)
    out = ROOT / "public/city-landmarks"
    out.mkdir(exist_ok=True)
    mesh.save(
        out / f"{name}.glb",
        title,
        getattr(design, "COPYRIGHT", "Survey © IPR Praha, CC BY 4.0. Custom exterior: Streets of Prague."),
        extent=240,
        extras=extras,
    )
    outline = union_all(projected).buffer(0.48, join_style="mitre").simplify(0.10)
    return dict(
        **({"exitHeading": (90 - design.outward) % 360} if design in ENTRANCES else {}),
        name=name,
        origin=np.round(geo.transform(*centre), 9).tolist(),
        axis=np.round(geo.transform(*(centre + 100 * axes[:, 0])), 9).tolist(),
        elevation=elevation,
        polygons=[
            [np.round(r.coords[:-1], 2).tolist() for r in (p.exterior, *p.interiors) if Polygon(r).area > 0.5]
            for p in polygons(outline)
        ],
    )


if __name__ == "__main__":
    index = json.loads((ROOT / "public/data/praha_now/index.json").read_text(encoding="utf-8"))
    w, s, e, n = index["bbox_wgs84"]
    crs = f"+proj=tmerc +lat_0={(s + n) / 2} +lon_0={(w + e) / 2} +ellps=WGS84 +units=m"
    if sys.argv[1:] == ["--recovery"]:
        path = HERE / "placement.json"
        existing = {s["name"]: s for s in json.loads(path.read_text())}
        for entry in RECOVERY_BUILDINGS:
            existing[entry.name] = build(entry.site, entry.textures(), crs)
        path.write_text(json.dumps(list(existing.values()), separators=(",", ":")) + "\n")
        sys.exit()
    textures = atlas()
    sites = []
    for site in SITES:
        design = DESIGNS.get(site[0])
        sites.append(build(site, design.textures() if design else textures, crs))
    sites.append(vrsovicka_vodarna.build(crs))
    sites.append(eden_arena.build(crs))
    sites.append(o2_arena.build(crs))
    sites.append(national_technical_library.build(crs))
    sites.append(barrandovske_terasy.build(crs))
    sites.append(emauzy_church.build(crs))
    sites.append(congress_centre.build(crs))
    sites.extend(airport.build(crs))
    sites.append(jindrisska_vez.build(crs))
    (HERE / "placement.json").write_text(json.dumps(sites, separators=(",", ":")) + "\n", encoding="utf-8")
