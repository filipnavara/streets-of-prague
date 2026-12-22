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
from scipy.ndimage import gaussian_filter1d, median_filter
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


def sections(line):
    n = int(np.ceil(line.length / .45))
    stations = s.line_interpolate_point(line, np.linspace(0, line.length, n+1))
    xyz = s.get_coordinates(stations, include_z=True)
    xy, z = xyz[:, :2], xyz[:, 2]
    tangent = np.gradient(xy, axis=0)
    normal = tangent[:, ::-1] * [-1, 1] / np.maximum(.001, np.linalg.norm(tangent, axis=1)[:, None])
    return xy, normal, z


def measured_edges(line, ground, photo=None):
    """Two sustained benches with a clear fall at the measured crest."""
    xy, normal, z = sections(line)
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


def paired_face(line, survey, ground, photo, bounds):
    """A second long edge behind the face fixes the position of thick masonry.

    The outer survey may follow the plinth or the top of a stone parapet.
    Take both walking heights from the ground, independently of that line.
    Require dry paving, visible in the photo mesh, on both levels.
    """
    xy, normal, z = sections(line)
    cross = np.array([-2.25, -2., -1.75, -1.5, -1.25, -1., -.75, 1., 1.25, 1.5, 1.75])

    def heights(read):
        points = xy[:, None] + normal[:, None]*cross[None, :, None]
        return read(*points.reshape(-1, 2).T).reshape(len(xy), -1)

    sides = ground(*(xy+1.6*normal).T)-ground(*(xy-1.6*normal).T)
    if np.count_nonzero(abs(sides) > .9) < 10:
        return
    if np.median(sides) < 0:
        normal *= -1
    cuts = s.linestrings(xy[:, None] + normal[:, None]*np.array([.12, 1.15])[None, :, None])
    i, j = survey.query(cuts, predicate='intersects')
    if len(i) < 12:
        return
    distance = np.full(len(xy), np.inf)
    np.minimum.at(distance, i, s.distance(s.points(xy[i]), s.intersection(cuts[i], survey.geometries[j])))
    paired = np.isfinite(distance)
    if np.count_nonzero(paired) < 12:
        return
    paving, path, avoid = bounds()
    # Reserve room for a narrow upper pavement beside another stair.
    # The complete swept strip is also checked after the end blends.
    free = (s.intersects_xy(paving, *(xy+normal).T) &
            s.intersects_xy(path, *(xy-1.75*normal).T) &
            ~s.intersects(s.linestrings(np.stack([xy-1.5*normal, xy+normal], axis=1)), avoid))
    if np.count_nonzero(free & paired) < 12:
        return
    bare, view = heights(ground), heights(photo)
    high = np.median(bare[:, -3:], axis=1)
    low = np.median(bare[:, :4], axis=1)
    rise = high-low
    flat = (abs(bare[:, -3:]-high[:, None]) < .24).sum(axis=1) >= 2
    valid = (paired & flat & (rise > .42) & (np.ptp(bare[:, :4], axis=1) < .38) &
             (bare[:, 5] < low+.65) & (z < high+1.4) & (z > low-.38))
    visible = (((abs(view[:, -3:]-high[:, None]) < .38).sum(axis=1) >= 2) &
               ((abs(view[:, :5]-low[:, None]) < .38).sum(axis=1) >= 2))
    cliff = (paired & visible & (rise > .85) & (bare[:, 6] < low+.65) &
             (bare[:, 7]-bare[:, 6] > .42*rise) & (view[:, 7]-view[:, 6] > .56*rise))
    # A post or a mixed return near a short slope can interrupt one
    # survey. Do not bridge a passage, missing paving or a second level.
    for i, j in intervals(~valid):
        if i == 0 or j == len(xy) or j-i > 10:
            continue
        if not ((rise[i:j] > .45) & (bare[i:j, -1] > low[i:j]+.4) & (bare[i:j, 6] < high[i:j]-.4)).all():
            continue
        if all(np.max(abs(h[i-1:j+1]-np.linspace(h[i-1], h[j], j-i+2))) < .52 for h in (high, low)):
            valid[i:j] = True
    for i, j in intervals(free & valid):
        if j-i < 23 or cliff[i:j].mean() < .56:
            continue
        seen = np.flatnonzero(cliff[i:j])
        widths = distance[i:j][paired[i:j]]
        if (np.max(np.diff(np.r_[0, seen, j-i])) > 32 or
                np.ptp(np.percentile(widths, [5, 95])) > .24):
            continue
        lo, hi = [gaussian_filter1d(median_filter(h[i:j], size=3), 1.25) for h in (low, high)]
        if max(np.max(abs(np.diff(y))) for y in (lo, hi)) <= .16:
            yield np.column_stack([xy[i:j], normal[i:j], lo, hi])


