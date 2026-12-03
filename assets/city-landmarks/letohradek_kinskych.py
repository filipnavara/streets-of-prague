"""Letohrádek Kinských. Local -Y faces the fountain and +Y the uphill walk.

Rebuild just the villa with
    uv run --project pipeline python assets/city-landmarks/letohradek_kinskych.py
The single-site command writes the GLB and prints its placement record.
"""

import math

if __name__ == '__main__':
    import json
    from build import build
    from craft import square_crs

import numpy as np
from shapely.geometry import Polygon

from craft import lathe, panel, rod
from kinsky_materials import textures
from masonry import Plane, arch, plane_at
from palaces import axis_bays, cornice, pediment, pilaster

SITE = ('letohradek-kinskych', 'Letohrádek Kinských', '7-1', [94708],
        (-4779.77, 1930.60), 125.30, 222.026)

FRONT_Y, REAR_Y = -3.1, 33.25
FRONT_FLOOR, REAR_FLOOR = 0.53, 3.91


def bay(f, x, z, w, h, style, glass, hood=False):
    if not f.opening(x, z, w, h, style=style, frame=0.11, depth=0.26, trim='trim', infill=glass):
        return
    f.ledge(x, z - 0.09, w + 0.24, 0.13, 0.20, 'string')
    if hood:
        f.ledge(x, z + h + 0.11, w + 0.19, 0.16, 0.19, 'string')
        f.ledge(x, z + h + 0.27, w + 0.42, 0.10, 0.27, 'trim')


def elevation(f, index):
    # Four bays per main wing, one more in each low end pavilion. The
    # short ends have four upper windows overlooking their roof terraces.
    x0, _, x1, top = f.shape.bounds
    upper_only = index in (25, 33)
    low_wing = index in (42, 43, 44, 47, 48, 49)
    count = 1 if index in (42, 43, 47, 48) else 4
    for x in axis_bays(f, count):
        if not upper_only:
            bay(f, x, 1.15, 1.52, 3.22, 'round', 'fanlight')
        if not low_wing:
            bay(f, x, 6.45, 1.79, 3.47, 'square', 'sash', hood=True)
    f.bands.append((0, 0.64, 'plinth'))
    if not upper_only:
        cornice(f, 5.02, x0, x1, 0.17, 'string')
    cornice(f, top - 0.56, x0, x1, 0.31, 'trim')
    if not low_wing:
        f.ledge((x0 + x1) / 2, top - 0.99, x1 - x0, 0.10, 0.11, 'string')
    f.finish('lime')


def decorate(f, index, kind, ring, ident):
    # IPR closes the spaces under both porticos and leaves a hole in the
    # front wall behind the balcony. These faces are rebuilt in finish().
    if index in (28, 36, 37, 38) or index >= 51:
        return
    if kind == 1:
        f.finish('terrace' if index in (41, 46) else 'kinsky-slate')
        # The central skylight straddles the little cross ridge. Another roof
        # light is set into the south wing, between its two rear dormers.
        if index in (11, 13):
            roof_light(f, -0.78 if index == 11 else 1.34, 15.55, 1.38, 2.92)
        elif index == 10:
            roof_light(f, -10.30, 16.65, 2.67, 1.87)
    elif index in (25, 26, 30, 33, 35, 39, 42, 43, 44, 47, 48, 49):
        elevation(f, index)
    elif index in (27, 29):
        x0, _, x1, top = f.shape.bounds
        for z, width, height, style, glass in [(1.15, 1.42, 3.22, 'round', 'fanlight'),
                                                (6.14, 1.39, 4.24, 'round', 'fanlight')]:
            bay(f, (x0 + x1) / 2, z, width, height, style, glass)
        cornice(f, top - 0.49, x0, x1, 0.28, 'trim')
        f.finish('lime')
    else:
        f.finish('lime')


def square_panel(m, x0, x1, y0, y1, base, top, mat):
    """A slab with a finished underside for the two open porches."""
    m.box(x0, y0, x1, y1, base, top, mat)
    m.face([(x0, y0, base), (x0, y1, base), (x1, y1, base), (x1, y0, base)], mat)


