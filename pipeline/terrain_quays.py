"""Reinstate missing retaining edges on paved waterfronts.

A TIN can close a long breakline across a walking surface, or blend a
lower path into the pavement above it. Use surveyed 3-D wall edges and
railings for the horizontal position, bare earth on both sides for the
two heights, and the actual game surface for the end transitions.
"""
import json
import subprocess
from collections import defaultdict
from functools import lru_cache
from itertools import islice

import numpy as np
import shapely as s
from dtm_heights import WALLS
from terrain_survey import RAILINGS, survey_lines
from road_height_sources import DATA
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
from terrain_edges import polygons, rings
from terrain_stair_landings import SAMPLER

SURVEY = {**WALLS, **RAILINGS}
# Keep the cut a quarter metre beyond the upper blend in withBanks.
BACK = 3.45
FREE_BAND = (-1., 3.2)


def shore_lines(m, tiles, region):
    """Include lines in a dry tile even when the water lies across its edge."""
    water = [s.Polygon(p[0], p[1:]) for t in tiles.values()
             for p in t.get('areas', {}).get('water', [])]
    return survey_lines(m, water, SURVEY, 34, region)


def straight_parts(segments):
    """Split a merged trace at corners, even when both share one endpoint."""
    for line in s.get_parts(s.line_merge(s.MultiLineString(segments))):
        if line.length < .28:
            continue
        xyz = s.get_coordinates(line, include_z=True)
        delta = np.diff(xyz[:, :2], axis=0)
        t = delta / np.maximum(.001, np.linalg.norm(delta, axis=1)[:, None])
        cuts = np.flatnonzero((t[:-1] * t[1:]).sum(axis=1) < .9) + 1
        for i, j in zip(np.r_[0, cuts], np.r_[cuts, len(xyz)-1]):
            if np.linalg.norm(xyz[i, :2] - xyz[j, :2]) > .25:
                yield xyz[i:j+1]


def traces(segments):
    """Split sharp corners, then reconnect collinear pieces cut at posts."""
    parts = list(straight_parts(segments))
    if not parts:
        return []
    tips = np.array([p for q in parts for p in (q[0], q[-1])])
    direction = np.array([v for q in parts for v in (q[0, :2]-q[1, :2], q[-1, :2]-q[-2, :2])])
    direction /= np.maximum(np.linalg.norm(direction, axis=1)[:, None], .01)
    gaps, linked = [], set()
    for i, j in cKDTree(np.nan_to_num(tips)).query_pairs(.85):
        if i // 2 == j // 2 or not np.isfinite(tips[[i, j]]).all():
            continue
        d = tips[j, :2] - tips[i, :2]
        length = np.linalg.norm(d)
        if length > .01 and min(d @ direction[i], -d @ direction[j]) >= .94 * length:
            gaps.append((length, i, j))
    for _, i, j in sorted(gaps):
        if i not in linked and j not in linked:
            parts.append([tips[i], tips[j]])
            linked.update((i, j))
    return [line for line in map(s.LineString, straight_parts(parts)) if line.length > 2.9]


def intervals(mask):
    return np.flatnonzero(np.diff(np.r_[False, mask, False])).reshape(-1, 2)


def measured_edges(line, ground, photo=None):
    """Two sustained benches with a clear fall at the measured crest."""
    n = int(np.ceil(line.length / .45))
    stations = s.line_interpolate_point(line, np.linspace(0, line.length, n+1))
    xyz = s.get_coordinates(stations, include_z=True)
    xy, z = xyz[:, :2], xyz[:, 2]
    tangent = np.gradient(xy, axis=0)
    normal = tangent[:, ::-1] * [-1, 1] / np.maximum(.001, np.linalg.norm(tangent, axis=1)[:, None])
    offsets = np.array([-2.8, -2.25, -1.7, -1.25, -1., -.6, 0., .6, 1., 1.25, 1.7, 2.25, 2.8])
    q = xy[:, None] + normal[:, None] * offsets[None, :, None]
    h = ground(*q.reshape(-1, 2).T).reshape(len(xy), -1)
    reverse = h[:, 1] > h[:, -2]
    h = np.where(reverse[:, None], h[:, ::-1], h)
    normal[reverse] *= -1
    high = np.median(h[:, 8:11], axis=1)
    low = np.median(h[:, :3], axis=1)
    crest = (abs(high - z) < .55) & (h[:, 7] > high - .92)
    if photo is not None:
        # A wall can be surveyed below its coping. Keep its plan line
        # only when the two independent scans place flat paving at the
        # same heights immediately to either side of the face.
        # A mixed return at the lip, or one tree over the inner sample,
        # should not split an otherwise continuous retaining wall. Require
        # a majority of the upper band in each independent survey.
        upper = (abs(h[:, 8:11] - high[:, None]) < .24).sum(axis=1)
        check = (~crest & (z > low + .22) & (z < high + .55) &
                 (abs(h[:, 4] - low) < .38) & (upper >= 2))
        if check.any():
            pts = xy[check, None] + normal[check, None] * np.array([-1., .75, 1., 1.25, 1.5, 1.75])[None, :, None]
            view = photo(*pts.reshape(-1, 2).T).reshape(-1, 6)
            crest[check] = ((abs(view[:, 0] - low[check]) < .34) &
                            ((abs(view[:, 1:] - high[check, None]) < .34).sum(axis=1) >= 3))
    valid = (crest & (high - low > .4) &
             (np.ptp(h[:, 8:11], axis=1) < .39) & (np.ptp(h[:, :3], axis=1) < .47) &
             (h[:, 3] < np.minimum(high - .33, low + 1.15)))
    # Keep tracing a confirmed face until its two sides meet. Cutting
    # the trace at the detection threshold leaves a dip in the pavement
    # where a lower ramp rises to meet the quay.
    core = (high - low > .8) & (h[:, 3] < high - .5)
    for i, j in intervals(valid):
        if (j-i < 6 or not any(b-a >= 6 for a, b in intervals(core[i:j])) or
                reverse[i:j].any() != reverse[i:j].all() or
                max(np.max(abs(np.diff(high[i:j]))), np.max(abs(np.diff(low[i:j])))) > .25):
            continue
        yield xy[i:j], normal[i:j], gaussian_filter1d(low[i:j], 1), gaussian_filter1d(high[i:j], 1)


