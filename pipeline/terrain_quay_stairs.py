"""Fit masonry around a stair between two level promenades.

Work from both ends of a confirmed bend. The rectangular treads, their
side walls, the two runs of quay and the upper pavement all meet on the
same pair of surveyed lines. A lone railing is not evidence of a wall.
"""
from collections import defaultdict
from dataclasses import dataclass

import numpy as np
import shapely as s

from terrain_quays import BACK, foot_width, intervals, lower_paving, masks
from terrain_edges import polygons

DEPTH = .42  # m from the edge of a tread to the outside of its stonework


def start(f):
    return np.array([f['x'], f['y']])


def axis(f):
    return np.array([f['dx'], f['dy']])


def normal(f):
    return axis(f)[::-1]*[-1, 1]


def end(f):
    return start(f) + axis(f)*f['length']


def railing_span(fit, side, lines):
    """Measure width and height over the covered part of a flight, ignoring breaks at posts."""
    spans = []
    for line in lines:
        xyz = s.get_coordinates(line, include_z=True)
        p = xyz[:, :2]-start(fit)
        u = p @ axis(fit)
        v = p @ normal(fit)*(2*side-1)
        for i in range(len(u)-1):
            a, b = (i, i+1) if u[i] < u[i+1] else (i+1, i)
            left, right = max(u[a], 0.), min(u[b], fit['length'])
            if right-left < .02 or abs(v[b]-v[a]) > .16*(u[b]-u[a]):
                continue
            t = (np.array([left, right])-u[a])/(u[b]-u[a])
            width = v[a] + t*(v[b]-v[a])
            z = xyz[a, 2] + t*(xyz[b, 2]-xyz[a, 2])
            if min(width) >= .65 and max(width) <= 2.25:
                spans.append(np.column_stack(([left, right], width, z)))
    if not spans:
        return
    covered = last = 0.
    for a, b in sorted((p[0, 0], p[1, 0]) for p in spans):
        covered += max(0., b-max(last, a))
        last = max(last, b)
    samples = np.vstack(spans)
    if covered >= .5*fit['length'] and np.isfinite(samples).all() and np.ptp(samples[:, 1]) <= .32:
        return samples[samples[:, 0].argsort()].T


def measured_sides(lower, upper, outside, lines):
    """Both outside rails stay on the upper walk. Both inside rails climb with the treads."""
    widths, tops = [], []
    for fit in (lower, upper):
        for side in (outside, 1-outside):
            span = railing_span(fit, side, lines)
            if span is None:
                return
            along, offset, z = span
            widths.append(np.median(offset))
            if side == outside:
                if np.ptp(z) > .26 or np.min(z) < lower['high']+.85:
                    return
                tops.append(np.median(z))
            else:
                grade = np.interp(along, *np.asarray(fit['profile']).T)
                if np.max(abs(grade-z)) > .52 or z[-1]-z[0] < .65:
                    return
    if np.ptp(tops) <= .25 and np.ptp(widths) <= .35:
        return round(float(np.median(widths)), 3), np.mean(tops)


@dataclass
class Return:
    wall: list
    reverse: bool
    xy: np.ndarray
    inward: np.ndarray
    hi: float
    lo: float


def wall_return(wall, reverse, tip, inward, direction):
    """A straight continuation or a tangent curve between two measured directions."""
    a, b = (wall[0], wall[1]) if reverse else (wall[-1], wall[-2])
    if a.get('joined') or 'lowerBlend' in a:
        return
    p = np.array([a['x'], a['y']])
    gap = tip-p
    length = np.linalg.norm(gap)
    if not .25 < length < 5:
        return
    tangent = p-[b['x'], b['y']]
    inside = a['back']-p
    if min(np.linalg.norm(tangent), np.linalg.norm(inside)) < .01:
        return
    tangent /= np.linalg.norm(tangent)
    inside /= np.linalg.norm(inside)
    if tangent @ gap < .22 or tangent @ direction < -.08 or inside @ inward < -.08:
        return
    t = np.linspace(0, 1, max(4, int(np.ceil(length/.35)))+1)[:, None]
    if tangent @ direction < .95:
        runs = np.linalg.solve(np.stack([tangent, direction], axis=1), gap)
        if min(runs) < -.05 or max(runs) > 5:
            return
        corner = p+tangent*runs[0]
        xy = p*(1-t)**2 + corner*2*(1-t)*t + tip*t*t
    else:
        if gap @ direction < .92*length:
            return
        xy = p*(1-t) + tip*t
    n = inside*(1-t) + inward*t
    n /= np.linalg.norm(n, axis=1)[:, None]
    return Return(wall, reverse, xy, n, a['hi'], a['lo'])