def masks(tile, prefer_paving=False):
    roads = tile.get('roads', {})
    paving = polygons([p for k in ('pavement', 'pavement_asphalt', 'path') for p in roads.get(k, [])])
    protect = polygons([*(p for st in tile.get('structures', []) for p in st['polys']),
                        *tile.get('solid', []), *tile.get('areas', {}).get('water', []),
                        *(p for k in ('bridge', 'trambed') for p in roads.get(k, []))])
    road = polygons(roads.get('road', []))
    if prefer_paving:
        # A painted area can overlap a mapped footpath. The swept lane
        # polygons below always protect traffic, including at a crossing.
        road = road.difference(paving)
    paths = [*tile.get('drive', []), *(w for w in tile.get('walk', []) if w['hw'] == 'steps')]
    strips = [s.LineString(w['pts']).buffer((w.get('width') or 3) / 2) for w in paths]
    rails = [s.LineString(w['pts']).buffer(1.7) for w in tile.get('rails', []) if w.get('pts')]
    flights = [s.MultiPoint([p for t in fl['t'] for p in zip(t[1::2], t[2::2])]).convex_hull
               for fl in tile.get('flights', [])]
    walls = [s.LineString([(w['x'], w['y']) for w in run]) for run in tile.get('corridorWalls', [])]
    return paving, s.union_all([protect, road, *strips, *rails, *flights, *walls])


def free_band(xy, normal, avoid):
    if avoid.is_empty:
        return np.ones(len(xy), dtype=bool)
    band = xy[:, None] + normal[:, None] * np.arange(FREE_BAND[0], FREE_BAND[1] + .01, .2)[None, :, None]
    return ~s.intersects_xy(avoid, *band.reshape(-1, 2).T).reshape(len(xy), -1).any(axis=1)


def continuous_rail(clear, xy, normal, low, high, photo, obstacles):
    """Keep the middle of a measured cliff where road and footpath paint overlap."""
    for i, j in intervals(~clear):
        if i == 0 or j == len(clear) or np.linalg.norm(xy[j]-xy[i-1]) > 5:
            continue
        edge = xy[i:j]
        top, bottom = (photo(*(edge + d*normal[i:j]).T) for d in (1., -1.7))
        if not ((abs(top-high[i:j]) < .35) & (abs(bottom-low[i:j]) < .35)).all():
            continue
        # Require a clear swept strip, not merely a gap between probes.
        a = slice(i-1, j+1)
        toe, back = (xy[a]+d*normal[a] for d in FREE_BAND)
        strip = s.Polygon(np.vstack([toe, back[::-1]]))
        if strip.is_valid and not strip.intersects(obstacles()):
            clear[i:j] = True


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
                clear = free_band(xy, normal, avoid)
                if kind == 'railing' and photo is not None and not clear.all():
                    continuous_rail(clear, xy, normal, low, high, photo, lambda: constraints(key, True)[1])
                for a, b in intervals(clear):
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


