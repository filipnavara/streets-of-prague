"""Anděl and Karlovo náměstí. Face indices refer to IPR's 7-1 and 7-2 sheets."""

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely.geometry import Polygon

if __name__ == "__main__":
    from build import build
    from craft import square_crs

from craft import Atlas, COLORS, finial, rod
from masonry import arch
from materials import SCALE
from statuary import figure

SITES = [
    ("zlaty-andel", "Zlatý Anděl", "7-2", [105785], (-4430, 1330), 0, 194.6),
    ("novy-smichov", "Nový Smíchov", "7-2", [100623, 101344], (-4540, 1500), 0, 194.4),
    (
        "charles-square-center",
        "Charles Square Center",
        "7-2",
        [100599],
        (-3375, 1750),
        0,
        204.3,
    ),
    (
        "novomestska-radnice",
        "Novoměstská radnice",
        "7-1",
        [95752, 96536],
        (-3180, 2080),
        0,
        200.5,
    ),
    ("svaty-ignac", "Kostel svatého Ignáce", "7-2", [101322], (-3180, 1755), 0, 209.2),
]


def textures():
    images = {}
    for key, base in [
        ("sky", (85, 125, 146)),
        ("shop", (56, 76, 80)),
        ("leaded", (64, 72, 75)),
        ("oak", (80, 48, 34)),
    ]:
        for i in range(4):
            im = Image.new("RGB", (72, 128))
            d = ImageDraw.Draw(im)
            for y in range(128):
                light = 14 * math.sin(i * 5 + y / 75) + 18 * (1 - y / 128)
                d.line((0, y, 72, y), tuple(round(c + light) for c in base))
            frame = (164, 170, 161) if key != "oak" else (130, 90, 51)
            d.rectangle((0, 0, 71, 127), outline=frame, width=2)
            if key in ("leaded", "oak"):
                for x in range(12, 72, 12):
                    d.line((x, 0, x, 128), (38, 42, 42))
                for y in range(12, 128, 12):
                    d.line((0, y, 72, y), (38, 42, 42))
                d.rectangle((34, 0, 37, 127), frame)
            d.rectangle((0, 38, 71, 40), frame)
            if key == "shop":
                d.rectangle((0, 95, 71, 98), frame)
                for x in range(6, 70, 18):
                    d.rectangle((x, 18, x + 7, 21), (251, 220, 158))
            images[key + str(i)] = im

    # A continuous gold frit motif across the individual panes on the rounded corner.
    im = Image.new("RGB", (256, 384), (62, 94, 108))
    d = ImageDraw.Draw(im)
    for y in range(384):
        d.line((0, y, 255, y), (55 + y // 12, 88 + y // 10, 106 + y // 12))
    for side in (-1, 1):
        for i in range(14):
            tip = 122 - i * 5
            d.polygon(
                [
                    (128 + side * 9, 133 + i * 5),
                    (128 + side * tip, 18 + 13 * i),
                    (128 + side * (tip - 5), 56 + 13 * i),
                    (128 + side * 14, 182 + i * 5),
                ],
                (209 - i * 3, 172 - i * 3, 105 - i * 2),
            )
    d.ellipse((111, 80, 145, 124), (225, 185, 119))
    d.polygon([(110, 127), (147, 127), (158, 226), (181, 348), (82, 348), (102, 222)], (201, 158, 92))
    for x in range(88, 175, 8):
        d.line((129, 172, x, 343), (156, 116, 69), width=2)
    images["angel"] = im
    rng = np.random.default_rng(23)
    for key, base in [
        ("sedum", (125, 127, 81)),
        ("terracotta", (168, 86, 58)),
        ("blocks", (184, 164, 132)),
        ("standing-seam", (72, 85, 92)),
    ]:
        sample = rng.normal(0, 7, (128, 128, 1))
        if key == "terracotta":
            sample += (12 * np.cos(np.arange(128) * math.pi / 4))[None, :, None]
            sample[::12] -= 29
        elif key == "blocks":
            sample[::16] -= 33
            for y in range(0, 128, 16):
                sample[y : y + 16, (y % 32) :: 32] -= 30
        elif key == "standing-seam":
            sample[:, ::16] -= 28
        images[key] = Image.fromarray(np.uint8(np.clip(sample + base, 0, 255)))
        SCALE[key] = (6, 6) if key == "sedum" else (4, 3.2)

    for name, title in [
        ("golden", "ZLATÝ ANDĚL"),
        ("mall", "NOVÝ SMÍCHOV"),
        ("atrium", "CHARLES SQUARE CENTER"),
    ]:
        im = Image.new("RGB", (448, 54), (45, 70, 78))
        ImageDraw.Draw(im).text(
            (224, 27),
            title,
            anchor="mm",
            fill=(246, 232, 198),
            font=ImageFont.truetype(
                str(Path(__file__).resolve().parents[2] / "trailer/media/DMSans-Medium.ttf"),
                32,
            ),
        )
        images[name] = im
    return Atlas(
        1024,
        images,
        {
            **COLORS,
            "aluminium": (191, 199, 200),
            "frit": (98, 137, 147),
            "bronze": (140, 112, 67),
            "fascia": (54, 74, 81),
            "render": (235, 224, 193),
        },
    )


def ribbon(f, a, b, low, high, key, pitch=1.6):
    if b - a < 0.4 or high - low < 0.5:
        return
    outline = arch((a + b) / 2, low, b - a, high - low, "square")
    cut = Polygon(outline)
    if not f.shape.covers(cut):
        return
    f.cuts.append(cut)
    depth = -0.32 if key == "shop" else -0.13
    f.strip(outline, outline, 0, depth, "fascia")
    count = max(1, round((b - a) / pitch))
    step = (b - a) / count
    for j in range(count):
        x = a + (j + 0.5) * step
        pane = arch(x, low, step, high - low, "square")
        points = f.lift(pane, depth)
        if key == "angel":
            u = 0.5 + (points[:, 0] - points[:, 1] + 26) / 19
            uv = np.column_stack((u, (29 - points[:, 2]) / 24)).clip(0.01, 0.99)
            f.mesh.face(points, "angel", uv)
        else:
            f.mesh.face(points, key + str((j // 3 + int(low)) % 4))
        if j and j % 3 == 0:
            f.relief(
                arch(x - step / 2, low, 0.085, high - low, "square"),
                0.045,
                "aluminium",
                depth,
            )


def storefront(f, index, ident):
    # The two main streets climb past the shops. The survey bases on Resslova
    # are well below the pavement, so the shop thresholds have their own datum.
    a, low, b, _ = f.shape.bounds
    mid, width = (a + b) / 2, b - a
    mall = ident == 100623
    atrium = ident == 100599
    bronze = "aluminium" if atrium or mall else "bronze"
    sign = "atrium" if atrium else "mall" if mall else "golden"
    floor = 2.45 if atrium else 1.5 if mall else max(low + 0.01, 0.06)
    door = b - 10 if atrium else mid
    main = (ident, index) in ((100599, 4), (100623, 116), (105785, 95))
    top = floor + (3.65 if atrium else 3.94)
    count = max(1, round(width / 4.65))

    def panel(x, z, w, h, depth, key):
        f.mesh.face(f.lift(arch(x, z, w, h, "square"), depth), key)

    for i in range(count):
        pitch = width / count
        x = a + (i + 0.5) * pitch
        z = floor
        if atrium and index == 4:
            z += 0.012 * (x - door)
        if atrium and index in (5, 6):
            z -= 0.03 * (x - a) + (0 if index == 5 else 0.6)
        is_door = abs(x - door) < 6.7 if main else (index == 84 and i in (2, 7))
        base = z + 0.04 if is_door else z + 0.29
        w = pitch - 0.24
        cut = arch(x, base, w, top - base, "square")
        if not f.shape.covers(Polygon(cut)):
            continue
        f.cuts.append(Polygon(cut))
        depth = -0.88 if is_door else -0.34
        f.strip(cut, cut, 0, depth, "fascia")
        if is_door:
            # Framed pairs with sidelights, fixed transom and twin pull bars.
            for side in (-1, 1):
                leaf = x + side * 0.59
                panel(leaf, base, 1.18, 2.57, depth, "shop1")
                panel(x + side * (w / 4 + 0.59), base, w / 2 - 1.18, 2.57, depth, "shop2")
                for offset in (0.044, 1.18):
                    f.relief(
                        arch(x + side * offset, base, 0.084, 2.62, "square"), depth + 0.12, bronze, depth
                    )
                f.relief(arch(leaf, base, 0.99, 0.19, "square"), depth + 0.08, "aluminium", depth)
                rod(
                    f.mesh,
                    *f.lift([[x + side * 0.19, base + 0.77], [x + side * 0.19, base + 1.68]], depth + 0.19),
                    0.032,
                    "aluminium",
                )
                for height in (0.86, 1.6):
                    pt = [[x + side * 0.19, base + height]]
                    rod(f.mesh, f.lift(pt, depth)[0], f.lift(pt, depth + 0.19)[0], 0.023, "aluminium")
            panel(x, base + 2.57, w, top - base - 2.57, depth, "shop0")
            f.relief(arch(x, base + 2.55, w, 0.12, "square"), depth + 0.12, bronze, depth)
            f.ledge(x, base - 0.12, w, 0.12, 0.17, "granite")
        else:
            for j in range(3):
                panel(x + (j - 1) * w / 3, base, w / 3, top - base, depth, "shop" + str((i + j) % 4))
            for side in (-1, 1):
                f.relief(arch(x + side * w / 6, base, 0.068, top - base, "square"), -0.13, bronze, depth)
            f.relief(arch(x, top - 0.87, w, 0.1, "square"), -0.13, bronze, depth)
            f.ledge(x, base - 0.3, w, 0.3, 0.11, "granite")
        f.ledge(x - pitch / 2 + 0.11, z, 0.22, top - z, 0.23, bronze)

    f.ledge(mid, top, width, 0.51, 0.25, "fascia")
    if main:
        # Projecting glazed canopy with a deep fascia and tapered stainless stays.
        f.ledge(door, top, 15.8, 0.13, 2.57, "frit")
        f.relief(arch(door, top, 16, 0.91, "square"), 2.66, "fascia", 2.48)
        panel(door, top + 0.06, 10, 0.79, 2.69, sign)
        for dx in (-7.6, -4.6, -1.6, 1.6, 4.6, 7.6):
            p = [[door + dx, top + 0.07]]
            rod(f.mesh, f.lift(p, 0.03)[0], f.lift(p, 2.53)[0], 0.087, bronze)
            rod(f.mesh, f.lift([[door + dx, top + 1.87]], 0.04)[0], f.lift(p, 2.44)[0], 0.036, "aluminium")
            f.relief(arch(door + dx, top - 0.16, 0.16, 0.17, "square"), 2.44, "aluminium", 0)
        for dx in (-7.55, 7.55):
            rod(f.mesh, *f.lift([[door + dx, floor - 0.2], [door + dx, top]], 2.03), 0.14, bronze, 12)
    return top + 0.54


def modern(f, index, ident):
    a, low, b, high = f.shape.bounds
    width, mid = b - a, (a + b) / 2
    andel = ident == 105785
    mall = ident in (100623, 101344)
    # The long dividing walls inside the shopping centre meet below the skylight.
    if (ident, index) in ((100623, 34), (101344, 2)):
        f.finish("fascia")
        return
    curved = andel and 32 <= index <= 42
    material = "bronze" if curved else "frit" if andel else "aluminium"
    if width > 0.7 and high - low > 3:
        start = 5.0
        if (ident, index) in (
            (100599, 4),
            (100599, 5),
            (100599, 6),
            (105785, 95),
            (105785, 84),
            (100623, 116),
        ):
            start = storefront(f, index, ident)
        elif low < 2:
            ribbon(f, a + 0.12, b - 0.12, low + 0.16, min(4.55, high - 0.2), "shop", 1.8)
        step = 5.3 if mall else 3.55 if andel else 3.85
        for z in np.arange(start, high - 0.8, step):
            if z < low:
                continue
            edge = 0.06 if andel else 0.24
            ribbon(
                f,
                a + edge,
                b - edge,
                z,
                min(z + step - (0.26 if andel else 0.84), high - 0.22),
                "angel" if curved else "sky",
                1.45,
            )
            if (
                width > 4
                and z + 0.2 < high
                and f.shape.covers(Polygon(arch(mid, z - 0.1, width - 0.1, 0.18, "square")))
            ):
                f.ledge(mid, z - 0.1, width - 0.1, 0.18, 0.24, material)
    f.finish(material)


def belfry(f, x, width):
    for z, h, depth in [
        (4, 0.45, 0.2),
        (17.9, 0.4, 0.25),
        (29, 0.45, 0.25),
        (41, 0.5, 0.42),
        (44.2, 0.65, 0.65),
    ]:
        f.ledge(x, z, width + 0.25, h, depth, "carving")
    for z in [8, 20.6]:
        f.opening(x, z, 1.65, 3.4, style="pointed", infill="leaded0", depth=0.55, lights=2)
    f.opening(x, 32, 3.35, 6.7, style="round", infill="recess", frame=0.32, depth=0.85)
    for z in np.arange(32.5, 37.2, 0.41):
        f.relief(arch(x, z, 2.6, 0.16, "square"), -0.24, "iron", -0.72)
    for dx in np.linspace(-width / 2, width / 2, 19):
        f.ledge(x + dx, 41.5, 0.14, 1.33, 0.45, "slate")
    f.ledge(x, 42.8, width + 0.3, 0.11, 0.48, "slate")
    f.finish("blocks")


def hall_front(f, x, width):
    # Three Renaissance gables rise in front of the steep continuous tiled roof.
    for i in (-1, 0, 1):
        cx = x + i * width / 3
        half = width / 6
        gable = [
            (cx - half, 18),
            (cx + half, 18),
            (cx + half, 20),
            (cx, 27.1),
            (cx - half, 20),
        ]
        f.relief(gable, 0.22, "render")
        for side in (-1, 1):
            rod(
                f.mesh,
                *f.lift([[cx + side * half, 20], [cx, 27.1]], 0.25),
                0.18,
                "carving",
            )
            f.relief(arch(cx + side * 1.12, 19.8, 0.83, 2.6, "round"), 0.26, "recess", 0.22)
        for z, span in [(18.4, 7.3), (19.1, 7), (22.7, 4.6)]:
            f.ledge(cx, z, span, 0.19, 0.45, "carving")
        f.relief(arch(cx, 23.3, 0.7, 1.5, "round"), 0.26, "recess", 0.22)
        for dx in (-1.6, 1.6):
            f.opening(cx + dx, 10.1, 2.24, 4.1, infill="leaded1", frame=0.22)
            f.ledge(cx + dx, 9.85, 2.56, 0.26, 0.26, "carving")
            if i != -1:
                f.opening(cx + dx, 4.2, 1.65, 2.3, infill="leaded2")
        if i == -1:
            f.opening(
                cx,
                2.25,
                4.25,
                6.4,
                style="pointed",
                infill="oak1",
                depth=0.7,
                frame=0.36,
            )
    f.ledge(x, 9, width, 0.32, 0.25, "carving")
    f.finish("cream")


def church_front(f, x, width):
    for dx in (-7.8, -5.9, 5.9, 7.8):
        f.ledge(x + dx, 0.4, 1.05, 29, 0.38, "render")
        for z in (1, 17.1, 20.1, 27.8):
            f.ledge(x + dx, z, 1.53, 0.78, 0.65, "carving")
    for z, h, depth in [
        (8.8, 0.45, 0.65),
        (18, 0.72, 0.83),
        (19, 0.32, 1),
        (28.8, 0.6, 0.77),
    ]:
        f.ledge(x, z, width + 0.24, h, depth, "cream")
    for dx in (-5, 0, 5):
        f.opening(x + dx, 0.55, 3.6, 6.9, style="round", infill="oak2", depth=0.62, frame=0.34)
    # Freestanding stone porch, with daylight between paired columns.
    for dx in (-7.6, -6.6, -2.6, 2.6, 6.6, 7.6):
        p = f.lift([[x + dx, 0]], 3.38)[0, :2]
        f.mesh.turned(
            p,
            [(0, 0.61), (1.3, 0.61), (1.6, 0.47), (7.2, 0.37), (7.7, 0.64), (8, 0.64)],
            "carving",
            12,
        )
    f.ledge(x, 8, 17.4, 0.86, 4.24, "carving")
    f.ledge(x, 8.82, 17.9, 0.23, 4.5, "cream")
    for i, dx in enumerate((-7, -4.8, -2.6, 0, 2.6, 4.8, 7)):
        figure(f.mesh, f.lift([[x + dx, 9.05]], 3.5)[0], 1.05, i, "statue")
    f.opening(x, 10.5, 5.6, 6.9, style="round", infill="leaded2", frame=0.43)
    angles = np.arange(32) * math.tau / 32
    circle = np.stack((np.cos(angles), np.sin(angles)), axis=1)
    outer = circle * 2.48 + [x, 24]
    inner = circle * 2 + [x, 24]
    f.cuts.append(Polygon(outer))
    f.strip(outer, inner, 0, 0.31, "carving")
    f.strip(inner, inner, 0.31, -0.38, "sandstone")
    f.fill(Polygon(inner), "leaded1", -0.38, (x - 2, 22, 4, 4))
    for side in (-1, 1):
        rod(
            f.mesh,
            *f.lift([[x + side * width / 2, 29.5], [x, 36.7]], 0.28),
            0.36,
            "cream",
            8,
        )
    f.ledge(x, 36.3, 2, 0.8, 0.75, "carving")
    figure(f.mesh, f.lift([[x, 37.1]], 0.4)[0], 1.88, 1, "gold")
    for i, direction in enumerate(circle):
        rod(
            f.mesh,
            *f.lift(
                [
                    [x, 38.8] + direction * 1.35,
                    [x, 38.8] + direction * (2.6 + i % 2 * 0.54),
                ],
                -0.1,
            ),
            0.07,
            "gold",
        )
    f.finish("plaster")


def roof_details(f, index, ident):
    m = f.mesh
    if (ident, index) == (100623, 15):
        # The glazed spine links the Plzeňská entrance to the north end.
        for j in range(64):
            a = np.array([32.2, -107.2, 20.55]) + np.array([-0.36, 3.11, 0]) * j
            b = a + [-0.36, 3.11, 0]
            ridge = np.array([4.75, 0.55, 1.55])
            edge = np.array([9.5, 1.1, 0])
            m.face([a, a + ridge, b + ridge, b], "sky0")
            m.face([a + ridge, a + edge, b + edge, b + ridge], "sky1")
            for start, end in [(a, a + ridge), (a + ridge, a + edge)]:
                rod(m, start, end, 0.085, "aluminium", 5)
    elif (ident, index) == (96536, 14):
        for dx in (-4.65, 4.65):
            for dy in (-4.45, 4.45):
                x, y = 9.5 + dx, -20.7 + dy
                m.turned((x, y), [(44, 0.83), (46, 0.83), (46.4, 1), (51, 0.06)], "slate", 8)
                finial(m, x, y, 51, 1.6)
        for x in (7.4, 11.8):
            finial(m, x, -20.8, 56.5, 2.4)
    elif (ident, index) == (101322, 75):
        finial(m, 23.4, 9.5, 46.1, 2.8, True)


def decorate(f, index, kind, ring, ident):
    church = ident == 101322
    historic = church or ident in (95752, 96536)
    if kind == 1 or abs(f.normal[2]) > 0.05:
        roof_details(f, index, ident)
        material = "lead"
        if historic:
            material = "standing-seam" if ident == 96536 or (church and index >= 60) else "terracotta"
        elif (ident, index) in ((101344, 0), (101344, 10), (100599, 0), (100599, 32)):
            material = "sedum"
        elif (ident, index) in ((100599, 29), (105785, 87), (105785, 88)):
            SCALE["sky0"] = (2.1, 3)
            material = "sky0"
        f.finish(material)
        return
    if not historic:
        modern(f, index, ident)
        return
    a, low, b, high = f.shape.bounds
    x, width = (a + b) / 2, b - a
    if ident == 96536:
        belfry(f, x, width)
    elif church and index == 16:
        church_front(f, x, width)
    elif ident == 95752 and index == 71:
        hall_front(f, x, width)
    else:
        count = max(1, round(width / (7.6 if church else 3.65)))
        pitch = width / count
        if width > 2.3:
            for i in range(count):
                cx = a + (i + 0.5) * pitch
                for z in [5, 21] if church else [3.8, 9.2, 14.5]:
                    w, h = (min(3.4, pitch * 0.54), 6.5) if church else (1.64, 2.9)
                    if f.opening(
                        cx,
                        z,
                        w,
                        h,
                        style="round" if church else "square",
                        infill="leaded" + str(i % 4),
                    ):
                        f.ledge(cx, z - 0.16, w + 0.26, 0.16, 0.26, "carving")
                if church and pitch > 5 and high - low > 12:
                    f.ledge(cx - pitch / 2 + 0.5, low, 0.86, high - low - 0.5, 0.28, "cream")
            # Stop the cornice below the lower eave on gables and sloping aisles.
            eave = min(z for _, z in f.flat(ring) if z > low + 7) if high - low > 7 else low
            if eave > low and f.shape.covers(Polygon(arch(x, eave - 0.7, width - 0.04, 0.42, "square"))):
                f.ledge(x, eave - 0.7, width, 0.42, 0.4, "carving")
        f.bands.append((low, low + 1.6, "sandstone"))
        f.finish("plaster" if church else "cream")


def finish(mesh):
    return None


if __name__ == "__main__":
    path = Path(__file__).with_name("placement.json")
    sites = {s["name"]: s for s in json.loads(path.read_text())}
    for site in SITES:
        sites[site[0]] = build(site, textures(), square_crs())
    path.write_text(json.dumps(list(sites.values()), separators=(",", ":")) + "\n")
