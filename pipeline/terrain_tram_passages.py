"""Rejoin a pair of surface tram tracks across an isolated surveyed bore."""

from collections import defaultdict
from itertools import pairwise

import numpy as np
import shapely as s
from shapely.ops import substring
from terrain_edges import polygons, rings


def open_ends(tile, bore):
    """Interior dead ends only. A clipped track or a switch isn't a portal."""
    box = s.box(*tile['box'])
    ends = defaultdict(list)
    for rail in tile.get('rails', []):
        if rail['kind'] == 'tram' and len(rail['pts']) > 1:
            for order in (1, -1):
                ends[tuple(rail['pts'][0 if order == 1 else -1])].append((rail, order))
    return {p: refs[0] for p, refs in ends.items()
            if len(refs) == 1 and not refs[0][0].get('tunnel') and
            box.boundary.distance(s.Point(p)) > .1 and bore.distance(s.Point(p)) < 8}


def paired_routes(tips, services, bore):
    """Snap to segments, since the timetable can omit a collinear survey node."""
    stops = s.points(tips)
    tree = s.STRtree(stops)
    pairs = {}
    for service in services:
        pts = np.asarray(service['pts'])
        if len(pts) < 2:
            continue
        segments = s.linestrings(np.stack([pts[:-1], pts[1:]], axis=1))
        xs, ys = tree.query(segments, predicate='dwithin', distance=.28)
        if not len(xs):
            continue
        arc = np.r_[0, np.cumsum(s.length(segments))]
        hits = sorted((arc[i] + segments[i].project(stops[j]), j) for i, j in zip(xs, ys))
        route = s.LineString(pts)
        for (start, i), (end, j) in pairwise(hits):
            if i == j or not 12 < end - start < 1.6 * bore.length:
                continue
            path = substring(route, start, end)
            if path.intersection(bore).length < .5 * path.length:
                continue
            key = tuple(sorted([i, j]))
            line = s.LineString([tips[i], *list(path.coords)[1:-1], tips[j]]).simplify(.015)
            if key in pairs and pairs[key].hausdorff_distance(line) > .3:
                return
            pairs[key] = line
    if len(pairs) != 2 or len(set().union(*pairs)) != 4:
        return
    a, b = pairs.values()
    if s.Point(a.coords[0]).distance(s.Point(b.coords[-1])) < 5:
        b = s.reverse(b)
    if a.hausdorff_distance(b) > 5 or a.distance(b) < 2.45:
        return
    return a, b


def continuation(tiles, owner, rail, order):
    """Continue through a clip to a unique exposed track in the adjoining tile."""
    points = rail['pts'][::order]
    if s.LineString(points).length < 115 and s.box(*owner['box']).boundary.distance(s.Point(points[-1])) < .05:
        onward = [r['pts'][::i] for tile in tiles if tile is not owner
                  for r in tile.get('rails', []) if r['kind'] == 'tram' and not r.get('tunnel')
                  for i in (1, -1) if r['pts'][0 if i == 1 else -1] == points[-1]]
        if len(onward) == 1:
            points = [*points, *onward[0][1:]]
    return s.LineString(points)


def sample(lines, u):
    return np.array([s.get_coordinates(s.line_interpolate_point(r, u, normalized=True)) for r in lines])


def entrance(tiles, owner, ends, routes):
    """Align the two rail joints on one section in front of the mapped portal."""
    refs = [ends[r.coords[0]] for r in routes]
    exposed = [s.LineString(r['pts'][::order]) for r, order in refs]
    if min(l.length for l in exposed) < 3:
        return
    tips = np.array([l.coords[0] for l in exposed])
    axis = np.mean([np.subtract(l.interpolate(3).coords[0], l.coords[0]) for l in exposed], axis=0)
    if np.linalg.norm(axis) < 2.9:
        return
    axis /= np.linalg.norm(axis)
    for tip, r in zip(tips, routes):
        if np.dot(tip - r.interpolate(3).coords[0], axis) < 2.6:
            return
    centre = tips.mean(axis=0)
    setback = 3
    station = centre + setback * axis
    across = axis[::-1] * [1, -1]
    section = s.LineString([station - 5 * across, station + 5 * across])
    hits = [l.intersection(section) for l in exposed]
    if any(p.geom_type != 'Point' or p.is_empty for p in hits):
        return
    dist = [l.project(p) for l, p in zip(exposed, hits)]
    if min(dist) < .5 or any(l.length < v + .5 for l, v in zip(exposed, dist)):
        return
    approaches = [continuation(tiles, owner, *ref) for ref in refs]
    runs = [substring(l, v, l.length) for l, v in zip(approaches, dist)]
    if min(l.length for l in runs) < 14:
        return
    return dict(front=centre, axis=axis, refs=refs, tracks=runs,
                tails=[substring(l, v, l.length) for l, v in zip(exposed, dist)],
                leads=[substring(l, v, 0) for l, v in zip(exposed, dist)])


