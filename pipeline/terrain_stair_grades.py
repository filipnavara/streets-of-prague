"""Keep a measured pedestrian climb clear of an adjoining road's shoulder.

Some mapped stairs have a good bare-earth grade but no usable tread
outline. In this case leave the underlying terrain in place. Never use
the pedestrian grade to change a lane, the roof of a passage or a deck.
"""

import json
import subprocess

import numpy as np
import shapely as s
from terrain_stair_landings import SAMPLER


def mesh_grades(overlay, base, climbs):
    result = subprocess.run(['node', str(SAMPLER), str(overlay), str(base)],
                            input=json.dumps({'climbs': [xy.tolist() for xy in climbs]}),
                            text=True, stdout=subprocess.PIPE, check=True)
    return [np.asarray(row, float) for row in json.loads(result.stdout)]


def free_radius(xy, half, nearby):
    pts = s.points(xy)
    distance = np.full(len(pts), half + .05)
    for shape in nearby:
        distance = np.minimum(distance, s.distance(pts, shape))
    return distance - .05


def stair_margin(xy, survey, grades, half, nearby, *, landing=False):
    """Require a coherent rise before road fitting, and a new conflict afterwards."""
    radius = free_radius(xy, half, nearby)
    before, after = grades.T
    clear = radius > .25
    if not clear.any() or not np.isfinite(grades).all():
        return
    error = abs(before - survey)
    if landing:
        # Follow the same low footway until it has rejoined the fitted
        # ground. Ending a mask at the last tread just moves the cliff.
        close = (abs(before - after) < .12) & (error < .35)
        ends = np.flatnonzero(np.convolve(close, np.ones(4), mode='valid') == 4)
        if not len(ends) or ends[0] == 0:
            return
        end = ends[0] + 4
        xy, survey, before, after = xy[:end], survey[:end], before[:end], after[:end]
        radius, clear, error = radius[:end], clear[:end], error[:end]
        if not clear.all() or np.max(abs(np.diff(survey))) > .15:
            return
    # A short path over a smoothed top step can have a small consistent
    # offset. Require every point there to agree, including the reconnect.
    if landing:
        if np.max(error) > .35:
            return
    elif np.max(error[clear]) > .45 or np.median(error[clear]) > .16:
        return
    # A missing lower floor, a pre-existing step or a cliff needs its
    # own reconstruction. Suppressing a shoulder alone cannot fix it.
    jump = np.abs(np.diff(before))
    if np.any((jump > .28) & clear[:-1] & clear[1:]):
        return
    worse = clear & (abs(after - survey) > error + .35)
    if not landing and not (worse[:-1] & worse[1:]).any():
        return
    # A mapped stair can start on the street centreline. Ease away from
    # that crossing along the climb, independently of its lateral width.
    weight = np.ones(len(xy))
    if np.any(radius <= 0):
        weight = np.minimum(1, s.distance(s.points(xy), s.MultiPoint(xy[radius <= 0])) / 2.5)
    runs = [np.column_stack((xy[clear], radius[clear], weight[clear]))]
    # Keep a walkable strip on both sides when the landing faces a
    # kerb head on. Each extra disc is subject to the same clearance.
    narrow = clear & (radius < .95)
    if narrow.any() and half >= .75:
        v = np.gradient(xy, axis=0)[narrow]
        n = v[:, ::-1] * [1, -1] / np.maximum(1e-6, np.linalg.norm(v, axis=1)[:, None])
        for offset in (-.4, .4):
            edge = xy[narrow] + offset * n
            width = free_radius(edge, min(.65, half - abs(offset)), nearby)
            runs.append(np.column_stack((edge, width, weight[narrow]))[width > .2])
    return np.vstack(runs).round(4).tolist()


