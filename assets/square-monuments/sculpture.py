"""Cast figures, drapery and regalia in local metres. Figures face positive Y."""

import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "assets/national-theatre"))
sys.path.insert(0, str(ROOT / "assets/old-town-square"))
from craft import rod
from statuary import sweep


class Cast:
    """Draw a figure in its own pose on any face of the pedestal."""

    def __init__(self, mesh, origin, scale=1, angle=0):
        self.mesh = mesh
        self.origin = np.array(origin)
        a = math.radians(angle)
        self.rotation = np.array([[math.cos(a), math.sin(a), 0], [-math.sin(a), math.cos(a), 0], [0, 0, 1]])
        self.scale = scale

    def face(self, points, mat, uv=None, normals=None):
        points = self.origin + np.asarray(points) @ self.rotation * self.scale
        if uv is None and normals is not None:
            # Continuous coordinates keep the patina and vertices shared across a casting.
            uv = 0.5 + 0.48 * np.sin(points[:, [0, 2]] * 2.4 + points[:, 1:2])
        self.mesh.face(points, mat, uv, None if normals is None else np.asarray(normals) @ self.rotation)

    def limb(self, points, radii, depths=None, mat="bronze", sides=12):
        sweep(self, points, radii, radii if depths is None else depths, mat, sides)

    def rings(self, profile, mat, sides=24, folds=0):
        # Horizontal elliptical sections; fluting twists with the fall of the cloth.
        theta = np.arange(sides) * math.tau / sides
        rows = []
        for x, y, z, w, d in profile:
            k = 1 + folds * np.cos(8 * theta + z * 1.7)
            rows.append(
                np.column_stack((x + w * k * np.cos(theta), y + d * k * np.sin(theta), np.full(sides, z)))
            )
        normals = []
        for i, row in enumerate(rows):
            n = np.cross(
                np.roll(row, -1, axis=0) - np.roll(row, 1, axis=0),
                rows[min(i + 1, len(rows) - 1)] - rows[max(0, i - 1)],
            )
            normals.append(n / np.linalg.norm(n, axis=1)[:, None])
        for i in range(len(rows) - 1):
            for j in range(sides):
                k = (j + 1) % sides
                ids = [(i, j), (i, k), (i + 1, k), (i + 1, j)]
                self.face([rows[a][b] for a, b in ids], mat, normals=[normals[a][b] for a, b in ids])
        self.face(rows[0][::-1], mat)
        self.face(rows[-1], mat)

    def oval(self, centre, radii, mat="bronze", sides=12):
        x, y, z = centre
        w, d, h = radii
        self.rings(
            [
                (x, y, z + h * math.sin(t), w * math.cos(t), d * math.cos(t))
                for t in np.linspace(-1.54, 1.54, 8)
            ],
            mat,
            sides,
        )


def head(c, z, style):
    """Face, hair and headdress, at life size before the whole figure is scaled."""
    c.rings(
        [
            (0, 0.015, z - 0.12, 0.071, 0.075),
            (0, 0.03, z - 0.075, 0.095, 0.105),
            (0, 0.016, z, 0.112, 0.115),
            (0, 0, z + 0.10, 0.115, 0.118),
            (0, -0.015, z + 0.16, 0.088, 0.092),
        ],
        "bronze",
    )
    c.limb(
        [(0, 0.105, z + 0.06), (0, 0.138, z + 0.006), (0, 0.126, z - 0.012)],
        [0.022, 0.030, 0.021],
        mat="edge",
    )
    for s in (-1, 1):
        if style in ("rider", "king"):
            c.oval((s * 0.047, 0.110, z + 0.026), (0.028, 0.009, 0.009), "hair", 8)
        c.limb(
            [(s * 0.018, 0.113, z + 0.051), (s * 0.058, 0.105, z + 0.057), (s * 0.085, 0.084, z + 0.045)],
            [0.009, 0.013, 0.007],
            mat="edge",
            sides=6,
        )
        c.oval((s * 0.106, 0.001, z + 0.008), (0.023, 0.026, 0.043))
    if style in ("king", "monk", "bishop", "rider"):
        c.rings(
            [
                (0, 0.066, z - 0.161, 0.027, 0.035),
                (0, 0.064, z - 0.113, 0.072, 0.062),
                (0, 0.056, z - 0.068, 0.094, 0.069),
                (0, 0.057, z - 0.039, 0.082, 0.063),
            ],
            "hair",
            20,
            0.09,
        )
    if style == "rider":
        c.rings(
            [
                (0, 0, z + 0.038, 0.127, 0.134),
                (0, 0, z + 0.092, 0.135, 0.143),
                (0, -0.008, z + 0.19, 0.096, 0.105),
                (0, -0.013, z + 0.265, 0.014, 0.017),
            ],
            "edge",
        )
        c.limb([(0, 0.139, z + 0.09), (0, 0.139, z + 0.025)], [0.014, 0.013], mat="edge")
    elif style == "bishop":
        c.rings(
            [
                (0, 0, z + 0.06, 0.124, 0.113),
                (0, 0, z + 0.17, 0.15, 0.105),
                (0, 0, z + 0.33, 0.09, 0.055),
                (0, 0, z + 0.41, 0.012, 0.014),
            ],
            "edge",
        )
    elif style in ("veil", "abbess", "king"):
        for s in (-1, 1):
            c.limb(
                [
                    (s * 0.06, -0.035, z + 0.14),
                    (s * 0.115, -0.04, z + 0.06),
                    (s * 0.122, -0.04, z - 0.12),
                    (s * 0.137, -0.06, z - 0.19),
                ],
                [0.068, 0.075, 0.066, 0.052],
                mat="cloth" if style != "king" else "hair",
            )
        c.oval((0, -0.026, z + 0.12), (0.119, 0.116, 0.067), "cloth" if style != "king" else "hair")
    if style == "king":
        c.rings(
            [
                (0, 0, z + 0.105, 0.132, 0.135),
                (0, 0, z + 0.136, 0.151, 0.149),
                (0, 0, z + 0.18, 0.145, 0.145),
            ],
            "edge",
        )
        for i in range(8):
            a = i * math.tau / 8
            x, y = 0.142 * math.cos(a), 0.142 * math.sin(a)
            c.limb(
                [(x, y, z + 0.158), (1.05 * x, 1.05 * y, z + 0.215), (1.09 * x, 1.09 * y, z + 0.244)],
                [0.032, 0.024, 0.008],
                mat="edge",
                sides=7,
            )
            c.oval((1.05 * x, 1.05 * y, z + 0.207), (0.039, 0.028, 0.017), "edge", 8)


