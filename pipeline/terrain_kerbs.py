"""Re-score the game's original terrain samples against IPR's independent DTM polygons."""

import argparse
import json
from collections import Counter
from pathlib import Path

import dtm
import numpy as np
import shapely as s
from pyproj import Transformer
from road_height_sources import Map
from terrain_audit_report import measurements, read

LIMITS = {"rise": 0.06, "kink": 0.025, "cross": 0.025}


class Survey:
    def __init__(self):
        if not any(dtm.PACKAGES.glob("*.zip")):
            raise ValueError(
                "Missing IPR ZPS_OPL packages. Populate the dtm.py cache first."
            )
        kinds = dtm.surfaces()
        self.index = {k: (z, s.STRtree(g)) for k, (z, g) in kinds.items() if len(g)}
        self.project = Transformer.from_crs(
            "EPSG:4326", Map().local, always_xy=True
        ).transform

    def window(self, grid, levels):
        lat, lon = grid[..., 0], grid[..., 1]
        xy = np.stack(self.project(lon, lat), axis=-1)
        bbox = s.box(
            lon.min() - 0.0003,
            lat.min() - 0.0003,
            lon.max() + 0.0003,
            lat.max() + 0.0003,
        )
        clip = s.box(*xy.min(axis=(0, 1)) - 15, *xy.max(axis=(0, 1)) + 15)
        shapes = {int(level): {} for level in np.unique(levels)}
        for kind, (z, tree) in self.index.items():
            hits = tree.query(bbox)
            for level, surfaces in shapes.items():
                ids = hits[z[hits] == level]
                if not len(ids):
                    continue
                polys = s.transform(
                    tree.geometries[ids], self.project, interleaved=False
                )
                surfaces[kind] = s.union_all(s.intersection(s.make_valid(polys), clip))
        return xy, shapes


def boundaries(xy, levels, shapes):
    """First exit on each side of the axis. Never jump across a median or borrow a lower road."""
    mid = xy.shape[1] // 2
    centre = xy[:, mid]
    direction = xy[:, -1] - xy[:, 0]
    direction /= np.linalg.norm(direction, axis=1)[:, None]
    # Probe beyond the original strip. A missing end is open, not an inferred kerb.
    reach = np.linalg.norm(xy[:, -1] - centre, axis=1).max() + 8
    rays = s.linestrings(
        np.stack([centre - direction * reach, centre + direction * reach], axis=1)
    )
    edges = np.full((len(xy), 2), np.nan)
    labels = np.full(levels.shape, "unknown", dtype=object)
    for level, surfaces in shapes.items():
        road = surfaces.get("road", s.Polygon())
        s.prepare(road)
        use = levels == level
        points = s.points(xy[use])
        for kind, area in surfaces.items():
            if kind != "road":
                labels[use & s.contains_xy(area, xy[..., 0], xy[..., 1])] = kind
        inside = s.covers(road, points)
        labels[use] = np.where(inside, "road", labels[use])
        rows = np.flatnonzero(use[:, mid])
        for i, cut in zip(rows, s.intersection(rays[rows], road)):
            for part in s.get_parts(cut):
                projection = (s.get_coordinates(part) - centre[i]) @ direction[i]
                if len(projection) and projection.min() <= 0 <= projection.max():
                    edges[i] = -projection.min(), projection.max()
                    break
    offsets = ((xy - centre[:, None]) * direction[:, None]).sum(axis=2)
    connected = (offsets >= -edges[:, :1] - 1e-7) & (offsets <= edges[:, 1:] + 1e-7)
    labels[(labels == "road") & (~connected | (levels != levels[:, mid : mid + 1]))] = (
        "disconnected"
    )
    edges[edges >= reach - 1e-6] = np.nan
    return edges, labels


def approach_levels(xy, levels, shapes, level):
    """Align the incoming road to a surveyed deck, independent of the game's slab length.

    Only join a continuous ground approach starting at the first station to a
    surveyed deck overlapping the game's deck. Never reassign the road under it.
    """
    if not level or level not in shapes or 0 not in shapes:
        return levels
    ground = shapes[0].get("road", s.Polygon())
    deck = shapes[level].get("road", s.Polygon())
    mid = xy.shape[1] // 2
    centre = xy[:, mid]
    on_deck = s.covers(deck, s.points(centre))
    entries = np.flatnonzero(on_deck)
    if (
        not len(entries)
        or not entries[0]
        or not np.any(on_deck & (levels[:, mid] == level))
    ):
        return levels
    entry = entries[0]
    if (
        s.LineString(centre[: entry + 1]).difference(deck).difference(ground).length
        > 0.001
    ):
        return levels
    # The upper polygon must be the same continuous span as the game's deck.
    last = next((i for i in range(entry, len(centre)) if not on_deck[i]), len(centre))
    if not np.any(levels[entry:last, mid] == level):
        return levels
    aligned = levels.copy()
    aligned[:entry] = 0
    aligned[entry:last] = level
    return aligned


