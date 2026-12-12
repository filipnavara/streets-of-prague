"""Shared Blender panel, glass and export tools for cars with authored finishes."""

import math
from pathlib import Path
import bpy
from mathutils import Vector
from sedan_surfaces import FINISHES, PatchMesh, bake_occlusion, lerp, smooth

HERE = Path(__file__).resolve().parent

FINISHES.update(
    {
        "DoorPaint": "#ffffff",
        "DoorMirror": "#516772",
        "DoorBright": "#bbc0bc",
        "Trim": "#1f2022",
        "GlassSeal": "#24292b",
        "RubStrip": "#313638",
        "DoorTrim": "#282d2e",
        "DoorSeam": "#303637",
        "Seat": "#3a393b",
        "Chrome": "#aeb5b7",
        "DarkChrome": "#666e71",
        "LampHousing": "#222323",
        "Optic": "#c2cccf",
        "Indicator": "#dfa154",
        "RedLens": "#91232d",
        "ProjectorGlass": "#304654",
        "LensBed": "#697478",
    }
)


def steps(n):
    return [i / n for i in range(n + 1)]


def lid_point(t, q, x, height, bow, edge, rim, belt, width):
    """Keep both long edges on their wings and the leading edge on the bumper.

    Only blend in the transverse deviation of the bumper from its own end
    station. Interpolating towards its absolute width pulls the outermost
    sample off the wing as the nose narrows.
    """
    waist = belt(x)
    correction = rim.y - q * width(edge, belt(edge))
    return Vector(
        (
            x + lerp(bow * (1 - q * q), rim.x - edge, t),
            q * width(x, waist) + correction * t**4,
            waist if abs(q) == 1 else height,
        )
    )


class Skin(PatchMesh):
    def grid(self, mat, us, vs, point, out, shading=None):
        # Non-uniform samples cluster on the hard folds and the ends of the arches.
        nu, nv = len(us) - 1, len(vs) - 1
        self.patch(mat, nu, nv, lambda u, v: point(us[round(u * nu)], vs[round(v * nv)]), out, shading)

    def ribbon(self, mat, path, width, out):
        # A strip on an already curved surface. 'width' is a displacement vector.
        self.grid(mat, path, [0, 1], lambda p, v: Vector(p) + Vector(width) * v, out)


