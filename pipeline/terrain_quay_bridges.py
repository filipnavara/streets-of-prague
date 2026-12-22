"""Continue a measured quay around a bridge abutment.

The photo surface over the gap is the deck. Identify the two returns in
the technical map and use the feet of the stairs on opposite sides of the
deck for the height of the pavement behind them. The lower towpath, street
pavement and bridge are three independent floors.
"""

from collections import defaultdict

import numpy as np
import shapely as s
from terrain_edges import polygons, rings
from terrain_quays import ground_obstacles, lower_paving


def returns(edges, origin, along, out, high, deck, length):
    """Match connected outward strokes to a return on the far side.

    Work along the incoming wall, with a positive offset towards the water.
    The two exposed curves must bound a gap covered by this same bridge.
    """
    base = s.LineString([origin, origin + length*along])
    strokes = []
    for i in edges.query(base, predicate='dwithin', distance=10):
        xyz = s.get_coordinates(edges.geometries[i], include_z=True)
        xy = xyz[:, :2]-origin
        r = np.column_stack([xy @ along, xy @ out, xyz[:, 2]])
        if r[0, 0] > r[-1, 0]:
            r = r[::-1]
        delta = np.diff(r, axis=0)
        if (not np.isfinite(r).all() or r[0, 0] < -.1 or r[-1, 0] > length+7 or
                r[:, 1].min() < -4 or np.ptp(r[:, 1]) < .8 or np.max(abs(r[:, 2]-high)) > 1.3 or
                np.any(delta[:, 0] <= 0) or np.any(abs(delta[:, 2]) > .3*np.linalg.norm(delta[:, :2], axis=1))):
            continue
        strokes.append(r)

    near = []
    tip = np.zeros(2)
    while True:
        candidates = [r for r in strokes if r[0, 0] >= tip[0] and r[-1, 1] > r[0, 1]
                      and np.linalg.norm(r[0, :2]-tip) < (.04 if near else .8)]
        if len(candidates) != 1:
            break
        stroke, = candidates
        near.extend(stroke[1:] if near else stroke)
        tip = stroke[-1, :2]
    if not near or tip[1] < 2:
        return
    far = [r for r in strokes if abs(r[0, 1]-tip[1]) < 1.6 and r[0, 0] > tip[0]+2 and
           r[0, 1]-r[-1, 1] > 2.5 and abs(r[-1, 1]) < 2]
    if not far:
        return
    # Paired edges of a coping are both surveyed. Use the full return.
    other = max(far, key=lambda r: np.ptp(r[:, 1]))
    gap = s.LineString([origin + a*along + b*out for a, b in (tip, other[0, :2])])
    if gap.difference(deck).length > .75 or gap.length < 4:
        return
    return np.vstack([near, other])


def abutment(tile, end, along, out, deck, stairs, edges, region, ground):
    """Fit a single strip, including its dry lower apron, or leave it alone."""
    origin = np.array([end['x'], end['y']])
    hit = deck.intersection(s.LineString([origin, origin+75*along]))
    if hit.length < 6:
        return
    span = (s.get_coordinates(hit)-origin) @ along
    start, stop = span.min(), span.max()
    if start < .1 or stop > 56:
        return
    # Both feet are behind the wall on the same through pavement.
    feet = np.array([r['pts'][0] for r in stairs])
    x, y = ((feet[:, :2]-origin) @ a for a in (along, out))
    keep = np.flatnonzero((x >= start-4) & (x <= stop+4) & (y < -1) & (y >= -16))
    if len(keep) != 2:
        return
    ids = keep[np.argsort(x[keep])]
    u, v, h = x[ids], y[ids], feet[ids, 2]
    if (u[0] < .25 or u[1]-u[0] < .55*(stop-start) or np.max(abs(u-[start, stop])) > 4 or
            np.max(abs(h-end['hi'])) > .45 or np.ptp(h) > .45 or
            any(stairs[i]['pts'][-1][2]-feet[i, 2] < 2.6 for i in ids)):
        return
    measured = ground(*feet[ids, :2].T)
    if not np.isfinite(measured).all() or np.max(abs(measured-h)) > .45:
        return
    trace = returns(edges, origin, along, out, np.mean(h), deck, stop)
    if trace is None:
        return
    last = origin + trace[-1, 0]*along + trace[-1, 1]*out
    if not any(polygons(t['polys']).boundary.distance(s.Point(last)) < .15 for t in tile.get('terraces', [])):
        return
    line = np.vstack([[0., 0.], trace[:, :2]])
    dist = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    cuts = np.unique(np.r_[dist, np.linspace(0, dist[-1], int(np.ceil(dist[-1]/.36))+1)])
    station, offset = [np.interp(cuts, dist, a) for a in line.T]
    points = origin + station[:, None]*along + offset[:, None]*out
    lower = np.median([ground(*(points+d*out).T) for d in (1.45, 2., 2.55)], axis=0)
    if not np.isfinite(lower).all() or np.max(abs(lower-end['lo'])) > .45 or np.ptp(lower) > .45:
        return

    # Keep sections parallel, including around the tight return. Allow
    # room for the pavement to feather behind the two stair entrances.
    avoid = ground_obstacles(tile)
    back = np.interp(station, [0, u[0], u[1], max(stop, u[1])+3],
                     [(np.array(end['back'])-origin) @ out, v[0]-1.8, v[1]-1.8, v[1]*.6])
    for i, p in enumerate(points):
        cross = s.LineString([p, p+(back[i]-offset[i])*out])
        overlap = cross.intersection(avoid)
        if not overlap.is_empty:
            back[i] = offset[i]-overlap.distance(s.Point(p))+.1
    rear = origin + station[:, None]*along + back[:, None]*out
    foot = np.minimum(5.1, s.distance(s.points(points), avoid)-.45) if not avoid.is_empty else np.full(len(cuts), 5.1)
    if np.min(offset-back) < 1 or np.min(foot) < 1.3:
        return
    strip = s.Polygon(np.vstack([points+foot[:, None]*out, rear[::-1]]))
    if (not strip.is_valid or not region.covers(strip) or not s.box(*tile['box']).covers(strip)
            or strip.intersects(avoid)):
        return
    hi = np.interp(station, np.r_[0, u], np.r_[end['hi'], h])
    lo = np.interp(station, [0, station[-1]], [end['lo'], np.median(lower)])
    fade = np.minimum(1, (cuts[-1]-cuts)/1.5)
    result = [dict(x=x, y=y, hi=a, lo=b, shelf=f, section=True, foot=w, back=q.round(4).tolist())
              for (x, y), a, b, f, w, q in zip(points, hi, lo, fade, foot, rear)]
    result[0].update(joined=True, back=end['back'])
    return result, [stairs[i] for i in ids]


