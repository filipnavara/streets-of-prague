"""National Memorial on Vítkov. +X runs from the horse towards the round east end."""

from itertools import pairwise

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter
from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient

from craft import Atlas, at, edges, rod
from masonry import Plane
from materials import SCALE
from vitkov_rider import zizka

SITE = (
    "vitkov",
    "Národní památník na Vítkově",
    "6-1",
    [82507, 82623],
    (-1178.53917, 3197.26961),
    13.81759,
    262.0,
)
COPYRIGHT = "CityGML © IPR Praha, CC BY 4.0. Plinth footprint © OpenStreetMap contributors. Authored exterior and statuary: Streets of Prague."
STONE = "vitkov-granite"
DECK = 5.12
# The straight flanks join the surveyed arc at the western end of the tribune.
NOSE = [
    (-3.4, 5.67),
    (-5.0, 5.30),
    (-6.2, 4.80),
    (-7.0, 4.30),
    (-7.8, 3.50),
    (-8.40, 2.20),
    (-8.75, 0.80),
    (-8.75, -2.10),
    (-8.20, -3.40),
    (-7.20, -4.60),
    (-6.40, -5.20),
    (-5.40, -5.60),
    (-4, -5.80),
]
INNER = 5.70
OUTER = 12.72
START, END, TREADS = -3.2, 10.1, 45
PASSAGE = (14.0, 20.7)
PLINTH = box(-4.3, -2.3, 4.3, 2.3)
LANDING = orient(
    Polygon([*NOSE, (END, -INNER), (END, -OUTER), (25.2, -OUTER), (25.2, OUTER), (END, OUTER), (END, INNER)]),
    1,
)