def missing_face(run, samples, ground, photo):
    """Check the two walks and the face between them independently.

    The metre-inland test finds a collapsed crest. It misses a whole
    category of walls where both walks are intact but the triangulation
    has connected them with a steep slope. Require a long, visible drop
    in both surveys before replacing that slope with a vertical cut.
    """
    inside, toe, upper, lower = samples
    xy, normal, low, high = run[:, :2], run[:, 2:4], run[:, 4], run[:, 5]
    if any(j-i >= 3 for i, j in intervals(high - inside > .46)):
        return True
    rise = high - low
    slope = ((rise > .8) & (upper - lower < .6*rise) &
             (abs(inside - high) < .48) & (abs(toe - low) < .55))
    if photo is None or not any(j-i >= 6 for i, j in intervals(slope)):
        return False
    probes = xy[:, None] + normal[:, None] * np.array([-.7, .7, -1.])[None, :, None]

    def steep(sample, fraction, tolerance):
        foot, top, path = sample(*probes.reshape(-1, 2).T).reshape(-1, 3).T
        return top, ((top - foot > fraction * rise) & (abs(top - high) < tolerance) &
                     (abs(path - low) < tolerance))

    earth, cliff = steep(ground, .55, .55)
    view, visible = steep(photo, .65, .45)
    confirmed = slope & cliff & visible
    # Each source can be within tolerance of the fitted height on
    # opposite sides of it, e.g. a sloping verge beneath a canopy.
    # Require direct agreement at the crest before raising a wall.
    paired = confirmed & (abs(earth-view) < .45)
    return paired.mean() >= .28 and any(j-i >= 6 for i, j in intervals(confirmed))


def pier_across_gap(gap, ground, photo):
    """A stone pier can interrupt a railing and rise above the upper walk."""
    xy, normal, low, high = gap[:, :2], gap[:, 2:4], gap[:, 4], gap[:, 5]
    if photo is None or np.any(high-low < 1.):
        return False
    # Read behind the masonry, outside the mixed returns along its face.
    # Both benches must run through every section. In the photo mesh the
    # crown may be raised, but the path must not descend through it.
    offsets = np.array([-2.8, -2.25, -1.7, -.35, 0., .35, .7, 1., 1.4, 1.8])
    points = xy[:, None] + normal[:, None] * offsets[None, :, None]
    z, view = (read(*points.reshape(-1, 2).T).reshape(len(gap), -1) for read in (ground, photo))
    crest = view[:, 3:]-high[:, None]
    return (np.isfinite(z+view).all() and (abs(z[:, :3]-low[:, None]) < .34).all()
            and (abs(z[:, -2:]-high[:, None]) < .34).all()
            and ((abs(view[:, :3]-low[:, None]) < .45).sum(axis=1) >= 2).all()
            and (crest[:, 3:] >= -.45).all()
            and ((crest >= -.45) & (crest < 1.)).any(axis=1).all())


def connect(a, b, ground, paving, avoid, photo=None, *, piers=False):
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
    clear = ((abs(upper - high) < .34) & (abs(lower - low) < .34)).all()
    if clear and photo is not None:
        # An opening in the railing can be real access to the water.
        # Require a second survey to see uninterrupted paving at both
        # elevations before filling a gap between otherwise sound walls.
        top = photo(*(xy + normal).T)
        bottom = photo(*(xy - 2.25 * normal).T)
        clear = ((abs(top - high) < .45) & (abs(bottom - low) < .45)).all()
    if not clear and not (piers and pier_across_gap(gap, ground, photo)):
        return None
    run = np.vstack([a, gap, b])
    back = run[:, :2] + BACK * run[:, 2:4]
    if s.Polygon(np.vstack([run[:, :2], back[::-1]])).is_valid:
        return run


def joined(parts, ground, constraints, photo=None, *, piers=False):
    runs = []
    for line in parts:
        for i, other in enumerate(runs):
            link = next((v for a in (line, line[::-1]) for b in (other, other[::-1])
                         if (v := connect(a, b, ground, *constraints, photo, piers=piers)) is not None), None)
            if link is not None:
                runs[i] = link
                break
        else:
            runs.append(line)
    # The last piece may connect two earlier runs. A pier is considered
    # only between independently selected walls.
    if piers and 1 < len(runs) < len(parts):
        return joined(runs, ground, constraints, photo, piers=True)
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


