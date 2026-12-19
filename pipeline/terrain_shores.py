"""Reconcile dry terraces beside water with the survey.

When a breakline stops, the old TIN can close the terrace right across
a flat path. Adjust the conflicting heights in a copy of the tile. The
game and the landing checks then see the very same triangles, including
the two distinct heights along a retaining wall.
"""

import gzip
import struct

import numpy as np
import shapely as s
from road_height_sources import DATA, read
from scipy.spatial import cKDTree
from terrain_edges import polygons


def tin_heights(raw, box):
    """Views into the centimetre arrays of an existing TIN1 (tin.write)."""
    if raw[:4] != b'TIN1' or struct.unpack_from('<H', raw, 4)[0] != 1:
        raise ValueError('Expected TIN1')
    base, n, extra = struct.unpack_from('<fII', raw, 24)
    u, v, first = np.frombuffer(raw, '<u2', 3*n, 44).reshape(3, n)
    sides, counts = np.frombuffer(raw, 'u1', 2*n, 44+6*n).reshape(2, n)
    more = np.frombuffer(raw, '<u2', extra, 44+8*n)
    labels = np.frombuffer(raw, 'u1', extra, 44+8*n+2*extra)
    x, y, a, b = box
    xy = np.column_stack([u, np.cumsum(v)]) * [(a-x)/65535, (b-y)/65535] + [x, y]
    ids = np.r_[np.arange(n), np.repeat(np.arange(n), counts.astype(int))]
    return xy, ids, np.r_[sides, labels], base, first, more


def shores(tiles):
    for (i, j), tile in tiles.items():
        areas = tile.get('areas', {}).get('water')
        if not (areas and tile.get('terraces')):
            continue
        name = f'{i}_{j}.tin.bin'
        path = DATA / 'tiles' / name
        if not path.with_suffix('.bin.gz').exists() and not path.exists():
            continue
        raw = bytearray(read(path))
        mesh = tin_heights(raw, tile['box'])
        yield name, tile, polygons(areas), raw, mesh


def request_shores(tiles, request):
    for _, _, water, _, (xy, ids, side, *_) in shores(tiles):
        dry = water.buffer(34).difference(water)
        land = xy[s.contains_xy(dry, *xy.T)]
        request(*land.T)
        # A strip can cross a photo cell even when the vertex does not.
        pair = ids[(side == 0) & np.isin(ids, ids[side == 1])]
        if len(pair):
            _, strip = shore_strip(water, xy[pair])
            request(*strip.reshape(-1, 2).T)


def terrace(xy, ground, wall):
    """Separate support for lowering the crest and raising the foot."""
    arc = np.arange(8)*np.pi/4
    directions = np.stack([np.cos(arc), np.sin(arc)], axis=1)
    offsets = np.vstack([np.zeros((1, 2)), directions*.65, directions*1.35])
    samples = ground(*(xy[:, None]+offsets).reshape(-1, 2).T).reshape(len(xy), -1)
    median = np.median(samples, axis=1)
    error = abs(samples-median[:, None])
    # Require the centre and at least twelve of the seventeen returns.
    spread = np.partition(error, 11, axis=1)[:, 11]
    weight = np.clip((.38-spread)/.19, 0, 1)*np.clip((.28-error[:, 0])/.17, 0, 1)
    down, up = np.ones((2, len(xy)))
    if wall.any():
        # A two-sided vertex can lie just inside the upper scan pixel.
        # Look farther across it before removing the opposite face.
        ring = xy[wall, None]+directions*2.35
        contour = ground(*ring.reshape(-1, 2).T).reshape(-1, 8)
        low, high = np.sort(contour, axis=1)[:, [1, -2]].T
        up[wall] = np.clip((1.-(median[wall]-low))/.45, 0, 1)
        down[wall] = np.clip((1.-(high-median[wall]))/.45, 0, 1)
    return median, np.nan_to_num(weight), np.nan_to_num(np.column_stack([down, up]))


def obstacles(tile):
    """Avoid decks, buildings, vehicle surfaces, tracks and steps.

    Sett paving also covers whole promenades. Use the actual carriageway
    width there instead of treating all cobblestones as traffic.
    """
    blocked = polygons([*tile.get('solid', []),
                        *(a for st in tile.get('structures', []) for a in st['polys']),
                        *(a for k in ('road', 'trambed', 'bridge') for a in tile['roads'].get(k, []))])
    paths = [*tile.get('rails', []),
             *(w for w in tile.get('drive', []) if w['hw'] not in ('service', 'track')),
             *(w for w in tile.get('walk', []) if w['hw'] == 'steps')]
    strips = [s.LineString(w['pts']).buffer(max(1, w.get('width') or 1.5)/2+.4)
              for w in paths if len(w['pts']) > 1]
    stairs = [s.MultiPoint([p for t in fl['t'] for p in zip(t[1::2], t[2::2])]).convex_hull.buffer(.6)
              for fl in tile.get('flights', []) if fl.get('t')]
    return s.union_all([blocked.buffer(.5), *strips, *stairs])


