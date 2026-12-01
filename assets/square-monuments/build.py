"""Rebuild both app-bundled monuments with the pipeline Python, without survey caches."""

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from pyproj import Geod

import charles
import wenceslas
from craft import Atlas, Building, rect

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "public/square-monuments"


def inscription(size, lines, background, letters, pts):
    image = Image.new("RGB", size, background)
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=pts)
    for i, line in enumerate(lines):
        draw.text(
            (size[0] / 2, size[1] * (i + 0.5) / len(lines)), line, font=font, fill=letters, anchor="mm"
        )
    return image


def build():
    OUT.mkdir(exist_ok=True)
    sites = []
    for name, title, model, origin, bearing, elevation, outline in [
        (
            "st-wenceslas",
            "Pomník svatého Václava",
            wenceslas,
            (14.42972775, 50.0797774),
            318.0,
            209.17,
            rect(0, 0, 6.82, 11.10),
        ),
        (
            "charles-iv",
            "Pomník Karla IV.",
            charles,
            (14.4139028, 50.0863032),
            193.0,
            193.40,
            charles.octagon(3.21),
        ),
    ]:
        palette = {
            "granite": (102, 90, 84),
            "rim": (123, 111, 101),
            "step": (130, 123, 115),
            "stone": (156, 146, 128),
            "iron": (62, 64, 61),
        }
        if model is charles:
            palette.update(
                bronze=(82, 111, 99), edge=(103, 132, 118), cloth=(78, 105, 95), hair=(62, 79, 71)
            )
            images = {
                "dedication": inscription(
                    (183, 76),
                    ["KAROLO QUARTO", "AUCTORI SUO", "LITERARUM UNIVERSITAS"],
                    palette["bronze"],
                    (176, 149, 92),
                    14,
                )
            }
        else:
            palette.update(bronze=(91, 91, 94), edge=(112, 111, 109), cloth=(78, 82, 86), hair=(66, 69, 72))
            images = {
                "inscription": inscription((242, 35), ["SVATÝ VÁCLAVE"], palette["rim"], (58, 51, 48), 23)
            }
        mesh = Building(Atlas(512, images, palette))
        model.build(mesh)
        mesh.save(OUT / f"{name}.glb", title, "Original model by Streets of Prague.", extent=12)
        # Local +Y is the figure's forward direction. The loader expects +X.
        lon, lat, _ = Geod(ellps="WGS84").fwd(*origin, bearing + 90, 100)
        sites.append(
            dict(
                name=name,
                origin=origin,
                axis=[round(lon, 9), round(lat, 9)],
                elevation=elevation,
                polygons=[[np.round(outline, 3).tolist()]],
                solid=True,
            )
        )
    placement = HERE / "placement.json"
    data = json.dumps(sites, ensure_ascii=False, indent=2) + "\n"
    if not placement.exists() or placement.read_text() != data:
        placement.write_text(data)


if __name__ == "__main__":
    build()