def widen_approach(tile, incoming, bend, stair, region, ground):
    """Release the narrowing near the old end only on a verified high shelf."""
    origin = np.array([bend[0]['x'], bend[0]['y']])
    out = origin-bend[0]['back']
    out /= np.linalg.norm(out)
    target = min(8., (origin-stair['pts'][0][:2]) @ out-1.4)
    xy = np.array([[p['x'], p['y']] for p in incoming])
    old = np.array([p['back'] for p in incoming])
    width = np.linalg.norm(xy-old, axis=1)
    distance = np.linalg.norm(xy-origin, axis=1)
    change = np.maximum(0., target-distance-width)
    if change[-1] < .1 or change[0] > 0 or np.min(width) < .1:
        return
    new = old + (old-xy)*(change/width)[:, None]
    keep = change > 0
    measured = ground(*new[keep].T)
    heights = np.array([p['hi'] for p in incoming])[keep]
    if not np.isfinite(measured).all() or np.max(abs(measured-heights)) > .3:
        return
    more = np.array([p['back'] for p in bend])
    added = np.maximum(0, target-(origin-more) @ out)
    more -= added[:, None]*out
    more[0] = new[-1]
    area = s.box(*tile['box']).intersection(region)
    border = np.vstack([old[keep], np.array([p['back'] for p in bend])[added > 0][1:]])
    updated = np.vstack([new[keep], more[added > 0][1:]])
    patch = s.Polygon(np.vstack([border, updated[::-1]]))
    if not area.covers(patch) or patch.intersects(ground_obstacles(tile)):
        return
    outline = s.Polygon(np.vstack([xy, new[::-1]]))
    if not outline.is_valid:
        return
    for p, q in zip(incoming, new):
        p['back'] = q.round(4).tolist()
    for p, q in zip(bend, more):
        p['back'] = q.round(4).tolist()
    # Keep the outline for this tile in sync with the shared stations.
    for p in (incoming[0], incoming[-1]):
        if 'cut' in p:
            p['cut'] = rings(outline.intersection(s.box(*tile['box'])), precision=None)


def stair_supports(tile, stairs):
    """Only infill stairs at the masonry return, clear of any route beneath."""
    avoid = ground_obstacles(tile)
    walks = [s.LineString(w['pts']) for w in tile.get('walk', [])
             if not w.get('level') and not w.get('tunnel') and len(w['pts']) > 1]
    for stair in stairs:
        axis = s.LineString(np.array(stair['pts'])[:, :2])
        if 'w' not in stair or axis.length < 3:
            continue
        # Leave room to turn in from either direction on the through path.
        area = axis.buffer(stair['w']/2, join_style='mitre', cap_style='flat')
        pier = area.difference(s.Point(axis.coords[0]).buffer(stair['w']*.8))
        if pier.intersects(avoid) or any(pier.distance(path) < .45 for path in walks):
            continue
        stair['pier'] = rings(pier)