def extension(link):
    # Finish the polygon inside the stair masonry, where both sides
    # already have the same height. A return ending at the lip itself
    # puts a spurious collision strip across the upper walk.
    delta = link.xy[-1]-link.xy[-2]
    n = link.inward[-1]
    along = delta-n*(delta @ n)
    if np.linalg.norm(along) < .001:
        return
    xy = np.vstack([link.xy, link.xy[-1]+.05*along/np.linalg.norm(along)])
    normals = np.vstack([link.inward, n])
    wall = link.wall
    cut = wall[0].get('cut')
    original = polygons(cut) if cut else s.Polygon(
        [(p['x'], p['y']) for p in wall] + [p['back'] for p in reversed(wall)])
    dx, dy = xy[1]-xy[0]
    sign = 1 if dx*normals[0, 1] > dy*normals[0, 0] else -1
    strip = s.LineString(xy).buffer(sign*BACK, single_sided=True, join_style='mitre')
    if not strip.is_valid or strip.is_empty or not original.is_valid:
        return
    combined = original.union(strip)
    if not combined.is_valid:
        return
    # Retain exact shared vertices. Rounding just the polygon can turn
    # the last high vertex into a sample on the opposite side.
    rings = [[list(r.coords)[:-1] for r in (p.exterior, *p.interiors)]
             for p in s.get_parts(combined) if p.geom_type == 'Polygon']
    run = [dict(p) for p in wall]
    run[0].pop('cut', None)
    if link.reverse:
        run.reverse()
    for p in reversed(run):
        if p['shelf'] == 1:
            break
        p['shelf'] = 1.
        p['foot'] = max(p['foot'], 2.2)
    run.extend(dict(x=x, y=y, lo=link.lo, hi=link.hi, shelf=1., foot=2.2, back=q.tolist())
               for (x, y), q in zip(xy[1:], (xy+BACK*normals)[1:]))
    run[-1].update(joined=True, shelf=0.)
    if link.reverse:
        run.reverse()
    run[0]['cut'] = rings
    return strip, run


def verified(xy, height, ground, photo, *, upper):
    """Allow parked vehicles on the foot only with visible ground and continuous bare earth."""
    z, view = (read(*xy.T) for read in (ground, photo))
    if not np.isfinite(z+view).all() or np.max(abs(z-height)) > .5:
        return False
    if upper:
        return np.max(abs(view-height)) < .45
    return np.min(view-height) > -.45 and np.mean(abs(view-height) < .45) >= .25