def side(
    mesh,
    s,
    start,
    end,
    door,
    *,
    axles,
    arch,
    belt,
    foot,
    width,
    lining,
    radius=0.31,
    cladding=0,
    lift=0,
    handle=None,
):
    """Cut the metal at the actual axles. Use the same sections at each
    door jamb so the reflected horizon runs across the shut line."""

    def bottom(x):
        d = min(abs(x - a) for a in axles)
        if d <= arch:
            return radius + math.sqrt(max(0, arch * arch - d * d))
        return lerp(radius, foot(x), smooth((d - arch) / 0.019))

    cuts = {start, start + 0.012, end - 0.012, end}
    # Above a wheel the arch already supplies a finer grid than the doors need.
    for t in steps(math.ceil((end - start) / 0.113)):
        x = lerp(start, end, t)
        if min(abs(x - a) for a in axles) > arch + 0.085:
            cuts.add(x)
    for a in axles:
        cuts.update(a + arch * math.cos(math.pi * t) for t in steps(24))
        cuts.update(a + k * (arch + gap) for gap in (0.019, 0.042, 0.084) for k in (-1, 1))
    xs = sorted({round(x, 6) for x in cuts if start <= x <= end})
    levels = [
        0,
        0.072,
        0.144,
        0.186,
        0.221,
        0.275,
        0.36,
        0.48,
        0.64,
        0.751,
        0.79,
        0.812,
        0.84,
        0.88,
        0.918,
        0.952,
        0.98,
        1,
    ]

    def skin(x, h):
        z = max(lerp(foot(x), belt(x), h), lerp(bottom(x), belt(x), h * 0.51))
        return Vector((x, s * width(x, z), z))

    def normal(p):
        d = 0.0003
        return Vector(
            (width(p.x - d, p.z) - width(p.x + d, p.z), s * 2 * d, width(p.x, p.z - d) - width(p.x, p.z + d))
        ).normalized()

    mesh.grid("Paint", xs, levels, skin, (0, s, 0), normal)
    # The return rolls under the wheel arch and closes the bottom of the door.
    mesh.grid("Trim", xs, [0, 1], lambda x, t: skin(x, 0) + Vector((0, -s * 0.105 * t, 0.006 * t)), (0, 0, -1))
    for axle in axles:
        if end > axle - arch and start < axle + arch:

            def arc(t, v):
                r = arch + (cladding or 0.031) * v
                x = min(end, max(start, axle + r * math.cos(t)))
                z = radius + math.sqrt(max(0, r * r - (x - axle) ** 2))
                return (x, s * (width(x, z) + 0.002 + 0.005 * math.sin(math.pi * v)), z)

            lo = math.acos(min(1, max(-1, (end - axle) / arch)))
            hi = math.acos(min(1, max(-1, (start - axle) / arch)))
            if hi > lo:
                mesh.grid(
                    "RubStrip" if cladding else "Paint",
                    [lerp(lo, hi, t) for t in steps(math.ceil((hi - lo) * 11))],
                    [0, 0.22, 0.78, 1],
                    arc,
                    (0, s, 0.1),
                )
    if not door:
        return

    # A shallow inner card follows the wheel cut. The edges are shut, even
    # with both doors open, and the window ledge returns towards the seats.
    def card(x, h):
        p = skin(x, h)
        return (x, s * (lining - 0.013 * math.sin(h * math.pi)), p.z)

    mesh.grid("Seat", xs, [0, 0.35, 0.68, 1], card, (0, -s, 0))
    mesh.grid("DoorTrim", xs, [0, 1], lambda x, t: skin(x, 1).lerp(Vector(card(x, 1)), t), (0, 0, 1))
    for x, k in [(start, -1), (end, 1)]:
        mesh.grid("DoorTrim", levels, [0, 1], lambda h, t: skin(x, h).lerp(Vector(card(x, h)), t), (k, 0, 0))
        mesh.grid(
            "DoorSeam",
            levels,
            [0, 1],
            lambda h, t: skin(x, h) + Vector((-k * 0.004 * t, s * 0.002, 0)),
            (0, s, 0),
        )
    mid = (start + end) / 2
    mesh.ellipsoid("DoorTrim", (mid, s * (lining - 0.025), 0.62 + lift), (0.265, 0.051, 0.041), 14, 5)
    mesh.ellipsoid(
        "DoorBright", (end - 0.234, s * (lining - 0.019), 0.794 + lift), (0.062, 0.014, 0.013), 10, 4
    )
    mesh.ribbon(
        "DarkChrome",
        [(x, s * (lining - 0.015), 0.731 + lift) for x in (start + 0.035, end - 0.035)],
        (0, 0, 0.013),
        (0, -s, 0),
    )
    if handle:
        handle(mesh, s, start, end)
        return
    # A painted pull with a rolled upper edge, over an oval finger recess.
    x0 = start + 0.164
    z0 = belt(x0) - 0.138

    def grip(t, v):
        x, z = x0 + 0.067 * math.cos(t) * v, z0 + 0.031 * math.sin(t) * v
        return (x, s * (width(x, z) + 0.002), z)

    mesh.grid("DarkChrome", [math.tau * t for t in steps(16)], [0.01, 1], grip, (0, s, 0))

    def pull(t, a):
        x = x0 + 0.187 * (t - 0.5)
        z = z0 + 0.006 + 0.016 * math.sin(a)
        return (x, s * (width(x, z) + 0.004 + 0.028 * math.sin(math.pi * t) ** 0.55 + 0.011 * math.cos(a)), z)

    mesh.grid(
        "DoorPaint",
        [0, 0.065, 0.19, 0.52, 0.85, 0.96, 1],
        [math.tau * t for t in steps(8)],
        pull,
        lambda u, v: (0, s * math.cos(math.tau * v), math.sin(math.tau * v)),
    )


