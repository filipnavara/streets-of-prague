"""Original materials for the Kinský villa, including single sashes and the frieze."""

import math

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

from craft import Atlas
from materials import SCALE


def glazing(arched=False, doors=False):
    width, height = 88, 160
    y, x = np.indices((height, width))
    # Reflected sky above the meeting rail; the bottom lights catch the garden.
    light = 16 * (1 - y / height) + 4 * np.sin(y / 11 + x / 21) + 2 * np.cos(x / 8)
    base = np.array([101, 119, 119]) if doors else np.array([101, 123, 130])
    im = Image.fromarray(np.uint8(base + light[:, :, None]))
    d = ImageDraw.Draw(im)
    paint, bevel = (211, 210, 192), (139, 143, 132)
    spring = 38 if arched else 0
    for xx in (0, 22, 43, 65, 85):
        thick = 3 if xx in (0, 43, 85) else 1
        d.rectangle((xx, spring, xx + thick, height), fill=paint)
    for yy in (spring, 72, 111, 156):
        d.rectangle((0, yy, 87, yy + (3 if yy in (spring, 72) else 1)), fill=paint)
        d.line((0, yy + 3, 87, yy + 3), fill=bevel)
    if arched:
        for a in (30, 60, 90, 120, 150):
            r = math.radians(a)
            d.line((44, spring, 44 + 48 * math.cos(r), spring - 42 * math.sin(r)), fill=paint, width=2)
        d.arc((34, spring - 9, 54, spring + 9), 180, 360, fill=paint, width=2)
    if doors:
        d.rectangle((1, 123, 86, 159), fill=paint)
        for xx in (5, 48):
            d.rectangle((xx, 126, xx + 33, 153), outline=bevel, width=2)
        d.rectangle((39, 93, 41, 101), fill=(127, 100, 58))
    return im


def textures():
    rng = np.random.default_rng(94708)
    y, x = np.indices((144, 144))
    slate_row = y // 12
    joint = x + 8 * (slate_row % 2)
    variation = rng.normal(0, 3.2, (12, 9))[slate_row, joint // 16 % 9]
    slate = variation + rng.normal(0, 2.5, x.shape) - 13 * ((joint % 16 == 0) | (y % 12 == 0))
    slate += 5 * (y % 12 == 11)
    SCALE['kinsky-slate'] = (3.15, 2.85)
    needles = rng.normal(0, 7.5, (120, 120))
    needles += 16 * gaussian_filter(needles, 2, mode='wrap')
    foliage = np.uint8(np.clip([57, 78, 42] + needles[:, :, None] * [0.72, 1, 0.62], 0, 255))

    # Letterpress capitals on the short stucco frieze below the garden pediment.
    # Draw only the inscription into the atlas. The surrounding mouldings are mesh.
    label = Image.new('RGB', (240, 40), (222, 216, 200))
    d = ImageDraw.Draw(label)
    alphabet = {
        'M': [[(0, 24), (0, 2), (9, 19), (18, 2), (18, 24)]],
        'U': [[(0, 2), (0, 18), (3, 23), (7, 25), (11, 25), (16, 22), (18, 18), (18, 2)]],
        'S': [[(17, 5), (14, 2), (5, 2), (1, 5), (0, 9), (3, 12), (15, 16), (18, 19), (16, 23), (12, 25), (4, 24), (0, 21)]],
        'A': [[(0, 25), (9, 1), (18, 25)], [(4, 16), (14, 16)]],
        'I': [[(9, 2), (9, 25)], [(4, 2), (14, 2)], [(4, 25), (14, 25)]],
        'O': [[(5, 2), (13, 2), (17, 5), (19, 13), (17, 21), (13, 25), (5, 25), (1, 21), (0, 13), (1, 6), (5, 2)]],
        'N': [[(0, 25), (0, 2), (18, 25), (18, 2)]],
    }
    for i, char in enumerate('MUSAION'):
        for stroke in alphabet[char]:
            d.line([(28 + i * 27 + u, 6 + v) for u, v in stroke], fill=(72, 64, 54), width=3)
    # Small ripples from the fountain nozzles, seen against the stone basin.
    wy, wx = np.indices((96, 96))
    ripple = np.zeros_like(wx, dtype=float)
    for cx, cy in [(48, 48), (32, 54), (61, 38), (58, 60)]:
        dist = np.hypot(wx - cx, wy - cy)
        ripple += 5.2 * np.cos(dist * 1.8) * np.exp(-dist / 18)
    water = np.uint8([91, 112, 102] + (ripple + rng.normal(0, 0.8, wx.shape))[:, :, None])
    images = {
        'kinsky-slate': Image.fromarray(np.uint8(np.clip([88, 94, 103] + slate[:, :, None], 0, 255))),
        'yew': Image.fromarray(foliage), 'frieze': label, 'sash': glazing(),
        'fanlight': glazing(arched=True), 'balcony-door': glazing(arched=True, doors=True),
        'door': glazing(doors=True), 'basin-water': Image.fromarray(water),
    }
    return Atlas(512, images, {
        'lime': (229, 224, 208), 'trim': (241, 235, 217), 'string': (207, 200, 181),
        'sandstone': (192, 170, 140), 'stone': (203, 185, 157), 'plinth': (174, 166, 151),
        'tread': (188, 180, 166), 'iron': (54, 59, 57), 'lead': (114, 118, 120),
        'terrace': (177, 174, 166), 'screen': (218, 210, 190),
    })