def evaluate(grid, level, survey, expected):
    levels = np.where(grid[..., 3], level, 0)
    xy, shapes = survey.window(grid, levels)
    raw_levels = levels
    levels = approach_levels(xy, levels, shapes, level)
    edges, labels = boundaries(xy, levels, shapes)
    z = grid[..., 2]
    if not np.isfinite(z).all():
        raise ValueError("Non-finite heights")
    masks = labels == "road"
    # Test the entire span of each finite difference, including thin islands between samples.
    links, distances = [], []
    for axis in (0, 1):
        a, b = [
            np.take(xy, range(j, xy.shape[axis] - 1 + j), axis=axis) for j in (0, 1)
        ]
        segments = s.linestrings(np.stack([a, b], axis=-2))
        valid = np.zeros(segments.shape, dtype=bool)
        distance = np.full(segments.shape, np.nan)
        for floor, surfaces in shapes.items():
            both = (levels == floor) & masks
            select = (
                (both[:-1] & both[1:]) if axis == 0 else (both[:, :-1] & both[:, 1:])
            )
            if select.any():
                road = surfaces["road"]
                valid[select] = s.covers(road, segments[select])
                distance[select] = s.distance(road.boundary, segments[select])
        distances.append(distance)
        links.append(valid)
    along, across = links
    metrics = {}
    failures = []
    for name, axis, order, valid in [
        ("rise", 0, 1, along),
        ("kink", 0, 2, along[:-1] & along[1:]),
        ("cross", 1, 2, across[:, :-1] & across[:, 1:]),
    ]:
        values = abs(np.diff(z, n=order, axis=axis))
        if not np.isclose(values.max(), expected[name], atol=1e-9, rtol=0):
            raise ValueError(f"Cannot reproduce {name} from the sampled grid")
        margin = distances[axis]
        if order == 2:
            margin = (
                np.minimum(margin[:-1], margin[1:])
                if axis == 0
                else np.minimum(margin[:, :-1], margin[:, 1:])
            )
        deep = valid & (margin >= 0.5)
        metrics[name] = {
            "tested": int(valid.sum()),
            "total": valid.size,
            "insetTested": int(deep.sum()),
            "insetPeak": float(values[deep].max()) if deep.any() else None,
            "peak": float(values[valid].max()) if valid.any() else None,
        }
        for i, j in np.argwhere(values >= LIMITS[name]):
            cells = [
                (int(i + k * (1 - axis)), int(j + k * axis)) for k in range(order + 1)
            ]
            places = sorted({labels[c] for c in cells} - {"road"})
            where = (
                "inside"
                if valid[i, j]
                else (
                    "outside"
                    if any(k not in ("unknown", "disconnected") for k in places)
                    else "uncertain"
                )
            )
            p = cells[1]
            failures.append(
                {
                    "metric": name,
                    "value": float(values[i, j]),
                    "cells": cells,
                    "where": where,
                    "surfaces": places,
                    "at": grid[p][:2].tolist(),
                    "margin": float(margin[i, j]) if valid[i, j] else None,
                }
            )
    counts = Counter(f["where"] for f in failures)
    if bool(failures) == expected["pass"]:
        raise ValueError("Failure count differs from the original scan")
    status = (
        "inside"
        if counts["inside"]
        else "uncertain"
        if counts["uncertain"]
        else "outside"
        if failures
        else "clear"
    )
    return {
        "status": status,
        "aligned": int((raw_levels != levels).sum()),
        "counts": dict(counts),
        "metrics": metrics,
        "failures": failures,
        "samples": int(masks.sum()),
        "total": masks.size,
        "labels": labels.tolist(),
        "edges": [
            [round(v, 3) if np.isfinite(v) else None for v in pair] for pair in edges
        ],
    }


