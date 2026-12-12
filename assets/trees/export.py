"""Export the two street broadleaf meshes and the conifer for other engines.
uv run --project pipeline python assets/trees/export.py /tmp/prague-trees
"""

import io
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline"))
from landmark_colours import pack_glb

# Read the exact shared game geometry; position and branchAnchor are interleaved.
SOURCE = """
import {streetTreeGeometry, coniferGeometry} from './src/map/streetTree.ts';
const [seed, boughs, detail] = process.argv.slice(1).map(Number);
const g=boughs ? streetTreeGeometry(seed,boughs,3,detail) : coniferGeometry(seed);
const data={index:Array.from(g.index.array)};
for(const [name,a] of Object.entries(g.attributes))
  data[name]=Array.from({length:a.count},(_,i)=>Array.from({length:a.itemSize},(_,j)=>a.getComponent(i,j)));
console.log(JSON.stringify(data));
"""


def tree(seed, boughs, detail, radius, stem):
    result = subprocess.check_output(
        ["node", "--input-type=module", "-e", SOURCE, str(seed), str(boughs), str(detail)], cwd=ROOT
    )
    data = json.loads(result)
    part = np.asarray(data["part"])
    p = np.asarray(data["position"])
    anchor = np.asarray(data["branchAnchor"])
    wood = part[:, 0] == 1
    # Example ground-standing tree in metres, with its normalised input in
    # _CROWN for ports fitting their own surveyed height, radius and crown base.
    root = np.where(wood, p[:, 1], anchor[:, 1])
    foot = max(2.2, (stem + radius * 0.52) * 0.17)
    slope = (0.2 + (stem - foot) / radius) / 1.5
    y = stem + radius * (0.2 + (p[:, 1] - 0.2) * np.where(root < 0.2, slope, 1.0))
    y = np.where(part[:, 1] >= 0, foot * part[:, 1], y)
    conifer = not boughs
    if conifer:
        y = stem + p[:, 1] * radius
    xyz = p * radius
    xyz[:, 1] = y
    uv = np.asarray(data["uv"])
    column = 2 if conifer else 0
    uv[:, 0] = np.where(wood, uv[:, 0], (column + 0.02 + 0.96 * uv[:, 0]) / 3)
    uv[:, 1] = 1 - np.where(wood & (uv[:, 1] < 0), y * 1.1, uv[:, 1])
    raw = bytearray()
    views = []
    access = []

    def view(payload):
        raw.extend(bytes(-len(raw) % 4))
        views.append(dict(buffer=0, byteOffset=len(raw), byteLength=len(payload)))
        raw.extend(payload)
        return len(views) - 1

    def stream(arr, kind):
        values = np.asarray(arr, dtype="<u2" if kind == "SCALAR" else "<f4")
        assert np.isfinite(values).all()
        access.append(
            dict(
                bufferView=view(values.tobytes()),
                componentType=5123 if kind == "SCALAR" else 5126,
                count=len(values),
                type=kind,
            )
        )
        return len(access) - 1

    fields = {
        "POSITION": stream(xyz, "VEC3"),
        "NORMAL": stream(data["normal"], "VEC3"),
        "TEXCOORD_0": stream(uv, "VEC2"),
        "_CROWN": stream(p, "VEC3"),
        "_ANCHOR": stream(anchor, "VEC3"),
        "_PART": stream(part, "VEC4"),
    }
    access[0].update(min=xyz.min(0).tolist(), max=xyz.max(0).tolist())
    tri = np.asarray(data["index"]).reshape(-1, 3)
    assert tri.max() < 65535 and tri.max() < len(p) and (wood[tri] == wood[tri[:, 0], None]).all()
    groups = [
        dict(attributes=fields, indices=stream(tri[wood[tri[:, 0]] == flag].ravel(), "SCALAR"), material=i)
        for i, flag in enumerate([True, False])
    ]
    images = []
    for file in ("bark.webp", "street-trees.webp"):
        png = io.BytesIO()
        Image.open(ROOT / "public" / file).save(png, format="PNG")
        images.append(dict(bufferView=view(png.getvalue()), mimeType="image/png"))
    mats = []
    foliage = [0.086, 0.213, 0.104, 1] if conifer else [0.21, 0.416, 0.085, 1]
    for i, (name, coat) in enumerate([("Bark", [1, 1, 1, 1]), ("Leaves", foliage)]):
        mats.append(
            dict(
                name=name,
                doubleSided=True,
                pbrMetallicRoughness=dict(
                    baseColorTexture=dict(index=i), baseColorFactor=coat, metallicFactor=0, roughnessFactor=0.9
                ),
            )
        )
    mats[1].update(alphaMode="MASK", alphaCutoff=0.35)
    doc = dict(
        asset=dict(version="2.0", generator="Streets of Prague"),
        scene=0,
        scenes=[dict(nodes=[0])],
        nodes=[
            dict(
                name="Spruce" if conifer else f"Broadleaf_{boughs}",
                mesh=0,
                extras=dict(radius=radius, stem=stem),
            )
        ],
        meshes=[dict(primitives=groups)],
        materials=mats,
        images=images,
        samplers=[dict(wrapS=33648, wrapT=33648), dict(wrapS=33071, wrapT=33071)],
        textures=[dict(source=i, sampler=i) for i in range(2)],
        accessors=access,
        bufferViews=views,
        buffers=[dict(byteLength=len(raw))],
    )
    return pack_glb(doc, bytes(raw))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Pass an output directory")
    folder = Path(sys.argv[1])
    folder.mkdir(exist_ok=True, parents=True)
    for name, args in [
        ("broadleaf", (5, 9, 1, 3.8, 7.2)),
        ("broadleaf-large", (9, 13, 1, 6.1, 9.3)),
        ("spruce", (31, 0, 1, 2.6, 7.02)),
    ]:
        blob = tree(*args)
        (folder / f"{name}.glb").write_bytes(blob)
        print(name, len(blob), "bytes")