def paired_strip(run, wall, avoid, area):
    """Stop before a neighbouring lane or steps on either side of the face."""
    xy, normal = run[:, :2], run[:, 2:4]
    widths = np.array([np.linalg.norm(p['back']-pt) for p, pt in zip(wall, xy)])
    depths = np.array([p['foot'] for p in wall])
    spacing = np.linalg.norm(np.diff(xy, axis=0), axis=1)
    segments = s.linestrings(np.stack([xy[:-1], xy[1:]], axis=1))
    for sign, extent in ((1, widths), (-1, depths)):
        # Inside a bend, adjacent normals meet at the local radius of
        # curvature. Finish the blend before either reaches that point.
        tangent = np.diff(xy, axis=0)/spacing[:, None]
        converge = -sign*np.sum(np.diff(normal, axis=0)*tangent, axis=1)
        limit = .86*spacing/np.maximum(.001, converge)
        extent[:-1] = np.minimum(extent[:-1], limit)
        extent[1:] = np.minimum(extent[1:], limit)
        edge = xy+sign*extent[:, None]*normal
        strips = s.polygons(np.stack([xy[:-1], xy[1:], edge[1:], edge[:-1]], axis=1))
        if not s.is_valid(strips).all():
            return False
        hits = np.flatnonzero(s.intersects(strips, avoid))
        if len(hits):
            # A corner can lie between two clear normal probes. Shorten
            # both ends of the segment to the nearest part of the obstacle.
            stop = s.distance(segments[hits], s.intersection(strips[hits], avoid))-.06
            np.minimum.at(extent, hits, stop)
            np.minimum.at(extent, hits+1, stop)
        if np.min(extent) < .9:
            return False
        for w, ds in ((extent, spacing), (extent[::-1], spacing[::-1])):
            for i, step in enumerate(ds):
                w[i+1] = min(w[i+1], w[i]+step)
    back = xy+normal*widths[:, None]
    strip = s.Polygon(np.vstack([xy-normal*depths[:, None], back[::-1]]))
    if not strip.is_valid or strip.intersects(avoid) or not area.covers(strip):
        return False
    for p, q, d in zip(wall, back, depths):
        p['back'] = q.round(4).tolist()
        p['foot'] = round(float(d), 3)
    return True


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


def terrace_offsets(run, edges):
    """Distance inland to the existing high edge of a thick surveyed wall."""
    xy, normal = run[:, :2], run[:, 2:4]
    cross = s.linestrings(xy[:, None] + normal[:, None]*np.array([-.025, 1.35])[None, :, None])
    i, j = edges.query(cross, predicate='intersects')
    offset = np.full(len(run), np.inf)
    if len(i):
        hits = s.intersection(cross[i], edges.geometries[j])
        np.minimum.at(offset, i, s.distance(s.points(xy[i]), hits))
    return offset