def masks(tile):
    roads = tile.get('roads', {})
    paving = polygons([p for k in ('pavement', 'pavement_asphalt', 'path') for p in roads.get(k, [])])
    protect = polygons([*(p for st in tile.get('structures', []) for p in st['polys']),
                        *tile.get('solid', []), *tile.get('areas', {}).get('water', []),
                        *(p for k in ('road', 'bridge', 'trambed') for p in roads.get(k, []))])
    paths = [*tile.get('drive', []), *(w for w in tile.get('walk', []) if w['hw'] == 'steps')]
    strips = [s.LineString(w['pts']).buffer((w.get('width') or 3) / 2) for w in paths]
    rails = [s.LineString(w['pts']).buffer(1.7) for w in tile.get('rails', []) if w.get('pts')]
    flights = [s.MultiPoint([p for t in fl['t'] for p in zip(t[1::2], t[2::2])]).convex_hull
               for fl in tile.get('flights', [])]
    walls = [s.LineString([(w['x'], w['y']) for w in run]) for run in tile.get('corridorWalls', [])]
    return paving, s.union_all([protect, *strips, *rails, *flights, *walls])


def free_band(xy, normal, avoid):
    if avoid.is_empty:
        return np.ones(len(xy), dtype=bool)
    band = xy[:, None] + normal[:, None] * np.arange(FREE_BAND[0], FREE_BAND[1] + .01, .2)[None, :, None]
    return ~s.intersects_xy(avoid, *band.reshape(-1, 2).T).reshape(len(xy), -1).any(axis=1)


def wall_tiles(m, tiles, xy):
    """Include the full reach on both sides, even if only the foot crosses a seam."""
    area = s.LineString(xy).buffer(BACK + .1)
    i, j = m.tile_of(*area.bounds[:2])
    u, v = m.tile_of(*area.bounds[2:])
    keys = []
    for a in range(i, u+1):
        for b in range(j, v+1):
            tile = tiles.get((a, b))
            if tile is None:
                return ()
            if s.box(*tile['box']).intersects(area):
                keys.append((a, b))
    return tuple(keys)


def candidates(m, tiles, region, ground, constraints, lines, photo):
    for kind in ('wall edge', 'wall', 'railing'):
        for line in traces(lines[kind]):
            for xy, normal, low, high in measured_edges(line, ground, None if kind == 'railing' else photo):
                key = wall_tiles(m, tiles, xy)
                if not key or not region.contains(s.LineString(xy).buffer(BACK + .1)):
                    continue
                paving, avoid = constraints(key)
                if s.contains_xy(paving, *(xy + normal).T).mean() < .72:
                    continue
                for a, b in intervals(free_band(xy, normal, avoid)):
                    if b-a < 6:
                        continue
                    strip = np.vstack([xy[a:b], (xy + BACK * normal)[a:b][::-1]])
                    if s.Polygon(strip).is_valid:
                        yield key, np.column_stack([xy[a:b], normal[a:b], low[a:b], high[a:b]])


def surface_heights(out, paths):
    result = subprocess.run(['node', str(SAMPLER), str(out), str(DATA)], text=True,
                            input=json.dumps(dict(paths=[p.tolist() for p in paths]), allow_nan=False),
                            stdout=subprocess.PIPE, check=True)
    return [np.asarray(row) for row in json.loads(result.stdout)]


