"""Reconcile the same paved terrace sampled on two sides of a tile edge.

The TIN stores separate heights at a retaining wall. Terrace numbers are
local to each tile, and vertices between breaklines need not match. Find
a disagreement at a shared vertex first, then sample a common *profile*
so the intermediate vertices cannot turn a flat pavement into a sawtooth.
"""
import gzip
from functools import lru_cache

import numpy as np
import shapely as s
from road_height_sources import DATA, read
from terrain_quays import intervals, masks
from terrain_shores import tin_heights


def edge_heights(mesh, axis, edge):
    """Positions and heights of dry terrace vertices, in edge order."""
    xy, ids, side, base, first, more = mesh
    wet = np.zeros(len(xy), bool)
    wet[ids[side == 1]] = True
    on = (abs(xy[:, axis] - edge) < .002) & ~wet
    selected = np.flatnonzero(on[ids] & (side > 1))
    u, index = np.unique(xy[ids[selected], 1-axis].round(3), return_inverse=True)
    z = np.full(len(u), -np.inf)
    np.maximum.at(z, index, base + .01*np.r_[first, more][selected])
    return u, z


def load(key, tile, folder):
    path = f'{key[0]}_{key[1]}.tin.bin'
    source = DATA / 'tiles' / path
    if folder is not None and (folder / (path+'.gz')).exists():
        source = folder / path
    if not source.exists() and not source.with_name(path+'.gz').exists():
        return None
    raw = bytearray(read(source))
    return path, raw, tin_heights(raw, tile['box'])


def joints(tiles):
    @lru_cache(maxsize=32)
    def edges(key):
        tile = tiles[key]
        data = load(key, tile, None)
        if data is not None:
            return [edge_heights(data[2], n % 2, edge) for n, edge in enumerate(tile['box'])]

    eligible = {k for k, t in tiles.items() if t.get('terraces') and
                any(t['roads'].get(p) for p in ('pavement', 'pavement_asphalt', 'path'))}
    for i, j in sorted(eligible):
        a = i, j
        for axis, b in enumerate(((i+1, j), (i, j+1))):
            if b not in eligible or edges(a) is None or edges(b) is None:
                continue
            u, h = edges(a)[axis+2]
            v, z = edges(b)[axis]
            along, l, r = np.intersect1d(u, v, assume_unique=True, return_indices=True)
            gap = abs(h[l] - z[r])
            if not (gap > .35).any():
                continue
            paving, avoid = [s.union_all(g) for g in zip(masks(tiles[a]), masks(tiles[b]))]
            box = tiles[b]['box']
            for k in np.argsort(-gap):
                if gap[k] <= .35:
                    break
                # Do not silently leave a third tile at a different height.
                if not box[1-axis]+14 < along[k] < box[3-axis]-14:
                    continue
                xy = np.array([box[axis], along[k]])[::1-2*axis]
                p = s.Point(xy)
                if paving.covers(p) and (avoid.is_empty or avoid.distance(p) >= 1.5):
                    yield (a, b), axis, xy, np.array([h[l[k]], z[r[k]]]), paving, avoid


def pavement(xy, axis, heights, paving, avoid, ground, photo):
    d = np.arange(-9, 9.01, .25)
    cross = np.stack(np.meshgrid([-.45, 0., .45], d), axis=-1)
    q = xy + cross[:, :, ::1-2*axis]
    h = ground(*q.reshape(-1, 2).T).reshape(q.shape[:2])
    z = h[:, 1]
    mid = len(d)//2
    error = abs(heights - z[mid])
    if not (error.min() < .35 and error.max() < 1.65):
        return
    flat = (np.ptp(h, axis=1) < .25) & (abs(z-z[mid]) < .32)
    flat &= s.intersects_xy(paving, *q[:, 1].T) & ~s.intersects_xy(avoid, *q[:, 1].T)
    for start, stop in intervals(flat):
        if start <= mid < stop and stop-start >= 10:
            seen = abs(photo(*q[start:stop, 1].T) - z[start:stop]) < .35
            if seen[mid-start] and seen.sum() >= max(7, len(seen)/2):
                return d[start:stop], z[start:stop]


def adjust(mesh, xy, axis, profile, avoid, ground):
    points, ids, side, base, first, more = mesh
    s0, z = profile
    distance = abs(points[:, axis]-xy[axis])
    along = points[:, 1-axis]-xy[1-axis]
    beyond = np.maximum(0., np.maximum(s0[0]-along, along-s0[-1]))
    near = (distance < 4.5) & (beyond < 4)
    near[ids[side == 1]] = False
    near[near] &= ~s.intersects_xy(avoid, *points[near].T)
    labels = side[near[ids] & (distance[ids] < .002) & (side > 1)]
    use = np.flatnonzero(near[ids] & np.isin(side, labels))
    k = ids[use]
    target = np.interp(along[k], s0, z)
    scan = ground(*points[k].T)
    h = base + .01*np.r_[first, more][use]
    # Fade out into the two tiles. Leave the opposite face alone if
    # the same plan position also holds the foot of a wall.
    strength = np.clip((4.5-distance[k])/2, 0, 1) * np.clip((4-beyond[k])/2, 0, 1)
    strength *= np.clip((.53-abs(scan-target))/.25, 0, 1) * np.clip((1.65-abs(h-target))/.55, 0, 1)
    target += np.clip(scan-target, -.1, .1)*np.clip(distance[k]/.75, 0, 1)
    result = np.rint(100*(h + strength*(target-h) - base))
    active = (result >= 0) & (result <= 65535) & (result != np.r_[first, more][use])
    pos = use[active]
    a = pos < len(first)
    first[pos[a]] = result[active][a]
    more[pos[~a]-len(first)] = result[active][~a]
    return len(pos)


def separation(pair, axis, xy):
    """Measure at the union of both edge samplings, including unpaired vertices."""
    (u, a), (v, b) = [edge_heights(mesh, axis, xy[axis]) for _, _, mesh in pair]
    d = np.union1d(u, v)
    d = d[(d >= max(u[0], v[0])) & (d <= min(u[-1], v[-1]))]
    return d, abs(np.interp(d, u, a) - np.interp(d, v, b))


def fit_joins(tiles, ground, photo, folder):
    count = 0
    accepted = []
    for keys, axis, xy, heights, paving, avoid in joints(tiles):
        if any(np.linalg.norm(xy-p) < 14 for p in accepted):
            continue
        profile = pavement(xy, axis, heights, paving, avoid, ground, photo)
        if profile is None:
            continue
        pair = [load(k, tiles[k], folder) for k in keys]
        d, before = separation(pair, axis, xy)
        changed = [adjust(mesh, xy, axis, profile, avoid, ground) for _, _, mesh in pair]
        _, after = separation(pair, axis, xy)
        # A long triangle can bridge the end of the measured patch.
        # Discard both copies if the change moves the step elsewhere.
        if after[np.argmin(abs(d-xy[1-axis]))] > .1 or np.any(after > np.maximum(.1, before+.025)):
            continue
        for name, raw, _ in pair:
            (folder / (name+'.gz')).write_bytes(gzip.compress(raw, mtime=0))
        accepted.append(xy)
        count += sum(changed)
    return len(accepted), count