def glazing(mesh, surface, margins, out, materials, glass="Window", columns=14, rear=False):
    # All four borders share the pane's rounded corners, down to the last sample.
    l, r, b, t = margins
    us = steps(columns)
    vs = [0, 0.02, 0.055, 0.11, 0.26, 0.48, 0.7, 0.84, 0.913, 0.957, 0.985, 1]
    normal = Vector(out).normalized()

    def pane(u, v, d):
        low, high = max(0, 1 - v / 0.11), max(0, 1 - (1 - v) / 0.16)
        inset = 0.022 * (1 - math.sqrt(max(0, 1 - low**2))) + 0.063 * (1 - math.sqrt(max(0, 1 - high**2)))
        uu = lerp(l + inset + d, 1 - r - inset - d, u)
        if rear:
            uu -= 0.167 * v**2 * u
        return Vector(surface(uu, lerp(b + d, 1 - t - d, v))) - normal * (0.002 + 0.48 * d)

    # Carry the header right across the pillars. Pulling the rubbed-black
    # post all the way up to a single roof vertex leaves a pointed tooth.
    lower, upper = b - 0.015, 1 - t + 0.015
    for h, outer, mat in [(lower, 0, materials[0]), (upper, 1, materials[1])]:
        mesh.grid(mat, us, [outer, h], surface, out)
    for along, edge, mat in zip(
        (us, us, vs, vs), (lambda u: (u, 0), lambda u: (u, 1), lambda v: (0, v), lambda v: (1, v)), materials
    ):

        def rim(q, d):
            u, v = edge(q)
            return Vector(surface(u, lerp(lower, upper, v))) if d < 0 else pane(u, v, d)

        mesh.grid(mat, along, [-1, 0], rim, out)
        mesh.grid("GlassSeal", along, [0, 0.012], rim, out)
    mesh.grid(glass, us, vs, lambda u, v: pane(u, v, 0.012), out)


def screens(body, screen, rake=(1.52, 0.87)):
    for k in (1, -1):
        direction = (k, 0, rake[0] if k > 0 else rake[1])
        surf = lambda u, v: screen(k, 2 * u - 1, v)
        glazing(
            body,
            surf,
            (0.048, 0.048, 0.045, 0.045),
            direction,
            ("GlassSeal", "GlassSeal", "Paint", "Paint"),
            "Window" if k > 0 else "RearWindow",
            18,
        )

        def on(q, v, lift=0.001):
            return screen(k, q, v) + Vector(direction).normalized() * lift

        for start, end in [(0.772, -0.038), (-0.104, -0.813)] if k > 0 else [(0.03, 0.61)]:
            body.tube("Trim", [on(lerp(start, end, t), 0.107 + 0.043 * t) for t in steps(9)], 0.009, 5)
            body.tube(
                "RubStrip",
                [on(lerp(start, (start + end) / 2, t), 0.041 + 0.089 * t, 0.012) for t in steps(5)],
                0.009,
                5,
            )
        if k > 0:
            body.patch(
                "GlassSeal",
                6,
                2,
                lambda u, v: on((u - 0.5) * (0.12 + 0.14 * v), 0.80 + 0.156 * v, -0.014),
                direction,
            )


