"""Historic tram sheds at Střešovice. Run this file to rebuild only the depot."""

import json
import math
from itertools import pairwise

if __name__ == "__main__":
    from build import build
    from craft import square_crs

import numpy as np
import shapely
from craft import Atlas, rod
from masonry import Plane, arch, polygons
from materials import SCALE
from PIL import Image, ImageDraw, ImageFont
from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient

SITE = ("stresovice-vozovna", "Vozovna Střešovice", "8-0", [60754], (-5495.9, 3846.8), 80.32, 268.0)
COPYRIGHT = "Building survey © IPR Praha, CC BY 4.0. Track alignments © OpenStreetMap contributors. Exterior: Streets of Prague."
# In metres along the east front. The distances between the existing rails vary
# slightly. The first bay is now the visitor entrance. Height zero is 268 m Bpv.
# Outer edges, ridge x, two eave heights, ridge height, door head, door centres.
SHEDS = [
    (-44.74, -23.72, -33.45, 7.14, 7.73, 11.28, 6.52, [-40.56, -37.07, -33.60, -30.08, -26.84]),
    (-23.72, -3.76, -14.53, 7.73, 7.15, 11.06, 6.52, [-21.36, -18.18, -14.63, -11.09, -7.87]),
    (-3.76, 13.66, 4.93, 6.67, 6.54, 9.79, 5.40, [-2.21, 1.00, 4.53, 7.95, 11.27]),
    (13.66, 33.30, 23.13, 6.54, 6.23, 9.76, 5.40, [17.09, 20.28, 23.49, 26.71, 29.92]),
]
# Gables and adjoining drain piers in the city mesh, rebuilt together so each
# set of five folding doors has a continuous lintel across the survey seams.
FRONT = {146, 267, 410, 487, 559, 563, 604}
# These intervals contain the small, crosswise roof lanterns and their end
# panels. The surrounding long roof planes remain exactly as surveyed.
LANTERNS = [(0, 105), (148, 262), (271, 400), (412, 477), (503, 547)]


