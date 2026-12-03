"""Stará Aerovka, exhibition Hangar VI. Run with the pipeline Python to rebuild this site."""

import math

if __name__ == "__main__":
    import json
    from build import build
    from craft import square_crs

import numpy as np
from PIL import Image
from shapely.geometry import Polygon

from craft import Atlas, rod
from masonry import Plane, arch
from materials import SCALE


SITE = ("kbely-hangar-vi", "Stará Aerovka – hangár VI", "3-9", [30162], (4581.594, 7697.327), 3.77, 276.96)
SHEET_BLOCK = "Krav"
COPYRIGHT = "Roof survey © IPR Praha, CC BY 4.0. Wall footprint © OpenStreetMap contributors. Exterior: Streets of Prague."
# In this frame X follows the ridges towards the rear. OSM way 406802500 is
# slightly smaller than IPR's overhanging roof. Keep the two outlines distinct.
NW, NE, SE, SW = np.array([[-9.949, 15.611], [10.168, 15.658], [10.253, -15.585], [-9.948, -15.707]])
EAVE = 5.18
RIDGE = 8.50
PLINTH = 0.30


def textures():
    rng = np.random.default_rng(30162)
    images = {}
    # Saw marks, knots and alternating raised board edges, with occasional nail heads.
    # The grain follows the full height of a leaf. The apron and gables use greyer boards.
    yy, xx = np.mgrid[:240, :240]
    for key, base in [("vi-boards", [108, 87, 72]), ("vi-leaves", [100, 79, 65])]:
        warp = 1.2 * np.sin(2 * math.pi * yy / 240 + xx / 28)
        for kx, ky in [(26, 73), (101, 193), (156, 58), (214, 154)]:
            warp += 4.5 * np.exp(-(((xx - kx) / 6) ** 2) - ((yy - ky) / 11) ** 2)
        grain = 3.8 * np.sin((xx + warp) * 2.45) + 2.2 * np.sin((xx + warp) * 0.91)
        board = xx // 16
        light = (
            rng.normal(0, 7, 16)[board]
            + grain
            + rng.normal(0, 2, xx.shape)
            - 35 * (xx % 16 == 0)
            + 14 * (xx % 16 == 1)
            - 8 * (xx % 16 == 15)
        )
        for y in [29, 150, 236]:
            light[y, 5::16] -= 29
        images[key] = Image.fromarray(np.uint8(np.clip(base + light[:, :, None], 0, 255)))
        SCALE[key] = (2.55, 4.75)
    # Muted reflections within each small pane. The stiles and glazing bars are geometry.
    y, x = np.mgrid[:72, :72]
    light = 23 * (1 - y / 71) + 4 * np.sin((x + 2 * y) / 18)
    images["vi-glass"] = Image.fromarray(np.uint8([55, 64, 67] + light[:, :, None]))
    y, x = np.mgrid[:96, :128]
    mortar = (y % 16 < 2) | ((x + 16 * (y // 16 % 2)) % 32 < 2)
    brick = np.where(mortar[:, :, None], [136, 122, 114], [139, 86, 67])
    images["vi-brick"] = Image.fromarray(np.uint8(brick + rng.normal(0, 3, (*x.shape, 1))))
    SCALE["vi-brick"] = (1.14, 0.47)
    # One folded sheet across, eave to ridge. Narrow metal seams disappear
    # into the mip levels at driving zoom; thin raised rods shimmer there.
    y, x = np.mgrid[:96, :64]
    light = 2.8 * np.cos(x * math.tau / 64) + 1.7 * np.sin(y * math.tau / 96 + x / 15)
    light += rng.normal(0, 1.8, x.shape)
    light[:, :2] -= 18
    light[:, 2:4] += 11
    light[:, -1] -= 8
    images["vi-sheet"] = Image.fromarray(np.uint8([122, 128, 132] + light[:, :, None]))
    return Atlas(
        512,
        images,
        {
            "fold": (142, 147, 148),
            "fascia": (114, 110, 102),
            "tar": (54, 53, 53),
            "iron": (75, 74, 70),
            "zinc": (159, 158, 149),
            "sash": (128, 112, 93),
            "jamb": (69, 54, 43),
            "batten": (99, 79, 64),
        },
    )


def rectangle(x0, z0, x1, z1):
    return arch((x0 + x1) / 2, z0, x1 - x0, z1 - z0, "square")


def gable_window(wall, cx):
    width, sill, height = 3.22, 5.48, 1.94
    outer = arch(cx, sill, width, height, "square")
    inner = arch(cx, sill + 0.09, width - 0.18, height - 0.18, "square")
    wall.cuts.append(Polygon(outer))
    wall.strip(outer, inner, 0.025, 0.025, "sash")
    wall.strip(inner, inner, 0.025, -0.15, "jamb")
    wall.fill(Polygon(inner), "vi-glass", -0.15, (cx - width / 2, sill, width, height))
    for k in range(1, 6):
        x = cx + (k / 6 - 0.5) * (width - 0.18)
        bar = 0.12 if k == 3 else 0.04
        wall.relief(
            rectangle(x - bar / 2, sill + 0.08, x + bar / 2, sill + height - 0.08), -0.05, "sash", -0.15
        )
    for k in (1, 2):
        z = sill + 0.09 + k * (height - 0.18) / 3
        wall.relief(
            rectangle(cx - width / 2 + 0.085, z - 0.024, cx + width / 2 - 0.085, z + 0.024),
            -0.07,
            "sash",
            -0.15,
        )
    wall.ledge(cx, sill - 0.055, width + 0.20, 0.075, 0.105, "fascia")


def wicket(skin):
    """The pedestrian door inset into one of the much larger timber leaves."""
    lo, _, hi, _ = skin.shape.bounds
    cx = (lo + hi) / 2
    frame = arch(cx, 0.47, 1.18, 2.22, "square")
    door = arch(cx, 0.53, 1.06, 2.10, "square")
    skin.cuts.append(Polygon(frame))
    skin.strip(frame, door, 0.034, 0.034, "batten")
    skin.strip(door, door, 0.034, -0.055, "jamb")
    Plane(skin.mesh, skin.lift(door, -0.055)).finish("vi-boards")
    for z in (0.77, 2.36):
        skin.relief(rectangle(cx - 0.55, z, cx - 0.18, z + 0.052), 0.009, "iron", -0.055)
    skin.relief(rectangle(cx + 0.29, 1.49, cx + 0.45, 1.53), 0.052, "iron", -0.055)


def door_bank(wall, cx, width, visitor_entry):
    """Individual timber leaves hang at alternating offsets behind the deep rail hood."""
    z0, z1 = -0.32, 4.98
    outline = arch(cx, z0, width, z1 - z0, "square")
    wall.cuts.append(Polygon(outline))
    wall.strip(outline, outline, 0.0, -0.28, "jamb")
    wall.fill(Polygon(outline), "tar", -0.28)
    step = (width - 0.09) / 4
    for i in range(4):
        x = cx + (i - 1.5) * step
        depth = -0.055 if i in (0, 3) else -0.135
        leaf = rectangle(x - step / 2 + 0.025, z0 + 0.045, x + step / 2 - 0.025, z1 - 0.055)
        wall.strip(leaf, leaf, -0.25, depth, "jamb")
        # Give the broad door leaves meter-scale grain at their own depth.
        skin = Plane(wall.mesh, wall.lift(leaf, depth))
        if visitor_entry and i == 2:
            wicket(skin)
        skin.finish("vi-leaves")
        # Tall applied edge stiles and the blacksmith's hasp and pull at hand height.
        for edge in (-1, 1):
            u = x + edge * (step / 2 - 0.073)
            wall.relief(rectangle(u - 0.038, z0 + 0.04, u + 0.038, z1 - 0.06), depth + 0.036, "batten", depth)
        if i in (1, 2):
            u = x + (step / 2 - 0.22) * (1 if i == 1 else -1)
            wall.relief(rectangle(u - 0.06, 1.02, u + 0.06, 1.39), depth + 0.02, "iron", depth)
            points = wall.lift([(u, 1.08), (u, 1.33)], depth + 0.08)
            rod(wall.mesh, *points, 0.023, "iron")
            for z in (1.08, 1.33):
                rod(
                    wall.mesh,
                    wall.lift([(u, z)], depth + 0.02)[0],
                    wall.lift([(u, z)], depth + 0.08)[0],
                    0.023,
                    "iron",
                )


def finish(mesh):
    # The four mapped wall corners lie under the eaves. Extend the foot a little
    # below grade so the surveyed level, laid across sloping ground, has no gap.
    for a, b, front, gable in [
        (NW, SW, True, True),
        (SW, SE, False, False),
        (SE, NE, False, True),
        (NE, NW, False, False),
    ]:

        def point(t, z):
            return [*(a + (b - a) * t), z]

        top = (
            [(1, 5.40), (0.75, RIDGE - 0.06), (0.5, EAVE - 0.05), (0.25, RIDGE - 0.06), (0, 5.40)]
            if gable
            else [(1, 5.40), (0, 5.40)]
        )
        wall = Plane(mesh, np.array([point(0, -1.2), point(1, -1.2), *[point(t, z) for t, z in top]]))
        left, _, right, _ = wall.shape.bounds
        width = right - left
        centre = (left + right) / 2
        if gable:
            for fraction in (0.25, 0.75):
                cx = left + fraction * width
                gable_window(wall, cx)
                if front:
                    door_bank(wall, cx, width / 2 - 0.32, visitor_entry=fraction == 0.25)
        wall.bands.append((-1.21, PLINTH, "vi-brick"))
        wall.finish("vi-boards")
        if front:
            # Folded cover over the sliding gear and the narrow ladder at the valley.
            wall.ledge(centre, 4.96, width + 0.27, 0.25, 0.33, "tar")
            wall.ledge(centre, 5.20, width + 0.32, 0.06, 0.36, "zinc")
            for side in (-0.235, 0.235):
                x = centre + side
                profile = [
                    (0.23, 1.82),
                    (0.23, 4.52),
                    (0.43, 4.89),
                    (0.43, 5.82),
                    (0.39, 5.98),
                    (0.29, 6.03),
                    (0.18, 6.0),
                    (0.11, 5.87),
                    (0.11, 5.45),
                ]
                rail = [wall.lift([(x, z)], d)[0] for d, z in profile]
                for start, end in zip(rail, rail[1:]):
                    rod(mesh, start, end, 0.023, "iron")
            for z in np.arange(2.0, 5.74, 0.29):
                depth = np.interp(z, [4.52, 4.89], [0.23, 0.43])
                rod(mesh, *wall.lift([(centre - 0.235, z), (centre + 0.235, z)], depth), 0.018, "iron")
        elif not gable:
            for t in (0.055, 0.95):
                x = left + t * width
                # Short offset between the outer half-round gutter and wall pipe.
                profile = [(0.78, 5.12), (0.78, 4.91), (0.13, 4.57), (0.13, 0.36), (0.31, 0.18)]
                pipe = [wall.lift([(x, z)], d)[0] for d, z in profile]
                for start, end in zip(pipe, pipe[1:]):
                    rod(mesh, start, end, 0.070, "zinc", 8)


def decorate(face, index, kind, ring, ident):
    if kind != 1:
        return  # The walls are fitted under the recorded roof overhang in finish().
    mesh = face.mesh
    under = ring - [0, 0, 0.095]
    mesh.face(under[::-1], "batten")
    low = ring[ring[:, 2] < 6]
    high = ring[ring[:, 2] > 8]
    low = low[np.argsort(low[:, 0])]
    high = high[np.argsort(high[:, 0])]
    # Connect corresponding points on the surveyed ridge and eave to follow the
    # slight twist in each pitch. The folded edge of each sheet runs downslope.
    inner_pitch = abs(low[:, 1].mean()) < 10
    rises_north = high[:, 1].mean() > low[:, 1].mean()
    eaves = np.linspace(*low, 32)
    ridges = np.linspace(*high, 32)
    for n, (a, b) in enumerate(zip(eaves[:-1], ridges[:-1])):
        sheet = [a, eaves[n + 1], ridges[n + 1], b]
        uv = [(0, 1), (1, 1), (1, 0), (0, 0)]
        if not rises_north:
            sheet.reverse()
            uv.reverse()
        mesh.face(sheet, "vi-sheet", uv)
        if not inner_pitch and n % 4 == 1:
            for along in (0.18, 0.55):
                p = a + along * (b - a)
                mesh.box(p[0] - 0.09, p[1] - 0.037, p[0] + 0.09, p[1] + 0.037, p[2], p[2] + 0.092, "iron")
    for a, b in zip(ring, np.roll(ring, -1, axis=0)):
        if abs(a[0] - b[0]) < 1:
            mesh.face([a, b, b - [0, 0, 0.105], a - [0, 0, 0.105]][::-1], "fascia")
    # Folded ridge caps meet from the two pitches. The dark valley stays legible at driving zoom.
    cap = [
        high[0] + [0, 0, 0.045],
        high[1] + [0, 0, 0.045],
        high[1] * 0.979 + low[1] * 0.021 + [0, 0, 0.012],
        high[0] * 0.979 + low[0] * 0.021 + [0, 0, 0.012],
    ]
    mesh.face(cap if low[:, 1].mean() > high[:, 1].mean() else cap[::-1], "fold")
    if not inner_pitch:
        rod(mesh, *(low - [0, 0, 0.086]), 0.083, "zinc", 10)
    else:
        valley = [
            low[0] + [0, 0, 0.011],
            low[1] + [0, 0, 0.011],
            low[1] * 0.978 + high[1] * 0.022 + [0, 0, 0.014],
            low[0] * 0.978 + high[0] * 0.022 + [0, 0, 0.014],
        ]
        mesh.face(valley if high[:, 1].mean() > 0 else valley[::-1], "tar")


if __name__ == "__main__":
    print(json.dumps(build(SITE, textures(), square_crs()), separators=(",", ":")))
