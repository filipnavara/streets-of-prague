"""Veletržní palác. Local +Y follows Dukelských hrdinů north to Veletržní.

Rebuild this site alone with uv run --project pipeline python assets/city-landmarks/veletrzni_palac.py.
The script emits its placement entry on stdout. The survey face numbers below refer
only to IPR's building _53346, whose outer skin omits the projecting window bands.
"""

if __name__ == "__main__":
    import json

    from build import build
    from craft import square_crs

import math

import numpy as np
from masonry import Plane, polygons
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient
from veletrzni_materials import textures

SITE = ("veletrzni-palac", "Veletržní palác", "6-0", [53346], (-2380, 4623), 8.1, 198.57)
STONE = "gallery-stone"
PLINTH = "gallery-plinth"
# The pavement rises along Veletržní towards Veverkova. These are levels above
# the lowest surveyed corner, not storeys counted from the sloping pavement.
OFFICE_SILLS = (7.85, 12.02, 16.19, 20.36, 24.53, 28.70)
RIBBON_SILLS = (11.98, 16.15, 20.32, 24.49)


def rect(left, bottom, right, top):
    return np.array([(left, bottom), (right, bottom), (right, top), (left, top)])


def panel(f, left, bottom, right, top, material, depth):
    f.mesh.face(f.lift(rect(left, bottom, right, top), depth), material)


def aperture(f, left, bottom, right, top, depth, return_mat="return"):
    corners = rect(left, bottom, right, top)
    opening = Polygon(corners)
    if not f.shape.covers(opening):
        return False
    f.cuts.append(opening)
    f.strip(corners, corners, 0, -depth, return_mat)
    return True


def glazed(f, a, b, z, height, panes, style="ribbon", depth=0.23):
    if not aperture(f, a, z, b, z + height, depth):
        return
    pitch = (b - a) / panes
    for i in range(panes):
        x = a + pitch * i
        variant = int(3.9 + 3.8 * math.sin(0.49 * i + z * 0.21 + 0.15 * a))
        panel(f, x, z, x + pitch, z + height, f"{style}{variant}", -depth)
        # Structural stiles are proud of the individual two-light sashes.
        if i and i % 4 == 0:
            f.relief(rect(x - 0.045, z, x + 0.045, z + height), -0.04, "steel", -depth)
    f.relief(rect(a, z - 0.055, b, z + 0.015), 0.065, "flashing")


def modules(a, b, count):
    pitch = (b - a) / count
    return [(a + i * pitch, a + (i + 1) * pitch) for i in range(count)]


def storefront(f, a, b, sill, head, count):
    for i, (l, r) in enumerate(modules(a, b, count)):
        floor = sill(i / count) if callable(sill) else sill
        glazed(f, l + 0.23, r - 0.23, floor, head - floor, 2, "lobby", 0.33)


def rows(f, a, b, sills, count, width=2.58, height=2.68):
    for l, r in modules(a, b, count):
        x = (l + r) / 2
        for z in sills:
            glazed(f, x - width / 2, x + width / 2, z, height, 1, "cross")


def bronze_gate(f, a, b, sill, head, depth):
    # Gabriel's double gate has two outward-facing profiles pressed into a grid of bronze sheets.
    mid = (a + b) / 2
    for l, r in modules(a, b, 6):
        for z, h in modules(sill, head, 7):
            panel(f, l + 0.009, z + 0.009, r - 0.009, h - 0.009, "bronze", -depth)
    profile = np.array(
        [
            (0.05, 0.13),
            (0.36, 0.14),
            (0.49, 0.24),
            (0.64, 0.27),
            (0.67, 0.34),
            (0.80, 0.38),
            (0.74, 0.43),
            (0.91, 0.48),
            (0.82, 0.55),
            (0.78, 0.68),
            (0.68, 0.79),
            (0.47, 0.86),
            (0.26, 0.86),
            (0.08, 0.81),
        ]
    )
    for side in (-1, 1):
        points = np.column_stack(
            (mid + side * profile[:, 0] * (b - a) / 2, sill + profile[:, 1] * (head - sill))
        )
        f.relief(points, 0.055 - depth, "bronze", -depth)
        t = np.linspace(0, 2 * math.pi, 19)[:-1]
        eye = np.column_stack(
            (
                mid + side * (0.35 + 0.14 * np.cos(t)) * (b - a) / 2,
                sill + (0.59 + 0.055 * np.sin(t)) * (head - sill),
            )
        )
        f.relief(eye, 0.085 - depth, "bronze", 0.055 - depth)


