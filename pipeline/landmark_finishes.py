"""One packed byte per vertex: surface family and short-range ambient occlusion."""

import re

import numpy as np
from scipy.spatial import cKDTree

# The material name denotes the substance, never infer it from colour. Keep
# photos, signs, figures, windows and hand-painted masonry on their own atlas.
PLASTER, STONE, BRICK, WOOD, METAL, CUT_STONE, CLAY = range(1, 8)
FAMILIES = [
    (WOOD, r"oak|oak-frame|timber|wood|boards|shutter|batten|door|door-frame|woodwork"),
    (
        METAL,
        r"metal|steel|iron|bronze|brass|copper|lead|zinc|aluminium|alloy|tin|gold|gilt|gilding|patina|verdigris|mullion|flashing|rail|fascia|entry-metal",
    ),
    (BRICK, r"brick|clinker"),
    (STONE, r"sandstone|granite|stone|ashlar|plinth|block|travertine|darkstone|redstone|paving"),
    (
        CUT_STONE,
        r"carving|carved|coping|sill|jamb|trim|moulding|cornice|column|step|tread|pier|concrete|threshold|baluster|capital|shaft",
    ),
    (
        PLASTER,
        r"plaster|render|roughcast|lime|limewash|stucco|ochre|cream|salmon|ivory|buff|saffron|pale|yellow|rose|white",
    ),
    (CLAY, r"clay|tile|slate|terracotta"),
]


def family(name, width):
    if name in {"oak", "entry-metal", "oak-frame", "steel_dark"}:
        return METAL if name in {"steel_dark", "entry-metal"} else WOOD
    if name == "steel" and width == 127:
        return METAL
    if width > 50:
        return 0
    return next(
        (kind for kind, pattern in FAMILIES if re.fullmatch(r"(?:.*-)?(?:" + pattern + r")", name)), 0
    )


def surfaces(atlas, uv):
    tags = np.zeros(len(uv), np.uint8)
    for name in atlas.tiles:
        kind = family(name, atlas.tiles[name][2])
        if not kind:
            continue
        lo = np.array(atlas.uv(name, (0, 0))) - 0.00002
        hi = np.array(atlas.uv(name, (1, 1))) + 0.00002
        x, y = uv.T
        tags[(x >= lo[0]) & (x <= hi[0]) & (y >= lo[1]) & (y <= hi[1])] = kind
    return tags


def ambient(points, normals, faces):
    # Sample the actual triangles, including the interiors of broad walls. Split
    # only the longest side, so thin rails need few samples. For each vertex
    # test two spheres tangent to its face. A nearby return, sill or overhang
    # shortens the free distance on the outward side of the surface.
    tri = points[faces]
    samples = [points]
    while len(tri):
        edges = tri - np.roll(tri, -1, axis=1)
        lengths = np.einsum("ijk,ijk->ij", edges, edges)
        split = lengths.max(axis=1) > 0.29**2
        if not split.any():
            break
        i = lengths[split].argmax(axis=1)
        a, b, c = tri[split][np.arange(len(i)), (i[:, None] + np.arange(3)).T % 3]
        mid = (a + b) * 0.5
        samples.append(mid)
        tri = np.concatenate((np.stack((a, mid, c), 1), np.stack((mid, b, c), 1)))
    tree = cKDTree(np.concatenate(samples))
    occlusion = np.zeros(len(points))
    for radius, weight in [(0.15, 0.55), (0.56, 0.45)]:
        dist = tree.query(points + radius * normals, distance_upper_bound=radius)[0]
        occlusion += weight * np.clip(1 - dist / radius, 0, 1)
    return np.rint(occlusion * 31).astype(np.uint8)


def bake(doc, raw, atlas):
    """Append a buffer view without changing indices, clock offsets or the JPEG."""
    prim = doc["meshes"][0]["primitives"][0]

    def read(index, dtype):
        acc = doc["accessors"][index]
        view = doc["bufferViews"][acc["bufferView"]]
        n = {"SCALAR": 1, "VEC3": 3, "VEC2": 2}[acc["type"]]
        step = np.dtype(dtype).itemsize
        return np.ndarray(
            (acc["count"], n),
            dtype,
            raw,
            view.get("byteOffset", 0) + acc.get("byteOffset", 0),
            strides=(view.get("byteStride", n * step), step),
        )

    attr = prim["attributes"]

    def values(key, dtype, scale):
        idx = attr[key]
        if doc["accessors"][idx]["componentType"] == 5126:
            return read(idx, "<f4")
        return read(idx, dtype).astype(np.float32) / scale

    pos = values("POSITION", "<i2", 32767) * doc["nodes"][0].get("scale", [1])[0]
    normal = values("NORMAL", "i1", 127)
    uv = values("TEXCOORD_0", "<u2", 65535)
    faces = read(
        prim["indices"], "<u2" if doc["accessors"][prim["indices"]]["componentType"] == 5123 else "<u4"
    ).reshape(-1, 3)
    tags = surfaces(atlas, uv) if atlas is not None else np.zeros(len(pos), np.uint8)
    if np.any(np.ptp(tags[faces], axis=1)):
        raise ValueError("Material seam crosses a landmark triangle")
    data = (tags << 5) | ambient(pos, normal, faces)
    raw.extend(b"\0" * (-len(raw) % 4))
    views = doc["bufferViews"]
    doc["meshes"][0].setdefault("extras", {})["finishView"] = len(views)
    views.append({"buffer": 0, "byteOffset": len(raw), "byteLength": len(data)})
    raw.extend(data.tobytes())
    doc["buffers"][0]["byteLength"] = len(raw)
