"""Generate one repeating linear RGB texture for the landmark shaders.

R contains limewash, rain streaks and aggregate. G is staggered masonry,
rescaled to the course height of each material. B contains sawn wood grain.
"""

from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter


def detail(size=512):
    rng = np.random.default_rng(1807)
    y, x = np.indices((size, size)) / size

    def noise(sigma):
        v = gaussian_filter(rng.normal(size=x.shape), sigma, mode="wrap")
        return (v - v.mean()) / v.std()

    grit = noise(0.55)
    cloud = noise(19)
    fleck = noise(2.4)
    streaks = np.maximum(noise((48, 2.4)) - 0.8, 0) * np.maximum(0.65 + 0.38 * cloud, 0)
    lime = (
        0.514
        + 0.042 * grit
        + 0.027 * fleck
        + 0.032 * cloud
        - 0.082 * streaks
        - 0.06 * np.maximum(grit - 1.24, 0)
    )

    # Recessed mortar. Highlight one lip, leaving the opposite edge dark.
    v = 10 * y + 0.018 * fleck + 0.03 * cloud
    u = 5 * x + 0.5 * (np.floor(v) % 2) + 0.007 * fleck + 0.02 * noise(13)
    blocks = rng.uniform(-0.067, 0.067, (10, 5))[np.floor(v).astype(int) % 10, np.floor(u).astype(int) % 5]
    edge = np.minimum(np.minimum(u % 1, 1 - u % 1) * 2, np.minimum(v % 1, 1 - v % 1))
    masonry = 0.535 + blocks + 0.034 * grit + 0.024 * fleck + 0.023 * cloud
    masonry += 0.115 * np.exp(-(((v % 1 - 0.055) / 0.023) ** 2))
    masonry -= 0.28 * np.clip((0.056 - edge) * 29, 0, 1)

    bend = noise((55, 14)) * 0.022
    grain = x + bend + 0.002 * noise((18, 3))
    rings = np.sin(2 * np.pi * grain * 38 + 1.6 * noise((62, 9)))
    wood = 0.5 + 0.09 * rings + 0.048 * noise((34, 1.1)) + 0.025 * grit + 0.04 * cloud
    rgb = np.stack([lime, masonry, wood], axis=-1)
    return Image.fromarray(np.uint8(np.clip(rgb, 0, 1) * 255))


if __name__ == "__main__":
    detail().save(Path(__file__).resolve().parents[1] / "public/landmark-detail.png", optimize=True)