def doorway(f, a, b, sill, head, depth, style):
    if not aperture(f, a, sill, b, head, depth, "shadow"):
        raise ValueError("Entrance does not fit the surveyed wall")
    if style == "bronze":
        panel(f, a, sill, b, head, "shadow", -depth - 0.025)
        bronze_gate(f, a, b, sill, head, depth)
    else:
        door_top = min(sill + 2.75, head - 0.18)
        for l, r in modules(a, b, 6 if style == "gallery" else 3):
            panel(f, l, sill, r, door_top, "lobby3", -depth)
            f.relief(rect(l + 0.11, sill + 0.78, l + 0.15, sill + 1.66), 0.055 - depth, "flashing", -depth)
        panel(f, a, door_top, b, head, "entry-mark" if style == "gallery" else "lobby2", -depth + 0.008)
        f.relief(rect(a, door_top - 0.055, b, door_top + 0.055), 0.09 - depth, "steel", -depth)
    if not hasattr(f.mesh, "entrance_floor"):
        f.mesh.entrance_floor = {"pavement": [], "walls": []}
    for kind, near, far in [("pavement", 0.72, -depth), ("walls", -depth, -depth - 0.65)]:
        ring = [
            f.lift([(x, sill)], d)[0, :2].round(3).tolist()
            for x, d in ((a, near), (b, near), (b, far), (a, far))
        ]
        f.mesh.entrance_floor[kind].append([ring])


def street_base(f, index):
    a, _, b, _ = f.shape.bounds
    if index == 38:  # NGP entrance, followed by five square-window bays to the corner.
        doorway(f, a + 0.18, a + 11.15, 0.10, 6.60, 1.65, "gallery")
        storefront(f, a + 11.15, b, 1.28, 6.60, 5)
        glazed(f, a + 0.25, a + 11.15, 7.89, 2.72, 2, "lobby")
        rows(f, a + 11.15, b, OFFICE_SILLS, 5)
        rows(f, a, a + 11.15, OFFICE_SILLS[-1:], 2)
    elif index == 39:  # Square punched windows along Veletržní, parter follows the hill.
        storefront(f, a, b, lambda t: 1.25 + 3.1 * t, 6.60, 14)
        rows(f, a, b, OFFICE_SILLS, 14)
    elif index == 40:
        storefront(f, a, b, 4.25, 6.60, 5)
        rows(f, a, b, OFFICE_SILLS, 5)
    elif index == 60:  # Full-height display glazing and southern street door.
        storefront(f, a, a + 12.0, 1.83, 6.60, 2)
        doorway(f, a + 12.32, a + 18.75, 1.26, 6.60, 0.98, "bronze")
        storefront(f, a + 19, b, 1.30, 6.60, 14)
    elif index == 55:
        storefront(f, a, b, lambda t: 4.45 + 1.3 * t, 7.20, 17)
    else:
        storefront(f, a, b, 5.1 if index == 56 else 2.45, 7.2, max(1, round((b - a) / 6)))
    if index in (55, 56, 59, 60, 166):
        for l, r in modules(a, b, max(1, round((b - a) / 5.5))):
            glazed(f, l + 0.35, r - 0.35, 7.89, 2.55, 1, "lobby")
    f.bands.append((-1, 7.67, PLINTH))


def projecting_band(f, a, b, depth):
    # The long oriel begins above the mezzanine. It has a real soffit, end returns
    # and a terrace at its top; the inner, taller block remains behind it.
    low, high = 10.77, 29.65
    perimeter = rect(a, low, b, high)
    f.strip(perimeter, perimeter, 0, depth, "pale")
    front = Plane(f.mesh, f.lift(perimeter, depth))
    l, _, r, _ = front.shape.bounds
    for z in RIBBON_SILLS:
        glazed(front, l + 0.11, r - 0.11, z, 2.77, max(2, round((r - l) / 1.44)), depth=0.145)
    front.ledge((l + r) / 2, high - 0.14, r - l, 0.13, 0.09, "flashing")
    front.finish(STONE)


