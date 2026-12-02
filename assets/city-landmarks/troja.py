"""Trojský zámek. Local X runs east along the five bays of the garden front."""

import math

if __name__ == "__main__":
    import json

    from build import build  # Loads the shared survey and mesh authoring modules.
    from craft import square_crs

import numpy as np
from craft import Atlas, lathe, rod
from masonry import plane_at
from materials import SCALE
from palaces import cornice, pediment, pilaster
from PIL import Image, ImageDraw
from statuary import figure
from troja_stairs import HALL_FLOOR, garden_stairs

SHEET_BLOCK = "Krav"
SITE = ("trojsky-zamek", "Trojský zámek", "7-9", [33458], (-3773.073, 6309.7695), -15.0178, 187.30)


def textures():
    rng = np.random.default_rng(1685)
    y, x = np.indices((192, 192))
    # Rounded beavertail tiles, eight staggered courses in a 3.0 × 1.7 m sample.
    row = y // 24
    column = ((x + (row % 2) * 8) // 16) % 12
    u = (x + (row % 2) * 8) % 16 - 7.5
    joint = (y + 3.4 * (u / 8) ** 2) % 24
    relief = 4 * np.cos(u * math.pi / 8) - 13 * (joint < 1.9) - 7 * (u < -6.5)
    colour = rng.normal(0, 7, (8, 12))[row, column] + relief + rng.normal(0, 2, x.shape)
    tiles = Image.fromarray(np.uint8(np.clip([164, 83, 54] + colour[:, :, None], 0, 255)))
    SCALE["troja-tiles"] = (3.0, 1.70)
    glass = Image.new("RGB", (96, 144))
    d = ImageDraw.Draw(glass)
    for i in range(4):
        for j in range(5):
            shade = round(6 * math.sin(i * 1.6 + j * 0.8) - 3.5 * j)
            d.rectangle(
                (24 * i, 29 * j, 24 * i + 23, 29 * j + 28),
                fill=(61 + shade, 76 + shade, 85 + shade),
                outline=(47, 42, 37),
                width=2,
            )
    for bounds in [(45, 0, 50, 143), (0, 55, 95, 60), (0, 0, 3, 143), (92, 0, 95, 143)]:
        d.rectangle(bounds, fill=(56, 46, 37))
    door = Image.new("RGB", (96, 144), (63, 53, 45))
    d = ImageDraw.Draw(door)
    for i in (0, 48):
        for j in (0, 47, 94):
            d.rectangle((i + 4, j + 4, i + 43, j + 43), outline=(119, 97, 73), width=3)
            d.rectangle((i + 9, j + 9, i + 38, j + 38), outline=(41, 37, 34), width=2)
        d.ellipse((i + 36 if not i else i + 7, 77, i + 40 if not i else i + 11, 82), fill=(164, 131, 77))
    return Atlas(
        512,
        {"troja-tiles": tiles, "casement": glass, "oak": door},
        {
            "lime": (238, 231, 210),
            "red": (185, 74, 48),
            "red-shade": (151, 59, 39),
            "sandstone": (167, 146, 117),
            "carved": (183, 166, 140),
            "stone": (163, 151, 130),
            "tread": (191, 181, 160),
            "rock": (132, 121, 104),
            "lead": (82, 80, 74),
            "gold": (201, 164, 84),
        },
    )


def window(f, x, z, width, height, hood=None, infill="casement"):
    if not f.opening(x, z, width, height, frame=0.16, depth=0.34, trim="red", infill=infill):
        return
    f.ledge(x, z - 0.10, width + 0.20, 0.14, 0.25, "red-shade")
    if infill == "casement":
        # The paired consoles below the sill frame a short hanging stucco swag.
        for sign in (-1, 1):
            f.ledge(x + sign * width * 0.39, z - 0.33, 0.21, 0.25, 0.17, "red")
        f.relief(
            [
                (x - 0.45, z - 0.11),
                (x, z - 0.28),
                (x + 0.45, z - 0.11),
                (x + 0.30, z - 0.27),
                (x, z - 0.38),
                (x - 0.30, z - 0.27),
            ],
            0.115,
            "red",
        )
    if hood in ("segment", "triangle"):
        pediment(f, x, z + height + 0.20, width + 0.54, 0.48, hood == "segment", "red")
    elif hood == "shelf":
        cornice(f, z + height, x - width / 2 - 0.13, x + width / 2 + 0.13, 0.24, "red")


def order(f, x, base, top, width):
    pilaster(f, x, base, top - base, width, "red")
    # Bell-shaped acanthus leaves under the two volutes of each capital.
    for dx in (-0.37, -0.18, 0, 0.18, 0.37):
        u = x + dx * width
        z = top - 0.53 + 0.12 * abs(dx)
        f.relief(
            [(u - 0.12, z + 0.10), (u, z - 0.22), (u + 0.12, z + 0.10), (u, z + 0.02)], 0.29, "red-shade", 0.13
        )
    for sign in (-1, 1):
        centre = [x + sign * width * 0.55, top - 0.21]
        a = np.arange(10) * math.tau / 10
        f.relief(centre + np.column_stack([0.13 * np.cos(a), 0.11 * np.sin(a)]), 0.32, "red", 0.13)


def portal(f, x, z, garden):
    width, height = (2.65, 3.55) if garden else (2.9, 4.30)
    f.opening(x, z, width, height, style="round", frame=0.20, depth=0.43, trim="carved", infill="oak")
    for sign in (-1, 1):
        p = f.lift([x + sign * (width / 2 + 0.27), z], 0.31)
        lathe(
            f.mesh,
            *p[:2],
            [
                (z, 0.31),
                (z + 0.18, 0.31),
                (z + 0.27, 0.22),
                (z + height - 0.26, 0.19),
                (z + height - 0.15, 0.29),
                (z + height, 0.33),
            ],
            "carved",
            10,
        )
    pediment(f, x, z + height + 0.18, width + 1.50, 0.43, True, "carved")
    if garden:
        # Victory over a shield and trophies above the garden door.
        shield = [
            (x - 0.52, z + height + 0.32),
            (x + 0.52, z + height + 0.32),
            (x + 0.39, z + height + 0.92),
            (x, z + height + 1.08),
            (x - 0.39, z + height + 0.92),
        ]
        f.relief(shield, 0.44, "sandstone")
        figure(f.mesh, f.lift([x, z + height + 0.63], 0.36), 0.70, 1, "carved")
        for sign in (-1, 1):
            p = f.lift([x + 0.42 * sign, z + height + 0.48], 0.35)
            q = f.lift([x + 1.16 * sign, z + height + 1.56], 0.30)
            rod(f.mesh, p, q, 0.05, "carved")
            f.relief(
                [
                    (x + 0.84 * sign, z + height + 1.10),
                    (x + 1.18 * sign, z + height + 1.55),
                    (x + 1.6 * sign, z + height + 1.22),
                    (x + 1.32 * sign, z + height + 1.13),
                ],
                0.29,
                "sandstone",
            )


def facade(f, count, hall=False, garden=False, centre_door=False):
    left, low, right, eaves = f.shape.bounds
    # The outermost pilasters wrap the corners. The inner giant order continues
    # between storeys on the hall while the lower wings have two rows of windows.
    edges = np.linspace(left + 0.48, right - 0.48, count + 1)
    width = 0.91 if hall else 0.68
    for u in edges:
        capital = eaves - (2.53 if hall else 1.65)
        order(f, u, 0.34, capital, width)
        f.ledge(u, capital, width, eaves - capital - 0.40, 0.12, "red")
    f.bands.extend([(low - 0.01, 0.42, "sandstone"), (0.42, 0.65, "red"), (eaves - 0.83, eaves + 0.01, "red")])
    cornice(f, eaves - 0.66, left - 0.05, right + 0.05, 0.49, "red-shade")
    cornice(f, eaves - 1.42, left, right, 0.25, "red")
    for i, x in enumerate((edges[:-1] + edges[1:]) / 2):
        middle = i == count // 2 and count % 2 == 1
        if hall and middle and garden:
            portal(f, x, HALL_FLOOR, True)
            f.opening(x, 0.12, 2.32, 3.45, style="round", infill="oak", trim="sandstone")
        else:
            window(f, x, 6.09, 1.98, 3.12, ("segment" if i in (0, count - 1) else "triangle") if hall else None)
            if middle and centre_door:
                if hall:
                    portal(f, x, 0.09, False)
                else:
                    window(f, x, 0.10, 1.69, 3.72, "shelf", "oak")
            else:
                window(f, x, 1.03, 1.81, 2.69, "shelf")
        if hall:
            window(f, x, 12.21, 2.0, 2.88)
    f.finish("lime")


def decorate(f, index, kind, ring, ident):
    left, _, right, top = f.shape.bounds
    centre = (left + right) / 2
    chimney = 55 <= index <= 69 or 83 <= index <= 97
    if chimney:
        if kind == 0:
            f.bands.extend([(top - 0.54, top + 0.02, "red"), (top - 0.74, top - 0.62, "red-shade")])
        f.finish("red-shade" if kind == 1 else "lime")
    elif kind == 1:
        f.textured(f.shape, "troja-tiles")
    elif index < 46:
        # The survey splits several dormer gables down their middle. Their
        # reconstructed fronts below have one centred arched window across the seam.
        if index not in (2, 7, 10, 16, 20, 21, 26, 27, 32, 33, 37, 45):
            f.finish("lime")
    elif index in (51, 53):
        facade(f, 5, hall=True, garden=index == 51, centre_door=True)
    elif index in (50, 52):
        for x in np.linspace(left + 2.35, right - 2.35, 3):
            window(f, x, 15.10, 1.51, 1.56)
        cornice(f, top - 0.62, left, right, 0.43, "red-shade")
        f.bands.append((top - 1.05, top + 0.01, "red"))
        f.finish("lime")
    elif index in (77, 78, 79, 80, 81, 111, 112, 113, 114, 117, 118, 135):
        count = {77: 6, 78: 6, 79: 2, 80: 2, 81: 3, 111: 3, 112: 2, 113: 2, 114: 2, 117: 2, 118: 6, 135: 1}[
            index
        ]
        if index == 135:
            # The survey makes the east belvedere continuous with the outer wall.
            for z, h in [(1.0, 2.7), (6.1, 3.1), (16.50, 2.12)]:
                window(f, centre, z, 1.90, h, "shelf")
            window(f, centre, 19.05, 1.27, 0.75)
            for x in [left + 0.37, right - 0.37]:
                order(f, x, 0.34, 10.06, 0.68)
                order(f, x, 13.2, top - 1.03, 0.56)
            for z in [10.33, 11.0, top - 0.58]:
                cornice(f, z, left, right, 0.34, "red")
            f.finish("lime")
        else:
            facade(f, count, centre_door=index in (77, 81, 111, 118) and count % 2 == 1)
    elif 124 <= index <= 127 or 132 <= index <= 134:
        # Single attic sash and a smaller transom framed by the corner lesenes.
        # On the two inner faces the lower roof reaches 16.25 m at the window axis.
        window(f, centre, 16.50, 1.85, 2.12, "shelf")
        window(f, centre, 19.05, 1.27, 0.75)
        for x in (left + 0.40, right - 0.40):
            order(f, x, 14.2, top - 1.05, 0.60)
        cornice(f, top - 0.60, left, right, 0.43, "red-shade")
        f.bands.append((top - 0.86, top + 0.01, "red"))
        f.finish("lime")
    else:
        f.finish("lime")


def finish(mesh):
    # Gabled dormers on all four slopes. Replace the split front polygons with
    # continuous recessed bays at the surveyed low edge of each dormer.
    for x, y, direction, span, base, peak in [
        *[(x, 1.58, 1, 2.52, 19.65, 22.34) for x in (-7.48, 0.05, 7.53)],
        *[(x, 15.94, -1, 2.55, 19.65, 22.37) for x in (-7.61, -0.23, 7.35)],
        (-12.64, 8.70, 0, 2.39, 19.12, 23.18),
        (12.50, 8.75, 0, 2.48, 19.21, 22.95),
    ]:
        axis = (direction, 0) if direction else (0, 1 if x > 0 else -1)
        f = plane_at(mesh, (x, y), axis, span, base, peak - 0.57)
        a, b = f.shape.bounds[0], f.shape.bounds[2]
        f.opening(
            (a + b) / 2, base + 0.14, 1.04, 1.36, style="round", trim="sandstone", frame=0.10, infill="casement"
        )
        f.finish("lime")
        f.relief([(a, peak - 0.57), (b, peak - 0.57), ((a + b) / 2, peak)], 0.04, "red")
        pediment(f, (a + b) / 2, peak - 0.49, span + 0.11, 0.55, mat="red-shade")
    # Slender lightning rods and gilded balls at the ends of the hall ridge.
    for x in (-4.65, 4.76):
        rod(mesh, (x, 8.9, 25.79), (x, 8.9, 27.50), 0.035, "lead")
        lathe(
            mesh, x, 8.9, [(26.54, 0.02), (26.61, 0.12), (26.72, 0.15), (26.84, 0.09), (26.89, 0)], "gold", 10
        )
    return garden_stairs(mesh)


if __name__ == "__main__":
    print(json.dumps(build(SITE, textures(), square_crs()), separators=(",", ":")))