def profile(routes, floor):
    """Accept only a smooth bore traced on the original negative lattice."""
    t = np.linspace(0, 1, 41)
    xy = sample(routes, t)
    z = floor(*xy.reshape(-1, 2).T).reshape(2, -1)
    good = np.isfinite(z)
    if min(good.sum(axis=1)) < .6 * len(t):
        return
    u = np.broadcast_to(t, z.shape)[good]
    fit = np.polynomial.Polynomial.fit(u, z[good], 2)
    if (np.max(abs(fit.deriv()(t))) > .085 * min(r.length for r in routes)
            or np.quantile(abs(fit(u) - z[good]), .95) > .25):
        return
    return fit


def approach_bed(head, z0, ground):
    """A common grade through both rail centres, measured outside the headwall."""
    from scipy.ndimage import gaussian_filter1d

    tracks = head['tracks']
    length = min(115., *(l.length for l in tracks))
    d = np.linspace(0, length, 1 + int(np.ceil(length)))
    points = np.array([s.get_coordinates(s.line_interpolate_point(r, d)) for r in tracks])
    width = np.linalg.norm(points[0] - points[1], axis=1)
    h = ground(*points.reshape(-1, 2).T).reshape(2, -1).astype(float)
    valid = (width > 2.5) & (width < 4.5) & (abs(h[0] - h[1]) < .4)
    if not valid[:10].all() or abs(np.mean(h[:, :3]) - z0) > .42:
        return
    avg = np.mean(h, axis=0)
    clear = np.flatnonzero(~valid | (abs(np.diff(avg, prepend=avg[0])) > .18))
    stop = clear[0] if clear.size else len(d)
    if stop < 14:
        return
    centres = points[:, :stop].mean(axis=0)
    h = gaussian_filter1d(avg[:stop], 2, mode='nearest')
    h += (z0 - h[0]) * np.maximum(0, 1 - d[:stop] / 8) ** 2
    if np.max(abs(np.diff(h) / np.diff(d[:stop]))) > .09:
        return
    return centres, h


def cutting(base, z, ground, photo):
    """Recognise a long trench by a sustained high bench on both sides.

    Bare earth gives the two elevations but softens a steep bank. Use
    the discontinuity in the independent surface mesh for the face.
    """
    from scipy.ndimage import gaussian_filter1d

    if len(base) < 24:
        return
    v = np.gradient(base, axis=0)
    v /= np.linalg.norm(v, axis=1)[:, None]
    across = v[:, ::-1] * [1, -1]
    result = []
    for side in (-1, 1):
        normal = side * across
        offset = np.arange(2.5, 7.01, .125)
        sites = base[:, None] + offset[None, :, None] * normal[:, None]
        xy = sites.reshape(-1, 2).T
        bare, seen = (fn(*xy).reshape(len(z), -1).astype(float) for fn in (ground, photo))
        top = np.median(bare[:, -7:], axis=1)
        high = (top - z > 1.) & (abs(np.median(seen[:, -7:], axis=1) - top) < .35)
        if high[:18].sum() < 15:
            return
        lifted = seen > .5 * (top + z)[:, None]
        ok = (high & (abs(bare[:, 0] - z) < .35) & (abs(seen[:, 0] - z) < .45)
              & (np.mean(lifted[:, -7:], axis=1) > .7))
        if ok.sum() < 15:
            return
        widths = offset[np.argmax(lifted[ok], axis=1)]
        half = np.median(widths)
        if not 3.75 <= half <= 5.25 or np.mean(abs(widths - half) < .45) < .75:
            return
        top = gaussian_filter1d(top, 2, mode='nearest')
        stop = np.flatnonzero(top < z + .22)
        end = stop[0] if stop.size else len(z)
        if end < 18 or np.max(abs(np.diff(top[:end]))) > .12:
            return
        face = base + half * normal
        result.append((face[:end], normal[:end], top[:end]))
    return result