def enclosure(tile, pair, region, ground, photo, railings, owners):
    lower, upper = sorted(pair, key=lambda fit: fit['low'])
    corner = end(lower)+axis(lower)*lower['approaches'][1][0]
    if (abs(lower['high']-upper['low']) > .01 or
            np.linalg.norm(start(upper)-axis(upper)*upper['approaches'][0][0]-corner) > .01):
        return
    dot, cross = axis(lower) @ axis(upper), normal(lower) @ axis(upper)
    if not -.5 < dot < .8:
        return
    skew, side = abs(cross)/(1+dot), int(cross < 0)
    trace = s.LineString([start(lower), corner, end(upper)])
    nearby = railings.geometries.take(railings.query(trace, predicate='dwithin', distance=2.5))
    sides = measured_sides(lower, upper, side, nearby)
    if not sides:
        return
    width, top = sides
    half = round(width-DEPTH, 4)
    gap = round(float(skew*(width+.04)), 4)
    if half < .57 or gap > 1.8:
        return
    links, lengths = [], []
    for fit, sign, origin in [(lower, 1, start(lower)), (upper, -1, end(upper))]:
        length = round(float(np.linalg.norm(corner-origin)-gap), 4)
        if length < 2 or not .2 <= length/fit['count'] <= .55:
            return
        lengths.append(length)
        inward = (2*side-1)*normal(fit)
        tip = origin+sign*width*inward
        matches = [link for wall in tile['corridorWalls'] if 'shelf' in wall[0]
                   for reverse in (True, False)
                   if (link := wall_return(wall, reverse, tip, inward, sign*axis(fit)))]
        if len(matches) != 1:
            return
        links.append(matches[0])
    a, b = links
    hi, lo = (a.hi+b.hi)/2, (a.lo+b.lo)/2
    if (a.wall is b.wall or abs(a.hi-b.hi) > .25 or abs(a.lo-b.lo) > .35 or
            max(abs(hi-top), abs(lo-lower['low']), abs(hi-upper['high'])) > .42):
        return

    # No widened stone or extension may cross traffic, buildings, water,
    # other stairs or a tile boundary. Check before modifying either arm.
    rest = [r for r in tile['corridorWalls'] if r is not a.wall and r is not b.wall]
    _, avoid = masks(dict(tile, corridorWalls=rest,
                          walk=[w for w in tile.get('walk', []) if w['id'] != lower['path']]))
    area = s.box(*tile['box']).intersection(region)
    footprint = trace.buffer(width+1.5)
    if not area.contains_properly(footprint) or footprint.intersects(avoid):
        return
    additions = []
    for link, fit, sign, origin in [(a, lower, 1, start(lower)), (b, upper, -1, end(upper))]:
        result = extension(link)
        if not result:
            return
        strip, run = result
        reach = strip.union(s.LineString(link.xy).buffer(2.2))
        if not area.contains_properly(reach) or reach.intersects(avoid):
            return
        if not (verified(link.xy+1.15*link.inward, hi, ground, photo, upper=True) and
                verified(link.xy-1.65*link.inward, lo, ground, photo, upper=False)):
            return
        # Probe both benches all the way to the bisector. Never infer
        # the upper surface from the two ends of the wall alone.
        for offset in (width+.6, width+1., -width-1.):
            distance = np.linalg.norm(corner-origin) + skew*offset
            if distance <= 0:
                return
            along = np.linspace(0, distance, int(np.ceil(distance/.45))+1)
            pts = origin + sign*along[:, None]*axis(fit) + offset*(2*side-1)*normal(fit)
            if not verified(pts, hi if offset > 0 else lo, ground, photo, upper=offset > 0):
                return
        additions.append(run)

    for link, run in zip(links, additions):
        # A shared run has one full-length record in the audit manifest,
        # but a separate clipped cut for each tile. Only this tile owns
        # the additional strip. The neighbour's cut stays untouched.
        owner = owners.get(id(link.wall[1]))
        if owner is not None and owner is not link.wall:
            count = len(run)-len(link.wall)
            extra = run[:count] if link.reverse else run[-count:]
            if link.reverse:
                owner[:0] = extra
                owner[0] = dict(owner[0])
                owner[0].pop('cut', None)
            else:
                owner.extend(extra)
            for p in owner[count:] if link.reverse else reversed(owner[:-count]):
                if p['shelf'] == 1:
                    break
                p.update(shelf=1., foot=max(p['foot'], 2.2))
        link.wall[:] = run
    for i, fit in enumerate((lower, upper)):
        k, length = 1-i, lengths[i]
        if i:
            fit['x'], fit['y'] = corner+gap*axis(fit)
        fit['approaches'][k][0] = gap
        fit['fades'][k] = [gap, round(gap+half+.2, 4)]
        fit['profile'] = [[round(s*length/fit['length'], 4), z] for s, z in fit['profile']]
        count = len(fit['profile'])
        fit.update(length=length, half=half, edges=[[-half, half] for _ in range(count)],
                   sides=[[round(hi if c == side else lo, 4)]*count for c in range(2)],
                   turn=dict(side=side, skew=round(float(skew), 7), depth=DEPTH, end=k, other=lengths[k]))
        fit.pop('sideWidths', None)
    return True