def side_windows(body, doors, s, spans, belt, width, roof, bow=0.016, quarter=False):
    """Each span sets the lower and upper cuts of a window independently."""
    for i, (front, back, a, b) in enumerate(spans):
        m = doors[1 + (s < 0)] if i == 1 else doors[3 + (s < 0)] if i == 2 else body

        def sidepane(u, v):
            x = lerp(front, back, u)
            p = Vector((x, s * width(x, belt(x)), belt(x)))
            q = roof(lerp(a, b, u), s)
            return p.lerp(q, v) + Vector((0, s * bow * math.sin(v * math.pi), 0))

        out = (0, s, 0.36)
        if i == 0:
            m.patch("Paint", 3, 10, sidepane, out)
            continue
        margins = [
            None,
            (0.057, 0.05, 0.035, 0.078),
            (0.044, 0.045, 0.034, 0.078),
            (0.051, 0.131, 0.035, 0.078),
        ][i]
        mats = (
            "GlassSeal",
            "Paint",
            "Paint" if i == 1 else "GlassSeal",
            "Paint" if i == 3 else "GlassSeal",
        )
        glazing(m, sidepane, margins, out, mats, "Window" if i == 1 else "RearWindow", 10, i == 3)
        for h in [0, 1]:
            m.tube(
                "Chrome",
                [
                    sidepane(t, 0.035 if not h else 0.922) + Vector((0, s * 0.005, 0))
                    for t in steps(16)
                    if i != 3 or t < (0.85 if not h else 0.69)
                ],
                0.005,
                5,
            )
        if i == 1 and quarter:
            # A nearly upright divider leaves a triangular pane ahead
            # of the mirror on cars with a long, shallow windscreen.
            m.patch(
                "GlassSeal",
                1,
                7,
                lambda u, v: (
                    sidepane(0.267 + 0.027 * u - 0.209 * v, 0.046 + 0.309 * v) + Vector((0, s * 0.005, 0))
                ),
                out,
            )
        elif i == 1:
            m.patch(
                "GlassSeal",
                4,
                3,
                lambda u, v: (
                    sidepane(0.059 + 0.151 * u * (1 - v), 0.04 + 0.385 * v) + Vector((0, s * 0.004, 0))
                ),
                out,
            )
        if i in (1, 2):
            body.tube("Trim", [sidepane(1, t) - Vector((0, s * 0.062, 0)) for t in steps(5)], 0.043, 8)


def panorama(body, roof):
    # The two pieces of the panoramic roof actually replace the sheet metal.
    # A narrow transverse beam divides the sliding and fixed glazing.
    ts = [
        0,
        0.057,
        0.086,
        0.102,
        0.127,
        0.211,
        0.309,
        0.398,
        0.462,
        0.477,
        0.548,
        0.657,
        0.731,
        0.76,
        0.778,
        0.82,
        0.87,
        0.94,
        1,
    ]
    qs = [
        -1,
        -0.98,
        -0.944,
        -0.887,
        -0.792,
        -0.737,
        -0.702,
        -0.56,
        -0.39,
        -0.2,
        0,
        0.2,
        0.39,
        0.56,
        0.702,
        0.737,
        0.792,
        0.887,
        0.944,
        0.98,
        1,
    ]
    for a, b, material in [
        (0, 0.086, "Paint"),
        (0.086, 0.102, "GlassSeal"),
        (0.102, 0.462, "RearWindow"),
        (0.462, 0.477, "Trim"),
        (0.477, 0.76, "RearWindow"),
        (0.76, 0.778, "GlassSeal"),
        (0.778, 1, "Paint"),
    ]:
        along = [t for t in ts if a <= t <= b]
        if material == "Paint":
            body.grid(material, along, qs, roof, (0, 0, 1))
        else:
            body.grid(material, along, [q for q in qs if abs(q) <= 0.702], roof, (0, 0, 1))
            for s in (-1, 1):
                body.grid("GlassSeal", along, [s * 0.702, s * 0.737], roof, (0, 0, 1))
                body.grid("Paint", along, [s * q for q in qs if q >= 0.737], roof, (0, 0, 1))
    # Headliner wraps the aperture, leaving the interior open to the glass.
    for a, b, c, d in [(0, 0.102, -1, 1), (0.76, 1, -1, 1), (0.102, 0.76, -1, -0.695), (0.102, 0.76, 0.695, 1)]:
        body.patch(
            "Seat", 7, 5, lambda t, q: roof(lerp(a, b, t), lerp(c, d, q)) - Vector((0, 0, 0.032)), (0, 0, -1)
        )