def lower_walk(tile, bend, ground):
    """Keep a sparse path chord on the dry lower side of the return.

    An unsampled bend in a ground way otherwise cuts two false entrances
    in the guard, and sends walkers over the wall. Keep both original
    nodes. Require two crossings and a low, paved corridor for the bypass.
    """
    wall = np.array([[p['x'], p['y']] for p in bend])
    face = s.LineString(wall)
    wall = s.get_coordinates(s.segmentize(face, .5))
    low = np.median([p['lo'] for p in bend])
    dry = lower_paving([tile]).difference(ground_obstacles(tile))
    for way in tile.get('walk', []):
        if (way.get('bridge') or way.get('level') or way.get('tunnel') or way.get('levels') or
                way['hw'] == 'steps' or any(e['id'] == way['id'] for e in tile.get('drive', []))):
            continue
        coords = np.array(way['pts'])
        for i, (a, b) in enumerate(zip(coords, coords[1:])):
            segment = s.LineString([a, b])
            hits = s.get_parts(face.intersection(segment))
            if len(hits) != 2 or not all(p.geom_type == 'Point' for p in hits):
                continue
            along = (b-a)/segment.length
            out = along[::-1]*[1, -1]
            if (wall[0]-bend[0]['back']) @ out < 0:
                out = -out
            distance = (wall-a) @ along
            if np.ptp(distance) < .75*face.length:
                continue
            # The shallowest lateral displacement that clears every
            # station, with a gradual turn at each end of the detour.
            margin = np.clip(way['width']*.5, .85, 2.5)
            turn, tolerance = .34, .07
            # Clearance is perpendicular to the new course. A lateral
            # offset alone loses clearance at the corners of the wall.
            offset = ((wall-a) @ out) + margin*np.hypot(1., turn) + tolerance
            grid = np.linspace(0, segment.length, int(np.ceil(segment.length/.3))+1)
            shift = np.maximum(0, (offset[:, None]-turn*abs(grid-distance[:, None])).max(axis=0))
            if shift[0] > 0 or shift[-1] > 0 or np.max(shift) > way['width']:
                continue
            stations = s.LineString(np.column_stack([grid, shift])).simplify(tolerance)
            p, q = s.get_coordinates(stations).T
            path = a+p[:, None]*along+q[:, None]*out
            moved = shift > .001
            xy = a+grid[moved, None]*along+shift[moved, None]*out
            if len(xy) < 2:
                continue
            z = ground(*xy.T)
            width = min(1.45, margin*.7)
            candidate = s.LineString(xy).buffer(width, cap_style='flat')
            if (not dry.covers(candidate) or not np.isfinite(z).all() or np.max(abs(z-low)) > .45 or
                    face.distance(s.LineString(path)) < margin):
                continue
            yield way['id'], [*way['pts'][:i+1], *path[1:-1].round(4).tolist(), *way['pts'][i+1:]]
            break


def join_quay_bridges(tiles, walls, edges, region, ground):
    """Attach the return to every copy of a shared wall end."""
    if edges is None or not len(edges):
        return set()
    paths = {}
    copies = defaultdict(list)
    for key, runs in walls.items():
        for wall in [*tiles[key].get('corridorWalls', []), *runs]:
            if len(wall) > 1:
                copies[id(wall[1])].append(wall)
    for key, runs in walls.items():
        tile = tiles[key]
        steps = defaultdict(list)
        for st in tile.get('structures', []):
            for ramp in st.get('ramps', []):
                if ramp.get('stairTo'):
                    steps[ramp['stairTo']].append(ramp)
        for st in tile.get('structures', []):
            stairs = steps.get(st['level'], [])
            if len(stairs) < 2:
                continue
            deck = polygons(st['polys'])
            for wall in list(tile.get('corridorWalls', [])):
                if len(wall) < 9 or 'shelf' not in wall[0] or wall[0].get('section'):
                    continue
                for sign in (1, -1):
                    end, prior = wall[::sign][-1], wall[::sign][-6]
                    if (end.get('joined') or not end.get('back') or 'lowerBlend' in end or
                            end['hi']-end['lo'] < 1 or not s.box(*tile['box']).contains(s.Point(end['x'], end['y']))):
                        continue
                    p = np.array([end['x'], end['y']])
                    along = p-[prior['x'], prior['y']]
                    if np.linalg.norm(along) < .1:
                        continue
                    along /= np.linalg.norm(along)
                    out = along[::-1]*[1, -1]
                    if (p-end['back']) @ out < 0:
                        out = -out
                    fit = abutment(tile, end, along, out, deck, stairs, edges, region, ground)
                    if not fit:
                        continue
                    result, pair = fit
                    widen_approach(tile, wall[::sign], result, pair[0], region, ground)
                    stair_supports(tile, pair)
                    paths.update(lower_walk(tile, result, ground))
                    for copy in copies[id(wall[1])]:
                        stop = copy[::sign][-1]
                        stop.update(joined=True, back=end['back'])
                        for q in copy[::-sign]:
                            if q['shelf'] == 1:
                                break
                            q.update(shelf=1., foot=max(3.1, q.get('foot', 0)))
                    runs.append(result)
                    tile['corridorWalls'].append(result)
    # Each tile carrying the same long way must load the same polyline,
    # regardless of which tile streams in first.
    updated = set()
    if paths:
        for key, tile in tiles.items():
            for way in tile.get('walk', []):
                if way['id'] in paths:
                    way['pts'] = paths[way['id']]
                    updated.add(key)
    return updated
