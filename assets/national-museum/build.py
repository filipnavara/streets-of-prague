"""Historic National Museum on Václavské náměstí.
uv run --project pipeline python assets/national-museum/build.py

IPR Prague survey -2486, 2147 in the praha grid. The façade faces local +Y,
X runs to the NE at 42.045 degrees to east. Heights above 214.51 m.
"""

import math
import sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "assets/old-town-square"))
sys.path.append(str(ROOT / "assets/national-theatre"))
from castings import Museum, rod
from materials import atlas
from stone import Wall, figure
from museum_roofs import roofs, rect
from forecourt import terrace

CX = 0.79


def corner(w, span):
    # The four end pavilions have a central window over a rusticated base,
    # with flanking statue niches and a colossal order above.
    a, b = -span / 2, span / 2
    w.panel(a, b, -2.16, 3.54, "plinth")
    for start, end in [(a, -2.115), (2.115, b)]:
        w.panel(start, end, 3.54, 7.218, "ashlar")
        w.panel(start, end, 7.218, 13.858, "ashlar")
    w.opening(-2.115, 2.115, 3.54, 7.218, 3.958, 6.451, 1.79, "ashlar", False)
    w.opening(-2.115, 2.115, 7.218, 13.858, 7.727, 11.947, 2.156, "ashlar")
    w.opening(-2.115, 2.115, 13.858, 20.077, 14.48, 18.994, 2.394, rich=True)
    w.opening(-2.115, 2.115, 20.077, 26.24, 21.211, 25.431, 2.413, arch=False, rich=True)
    w.panel(a, b, 26.24, 28.36, "stone")
    w.balcony(0, 13.974, 2.549)
    for s in (-1, 1):
        centre = s * (span / 2 + 2.115) / 2
        w.opening(
            min(s * 2.115, s * b),
            max(s * 2.115, s * b),
            13.858,
            20.077,
            14.51,
            18.664,
            1.782,
            depth=0.427,
            finish="darkstone",
        )
        w.panel(min(s * 2.115, s * b), max(s * 2.115, s * b), 20.077, 26.24, "stone")
        w.block(centre - 1.128, centre + 1.128, 14.131, 14.613, 0.491, "trim")
        figure(w, centre, 14.615, 3.21, 0.185, s)
        # Carved roundel above the niche and a small lozenge beneath.
        for r, d, mat in [(1.076, 0.121, "reveal"), (0.927, 0.15, "carving"), (0.683, 0.178, "stone")]:
            w.m.face(
                [
                    w.p(centre + r * math.cos(t), 22.871 + r * math.sin(t), d)
                    for t in np.arange(12) * math.pi / 6
                ],
                mat,
            )
        for x in [s * (b - 0.49), s * 2.127]:
            w.block(x - 0.384, x + 0.384, 13.871, 26.219, 0.473, "carving")
            w.block(x - 0.574, x + 0.574, 13.83, 14.41, 0.626)
            w.block(x - 0.527, x + 0.527, 25.182, 25.896, 0.613)
        w.block(centre - 0.152, centre + 0.152, 21.477, 21.879, 0.132, "darkstone")
    for z in [3.336, 6.894, 13.304, 25.964, 27.383]:
        w.cornice(a - 0.041, b + 0.041, z, 0.62 if z > 25 else 0.364)
    w.block(a - 0.17, b + 0.17, 27.911, 28.539, 0.394)
    w.block(a + 0.734, b - 0.734, 28.479, 30.119, 0.061, "stone")
    w.cornice(a + 0.581, b - 0.581, 30.112, 0.417)


