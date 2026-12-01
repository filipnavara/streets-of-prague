"""Typeset the Prague street campaigns and bake their daylight and illuminated faces.

Run using the pipeline Python environment. The original bake uses the macOS
supplemental fonts. Set PRINT_FONT_DIR to a directory with the same four TTFs on
another machine. Only the two output WebPs are used by the game.
"""

import math
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
src = Image.open(HERE / "poster-art.webp").convert("RGB")
assets = HERE.parents[1] / "public"
atlas = Image.new("RGB", (1024, 1024), "#fdfcf9")
emit = Image.new("RGB", atlas.size, "black")
fonts = Path(os.environ.get("PRINT_FONT_DIR", "/System/Library/Fonts/Supplemental"))
narrow = "Arial Narrow Bold.ttf"
serif = "Georgia.ttf"
bold = "Arial Bold.ttf"
ital = "Georgia Italic.ttf"
# Portrait and landscape are composed separately so both have a legible headline.
campaigns = [
    (
        "Kino za tmy",
        "FILMOVÝ KLUB",
        "ŽIŽKOV   /   OD 20 H",
        "#191a1a",
        "#fff2ce",
        serif,
    ),
    (
        "Jazz u řeky",
        "HUDBA NAŽIVO",
        "KARLÍN   /   PÁTEK 19.30",
        "#092e80",
        "#ffcab0",
        bold,
    ),
    (
        "Trhy na náplavce",
        "FARMÁŘSKÉ TRHY",
        "RAŠÍNOVO NÁBŘEŽÍ   /   SOBOTA",
        "#eee4b7",
        "#25492b",
        serif,
    ),
    (
        "Ještě teplé",
        "PEKÁRNA ZA ROHEM",
        "OTEVŘENO OD ŠESTI",
        "#bc2b15",
        "#fff2c8",
        ital,
    ),
    (
        "České sklo",
        "VÝSTAVA DESIGNU",
        "HOLEŠOVICE   /   VSTUP VOLNÝ",
        "#c4e7e2",
        "#103d61",
        serif,
    ),
    (
        "Město na kolejích",
        "GRAFICKÉ LISTY",
        "PRAHA V LINORYTU",
        "#efbd4d",
        "#173c60",
        narrow,
    ),
]


def font(name, size):
    return ImageFont.truetype(str(fonts / name), size)


def label(draw, xy, string, name, size, ink, maxw):
    while size > 6 and draw.textlength(string, font=font(name, size)) > maxw:
        size -= 1
    draw.text(xy, string, font=font(name, size), fill=ink, anchor="lt")


def put(tile, x, y, glows=False):
    # Repeat edge texels into a gutter for filtered and mipmapped sampling.
    for target in [atlas, emit] if glows else [atlas]:
        w, h = tile.size
        target.paste(tile.resize((w + 4, h + 4)), (x - 2, y - 2))
        target.paste(tile, (x, y))


