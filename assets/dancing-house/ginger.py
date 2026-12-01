"""Ginger's double curtain, floor edges and splayed concrete legs, in game metres."""

import math

import numpy as np
from PIL import Image, ImageDraw
from scipy.interpolate import PchipInterpolator

from craft import rod


COLORS = {
    "ginger-aluminium": (176, 187, 184),
    "ginger-dark-frame": (90, 103, 105),
    "ginger-floor": (225, 228, 213),
    "ginger-soffit": (187, 193, 184),
    "ginger-leg": (228, 224, 207),
    "ginger-leg-base": (181, 178, 165),
    "ginger-roof": (119, 124, 121),
    "ginger-light": (220, 218, 191),
}


def images():
    # Four neighbouring glass units with different interiors. All remain inside
    # one atlas swatch so the renderer can apply its sky reflection to glass alone.
    width, height = 68, 112
    im = Image.new("RGB", (4 * width, height))
    d = ImageDraw.Draw(im)
    for i, tone in enumerate([(122, 151, 152), (86, 109, 111), (150, 169, 164), (106, 138, 146)]):
        x0 = i * width
        for y in range(height):
            shade = 9 * (1 - y / height) - 6 * math.exp(-(((y - height * 0.72) / 17) ** 2))
            d.line((x0, y, x0 + width - 1, y), fill=tuple(int(c + shade) for c in tone))
        # Reveals and the back edge of the floor visible through the glazing.
        d.rectangle((x0 + 1, 0, x0 + 3, height), fill=(71, 84, 89))
        d.polygon([(x0, 5), (x0 + width - 1, 1), (x0 + width - 1, 4), (x0, 11)], fill=(144, 151, 148))
        d.rectangle((x0 + 4, height - 4, x0 + width - 1, height - 2), fill=(80, 90, 92))
        if i == 2:
            d.rectangle((x0 + 5, 6, x0 + width - 3, 70), fill=(177, 182, 170))
            for y in range(8, 70, 4):
                d.line((x0 + 5, y, x0 + width - 3, y), fill=(135, 148, 143))
    return {"ginger-glass": im}


# Curves fitted to horizontal sections of the IPR photogrammetry. The lower
# skirt leans out towards Resslova; above the waist the ribs flare out again.
# z, centre east/north, east and north radii, twist of the vertical glazing bars
SECTIONS = np.array(
    [
        (5.45, 0.54, 11.83, 5.86, 6.82, -0.245),
        (7.80, 0.33, 11.98, 5.35, 5.90, -0.207),
        (10.0, -0.02, 11.72, 4.66, 5.03, -0.138),
        (12.0, -0.32, 11.49, 4.10, 4.63, -0.055),
        (15.0, -0.85, 11.16, 3.64, 3.84, 0.072),
        (18.3, -1.11, 10.96, 3.49, 3.64, 0.128),
        (21.0, -1.10, 10.98, 3.46, 3.58, 0.13),
        (24.0, -0.97, 11.02, 3.57, 3.86, 0.103),
        (27.0, -0.73, 11.06, 3.82, 4.26, 0.072),
        (30.0, -0.47, 11.13, 4.02, 4.70, 0.038),
        (31.8, -0.25, 11.16, 4.13, 5.16, 0.015),
    ]
)
PROFILE = PchipInterpolator(SECTIONS[:, 0], SECTIONS[:, 1:], axis=0)
BAYS = 24
ANGLES = np.arange(BAYS) * math.tau / BAYS


def ring(z, inset=0):
    cx, cy, rx, ry, twist = PROFILE(np.clip(z, SECTIONS[0, 0], SECTIONS[-1, 0]))
    angle = ANGLES + twist
    # The surveyed section is fuller at the front corners than a circle.
    c, s = np.cos(angle), np.sin(angle)
    x = cx + (rx - inset) * np.sign(c) * abs(c) ** 0.80
    y = cy + (ry - inset) * np.sign(s) * abs(s) ** 0.80
    # Skirt falls a little lower at the outboard tip; crown follows the roof rake.
    height = z - max(0, 1 - abs(z - 5.45) / 3) * s * 0.15 + max(0, 1 - abs(z - 31.8) / 4) * c * 0.20
    return np.column_stack((x, y, height))


def pane(mesh, quad, variant):
    left = (variant + 0.018) / 4
    right = (variant + 0.982) / 4
    mesh.face(quad, "ginger-glass", [(left, 0.99), (right, 0.99), (right, 0.01), (left, 0.01)])