def limit_slopes(xy, ids, side, z, dz):
    """Limit the change at the edge of a correction on each terrace."""
    at = np.flatnonzero(abs(dz) > .001)
    if not len(at):
        return dz
    coords = xy[ids]
    neighbours = cKDTree(coords).query_ball_point(coords[at], 2.65)
    a = np.repeat(at, [len(js) for js in neighbours])
    b = np.concatenate(neighbours).astype(int)
    use = (side[a] == side[b]) & (a != b)
    a, b = a[use], b[use]
    dist = np.linalg.norm(coords[a]-coords[b], axis=1)
    limit = np.maximum(.6*dist, abs(z[a]-z[b])+.1*dist)+.015
    result = z+dz
    # Propagate the unchanged boundary inwards. Always shrink the
    # correction, never use it to move a point outside the measured patch.
    for _ in range(24):
        before = result.copy()
        raised = before[a] > z[a]
        np.minimum.at(result, a[raised], np.maximum(z[a], before[b]+limit)[raised])
        np.maximum.at(result, a[~raised], np.minimum(z[a], before[b]-limit)[~raised])
        if np.max(abs(result-before)) < .001:
            break
    return result-z


def shore_strip(water, xy):
    # Estimate the inward normal from the water mask. Don't extrapolate
    # on corners, narrow spits or the artificial boundary of a tile.
    arc = np.arange(16)*np.pi/8
    directions = np.column_stack([np.cos(arc), np.sin(arc)])
    ring = xy[:, None] + directions*1.25
    wet = s.contains_xy(water, *ring.reshape(-1, 2).T).reshape(len(xy), -1)
    normal = -wet.astype(float) @ directions
    length = np.linalg.norm(normal, axis=1)
    normal /= np.maximum(length[:, None], 1.)
    along = normal[:, ::-1] * [1, -1]
    strip = (xy[:, None, None] + normal[:, None, None]*np.array([.75, 1.5, 2., 2.75, 3.5])[:, None]
             + along[:, None, None]*np.arange(-4, 4.1)[:, None, None])
    return length, strip


def paved_shore(paving, water, blocked, xy, ground, photo):
    """Measure a dry lip from the flat paving behind the last mixed water pixel."""
    length, strip = shore_strip(water, xy)
    x, y = strip.reshape(-1, 2).T
    shape = strip.shape[:-1]
    valid = (length > 4.8) & ~s.intersects_xy(blocked, *xy.T)
    valid &= ~s.intersects_xy(blocked, x, y).reshape(shape).any(axis=(1, 2))
    valid &= ~s.contains_xy(water, x, y).reshape(shape).any(axis=(1, 2))
    # Painted bays can be separated by unlabelled gaps. Require a
    # majority paved, with support on both sides, across the flat strip.
    paved = s.intersects_xy(paving, x, y).reshape(shape)
    support = (paved.sum(axis=2) >= 2)
    valid &= (paved.sum(axis=(1, 2)) >= 23) & support[:, :4].any(axis=1) & support[:, 5:].any(axis=1)
    surface = ground(x, y).reshape(shape)
    h = np.median(surface[:, :, 2:], axis=(1, 2))
    valid &= (abs(surface[:, :, 1:] - h[:, None, None]) < .24).all(axis=(1, 2))
    valid &= (surface[:, :, 0] < h[:, None] + .25).all(axis=1)
    seen = abs(photo(x, y).reshape(shape) - h[:, None, None]) < .27
    # A moored boat or vehicle can hide a section of the coping.
    # Require exposed paving on both sides of any such gap.
    edge = seen[:, :, :2].all(axis=2)
    valid &= edge[:, :5].any(axis=1) & edge[:, 4:].any(axis=1) & (seen.sum(axis=(1, 2)) >= 12)
    return np.where(valid, h, np.nan)


