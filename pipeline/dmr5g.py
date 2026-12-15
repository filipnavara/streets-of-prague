"""ČÚZK's DMR 5G: bare-earth heights from airborne laser scanning, as a 2 m raster.

IPR's terrain model (ipr_terrain.py) has a point about every 10 m; DMR 5G's irregular
points are a metre or two apart, with buildings and trees taken out, so slopes, banks
and cuttings keep their shape. ČÚZK serves it resampled through an ArcGIS image service
(heights in Bpv, like IPR's). The terrain build fills unmeasured ground
from this model, in cached blocks. --dmr5g also replaces measured ground in BOXES.

Source: DMR 5G © ČÚZK (CC BY 4.0).
"""

import io
import os
import tempfile
from pathlib import Path

import numpy as np
import requests
from PIL import Image
from pyproj import Transformer
from pyproj.aoi import AreaOfInterest

URL = "https://ags.cuzk.gov.cz/arcgis2/rest/services/dmr5g/ImageServer/exportImage"
CACHE = Path(__file__).parent / ".cache" / "dmr5g"
RES = 2.0  # m
# Where it's tried, as (west, south, east, north) in degrees.
BOXES = {"letna": (14.4080, 50.0915, 14.4340, 50.1005)}


def raster_path(name):
    return CACHE / f"{name}.npz"


def raster(name, bounds=None):
    """(heights with rows from the north, x0, y1) in S-JTSK for a box of BOXES: the
    raster's west and north edges; a cell is RES metres."""
    path = raster_path(name)
    if path.exists():
        with np.load(path) as got:
            return got["h"], float(got["x0"]), float(got["y1"])
    if bounds is not None:
        x0, y0, x1, y1 = bounds
    else:
        w, s, e, n = BOXES[name]
        xs, ys = Transformer.from_crs("EPSG:4326", "EPSG:5514", always_xy=True, area_of_interest=AreaOfInterest(14.2, 49.9, 14.8, 50.2)).transform([w, w, e, e], [s, n, s, n])
        x0, y0 = np.floor(min(xs) / RES) * RES - 20, np.floor(min(ys) / RES) * RES - 20
        x1, y1 = np.ceil(max(xs) / RES) * RES + 20, np.ceil(max(ys) / RES) * RES + 20
    cols, rows = int((x1 - x0) / RES), int((y1 - y0) / RES)
    parts = []
    for r0 in range(0, rows, 2000):  # (the service gives 4100 rows at most)
        r1 = min(rows, r0 + 2000)
        params = {"bbox": f"{x0},{y1 - r1 * RES},{x1},{y1 - r0 * RES}", "bboxSR": 5514, "imageSR": 5514, "size": f"{cols},{r1 - r0}",
                  "format": "tiff", "pixelType": "F32", "interpolation": "RSP_BilinearInterpolation", "f": "image"}
        res = requests.get(URL, params=params, timeout=180)
        res.raise_for_status()
        with Image.open(io.BytesIO(res.content)) as img:
            if img.mode != "F" or img.size != (cols, r1 - r0):
                raise ValueError(f"Unexpected DMR tile {name}: {img.mode} {img.size}")
            parts.append(np.array(img, dtype=np.float32))
    h = np.concatenate(parts)
    h[(h < 100) | (h > 700)] = np.nan
    CACHE.mkdir(parents=True, exist_ok=True)
    if not np.isfinite(h).any():
        raise ValueError(f"No ground elevations in {name}")
    with tempfile.NamedTemporaryFile(dir=CACHE, delete=False) as tmp:
        np.savez_compressed(tmp, h=h, x0=x0, y1=y1)
    os.replace(tmp.name, path)
    return h, x0, y1


def sampler(name, local):
    """Heights at points in the game's local metres (bilinear; NaN outside the box).
    Through WGS84 with the Czech datum shift: straight from the local projection, which
    has no datum, pyproj skips the shift and everything lands ~25 m off (as in
    ipr_buildings.krovak_to_local)."""
    h, x0, y1 = raster(name)
    project = _projection(local)
    return lambda x, y: _sample(h, x0, y1, *project(x, y))


def _projection(local):
    to_wgs = Transformer.from_crs(local, "EPSG:4326", always_xy=True)
    to_krovak = Transformer.from_crs("EPSG:4326", "EPSG:5514", always_xy=True, area_of_interest=AreaOfInterest(14.2, 49.9, 14.8, 50.2))

    return lambda x, y: to_krovak.transform(*to_wgs.transform(np.asarray(x, float), np.asarray(y, float)))


def _sample(h, x0, y1, kx, ky):
    u, v = (kx - x0) / RES - 0.5, (y1 - ky) / RES - 0.5  # (cell centres)
    ok = (u >= 0) & (v >= 0) & (u < h.shape[1] - 1) & (v < h.shape[0] - 1)
    i, j = np.clip(u.astype(int), 0, h.shape[1] - 2), np.clip(v.astype(int), 0, h.shape[0] - 2)
    fu, fv = u - i, v - j
    out = (h[j, i] * (1 - fu) + h[j, i + 1] * fu) * (1 - fv) + (h[j + 1, i] * (1 - fu) + h[j + 1, i + 1] * fu) * fv
    return np.where(ok, out, np.nan)


# Fixed S-JTSK blocks with one extra pixel on each side for interpolation.
# A common grid makes shared samples identical even in a one-tile rebuild.
BLOCK = 4000


def fill_missing(tiles, local, gx0, gy0, step):
    project = _projection(local)
    groups = {}
    for (i, j), arr in tiles.items():
        rows, cols = np.where(np.isnan(arr))
        if not len(rows):
            continue
        n = len(arr) - 1
        x, y = project(gx0 + (i * n + cols) * step, gy0 + (j * n + rows) * step)
        a, b = np.floor(x / BLOCK).astype(int), np.floor(y / BLOCK).astype(int)
        for u in np.unique(a):
            for v in np.unique(b[a == u]):
                use = (a == u) & (b == v)
                groups.setdefault((u, v), []).append((arr, rows[use], cols[use], x[use], y[use]))
    count = 0
    paths = []
    for (u, v), samples in sorted(groups.items()):
        name = f"ground-{BLOCK}-{RES:g}-{u}-{v}"
        bounds = (u * BLOCK - RES, v * BLOCK - RES, (u + 1) * BLOCK + RES, (v + 1) * BLOCK + RES)
        h, x0, y1 = raster(name, bounds)
        paths.append(raster_path(name))
        for arr, rows, cols, x, y in samples:
            z = _sample(h, x0, y1, x, y)
            ok = np.isfinite(z)
            arr[rows[ok], cols[ok]] = z[ok]
            count += int(ok.sum())
    return count, paths


if __name__ == "__main__":
    for name in BOXES:
        h, x0, y1 = raster(name)
        print(name, h.shape, f"{np.nanmin(h):.1f}–{np.nanmax(h):.1f} m, {np.isnan(h).mean():.1%} missing")