def scroll(f, x, z, size, depth, mat):
    # Pair of spiral volutes, with daylight behind the outer lip.
    angles = np.linspace(math.pi / 2, -math.tau * 1.18, 19)
    radii = np.linspace(size, 0.025, len(angles))
    steps = f.lift([(x + r * math.cos(a), z + r * math.sin(a)) for a, r in zip(angles, radii)], depth)
    for a, b in zip(steps, steps[1:]):
        rod(f.mesh, a, b, size * 0.18, mat, 5)


def column(m, x, y, base, top, ionic):
    r = 0.455 if ionic else 0.335
    m.box(x - r * 1.3, y - r * 1.3, x + r * 1.3, y + r * 1.3, base, base + 0.15, 'stone')
    profile = [(base + 0.15, r * 1.24), (base + 0.21, r * 1.27),
               (base + 0.29, r * 1.09), (base + 0.34, r * 1.12),
               (base + 0.41, r), (base + (top - base) * 0.39, r * 0.96),
               (top - 0.48, r * 0.80), (top - 0.43, r * 0.89),
               (top - 0.36, r * 0.85), (top - 0.20, r * 1.23),
               (top - 0.12, r * 1.29)]
    lathe(m, x, y, profile, 'sandstone', 28)
    m.box(x - r * 1.32, y - r * 1.32, x + r * 1.32, y + r * 1.32, top - 0.12, top, 'stone')
    if ionic:
        for sign in (-1, 1):
            face = plane_at(m, (x, y + sign * r * 0.83), (-sign, 0), 1.6, top - 0.6, top)
            mid = sum(face.shape.bounds[::2]) / 2
            for side in (-1, 1):
                scroll(face, mid + side * 0.39, top - 0.24, 0.19, 0.06, 'stone')


def grille(m, a, b, base, cross):
    """Open ironwork, including the crossed panels around the garden balcony."""
    a, b = np.array(a), np.array(b)
    length = np.linalg.norm(b - a)
    count = max(1, round(length / (0.90 if cross else 1.6)))
    h = 0.89 if cross else 0.78
    for z, radius in [(0.10, 0.023), (h - 0.09, 0.019), (h, 0.036)]:
        rod(m, (*a, base + z), (*b, base + z), radius, 'iron')
    for i in range(count + 1):
        p = a + (b - a) * i / count
        rod(m, (*p, base), (*p, base + h), 0.028, 'iron')
        if i < count and cross:
            q = a + (b - a) * (i + 1) / count
            for lo, hi in [(0.13, h - 0.12), (h - 0.12, 0.13)]:
                rod(m, (*p, base + lo), (*q, base + hi), 0.020, 'iron', 4)


def gable(m, y, sign, x, half, tie, apex, lettering=False):
    # The face is in the X/Z plane; reverse for the uphill pediment.
    outline = [(x - half, y, tie - 1.0), (x + half, y, tie - 1.0),
               (x + half, y, tie), (x, y, apex), (x - half, y, tie)]
    f = Plane(m, np.array(outline[::sign]))
    lo, _, hi, _ = f.shape.bounds
    mid = (lo + hi) / 2
    f.finish('lime')
    pediment(f, mid, tie + 0.02, 2 * half + 0.46, apex - tie + 0.05, mat='lead')
    pediment(f, mid, tie - 0.11, 2 * half + 0.32, apex - tie + 0.03, mat='trim')
    cornice(f, tie - 0.41, lo, hi, 0.35, 'trim')
    if lettering:
        panel(m, x - 2.64, x + 2.64, y - 0.022, tie - 0.99, tie - 0.41, 'frieze')
    else:
        for u in np.linspace(lo + 0.16, hi - 0.16, 30):
            f.ledge(u, tie - 0.49, 0.12, 0.12, 0.19, 'stone')