def connect(a, b, ground, paving, avoid, photo=None):
    """Continue both levels across a short offset in the same railing."""
    # Survey lines can swap from one face of a coping to the other at
    # a post. The endpoints then meet sideways. Span the last sample
    # on each side so we can test the actual continuation of the path.
    if photo is not None and min(len(a), len(b)) >= 3:
        u, v = a[-1], b[0]
        shift = v[:2] - u[:2]
        if (np.linalg.norm(shift) < .55 and u[2:4] @ v[2:4] > .95 and
                abs(shift @ u[2:4]) > .8 * np.linalg.norm(shift) and
                np.max(abs(u[4:] - v[4:])) < .2):
            a, b = a[:-1], b[1:]
    start, stop = a[-1], b[0]
    d = stop[:2] - start[:2]
    length = np.linalg.norm(d)
    if not .25 < length < (5 if photo is not None else 3.6) or np.max(abs(start[4:] - stop[4:])) > .34:
        return None
    directions = (start[:2] - a[-2, :2], b[1, :2] - stop[:2])
    if start[2:4] @ stop[2:4] < .8 or any(t @ d < .45 * np.linalg.norm(t) * length for t in directions):
        return None
    # A narrow opening or obstacle can fall between the height samples.
    # The interpolated cross sections sweep a straight-sided strip.
    ends = np.stack([start, stop])
    face, inward = ends[:, :2], ends[:, 2:4]
    foot, back = (face + d * inward for d in FREE_BAND)
    strip = s.Polygon(np.vstack([foot, back[::-1]]))
    if not strip.is_valid or strip.intersects(avoid) or not paving.covers(s.LineString(face + inward)):
        return None
    gap = np.linspace(start, stop, max(2, int(np.ceil(length / .4)))+1)[1:-1]
    xy, normal, low, high = gap[:, :2], gap[:, 2:4], gap[:, 4], gap[:, 5]
    upper = ground(*(xy + normal).T)
    lower = np.median([ground(*(xy - offset * normal).T) for offset in (1.7, 2.25, 2.8)], axis=0)
    if not ((abs(upper - high) < .34) & (abs(lower - low) < .34)).all():
        return None
    if photo is not None:
        # An opening in the railing can be real access to the water.
        # Require a second survey to see uninterrupted paving at both
        # elevations before filling a gap between otherwise sound walls.
        top = photo(*(xy + normal).T)
        bottom = photo(*(xy - 2.25 * normal).T)
        if not ((abs(top - high) < .45) & (abs(bottom - low) < .45)).all():
            return None
    run = np.vstack([a, gap, b])
    back = run[:, :2] + BACK * run[:, 2:4]
    if s.Polygon(np.vstack([run[:, :2], back[::-1]])).is_valid:
        return run


def joined(parts, ground, constraints, photo=None):
    runs = []
    for line in parts:
        for i, other in enumerate(runs):
            link = next((v for a in (line, line[::-1]) for b in (other, other[::-1])
                         if (v := connect(a, b, ground, *constraints, photo)) is not None), None)
            if link is not None:
                runs[i] = link
                break
        else:
            runs.append(line)
    return runs


def wall_face(run, walls, ground, photo, avoid):
    """A railing can be set back from the actual drop by the width of the coping."""
    if photo is None or len(run) < 6 or not len(walls):
        return run
    xy, normal, low, high = run[:, :2], run[:, 2:4], run[:, 4], run[:, 5]
    cuts = s.linestrings(xy[:, None] - np.array([.15, .85])[None, :, None] * normal[:, None])
    i, j = walls.query(cuts, predicate='intersects')
    if len(i) < 6:
        return run
    hit = s.intersection(cuts[i], walls.geometries[j])
    offset = np.full(len(run), np.inf)
    np.minimum.at(offset, i, s.distance(s.points(xy[i]), hit))
    distance = np.where(np.isfinite(offset), offset, 0)
    face = xy - normal * distance[:, None]
    # A second line can be the edge of a different level. Confirm the
    # pavement across the railing and both heights at the proposed wall.
    foot = face-1.6*normal
    known = (np.isfinite(offset) & (abs(photo(*(face+.25*normal).T)-high) < .35) &
             (abs(ground(*foot.T)-low) < .35) & free_band(face, normal, avoid))
    clear = known & (abs(photo(*(face-.55*normal).T)-low) < .35)
    # Near a tall drop the first return can mix both levels. Continue
    # a confirmed parallel face only if both surveys see a steep drop
    # across the line and agree on the height of the lower bench.
    upper, lower = face+.5*normal, face-.75*normal
    mixed = (known & (abs(photo(*foot.T)-low) < .35) &
             (ground(*upper.T)-ground(*lower.T) > .8) &
             (photo(*upper.T)-photo(*lower.T) > .8))
    parallel = abs(np.diff(distance)) <= .12
    valid = clear | (mixed & np.r_[True, parallel] & np.r_[parallel, True])
    shift = np.zeros(len(run))
    for a, b in intervals(valid):
        if not parallel[a:b-1].all() or not any(j-i >= 6 for i, j in intervals(clear[a:b])):
            continue
        # Return to the unmodified ends on both sides of the adjustment.
        blend = np.minimum(1, np.minimum(np.arange(b-a), np.arange(b-a)[::-1]) / 5)
        shift[a:b] = offset[a:b] * blend
    if not shift.any():
        return run
    moved = xy - normal * shift[:, None]
    if not s.Polygon(np.vstack([moved, (moved+BACK*normal)[::-1]])).is_valid:
        return run
    return np.column_stack([moved, run[:, 2:]])