def facade(m):
    # Wall segments from the 7 m IPR section, including the returns where
    # each pavilion projects beyond the neighbouring wings.
    for y, normal, left, right, middle in [
        (28.509, (0, 1), -37.973, 39.6, (-11.82, 13.42)),
        (-41.24, (0, -1), -38.383, 39.797, (-12.15, 13.63)),
    ]:
        for lo, hi in [(left, middle[0]), (middle[1], right)]:
            w = Wall(m, ((lo + hi) / 2, y), normal)
            w.storeys(hi - lo, 7, "front" if y > 0 else "rear")
        if y < 0:
            w = Wall(m, (0.74, -46.957), normal)
            w.storeys(25.78, 5, "door")
            for x in [-11.912, 11.912]:
                w.block(x - 0.336, x + 0.336, 13.85, 26.4, 0.358)
            for x in middle:
                side = Wall(m, (x, -44.099), (1 if x > 0 else -1, 0))
                side.storeys(5.718, 1, "side")
        else:
            for x in middle:
                side = Wall(m, (x, 31.385), (1 if x > 0 else -1, 0))
                side.storeys(5.754, 1, "side")
    for s in [-1, 1]:
        xf = 53.084 if s > 0 else -52.264
        xr = 53.071 if s > 0 else -52.097
        side = 51.162 if s > 0 else -49.879
        central = 52.59 if s > 0 else -50.954
        inner = 39.6 if s > 0 else -37.973
        inside = 39.797 if s > 0 else -38.383
        corner(Wall(m, ((xf + inner) * 0.5, 31.64), (0, 1)), abs(xf - inner))
        corner(Wall(m, ((xr + inside) * 0.5, -43.581), (0, -1)), abs(xr - inside))
        corner(Wall(m, (xf, 24.678), (s, 0)), 13.924)
        corner(Wall(m, (xr, -37.055), (s, 0)), 13.052)
        for x, y, n, span in [
            (inner, 30.075, (-s, 0), 3.131),
            (inside, -42.41, (-s, 0), 2.341),
            ((xf + side) / 2, 17.716, (0, -1), abs(xf - side)),
            ((xr + side) / 2, -30.529, (0, 1), abs(xr - side)),
            ((central + side) / 2, 1.888, (0, 1), abs(central - side)),
            ((central + side) / 2, -14.549, (0, -1), abs(central - side)),
        ]:
            w = Wall(m, (x, y), n)
            w.panel(-span / 2, span / 2, -2.16, 13.858, "ashlar")
            w.panel(-span / 2, span / 2, 13.858, 28.342, "stone")
            w.cornice(-span / 2, span / 2, 13.339)
            w.cornice(-span / 2, span / 2, 27.493)
        for lo, hi in [(-30.529, -14.549), (1.888, 17.716)]:
            Wall(m, (side, (lo + hi) * 0.5), (s, 0)).storeys(hi - lo, 4, "rear")
        w = Wall(m, (central, -6.3305), (s, 0))
        w.storeys(16.437, 3, "door")
        for u in [-7.58, -2.74, 2.74, 7.58]:
            w.column(u, 13.798, 26.291, 0.494, 0.344)
            figure(w, u, 29.571, 2.654, 0.092, 1 if u > 0 else -1)
        # Rear and front corners are independent hipped pavilions.
        for x, y, dx, dy in [
            ((xf + inner) * 0.5, 24.68, abs(xf - inner), 13.925),
            ((xr + inside) * 0.5, -37.055, abs(xr - inside), 13.052),
        ]:
            m.box(
                x - dx / 2 + 0.011,
                y - dy / 2 + 0.011,
                x + dx / 2 - 0.011,
                y + dy / 2 - 0.011,
                27.924,
                28.431,
                "lead",
            )
        m.box(min(side, central), -14.549, max(side, central), 1.888, 28.151, 28.374, "lead")
    m.box(-12.15, -46.937, 13.63, -41.194, 27.948, 28.353, "lead")
    m.box(-11.82, 28.463, 13.42, 34.262, 27.947, 28.353, "lead")


