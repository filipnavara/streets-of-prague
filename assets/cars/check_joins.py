"""Measure the shared edges of the bonnet and both wings, before mesh compression.
blender -b --factory-startup --python-exit-code 1 -P assets/cars/check_joins.py
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import avanta
import cargo
import classic
import liftback
import patrol
import pico
import prostor
import rancher
import sedan
import silhouette
import torra
import vima


def check(name, lid, belt, width):
    # The taxi uses a slightly different arch radius from its donor pressing.
    # Allow a tenth of a millimetre for that and float32 position rounding.
    worst = 0
    for side in (-1, 1):
        for i in range(101):
            x, y, z = lid(i / 100, side)
            h = belt(x)
            gap = math.hypot(y - side * width(x, h), z - h)
            if not math.isfinite(gap) or gap > 0.0001:
                raise ValueError(f"{name} at x={x:.4f}, side {side}: {gap * 1000:.3f} mm gap")
            worst = max(worst, gap)
    print(f"{name}: {worst * 1000:.3f} mm")


if __name__ == "__main__":
    for model in (avanta, vima, torra, prostor, pico, liftback, rancher):
        check(model.__name__, model.bonnet, model.belt, model.width)
    for model in (classic, silhouette):
        for k in (-1, 1):
            check(f"{model.__name__} {k:+}", lambda t, q: model.deck(k, t, q), model.belt, model.width)
    for k in (-1, 1):
        check(f"sedan {k:+}", lambda t, q: sedan.deck(k, t, q), sedan.belt, sedan.side_width)
    for van in (cargo.Van(False), cargo.Van(True)):
        check(van.name, van.bonnet, van.belt, van.width)
    check("police", avanta.bonnet, avanta.belt, patrol.estate_width)
    check("police_city", avanta.bonnet, avanta.belt, patrol.width)
