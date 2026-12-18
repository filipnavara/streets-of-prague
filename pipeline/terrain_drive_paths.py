"""Freeze surveyed test drives from a reference --grid run without changing scan axes."""

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import (
    binary_opening,
    distance_transform_edt,
    gaussian_filter1d,
    median_filter,
    percentile_filter,
)

from terrain_kerbs import Survey, approach_levels, boundaries, read


def centre_offsets(edges):
    """Estimate centre from paired edges at half-metre stations."""
    width = edges.sum(axis=1)
    paired = np.isfinite(width) & (width > 0)
    if not paired.any():
        return np.zeros(len(edges)), paired
    # A side road opening into the strip can move the midpoint by a lane.
    # Reject widening relative to nearby narrower sections, then bridge short
    # breaks using surrounding centres. Don't extrapolate across survey gaps.
    typical = percentile_filter(
        np.where(paired, width, np.inf), 25, size=41, mode="nearest"
    )
    use = paired & (width <= 1.35 * typical)
    # Require at least one car length of continuous support.
    use = binary_opening(use, structure=np.ones(9))
    if not use.any():
        return np.zeros(len(edges)), use
    midpoint = (edges[:, 1] - edges[:, 0]) / 2
    pos = np.arange(len(width))
    offset = np.interp(pos, pos[use], midpoint[use])
    offset = median_filter(offset, size=9, mode="nearest")

    offset *= np.clip(2 - distance_transform_edt(~use) / 10, 0, 1)
    shift = gaussian_filter1d(offset, 9, mode="nearest", truncate=2)
    # Keep smoothing inside the connected section even at a pinch point.
    left, right = np.nan_to_num(edges, nan=np.inf).T
    return np.clip(shift, -left, right), use


def drive_path(route, grid, survey):
    axis = grid[:, grid.shape[1] // 2, :2]
    # Batches from different cohorts can reuse IDs. Compare the entire
    # mapped axis at the same uniform stations as terrain-v2-lanes.ts.
    mapped = np.asarray(route["line"])
    length = np.linalg.norm(np.diff(mapped, axis=0) * [111320, 71500], axis=1)
    distance = np.r_[0, length.cumsum()]
    stations = np.linspace(0, distance[-1], len(axis))
    expected = np.column_stack([np.interp(stations, distance, a) for a in mapped.T])
    if not np.allclose(axis, expected, rtol=0, atol=1e-8):
        raise ValueError(f"Grid does not match route {route['id']}")
    levels = np.where(grid[..., 3], route["level"], 0)
    xy, shapes = survey.window(grid, levels)
    levels = approach_levels(xy, levels, shapes, route["level"])
    edges, _ = boundaries(xy, levels, shapes)
    offset, used = centre_offsets(edges)
    normal = (grid[:, -1, :2] - grid[:, 0, :2]) / (route["half"] * 2)
    line = axis + normal * offset[:, None]
    return dict(
        route,
        driveLine=line.tolist() if used.any() else route["line"],
        centre={
            "used": int(used.sum()),
            "stations": len(axis),
            "maxShift": float(np.abs(offset).max()),
        },
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("routes", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    survey = Survey()
    rows = {}
    for batch in sorted(args.reference.glob("P*.json")):
        for row in read(batch):
            if row["id"] in rows or "error" in row:
                raise ValueError(f"Check {batch} at {row['id']}")
            rows[row["id"]] = row
    paths = []
    for route in read(args.routes):
        grid = np.array(rows[route["id"]]["grid"]).reshape(
            -1, int(4 * route["half"] + 1), 4
        )
        paths.append(drive_path(route, grid, survey))
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with args.output.open("x") as f:
        json.dump(paths, f, allow_nan=False)


if __name__ == "__main__":
    main()