def bound_shoulder(tile, face, normal, top):
    """Keep a parallel street's final grade on the high side of the breakline."""
    for i, part in enumerate(tile.get('magistrala', [])):
        if part[0] or len(part) != 10:
            continue
        axis = np.subtract(part[6:8], part[2:4], dtype=float)
        length = np.linalg.norm(axis)
        if length < .05:
            continue
        axis /= length
        delta = face - part[2:4]
        along = delta @ axis
        right = axis[::-1] * [1, -1]
        lateral = delta @ right
        reach = part[1] + 3
        roof = (part[4] + (part[8]-part[4]) * np.clip(along / length, 0, 1)) / 100
        match = ((along > -reach) & (along < length+reach) &
                 ((normal @ right) * np.sign(lateral) < -.95) &
                 (abs(roof - top) < .55) & (abs(lateral) < reach))
        if not match.any():
            continue
        closest = lateral[match][np.argmin(abs(lateral[match]))]
        if abs(closest) < 2:
            continue
        limits = [None, None]
        limits[0 if closest > 0 else 1] = round(float(abs(closest)), 3)
        tile['magistrala'][i] = [*part, None, None, None, False, False, 1, limits]


def line_cutting(tiles, head, bed, walls, half):
    """Clip the terrace, not the height stations, at a tile seam."""
    base, z = bed
    front = head['front']
    axis = head['axis']
    for face, normal, top in walls:
        start = front + half * normal[0]
        xy = np.vstack([start, face])
        backs = np.vstack([start + 3 * normal[0], face + 3 * normal])
        high = np.r_[top[0], top]
        low = np.r_[z[0], z[:len(face)]]
        wall = [dict(x=x, y=y, lo=lo, hi=hi, back=p.tolist(), foot=2.4,
                     shelf=min(1., (len(xy)-1-i) / 5))
                for i, ((x, y), p, lo, hi) in enumerate(zip(xy, backs, low, high))]
        wall[0]['joined'] = True
        outline = s.Polygon(np.vstack([xy, backs[::-1]]))
        if not outline.is_valid:
            continue
        for tile in tiles:
            box = s.box(*tile['box'])
            if outline.intersects(box):
                bound_shoulder(tile, face, normal, top)
                cut = rings(outline.intersection(box), precision=None)
                tile.setdefault('corridorWalls', []).append([dict(wall[0], cut=cut), *wall[1:]])
    roof = np.mean([w[2][0] for w in walls])
    hidden = front - 6 * axis
    # Carry the two benches across the lintel without draping the last
    # few metres of either rail up to the street.
    for tile in tiles:
        if s.LineString([front, hidden]).distance(s.box(*tile['box'])) < half + 2.5:
            tile.setdefault('tunnelRoofs', []).append(dict(w=2 * (half + 2.4), headwall=True, feather=1.6,
                pts=[[*front, roof], [*hidden, roof]]))