def entrance(m):
    w = Wall(m, (CX, 34.262), (0, 1))
    w.panel(-12.63, 12.61, -2.1, 4.418, "plinth")
    for s in [-1, 1]:
        lo, hi = sorted([s * 6.456, s * 12.62])
        for a, b in [(4.418, 7.451), (7.451, 10.561), (10.561, 13.845)]:
            w.panel(lo, hi, a, b, "ashlar")
        x = s * 9.671
        w.opening(lo, hi, 13.845, 19.991, 14.635, 18.981, 2.131, arch=False, rich=True)
        w.opening(lo, hi, 19.991, 26.338, 21.132, 25.093, 2.131, arch=False, rich=True)
        w.pediment(x, 19.137, 3.223, 0.547)
        w.pediment(x, 25.267, 3.223, 0.547)
        w.panel(lo, hi, 26.338, 28.35, "stone")
        for px in [s * 7.421, s * 11.885]:
            w.block(px - 0.315, px + 0.315, 13.81, 26.471, 0.37)
        w.block(x - 0.727, x + 0.727, 6.343, 7.158, 0.068, "bronze")
        w.block(x - 0.671, x + 0.671, 6.391, 7.093, 0.079, "recess")
        for i in range(5):
            w.panel(x - 0.446, x + 0.443, 6.511 + i * 0.102, 6.535 + i * 0.102, "gold", 0.092)
    for i in [-1, 0, 1]:
        c = i * 4.304
        w.opening(
            c - 2.152, c + 2.152, 4.418, 13.845, 4.418, 12.142, 2.693, "ashlar", True, 1.024, "gate", True
        )
        w.opening(
            c - 2.152, c + 2.152, 13.845, 26.27, 14.608, 24.899, 3.078, "stone", True, 0.813, "arch0", True
        )
        w.balcony(c, 13.992, 3.491)
    for x in [-2.149, 2.149]:
        w.block(x - 0.439, x + 0.439, 6.47, 7.808, 0.141, "bronze")
        w.panel(x - 0.39, x + 0.39, 6.534, 7.74, "carving", 0.161)
        w.panel(x - 0.312, x + 0.312, 7.223, 7.645, "seam", 0.166)
    for x in [-6.323, -2.152, 2.152, 6.323]:
        w.column(x, 13.821, 26.374, 0.638, 0.737)
    w.panel(-6.465, 6.465, 26.27, 28.35, "stone")
    w.cornice(-12.713, 12.712, 13.264, 0.798)
    w.block(-7.74, 7.74, 26.178, 27.978, 1.373, "carving")
    w.cornice(-12.78, 12.77, 27.534, 0.786)
    w.block(-12.638, 12.638, 27.984, 28.415, 0.461)
    w.pediment(0, 28.226, 17.573, 3.231, 1.571)
    for x in np.linspace(-7.468, 7.468, 29):
        w.block(x - 0.114, x + 0.114, 27.812, 28.116, 1.616, "trim", 1.353)
    w.block(-11.92, 11.92, 28.41, 32.265, 0.046, "stone")
    w.cornice(-12.11, 12.11, 32.244, 0.472)
    # Low relief fills the triangle. A standing central group is flanked
    # by seated and reclining figures following the two sloping cornices.
    figure(w, 0, 28.246, 2.911, 1.861, 1)
    for s in [-1, 1]:
        figure(w, s * 0.883, 28.265, 2.188, 1.829, -s)
        for i in range(3):
            x = s * (1.799 + i * 1.859)
            scale = 1 - 0.191 * i

            def limb(u, h, v, k, r):
                rod(
                    m,
                    w.p(x + s * u * scale, 28.391 + h * scale, 1.776),
                    w.p(x + s * v * scale, 28.391 + k * scale, 1.839),
                    r * scale,
                    "carving",
                    6,
                )

            limb(0.461, 0.334, 0.012, 1.121, 0.252)
            limb(0.436, 0.328, 1.23, 0.493, 0.214)
            limb(1.23, 0.493, 2.182, 0.035, 0.149)
            limb(0.336, 0.384, 1.662, 0.123, 0.173)
            limb(0.141, 0.912, -0.421, 0.589, 0.113)
            limb(-0.421, 0.589, -0.032, 0.048, 0.095)
            m.turned(
                w.p(x, 0, 1.847)[:2],
                [(28.391 + scale * h, scale * r) for h, r in [(1.063, 0.107), (1.294, 0.211), (1.498, 0.159)]],
                "trim",
                6,
            )
    for s in (-1, 1):
        c = s * 9.873
        w.block(c - 2.146, c + 2.146, 28.412, 32.475, 0.598, "carving")
        w.block(c - 1.768, c + 1.768, 29.142, 31.434, 0.618, "darkstone")
        for i in [-1, 0, 1]:
            figure(w, c + 0.886 * i, 29.171, 1.978, 0.917, i)
        w.block(c - 2.198, c + 2.198, 32.464, 32.913, 0.687, "trim")
        figure(w, c, 32.911, 4.783, 0.011, s)
        for i in [-1, 1]:
            figure(w, c + 1.165 * i, 32.911, 2.744, 0.487, i)
        # Radiating pinions either side of the standing figure.
        for i in [-1, 1]:
            for j in range(4):
                z = 36.597 + 0.38 * j + 0.483 * i * s
                x = c + i * (2.453 - 0.235 * j + 0.148 * i * s)
                pts = [w.p(c, 35.42, -0.33), w.p(x, z, -0.532), w.p(x - 0.798 * i, z + 0.326, -0.656)]
                m.face(pts, "stone")
                m.face(pts[::-1], "carving")
    # Return the attic to the square drum. Leave its belfry windows open to view.
    m.box(CX - 11.82, 9.81, CX + 11.82, 34.232, 28.359, 32.269, "lead")
    # The survey contains the high entrance terrace, a flight up to each
    # of the three doors and parapets overlooking the fountain.
    treads = []
    for i in range(3):
        y = 35.697 - 0.412 * i
        z = 4.198 + 0.11 * i
        ring = rect(CX, (y + 33.117) * 0.5, 13.376, y - 33.117)
        m.box(CX - 6.688, 33.117, CX + 6.688, y, -0.92 if i == 0 else z - 0.155, z, "grey")
        treads.append([z, ring.tolist()])
    for s in [-1, 1]:
        x = CX + 7.343 * s
        m.box(x - 0.559, 34.259, x + 0.559, 37.61, -1.23, 4.827, "plinth")
        m.box(x - 0.669, 34.259, x + 0.669, 37.721, 4.814, 5.032, "trim")
        # Cast plinths with a narrowed shaft, collars and lanterns.
        centre = np.array([x, 36.69])
        m.turned(
            centre,
            [
                (5.028, 0.393),
                (5.227, 0.393),
                (5.41, 0.262),
                (5.677, 0.279),
                (5.827, 0.174),
                (6.462, 0.092),
                (6.618, 0.208),
                (6.724, 0.294),
            ],
            "bronze",
            10,
        )
        m.turned(centre, [(6.71, 0.196), (7.318, 0.334)], "grey", 6)
        for a in np.arange(6) * math.pi / 3:
            d = np.array([math.cos(a), math.sin(a)])
            rod(m, (*(centre + 0.201 * d), 6.713), (*(centre + 0.335 * d), 7.321), 0.028, "iron", 4)
        m.turned(centre, [(7.303, 0.377), (7.403, 0.384), (7.603, 0.095), (7.782, 0.044)], "bronze", 8)
    return treads


if __name__ == "__main__":
    mesh = Museum(atlas())
    facade(mesh)
    treads = entrance(mesh)
    roofs(mesh)
    mesh.save(
        ROOT / "public/national-museum.glb",
        "Národní muzeum",
        "Original exterior based on IPR Praha 3D model and 2023 photomesh (CC BY 4.0)",
        extent=70,
        extras=terrace(mesh, treads),
    )