def exposed_paving(paved, xy, h, ground, photo):
    """Look either side of an obstruction on a flat paved surface."""
    valid = np.zeros(len(xy), bool)
    use = s.intersects_xy(paved, *xy.T)
    if not use.any():
        return valid
    arc = np.arange(16)*np.pi/8
    ray = np.column_stack([np.cos(arc), np.sin(arc)])
    ring = xy[use, None, None] + ray[:, None]*np.array([.85, 1.65])[:, None]
    x, y = ring.reshape(-1, 2).T
    p = h[use, None, None]
    model = ground(x, y).reshape(ring.shape[:-1])
    visible = abs(photo(x, y).reshape(model.shape)-p) < .24
    clear = s.intersects_xy(paved, x, y).reshape(model.shape) & (abs(model-p) < .18)
    seen = (visible & np.logical_and.accumulate(clear, axis=2)).any(axis=2)
    valid[use] = (seen[:, :8] & seen[:, 8:]).any(axis=1) & (seen.sum(axis=1) >= 5)
    return valid


def fit_shore(tile, water, mesh, ground, photo):
    xy, ids, side, base, first, more = mesh
    wet = np.zeros(len(xy), bool)
    wet[ids[side == 1]] = True
    x, y, u, v = tile['box']
    border = np.minimum(xy-[x, y], [u, v]-xy).min(axis=1)
    near = water.boundary.buffer(30).difference(water.buffer(.6))
    use = ~wet & (border >= .01) & s.contains_xy(near, *xy.T)
    counts = np.bincount(ids, minlength=len(xy))
    wall = counts > 1
    paired = (side == 0) & wet[ids] & (border[ids] > 5.5) & (counts[ids] == 2)
    if not use.any() and not paired.any():
        return 0
    blocked = obstacles(tile)
    paved = polygons([*tile.get('areas', {}).get('parking', []),
                      *(p for k in ('sett', 'pavement', 'pavement_asphalt', 'path') for p in tile['roads'].get(k, []))])
    s.prepare(paved)
    use[use] = ~s.contains_xy(blocked, *xy[use].T)
    original = np.r_[first, more].astype(float)*.01+base
    wanted, strength = np.zeros((2, len(xy)))
    gates = np.ones((len(xy), 2))
    if use.any():
        height, weight, directions = terrace(xy[use], ground, wall[use])
        wanted[use] = height
        strength[use] = weight*np.clip(border[use]/2, 0, 1)
        gates[use] = directions
    dz = np.where(strength[ids] > 0, wanted[ids]-original, 0.)
    effect = gates[ids, (dz > 0).astype(int)]*strength[ids]*np.clip((abs(dz)-.13)/.17, 0, 1)
    dz *= effect*effect*(3-2*effect)

    # A large correction needs two sources. Allow a small canopy gap
    # only along a nearby patch of the very same measured bench.
    measured = np.unique(ids[abs(dz) > .1])
    if len(measured):
        pts = xy[measured]
        check = photo(*pts.T)
        valid = np.isfinite(check) & (abs(check-wanted[measured]) < .45)
        samples = np.column_stack([pts, 4*wanted[measured]])
        reach = cKDTree(samples[valid]).query(samples)[0]
        covered = np.zeros(len(xy))
        covered[measured] = np.clip((4.-reach)/1.8, 0, 1)
        gaps = measured[~valid & ~wall[measured] & (strength[measured] > .99) &
                        (wanted[measured] < original[measured] - .5)]
        if len(gaps) and not paved.is_empty:
            visible = exposed_paving(paved, xy[gaps], wanted[gaps], ground, photo)
            covered[gaps[visible]] = 1
        dz *= np.maximum(covered[ids], np.clip((1.1-abs(dz))/.6, 0, 1))
    if paired.any() and not paved.is_empty:
        waterline = np.zeros(len(xy))
        waterline[ids[side == 1]] = original[side == 1]
        at = np.flatnonzero(paired)
        h = paved_shore(paved, water, blocked, xy[ids[at]], ground, photo)
        lower = (h > waterline[ids[at]] + .35) & (h < original[at] - .4)
        dz[at[lower]] = h[lower] - original[at[lower]]
    dz = limit_slopes(xy, ids, side, original, dz)
    target = np.round((original+dz-base)*100)
    change = (abs(dz) >= .01) & (target >= 0) & (target <= 65535)
    n = len(xy)
    first[change[:n]] = target[:n][change[:n]]
    more[change[n:]] = target[n:][change[n:]]
    return int(change.sum())


def fit_shores(tiles, ground, photo, folder):
    changed = {}
    for name, tile, water, raw, mesh in shores(tiles):
        count = fit_shore(tile, water, mesh, ground, photo)
        if count:
            (folder / (name+'.gz')).write_bytes(gzip.compress(raw, mtime=0))
            changed[name] = count
    return changed