def inland_width(run, surface, ground, paving, avoid, area):
    """Follow a wide upper pavement through a hollow in the old ramp.

    Check the full cross-section, stopping before a second drop, a
    carriageway or the limit of our survey. A gap in the paving also
    ends the supported width, with space for a return to the ground.
    """
    xy, normal, hi = run[:, :2], run[:, 2:4], run[:, 5]
    d = np.arange(2.5, 6.51, .25)
    points = xy[:, None] + normal[:, None] * d[None, :, None]
    x, y = points.reshape(-1, 2).T
    h = ground(x, y).reshape(points.shape[:2])
    free = (s.intersects_xy(area, x, y) & ~s.intersects_xy(avoid, x, y)).reshape(h.shape)
    # A small mound on the inside can be a tree pit. It still supports
    # the taper. A drop in the other direction can be a lower walk.
    supported = (h > hi[:, None] - .4) & (h < hi[:, None] + .65)
    paved = s.intersects_xy(paving, x, y).reshape(h.shape)

    def reach(valid):
        return d[0] + .25*(np.logical_and.accumulate(valid, axis=1).sum(axis=1)-1)

    clear = reach(free & supported)
    width = np.minimum(clear, reach(paved) + 1.5)
    missing = (surface < h[:, 2] - .35) & (width >= 4.) & paved[:, 2]
    core = np.zeros(len(run), bool)
    for i, j in intervals(missing):
        if j-i >= 3:
            core[i:j] = True
    if not core.any():
        return
    width[cKDTree(xy[core]).query(xy)[0] > 4] = BACK
    # Do not let a single wide cross-section make a tooth in the cut.
    width = np.maximum(BACK, np.minimum(width, gaussian_filter1d(width, 2)))
    spacing = np.linalg.norm(np.diff(xy, axis=0), axis=1)
    for w, ds in ((width, spacing), (width[::-1], spacing[::-1])):
        for i, step in enumerate(ds):
            w[i+1] = min(w[i+1], w[i] + step)
    back = xy + width[:, None]*normal
    if s.Polygon(np.vstack([xy, back[::-1]])).is_valid:
        return back


def lower_paving(tiles):
    # A continuous promenade may switch surface partway across. Require
    # the same two independent height checks on unpaved parts.
    return polygons([p for t in tiles for k in ('sett', 'pavement', 'pavement_asphalt', 'path', 'dirt')
                     for p in t.get('roads', {}).get(k, [])])


def foot_clearance(xy, avoid):
    if avoid.is_empty:
        return np.full(len(xy), 2.65)
    return np.clip(s.distance(s.points(xy), avoid) - .25, 1., 2.65)


def foot_width(run, ground, photo, paved, avoid, area):
    """Find the level path beyond the toe of a sloping terrain triangle.

    At a tall retaining wall the old toe can be several metres out on
    the promenade. Only follow the path while both surveys support it.
    """
    xy, normal, low = run[:, :2], run[:, 2:4], run[:, 4]
    d = np.arange(2., 6.51, .25)
    points = xy[:, None] - normal[:, None] * d[None, :, None]
    x, y = points.reshape(-1, 2).T
    free = (s.intersects_xy(area, x, y) & ~s.intersects_xy(avoid, x, y)
            & s.intersects_xy(paved, x, y)).reshape(points.shape[:2])
    bare = ground(x, y).reshape(free.shape)
    seen = photo(x, y).reshape(free.shape)
    flat = (abs(bare-low[:, None]) < .2) & (abs(seen-low[:, None]) < .32)
    span = np.logical_and.accumulate(flat & free, axis=1).sum(axis=1)
    width = np.where(span >= 7, d[0] + .25*(span-1), 2.65)
    # Respect the nearest unsupported section at corners and road mouths.
    spacing = np.linalg.norm(np.diff(xy, axis=0), axis=1)

    def taper(values):
        for w, ds in ((values, spacing), (values[::-1], spacing[::-1])):
            for i, step in enumerate(ds):
                w[i+1] = min(w[i+1], w[i] + step)
        return values

    taper(width)
    limit = foot_clearance(xy, avoid)
    if np.all(limit == 2.65):
        return width

    # A stair beside the walkway can be closer than the opposite edge
    # of the paving. Check the actual cross section before narrowing it.
    # Require both surveys to see the same lower level near the wall,
    # and taper to zero *before* a section crossing an obstruction.
    strip = s.linestrings(np.stack([xy, xy - normal * width[:, None]], axis=1))
    near = xy - normal
    supported = ((span >= 7) & s.covers(area, strip) & ~s.dwithin(avoid, strip, .25) &
                 (abs(photo(*near.T)-low) < .25) & (abs(ground(*near.T)-low) < .25))
    extra = taper(np.where(supported, width, 0.))
    return np.maximum(np.where(limit < 2.65, limit, width), extra)