def garden_portico(m):
    # The three glazed entrances are visible through the Doric order. Above
    # the balcony a separate order of pilasters frames three French windows.
    f = plane_at(m, (0, 0), (1, 0), 10.55, -0.02, 12.32)
    mid = sum(f.shape.bounds[::2]) / 2
    for u in (-3.35, 0, 3.35):
        bay(f, mid + u, FRONT_FLOOR + 0.025, 1.99, 3.73, 'square', 'door')
        bay(f, mid + u, 5.68, 2.05, 4.63, 'round', 'balcony-door')
    for u in (-4.94, -1.68, 1.68, 4.94):
        x = mid + u
        pilaster(f, x, 5.63, 5.97, 0.47, 'trim')
        for s in (-1, 1):
            scroll(f, x + s * 0.23, 11.30, 0.13, 0.27, 'stone')
        for s in (-1, 0, 1):
            dx = x + s * 0.14
            f.relief([(dx - 0.09, 11.22), (dx, 10.98), (dx + 0.09, 11.22), (dx, 11.16)], 0.23, 'stone', 0.13)
    cornice(f, 11.55, *f.shape.bounds[::2], 0.28, 'trim')
    f.finish('lime')
    gable(m, -0.014, 1, 0, 5.29, 13.29, 14.86, lettering=True)
    for u in (-4.98, -1.66, 1.66, 4.98):
        column(m, u, FRONT_Y + 0.36, FRONT_FLOOR, 4.92, False)
    for z0, z1, a, y, mat in [(4.92, 5.11, 5.44, -3.24, 'stone'),
                              (5.11, 5.33, 5.48, -3.30, 'sandstone'),
                              (5.33, 5.48, 5.65, -3.43, 'stone'),
                              (5.48, 5.57, 5.70, -3.49, 'lead')]:
        square_panel(m, -a, a, y, 0.04, z0, z1, mat)
    for a, b in [((-5.46, -0.04), (-5.46, -3.29)), ((-5.46, -3.29), (5.46, -3.29)),
                 ((5.46, -3.29), (5.46, -0.04))]:
        grille(m, a, b, 5.57, True)


def hillside_portico(m):
    backwall = 29.0
    f = plane_at(m, (0.14, backwall), (-1, 0), 10.73, 0, 10.35)
    mid = sum(f.shape.bounds[::2]) / 2
    for u in (-3.30, 0, 3.30):
        x = mid + u
        # The white panel doors have dark semicircular transoms.
        bay(f, x, REAR_FLOOR + 0.02, 2.14, 4.26, 'round', 'fanlight')
        f.ledge(x, REAR_FLOOR + 0.14, 1.81, 3.02, -0.15, 'screen')
        for side in (-1, 1):
            f.ledge(x + side * 0.87, REAR_FLOOR + 0.14, 0.045, 3.01, -0.10, 'trim')
        f.ledge(x, REAR_FLOOR + 0.14, 0.04, 3.02, -0.10, 'string')
    f.finish('lime')
    for side, x in [(-1, -5.24), (1, 5.52)]:
        f = plane_at(m, (x, (22.14 + backwall) / 2), (0, side), backwall - 22.14, 0, 11.26)
        mid = sum(f.shape.bounds[::2]) / 2
        # Half-round stair-hall lights on the flank of the uphill portico.
        fan = arch(mid, 7.11, 3.18, 3.8, 'round')[2:]
        shape = Polygon(fan)
        f.cuts.append(shape)
        f.strip(fan, fan, 0, -0.24, 'sandstone')
        f.fill(shape, 'fanlight', -0.24, (mid - 1.59, 2.7, 3.18, 8.21))
        f.ledge(mid, 9.24, 3.38, 0.14, 0.22, 'string')
        cornice(f, 10.74, *f.shape.bounds[::2], 0.28, 'trim')
        f.finish('lime')
    for x in (-4.82, -1.52, 1.79, 5.09):
        column(m, x, REAR_Y, REAR_FLOOR, 10.27, True)
    square_panel(m, -5.31, 5.59, backwall - 0.02, 33.76, 10.27, 10.76, 'stone')
    square_panel(m, -5.37, 5.65, backwall - 0.02, 33.82, 10.76, 11.27, 'lime')
    # Only the gable above the beam is solid. Leave the space below open.
    gable(m, 33.84, -1, 0.14, 5.53, 11.32, 13.25)


def dormer(m, centre, outward, z):
    """Slate cheeks and a little gable projecting from the intersecting hipped roof."""
    p = np.array(centre)
    out = np.array(outward)
    right = np.array([-out[1], out[0]])
    def pt(x, back, up):
        return (*list(p + right * x - out * back), z + up)
    ring = [pt(-0.54, 0, -0.18), pt(0.54, 0, -0.18), pt(0.54, 0, 0.80),
            pt(0, 0, 1.07), pt(-0.54, 0, 0.80)]
    f = Plane(m, np.array(ring))
    cx = sum(f.shape.bounds[::2]) / 2
    bay(f, cx, z + 0.07, 0.64, 0.66, 'round', 'fanlight')
    f.finish('trim')
    for s in (-1, 1):
        m.face([pt(s*0.54, 0, -0.18), pt(s*0.54, 2.75, 0.82), pt(s*0.54, 0, 0.82)][::s], 'lead')
        m.face([pt(0, -0.12, 1.09), pt(s*0.62, -0.12, 0.80),
                pt(s*0.62, 2.8, 0.83), pt(0, 3.42, 1.10)][::s], 'lead')


