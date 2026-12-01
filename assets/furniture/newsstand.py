"""Bake the kiosk's fascia and fictional Czech papers, using the original poster illustrations."""
from pathlib import Path
import os
import random

from PIL import Image, ImageDraw, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
fonts = Path(os.environ.get("PRINT_FONT_DIR", "/System/Library/Fonts/Supplemental"))
source = Image.open(HERE / "poster-art.webp").convert("RGB")
atlas = Image.new("RGB", (512, 512), "#fff")
bold, serif, narrow = "Arial Bold.ttf", "Georgia Bold.ttf", "Arial Narrow Bold.ttf"


def title(d, x, y, text, font, size, color, width):
    face = ImageFont.truetype(str(fonts / font), size)
    while d.textlength(text, font=face) > width:
        size -= 1
        face = ImageFont.truetype(str(fonts / font), size)
    d.text((x, y), text, font=face, fill=color, anchor="lt")


def put(tile, x, y):
    w, h = tile.size
    atlas.paste(tile.resize((w + 4, h + 4)), (x - 2, y - 2))
    atlas.paste(tile, (x, y))


def art(i, size):
    w, h = source.width // 3, source.height // 2
    x, y = i % 3 * w, i // 3 * h
    return ImageOps.fit(source.crop((x + 2, y + 2, x + w - 2, y + h - 2)), size)


sign = Image.new("RGB", (504, 64), "#244b47")
d = ImageDraw.Draw(sign)
title(d, 18, 8, "TRAFIKA", serif, 55, "#f7e9bc", 289)
d.line((318, 12, 318, 54), fill="#bba57b", width=2)
title(d, 333, 13, "NOVINY", bold, 21, "#eee1b9", 151)
title(d, 333, 39, "ČASOPISY", bold, 18, "#eee1b9", 151)
put(sign, 4, 3)

covers = [
    ("OBJEKTIV", "Portrét města", 0, "#323c49", "#f7ebd8"),
    ("Zvuk", "Jazz po setmění", 1, "#9d271e", "#ffedb5"),
    ("ZAHRADA", "Čas sklizně", 2, "#315d35", "#f0e2ac"),
    ("U stolu", "Ráno v pekárně", 3, "#e8d5b5", "#722b25"),
    ("TVAR", "České sklo", 4, "#123a54", "#c5e7db"),
    ("NA KOLEJÍCH", "Pražské linky", 5, "#deb552", "#233646"),
    ("Kulturní týden", "Filmy a výstavy", 0, "#e2d9c8", "#342c40"),
    ("Víkend", "Tipy na sobotu", 2, "#49344f", "#fff1bd"),
]
for i, (name, story, idx, bg, ink) in enumerate(covers):
    cover = Image.new("RGB", (240, 280), bg)
    d = ImageDraw.Draw(cover)
    title(d, 9, 8, name, serif if i % 2 else narrow, 48, ink, 221)
    cover.paste(art(idx, (228, 163)), (6, 62))
    title(d, 9, 235, story, bold, 25, ink, 218)
    d.rectangle((183, 262, 231, 275), fill="#f3eddf")
    for j in (187, 190, 195, 199, 205, 207, 212, 217, 219, 225):
        d.line((j, 264, j, 273), fill="#242729", width=1 + j % 2)
    put(cover.resize((120, 140), Image.Resampling.LANCZOS), 4 + 128 * (i % 4), 74 + 148 * (i // 4))

paper = Image.new("RGB", (396, 256), "#e8e1ce")
d = ImageDraw.Draw(paper)
title(d, 10, 7, "Pražský list", serif, 55, "#242723", 373)
d.rectangle((9, 64, 385, 69), fill="#9d322b")
title(d, 10, 78, "Nový život staré tržnice", bold, 33, "#222723", 379)
paper.paste(art(5, (168, 117)), (11, 124))
for column in (188, 256, 324):
    for line in range(19):
        x1 = column + (38 if line % 7 == 6 else 57)
        d.line((column, 125 + line * 6, x1, 125 + line * 6), fill="#77766b", width=2)
put(paper.resize((198, 128), Image.Resampling.LANCZOS), 4, 372)
# Rear shelving, printed once. Cartons, packs and their shelf labels remain visible
# in the gaps between the magazines that stand on the two projecting shelves.
stock = Image.new("RGB", (432, 244), "#5e5546")
d = ImageDraw.Draw(stock)
rng = random.Random(165)
tones = ["#e6d9bb", "#d9c8a9", "#eee2cf", "#a9966e", "#793e37", "#405c68", "#52534c"]
for row in range(4):
    bottom = 59 + 60 * row
    x = 5
    while x < 417:
        w = rng.choice((15, 17, 20, 23, 28, 31))
        h = rng.randint(32, 45)
        paper, band = rng.choice(tones[:4]), rng.choice(tones[3:])
        d.rectangle((x, bottom - h, x + w - 2, bottom - 6), fill=paper)
        d.rectangle((x, bottom - h + 4, x + w - 2, bottom - h + 13), fill=band)
        d.line((x + 3, bottom - h + 16, x + w - 5, bottom - h + 16), fill="#786f61", width=2)
        d.rectangle((x + 3, bottom - 15, x + w - 5, bottom - 10), fill="#eee7d6")
        x += w
    d.rectangle((0, bottom - 5, 431, bottom + 1), fill="#ad9a79")
    for x in range(16, 415, 57):
        d.rectangle((x, bottom - 4, x + 17, bottom), fill="#f3e7cb")
        d.line((x + 3, bottom - 2, x + 12, bottom - 2), fill="#635953")
put(stock.resize((216, 122), Image.Resampling.LANCZOS), 211, 374)
atlas.save(HERE.parents[1] / "public" / "newsstand.webp", quality=93, method=6)
