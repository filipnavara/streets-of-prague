"""Public IPR/TSK parking strips. Read when changing parking placement or fetching inputs.

    uv run parking_geometry.py [--refresh]

Keep native S-JTSK coordinates: ArcGIS's default outSR=4326 transformation shifts
these strips by about ten metres. Convert locally with the Czech datum transform.
The public layer omits TSK's orientation and validity fields; it describes the
current published geometry, not a historical snapshot of the occupancy month.
"""

import argparse
import json
from pathlib import Path

import requests
from pyproj import Transformer
from pyproj.aoi import AreaOfInterest
from shapely.geometry import Polygon
from shapely.ops import transform, unary_union

URL = "https://gs-pub.praha.eu/arcgis/rest/services/dop/placene_parkovani/MapServer/6/query"
CACHE = Path(__file__).parent / ".cache" / "parking" / "technical-sections.json"


def query(session, **params):
    response = session.get(URL, params={"f": "json", **params}, timeout=120)
    response.raise_for_status()
    data = response.json()
    if "error" in data:
        raise ValueError(f"Parking geometry query failed: {data['error']}")
    return data


def download(refresh=False):
    if CACHE.exists() and not refresh:
        return CACHE
    with requests.Session() as session:
        ids = sorted(query(session, where="1=1", returnIdsOnly="true")["objectIds"])
        if not ids:
            raise ValueError("Public parking geometry returned no object IDs")
        features = []
        # Keep GET URLs short enough for the public service's reverse proxy.
        for start in range(0, len(ids), 100):
            batch = ids[start:start + 100]
            data = query(session, objectIds=",".join(map(str, batch)), outFields="*", outSR=5514)
            got = data.get("features", [])
            if data.get("exceededTransferLimit") or {f["attributes"]["OBJECTID"] for f in got} != set(batch):
                raise ValueError("Public parking geometry returned an incomplete batch")
            features.extend(got)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    pending = CACHE.with_suffix(".part")
    pending.write_text(json.dumps({"source": URL, "crs": "EPSG:5514", "features": features}), encoding="utf-8")
    pending.replace(CACHE)
    print(f"parking geometry: {len(features)} technical sections → {CACHE}")
    return CACHE


def arcgis_polygon(rings):
    # ArcGIS outer rings are clockwise, holes counterclockwise. Handle multipart
    # features without filling their holes or assuming the first ring is the only shell.
    shells, holes = [], []
    for ring in rings:
        p = Polygon(ring)
        (holes if p.exterior.is_ccw else shells).append(p)
    return unary_union(shells).difference(unary_union(holes)).buffer(0)


def sections(to_local, clip, path=CACHE):
    """Tariff code → usable local polygons (an empty list means no paid spaces)."""
    if not path.exists():
        return None  # old/offline builds retain their previous fallback behaviour
    to_wgs = Transformer.from_crs("EPSG:5514", "EPSG:4326", always_xy=True,
                                 area_of_interest=AreaOfInterest(14.2, 49.9, 14.8, 50.2))
    def project(x, y, z=None):
        return to_local.transform(*to_wgs.transform(x, y))
    out = {}
    for f in json.loads(path.read_text(encoding="utf-8"))["features"]:
        p = f["attributes"]
        code = p.get("TARIFTAB")
        if not code:
            continue
        out.setdefault(code, [])
        if str(p.get("TYPZONY")) not in ("1", "2", "3") or float(p.get("PS_ZPS") or 0) <= 0:
            continue
        local = transform(project, arcgis_polygon(f["geometry"]["rings"]))
        if local.intersects(clip):
            out[code].append(local.intersection(clip))
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true")
    download(parser.parse_args().refresh)