def rooflight(f, ring):
    # Fourteen ridged strips light the main hall. The walls on either side are
    # not parallel. Clip each pitched roof plane to the actual tapered lightwell.
    footprint = Polygon(ring[:, :2]).buffer(-0.28, join_style="mitre")
    level = ring[0, 2] + 0.08
    pitch = 4.83
    for i in range(14):
        south = -46.6 + i * pitch
        for start, end, z0, z1, material in [
            (south, south + 2.55, level, level + 1.22, "wired-glass"),
            (south + 2.55, south + pitch, level + 1.22, level, "flashing"),
        ]:
            slope = -0.069
            strip = Polygon(
                [
                    (-22, start - 22 * slope),
                    (22, start + 22 * slope),
                    (22, end + 22 * slope),
                    (-22, end - 22 * slope),
                ]
            )
            for part in polygons(footprint.intersection(strip)):
                pts = np.array(orient(part, 1).exterior.coords)[:-1]
                heights = z0 + (z1 - z0) * (pts[:, 1] - slope * pts[:, 0] - start) / (end - start)
                corners = np.column_stack((pts, heights))
                plane = Plane(f.mesh, corners)
                plane.textured(plane.shape, material)
                # Close the ends where a pitched sheet stops at the side walkway.
                for p, q in zip(corners, np.roll(corners, -1, axis=0)):
                    if abs(p[2] - q[2]) > 0.12:
                        f.mesh.face([(*p[:2], level - 0.08), (*q[:2], level - 0.08), q, p], "return")


def roof(f, index, ring):
    if index in (105, 106) or 126 <= index <= 150:
        f.textured(f.shape, "wired-glass")
        return
    f.textured(f.shape, "gallery-gravel")
    if index == 0:
        rooflight(f, ring)
    elif index == 35:
        # The survey includes only the eastern bank of gabled north skylights.
        for i in range(7):
            x = -20.1 + i * 2.85
            y = 47.5 - x * 0.022
            base = 33.65
            for a, b, za, zb in [(x, x + 1.425, 0.55, 1.96), (x + 1.425, x + 2.85, 1.96, 0.55)]:
                corners = np.array(
                    [(a, y, base + za), (b, y, base + zb), (b, y + 9.4, base + zb), (a, y + 9.4, base + za)]
                )
                glazing = Plane(f.mesh, corners)
                glazing.textured(glazing.shape, "wired-glass")
                f.mesh.face([(a, y, base), (b, y, base), corners[1], corners[0]], "steel")
                f.mesh.face([(b, y + 9.4, base), (a, y + 9.4, base), corners[3], corners[2]], "steel")
    # Thin folded metal coping keeps the long roof edges legible from the tram tracks.
    if index in (6, 11, 24, 29, 35, 52, 58, 74, 120, 155, 164, 179, 189):
        rim = f.shape.difference(f.shape.buffer(-0.19, join_style="mitre"))
        f.fill(rim, "flashing", 0.085)


def decorate(f, index, kind, ring, ident):
    if kind == 1:
        roof(f, index, ring)
        return
    a, bottom, b, top = f.shape.bounds
    if index in (38, 39, 40, 55, 56, 59, 60, 166):
        street_base(f, index)
        if index in (55, 56, 59, 60, 166):
            # Carry the east oriel across the lobby beneath the north block.
            projecting_band(f, a, b + (11.15 if index == 60 else 0), 1.05 if index == 60 else 0.64)
        if index in (38, 39, 40):
            f.ledge((a + b) / 2, top - 0.28, b - a, 0.15, 0.15, "flashing")
    elif index in (77, 96):  # Twin staircase risalits facing Heřmanova.
        for z in (7.85, *RIBBON_SILLS, 28.7, 33.0):
            glazed(f, a + 1.43, b - 1.43, z, 2.62, 3, "cross")
        if index == 96:
            doorway(f, a + 0.94, a + 4.90, 5.40, 7.64, 0.82, "side")
        else:
            storefront(f, a, b, 2.4, 6.60, 1)
    elif index in (14, 19, 30, 32, 83, 117, 124, 198, 204, 209):
        # Grouped galleries behind the terraces and flanking the glazed hall.
        for l, r in modules(a, b, max(1, round((b - a) / 6.7))):
            for z in (21.10, 25.25, 30.52, 34.59, 39.12):
                glazed(f, l + 0.38, r - 0.38, z, 2.02, max(1, round((r - l) / 1.55)), "cross", 0.20)
    elif top - bottom > 3 and b - a > 2.7:
        # Lift heads, stair towers and the short exposed ends of the upper wings.
        for l, r in modules(a, b, max(1, round((b - a) / 4.3))):
            for z in (8.0, 12.1, 16.3, 20.6, 24.8, 29.0, 33.2, 37.4, 41.8):
                if bottom + 0.15 <= z and z + 1.72 < top - 0.2:
                    glazed(f, l + 0.59, r - 0.59, z, 1.72, 1, "cross")
    f.finish(STONE if top > 7.6 else PLINTH)


def finish(mesh):
    return {"walkingFloor": mesh.entrance_floor}


if __name__ == "__main__":
    print(json.dumps(build(SITE, textures(), square_crs()), separators=(",", ":")))