def join_quay_turns(tiles, walls, region, ground, photo, railings):
    if photo is None or railings is None:
        return
    # fit_quays copies only the first station for a clipped outline.
    owners = {id(run[1]): run for runs in walls.values() for run in runs}
    for key in walls:
        tile = tiles[key]
        paths = defaultdict(list)
        for fit in tile.get('stairFits', []):
            if (fit.get('path') and fit.get('fades') and fit.get('approaches') and
                    'turn' not in fit and 'wallSide' not in fit):
                paths[fit['path']].append(fit)
        for pair in paths.values():
            if len(pair) == 2:
                enclosure(tile, pair, region, ground, photo, railings, owners)


def outlet(tile, origin, v, n, high, low):
    """Find where the seaward face of a straight flight meets existing masonry."""
    matches = []
    for wall in tile['corridorWalls']:
        if 'shelf' not in wall[0]:
            continue
        for i, j in ((0, 1), (-1, -2)):
            p, q = wall[i], wall[j]
            tip = np.array([p['x'], p['y']])
            along = (tip-origin) @ v
            forward = [q['x'], q['y']]-tip
            if (.5 < along <= 5 and abs((tip-origin) @ n) < .38 and
                    forward @ v > .93*np.linalg.norm(forward) and (p['back']-tip) @ n < -.6 and
                    abs(p['hi']-high) < .28 and abs(p['lo']-low) < .28 and
                    not p.get('joined') and 'lowerBlend' not in p):
                matches.append((along, wall, i))
    if matches:
        return matches[0] if len(matches) == 1 else None
    # A transverse return can already be present in the source TIN.
    # Meet its first cut without projecting a new face into the building.
    line = s.LineString([origin, origin+5*v])
    ends = [line.project(s.Point(p)) for t in tile.get('terraces', [])
            for p in s.get_coordinates(polygons(t['polys']).boundary.intersection(line))]
    if ends and min(ends) > .5:
        return min(ends), None, None


def exposed_flight(fit, railings, faces):
    """Find a stair at the free end of a quay, without a wall entering its foot.

    At the end of the promenade the bare-earth surface can slope on both
    sides of the treads. Require two guards, a guard following the climb
    and an independent level wall edge behind it. The opposite guard must
    meet the high landing and the continuing wall above a clear lower walk.
    """
    if (faces is None or 'turn' in fit or not fit.get('profile') or not fit.get('edges')
            or not fit.get('approaches') or fit['high']-fit['low'] < 1.5):
        return
    length, high = fit['approaches'][1]
    if length <= 0 or abs(high-fit['high']) > .4:
        return
    trace = s.LineString([start(fit), end(fit)])
    lines = railings.geometries.take(railings.query(trace, predicate='dwithin', distance=2.5))
    rails = [railing_span(fit, side, lines) for side in (0, 1)]
    if any(span is None for span in rails):
        return
    along, height = np.asarray(fit['profile']).T
    for wall, (u, _, z) in enumerate(rails):
        outside = rails[1-wall]
        if (z[-1]-z[0] < .65 or np.max(abs(z-np.interp(u, along, height))) > .52
                or np.max(abs(outside[2]-high)) > .5):
            continue
        # A thick parapet has two parallel edges. Its nearer edge is the
        # one that bounds the treads. Leave the coping over both cuts.
        spans = []
        for i in faces.query(trace, predicate='dwithin', distance=2.5):
            edge = railing_span(fit, wall, [faces.geometries[i]])
            if edge is not None and np.max(abs(edge[2]-high)) < .55:
                spans.append(edge)
        if not spans:
            continue
        d, w, top = min(spans, key=lambda a: np.median(a[1]))
        inner = np.interp(along, d, w)-.15
        outer = np.full_like(along, np.median(outside[1])-.18)
        edges = np.column_stack((-inner, outer) if wall == 0 else (-outer, inner))
        if np.min(np.abs(edges)) < .5 or np.max(abs(edges)) > fit['half']+.6:
            continue
        # Tie all risers to the measured upper pavement without changing
        # their relative rise, count or any intermediate flat landings.
        low = fit['low']
        adjusted = low+(height-low)*(high-low)/(fit['high']-low)
        if np.max(np.diff(adjusted)) > .22:
            continue
        sides = [[low]*len(along), [low]*len(along)]
        sides[wall] = np.interp(along, d, top).round(4).tolist()
        return dict(fit, high=high, profile=np.column_stack([along, adjusted]).round(4).tolist(),
                    edges=edges.round(4).tolist(), half=round(float(abs(edges).max()), 4),
                    wallSide=wall, sides=sides)