def lower_approach(run, ground, photo, avoid, area, paving):
    """Continue a measured lower walk past the end of a tall wall.

    The face can end while the old TIN still spans the promenade. Require
    one uninterrupted, dry grade on both sides of the end. Stay clear
    of the wall itself, transverse steps, bends and the next terrace.
    """
    xy, normal, low = run[:, :2], run[0, 2:4], run[0, 4]
    distance = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
    axis = np.array([np.interp(3, distance, u) for u in xy.T]) - xy[0]
    if np.linalg.norm(axis) < 2.5:
        return None
    axis /= np.linalg.norm(axis)
    if abs(axis @ normal) > .08:
        return None
    along = np.arange(-11., 9.01, .5)
    offsets = np.arange(1.75, 4.51, .25)
    line = xy[0] + along[:, None] * axis
    sections = line[:, None] - normal * offsets[None, :, None]
    x, y = sections.reshape(-1, 2).T
    bare = ground(x, y).reshape(sections.shape[:2])
    seen = photo(x, y).reshape(bare.shape)
    height = np.median(bare, axis=1)
    same = (abs(bare-height[:, None]) < .24) & (abs(seen-height[:, None]) < .3)
    dry = s.intersects_xy(paving, x, y).reshape(bare.shape)
    strips = s.linestrings(sections)
    clear = s.covers(area, strips) & ~s.dwithin(avoid, strips, .25)
    valid = (same.mean(axis=1) >= .8) & (dry.mean(axis=1) >= .8) & clear
    for i, j in intervals(valid):
        if along[i] > -6 or along[j-1] < 5:
            continue
        grade, base = np.polyfit(along[i:j], height[i:j], 1)
        if (abs(base-low) > .2 or abs(grade) > .12 or
                np.max(abs(base+grade*along[i:j]-height[i:j])) > .22):
            continue
        # Feather from the stonework to the first clear lower sample.
        inner, outer = .9, offsets[-1]
        ends = [i, j-1]
        pts = line[ends] - normal * ((inner+outer)/2)
        width = outer - inner
        path = s.LineString(pts)
        if (not area.covers(path.buffer(width/2+.1, cap_style='flat')) or
                s.dwithin(path, avoid, width/2+.1)):
            continue
        return dict(w=width, pts=np.column_stack([pts, base+grade*along[ends]]).tolist(),
                    feather=.4, bounds=list(area.bounds))


def lower_returns(run, wall, surface, ground, photo, avoid, area, paving):
    """Blend the foot independently where the wall meets a sloping bank."""
    distance = np.r_[0, np.cumsum(np.linalg.norm(np.diff(run[:, :2], axis=0), axis=1))]
    blend = np.array([p['shelf'] for p in wall])
    paths = []
    for end in (0, -1):
        low = run[end, 4]
        gap = surface[end] - low
        if wall[end]['foot'] <= 2.65 or gap < .5:
            continue
        # An exposed flat foot should come right up to the face. Only
        # lengthen the transition if both scans see the bank rising.
        near = (run[end, :2] - run[end, 2:4])[None, :]
        if not (ground(*near.T)[0] > low+.35 and photo(*near.T)[0] > low+.35):
            continue
        blend = np.minimum(blend, abs(distance-distance[end]) / (2*gap))
        if gap >= 1.2:
            path = lower_approach(run if end == 0 else run[::-1], ground, photo, avoid, area, paving)
            if path:
                paths.append(path)
    for p, weight in zip(wall, blend):
        if weight < p['shelf']:
            p['lowerBlend'] = round(float(weight), 5)
    return paths


def transition(run, current, avoid, inside=None):
    """Reject an isolated ledge whose ends would leave a new step on the rim."""
    high = run[:, 5]
    distance = np.r_[0, np.cumsum(np.linalg.norm(np.diff(run[:, :2], axis=0), axis=1))]
    gap = abs(high - current)
    ends = gap[[0, -1]]
    if inside is not None:
        # A return can look continuous by the railing and still cut a
        # large step across the outside wheel of a wheelchair or pram.
        ends = np.maximum(ends, abs(inside - high)[[0, -1]])
    fade = np.maximum(.82, ends * 2.7)
    if np.max(ends) > .85 or fade.sum() > distance[-1]:
        return None
    weight = np.minimum(1, np.minimum(distance / fade[0], (distance[-1] - distance) / fade[-1]))
    forecast = current + weight**2 * (3 - 2*weight) * (high - current)

    def peak(profile):
        return np.max(abs(np.diff(profile)) / np.maximum(.05, np.diff(distance)))

    if peak(forecast) > max(.7, peak(current) * .7) or np.max(abs(high-forecast)) > max(.58, np.max(gap)*.72):
        return None
    # Carry the foot past the old slope to the measured lower bench.
    # Leave space for the original surface to meet nearby roads or water.
    foot = foot_clearance(run[:, :2], avoid)
    return [dict(x=x, y=y, lo=low, hi=top, shelf=round(float(w), 5), foot=round(float(d), 3),
                 back=np.round([x + BACK*nx, y + BACK*ny], 4).tolist())
            for (x, y, nx, ny, low, top), w, d in zip(run, weight, foot)]