def preserve_climbs(tiles, region, hard, ground, measure):
    """Sample each way once and share its whole margin across tile edges."""
    ways, flights = {}, []
    for tile in tiles.values():
        if not tile.get('roadGrades') and not tile.get('roadCut'):
            continue
        for w in tile.get('walk', []):
            if w['hw'] == 'steps' and len(w['pts']) > 1 and not any(
                    w.get(k) for k in ('bridge', 'level', 'levels', 'tunnel')):
                ways[w['id']] = w
        for f in tile.get('stairFits', []) + tile.get('stairHalo', []):
            x, y = f['x'], f['y']
            flights.append(s.LineString([(x, y), (x + f['length']*f['dx'], y + f['length']*f['dy'])]))
    if not ways:
        return
    fitted = s.STRtree(flights)
    jobs = []
    for way in ways.values():
        axis = s.LineString(way['pts'])
        if not 3 <= axis.length <= 80 or not region.contains(axis):
            continue
        if len(fitted.query(axis, predicate='dwithin', distance=1.5)):
            continue
        along = np.linspace(0, axis.length, 1 + int(np.ceil(axis.length * 4)))
        pts = s.line_interpolate_point(axis, along)
        xy = s.get_coordinates(pts)
        z = ground(*xy.T)
        if not np.isfinite(z).all() or abs(z[-1] - z[0]) < 1:
            continue
        rising = z * np.sign(z[-1] - z[0])
        grade = np.diff(rising) / np.diff(along)
        if np.max(np.maximum.accumulate(rising) - rising) > .14 or grade.max() > .85 or np.mean(grade) < .1:
            continue
        # A series of inscribed discs is safe also on a bend. Their
        # union cannot cross even a narrow sliver of surveyed roadway.
        half = min(1.5, (way.get('width') or 3) / 2)
        nearby = hard.geometries.take(hard.query(axis, predicate='dwithin', distance=half + .1))
        jobs.append((xy, z, half, nearby, axis, way))
    if not jobs:
        return
    owners = list(tiles.values())
    boxes = s.STRtree([s.box(*t['box']) for t in owners])

    def apply(axis, run):
        for idx in boxes.query(axis, predicate='dwithin', distance=1.5):
            owners[idx].setdefault('pathMargins', []).append(run)

    samples = measure([job[0] for job in jobs])
    ends = set()
    for (xy, z, half, nearby, axis, way), comparison in zip(jobs, samples, strict=True):
        run = stair_margin(xy, z, comparison, half, nearby)
        if not run:
            continue
        apply(axis, run)
        for key, i in [('u', 0), ('v', -1)]:
            if abs(comparison[i, 0] - comparison[i, 1]) > .12 and key in way:
                ends.add(way[key])
    if not ends:
        return
    paths = {}
    for t in owners:
        for w in t.get('walk', []):
            if w['hw'] not in ('path', 'footway', 'pedestrian', 'cycleway') or len(w['pts']) < 2:
                continue
            if any(w.get(k) for k in ('bridge', 'level', 'levels', 'tunnel')):
                continue
            for key, sign in [('u', 1), ('v', -1)]:
                if w.get(key) not in ends or (w['id'], sign) in paths:
                    continue
                line = s.LineString(w['pts'][::sign])
                if line.length < 1:
                    continue
                d = np.linspace(0, min(12, line.length), 1 + int(np.ceil(min(12, line.length)*4)))
                xy = s.get_coordinates(s.line_interpolate_point(line, d))
                if region.contains(s.LineString(xy)):
                    paths[w['id'], sign] = (xy, min(1.5, (w.get('width') or 2) / 2))
    if paths:
        samples = measure([xy for xy, _ in paths.values()])
        for (xy, half), comparison in zip(paths.values(), samples, strict=True):
            z = ground(*xy.T)
            if not np.isfinite(z).all():
                continue
            axis = s.LineString(xy)
            nearby = hard.geometries.take(hard.query(axis, predicate='dwithin', distance=half + .1))
            run = stair_margin(xy, z, comparison, half, nearby, landing=True)
            if run:
                apply(axis, run)
