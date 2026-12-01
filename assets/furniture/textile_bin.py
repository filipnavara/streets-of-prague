"""Bake the unbranded Czech textile collection decals. Run with pipeline/.venv/bin/python."""
import os
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[2]
FONTS = Path(os.environ.get("PRINT_FONT_DIR", "/System/Library/Fonts/Supplemental"))
paper, ink, green = "#eeeedd", "#263e3a", "#31695d"
atlas = Image.new("RGB", (512, 512), "white")
draw = ImageDraw.Draw(atlas)


def caption(x, y, words, size, colour, *, bold=True):
    family = "Arial Narrow Bold.ttf" if bold else "Arial.ttf"
    draw.text((x, y), words, font=ImageFont.truetype(str(FONTS / family), size),
              fill=colour, anchor="mt")


# The largest text reads from across the pavement. The ink is limited to two
# colours, including the three silhouettes of accepted items on the lower half.
draw.rectangle((0, 0, 511, 336), fill=paper)
draw.rectangle((0, 0, 511, 42), fill=green)
caption(256, 10, "SBĚR POUŽITÉHO TEXTILU", 23, paper)
caption(256, 54, "ODĚVY A OBUV", 72, ink)
draw.line((29, 139, 482, 139), fill=green, width=3)

# Short-sleeved shirt, a pair of trousers with a stitched pocket, a lace-up shoe.
draw.polygon([(34, 183), (65, 157), (83, 153), (94, 161), (106, 153),
              (123, 157), (151, 181), (135, 205), (123, 197), (123, 251),
              (65, 251), (65, 197), (52, 205)], fill=green)
draw.arc((80, 146, 108, 168), 0, 180, fill=paper, width=3)
draw.line((69, 244, 119, 244), fill=paper, width=2)
draw.polygon([(217, 153), (282, 153), (296, 251), (261, 251),
              (250, 195), (238, 251), (203, 251)], fill=green)
draw.line((218, 164, 282, 164), fill=paper, width=3)
draw.arc((211, 153, 241, 183), 15, 90, fill=paper, width=3)
draw.line((250, 165, 250, 180, 246, 184), fill=paper, width=2)
draw.polygon([(349, 188), (366, 199), (383, 197), (391, 177), (402, 177),
              (420, 197), (438, 208), (468, 216), (474, 223), (471, 239),
              (456, 244), (344, 244), (342, 234)], fill=green)
draw.line((345, 234, 448, 235, 471, 228), fill=paper, width=3)
for x, y in [(401, 190), (407, 197), (415, 204)]:
    draw.line((x - 5, y + 5, x + 3, y - 2), fill=paper, width=3)

draw.rectangle((0, 271, 511, 336), fill=green)
caption(256, 286, "Vkládejte v zavázaných pytlích.", 28, paper, bold=False)

# Narrow side marking and small pull instruction. Leave a white field around
# (470, 445), the texel shared with the unprinted steelwork in furnitureParts.
draw.rectangle((0, 345, 367, 446), fill=paper)
draw.rectangle((0, 345, 11, 446), fill=green)
draw.arc((55, 360, 80, 387), 175, 450, fill=green, width=5)
draw.line((67, 385, 67, 391, 27, 414, 27, 420, 107, 420, 107, 414, 67, 391),
          fill=green, width=5)
caption(228, 362, "TEXTIL", 73, ink)
draw.rectangle((0, 465, 300, 511), fill=paper)
caption(150, 473, "PŘITÁHNĚTE K SOBĚ", 29, ink)

# Neutral multiplier for the painted casing and its access door. Most of the
# dirt sits just above pavement level, with a handful of vertical rain runs.
rng = random.Random(138)
paint = Image.new("RGB", (132, 72))
grit = ImageDraw.Draw(paint)
for y in range(72):
    for x in range(132):
        foot = (y / 71) ** 4
        shade = round(251 - 30 * foot - rng.uniform(0, 2 + 11 * foot))
        grit.point((x, y), fill=(shade, shade - 1, shade - 3))
for _ in range(55):
    x, y = rng.randrange(132), rng.randrange(38, 72)
    shade = rng.randrange(196, 230)
    grit.line((x, y, x, y + rng.randrange(2, 8)), fill=(shade, shade - 3, shade - 6))
atlas.paste(paint, (376, 348))

atlas.save(ROOT / "public/textile-container.webp", lossless=True, method=6)