def fit_quays(m, tiles, region, ground, photo, out):
    """Run after the surface files exist, before sampling the stair landings."""
    @lru_cache(maxsize=24)
    def local(key):
        return masks(tiles[key])

    @lru_cache(maxsize=24)
    def constraints(keys):
        if len(keys) == 1:
            return local(keys[0])
        return tuple(s.union_all(group) for group in zip(*(local(k) for k in keys)))

    lines = shore_lines(m, tiles, region)
    pieces = defaultdict(list)
    for key, run in candidates(m, tiles, region, ground, constraints, lines, photo):
        pieces[key].append(run)
    # Measure the missing height across a verified gap as well. If a
    # terrace ends at the joint, neither fragment on its own sees it.
    proposed = [(key, run) for key, parts in sorted(pieces.items())
                for run in joined(parts, ground, constraints(key), photo)]
    if not proposed:
        return {}
    # A shorter parallel survey can stop just before the tile boundary.
    # Prefer the uninterrupted trace if both describe the same drop.
    proposed.sort(key=lambda pair: -len(pair[1]))

    selected = defaultdict(list)
    probes = [run[:, :2] + run[:, 2:4] for _, run in proposed]
    for (key, run), current in zip(proposed, surface_heights(out, probes), strict=True):
        # The survey must find a sustained missing lip a metre inland.
        if not any(j-i >= 3 for i, j in intervals(run[:, 5] - current > .46)):
            continue
        selected[key].append(run)
    walls = s.STRtree(lines['wall edge'] + lines['wall'])
    combined = [(key, wall_face(run, walls, ground, photo, constraints(key)[1])) for key, parts in selected.items()
                for run in joined(parts, ground, constraints(key))]
    combined.sort(key=lambda pair: -len(pair[1]))
    changes, held = defaultdict(list), defaultdict(list)
    paths = [run[:, :2] + offset*run[:, 2:4] for _, run in combined for offset in (1., 1.8, 3., -1.)]
    samples = iter(surface_heights(out, paths))
    for keys, run in combined:
        current, inside, outer, lower = islice(samples, 4)
        axis = s.LineString(run[:, :2])
        if any(other.distance(axis) < 1.9 for k in keys for other in held[k]):
            continue
        paving, avoid = constraints(keys)
        wall = transition(run, current, avoid, inside)
        if not wall:
            continue
        area = s.union_all([s.box(*tiles[k]['box']) for k in keys]).intersection(region)
        approaches = []
        if photo is not None:
            path = lower_paving([tiles[k] for k in keys])
            foot = foot_width(run, ground, photo, path, avoid, area)
            for p, width in zip(wall, foot):
                p['foot'] = round(float(width), 3)
            approaches = lower_returns(run, wall, lower, ground, photo, avoid, area, path)
        back = inland_width(run, outer, ground, paving, avoid, area)
        if back is not None:
            for p, q in zip(wall, back):
                p['back'] = q.round(4).tolist()
        # Both tiles sample the same stations. Clip only the polygon cut
        # so the tile edge never becomes another visible or solid face.
        footprint = s.Polygon(np.vstack([run[:, :2], [p['back'] for p in reversed(wall)]]))
        if not footprint.is_valid:
            continue
        for key in keys:
            # A rejected long trace must not suppress a shorter one
            # with two sound returns at the same place.
            held[key].append(axis)
            local_wall = wall
            if len(keys) > 1:
                cut = rings(footprint.intersection(s.box(*tiles[key]['box'])))
                local_wall = [dict(wall[0], cut=cut), *wall[1:]]
            tiles[key].setdefault('corridorWalls', []).append(local_wall)
            if approaches:
                tiles[key].setdefault('quayWalks', []).extend(approaches)
            changes.setdefault(key, [])  # also write neighbours with just a shared section
        changes[m.tile_of(*run[len(run)//2, :2])].append(wall)
    return changes


def stair_return(wall, fit):
    """Continue a wall along the measured upper side of an ascending flight."""
    end = wall[-1]
    tip = np.array([end['x'], end['y']])
    start = np.array([fit['x'], fit['y']])
    axis = np.array([fit['dx'], fit['dy']])
    normal = axis[::-1]*[-1, 1]
    gap = (start-tip) @ axis
    # paved_sides checks just two metres beyond the low landing. Never
    # extrapolate beyond that survey or across the foot of the stairs.
    if not .1 < gap <= 2 or abs(end['lo']-fit['low']) > .6:
        return
    forward = tip - [wall[-2]['x'], wall[-2]['y']]
    back = end['back']-tip
    if forward @ axis < .96*np.linalg.norm(forward):
        return
    i = int(back @ normal > 0)
    inward = normal*(2*i-1)
    width = fit['sideWidths'][i]
    if not width or back @ inward < .96*np.linalg.norm(back):
        return
    d, low = np.array(fit['profile']).T
    edge = np.array(fit['edges'])[:, i]
    high = np.array(fit['sides'][i])
    offset = (tip-start) @ inward - edge[0]*(2*i-1)
    # The wall must meet the side masonry, with the same pavement at
    # the top. A lower walk or a separate wall gets its own end blend.
    if (not .24 <= offset <= .6 or abs(end['hi']-high[0]) > .25 or
            abs(high[-1]-low[-1]) > .25 or np.any(low-high > .1)):
        return
    lead = np.linspace(-gap, 0, int(np.ceil(gap/.45))+1)[1:-1]
    sections = np.r_[lead, d]
    xy = start + sections[:, None]*axis + np.interp(sections, d, edge)[:, None]*normal + offset*inward
    base = np.interp(sections, np.r_[-gap, d], np.r_[end['lo'], low])
    top = np.interp(sections, np.r_[-gap, d], np.r_[end['hi'], high])
    # Taper the width to stay on the confirmed paving. Once at the
    # first tread only the flight owns the lower side of the cut.
    blend = np.maximum(0., -sections/gap)
    depth = width-offset
    rear = xy + (depth + (np.linalg.norm(back)-depth)*blend[:, None])*inward
    shelf = np.clip((d[-1]-sections)/.95, 0., 1.)
    addition = [dict(x=x, y=y, back=q.round(4).tolist(), lo=a, hi=b, foot=1.,
                     shelf=round(h, 5), lowerBlend=round(w, 5))
                for (x, y), q, a, b, h, w in zip(xy, rear, base, top, shelf, blend)]
    return i, addition


def join_stair_walls(tiles, walls, region):
    """Join only unambiguous single-tile cuts after both landings have been checked."""
    for key, runs in walls.items():
        tile = tiles[key]
        for wall in runs:
            # A shared cut has separate clipped polygons in the tiles.
            if not any(w is wall for w in tile['corridorWalls']):
                continue
            for step in (1, -1):
                ordered = wall[::step]
                matches = [(f, match) for f in tile.get('stairFits', []) if f.get('sideWidths')
                           and (match := stair_return(ordered, f))]
                if len(matches) != 1:
                    continue
                fit, (side, extra) = matches[0]
                full = ordered + extra
                face = [(p['x'], p['y']) for p in full]
                if not s.Polygon(face + [p['back'] for p in reversed(full)]).is_valid:
                    continue
                # The last section has zero weight. Keep the whole cut
                # inside the tile and its active surface clear of traffic,
                # other walls and other flights.
                new = ordered[-1:] + extra
                strip = s.Polygon([(p['x'], p['y']) for p in new] + [p['back'] for p in reversed(new)])
                if not (strip.is_valid and s.box(*tile['box']).contains_properly(strip)
                        and region.covers(strip)):
                    continue
                _, avoid = masks(dict(tile, corridorWalls=[w for w in tile['corridorWalls'] if w is not wall],
                                      walk=[w for w in tile.get('walk', []) if w['id'] != fit.get('path')]))
                if strip.buffer(-.25).intersects(avoid):
                    continue
                for p in reversed(ordered):
                    if p['shelf'] == 1:
                        break
                    p['shelf'] = 1.
                wall[:] = full[::step]
                fit['wallSide'] = side


def underpasses(tiles, water):
    """Ground footways crossing a waterfront bridge in a single tile."""
    for key, tile in tiles.items():
        decks = [(st['level'], polygons(st['polys'])) for st in tile.get('structures', [])
                 if st['kind'] == 'bridge']
        decks = [(k, deck) for k, deck in decks if len(water.query(deck, predicate='dwithin', distance=18))]
        if not decks:
            continue
        interior = s.box(*tile['box']).buffer(-3)
        for w in tile.get('walk', []):
            if (w['hw'] not in ('footway', 'path', 'pedestrian', 'cycleway') or len(w['pts']) < 2 or
                    w.get('level') or w.get('levels') or w.get('bridge') or w.get('tunnel')):
                continue
            axis = s.LineString(w['pts'])
            if axis.length < 11 or not axis.is_simple:
                continue
            for level, deck in decks:
                if not deck.crosses(axis):
                    continue
                for span in s.get_parts(deck.intersection(axis)):
                    if span.length < 3 or not interior.contains(span):
                        continue
                    if not len(water.query(span, predicate='dwithin', distance=18)):
                        continue
                    a, b = sorted(axis.project(s.Point(p)) for p in (span.coords[0], span.coords[-1]))
                    if a >= 5 and b <= axis.length - 5:
                        yield key, w, level, axis, a, b


def ground_obstacles(tile):
    """Keep dry approaches clear of buildings, water and traffic.

    A clipped tram track on the bridge belongs upstairs. The buffer of
    a ground approach must end at its actual last station.
    """
    deck = polygons([p for st in tile.get('structures', []) if st['kind'] == 'bridge' for p in st['polys']])
    avoid = [polygons([*tile.get('solid', []), *tile.get('areas', {}).get('water', []),
                       *tile.get('roads', {}).get('road', [])])]
    for way in (*tile.get('drive', []), *tile.get('rails', [])):
        if way.get('level') or way.get('bridge') or way.get('tunnel') or way.get('levels'):
            continue
        line = s.LineString(way['pts'])
        if way.get('kind') == 'tram':
            line = line.difference(deck)
        avoid.append(line.buffer((way.get('width') or 3) / 2, cap_style='flat'))
    return s.union_all(avoid)


def lower_obstacles(tile):
    avoid = [s.box(*tile['box']).boundary, ground_obstacles(tile)]
    for way in tile.get('walk', []):
        if (way['hw'] == 'steps' and not way.get('level') and not way.get('bridge')
                and not way.get('tunnel') and not way.get('levels')):
            avoid.append(s.LineString(way['pts']).buffer((way.get('width') or 3) / 2, cap_style='flat'))
    for flight in tile.get('flights', []):
        avoid.append(s.MultiPoint([p for t in flight['t'] for p in zip(t[1::2], t[2::2])]).convex_hull)
    return s.union_all(avoid)


def level_approaches(axis, a, b, ground, obstacles):
    """Follow a level, dry path through the shadow of a deck. Do not
    extrapolate a grade from the bridge or follow interpolated laser
    returns up its side. Stop at a change of slope or a protected surface.
    """
    first, last = max(0, a-120), min(axis.length, b+120)
    d = np.linspace(first, last, int(np.ceil((last-first)*2))+1)
    xy = s.get_coordinates(s.line_interpolate_point(axis, d))
    normal = np.gradient(xy, axis=0)[:, ::-1] * [1, -1]
    normal /= np.maximum(.001, np.linalg.norm(normal, axis=1)[:, None])
    probes = xy[:, None] + normal[:, None] * np.array([-.65, 0, .65])[None, :, None]
    z = ground(*probes.reshape(-1, 2).T).reshape(len(xy), 3)
    y = np.median(z, axis=1)
    approaches = ((d > a-5) & (d < a-2)) | ((d > b+2) & (d < b+5))
    target = float(np.median(y[approaches]))
    if not np.isfinite(target) or not np.ptp(y[approaches]) < .42:
        return None
    gap = s.distance(s.points(xy), obstacles)
    narrow = np.min(gap[(d >= a-2) & (d <= b+2)])
    if narrow < 1.38:
        return None
    valid = (abs(y-target) < .32) & (np.ptp(z, axis=1) < .64) & (gap > min(2.42, narrow-.02))
    lower = np.flatnonzero((d < a-2) & ~valid)
    upper = np.flatnonzero((d > b+2) & ~valid)
    start = lower[-1]+1 if len(lower) else 0
    stop = upper[0] if len(upper) else len(d)
    if d[start] > a-4 or d[stop-1] < b+4:
        return None
    return xy[start:stop], d[start:stop], gap[start:stop], target


def fit_underpasses(tiles, region, ground, out):
    """Lower only the ground where the game actually pinches off a path."""
    from terrain_bridge_stairs import deck_contacts

    water = s.STRtree([s.Polygon(p[0], p[1:]) for t in tiles.values()
                       for p in t.get('areas', {}).get('water', [])])

    @lru_cache(maxsize=8)
    def obstacles(key):
        return lower_obstacles(tiles[key])

    options, probes = [], []
    for key, way, level, axis, a, b in underpasses(tiles, water):
        profile = level_approaches(axis, a, b, ground, obstacles(key))
        if profile is None:
            continue
        point = axis.interpolate((a + b) / 2).coords[0]
        if not region.contains(s.LineString(profile[0]).buffer(2.5)):
            continue
        probes.append([point, point, level])
        options.append((key, way, a, b, profile))
    if not options:
        return {}
    levels = deck_contacts(out, probes)
    paths = surface_heights(out, [profile[0] for *_, profile in options])
    changes = defaultdict(list)
    for (key, way, a, b, (xy, d, gap, target)), (_, _, deck), old in zip(options, levels, paths, strict=True):
        # If both approaches meet the deck, the walk belongs on top.
        if (deck is None or deck - target < 2.5 or
                np.max(old[(d >= a) & (d <= b)]) < target + 2.2):
            continue
        agree = abs(old - target) < .26
        before = np.flatnonzero((d < a-3) & agree)
        after = np.flatnonzero((d > b+3) & agree)
        if not len(before) or not len(after):
            continue
        i, k = before[0], after[-1]
        axis = s.LineString(xy[i:k+1]).simplify(.08)
        half = min(2.35, float(gap[i:k+1].min()) - .12, (way.get('width') or 3)*.5 + .85)
        if half < 1.15 or obstacles(key).distance(axis) < half + .05:
            continue
        tile = tiles[key]
        pts = [[x, y, target] for x, y in axis.coords]
        tile.setdefault('quayWalks', []).append(dict(w=2*half, pts=pts, feather=min(1., half-.68),
                                                       bounds=tile['box']))
        changes[key].append(dict(way=way['id'], height=target, deck=deck, length=axis.length))
    return changes
