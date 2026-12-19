"""Recover a ground roadway when the bare-earth model includes the bridge over it."""

from collections import defaultdict

import numpy as np
import shapely as s
from scipy.ndimage import gaussian_filter1d
from terrain_survey import survey_lines


def surface_road(edge):
    return (not edge.get('bridge') and not edge.get('tunnel') and edge['spans'] and
            all(level == 0 for _, _, level in edge['spans']))


def ground_chains(graph, include=surface_road):
    """Continue through degree-two nodes, never through an ambiguous fork or a level change."""
    incident = defaultdict(list)
    todo = set()
    for edge in graph.values():
        incident[edge['u']].append(edge)
        incident[edge['v']].append(edge)
        if include(edge):
            todo.add(edge['id'])

    def extend(node):
        while len(incident[node]) == 2:
            edge = next((e for e in incident[node] if e['id'] in todo), None)
            if edge is None:
                break
            todo.remove(edge['id'])
            forward = edge['u'] == node
            yield edge, forward
            node = edge['v' if forward else 'u']

    for key in graph:
        if key in todo:
            todo.remove(key)
            edge = graph[key]
            start = list(extend(edge['u']))
            yield [*((e, not f) for e, f in reversed(start)), (edge, True), *extend(edge['v'])]


def chain_line(chain):
    path = []
    for edge, forward in chain:
        points = edge['pts'][::1 if forward else -1]
        if not len(points) or (path and np.linalg.norm(np.subtract(path[-1], points[0])) > .02):
            return None
        path.extend(points[1:] if path else points)
    if len(path) >= 2:
        return s.LineString(path)


def spans(line, masks, approach=6):
    intervals = []
    for part in s.get_parts(line.intersection(masks)):
        if part.geom_type != 'LineString' or part.is_empty:
            continue
        a, b = sorted(line.project(s.Point(p)) for p in (part.coords[0], part.coords[-1]))
        if abs(b-a-part.length) < .05:
            intervals.append((a, b))
    # A thin gap between parallel decks cannot supply an open approach.
    merged = []
    for a, b in sorted(intervals):
        if merged and a - merged[-1][1] < 12:
            merged[-1] = merged[-1][0], b
        else:
            merged.append((a, b))
    for a, b in merged:
        if a >= approach and line.length - b >= approach and 4 <= b-a <= 160:
            yield a, b


def obscured(line, start, end, ground, deck, lattice=None):
    """Only repair a sustained hump between two compatible, clear lower approaches."""
    before, after = min(start, 6), min(line.length - end, 6)
    if min(before, after) < 4:
        return
    d = np.r_[start - np.linspace(before, 2, 5), np.linspace(start, end, 1 + int(np.ceil(end-start))),
              end + np.linspace(2, after, 5)]
    xy = s.get_coordinates(s.line_interpolate_point(line, d))
    normal = np.gradient(xy, axis=0)[:, ::-1] * [1, -1]
    normal /= np.maximum(1e-6, np.linalg.norm(normal, axis=1)[:, None])
    tracks = xy[:, None] + normal[:, None] * np.array([-.8, 0, .8])[None, :, None]
    bare = np.median(ground(*tracks.reshape(-1, 2).T).reshape(-1, 3), axis=1)
    if not np.isfinite(bare).all():
        return
    if min(before, after) < 6 or max(np.ptp(bare[:5]), np.ptp(bare[-5:])) > .7:
        # At a fork just beyond several parallel spans there may be too
        # little unobstructed road for two full sets of laser returns.
        # Use the surveyed ground only if it describes one consistent
        # lower grade through both halves, with laser support at each
        # end and a substantial run of returns on the *upper* deck.
        if lattice is None or end-start < 24:
            return
        floor = lattice(*xy.T)
        anchors = [np.median(floor[:5]), np.median(floor[-5:])]
        if abs(anchors[1]-anchors[0]) > .1 * (d[-3]-d[2]):
            return
        base = np.interp(d, [d[2], d[-3]], anchors)
        agrees = abs(floor - base) < .35
        if not (agrees.mean() >= .7 and all(a.mean() >= .6 for a in np.array_split(agrees, 2))):
            return
        if not all(np.median(abs(bare[ix] - base[ix])) < .45 for ix in (slice(5), slice(-5, None))):
            return
        top = deck(*xy.T)
        if ((top > base + 3) & (abs(top - bare) < .7))[5:-5].mean() < .3:
            return
        return d, xy, normal, base
    anchors = [np.median(bare[:5]), np.median(bare[-5:])]
    if abs(anchors[1]-anchors[0]) > .1 * (end-start+8):
        return
    base = np.interp(d, [start-4, end+4], anchors)
    # The upper lattice can extend past a slab, so require a separate
    # mapped deck above the bad observations as well as a height gap.
    clearance = deck(*xy.T) - base
    centre = slice(6, -6)
    if np.count_nonzero((clearance[centre] > 2.5) & (bare[centre] > base[centre] + 1.2)) < 3:
        return
    return d, xy, normal, base