def spoiler(body, roof, depth=0.155):
    # A thin hollow spoiler over a black underside and a separate high stop light.
    def lip(q, v):
        return roof(1, q) + Vector((-depth * v * (1 - 0.65 * q**4), 0, -0.013 * v * v))

    body.grid("Paint", [2 * t - 1 for t in steps(22)], steps(3), lip, (0, 0, 1))
    body.grid(
        "Trim",
        [2 * t - 1 for t in steps(22)],
        [0, 1],
        lambda q, v: lip(q, v) - Vector((0, 0, 0.024)),
        (0, 0, -1),
    )
    body.grid(
        "Trim",
        [2 * t - 1 for t in steps(22)],
        [0, 1],
        lambda q, v: lip(q, 1) - Vector((0, 0, 0.024 * v)),
        (-1, 0, 0),
    )
    body.patch(
        "RedLens",
        8,
        1,
        lambda u, v: lip((u - 0.5) * 0.57, 1) - Vector((0.003, 0, 0.004 + 0.015 * v)),
        (-1, 0, 0),
    )


def mirror(m, s, position=(0.786, 0.966, 1.008)):
    x, y, z = position
    centre = Vector((x, s * y, z))
    m.tube(
        "Trim",
        [
            (x + 0.069, s * (y - 0.144), z - 0.082),
            (x + 0.053, s * (y - 0.096), z - 0.047),
            (x + 0.011, s * (y - 0.028), z - 0.015),
        ],
        0.027,
        8,
    )
    rows = [
        (0.085, 0.012, 0.014),
        (0.075, 0.067, 0.039),
        (0.047, 0.101, 0.054),
        (0.006, 0.112, 0.062),
        (-0.035, 0.112, 0.061),
        (-0.058, 0.103, 0.057),
        (-0.067, 0.096, 0.050),
        (-0.062, 0.087, 0.043),
    ]

    def shape(x):
        return math.copysign(abs(x) ** 0.75, x)

    def ring(i, a):
        x, w, h = rows[i]
        y = w * shape(math.cos(a))
        return centre + Vector((x - 0.22 * y, s * y, h * shape(math.sin(a)) + 0.053 * y))

    for j in range(2):
        angles = [math.pi * (j + t) for t in steps(10)]
        m.grid(
            "Trim" if j else "Paint",
            list(range(6)),
            angles,
            ring,
            lambda u, v: (0.6 - u, s * math.cos(math.pi * (j + v)), math.sin(math.pi * (j + v))),
        )
        m.grid("GlassSeal", [5, 6, 7], angles, ring, (-1, 0, 0))
    m.patch(
        "DoorMirror",
        20,
        1,
        lambda u, v: (centre + Vector((-0.069, 0, 0))).lerp(ring(7, u * math.tau), v),
        (-1, 0, 0),
    )
    m.tube("Optic", [ring(2, t * 1.14) + Vector((0.003, 0.002 * s, 0)) for t in steps(7)], 0.005, 5)


def side_lamps(m, at, s, rows, layers, front):
    """Columns run outwards along the car, with independent upper/lower cuts.
    The optics are nested in the same curved housing as its dark perimeter."""

    def sample(t, v, d):
        f = min(len(rows) - 1.00001, t * (len(rows) - 1))
        i = int(f)
        q, low, high = [lerp(a, b, f - i) for a, b in zip(rows[i], rows[i + 1])]
        return at(s * q, lerp(low, high, v), d)

    out = (1 if front else -1, s * 0.52, 0.14)
    n = (len(rows) - 1) * 3
    for mat, a, b, c, d, depth in layers:
        m.patch(
            mat,
            max(2, round(n * (b - a))),
            max(1, round((d - c) * 4)),
            lambda u, v: sample(lerp(a, b, u), lerp(c, d, v), depth),
            out,
        )
    # Seal the edges of the lens back to the wing. A thin upper lip casts
    # a shadow across the edge of the optic when the sun is overhead.
    for edge in [0, 1]:
        m.patch("Trim", n, 1, lambda u, v: sample(u, edge, 0.014 * v), (0, 0, edge * 2 - 1))
        m.patch("Trim", 1, 3, lambda u, v: sample(edge, v, 0.014 * u), (0, s * (edge * 2 - 1), 0))
    return sample