def lower_wall(tile, fit, region, ground, photo, railings, owners):
    """Preserve the lower path beside a flight recessed into the upper wall."""
    side = 1-fit['wallSide']
    if not fit['sides'][side]:
        return
    profile, z = np.asarray(fit['profile']).T
    low = np.asarray(fit['sides'][side])
    high = fit['high']
    if np.ptp(low) > .3 or high-low[-1] < 1.5 or np.any(low > z+.1):
        return
    v, n = axis(fit), normal(fit)*(2*side-1)
    edge = (2*side-1)*np.asarray(fit['edges'])[:, side]
    # Finish under the 22 cm coping, leaving the full tread width free.
    curve = start(fit)+profile[:, None]*v+(edge+.18)[:, None]*n
    # A level first tread can project out onto the turning area below.
    # Start the cut where the flight actually leaves the lower walk.
    i = max(0, int(np.argmax(z > z[0]+.01))-1)
    profile, z, low, curve = profile[i:], z[i:], low[i:], curve[i:]
    result = outlet(tile, curve[-1], v, n, high, low[-1])
    if result is None:
        return
    length, next_wall, k = result
    p = next_wall[k] if next_wall else None
    tip = np.array([p['x'], p['y']]) if p else curve[-1]+length*v
    t = np.linspace(0, 1, int(np.ceil(length/.35))+1)
    landing = curve[-1]+t[:, None]*(tip-curve[-1])
    # A measured guard must follow the landing and a separate, level
    # lower walk must continue beside the entire flight and outlet.
    pts = s.points(landing)
    lines = railings.geometries.take(railings.nearest(pts))
    rail = s.line_interpolate_point(lines, s.line_locate_point(lines, pts))
    if np.mean((s.distance(rail, pts) < .35) & (abs(s.get_z(rail)-high) < .35)) < .65:
        return
    if not verified(landing-.94*n, high, ground, photo, upper=True):
        return
    xy = np.vstack([curve, landing[1:]])
    base = np.r_[low, low[-1]+t[1:]*((p['lo'] if p else low[-1])-low[-1])]
    top = np.r_[z, high+t[1:]*((p['hi'] if p else fit['sides'][1-side][-1])-high)]
    for offset in (1.45, 2.45):
        if not verified(xy+offset*n, base, ground, photo, upper=False):
            return
    # The back lies under the treads. At the top, shorten it to leave
    # room for the next flight and meet the adjoining cut exactly.
    rear = start(fit)+profile[:, None]*v
    back = np.array(p['back']) if p else tip-(edge[-1]+.18)*n
    rear = np.vstack([rear, rear[-1]+t[1:, None]*(back-rear[-1])])
    area = s.box(*tile['box']).intersection(region)
    rest = [r for r in tile['corridorWalls'] if r is not next_wall]
    _, avoid = masks(dict(tile, corridorWalls=rest,
                          walk=[w for w in tile.get('walk', []) if w['id'] != fit.get('path')]), True)
    paved = lower_paving([tile])
    # Measure the usable width at each tread, just as on the straight
    # wall beyond the landing. The opposite kerb can be very close.
    run = np.column_stack((xy, np.broadcast_to(-n, xy.shape), base))
    width = foot_width(run, ground, photo, paved, avoid, area)
    # A return behind the wall can be closer than the opposite kerb.
    # Preserve the measured walk when the cross section in front is clear.
    cross = s.linestrings(np.stack([xy, xy+2.45*n], axis=1))
    clear = s.disjoint(avoid, cross) & s.covers(area, cross)
    width = np.where(clear, np.maximum(width, 2.45), width)
    strip = s.Polygon(np.vstack([xy+width[:, None]*n, rear[::-1]]))
    if not (strip.is_valid and area.contains_properly(strip) and not strip.intersects(avoid) and
            paved.covers(s.LineString(xy+1.45*n))):
        return
    blend = np.ones(len(xy))
    if not p:
        blend[-len(t):] = np.minimum(1, (1-t)*length/.75)
    wall = [dict(x=x, y=y, lo=a, hi=b, back=r.round(4).tolist(), foot=w, shelf=h)
            for (x, y), r, a, b, w, h in zip(xy, rear, base, top, width, blend)]
    for station in wall[:len(profile)]:
        station['lowerBlend'] = 1.
    if p:
        wall[-1].update(joined=True, back=p['back'])
        # Also update the uncut audit record if the long wall straddles tiles.
        owner = owners.get(id(next_wall[1]), next_wall)
        for run in (next_wall, owner):
            run[k]['joined'] = True
            for station in run if k == 0 else reversed(run):
                if station['shelf'] == 1:
                    break
                station['shelf'] = 1.
    fit['lowerWall'] = side
    return wall