def surveyed_profile(kerbs, d, xy, normal, base):
    """A pair of ground kerbs can retain a sag hidden by an elevated span."""
    cuts = s.linestrings(xy[:, None] + normal[:, None] * np.array([-10, 10])[None, :, None])
    i, j = kerbs.query(cuts, predicate='intersects')
    if not len(i):
        return base
    points = s.intersection(cuts[i], kerbs.geometries[j])
    sides = np.full((len(d), 2), np.nan)
    nearest = np.full_like(sides, np.inf)
    for k, point in zip(i, points):
        if point.geom_type != 'Point' or not point.has_z or abs(point.z-base[k]) > .9:
            continue
        offset = (np.array([point.x, point.y]) - xy[k]) @ normal[k]
        side = int(offset > 0)
        if 1 < abs(offset) < nearest[k, side]:
            nearest[k, side] = abs(offset)
            sides[k, side] = point.z
    good = np.abs(sides[:, 0] - sides[:, 1]) < .35
    if good.mean() < .7:
        return base
    level = np.interp(d, d[good], sides[good].mean(axis=1))
    # Keep the open-road datums. Kerb tops can be a little above asphalt.
    delta = base - level
    profile = level + np.interp(d, [d[2], d[-3]], [np.median(delta[:5]), np.median(delta[-5:])])
    profile = gaussian_filter1d(profile, 1.5)
    return profile if np.max(abs(np.diff(profile)/np.diff(d))) < .12 else base


def wall_traces(lines):
    """Find vertical faces traced at two heights, possibly in opposite directions."""
    traces = defaultdict(list)
    for kind, group in lines.items():
        for line in group:
            key = s.to_wkb(s.normalize(line), output_dimension=2)
            traces[key].append((kind, line))
    for rows in traces.values():
        if len(rows) < 2:
            continue
        rows.sort(key=lambda pair: pair[1].coords[0][2])
        (kind, foot), (_, top) = rows[0], rows[-1]
        if kind == 'kerb' and min(z for x,y,z in top.coords) - max(z for x,y,z in foot.coords) > 2.5:
            yield foot, top


def retaining_faces(pairs, xy, normal, level):
    """Use the shared trace only along a confirmed lower road.

    Equal plan coordinates alone can also mean a parapet. The lower
    observation has to follow the through road, and the high side must
    stay on the same side of that road for the length of the wall.
    """
    from terrain_quays import BACK

    if not pairs:
        return
    cuts = s.linestrings(xy[:, None] + normal[:, None] * np.array([-10, 10])[None, :, None])
    feet, tops = map(np.asarray, zip(*pairs))
    i, j = s.STRtree(feet).query(cuts, predicate='intersects')
    low, high = (s.intersection(cuts[i], lines[j]) for lines in (feet, tops))
    samples = np.full((2, len(xy), 2), np.nan)
    for k, a, b in zip(i, low, high):
        if a.geom_type != 'Point' or b.geom_type != 'Point' or abs(a.z-level[k]) > .45:
            continue
        offset = (np.array([a.x, a.y]) - xy[k]) @ normal[k]
        if abs(offset) > 1:
            samples[int(offset > 0), k] = offset, b.z
    for side in samples:
        valid = np.flatnonzero(np.isfinite(side[:, 0]))
        for ix in np.split(valid, np.flatnonzero(np.diff(valid) > 1) + 1):
            if len(ix) < 6:
                continue
            offsets, top = side[ix].T
            if np.max(abs(np.diff(offsets))) > .5 or np.max(abs(np.diff(top))) > .25:
                continue
            back = normal[ix] * np.sign(offsets[0])
            face = xy[ix] + normal[ix] * offsets[:, None]
            weight = np.minimum(1, np.minimum(np.arange(len(ix)), np.arange(len(ix))[::-1]) / 1.5)
            run = [dict(x=x, y=y, lo=lo, hi=hi, shelf=w, foot=1., back=out.tolist())
                   for (x,y), lo, hi, w, out in zip(face, level[ix], top, weight, face+BACK*back)]
            yield run if offsets[0] < 0 else run[::-1]


def covered_profiles(m, graph, masks, ground):
    """Index corrections by distance along the original, directed graph edges."""
    pending = []
    near = {k for k, hit in zip(graph, s.intersects(masks, [e['axis'] for e in graph.values()])) if hit}
    for chain in ground_chains(graph):
        if not any(e['id'] in near for e, _ in chain):
            continue
        line = chain_line(chain)
        if line is not None:
            for a, b in spans(line, masks, approach=4):
                profile = obscured(line, a, b, ground, lambda x, y: m.heights(x, y, top=True), m.heights)
                if profile is not None:
                    pending.append((chain, profile))
    result = defaultdict(list)
    if not pending:
        return result
    paths = [s.LineString(profile[1]) for _, profile in pending]
    lines = survey_lines(m, paths, {'010000030402': 'kerb'}, 10, raised='deck')
    kerbs = s.STRtree(lines['kerb'])
    pairs = list(wall_traces(lines))
    for chain, (d, xy, normal, base) in pending:
        heights = surveyed_profile(kerbs, d, xy, normal, base)
        faces = list(retaining_faces(pairs, xy, normal, heights))
        if faces:
            chain[0][0].setdefault('underpassWalls', []).extend(faces)
        start = 0
        for edge, forward in chain:
            end = start + edge['axis'].length
            if end >= d[2] and start <= d[-3]:
                distance = d - start if forward else end - d[::-1]
                result[edge['id']].append((distance[2:-2], (heights if forward else heights[::-1])[2:-2]))
            start = end
    return result


def lower_samples(d, z, profiles):
    """Leave valid lower observations and normal crossfall alone."""
    for distance, heights in profiles:
        inside = (d >= distance[0]) & (d <= distance[-1])
        target = np.interp(d, distance, heights)
        z = np.where(inside & (z > target + .35), target, z)
    return z