def existing_crest(run, offset, samples, avoid=None):
    """Keep good masonry, even if the survey at the toe is further out.

    Confirm a sharp step and two usable floors on either side of the
    old terrace. Ease the new plan position into that exact edge, never
    taper a three-metre wall to zero where the pavement continues.
    """
    a, b, c, d = samples
    low, high = run[:, 4], run[:, 5]
    good = (np.isfinite(offset) & (offset > .25) & (abs(a-low) < .4) & (abs(b-low) < .35) &
            (abs(c-high) < .35) & (abs(d-high) < .4) & (c-b > .65*(high-low)))
    if good.all():
        return None
    first, last = np.flatnonzero(~good)[[0, -1]]
    left, right = 0, len(run)-1
    result = run.copy()
    for sign, start, end in [(1, last+1, right), (-1, first-1, left)]:
        if sign*(end-start) < 1:
            continue
        indices = np.arange(start, end+sign, sign)
        xy = run[indices, :2]
        dist = np.r_[0., np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
        # Require enough overlap for the full bend and some clean wall
        # beyond the join. Keep short returns and stair throats intact.
        if dist[-1] < 7:
            continue
        choices = np.flatnonzero((dist >= 5.5) & (dist <= dist[-1]-1))
        if avoid is not None and not avoid.is_empty:
            # The old crest may be right beside a parallel wall or road.
            # Join on a wide enough section for paired_strip's 90 cm of
            # pavement and 6 cm clearance, keeping the original setback.
            targets = indices[choices]
            pts = run[targets, :2]+run[targets, 2:4]*offset[targets, None]
            choices = choices[s.distance(s.points(pts), avoid) >= .96]
        if not len(choices):
            continue
        stop = choices[0]
        active = indices[:stop+1]
        w = np.clip(1-(dist[stop]-dist[:stop+1])/3.6, 0, 1)
        result[active, :2] += run[active, 2:4]*(w*w*(3-2*w)*offset[active])[:, None]
        if sign == 1:
            right = active[-1]
        else:
            left = active[-1]
    # Counts of the original intervals kept at either end.
    return result[left:right+1], left, len(run)-1-right


def retained_crest(tiles, keys, run, offset, changes):
    """Mark the confirmed original edge for the same coping and collision.

    Follow the crest itself, not the survey at the toe. This mask selects
    existing wall panels without cutting a new terrace in the ground.
    """
    line = s.LineString(run[:, :2] + offset[:, None]*run[:, 2:4]).simplify(.035)
    if line.length < 1:
        return
    strip = line.buffer(.15, cap_style='flat', join_style='mitre')
    for key in keys:
        part = strip.intersection(s.box(*tiles[key]['box']))
        if not part.area:
            continue
        for terrace in tiles[key].get('terraces', []):
            if 'h' not in terrace and polygons(terrace['polys']).boundary.intersects(part):
                terrace.setdefault('quayCrests', []).extend(rings(part))
                changes.setdefault(key, [])
                break  # Both sides of a shared edge read the same mask.


def split_crest(tile, point):
    """Make a surveyed join a shared vertex of the existing step.

    The face is cut by the ground triangles but guards and collision
    subdivide each original segment independently. Both sides of the
    old terrace must end a segment exactly at the new wall, too.
    """
    x, y = point
    for terrace in tile.get('terraces', []):
        if 'h' in terrace:
            continue
        for polygon in terrace['polys']:
            for ring in polygon:
                for i in reversed(range(len(ring))):
                    (a, b), (u, v) = ring[i-1], ring[i]
                    dx, dy = u-a, v-b
                    along = (x-a)*dx + (y-b)*dy
                    length = np.hypot(dx, dy)
                    if (1e-6*length < along < (length-1e-6)*length and
                            abs((x-a)*dy - (y-b)*dx) < 1e-6*length):
                        ring.insert(i, [float(x), float(y)])


def fit_quays(m, tiles, region, ground, photo, out, *, lines=None):
    """Run after the surface files exist, before sampling the stair landings."""
    @lru_cache(maxsize=24)
    def local(key, prefer_paving):
        return masks(tiles[key], prefer_paving)

    @lru_cache(maxsize=24)
    def constraints(keys, prefer_paving=False):
        if len(keys) == 1:
            return local(keys[0], prefer_paving)
        return tuple(s.union_all(group) for group in zip(*(local(k, prefer_paving) for k in keys)))

    if lines is None:
        lines = shore_lines(m, tiles, region)
    pieces = defaultdict(list)
    for key, run in candidates(m, tiles, region, ground, constraints, lines, photo):
        pieces[key].append(run)
    # Measure the missing height across a verified gap as well. If a
    # terrace ends at the joint, neither fragment on its own sees it.
    proposed = [(key, run) for key, parts in sorted(pieces.items())
                for run in joined(parts, ground, constraints(key), photo)]
    @lru_cache(maxsize=24)
    def paths_below(keys):
        return lower_paving([tiles[k] for k in keys])

    def pair_bounds(keys):
        paving, avoid = constraints(keys, True)
        return paving, paths_below(keys), avoid

    walls = s.STRtree(lines['wall edge'] + lines['wall'])
    paired = []
    if photo is not None:
        survey = s.STRtree([*walls.geometries, *lines['railing']])
        for kind in ('wall', 'wall edge'):
            for line in traces(lines[kind]):
                if line.length < 10:
                    continue
                key = wall_tiles(m, tiles, s.get_coordinates(line))
                if not key or not region.contains(line.buffer(BACK+.1)):
                    continue
                for run in paired_face(line, survey, ground, photo, lambda: pair_bounds(key)):
                    paired.append((key, run))
    if not proposed and not paired:
        return {}
    # A shorter parallel survey can stop just before the tile boundary.
    # Prefer the uninterrupted trace if both describe the same drop.
    proposed.sort(key=lambda pair: -len(pair[1]))

    selected = defaultdict(list)
    probes = [run[:, :2] + offset*run[:, 2:4] for _, run in proposed+paired for offset in (1., -1.7, .2, -.2)]
    samples = iter(surface_heights(out, probes))
    for key, run in proposed:
        if missing_face(run, islice(samples, 4), ground, photo):
            selected[key].append(run)
    combined = []
    for key, run in paired:
        top, toe, upper, lower = islice(samples, 4)
        high, low = run[:, 5], run[:, 4]
        # Leave water edges and false plinths alone. Both returns must
        # already meet a dry path, even where the middle has collapsed.
        bad = ((upper-lower < .6*(high-low)) | (abs(toe-low) > .35) | (abs(top-high) > .35))
        if np.max(abs(toe-low)[[0, -1]]) < .45 and any(b-a >= 6 for a, b in intervals(bad)):
            combined.append((key, run, True))
    for key, parts in selected.items():
        bounds = constraints(key)
        runs = joined(parts, ground, bounds)
        if photo is not None and len(runs) > 1:
            runs = joined(runs, ground, bounds, photo, piers=True)
        combined.extend((key, wall_face(run, walls, ground, photo, bounds[1]), False) for run in runs)
    combined.sort(key=lambda pair: -len(pair[1]))
    @lru_cache(maxsize=24)
    def terrace_lines(keys):
        return s.STRtree([s.LineString([*r, r[0]]) for key in keys
                          for t in tiles[key].get('terraces', []) if 'h' not in t
                          for p in t['polys'] for r in p if len(r) > 2])

    # Check the original surface before changing any of the nearby walls.
    lips = []
    probes = []
    for keys, run, pair in combined:
        offset = terrace_offsets(run, terrace_lines(keys))
        if not (np.isfinite(offset[0]) or np.isfinite(offset[-1])):
            lips.append(None)
            continue
        lips.append(offset)
        base = run[:, :2] + run[:, 2:4]*np.where(np.isfinite(offset), offset, 0.)[:, None]
        probes.extend(base + d*run[:, 2:4] for d in (-.8, -.25, .25, .8))
    samples = iter(surface_heights(out, probes)) if probes else iter(())
    proposals = []
    changes, held = defaultdict(list), defaultdict(list)
    for (keys, run, pair), offset in zip(combined, lips):
        if offset is not None:
            join = existing_crest(run, offset, islice(samples, 4), constraints(keys, pair)[1])
            if not join:
                retained_crest(tiles, keys, run, offset, changes)
                continue
            replacement, head, tail = join
            if head:
                retained_crest(tiles, keys, run[:head+1], offset[:head+1], changes)
            if tail:
                retained_crest(tiles, keys, run[-tail-1:], offset[-tail-1:], changes)
            if head or tail:
                proposals.append((keys, replacement, pair, bool(head), bool(tail)))
        # If the smooth join fails a swept clearance test, the original
        # safe strip can still stand. An accepted run claims the overlap.
        proposals.append((keys, run, pair, False, False))
    paths = [run[:, :2] + offset*run[:, 2:4] for _, run, *_ in proposals for offset in (1., 1.8, 3., -1.)]
    samples = iter(surface_heights(out, paths))
    for keys, run, is_pair, start, finish in proposals:
        current, inside, outer, lower = islice(samples, 4)
        axis = s.LineString(run[:, :2])
        if any(other.distance(axis) < 1.9 for k in keys for other in held[k]):
            continue
        paving, avoid = constraints(keys, is_pair)
        wall = transition(run, current, avoid, inside)
        if not wall:
            continue
        area = s.union_all([s.box(*tiles[k]['box']) for k in keys]).intersection(region)
        approaches = []
        if photo is not None:
            path = paths_below(keys)
            foot = foot_width(run, ground, photo, path, avoid, area)
            for p, width in zip(wall, foot):
                p['foot'] = round(float(width), 3)
            approaches = lower_returns(run, wall, lower, ground, photo, avoid, area, path)
        back = inland_width(run, outer, ground, paving, avoid, area)
        if back is not None:
            for p, q in zip(wall, back):
                p['back'] = q.round(4).tolist()
        if is_pair and not paired_strip(run, wall, avoid, area):
            continue
        for join, order in [(start, 1), (finish, -1)]:
            if join:
                wall[::order][0]['joined'] = True
                for station in wall[::order]:
                    if station['shelf'] == 1:
                        break
                    station['shelf'] = 1.
        # Both tiles sample the same stations. Clip only the polygon cut
        # so the tile edge never becomes another visible or solid face.
        footprint = s.Polygon(np.vstack([run[:, :2], [p['back'] for p in reversed(wall)]]))
        if not footprint.is_valid:
            continue
        for key in keys:
            # A rejected long trace must not suppress a shorter one
            # with two sound returns at the same place.
            held[key].append(axis)
            if start:
                split_crest(tiles[key], run[0, :2])
            if finish:
                split_crest(tiles[key], run[-1, :2])
            local_wall = wall
            if len(keys) > 1:
                # The cut and height sampler must share the exact end
                # station. Rounding just the cut can move its last vertex
                # onto the lower label of the adjoining terrace.
                cut = rings(footprint.intersection(s.box(*tiles[key]['box'])), precision=None)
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
    if not fit['sides'][i] or back @ inward < .96*np.linalg.norm(back):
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
    if not fit.get('sideWidths'):
        # Two measured, level sides can meet an existing wall even
        # when there is no evidence for a wider strip of pavement.
        # Keep the sharp join under the coping without adding a cut.
        if all(side and np.ptp(side) < .1 for side in fit['sides']):
            return i, [], gap
        return
    width = fit['sideWidths'][i]
    if width <= offset:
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
    return i, addition, gap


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
                matches = [(f, match) for f in tile.get('stairFits', []) if f.get('sides')
                           and (match := stair_return(ordered, f))]
                if len(matches) != 1:
                    continue
                fit, (side, extra, gap) = matches[0]
                if not extra:
                    fit['wallSide'] = side
                    continue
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
                # The last measured wall section is still on the flat
                # promenade. Meet it before climbing to the first riser.
                # Keep the original blend if it is already shorter, meets
                # another level, or would become too steep.
                if fit.get('approaches'):
                    length, low = fit['approaches'][0]
                    if (length > gap and abs(ordered[-1]['lo']-low) < .2
                            and abs(fit['low']-low) < .30*gap):
                        fit['approaches'][0] = [round(float(gap), 4), low]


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


def ground_obstacles(tile, *, overhead=None):
    """Keep dry approaches clear of buildings, water and traffic.

    A clipped tram track on the bridge belongs upstairs. The buffer of
    a ground approach must end at its actual last station.
    """
    deck = polygons([p for st in tile.get('structures', []) if st['kind'] == 'bridge' for p in st['polys']])
    # Ground rail polylines can also include the bridge. Only remove the
    # length duplicated by a track on the identified crossing, not every
    # rail below the deck (a second railway may pass underneath it).
    carried = s.union_all([s.LineString(r['pts']).buffer(.06) for r in tile.get('bridgeTracks', [])
                           if overhead is not None and r['level'] == overhead and len(r['pts']) > 1])
    avoid = [polygons([*tile.get('solid', []), *tile.get('areas', {}).get('water', []),
                       *tile.get('roads', {}).get('road', [])])]
    for way in (*tile.get('drive', []), *tile.get('rails', [])):
        if way.get('level') or way.get('bridge') or way.get('tunnel') or way.get('levels'):
            continue
        line = s.LineString(way['pts'])
        if way.get('kind') == 'tram':
            line = line.difference(deck)
        elif way.get('kind') == 'rail' and not carried.is_empty:
            line = line.difference(carried)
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