def skirt(mesh):
    # The inner office glazing is carried on genuine floor slabs. The separate
    # outer mullion cage bends continuously past the slabs, with daylight between.
    floors = [5.45, 8.78, 12.15, 15.58, 19.05, 22.50, 25.98, 29.42, 31.8]
    for j, (base, top) in enumerate(zip(floors, floors[1:])):
        floor_height = min(0.82, (top - base) * 0.23)
        lower = ring(base, 0.31)
        sill = ring(base + floor_height, 0.31)
        # Office bays sit behind the slab nosing. Some recess farther into the
        # building, exposing a jamb, ceiling and sill as the viewing angle changes.
        glazing = [(ring(base + floor_height, depth), ring(top, depth)) for depth in (0.76, 1.24)]
        next_edge = ring(top, 0.31)
        for i in range(BAYS):
            k = (i + 1) % BAYS
            variant = (i + j // 2) % 4
            bottom, upper = glazing[variant == 1]
            mesh.face([lower[i], lower[k], sill[k], sill[i]], "ginger-floor")
            mesh.face([sill[i], sill[k], bottom[k], bottom[i]], "ginger-floor")
            mesh.face([next_edge[k], next_edge[i], upper[i], upper[k]], "ginger-soffit")
            if variant == 1:
                jamb, head = glazing[0]
                mesh.face([jamb[i], bottom[i], upper[i], head[i]], "ginger-aluminium")
                mesh.face([bottom[k], jamb[k], head[k], upper[k]], "ginger-aluminium")
            pane(mesh, [bottom[i], bottom[k], upper[k], upper[i]], variant)
            rod(mesh, bottom[i], upper[i], 0.045, "ginger-dark-frame", 4)
        # Exposed arris, narrower than the shadowed band on the slab itself.
        for p, q in zip(sill, np.roll(sill, -1, axis=0)):
            rod(mesh, p, q, 0.04, "ginger-aluminium", 4)

    levels = sorted(floors + [(a + b) * 0.5 for a, b in zip(floors, floors[1:])])
    rails = [ring(z) for z in levels]
    for j, points in enumerate(rails):
        for i in range(BAYS):
            k = (i + 1) % BAYS
            rod(mesh, points[i], points[k], 0.032, "ginger-aluminium", 4)
            if j < len(rails) - 1:
                nxt = rails[j + 1]
                # The outer glass fins are edge-on from across the street, and
                # show their depth as the player walks round the skirt.
                back = ring(levels[j], 0.16)[i]
                back_top = ring(levels[j + 1], 0.16)[i]
                frame = "ginger-dark-frame" if i % 3 == 0 else "ginger-aluminium"
                rod(mesh, points[i], nxt[i], 0.058, frame, 5)
                pane(mesh, [points[i], back, back_top, nxt[i]], i % 4)
                pane(mesh, [back, points[i], nxt[i], back_top], i % 4)
            if j % 2 == 0 and i % 2 == 0:
                rod(mesh, points[i], ring(levels[j], 0.68)[i], 0.045, "ginger-aluminium", 5)

    # Close only the upper floor and its soffit. The exposed outer 0.31 m is
    # a glazed overhang with individual radial steel brackets, open between them.
    outer, inner = ring(5.45), ring(5.45, 0.31)
    mesh.face(inner[::-1], "ginger-soffit")
    for p, q in zip(outer, inner):
        rod(mesh, p, q, 0.076, "ginger-aluminium")
    for p, q in zip(inner, np.roll(inner, -1, axis=0)):
        rod(mesh, p, q, 0.087, "ginger-aluminium")
    roof = ring(31.73, 0.55)
    mesh.face(roof, "ginger-roof")
    for i, p in enumerate(rails[-1]):
        rod(mesh, p, p + (0, 0, 0.27), 0.048, "ginger-dark-frame")
        rod(mesh, roof[i], roof[(i + 1) % BAYS], 0.065, "ginger-aluminium")


# Each foot, knee and head is laid out separately so the passage is continuous.
# Foot coordinates also locate the pedestrian collision shapes.
SUPPORTS = [
    ((-5.4, 15.7), (-5.10, 15.44), (-4.25, 14.76)),
    ((-3.4, 17.4), (-3.03, 17.10), (-2.03, 16.60)),
    ((-0.5, 18.3), (-0.07, 17.93), (1.00, 17.55)),
    ((2.8, 18.0), (3.15, 17.35), (3.74, 16.58)),
    ((5.5, 16.3), (5.20, 15.89), (4.76, 15.65)),
    ((6.0, 12.7), (5.80, 13.08), (5.25, 13.42)),
]
# The centreline at pedestrian body height shifts slightly inward on the tilted legs.
FEET = [
    (foot[0] + 0.35 * (knee[0] - foot[0]), foot[1] + 0.35 * (knee[1] - foot[1]), 0.66)
    for foot, knee, _ in SUPPORTS
]

# West to east, with the two end points at the ends of the side returns.
FRONT = [
    (-4.70, 8.30),
    (-4.50, 10.65),
    (-2.13, 11.98),
    (-0.15, 12.23),
    (1.62, 12.20),
    (3.42, 11.85),
    (4.60, 10.42),
    (4.60, 8.30),
]
CORE = [*FRONT, FRONT[0]]


def columns(mesh):
    for foot, knee, head in SUPPORTS:
        # Rounded rectangular cross-sections, tapering into the underside.
        # Sink the feet below the gently sloping pavement to avoid hanging toes.
        direction = np.array(head) - foot
        direction /= np.linalg.norm(direction)
        cross = np.array([-direction[1], direction[0]])
        angles = np.arange(16) * math.tau / 16
        heights = [-0.95, 0.14, 2.45, 5.62]
        profile = PchipInterpolator(
            heights,
            [
                (*foot, 0.56, 0.39),
                (*foot, 0.56, 0.39),
                (*knee, 0.49, 0.34),
                (*head, 0.38, 0.30),
            ],
            axis=0,
        )
        rings = []
        for z in (-0.95, 0.14, 1.2, 2.45, 3.9, 5.62):
            cx, cy, depth, width = profile(z)
            x = np.sign(np.cos(angles)) * np.abs(np.cos(angles)) ** 0.56
            y = np.sign(np.sin(angles)) * np.abs(np.sin(angles)) ** 0.56
            xy = (cx, cy) + np.outer(x, direction) * depth + np.outer(y, cross) * width
            rings.append(np.column_stack((xy, np.full(len(angles), z))))
        rings = np.array(rings)
        tangents = np.roll(rings, -1, axis=1) - np.roll(rings, 1, axis=1)
        normals = np.cross(tangents, np.gradient(rings, axis=0))
        normals /= np.linalg.norm(normals, axis=2, keepdims=True)
        for j, (lo, hi) in enumerate(zip(rings, rings[1:])):
            for i in range(len(lo)):
                k = (i + 1) % len(lo)
                mesh.face(
                    [lo[i], lo[k], hi[k], hi[i]],
                    "ginger-leg-base" if j == 0 else "ginger-leg",
                    normals=normals[[j, j, j + 1, j + 1], [i, k, k, i]],
                )


def lobby(mesh):
    # The first floor sits back under the skirt. The glazed return joins the
    # Resslova shopfront without putting a proxy wall across the sheltered walk.
    frontage = FRONT[::-1]
    for i, (a, b) in enumerate(zip(frontage, frontage[1:])):
        a, b = np.array(a), np.array(b)
        for low, high in [(-0.88, 2.45), (2.45, 5.48)]:
            pane(mesh, [(*a, low), (*b, low), (*b, high), (*a, high)], (i + 2) % 4)
            rod(mesh, (*a, low), (*a, high), 0.05, "ginger-dark-frame")
            rod(mesh, (*a, high), (*b, high), 0.052, "ginger-aluminium")
        if i == 3:
            middle = (a + b) / 2
            rod(mesh, (*middle, -0.88), (*middle, 2.45), 0.04, "ginger-aluminium")
            for side in (-0.13, 0.13):
                rod(
                    mesh,
                    (middle[0] + side, middle[1] + 0.10, 0.95),
                    (middle[0] + side, middle[1] + 0.10, 1.56),
                    0.025,
                    "ginger-light",
                )
    for x in (-2.5, 1.1, 3.8):
        rod(mesh, (x, 13.1, 5.38), (x, 13.75, 5.38), 0.045, "ginger-light")


def balcony(mesh):
    # The small balcony between the dancers projects beyond both tower walls.
    # Its rounded toe is visible around x=-5, y=15.5 from z=17 to the rail.
    rim = np.array(
        [
            (-6.60, 10.40),
            (-3.15, 11.30),
            (-3.08, 14.23),
            (-3.42, 14.90),
            (-4.10, 15.36),
            (-4.95, 15.52),
            (-5.85, 15.20),
            (-6.40, 14.51),
        ]
    )
    bottom, top = 16.65, 17.42
    mesh.face([(*p, bottom) for p in rim[::-1]], "ginger-soffit")
    mesh.face([(*p, top) for p in rim], "ginger-floor")
    for i, a in enumerate(rim):
        b = rim[(i + 1) % len(rim)]
        mesh.face([(*a, bottom), (*b, bottom), (*b, top), (*a, top)], "ginger-leg")
        if i:
            rod(mesh, (*a, top), (*a, top + 0.84), 0.035, "ginger-dark-frame")
            for h in (0.50, 0.84):
                rod(mesh, (*a, top + h), (*b, top + h), 0.033, "ginger-aluminium")
    for head, toe in [((-6.18, 14.51), (-5.65, 11.18)), ((-3.59, 14.84), (-3.47, 12.98))]:
        posts = []
        for t in np.linspace(0, 1, 8):
            x, y = np.array(toe) * (1 - t) + np.array(head) * t
            z = 12.60 + 4.12 * t + 0.38 * math.sin(t * math.pi)
            half = 0.11 + 0.10 * t
            posts.append(
                [
                    (x - half, y - 0.18, z),
                    (x + half, y - 0.18, z),
                    (x + half, y + 0.18, z),
                    (x - half, y + 0.18, z),
                ]
            )
        for a, b in zip(posts, posts[1:]):
            for i in range(4):
                k = (i + 1) % 4
                mesh.face([a[i], a[k], b[k], b[i]], "ginger-leg")


def build(mesh):
    skirt(mesh)
    columns(mesh)
    lobby(mesh)
    balcony(mesh)