def diagnosis(result):
    inside = [f for f in result["failures"] if f["where"] == "inside"]
    inset = [f for f in inside if f["margin"] >= 0.5]
    if any(f["metric"] != "rise" for f in inset):
        return "Interior kink"
    if inset:
        return "Interior grade"
    if result["counts"].get("uncertain"):
        return "Unresolved"
    if inside:
        return "Kerb zone"
    if result["failures"]:
        return "Outside only"
    return "Original pass"


def report(root, previous, cache, intermediate=None, aligned=None):
    from terrain_audit_report import reference

    routes = read(root / "routes.json")
    regions = read(root / "regions.json")
    if routes != read(previous / "routes.json") or regions != read(
        previous / "regions.json"
    ):
        raise ValueError("Different route sets")
    rows = measurements(root / "fitted")
    earlier = measurements(previous / "fitted")
    if set(rows) != set(earlier) or set(rows) != {r["id"] for r in routes}:
        raise ValueError("Incomplete rerun")
    if intermediate:
        if routes != read(intermediate / "routes.json"):
            raise ValueError("Different intermediate route set")
        middle = {a["id"]: a for a in read(intermediate / "fitted" / "widths.json")}
        if set(middle) != set(rows):
            raise ValueError("Incomplete intermediate grid")
    if aligned:
        if not intermediate or routes != read(aligned / "routes.json"):
            raise ValueError("Aligned comparison needs matching profile and kerb runs")
        aligned_rows = measurements(aligned / "fitted")
        if set(aligned_rows) != set(rows):
            raise ValueError("Incomplete kerb run")
    survey = Survey()
    results = []
    for route in routes:
        key = route["id"]
        a = rows[key]
        if len(a["grid"]) != a["scan"]["samples"] or any(
            p[2] is None for p in a["grid"]
        ):
            raise ValueError(f"Incomplete grid at {key}")
        grid = np.array(a["grid"]).reshape(-1, int(4 * route["half"] + 1), 4)
        b = evaluate(grid, route["level"], survey, a["scan"])
        old = earlier[key]["scan"]
        if a["scan"]["samples"] != old["samples"] or (
            not intermediate and a["scan"]["pass"] != old["pass"]
        ):
            raise ValueError(f"Changed benchmark at {key}")
        if intermediate:
            phases = []
            aligned_stage = [aligned_rows[key]] if aligned else []
            for measurement in (earlier[key], middle[key], *aligned_stage, a):
                samples = np.array(measurement["grid"]).reshape(grid.shape)
                if not np.array_equal(grid[..., [0, 1, 3]], samples[..., [0, 1, 3]]):
                    raise ValueError(f"Different sample positions or levels at {key}")
                stage = (
                    b
                    if measurement is a
                    else evaluate(samples, route["level"], survey, measurement["scan"])
                )
                phases.append(
                    {
                        "scan": measurement["scan"],
                        "metrics": stage["metrics"],
                        "diagnosis": diagnosis(stage),
                        "counts": stage["counts"],
                    }
                )
            b["phases"] = phases
        change = max(abs(a["scan"][m] - old[m]) for m in LIMITS)
        b.update(
            id=key,
            name=route["name"],
            scan=a["scan"],
            drive=a["drive"],
            diagnosis=diagnosis(b),
            delta=change,
            half=route["half"],
        )
        results.append(b)
        reference(cache, root, key, regions[key])
        print(
            key,
            b["diagnosis"],
            b["counts"],
            b["samples"],
            b["total"],
            "drive",
            a["drive"]["pass"],
        )
    print(Counter(r["diagnosis"] for r in results))
    data = json.dumps(results, ensure_ascii=False, allow_nan=False)
    (root / "kerbs.json").write_text(data)
    template = Path(__file__).with_name("terrain_kerbs.html").read_text()
    (root / "index.html").write_text(
        template.replace("/*RESULTS*/", data.replace("<", r"\u003c"))
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--previous", type=Path, required=True)
    parser.add_argument(
        "--cache", type=Path, required=True, help="IPR photo mesh raster cache"
    )
    parser.add_argument(
        "--intermediate",
        type=Path,
        help="Separate --widths --grid run between two --grid runs. Allow changed results on identical grids.",
    )
    parser.add_argument(
        "--aligned",
        type=Path,
        help="Optional kerb run before a further profile revision",
    )
    args = parser.parse_args()
    report(args.out, args.previous, args.cache, args.intermediate, args.aligned)
