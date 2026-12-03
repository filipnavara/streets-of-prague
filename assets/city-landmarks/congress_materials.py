"""Single-pane Spectrofloat glass, anodised frames, PV modules and folded aluminium."""

import numpy as np
from PIL import Image

from craft import Atlas


def textures():
    y, x = np.mgrid[:96, :64]
    u, v = x / 63, y / 95
    images = {}
    # Bronze tint lets some warm interiors and blinds read behind the sky reflection.
    for i in range(8):
        cloud = 7 * np.sin(2.4 * u + 3.8 * v + i * 0.73) + 3 * np.cos(4 * u - 5 * v + i)
        # A soft, broken roofline runs across adjacent panes. The bronze
        # coating reflects a cooler sky above it and warm city blocks below.
        field = (u + i) * np.pi / 4
        ridge = 0.61 - 0.08 * np.cos(field) + 0.022 * np.sin(9 * field) + 0.017 * np.sin(19 * field)
        ridge -= 0.075 * ((field > 2.1) & (field < 2.65))
        skyline = np.tanh((ridge - v) * 25)
        horizon = 16 * skyline + 15 * (1 - v)
        pane = np.array([106, 101, 90]) + (cloud + horizon)[:, :, None] * [0.80, 1.0, 1.30]
        pane += 6 * np.sin(i * 2.4)
        if i in (0, 3):
            blind = np.array([144, 130, 102]) + (3 * np.cos(2.3 * y) + 6 * u)[:, :, None]
            pane = np.where((v < 0.24 + i * 0.09)[:, :, None], blind, pane)
        images[f"glass{i}"] = Image.fromarray(pane.clip(0, 255).astype("uint8"))
    lobby = np.array([68, 70, 63]) + (10 * np.cos(v * 3.5) + 7 * np.cos(1.7 * u + 2.2 * v))[:, :, None]
    images["lobby"] = Image.fromarray(lobby.astype("uint8"))

    y, x = np.mgrid[:96, :144]
    seam = -23 * (x < 2) + 7 * (x == 2) - 13 * (y < 2)
    grain = np.random.default_rng(1981).normal(0, 1.6, x.shape)
    images["enamel"] = Image.fromarray(
        (np.array([219, 218, 210]) + (seam + grain)[:, :, None]).astype("uint8")
    )
    ribs = 4 * np.cos(x * np.pi / 2) + seam + grain
    images["ribbed"] = Image.fromarray((np.array([208, 210, 206]) + ribs[:, :, None]).astype("uint8"))
    # A tilted rack has six framed modules. Keep their wafer grid in the atlas.
    y, x = np.mgrid[:80, :192]
    cells = 6 * (x % 5 == 0) + 6 * (y % 8 == 0)
    frame = (x % 32 < 2) | (y < 2) | (y > 77) | (x == 191)
    pv = np.array([54, 65, 85]) + (cells + 4 * np.sin(x // 32 * 2.3) + y / 16)[:, :, None]
    pv[frame] = (151, 158, 162)
    images["pv"] = Image.fromarray(pv.astype("uint8"))
    return Atlas(
        512,
        images,
        {
            "mullion": (102, 91, 72),
            "frame-edge": (151, 136, 108),
            "soffit": (170, 170, 160),
            "seal": (56, 55, 51),
            "cap": (171, 175, 170),
            "service-roof": (134, 133, 122),
            "membrane": (105, 107, 103),
            "interior-pier": (166, 157, 134),
            "timber": (97, 78, 64),
            "vent": (112, 122, 122),
        },
    )