def standing(c, style, pose=0):
    royal = style == "king"
    hem = 0.38 if royal else 0.04
    c.rings(
        [
            (0, -0.02, hem, 0.30, 0.208),
            (0.015, -0.03, hem + 0.09, 0.31, 0.215),
            (0.02, 0, 0.53, 0.26, 0.18),
            (0.035, 0.015, 0.86, 0.206, 0.149),
            (0.02, 0.012, 1.08, 0.165, 0.135),
            (0, 0, 1.35, 0.22, 0.151),
            (0, 0, 1.49, 0.253, 0.143),
            (0, 0, 1.54, 0.12, 0.10),
        ],
        "bronze",
        40,
        0.09,
    )
    # Mantle falls behind the hands, with a broader shoulder and a weighted hem.
    c.rings(
        [
            (0, -0.13, 0.14, 0.30, 0.124),
            (0, -0.125, 0.32, 0.294, 0.13),
            (0.035, -0.106, 0.84, 0.249, 0.129),
            (0, -0.077, 1.20, 0.232, 0.137),
            (0, -0.049, 1.43, 0.284, 0.145),
            (0, -0.035, 1.52, 0.176, 0.121),
        ],
        "cloth",
        40,
        0.12,
    )
    for s in (-1, 1):
        if royal:
            c.limb(
                [(s * 0.13, 0, 0.49), (s * 0.135, 0.01, 0.28), (s * 0.14, 0.015, 0.075)],
                [0.108, 0.084, 0.069],
                mat="hair",
            )
        c.oval((s * 0.126, 0.092, 0.057), (0.09, 0.167, 0.063), "hair")
    c.oval((0, 0, 1.53), (0.092, 0.096, 0.118))
    head(c, 1.685, style)
    if royal:
        c.rings([(0, 0.012, 0.96, 0.197, 0.167), (0, 0.013, 1.024, 0.194, 0.165)], "edge")
        # The mantle crosses the tunic from two shoulder clasps. Its raised
        # borders and the bosses on the belt catch light against the drapery.
        for side in (-1, 1):
            c.limb(
                [
                    (side * 0.15, 0.105, 1.49),
                    (side * 0.207, 0.11, 1.37),
                    (side * 0.238, 0.079, 1.18),
                    (side * 0.238, 0.066, 1.02),
                ],
                [0.017, 0.019, 0.016, 0.012],
                mat="edge",
            )
            c.oval((side * 0.15, 0.116, 1.48), (0.043, 0.024, 0.044), "edge")
        c.limb(
            [(-0.15, 0.12, 1.48), (0, 0.155, 1.435), (0.15, 0.12, 1.48)], [0.012, 0.017, 0.012], mat="edge"
        )
        for a in np.linspace(0.20, math.pi - 0.20, 7):
            c.oval(
                (0.19 * math.cos(a), 0.014 + 0.165 * math.sin(a), 0.996), (0.019, 0.017, 0.022), "hair", 8
            )
        wrists = [(-0.226, 0.167, 1.07), (0.36, 0.32, 1.17)]
    else:
        wrists = [(-0.16, 0.156, 1.03 + pose * 0.08), (0.20, 0.17, 1.26 - pose * 0.07)]
    for s, wrist in zip((-1, 1), wrists):
        elbow = (s * 0.30, 0.02, 1.16)
        c.limb(
            [(s * 0.21, 0, 1.42), elbow, (wrist[0], wrist[1] - 0.035, wrist[2])],
            [0.123, 0.116, 0.077],
            mat="cloth",
        )
        c.oval(wrist, (0.058, 0.083, 0.059), "edge")
    if royal:
        c.limb([(0.48, 0.33, 1.17), (0.28, 0.35, 1.18)], [0.036, 0.036], mat="edge")
        c.oval((0.44, 0.38, 1.135), (0.048, 0.038, 0.019), "edge")
        rod(c, (-0.216, 0.164, 0.13), (-0.226, 0.17, 1.145), 0.024, "edge")
        rod(c, (-0.15, 0.168, 1.036), (-0.31, 0.168, 1.036), 0.021, "edge")
    elif style == "bishop":
        rod(c, (0.26, 0.15, 0.05), (0.26, 0.15, 1.94), 0.016, "edge")
        c.limb(
            [
                (0.26, 0.15, 1.92),
                (0.29, 0.15, 2.01),
                (0.35, 0.15, 2.025),
                (0.38, 0.15, 1.99),
                (0.36, 0.15, 1.95),
            ],
            [0.02] * 5,
            mat="edge",
        )
    elif style == "abbess":
        c.face([(-0.16, 0.21, 1.02), (0.04, 0.23, 1.05), (0.04, 0.21, 1.26), (-0.16, 0.19, 1.24)], "edge")