def textures():
    images = {}
    font = ImageFont.load_default(size=34)
    for n in range(1, 21):
        im = Image.new("RGB", (52, 48), (227, 227, 215))
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, 51, 47), outline=(64, 71, 75), width=2)
        d.text((26, 25), str(n), anchor="mm", fill=(30, 39, 49), font=font, stroke_width=1)
        images[f"track-{n}"] = im
    im = Image.new("RGB", (176, 176), (226, 225, 214))
    d = ImageDraw.Draw(im)

    def tick(k, radius):
        angle = k * math.tau / 60
        return 88 + radius * math.sin(angle), 88 - radius * math.cos(angle)

    for k in range(60):
        d.line([tick(k, 77 if k % 5 == 0 else 81), tick(k, 84)], fill=(56, 55, 52), width=2)
    for k, numeral in enumerate(("XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI")):
        a = k * math.tau / 12
        d.text(
            (88 + 63 * math.sin(a), 88 - 63 * math.cos(a)),
            numeral,
            anchor="mm",
            font=ImageFont.load_default(size=15),
            fill=(42, 44, 44),
        )
    d.polygon([(87, 94), (49, 65), (85, 82), (95, 88)], fill=(36, 40, 42))
    d.polygon([(84, 87), (136, 39), (94, 90), (85, 96)], fill=(36, 40, 42))
    d.ellipse((83, 83, 93, 93), fill=(37, 39, 41))
    images["shed-clock"] = im

    # Weathered lengths of bituminous roofing and pressure-glazed rooflights.
    rng = np.random.default_rng(60754)
    yy, xx = np.mgrid[:128, :160]
    v = rng.normal(0, 3.2, xx.shape) + np.sin(xx / 24 + np.sin(yy / 27)) * 1.9
    v += np.take([0.0, 2.8, -1.2, 1.8, -1.5], xx // 32)
    v[:, ::32] -= 17
    v[:, 1::32] += 6
    v[(yy + 16 * (xx // 32)) % 128 < 2] -= 8
    images["shed-felt"] = Image.fromarray(np.uint8([75, 76, 74] + v[:, :, None]))
    SCALE["shed-felt"] = (5.0, 8.0)
    # Continuous glazing bars in the same XY coordinates on adjacent survey
    # triangles, including where a single rooflight crosses the main ridge.
    yy, xx = np.mgrid[:72, :96]
    v = 6 * np.sin(yy * math.pi / 71) + 3 * np.sin(xx / 31 + yy / 20) + rng.normal(0, 1.6, xx.shape)
    glass = [146, 159, 159] + v[:, :, None]
    glass[:, :4] = [197, 200, 190]
    glass[:, -1] = [98, 102, 98]
    glass[:3] = [194, 198, 187]
    images["shed-light"] = Image.fromarray(np.uint8(glass))
    im = Image.new("RGB", (80, 90), (225, 223, 208))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 80, 27), fill=(142, 47, 42))
    d.text((40, 14), "MUZEUM", font=ImageFont.load_default(size=15), anchor="mm", fill="white")
    d.text((40, 54), "VSTUP", font=ImageFont.load_default(size=20), anchor="mm", fill=(51, 54, 53))
    images["visitor"] = im
    # Mineral render and unevenly weathered zinc-grey paint on the steel leaves.
    yy, xx = np.mgrid[:96, :96]
    grit = rng.normal(0, 3.5, xx.shape)
    grit += 2.8 * np.sin(math.tau * xx / 96) * np.sin(math.tau * yy / 96)
    images["shed-lime"] = Image.fromarray(np.uint8([234, 221, 193] + grit[:, :, None]))
    SCALE["shed-lime"] = (2.4, 2.4)
    paint = 3.0 * np.sin(xx / 9 + np.sin(yy / 23)) + rng.normal(0, 2.8, xx.shape)
    paint -= 13 * (yy / 95) ** 4 + 8 * np.exp(-xx / 4)
    images["door"] = Image.fromarray(np.uint8([152, 163, 173] + paint[:, :, None]))
    return Atlas(
        512,
        images,
        {
            "lime": (223, 207, 165),
            "oxide": (161, 84, 68),
            "cream": (230, 217, 180),
            "plinth": (108, 99, 90),
            "oak": (75, 62, 51),
            "iron": (71, 76, 77),
            "enamel": (224, 187, 95),
            "tram-red": (157, 57, 48),
            "door-edge": (108, 121, 134),
            "rim": (173, 180, 177),
            "glass": (66, 76, 77),
            "sash": (132, 136, 125),
            "reveal": (122, 116, 100),
        },
    )


def rect(cx, bottom, width, height):
    return arch(cx, bottom, width, height, "square")


def arc_window(wall, cx, sill, width, height, rise, trim, frame=0.11):
    """Segmental head and recessed glazing; the jamb hides the bars in oblique views."""

    def outline(w, z, h):
        dx = np.linspace(w / 2, -w / 2, 13)
        crown = z + h - rise * (dx / (w / 2)) ** 2
        return np.array([(cx - w / 2, z), (cx + w / 2, z), *zip(cx + dx, crown)])

    outer = outline(width, sill, height)
    inner = outline(width - 2 * frame, sill + frame, height - 2 * frame)
    pane = Polygon(inner)
    wall.cuts.append(Polygon(outer))
    wall.strip(outer, inner, 0, 0.065, trim)
    wall.strip(inner, inner, 0.065, -0.22, "reveal")
    wall.fill(pane, "glass", -0.22)
    for x in np.linspace(cx - width / 2, cx + width / 2, 6)[1:-1]:
        bar = Polygon(rect(x, sill, 0.038, height))
        wall.fill(pane.intersection(bar), "sash", -0.155)
    for z in np.arange(sill + 0.57, sill + height - 0.2, 0.54):
        wall.fill(pane.intersection(Polygon(rect(cx, z, width, 0.033))), "sash", -0.17)
    wall.ledge(cx, sill - 0.035, width + 0.10, 0.085, 0.13, trim)


def face_clock(wall, x, z):
    a = np.arange(48) * math.tau / 48
    circle = np.column_stack((np.cos(a), np.sin(a)))

    def rim(r):
        return circle * r + [x, z]

    wall.relief(rim(1.43), 0.042, "oxide")
    wall.relief(rim(1.00), 0.085, "cream", 0.042)
    wall.relief(rim(0.82), 0.18, "iron", 0.085)
    wall.fill(Polygon(rim(0.76)), "shed-clock", 0.19, (x - 0.76, z - 0.76, 1.52, 1.52))


def folding_bay(wall, x0, x1, cx, head, number, foot):
    # The diagonally pressed steel facets carry the light as the player walks
    # past. The larger recess behind the bank supplies the dark gaps round them.
    for left, right in [(x0 + 0.045, cx - 0.021), (cx + 0.021, x1 - 0.045)]:
        leaf = rect((left + right) / 2, foot, right - left, head - foot - 0.055)
        wall.strip(leaf, leaf, -0.25, -0.14, "door-edge")
        levels = np.linspace(foot, head - 0.055, 5)
        for low, high in pairwise(levels):
            corners = np.array([(left, low), (right, low), (right, high), (left, high)])
            middle = corners.mean(0)
            crest = wall.lift([middle], -0.115)[0]
            for a, b in zip(corners, np.roll(corners, -1, axis=0)):
                points = np.array([a, b, middle])
                uv = np.column_stack(
                    ((points[:, 0] - left) / (right - left), (levels[-1] - points[:, 1]) / (levels[-1] - foot))
                )
                wall.mesh.face([*wall.lift([a, b], -0.14), crest], "door", uv)
    slot = rect(cx, head - 0.49, 0.63, 0.49)
    wall.relief(slot, -0.065, "door-edge", -0.14)
    wall.fill(Polygon(rect(cx, head - 0.42, 0.48, 0.38)), "iron", -0.059)
    # Strap hinges run alongside the narrow fixed steel posts. A few have an inset wicket.
    wall.relief(rect(x0, foot, 0.095, head - foot), -0.035, "door-edge", -0.25)
    for z in (foot + 0.68, head - 0.58):
        wall.relief(rect(x0 + 0.06, z, 0.095, 0.22), 0.003, "rim", -0.09)
    if number in (1, 5, 6, 10, 16):
        side = cx - 0.62
        wall.relief(rect(side, foot, 0.94, 2.22), -0.065, "door-edge", -0.14)
        wall.relief(rect(side, foot + 0.04, 0.88, 2.13), -0.041, "door", -0.065)
        wall.relief(rect(side + 0.29, foot + 1.08, 0.14, 0.035), 0.035, "iron", -0.041)
        if number == 1:
            w, h, z = 0.52, 0.58, foot + 1.34
            wall.fill(Polygon(rect(side, z, w, h)), "visitor", -0.030, (side - w / 2, z, w, h))
    z, w = head + 0.81, 0.29 if number < 10 else 0.34
    wall.fill(Polygon(rect(cx, z, w, 0.28)), f"track-{number}", 0.065, (cx - w / 2, z, w, 0.28))


def shed_front(mesh, index, shed):
    left, right, ridge, low_l, low_r, peak, head, tracks = shed

    def point(x, z):
        return [x, -0.769 + 0.00235 * x, z]

    foot = 1.35 if index < 2 else 0.12
    wall = Plane(
        mesh,
        np.array(
            [point(left, -1), point(right, -1), point(right, low_r), point(ridge, peak), point(left, low_l)]
        ),
    )
    cx = ridge - left
    width = right - left
    # Cream tympanum within the red horizontal and raking bands.
    for a, b in [((0, low_l), (cx, peak)), ((cx, peak), (width, low_r))]:
        x, z = a
        u, h = b
        wall.relief([(x, z - 0.60), (u, h - 0.60), (u, h - 0.18), (x, z - 0.18)], 0.032, "oxide")
        eave = np.array([a, b, (u, h + 0.10), (x, z + 0.10)])
        wall.relief(eave, 0.4, "oak", -0.02)
        for t in (0.24, 0.73):
            wall.ledge(x * (1 - t) + u * t, z * (1 - t) + h * t - 0.22, 0.15, 0.22, 0.29, "oak")
    wall.bands.append((-1.1, foot + 1.19, "oxide"))
    band_z = head + 0.73
    wall.ledge(width / 2, band_z, width, 0.44, 0.036, "oxide")
    if index == 1:
        face_clock(wall, cx, head + 2.43)
    else:
        sill = band_z + 0.37
        arc_window(wall, cx, sill, 2.75, peak - 0.79 - sill, 0.31, "oxide", frame=0.22)
    centres = np.array(tracks) - left
    edges = [
        max(0.20, centres[0] - 1.58),
        *((centres[:-1] + centres[1:]) / 2),
        min(width - 0.20, centres[-1] + 1.58),
    ]
    bank = rect((edges[0] + edges[-1]) / 2, -0.8, edges[-1] - edges[0], head + 0.8)
    wall.cuts.append(Polygon(bank))
    wall.strip(bank, bank, 0, -0.32, "reveal")
    wall.fill(Polygon(bank), "iron", -0.32)
    for j, c in enumerate(centres):
        folding_bay(wall, edges[j], edges[j + 1], c, head, 5 * index + j + 1, foot)
    wall.finish("shed-lime")
    if index < 3:
        # Drain and iron access rungs on the piers separating neighbouring sheds.
        x = width - 0.20
        rod(mesh, *wall.lift([(x, foot + 0.2), (x, low_r - 0.18)], 0.11), 0.075, "rim", 8)
        if index == 0:
            for u in (x - 0.42, x - 0.04):
                rod(mesh, *wall.lift([(u, foot + 0.65), (u, low_r + 0.12)], 0.19), 0.022, "iron")
            for z in np.arange(foot + 0.85, low_r + 0.1, 0.31):
                rod(mesh, *wall.lift([(x - 0.42, z), (x - 0.04, z)], 0.19), 0.017, "iron")


def glazed_rooflight(face):
    # Clip in plan, preserving the original profile and a common glazing grid as
    # the survey splits each sloping pane into several irregular polygons.
    ring = face.lift(np.array(face.shape.exterior.coords)[:-1])
    plan = Polygon(ring[:, :2]).buffer(0)
    dx, dy = 0.74, 1.10
    nx, ny, nz = face.normal
    if nz < 0.1 or plan.is_empty:
        face.finish("rim")
        return
    x0, y0, x1, y1 = plan.bounds
    for i in range(math.floor(x0 / dx), math.ceil(x1 / dx)):
        for j in range(math.floor(y0 / dy), math.ceil(y1 / dy)):
            x, y = i * dx, j * dy
            for piece in polygons(plan.intersection(box(x, y, x + dx, y + dy))):
                for tri in shapely.get_parts(shapely.constrained_delaunay_triangles(piece)):
                    xy = np.array(orient(tri, 1).exterior.coords)[:3]
                    z = ring[0, 2] - ((xy[:, 0] - ring[0, 0]) * nx + (xy[:, 1] - ring[0, 1]) * ny) / nz
                    uv = np.column_stack(((xy[:, 0] - x) / dx, 1 - (xy[:, 1] - y) / dy))
                    face.mesh.face(np.column_stack((xy, z)), "shed-light", np.clip(uv, 0, 1))


def decorate(face, index, kind, ring, ident):
    if index in FRONT:
        return
    if any(start <= index <= end for start, end in LANTERNS):
        if kind == 1:
            glazed_rooflight(face)
        else:
            face.finish("rim")
        return
    if kind == 1:
        face.finish("shed-felt" if index not in (567, 572, 577, 582, 587, 592) else "rim")
        return

    lo, bottom, hi, top = face.shape.bounds
    width = hi - lo
    if index in (486, 599):  # Cukrovarnická climbs beside the southernmost shed.
        count = 12 if index == 486 else 5
        for n in range(count):
            x = lo + (n + 0.5) * width / count
            sill = 3.76 if index == 486 else 4.59
            arc_window(face, x, sill, 2.16, top - 0.42 - sill, 0.28, "cream")
        face.ledge((lo + hi) / 2, top - 0.23, width, 0.17, 0.16, "cream")
        rod(face.mesh, *face.lift([(lo, top - 0.045), (hi, top - 0.045)], 0.20), 0.09, "iron", 8)
        face.bands.append((-4, min(bottom + 0.72, 4.0), "plinth"))
        face.finish("oxide")
        return
    # The rear walls on Strmá and the low service wing beside Na Ořechovce
    # follow their separate footprints and sill levels as the street falls.
    if index in (111, 269, 404, 554, 494, 495, 497, 499):
        count = max(1, round(width / 4.2))
        sill = 1.6 if index in (494, 495, 497, 499) else max(bottom + 1.7, 3.0)
        head = 4.36 if index in (494, 495, 497, 499) else min(top - 1.4, 6.65)
        for n in range(count):
            arc_window(
                face,
                lo + (n + 0.5) * width / count,
                sill,
                min(2.05, width / count - 0.62),
                head - sill,
                0.22,
                "cream",
            )
        face.bands.append((-4, bottom + 0.8, "plinth"))
        face.finish("oxide" if index not in (494, 495, 497, 499) else "shed-lime")
        return
    face.finish("lime" if top - bottom > 2.3 else "rim")


def museum_sign(mesh):
    # The open sign frame over bays 4 and 5, with a red tram and cut-out gilt letters.
    # Both feet stand between the tracks, close to the front wall.
    depth = -1.60
    for x in (-28.48, -23.64):
        rod(mesh, (x, depth, 1.65), (x, depth, 10.74), 0.052, "rim", 8)
    for z in (10.02, 10.68):
        rod(mesh, (-30.14, depth, z), (-23.61, depth, z), 0.033, "iron")
    letters = {
        "M": [[(0, 0), (0, 1), (0.48, 0.27), (1, 1), (1, 0)]],
        "U": [[(0, 1), (0, 0.22), (0.19, 0), (0.78, 0), (1, 0.22), (1, 1)]],
        "Z": [[(0, 1), (1, 1), (0, 0), (1, 0)]],
        "E": [[(1, 1), (0, 1), (0, 0), (1, 0)], [(0, 0.52), (0.75, 0.52)]],
    }
    for i, letter in enumerate("MUZEUM"):
        for stroke in letters[letter]:
            points = [(-30.05 + i * 0.65 + u * 0.48, depth - 0.07, 10.05 + v * 0.59) for u, v in stroke]
            for a, b in pairwise(points):
                rod(mesh, a, b, 0.039, "enamel", 5)
    x = -24.44
    mesh.box(x - 0.51, depth - 0.08, x + 0.51, depth + 0.025, 8.94, 10.76, "cream")
    mesh.box(x - 0.47, depth - 0.11, x + 0.47, depth - 0.075, 9.05, 9.71, "tram-red")
    for offset in (-0.23, 0.23):
        mesh.box(x + offset - 0.19, depth - 0.11, x + offset + 0.19, depth - 0.075, 9.81, 10.35, "glass")
    mesh.box(x - 0.29, depth - 0.105, x + 0.29, depth - 0.075, 10.46, 10.62, "iron")


def finish(mesh):
    for index, shed in enumerate(SHEDS):
        shed_front(mesh, index, shed)
    museum_sign(mesh)


if __name__ == "__main__":
    print(json.dumps(build(SITE, textures(), square_crs()), separators=(",", ":")))
