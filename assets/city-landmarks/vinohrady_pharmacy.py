"""Šrobárova pharmacy east of the hospital gate, IPR 110548."""

import numpy as np
from craft import rod
from masonry import arch
from PIL import Image, ImageDraw


def textures(images, font):
    green = "#185447"
    sign = Image.new("RGB", (612, 38), "#f4f3e8")
    d = ImageDraw.Draw(sign)
    d.text(
        (320, 18), "LÉKÁRNA - ZDRAVOTNICKÉ POTŘEBY", anchor="mm", fill=green, font=font.font_variant(size=30)
    )
    cross = Image.new("RGB", (64, 64), "#f5f4ed")
    c = ImageDraw.Draw(cross)
    c.rectangle((21, 5, 42, 58), fill=green)
    c.rectangle((5, 21, 58, 42), fill=green)
    sign.paste(cross.resize((34, 34)), (7, 2))
    images["chemist"] = sign
    images["green-cross"] = cross
    blocks = Image.new("RGB", (192, 48), "#838b80")
    d = ImageDraw.Draw(blocks)
    for x in range(0, 192, 16):
        for y in range(0, 48, 16):
            d.rectangle((x + 1, y + 1, x + 14, y + 14), fill="#62746f", outline="#53605e")
            d.line((x + 3, y + 11, x + 3, y + 3, x + 11, y + 3), fill="#a9b5af")
    images["glass-blocks"] = blocks

    # Posters, notices and boxes visible behind the three panes.
    rng = np.random.default_rng(548)
    for i, paper in enumerate(["#7ea2ae", "#dbded1", "#d9b763"]):
        im = Image.new("RGB", (180, 144), "#324042")
        d = ImageDraw.Draw(im)
        for row in range(2):
            for col in range(3):
                x = 6 + col * 57 + int(rng.integers(5))
                y = 6 + row * 67 + int(rng.integers(5))
                d.rectangle((x, y, x + 50, y + 60), fill=paper)
                d.rectangle((x + 3, y + 3, x + 47, y + 9), fill=green if i == 1 else "#854836")
                if i != 1:
                    d.ellipse((x + 10, y + 13, x + 40, y + 41), fill="#d8dad1")
                    d.rectangle((x + 18, y + 18, x + 29, y + 39), fill="#76938d")
                for k in range(14 if i == 1 else 45, 58, 5):
                    d.line((x + 4, y + k, x + int(rng.integers(27, 47)), y + k), fill="#555f60", width=2)
        ImageDraw.Draw(im, "RGBA").polygon([(0, 0), (110, 0), (22, 144), (0, 144)], fill=(216, 232, 240, 40))
        images[f"display{i}"] = im


def decorate(f, index):
    a, low, b, _ = f.shape.bounds
    mid = (a + b) / 2
    width = b - a
    if index < 5:
        f.finish("pewter-metal")
        return
    f.bands.append((low, 0.04, "oxblood-tile"))
    for z, h, d, key in [(4.02, 0.52, 1.02, "pink-stone"), (4.54, 0.12, 1.06, "lead")]:
        f.ledge(mid, z, width + 2 * d, h, d, key)
    if index != 9:
        for i in range(round(width / 3.5)):
            x = a + (i + 0.5) * width / round(width / 3.5)
            f.opening(x, 2.93, 2.05, 0.59, frame=0.045, trim="pink-stone", infill="glass-blocks")
        f.finish("rose")
        return

    def panel(dx, z, w, h, depth, key):
        f.mesh.face(f.lift(arch(mid + dx, z, w, h, "square"), depth), key)

    for offset in (-7.15, -4.41, -1.7, 1.06, 3.83, 6.6):
        f.opening(
            mid + offset, 3.06, 1.98, 0.52, frame=0.04, depth=0.09, trim="pink-stone", infill="glass-blocks"
        )
    for offset in (-7.15, 6.6):
        x = mid + offset
        f.opening(x, -0.18, 1.38, 2.84, depth=0.43, frame=0.09, trim="pink-stone", infill="entry-glass")
        f.ledge(x, -0.26, 1.77, 0.12, 0.43, "granite")
        f.relief(arch(x + 0.39, 0.77, 0.045, 0.58, "square"), -0.32, "aluminium", -0.42)
        rod(f.mesh, *f.lift([[x + 0.85, -0.22], [x + 0.85, 4.04]], 0.09), 0.056, "lead")
    f.ledge(mid + 0.61, 0.48, 7.88, 2.54, 0.32, "umber-metal")
    for i in range(3):
        panel(0.61 + 2.55 * (i - 1), 0.64, 2.32, 1.76, 0.335, f"display{i}")
    panel(0.61, 2.52, 7.62, 0.39, 0.34, "chemist")
    f.ledge(mid + 0.61, 0.41, 8.12, 0.08, 0.51, "pewter-metal")
    panel(-5.65, 2.47, 0.62, 0.62, 0.08, "green-cross")
    f.ledge(mid - 9.36, 0.63, 1.24, 1.33, 0.09, "oxblood-tile")
    panel(-9.36, 0.76, 0.98, 1.08, 0.1, "display1")
    f.finish("rose")