def roof_light(f, x, y, width, length):
    n = f.normal
    def vertex(xx, yy):
        z = f.origin[2] - ((xx-f.origin[0])*n[0] + (yy-f.origin[1])*n[1]) / n[2]
        return np.array([xx, yy, z]) + n * 0.065
    a, b = x-width/2, x+width/2
    near, far = y-length/2, y+length/2
    ring = [vertex(a, near), vertex(b, near), vertex(b, far), vertex(a, far)]
    if not f.shape.covers(Polygon(f.flat(np.array(ring)))):
        return
    f.mesh.face(ring, 'sash')
    for p, q in zip(ring, ring[1:] + ring[:1]):
        rod(f.mesh, p, q, 0.052, 'lead')
    for yy in (near + length/3, far - length/3):
        rod(f.mesh, vertex(a, yy), vertex(b, yy), 0.028, 'lead')


def roof_details(m):
    # Metal cappings follow the surveyed ridge and the four hips.
    for sign, x, y, z in [(-1, -13.96, 13.06, 14.99), (1, 14.54, 12.98, 14.96)]:
        ridge = (x, y, z + 0.04)
        rod(m, ridge, (0.20, 12.95, 14.84), 0.080, 'lead')
        for end_y in (3.4, 22.05):
            rod(m, ridge, (sign * 20.66, end_y, 11.99 if end_y > 20 else 11.95), 0.065, 'lead')
    rod(m, (0, 0, 14.88), (0.20, 12.95, 14.84), 0.075, 'lead')
    rod(m, (0.31, 19.58, 13.24), (0.32, 33.73, 13.27), 0.066, 'lead')
    for x in (-16.45, -8.65, 8.65, 16.45):
        dormer(m, (x, 5.9), (0, -1), 12.59)
        dormer(m, (x, 19.8), (0, 1), 12.66)
    for s in (-1, 1):
        dormer(m, (s * 18.73, 12.87), (s, 0), 12.72)
        for a, b in [((s*20.8, 3.80), (s*28.10, 3.80)), ((s*28.10, 3.80), (s*28.10, 21.76)),
                     ((s*28.10, 21.76), (s*20.8, 21.76))]:
            grille(m, a, b, 5.70, False)
    for x, y, z in [(-14.55, 12.94, 15.92), (13.73, 13.27, 15.88)]:
        m.box(x-0.33, y-0.51, x+0.33, y+0.51, 14.36, z, 'lime')
        m.box(x-0.39, y-0.57, x+0.39, y+0.57, z, z+0.10, 'lead')
        for dy in (-0.25, 0.25):
            lathe(m, x, y+dy, [(z+0.10,0.12),(z+0.38,0.13)], 'lead', 10)


def yew(m, x, y, radius, height, seed):
    """The four clipped evergreen crowns in the two narrow beds along the front."""
    rng = np.random.default_rng(seed)
    n = 20
    angles = np.arange(n) * math.tau / n
    circle = np.column_stack((np.cos(angles), np.sin(angles)))
    rings, normals = [], []
    for z, width, tilt in [(0.00, 0.81, -0.22), (0.17, 0.97, -0.03), (0.43, 0.99, 0.21),
                           (0.68, 0.88, 0.44), (0.85, 0.66, 0.78), (0.97, 0.34, 1.44), (1.0, 0.04, 5)]:
        xy = (x, y) + circle * (radius * width * rng.uniform(.97, 1.03, (n, 1))) * [1.12, 0.91]
        rings.append(np.column_stack((xy, z * height + rng.uniform(-0.035, 0.035, n))))
        normal = np.column_stack((circle, np.full(n, tilt)))
        normals.append(normal / np.linalg.norm(normal, axis=1)[:, None])
    for i in range(len(rings)-1):
        for j in range(n):
            k = (j+1) % n
            corners = [(i,j), (i,k), (i+1,k), (i+1,j)]
            # Wrap once per quarter crown, keeping adjacent patches in the
            # same texture instead of sampling an entire tile on every leaf panel.
            u, v = (j % 5) / 5, i / (len(rings)-1)
            v1 = (i+1) / (len(rings)-1)
            uv = [(u, 1-v), (u+.2, 1-v), (u+.2, 1-v1), (u, 1-v1)]
            m.face([rings[r][p] for r,p in corners], 'yew', uv, [normals[r][p] for r,p in corners])
    m.face(rings[-1], 'yew')


