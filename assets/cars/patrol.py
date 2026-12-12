"""Marked Prague patrol cars. Optional argument after -- is police or police_city.
blender -b --factory-startup --python-exit-code 1 -P assets/cars/patrol.py
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import avanta
from coachwork import export, finish, screens, side_windows, steps
from sedan_surfaces import FINISHES, curve, lerp, smooth

FINISHES.update(
    PatrolNavy="#234574",
    PatrolWhite="#e9ebe7",
    BeaconLens="#365d91",
    BeaconLED="#a8c1c9",
    Blue="#1d4fa3",
    Yellow="#d4e02b",
    Bar="#1b1f2a",
)
# The white saloon has its own wheelbase and a shorter roof than the national estate.
AXLES = (1.53, -1.55)
HINGE, POST, LATCH, DECK = 0.9, -0.20, -1.29, -1.562


def patrol_section(x, z, axles):
    # Shallower draw below the decals, with one fold along the sill.
    h = (z - avanta.foot(x)) / (avanta.belt(x) - avanta.foot(x))
    inner = smooth((x + 0.93) / 0.30) * smooth((1.1 - x) / 0.32)
    step = smooth((h - 0.135) / 0.084) * (1 - smooth((h - 0.245 + 0.038 * x) / 0.163))
    return avanta.width(x, z, axles=axles) + inner * (
        0.017 * step + 0.006 * math.exp(-(((h - 0.38) / 0.152) ** 2))
    )


def width(x, z):
    return patrol_section(x, z, AXLES)


def estate_width(x, z):
    return patrol_section(x, z, avanta.AXLES)


def roof(t, q):
    x = lerp(0.102, -0.957, t)
    w = curve([(0, 0.628), (0.29, 0.679), (0.58, 0.688), (0.83, 0.672), (1, 0.611)], t)
    z = curve([(0, 1.346), (0.22, 1.392), (0.49, 1.42), (0.72, 1.405), (0.9, 1.367), (1, 1.322)], t)
    return Vector(
        (
            x + (0.133 * (1 - t) ** 4 - 0.079 * t**4) * (1 - q * q),
            q * w,
            z + 0.029 * (1 - q**8) + 0.018 * (1 - q * q),
        )
    )


def boot(t, q):
    # The glass meets the whole width of the leading edge. Roll the last few
    # centimetres into a small ducktail above the registration recess.
    z = avanta.belt(DECK)
    base = Vector((DECK - 0.102 * (1 - q * q), q * width(DECK, z), z + 0.026 * (1 - q * q)))
    p = base.lerp(avanta.cap(-1, q, avanta.cap_top(-1, q)), t)
    p.z += (0.013 * math.sin(math.pi * t) + 0.032 * math.exp(-(((t - 0.86) / 0.089) ** 2))) * (1 - q**4)
    return p


def cabin(body, doors):
    def screen(k, q, v):
        if k > 0:
            return avanta.bonnet(0, q).lerp(roof(0, q), v) + Vector(
                (0.027 * (1 - q * q), 0.016 * q, 0)
            ) * math.sin(math.pi * v)
        return boot(0, q).lerp(roof(1, q), v) + Vector(
            (-0.036 * (1 - q * q), 0.016 * q, 0.048 + 0.014 * (1 - q * q))
        ) * math.sin(math.pi * v)

    screens(body, screen, rake=(1.61, 1.75))
    body.patch("Paint", 17, 16, lambda t, v: roof(t, 2 * v - 1), (0, 0, 1))
    body.patch("Seat", 9, 6, lambda t, v: roof(t, 2 * v - 1) - Vector((0, 0, 0.03)), (0, 0, -1))
    body.grid(
        "Paint",
        [0, 0.17, 0.39, 0.61, 0.742, 0.805, 0.86, 0.91, 0.96, 1],
        [math.sin(math.pi * (t - 0.5)) for t in steps(32)],
        boot,
        (0, 0, 1),
    )
    spans = [(avanta.COWL, HINGE, 0, 0.036), (HINGE, POST, 0.036, 0.366), (POST, LATCH, 0.366, 0.891)]
    for s in (-1, 1):
        side_windows(body, doors, s, spans, avanta.belt, width, roof)

        def sail(u, v):
            x = lerp(LATCH, DECK, u)
            p = Vector((x, s * width(x, avanta.belt(x)), avanta.belt(x))).lerp(roof(lerp(0.891, 1, u), s), v)
            return p + Vector((0, s * (0.016 + 0.015 * math.sin(math.pi * u)), 0.048 * u)) * math.sin(
                math.pi * v
            )

        body.patch("Paint", 8, 10, sail, (0, s, 0.5))
        body.box("DoorTrim", (POST, s * 0.75, 0.628), (0.093, 0.066, 0.747))
        body.tube("DoorSeam", [sail(0, v) + Vector((0, s * 0.003, 0)) for v in steps(9)], 0.0035, 5)
        body.tube("DoorSeam", [boot(t, 0.656 * s) + Vector((0, 0, 0.002)) for t in steps(11)], 0.0035, 5)
        body.tube("Trim", [roof(t, 0.91 * s) + Vector((0, 0, 0.003)) for t in steps(15)], 0.005, 5)
    body.patch(
        "RedLens",
        8,
        1,
        lambda u, v: screen(-1, 0.494 * (u - 0.5), 0.126 + 0.036 * v) - Vector((0, 0, 0.016)),
        (-1, 0, 1),
    )
    body.ellipsoid("Trim", roof(0.895, 0), (0.081, 0.031, 0.042), 12, 5)


def lettering(mesh, word, span, mat, project, out):
    """Keep the triangulated lettering in its parent panel, including moving doors."""
    font = bpy.data.curves.new("Vinyl", "FONT")
    font.body, font.align_x, font.resolution_u = word, "CENTER", 2
    for path in (
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ):
        if Path(path).exists():
            font.font = bpy.data.fonts.load(path, check_existing=True)
            break
    text = bpy.data.objects.new("Outlines", font)
    bpy.context.collection.objects.link(text)
    bpy.context.view_layer.update()
    shape = bpy.data.meshes.new_from_object(text.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    scale = span / (max(v.co.x for v in shape.vertices) - min(v.co.x for v in shape.vertices))
    first = len(mesh.points)
    mesh.points.extend(Vector(project(v.co.x * scale, v.co.y * scale)) for v in shape.vertices)
    shape.calc_loop_triangles()
    for tri in shape.loop_triangles:
        ids = [first + i for i in tri.vertices]
        a, b, c = (mesh.points[i] for i in ids)
        if (b - a).cross(c - a).dot(Vector(out)) < 0:
            ids.reverse()
        mesh.faces.append(ids)
        mesh.finishes.append(mat)
    bpy.data.objects.remove(text, do_unlink=True)
    bpy.data.curves.remove(font)
    bpy.data.meshes.remove(shape)


def lightbar(body, top):
    # Roof pads, folded aluminium base and slim lens sections. The two
    # outer modules turn across the ends of the bar.
    x = -0.25
    t = 0.349 if top is roof else 0.247
    z = top(t, 0).z + 0.071
    for s in [-1, 1]:
        low = top(t, 0.691 * s).z - 0.014
        body.box("Trim", (x, s * 0.46, (z + low) / 2), (0.17, 0.089, z - low))
        body.box("RubStrip", (x, s * 0.46, low + 0.011), (0.215, 0.12, 0.021))

    def ring(a, dx, w, h):
        def soft(k):
            return math.copysign(abs(k) ** 0.31, k)

        return Vector((x + dx * soft(math.cos(a)), w * soft(math.sin(a)), z + h))

    profiles = [
        (0.103, 0.609, -0.006),
        (0.136, 0.654, 0.012),
        (0.136, 0.654, 0.024),
        (0.124, 0.65, 0.089),
        (0.101, 0.615, 0.101),
    ]
    for mat, base, upper in zip(["Bar", "Trim", "BeaconLens", "DarkChrome"], profiles, profiles[1:]):
        body.patch(
            mat,
            32,
            1,
            lambda u, v: ring(u * math.tau, *base).lerp(ring(u * math.tau, *upper), v),
            lambda u, v: (math.cos(u * math.tau), math.sin(u * math.tau), 0),
        )
    for k, index in [(-1, 0), (1, -1)]:
        body.patch(
            "Bar" if k < 0 else "DarkChrome",
            32,
            1,
            lambda u, v: Vector((x, 0, z + profiles[index][2])).lerp(ring(u * math.tau, *profiles[index]), v),
            (0, 0, k),
        )
        body.box("Bar", (x + k * 0.131, 0, z + 0.056), (0.014, 0.417, 0.058))
        for s in (-1, 1):
            for i in range(5):
                y = s * (0.247 + i * 0.072)
                dx = 0.134 * (1 - (abs(y) / 0.65) ** 6.45) ** 0.155
                body.box("BeaconLED", (x + k * dx, y, z + 0.055), (0.009, 0.051, 0.026))
    body.box("RubStrip", (x, 0, z + 0.103), (0.201, 0.394, 0.007))


def flanks(body, doors, city):
    section = width if city else estate_width
    axles = AXLES if city else avanta.AXLES
    hinge, post, latch = (HINGE, POST, LATCH) if city else (avanta.HINGE, avanta.POST, avanta.LATCH)
    ink = "PatrolNavy" if city else "Blue"
    for s in (-1, 1):
        front, rear = doors[1 + (s < 0)], doors[3 + (s < 0)]

        def surface(x, z, d=0.006):
            return Vector((x, s * (section(x, z) + d), z))

        def shoulder(x):
            # Follow the falling bonnet crease down to the corner lens.
            arch = (0.025 if city else 0.057) * smooth((x - 0.98) / 0.33)
            return 0.746 - 0.017 * x + arch - 0.096 * smooth((x - 1.64) / 0.29)

        def stripe(x, v):
            # Leave a narrow painted return round the wheel openings.
            r = min(abs(x - a) for a in axles)
            low = max(0.535 - 0.015 * x, 0.31 + math.sqrt(max(0, 0.387**2 - r * r)))
            return surface(x, lerp(low, shoulder(x), v))

        for mesh, lo, hi in [
            (body, avanta.BACK + 0.019, latch),
            (rear, latch, post),
            (front, post, hinge),
            (body, hinge, avanta.FRONT - 0.021),
        ]:
            lo += 0.006
            hi -= 0.006
            count = math.ceil((hi - lo) / (0.048 if mesh is body else 0.11))
            mesh.grid(ink, [lerp(lo, hi, t) for t in steps(count)], steps(6 if lo > 0.8 else 3), stripe, (0, s, 0))
            if city:
                for j in range(-16, 17):
                    start, end = max(lo, j * 0.129), min(hi, (j + 1) * 0.129)
                    if start < end:
                        mesh.patch(
                            "PatrolWhite" if j % 2 else ink,
                            6 if start > 1.64 else 3,
                            2,
                            lambda u, v: surface(
                                lerp(start, end, u), shoulder(lerp(start, end, u)) + 0.045 * v
                            ),
                            (0, s, 0),
                        )
            elif mesh is body:
                for j in range(-7, 7):
                    start, end = max(lo, 0.342 * j), min(hi, 0.342 * j + 0.165)
                    if start < end:
                        mesh.patch(
                            "Yellow",
                            4,
                            3,
                            lambda u, v: stripe(lerp(start, end, u), v) + Vector((0, s * 0.003, 0)),
                            (0, s, 0),
                        )
        centre = (hinge + post) / 2
        lettering(
            front,
            "MĚSTSKÁ POLICIE" if city else "POLICIE",
            0.916 if city else 0.789,
            "PatrolWhite",
            lambda u, v: surface(
                centre - s * u, (0.595 if city else 0.571) + v - 0.017 * (centre - s * u), 0.012
            ),
            (0, s, 0),
        )
        lettering(
            rear,
            "HL. M. PRAHY" if city else "POMÁHAT A CHRÁNIT",
            0.559 if city else 0.701,
            "PatrolWhite",
            lambda u, v: surface(post - 0.464 - s * u, 0.631 + v - 0.017 * (post - 0.464 - s * u), 0.012),
            (0, s, 0),
        )
        lettering(
            body,
            "156" if city else "158",
            0.169,
            "PatrolNavy",
            lambda u, v: surface(-1.869 - s * u, 0.815 + v, 0.008),
            (0, s, 0),
        )


def markings(body, doors, city):
    flanks(body, doors, city)

    def hood(u, v):
        return avanta.bonnet(0.574 - v, u / 0.812) + Vector((0, 0, 0.007))

    lettering(body, "POLICIE", 0.771, "PatrolNavy", hood, (1, 0, 1))
    if city:
        lettering(body, "MĚSTSKÁ", 0.472, "PatrolNavy", lambda u, v: hood(u, v + 0.182), (1, 0, 1))
    for s in [-1, 1]:
        for mat, lo, hi in [
            ("PatrolNavy" if city else "Blue", 0.674, 0.845),
            ("PatrolWhite" if city else "Yellow", 0.623, 0.663),
        ]:
            body.patch(
                mat,
                12,
                3,
                lambda u, v: (
                    avanta.bonnet(0.035 + 0.881 * u, s * (lerp(lo, hi, v) - 0.145 * u)) + Vector((0, 0, 0.005))
                ),
                (0, 0, 1),
            )
    # Keep a strip of paint between the bottom of the lettering and the badge.
    lettering(
        body,
        "MĚSTSKÁ POLICIE" if city else "POLICIE",
        0.546 if city else 0.386,
        "PatrolNavy",
        lambda u, v: avanta.cap(-1, -u / 0.823, 0.881 + v, 0.008),
        (-1, 0, 0),
    )


def make(city):
    if city:
        parts = avanta.panels(axles=AXLES, hinge=HINGE, post=POST, latch=LATCH, section=width, cabin=cabin)
        pivots = [(HINGE, 0.91757113), (POST, 0.91509724)]
    else:
        parts = avanta.panels(section=estate_width)
        pivots = [(avanta.HINGE, 0.91697139), (avanta.POST, 0.91532212)]
    body, ends, doors, mount = parts
    lightbar(body, roof if city else avanta.roof)
    markings(body, doors, city)
    return finish("police_city" if city else "police", body, ends, doors, mount, pivots)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    for name in ("police", "police_city"):
        if not args or name in args:
            export(name, lambda: make(name == "police_city"))
