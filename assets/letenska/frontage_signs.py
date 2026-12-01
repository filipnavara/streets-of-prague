"""Enamel street plates and fixed traffic signs on the Josefská façade."""

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from craft import rod

COLORS = {"sign-metal": (131, 135, 127)}
# From the ends of the surveyed western wall, in the landmark's east/north frame.
ALONG = np.array([0.7851, -13.0171]) / math.hypot(0.7851, 13.0171)
OUT = np.array([ALONG[1], -ALONG[0]])


def label(size, ground, ink, rows, border=True):
    w, h = size
    im = Image.new("RGB", size, ground)
    d = ImageDraw.Draw(im)
    if border:
        d.rounded_rectangle((2, 2, w - 3, h - 3), radius=4, outline=ink, width=2)
    for text, y, height in rows:
        d.text((w / 2, y), text, font=ImageFont.load_default(size=height), fill=ink, anchor="mm")
    return im


def images():
    white, red, dark = (234, 232, 218), (166, 42, 38), (39, 46, 48)
    tiles = {
        "josefska": label(
            (204, 69), (140, 43, 42), white, [("JOSEFSKÁ", 25, 28), ("MALÁ STRANA  ·  PRAHA 1", 53, 10)]
        ),
        "house-number": label((68, 64), (146, 42, 40), white, [("34", 21, 30), ("MALÁ STRANA", 49, 8)]),
        "except-trams": label((80, 38), white, dark, [("MIMO", 10, 13), ("MHD", 26, 14)]),
    }
    im = Image.new("RGB", (96, 96), white)
    d = ImageDraw.Draw(im)
    d.ellipse((2, 2, 93, 93), fill=white, outline=red, width=9)
    d.ellipse((48, 20, 58, 30), fill=dark)
    for points, thickness in [
        ([(50, 32), (43, 52), (54, 62), (61, 75)], 6),
        ([(44, 51), (40, 64), (33, 73)], 6),
        ([(49, 34), (59, 45), (66, 47)], 4),
        ([(49, 35), (39, 40), (35, 50)], 4),
    ]:
        d.line(points, fill=dark, width=thickness, joint="curve")
    tiles["no-pedestrians"] = im
    im = Image.new("RGB", (96, 96), white)
    d = ImageDraw.Draw(im)
    d.ellipse((3, 3, 92, 92), fill=(43, 88, 141))
    d.polygon([(24, 25), (29, 19), (58, 48), (65, 40), (71, 70), (41, 64), (49, 57)], fill=white)
    tiles["pass-right"] = im
    im = Image.new("RGB", (96, 96), white)
    d = ImageDraw.Draw(im)
    d.ellipse((2, 2, 93, 93), outline=red, width=9)
    d.polygon([(40, 14), (56, 14), (48, 23)], fill=dark)
    d.polygon([(40, 82), (56, 82), (48, 73)], fill=dark)
    d.text((48, 41), "3,1", font=ImageFont.load_default(size=29), fill=dark, anchor="mm")
    d.text((48, 63), "m", font=ImageFont.load_default(size=16), fill=dark, anchor="mm")
    tiles["arch-height"] = im
    return tiles


def wall_point(y, depth):
    origin = np.array([-17.2405, 4.3618])
    return origin + ALONG * ((y - origin[1]) / ALONG[1]) + OUT * depth


def plate(mesh, key, y, z, w, h, depth, circular=False):
    centre = wall_point(y, depth)
    if circular:
        angles = np.arange(24) * math.tau / 24
        xy = np.column_stack((np.cos(angles), np.sin(angles))) * 0.5
    else:
        xy = np.array([[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]])
    points = [[*(centre + ALONG * (u * w)), z + v * h] for u, v in xy]
    mesh.face(points, key, [(u + 0.5, 0.5 - v) for u, v in xy])
    back = np.array(points) - [*(OUT * 0.034), 0]
    for i in range(len(points)):
        k = (i + 1) % len(points)
        mesh.face([points[i], back[i], back[k], points[k]], "sign-metal")
    mesh.face(back[::-1], "sign-metal")


def build(mesh):
    # The road has a rectangular mouth. A pole on each side keeps its signs
    # visible when looking from the square. The temporary roadworks signs are omitted.
    for y, top in [(3.17, 3.55), (-2.87, 3.03)]:
        xy = wall_point(y, 0.27)
        rod(mesh, (*xy, -0.5), (*xy, top), 0.036, "sign-metal", 8)
    plate(mesh, "no-pedestrians", 3.17, 3.44, 0.63, 0.63, 0.34, True)
    plate(mesh, "pass-right", 3.17, 2.77, 0.63, 0.63, 0.34, True)
    plate(mesh, "except-trams", 3.17, 2.23, 0.54, 0.27, 0.34)
    plate(mesh, "arch-height", -2.87, 2.89, 0.63, 0.63, 0.34, True)
    plate(mesh, "josefska", -3.63, 3.55, 0.76, 0.26, 0.12)
    plate(mesh, "house-number", -9.09, 3.50, 0.27, 0.25, 0.13)