def fountain(m):
    # The existing mapped water and its lawn opening have a radius of 3.7 m.
    # Bridge the terrain variation round the rim with a low granite coping.
    x, y = -0.49, -19.10
    circle = np.column_stack((np.cos(np.arange(64) * math.tau / 64),
                              np.sin(np.arange(64) * math.tau / 64)))
    rings = [(3.72, -0.48), (3.72, 0.18), (3.79, 0.21), (3.79, 0.29),
             (3.74, 0.32), (3.43, 0.32), (3.38, 0.28), (3.38, 0.10)]
    for (r, z), (s, h) in zip(rings, rings[1:]):
        lo, hi = (x, y) + r * circle, (x, y) + s * circle
        for i in range(len(circle)):
            j = (i+1) % len(circle)
            m.face([(*lo[i], z), (*lo[j], z), (*hi[j], h), (*hi[i], h)], 'tread')
    m.face([(*p, 0.17) for p in (x, y) + circle * 3.39], 'basin-water', (circle * [1, -1] + 1) / 2)
    for dx, dy, size in [(0, 0, .35), (-1.10, .50, .20), (.88, -.74, .20), (.71, .91, .21)]:
        lathe(m, x+dx, y+dy, [(0.17, size), (.24, size), (.24+size*.62, size*.64)], 'plinth', 9)
        lathe(m, x+dx, y+dy, [(.24+size*.62, .037), (.30+size*.62, .030)], 'iron', 8)


def footprint(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def approaches(m):
    treads, pavement, walls = [], [], []

    def step(x0, x1, near, far, height):
        ring = footprint(x0, near, x1, far)
        m.box(x0, near, x1, far, height - 0.95, height, 'tread')
        treads.append([height, ring])

    for i, z in enumerate([0.11, 0.25, 0.39, FRONT_FLOOR]):
        near = -4.46 + i * 0.33
        step(-5.71 + i * 0.06, 5.71 - i * 0.06, near, near + 0.33 if i < 3 else 0.03, z)
    pavement.append([footprint(-5.77, -4.58, 5.77, 0.04)])
    for i, z in enumerate([3.63, 3.77, REAR_FLOOR]):
        far = 34.87 - i * 0.32
        step(-5.47 + i * 0.07, 5.74 - i * 0.07, far - 0.32 if i < 2 else 28.95, far, z)
    pavement.append([footprint(-5.53, 28.90, 5.83, 35.05)])
    walls.extend([[footprint(-5.3, 0.04, 5.3, 3.50)], [footprint(-5.24, 22.0, 5.52, 28.97)]])
    for y, radius, xs in [(FRONT_Y + 0.36, 0.40, (-4.98, -1.66, 1.66, 4.98)),
                          (REAR_Y, 0.54, (-4.82, -1.52, 1.79, 5.09))]:
        for x in xs:
            walls.append([footprint(x - radius, y - radius, x + radius, y + radius)])
    fountain(m)
    for i, (u, v, r, h) in enumerate([(-24.6, -1.7, 2.40, 4.45), (-11.1, -1.9, 2.03, 2.75),
                                         (10.9, -1.6, 2.08, 2.84), (24.5, -1.45, 2.45, 4.62)]):
        yew(m, u, v, r, h, i+94708)
        walls.append([[[round(u + r * .8 * math.cos(a), 2), round(v + r * .7 * math.sin(a), 2)]
                       for a in np.arange(12) * math.tau / 12]])
    return {'landmarkTreads': treads, 'walkingFloor': {'pavement': pavement, 'walls': walls}}


def finish(mesh):
    garden_portico(mesh)
    hillside_portico(mesh)
    roof_details(mesh)
    return approaches(mesh)


if __name__ == '__main__':
    print(json.dumps(build(SITE, textures(), square_crs()), separators=(',', ':')))