def rear_optic(m, sample, s, cells, columns=15):
    """Draw reflector bowls on the local axes of a wraparound combination lamp.
    A bright chamfer surrounds each inset cell under a single bowed cover."""
    out = (-1, s * 0.52, 0.08)
    for u0, v0, rx, ry, material in cells:

        def ring(t, r, depth):
            def rounded(a):
                return math.copysign(abs(a) ** 0.59, a)

            a = t * math.tau
            return sample(u0 + rx * r * rounded(math.cos(a)), v0 + ry * r * rounded(math.sin(a)), depth)

        for mat, r0, r1, d0, d1 in [
            ("LampHousing", 1, 0.86, 0.021, 0.033),
            ("LensBed", 0.86, 0.71, 0.033, 0.026),
            (material, 0.71, 0.36, 0.026, 0.029),
        ]:
            m.patch(mat, 12, 1, lambda u, v: ring(u, lerp(r0, r1, v), lerp(d0, d1, v)), out)
        m.patch(material, 12, 1, lambda u, v: ring(u, 0.36 * v, 0.031 - 0.002 * v), out)
    m.patch(
        "LensCover",
        columns,
        5,
        lambda u, v: sample(u, v, 0.035 + 0.012 * math.sin(math.pi * u) * math.sin(math.pi * v)),
        out,
    )


def finish(name, body, ends, doors, mount, pivots):
    root = body.build(name)
    trim = ends.build(name + "_street_trim")
    trim["headlamp"] = mount
    for i, mesh in doors.items():
        x, y = pivots[0 if i < 3 else 1]
        pivot = (x, y if i % 2 else -y, 0)
        door = mesh.build(name + "_door" + str(i), pivot)
        door.parent = root
    bpy.context.view_layer.update()
    objects = [root, *root.children, trim]
    bake_occlusion(objects)
    for obj in objects:
        # A door jamb can shade the last sample on the outside of a door.
        # Keep the seam narrow: the broad paint should carry the sky across it.
        mesh = obj.data
        shade = mesh.attributes["_CAVITY"].data
        painted = {
            i
            for face in mesh.polygons
            if mesh.materials[face.material_index].name == "Paint"
            for i in face.vertices
        }
        for i in painted:
            shade[i].value = max(0.92, shade[i].value)
    # Store the surface response in the portable asset, too. The game uses
    # the material names to select its existing car finishes.
    for mat in bpy.data.materials:
        if not mat.node_tree:
            continue
        p = mat.node_tree.nodes.get("Principled BSDF")
        if mat.name in ("Paint", "DoorPaint"):
            p.inputs["Roughness"].default_value = 0.31
            p.inputs["Metallic"].default_value = 0.28
        elif mat.name in ("Chrome", "DarkChrome", "DoorMirror", "DoorBright"):
            p.inputs["Metallic"].default_value = 0.72
            p.inputs["Roughness"].default_value = 0.26
        elif mat.name in ("Window", "RearWindow", "LensCover"):
            p.inputs["Roughness"].default_value = 0.16
            p.inputs["Alpha"].default_value = {"Window": 0.46, "RearWindow": 0.69, "LensCover": 0.1}[mat.name]
            mat.surface_render_method = "BLENDED"
        elif mat.name in ("RedLens", "Tail", "Lamp", "Optic", "ProjectorGlass"):
            p.inputs["Roughness"].default_value = 0.19
    return root


def export(name, make):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    make()
    out = HERE.parents[1] / "public" / f"{name}-street.glb"
    bpy.ops.export_scene.gltf(
        filepath=str(out),
        export_format="GLB",
        export_texcoords=False,
        export_normals=True,
        export_meshopt_compression_enable=True,
        export_meshopt_extension="EXT_meshopt_compression",
        export_attributes=True,
        export_extras=True,
        export_yup=True,
        export_animations=False,
        export_cameras=False,
        export_lights=False,
    )
    print(out, out.stat().st_size)