def join_quay_sides(tiles, walls, region, ground, photo, railings, faces=None):
    if photo is None or railings is None or not len(railings):
        return
    owners = {id(run[1]): run for runs in walls.values() for run in runs}
    for key, runs in walls.items():
        tile = tiles[key]
        for fit in tile.get('stairFits', []):
            if 'lowerWall' in fit:
                continue
            if 'wallSide' in fit:
                if not fit.get('sideWidths'):
                    continue
                candidate = fit
            else:
                candidate = exposed_flight(fit, railings, faces)
                if not candidate:
                    continue
            wall = lower_wall(tile, candidate, region, ground, photo, railings, owners)
            if wall:
                fit.update(candidate)
                runs.append(wall)
                tile['corridorWalls'].append(wall)


def crest_rails(wall, railings):
    """Trace ironwork only where the technical map puts it on the upper edge.

    A surveyed break can be a stone pier or a stair opening. Keep those
    breaks, even when the retaining wall beneath them is continuous.
    """
    xy = np.array([[p['x'], p['y']] for p in wall])
    high = np.array([p['hi'] for p in wall])
    low = np.array([p['lo'] for p in wall])
    points = s.points(xy)
    lines = railings.geometries.take(railings.nearest(points))
    foot = s.line_interpolate_point(lines, s.line_locate_point(lines, points))
    on_top = ((s.distance(foot, points) < .36) & (abs(s.get_z(foot)-high) < .45) &
              (high-low > .65) & np.array([p['shelf'] > .98 and 'lowerBlend' not in p for p in wall]))
    inward = np.array([p['back'] for p in wall])-xy
    inset = xy+.08*inward/np.maximum(.01, np.linalg.norm(inward, axis=1)[:, None])
    for a, b in intervals(on_top):
        if b-a > 1:
            yield inset[a:b]


def stair_rails(fit):
    turn = fit['turn']
    for side in range(2):
        width = fit['half']+turn['depth']*.55
        reach = fit['approaches'][turn['end']][0] + turn['skew']*width*(1 if turn['side'] == side else -1)
        ends = np.array([0., fit['length']])
        ends[turn['end']] += reach*(2*turn['end']-1)
        yield start(fit)+normal(fit)*(2*side-1)*width+ends[:, None]*axis(fit)


def quay_railings(tiles, walls, railings):
    """The game draws the remaining stone parapets between these lengths of iron."""
    if railings is None or not len(railings):
        return
    for key in walls:
        tile = tiles[key]
        clip = s.box(*tile['box'])
        fences = tile.setdefault('fences', [])
        prior = [s.LineString(f['pts']) for f in fences if len(f['pts']) > 1 and not f.get('level')]
        occupied = s.union_all(s.buffer(prior, .48)) if prior else None

        def attach(pts):
            line = s.LineString(pts).simplify(.026).intersection(clip)
            if occupied is not None:
                line = line.difference(occupied)
            for part in s.get_parts(line):
                if part.geom_type == 'LineString' and part.length >= .28:
                    fences.append(dict(kind='railing', quay=True, h=.98, look=1,
                                       pts=s.get_coordinates(part).round(4).tolist()))

        for wall in tile['corridorWalls']:
            if 'shelf' in wall[0]:
                for pts in crest_rails(wall, railings):
                    attach(pts)
        # Straight flights use the guard built into the exposed wall.
        # A bend also needs rails through the landing between flights.
        for fit in tile.get('stairFits', []):
            if fit.get('turn'):
                for pts in stair_rails(fit):
                    attach(pts)