def connect(tiles, owner, slab, routes, ends, floor, ground, photo):
    fit = profile(routes, floor)
    if fit is None:
        return False
    heads = [entrance(tiles, owner, ends, [r if k == 0 else s.reverse(r) for r in routes]) for k in (0, 1)]
    if not all(heads):
        return False
    beds = [approach_bed(head, fit(k), ground) for k, head in enumerate(heads)]
    if not all(beds):
        return False
    trenches = [cutting(*bed, ground, photo) for bed in beds]
    full = [s.LineString([*list(a.coords)[:-1], *r.coords, *list(b.coords)[-2::-1]])
            for a, r, b in zip(heads[0]['leads'], routes, heads[1]['leads'])]
    xy = sample(full, np.linspace(0, 1, 1 + int(np.ceil(max(r.length for r in full) / 1.5))))
    centre = xy.mean(axis=0)
    # Measure the opening across the tracks. Let the floor reach just
    # past the joints so both rail heads stay inside the polygon on a bend.
    radius = np.median(np.linalg.norm(xy[0] - xy[1], axis=1)) / 2
    half = max(4., radius + 2.45)
    spine = s.LineString(centre)
    mask = spine.buffer(half, cap_style='flat').buffer(.05, join_style='mitre')
    prior = polygons(slab['polys'])
    if (not s.box(*owner['box']).contains(mask)
            or prior.intersection(mask).area < .92 * prior.area
            or any(not mask.covers(r) for r in full)):
        return False
    if any(w.get('level') == slab['level'] and not mask.covers(s.LineString(w['pts']))
           for w in owner.get('walk', [])):
        return False

    level = slab['level']
    slab['polys'] = rings(mask)
    for route, line in zip(full, xy):
        pts = list(route.coords)
        owner.setdefault('deckRails', []).append(dict(level=level, pts=pts, rail=True))
        owner['rails'].append(dict(kind='tram', tunnel=True, pts=pts))
        heights = fit(np.linspace(0, 1, len(line)))
        stations = [[*p.round(4), round(h * 100, 2), 0] for p, h in zip(line, heights)]
        owner.setdefault('magistrala', []).extend([level, half, *a, *b] for a, b in pairwise(stations))
    for k, (head, (base, h)) in enumerate(zip(heads, beds)):
        for (rail, order), tail in zip(head['refs'], head['tails']):
            rail['pts'] = list(tail.coords)[::order]
        front = head['front']
        inside = front - 6 * head['axis']
        tail = spine.project(s.Point(inside), normalized=True)
        owner.setdefault('tunnelCaps', []).append(dict(level=level, tram=True, start=front.tolist(), end=inside.tolist(),
            half=half, floor=[float(fit(k)), float(fit(tail))]))
        # On an open street the local surface resumes beyond the head.
        # Only follow the entire climb with a confirmed cutting.
        if not trenches[k]:
            base, h = base[:24], h[:24]
        middle = np.vstack([front, base])
        path = dict(w=7.8, feather=.75, headwall=True, pts=np.column_stack([middle, np.r_[h[0], h]]).tolist())
        exposed = s.LineString(middle)
        if trenches[k]:
            line_cutting(tiles, head, beds[k], trenches[k], half)
        for tile in tiles:
            if exposed.distance(s.box(*tile['box'])) < half + .1:
                tile.setdefault('tunnelLandings', []).append(path)
    return True


def candidates(tiles):
    for (i, j), tile in tiles.items():
        if tile.get('deckRails') or not any(r['kind'] == 'tram' for r in tile.get('rails', [])):
            continue
        for slab in tile.get('structures', []):
            level = slab['level']
            if level >= 0 or len(slab['polys']) != 1 or any(r.get('level') == level for r in tile.get('drive', [])):
                continue
            bore = polygons(slab['polys'])
            if not s.box(*tile['box']).contains_properly(bore):
                continue
            ends = open_ends(tile, bore)
            if len(ends) != 4:
                continue
            near = [tiles[a, b] for a in range(i - 1, i + 2) for b in range(j - 1, j + 2) if (a, b) in tiles]
            yield near, tile, slab, bore, ends
            if tile.get('deckRails'):
                break


def request_cuttings(tiles, request):
    for near, owner, _, _, ends in candidates(tiles):
        for rail, order in ends.values():
            path = continuation(near, owner, rail, order)
            request.rectangle(substring(path, 0, min(120, path.length)).bounds, 8)


def link_single_bore(m, tiles, ground, photo, floor, services):
    for near, tile, slab, bore, ends in candidates(tiles):
        routes = paired_routes(list(ends), services(), bore)
        if routes:
            level = slab['level']
            connect(near, tile, slab, routes, ends, lambda x, y: floor(m, tiles, level, x, y), ground, photo)