def textures():
    # Speckles sit within large jointed granite slabs. Subtle variations in the
    # cut stones remain visible from a distance without painting light onto them.
    rng = np.random.default_rng(1932)
    images = {}
    for key, base, size, rows, cols in [
        (STONE, (178, 172, 160), 192, 4, 3),
        ("vitkov-flags", (166, 164, 155), 128, 4, 4),
        ("vitkov-chequer", (162, 160, 151), 128, 4, 4),
    ]:
        y, x = np.indices((size, size))
        variation = rng.normal(0, 4.0, (size, size))
        variation += 80 * gaussian_filter(rng.normal(size=(size, size)), 4, mode="wrap")
        row = y * rows // size
        stagger = (row % 2) * size // (cols * 2) if key != "vitkov-chequer" else 0
        col = ((x + stagger) * cols // size) % cols
        variation += rng.normal(0, 3.8, (rows, cols))[row, col]
        if key == "vitkov-chequer":
            variation += np.where((row + col) % 2 == 0, 24, -29)
        seam = ((x + stagger) * cols % size < cols) | (y * rows % size < rows)
        variation[seam] -= 29
        images[key] = Image.fromarray(np.uint8(np.clip(base + variation[:, :, None], 0, 255)))
    SCALE.update({STONE: (5.7, 3.2), "vitkov-flags": (4.4, 3.6), "vitkov-chequer": (4.0, 4.0)})
    for key, color, cols, rows in [
        ("glass", (71, 87, 89), 3, 9),
        ("grille", (66, 70, 65), 3, 5),
        ("skylight", (101, 127, 132), 4, 2),
        ("doors", (87, 83, 70), 4, 5),
    ]:
        w, h = 64, 96
        im = Image.new("RGB", (w, h), color)
        d = ImageDraw.Draw(im)
        for j in range(rows):
            for i in range(cols):
                light = int(5 * np.cos(i * 1.3 + j * 0.56) + 7 * (1 - j / rows))
                x0, y0, x1, y1 = (
                    i * w // cols,
                    j * h // rows,
                    (i + 1) * w // cols - 1,
                    (j + 1) * h // rows - 1,
                )
                d.rectangle(
                    (x0, y0, x1, y1), fill=tuple(v + light for v in color), outline=(125, 125, 114), width=2
                )
                if key == "doors":
                    d.rectangle((x0 + 3, y0 + 3, x1 - 3, y1 - 3), outline=(103, 99, 81))
        images[key] = im
    return Atlas(
        512,
        images,
        {
            "sandstone": (148, 145, 136),
            "trim": (181, 177, 166),
            "coping": (157, 157, 150),
            "roof": (120, 126, 126),
            "shadow": (57, 61, 60),
            "bronze": (59, 69, 66),
            "edge": (83, 89, 80),
            "hair": (44, 53, 53),
            "cloth": (61, 74, 68),
        },
    )


def decorate(f, index, kind, ring, ident):
    # The survey envelope of the terrace has no pedestal, passage or treads.
    # Reconstruct that solid as a whole in finish(), retaining its surveyed outline.
    if ident == 82623 or 103 <= index <= 108:
        return
    lo, z0, hi, top = f.shape.bounds
    mid, width = (lo + hi) / 2, hi - lo
    if kind == 1:
        if index in (46, 47):
            # Long shallow strip of roof glazing, with glazing bars over the joints.
            long = sorted(ring.tolist(), key=lambda p: p[0])
            a, b = sorted(long[:2], key=lambda p: p[1])
            d, c = sorted(long[2:], key=lambda p: p[1])
            a, b, c, d = map(np.array, (a, b, c, d))
            for u, v in pairwise(np.linspace(0, 1, 25)):
                panel = [a + u * (d - a), a + v * (d - a), b + v * (c - b), b + u * (c - b)]
                f.mesh.face(panel, "skylight")
                rod(f.mesh, panel[0], panel[-1], 0.046, "roof", 5)
        else:
            f.finish("vitkov-flags" if index in (28, 132, 126) else "roof")
        return
    # Two tall flanks have square stone piers and deep narrow bays; light
    # enters the columbarium through small grids beneath the tall stone panels.
    if index in (14, 23):
        for x in np.linspace(lo + 5.25, hi - 5.25, 7):
            f.opening(x, 1.05, 2.0, 3.85, infill="glass", trim="trim", depth=0.32, frame=0.095)
            f.opening(x, 6.20, 2.60, 2.16, infill="grille", trim="trim", depth=0.31, frame=0.12)
            for edge in (-1, 1):
                f.ledge(x + edge * 1.76, 0.10, 0.46, top - 0.10, 0.35, "trim")
            f.ledge(x, top - 0.31, 3.93, 0.31, 0.36, "coping")
    elif index in (13, 24):
        f.opening(mid, 13.4, 2.05, 3.3, infill="grille", trim="trim", depth=0.21)
    elif index in (114, 122):
        for x in np.linspace(lo + 2.35, hi - 2.5, 8):
            f.opening(x, 2.25, 0.84, 1.30, infill="grille", trim="trim", frame=0.07, depth=0.22)
    elif index == 130:
        f.opening(mid, DECK - 0.05, width - 0.94, 4.4, infill="doors", trim="coping", frame=0.21, depth=0.56)
        f.ledge(mid, DECK + 4.25, width + 0.18, 0.42, 0.49, "trim")
    elif index in (37, 38, 40, 136):
        if index == 136:
            # Slim projecting vertical fillets bound the great blind west face.
            for x in (lo + 1.22, hi - 1.22):
                f.ledge(x, z0 + 0.52, 0.30, top - z0 - 0.52, 0.19, "trim")
        else:
            for x in np.arange(lo + 7.7, hi - 1.8, 13.8):
                f.opening(x, 21.7, 0.32, 4.6, infill="shadow", trim="coping", depth=0.19, frame=0.035)
    elif index in (61, 64, 84, 95):
        for x in np.linspace(lo + 2.1, hi - 2.1, 3):
            f.opening(x, 4.6, 1.55, 2.02, infill="grille", trim="trim", depth=0.29)
    elif index in (87, 91, 93):
        f.opening(mid, 4.6, 1.00, 2.03, infill="grille", trim="trim", depth=0.22, frame=0.075)
    elif index == 127:
        f.opening(mid, 11.0, width - 1.25, 5.85, infill="glass", trim="trim", depth=0.29)
    elif index == 140:
        for x in np.linspace(lo + 1.3, hi - 1.3, 4):
            f.opening(x, 0.30, 2.1, 2.04, infill="glass", trim="trim", depth=0.21)
    f.finish(STONE)


def ring(poly):
    return np.array(orient(poly, 1).exterior.coords[:-1])


def rings(poly):
    p = orient(poly, 1)
    return [np.round(r.coords[:-1], 3).tolist() for r in (p.exterior, *p.interiors)]


def slab(mesh, poly, z0, z1, material):
    pts = ring(poly)
    for a, b in edges(pts):
        Plane(mesh, np.array([at(a, z0), at(b, z0), at(b, z1), at(a, z1)])).finish(material)
    Plane(mesh, np.array([at(p, z1) for p in pts])).finish(material)


def lion(mesh):
    # Low relief on the curved tribune: rampant forepaws, lion's mane, shield
    # and the paired tails. Face west; coordinates below are in its elevation.
    f = Plane(mesh, np.array([[-8.82, 1.8, 0.65], [-8.82, -2, 0.65], [-8.82, -2, 4.62], [-8.82, 1.8, 4.62]]))

    def relief(outline, depth):
        f.relief(f.flat([[-8.82, -u - 0.4, z] for u, z in outline]), depth, "trim")

    relief(
        [
            (-0.95, 3.42),
            (-1.36, 3.62),
            (-1.28, 3.86),
            (-0.86, 3.92),
            (-0.70, 4.13),
            (-0.35, 3.99),
            (-0.06, 4.04),
            (0.14, 3.78),
            (0.20, 3.45),
            (0.06, 3.02),
            (0.31, 2.56),
            (0.52, 2.13),
            (0.65, 1.82),
            (0.52, 1.56),
            (0.82, 1.00),
            (0.66, 0.93),
            (0.31, 1.12),
            (0.04, 1.74),
            (-0.26, 1.66),
            (-0.48, 1.31),
            (-0.80, 1.38),
            (-1.19, 1.67),
            (-1.10, 1.84),
            (-0.75, 1.71),
            (-0.50, 2.12),
            (-0.08, 2.25),
            (-0.42, 2.63),
            (-0.75, 2.55),
            (-1.23, 2.72),
            (-1.50, 2.65),
            (-1.57, 2.87),
            (-1.41, 3.01),
            (-0.89, 2.89),
            (-0.53, 3.14),
            (-0.72, 3.29),
        ],
        0.14,
    )
    relief([(-0.63, 3.16), (0.01, 3.24), (0.08, 2.74), (-0.26, 2.41), (-0.61, 2.70)], 0.21)
    for s, z in [(1, 3.88), (0.67, 4.10)]:
        spine = [
            (0.34, 2.06),
            (0.92, 2.01),
            (1.22, 2.36),
            (1.29, 2.75),
            (1.00, 3.19),
            (0.84, 3.48),
            (0.94, 3.71),
            (s, z),
        ]
        for (u, y), (v, h) in pairwise(spine):
            rod(mesh, (-9.01, -u - 0.4, y), (-9.01, -v - 0.4, h), 0.085, "trim", 8)


def finish(mesh):
    # The portal under the checkerboard landing runs from north to south.
    walls = []
    left, right = PASSAGE
    for part in (
        LANDING.intersection(box(-12, -16, left, 16)),
        LANDING.intersection(box(right, -16, 26, 16)),
    ):
        slab(mesh, part, -0.78, DECK - 0.69, STONE)
        walls.append(rings(part))
    slab(mesh, LANDING, DECK - 0.69, DECK, STONE)
    # Pave with a border of plain flags and a checkerboard field at the front door.
    floor = Plane(mesh, np.array([at(p, DECK + 0.016) for p in ring(LANDING)]))
    checker = box(10.85, -11.80, 24.38, 11.80)
    zone = Polygon(floor.flat(np.array([at(p, DECK + 0.016) for p in ring(checker)])))
    floor.textured(floor.shape.intersection(zone), "vitkov-chequer")
    floor.cuts.append(zone)
    floor.finish("vitkov-flags")
    # Soffit, reveal and side entrance lights retain a sightline through the building.
    mesh.face(
        [
            (left, -OUTER, DECK - 0.69),
            (left, OUTER, DECK - 0.69),
            (right, OUTER, DECK - 0.69),
            (right, -OUTER, DECK - 0.69),
        ],
        "coping",
    )
    for sign in (-1, 1):
        for x in (left + 0.4, right - 0.4):
            mesh.box(x - 0.08, sign * 12.2 - 0.09, x + 0.08, sign * 12.2 + 0.09, -0.4, DECK - 0.69, "coping")
        mesh.box(END, sign * OUTER - 0.15, 25.15, sign * OUTER + 0.15, DECK, DECK + 0.67, "trim")
    flights = []
    for sign in (-1, 1):
        y0, y1 = sorted((sign * INNER, sign * OUTER))
        flights.append(box(START, y0, END, y1))
        tread = (END - START) / TREADS
        for i in range(TREADS):
            x = START + tread * i
            z = DECK * (i + 1) / TREADS
            mesh.box(x, y0, x + tread, y1, -0.38, z, "coping")
            mesh.box(x - 0.014, y0, x + 0.056, y1, z - 0.029, z + 0.009, "trim")
        # Ascending stone cheeks run along the outside of each flight.
        cy = sign * OUTER
        z0, z1 = 0.65, DECK + 0.67
        low, high = cy - 0.16, cy + 0.16
        mesh.face([(START, low, z0), (END, low, z1), (END, high, z1), (START, high, z0)], "coping")
        for y, winding in ((low, 1), (high, -1)):
            pts = [(START, y, -0.4), (END, y, -0.4), (END, y, z1), (START, y, z0)]
            mesh.face(pts[::winding], "trim")
        walls.append(rings(box(START + 1, y0, END, y1)))
    # Slab and columns, rather than the survey's solid box across the south path.
    canopy = box(79.2, -26.88, 89.22, -12.95)
    # The full-city OSM roof runs to x=89.55. Clear both ends beyond the
    # last collision cell while retaining the hall wall behind the portico.
    canopy_path = box(78.2, -27.15, 90.22, -12.95)
    slab(mesh, canopy, 4.64, 5.29, STONE)
    mesh.face([at(p, 4.64) for p in ring(canopy)[::-1]], "coping")
    for x in (79.74, 88.68):
        for y in (-25.85, -18.95):
            col = box(x - 0.22, y - 0.30, x + 0.22, y + 0.30)
            slab(mesh, col, -2.02, 4.64, "trim")
            walls.append(rings(col))
    # Two set-backs lift the hooves above the accessible tribune.
    slab(mesh, PLINTH, DECK, DECK + 2.53, STONE)
    slab(mesh, box(-4.13, -2.15, 4.13, 2.15), DECK + 2.53, DECK + 3.46, STONE)
    mesh.box(-3.99, -1.92, 3.99, 1.92, DECK + 3.46, DECK + 3.59, "bronze")
    zizka(mesh, DECK + 3.59)
    lion(mesh)
    mesh.box(-10.68, -2.00, -8.70, 1.57, -0.25, 0.24, "coping")
    walls.append(rings(box(-10.68, -2.00, -8.70, 1.57)))
    # The upper deck excludes the statue and both outer stair cheeks. Leave
    # the underpass at terrain height on level zero. Sloping treads are level two.
    upper = LANDING.union(flights[0]).union(flights[1]).buffer(-0.18, join_style="mitre").difference(PLINTH)
    return {
        "walkingFloor": {
            "pavement": [rings(box(left, -13.6, right, 13.6)), rings(canopy_path), *[rings(p) for p in flights]],
            "walls": walls,
        },
        "vitkovTerrace": {
            "outline": rings(upper),
            "height": DECK,
            "start": START,
            "end": END,
            "halfTribune": INNER,
            "treads": TREADS,
        },
    }
