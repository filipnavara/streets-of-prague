"""Final carriageway fit across tile seams on an assembled mesh map.

Run after the last assembly and before the independent release checks.
The first pass measures the raw map and proposes profiles. The second
measures their effects on every road, including streets with no proposal.
"""
import argparse
import json
import math
from pathlib import Path
import subprocess
import tempfile

from layers import OUT, dumps, write

CHECK = Path(__file__).resolve().parents[1] / "scripts/check-road-flatness.mjs"


def screen(index, proposals, before, after):
    """Keep connected tiles together: a segment touching a seam belongs to both."""
    if not (before["built"] == after["built"] == index["built"]):
        raise ValueError("the map changed during the road fit")
    streets = {r["id"]: r for r in before["rows"]}
    if streets.keys() != {r["id"] for r in after["rows"]}:
        raise ValueError("road samples differ between passes")
    west, south, east, north = index["bbox_wgs84"]
    lat0, lon0 = (south+north)/2, (west+east)/2
    ox, oy = index["origin"]
    size = index["tile"]
    skip = set()
    # Use the checker's metre projection. Reject new banks, twists or
    # humps even on roads where the city's historical baseline was worse.
    limits = dict(lean=14, twist=11.5, wave2=.29, wave5=.55, wave12=1.4,
                  bump=.4, crown=.8, step=.5)
    for row in after["rows"]:
        old = streets[row["id"]]
        for kind, floor in limits.items():
            if abs(row[kind]) <= max(floor, abs(old[kind])):
                continue
            lat, lon = map(float, row[kind+"At"])
            x = (lon-lon0)*(111412.84*math.cos(math.radians(lat))-93.5*math.cos(math.radians(3*lat)))
            y = (lat-lat0)*(111132.92-559.82*math.cos(math.radians(2*lat0)))
            skip.add(f"{math.floor((x+ox)/size)}_{math.floor((y+oy)/size)}")
    owners = {}
    for key, parts in proposals.items():
        for part in parts:
            owners.setdefault(tuple(part), set()).add(key)
    stack = list(skip)
    while stack:
        for part in proposals.get(stack.pop(), []):
            for other in owners[tuple(part)] - skip:
                skip.add(other)
                stack.append(other)
    return {k: v for k, v in proposals.items() if k not in skip}


def apply_profiles(folder, index, profiles):
    if json.loads((folder/"index.json").read_text(encoding="utf-8"))["built"] != index["built"]:
        raise ValueError("map changed before writing profiles")
    count = 0
    for i, j, *_ in index["tiles"]:
        key = f"{i}_{j}"
        path = folder/"tiles"/f"{key}.json"
        raw = path.read_bytes()
        if key not in profiles and b'"roadGrades"' not in raw:
            continue
        tile = json.loads(raw)
        tile.pop("roadGrades", None)
        if key in profiles:
            tile["roadGrades"] = profiles[key]
        count += write(path, dumps(tile))
    print(f"Road profiles updated in {count} tiles")


def build(area, data):
    folder = data/f"{area}_now"
    index = json.loads((folder/"index.json").read_text(encoding="utf-8"))
    if not index.get("tin"):
        raise ValueError("road grades require a mesh map")
    with tempfile.TemporaryDirectory() as work:
        proposal = Path(work)/"profiles.json"
        def measure(mode):
            report = Path(work)/f"{mode}.json"
            subprocess.run(["node", str(CHECK), area, "--data", str(data), "--scan", "off",
                            "--save", str(report), "--worst", "1", mode, str(proposal)], check=True)
            return json.loads(report.read_text(encoding="utf-8"))
        before = measure("--fit-grades")
        after = measure("--grades")
        profiles = screen(index, json.loads(proposal.read_text(encoding="utf-8")), before, after)
        apply_profiles(folder, index, profiles)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("area")
    parser.add_argument("--data", type=Path, default=OUT)
    args = parser.parse_args()
    build(args.area, args.data)