for i, (title, kicker, info, bg, ink, face) in enumerate(campaigns):
    x = (i % 3) * src.width // 3
    y = (i // 3) * src.height // 2
    art = src.crop((x + 2, y + 2, x + src.width // 3 - 2, y + src.height // 2 - 2))
    # Compose at 2x for antialiased type when baked down.
    p = Image.new("RGB", (320, 480), bg)
    d = ImageDraw.Draw(p)
    headline_first = i in (1, 3, 5)
    iy = 150 if headline_first else 0
    p.paste(ImageOps.fit(art, (320, 322)), (0, iy))
    yy = 0 if headline_first else 322
    label(d, (15, yy + 13), kicker, narrow, 17, ink, 290)
    label(d, (13, yy + 40), title, face, 52, ink, 294)
    d.line((15, yy + 110, 305, yy + 110), fill=ink, width=2)
    label(d, (15, yy + 123), info, narrow, 16, ink, 290)
    put(p.resize((160, 240), Image.Resampling.LANCZOS), 4 + 168 * i, 4, True)
    b = Image.new("RGB", (860, 402), bg)
    d = ImageDraw.Draw(b)
    flip = i in (1, 4)
    ix = 0 if flip else 458
    tx = 423 if flip else 23
    b.paste(ImageOps.fit(art, (402, 402)), (ix, 0))
    label(d, (tx, 32), kicker, narrow, 25, ink, 411)
    words = [
        ["Kino", "za tmy"],
        ["Jazz", "u řeky"],
        ["Trhy na", "náplavce"],
        ["Ještě", "teplé"],
        ["České", "sklo"],
        ["Město", "na kolejích"],
    ][i]
    for j, v in enumerate(words):
        label(d, (tx, 89 + j * 99), v, face, 104, ink, 410)
    d.line((tx, 328, tx + 402, 328), fill=ink, width=2)
    label(d, (tx, 347), info, narrow, 23, ink, 405)
    board = b.resize((430, 201), Image.Resampling.LANCZOS)
    left, top = 4 + 440 * (i % 2), 256 + 211 * (i // 2)
    put(board, left, top)
    # Pool of warm light from each short arm above the frame; no scene light is needed.
    pool = board.copy()
    px = pool.load()
    for yy in range(201):
        v = yy / 200
        for xx in range(430):
            u = xx / 429
            lamps = sum(
                math.exp(-(((u - light_x) / (0.13 + 0.17 * v)) ** 2))
                for light_x in (0.24, 0.76)
            )
            k = min(1, (0.25 + 0.70 * lamps) * (0.98 - 0.45 * v))
            px[xx, yy] = tuple(
                round(chan * k * tone)
                for chan, tone in zip(px[xx, yy], (1, 0.97, 0.90))
            )
    emit.paste(pool, (left, top))
# Enamel masthead for the book exchange; municipal dispenser with a walking-dog pictogram.
d = ImageDraw.Draw(atlas)
d.rectangle((4, 910, 323, 967), fill="#244981")
label(d, (16, 919), "KNIHOBUDKA", bold, 41, "#f4f1d8", 295)
d.rectangle((345, 905, 493, 1009), fill="#305d47")
d.polygon(
    [
        (360, 949),
        (369, 951),
        (382, 942),
        (402, 944),
        (412, 934),
        (417, 917),
        (422, 927),
        (432, 929),
        (435, 936),
        (424, 940),
        (420, 953),
        (414, 960),
        (415, 974),
        (409, 974),
        (405, 958),
        (389, 956),
        (385, 963),
        (378, 974),
        (372, 974),
        (379, 957),
        (370, 957),
    ],
    fill="#fff5cf",
)
label(d, (355, 982), "SÁČKY PRO PSY", narrow, 17, "#fff5cf", 130)
# Narrow cloth and paper book spines with a title, rules and a publisher's device.
for i, (bg, fg, title) in enumerate(
    [
        ("#7b3731", "#dcc396", "Povídky"),
        ("#cdab6b", "#473c32", "Praha"),
        ("#485763", "#daceab", "Básně"),
        ("#e1d6b7", "#8d4737", "Eseje"),
        ("#557263", "#dcc19c", "Cesty"),
        ("#b46542", "#ffdfab", "Příběhy"),
        ("#77576a", "#ebe0c1", "Výbor"),
    ]
):
    xx = 520 + 24 * i
    yy = 910
    strip = Image.new("RGB", (90, 18), bg)
    sd = ImageDraw.Draw(strip)
    label(sd, (11, 4), title, serif, 11, fg, 65)
    sd.line((4, 2, 4, 16), fill=fg)
    sd.rectangle((79, 7, 83, 11), outline=fg)
    put(strip.transpose(Image.Transpose.ROTATE_270), xx, yy)
# Glass on the underside of the floodlamp housings.
ImageDraw.Draw(atlas).rectangle((894, 838, 906, 850), fill="#e3dcbd")
ImageDraw.Draw(emit).rectangle((894, 838, 906, 850), fill="#fff5ce")
atlas.save(assets / "street-prints.webp", quality=92, method=6)
emit.save(assets / "street-print-light.webp", quality=78, method=6)
