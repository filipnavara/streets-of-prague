"""Cross sections and shared bridge markings for the reviewed V2 corridors."""

import itertools

import numpy as np
import shapely as s
from shapely.ops import substring


def polygons(items):
    return s.union_all([s.Polygon(p[0], p[1:]).buffer(0) for p in items])


def rings(shape, *, precision=4):
    return [
        [list(r.coords[:-1]) if precision is None else np.round(r.coords[:-1], precision).tolist()
         for r in [p.exterior, *p.interiors]]
        for p in s.get_parts(shape)
        if p.geom_type == 'Polygon' and p.area > 0.0001
    ]


def lines(shape):
    return [
        np.round(l.coords, 4).tolist()
        for l in s.get_parts(shape)
        if l.geom_type == 'LineString' and l.length > 0.01
    ]


def route(tile, *nodes):
    """Join directed survey lines without silently bridging a gap."""
    edges = {e['id']: e for e in tile['drive']}
    points = []
    for a, b in itertools.pairwise(nodes):
        segment = edges[f'{a}>{b}>0']['pts']
        if points and np.linalg.norm(np.subtract(points[-1], segment[0])) > 0.02:
            raise ValueError(f'Disconnected road geometry at node {a}')
        points.extend(segment[1:] if points else segment)
    return s.LineString(points)


def ribbon(line, left, right):
    return s.Polygon([*line.offset_curve(left).coords, *line.offset_curve(-right).coords[::-1]]).buffer(0)


def widening(line, width, target, tangent):
    """Widen a single lane and its edge stripes together at a lane split."""
    # Finish the taper ahead of the round buffer cap on the wider road.
    # Meet the far cross-section in its own orientation on a bend.
    reach = min(line.length, 6 * (target - width) + target/2)
    if reach <= target/2:
        return
    axis = substring(line, line.length-reach, line.length)
    xy = s.get_coordinates(s.segmentize(axis, .65))
    d = s.line_locate_point(axis, s.points(xy))
    u = np.minimum(1., d / (reach-target/2))
    half = .5 * (width + (target-width)*u*u*(3-2*u))
    direction = np.gradient(xy, axis=0)
    direction[-1] = tangent
    norm = np.linalg.norm(direction, axis=1)
    if norm.min() < 1e-6:
        return
    normal = direction[:, ::-1] * [-1, 1] / norm[:, None]
    left, right = (xy + sign*normal*half[:, None] for sign in (-1, 1))
    surface = s.Polygon(np.vstack([left, right[::-1]]))
    if not surface.is_valid:
        return
    guides = []
    for sign in (-1, 1):
        points = xy + sign*normal*(half-.4)[:, None]
        if line.length > reach:
            outer = substring(line, 0, line.length-reach).offset_curve(sign*(width/2-.4))
            if outer.geom_type != 'LineString' or outer.is_empty:
                return
            points = np.vstack([s.get_coordinates(outer)[:-1], points])
        guides.append(s.LineString(points))
    return surface, guides


def markings(line, width, lanes, *, tunnel=None, entering=False):
    """Phase the dashes before clipping to the deck and tile."""
    for i in range(lanes + 1):
        offset = width * (0.5 - i / lanes)
        if i in (0, lanes):
            offset -= np.sign(offset) * 0.4
        source = line.offset_curve(offset) if offset else line
        if source.length < 0.01:
            continue
        parts = [g for g in s.get_parts(source) if g.length]
        outer = i in (0, lanes)
        # Only the component touching the portal can join its cross section.
        end = -1 if entering else 0
        if tunnel and parts[end].length > 30:
            count = int(tunnel['lanes'])
            target = tunnel['width'] * (0.5 - min(i, count) / count)
            if i == 0 or i >= count:
                target -= np.sign(target) * 0.4
            parts[end] = portal_stripe(parts[end], tunnel, -target if entering else target, entering)
        length = sum(g.length for g in parts)
        solid = 0
        if outer:
            if not (tunnel and entering and i == lanes and tunnel['lanes'] > lanes and length > 30):
                yield from parts
                continue
            solid = length - 24
        phase = 0 if entering else (length - source.length) % 9
        yield from dashed_parts(parts, solid, phase)


def dashed_parts(parts, solid, phase):
    """Clip a continuous dash schedule to disjoint offsets without painting the gaps."""
    position = 0
    start = solid + phase
    for part in parts:
        end = position + part.length
        if position < solid:
            yield substring(part, 0, min(solid - position, part.length))
        while start < end:
            stop = start + 3
            yield substring(part, max(0, start - position), min(stop - position, part.length))
            if stop > end:
                break
            start += 9
        position = end


def portal_stripe(source, tunnel, lateral, entering, length=28):
    """Match a surface stripe to the tunnel cross section in traffic order."""
    from scipy.interpolate import CubicHermiteSpline

    a, b = np.array((tunnel['pts'] if entering else tunnel['pts'][::-1])[:2])
    f = (b - a) / np.linalg.norm(b - a)
    tip = a + lateral * f[::-1] * [1, -1]
    line = source.reverse() if entering else source
    point = np.array(line.interpolate(length).coords[0])
    tangent = np.subtract(line.interpolate(length + 1).coords[0], point)
    join = CubicHermiteSpline([0, length], [tip, point], [-f, tangent])
    stripe = s.LineString([*join(np.arange(length)), *substring(line, length, line.length).coords])
    return stripe.reverse() if entering else stripe


def short_aprons(tile, road):
    """Keep the kerb flush between nearby crossings on the same road."""
    axis = s.LineString(road['pts'])
    crossings = polygons([p for slab in tile['structures'] for p in slab['polys']])
    for gap in s.get_parts(axis.difference(crossings)):
        # Two opposing 24 m fades make an artificial dip where neither
        # can reach full depth. Extend the flush surface over short gaps.
        if gap.length >= 24 or not all(
            crossings.distance(s.Point(p)) < 0.01 for p in (gap.coords[0], gap.coords[-1])
        ):
            continue
        yield from rings(gap.buffer(road['width'] / 2, cap_style='flat'))


def kerb_halo(m, tile):
    """Continue the ground coverage raster by two 25 cm cells on every side."""
    x0, y0, x1, y1 = tile['box']
    window = (x0 - .5, y0 - .5, x1 + .5, y1 + .5)
    pieces = []
    # Include diagonal neighbours and the base map outside a sparse build.
    # Read the fitted maps from the same Map cache as the local tile.
    for di, dj in itertools.product((-1, 0, 1), repeat=2):
        if not (di or dj):
            continue
        other = m.tile(tile['i'] + di, tile['j'] + dj)
        if not other:
            continue
        low = [other['roads'].get(k, []) for k in ('road', 'sett', 'trambed')]
        low.append(other['areas'].get('parking', []))
        for outer, *holes in itertools.chain.from_iterable(low):
            part = s.clip_by_rect(s.Polygon(outer, holes), *window)
            if not part.is_empty:
                pieces.append(part.buffer(0))
    return rings(s.union_all(pieces))


def kerb_joins(m, tile, tiles):
    """Supply the 25 m halo read by kerbDrop.fadeFrom across pilot seams."""
    x0, y0, x1, y1 = tile['box']
    halo = s.box(x0 - 25, y0 - 25, x1 + 25, y1 + 25)
    joins = []
    i, j = tile['i'], tile['j']
    for u, v in itertools.product(range(i - 1, i + 2), range(j - 1, j + 2)):
        if (u, v) == (i, j) or (u, v) not in tiles:
            continue
        neighbor = m.tile(u, v)
        for slab in neighbor.get('structures', []):
            joins.extend(slab['polys'])
        for layer in ('areas', 'roads'):
            joins.extend(neighbor[layer].get('bridge', []))
    return rings(polygons(joins).intersection(halo))


def join_slabs(first, second):
    """Restore tile cuts lost when a surveyed deck was simplified on one side."""
    seam = s.box(*first['box']).intersection(s.box(*second['box']))
    for a in first.get('structures', []):
        if a['level'] <= 0:
            continue
        for b in second.get('structures', []):
            if a['level'] != b['level']:
                continue
            for source, target in ((a, b), (b, a)):
                edge = polygons(source['polys']).intersection(seam)
                if edge.length == 0:
                    continue
                area = polygons(target['polys'])
                # The other slab can have extra vertices from lane cuts.
                # Test the whole connected interval for an anchor once.
                gaps = s.line_merge(edge.difference(area)).simplify(0)
                for cut in s.get_parts(gaps):
                    # Require an anchored end and a matching edge along the
                    # entire cut. Never bridge two unrelated nearby decks.
                    if cut.length < 1 or not area.intersects(cut) or not area.buffer(0.1).covers(cut):
                        continue
                    joined = s.snap(area, cut, 0.1)
                    if not joined.is_valid or not joined.covers(cut):
                        continue
                    if not joined.covers(area):
                        # Moving an end vertex onto the tile boundary can
                        # trim the slanted side next to it. Only add the
                        # missing sliver along the common edge.
                        patch = joined.difference(area)
                        if not cut.buffer(.1).covers(patch):
                            continue
                        joined = area.union(patch)
                    if joined.is_valid and joined.covers(cut) and area.difference(joined).is_empty:
                        area = joined
                        target['polys'] = rings(area, precision=None)


def deck_partition(surface, area, strips):
    # Clip both carriageways together. Rounding the first one before
    # subtracting it from a skew slab creates long pavement splinters.
    # Snap the overlay at the same precision used by rings().
    bed = s.union_all([polygons(surface.get('road', [])), *strips])
    asphalt = s.intersection(area, bed, grid_size=0.0001)
    # A strip can cover one slab and just touch another. In that case
    # the intersection includes a line or point as well as asphalt.
    # Subtract the original polygonal bed at exactly the same precision.
    pavement = s.difference(area, bed, grid_size=0.0001)
    surface.update(road=rings(asphalt), pavement=[] if 'continuation' in surface else rings(pavement))


def merge_paint(main, slip, axis, width, approach):
    """Two lanes and a slip road become three."""
    from scipy.interpolate import CubicHermiteSpline

    # The two incoming OSM lines end at the same node. Continue the
    # individual lane boundaries to the outgoing section instead.
    through = s.LineString(main['pts'])
    ramp = s.LineString(slip['pts'])
    end = np.array(axis.coords[0])
    tangent = np.subtract(axis.coords[1], end)
    tangent /= np.linalg.norm(tangent)
    normal = np.array([-tangent[1], tangent[0]])

    def connect(line, offset):
        prefix = substring(line, 0, line.length - 35)
        a = np.array(prefix.coords[-1])
        b = end + normal * offset
        v = a - prefix.coords[-2]
        length = np.linalg.norm(b - a)
        curve = CubicHermiteSpline([0, length], [a, b], [v / np.linalg.norm(v), tangent])
        return s.LineString([*prefix.coords[:-1], *curve(np.linspace(0, length, 36))])

    outside = connect(ramp.offset_curve(0.4 - slip['width'] / 2), 0.4 - width / 2)
    inside = connect(through.offset_curve(main['width'] / 2 - 0.4), width / 2 - 0.4)
    # Keep the slip's inside stripe on its own side of the nose.
    divider = connect(through.offset_curve(0.4 - main['width'] / 2), -width / 6)
    turn = ramp.offset_curve(slip['width'] / 2 - 0.4)

    # At the south end the two incoming lanes use the full surveyed
    # carriageway. Match the preceding edge's kerbs and tangent and
    # ease into the narrower section before the physical nose.
    def flare(line, offset):
        prior = s.LineString(approach['pts']).offset_curve(offset)
        a = np.array(prior.coords[-1])
        v = a - prior.coords[-2]
        rest = substring(line, 19, line.length)
        b = np.array(rest.coords[0])
        w = rest.coords[1] - b
        length = np.linalg.norm(b - a)
        curve = CubicHermiteSpline([0, length], [a, b], [v / np.linalg.norm(v), w / np.linalg.norm(w)])
        return s.LineString([*prior.coords[:-1], *curve(np.linspace(0, length, 20))[:-1], *rest.coords])

    right, left = approach['kerb']
    yield flare(inside, left - 0.4)
    yield outside
    divider = flare(divider, 0.4 - right)
    yield substring(turn, 0, turn.length - 38)
    # Work backwards from the first bridge dash so that neither lane
    # changes phase at the transition.
    for stripe, start in (
        (flare(connect(through, width / 6), (left - right) / 2), 0),
        (divider, divider.length - 35),
    ):
        if start:
            yield substring(stripe, 0, start)
        for at in np.arange(stripe.length - 9, start - 3, -9):
            if at + 3 > start:
                yield substring(stripe, max(start, at), at + 3)


def ramp_wall(parts, lidar, *, axis, offset, stop=0, min_drop=1.2):
    """Station the upper lip on the outer edge. The lower street supplies the foot."""
    lip = axis.offset_curve(offset)
    dist = np.arange(0, lip.length - stop, 1.0)
    if len(dist) < 10:
        return
    xy = np.array([lip.interpolate(d).coords[0] for d in dist])
    delta = np.gradient(xy, axis=0)
    inward = delta[:, ::-1] * [1, -1] / np.linalg.norm(delta, axis=1)[:, None]
    if offset < 0:
        inward *= -1
    foot = lidar(*(xy - 2.2 * inward).T)
    # Project onto the fitted centreline. Nearest start points switch
    # halfway through a segment and extrapolate crossfall around bends.
    centre = s.LineString([parts[0][2:4], *(p[6:8] for p in parts)])
    knots = np.r_[0, np.cumsum(np.linalg.norm(np.diff(centre.coords, axis=0), axis=1))]
    stations = s.line_locate_point(centre, s.points(xy))
    heights = np.array([parts[0][4:6], *(p[8:10] for p in parts)])
    top = np.interp(stations, knots, heights[:, 0]) / 100
    top -= 0.001 * offset * np.interp(stations, knots, heights[:, 1])
    # Connect the face to the existing bank only over sustained measured drops.
    from scipy.ndimage import label, median_filter

    foot = median_filter(foot, 7)
    groups, n = label(np.array(top) - foot > min_drop)
    for k in range(1, n + 1):
        idx = np.flatnonzero(groups == k)
        if len(idx) < 10:
            continue
        yield [
            {
                'x': xy[i, 0],
                'y': xy[i, 1],
                'hi': top[i],
                'lo': float(foot[i]),
                'back': (xy[i] + 2 * inward[i]).tolist(),
                'graded': True,
            }
            for i in (idx[::-1] if offset > 0 else idx)
        ]


def join_ramp_wall(run, slab, landing):
    """Close the high lip against the skew end of its own bridge.

    The metre-spaced wall samples can stop short of the slab. Meet it
    at both ends of the last transverse section. A joined wall retains
    the measured drop all the way to the abutment instead of tapering.
    """
    if slab.is_empty or slab.distance(s.Point(landing)) > .5:
        return
    tip, near = min(((run[0], run[1]), (run[-1], run[-2])),
                    key=lambda pair: np.hypot(pair[0]['x']-landing[0], pair[0]['y']-landing[1]))
    face = np.array([tip['x'], tip['y']])
    v = face - [near['x'], near['y']]
    length = np.linalg.norm(v)
    if length < .1 or abs((face-landing) @ v) > 2 * length:
        return
    u = v / length
    ends = []
    for p in (face, np.array(tip['back'])):
        beyond = p + 2*u
        hit = s.LineString([p - .5*u, beyond]).intersection(slab.boundary)
        if hit.is_empty or hit.geom_type != 'Point' or not slab.covers(s.Point(beyond)):
            return
        ends.append(np.array(hit.coords[0]))
    a, b = ends
    # Allow a small jog in the kerb line, never an open slot between spans.
    if not slab.buffer(.2).covers(s.LineString([a, b])):
        return
    along = np.dot(a-face, u) / length
    tip.update(x=a[0], y=a[1], hi=tip['hi'] + along*(tip['hi']-near['hi']), back=b.tolist(), joined=True)


def sloped_bank(run, lidar, photo):
    """Return one-metre ground sections for a bank visible in both surveys."""
    if np.median([p['hi'] - p['lo'] for p in run]) >= 2:
        return
    front = np.array([[p['x'], p['y']] for p in run])
    inward = (np.array([p['back'] for p in run]) - front) / 2
    points = front[:, None] + inward[:, None] * np.arange(-3, 2)[None, :, None]
    xy = points.reshape(-1, 2).T
    bare = lidar(*xy).reshape(len(run), -1)
    if not np.isfinite(bare).all() or np.quantile(np.max(np.abs(np.diff(bare, axis=1)), axis=1), .9) >= .85:
        return
    seen = photo(*xy).reshape(len(run), -1)
    same = np.abs(seen - bare) < .45
    visible = (same[:, :3].sum(axis=1) >= 2) & same[:, 3:].any(axis=1)
    smooth = (np.abs(np.diff(seen, axis=1)) < .9).all(axis=1)
    if np.mean(visible) >= .55 and np.mean(smooth) >= .7:
        return [dict(p, slope=np.round(section, 3).tolist()) for p, section in zip(run, bare)]


def outer_banks(walls):
    """Two diverging links can describe the same side of one abutment."""
    if len(walls) < 2:
        return walls
    runs = []
    for wall in walls:
        if not wall[0].get('graded'):
            continue
        front = np.array([[p['x'], p['y']] for p in wall])
        inward = (np.array([p['back'] for p in wall]) - front) / 2
        z = np.array([[p['hi'], p['lo']] for p in wall])
        runs.append((wall, s.LineString(front), front, inward, z))
    duplicate = set()
    for wall, line, front, inward, heights in runs:
        for _, other, xy, normals, z in runs:
            if line is other or line.distance(other) > 2:
                continue
            # The entire inner lip must follow the outer one in plan and
            # grade. A crossing or a short common end is not a duplicate.
            at = s.line_locate_point(other, s.points(front))
            feet = s.get_coordinates(s.line_interpolate_point(other, at))
            across = np.sum((front - feet) * inward, axis=1)
            if np.min(across) < 0 or np.median(across) < .05 or np.max(np.linalg.norm(front - feet, axis=1)) > 2:
                continue
            knots = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
            directions = np.column_stack([np.interp(at, knots, a) for a in normals.T])
            if np.min(np.sum(inward * directions, axis=1)) < .96:
                continue
            profile = np.column_stack([np.interp(at, knots, a) for a in z.T])
            if (np.abs(heights - profile) < [.25, 1]).all():
                duplicate.add(id(wall))
                break
    return [w for w in walls if id(w) not in duplicate]


def guard_shoulder(road, grades, fences):
    """Continue the crossfall to the surveyed crash barrier outside the kerb."""
    axis = s.LineString(road['pts'])
    kerb = axis.offset_curve(-road['kerb'][0])
    rail = min(
        (s.LineString(f['pts']) for f in fences if f['kind'] == 'guard_rail'),
        key=lambda line: line.hausdorff_distance(kerb),
    )
    if rail.hausdorff_distance(kerb) > 3:
        raise ValueError('Check the guard rail along the outer shoulder')
    if axis.project(s.Point(rail.coords[0])) > axis.project(s.Point(rail.coords[-1])):
        rail = rail.reverse()
    stations = np.linspace(0, rail.length, int(np.ceil(rail.length / 2)) + 1)
    chain = np.array([axis.project(s.Point(p[2:4])) for p in grades] + [axis.length])
    z = [p[4] for p in grades] + [grades[-1][8]]
    cross = [p[5] for p in grades] + [grades[-1][9]]
    section = []
    for d in stations:
        point = rail.interpolate(d)
        at = axis.project(point)
        slope = np.interp(at, chain, cross)
        height = np.interp(at, chain, z) + slope * axis.distance(point) / 10
        section.append([*np.round(point.coords[0], 3), round(height, 2), round(slope, 2)])
    for a, b in itertools.pairwise(section):
        yield [0, 1.15, *a, *b, 100, 100, 4]


def portal_face(tile, points):
    """Match the headwall to the existing terrace, removing narrow survey notches."""
    axis = s.LineString(points)
    tip = s.Point(points[0])
    candidates = []
    for terrace in tile.get('terraces', []):
        if terrace['label'] == 1:
            continue
        shape = polygons(terrace['polys'])
        for p in s.get_parts(axis.intersection(shape.boundary)):
            if p.geom_type == 'Point' and 0 < tip.distance(p) < 5:
                candidates.append((p, terrace, shape))
    if not candidates:
        raise ValueError('Check the tunnel headwall before extending its roof')
    front, terrace, shape = min(candidates, key=lambda item: tip.distance(item[0]))
    # Only straighten an almost rectangular slab with small bites at the
    # front. The full-width end wall then opens once across the bore.
    if shape.geom_type == 'Polygon' and not shape.interiors:
        face = shape.convex_hull.simplify(0.02)
        if (
            len(face.exterior.coords) == 5
            and face.area < 1.01 * shape.area
            and face.area < 300
            and face.boundary.distance(front) < 0.02
        ):
            terrace['polys'] = rings(face)
    return list(front.coords[0])


def portal_roof(points, scan, *, width=10.75):
    """Fit the exposed cap over the first covered section of a road tunnel."""
    tip, next_point = np.array(points[:2])
    forward = (next_point - tip) / np.linalg.norm(next_point - tip)
    right = forward[::-1] * [1, -1]
    # At the headwall the survey also sees the carriageway. Start past
    # the face and stop before the covered roof disappears into the hill.
    samples = np.arange(3, 14)
    xy = tip + samples[:, None, None] * forward + np.arange(-5, 6)[None, :, None] * right
    top = np.nanmedian(scan(*xy.reshape(-1, 2).T).reshape(len(samples), -1), axis=1)
    if not np.isfinite(top).all():
        raise ValueError('Missing tunnel roof in the photo mesh')
    # Median of pair slopes tolerates trees and equipment near the portal.
    i, j = np.triu_indices(len(samples), 1)
    slope = np.median((top[j] - top[i]) / (samples[j] - samples[i]))
    intercept = np.median(top - slope * samples)

    def at(d):
        return [*(tip + d * forward).round(3), round(100 * (intercept + d * slope), 2), 0]

    for a, b, wa, wb in [(5, 9, 0, 100), (9, 14, 100, 100), (14, 21, 100, 0)]:
        # Match the bore plus its walls. A wide cap over a narrow
        # tunnel can raise the adjoining carriageway at staggered mouths.
        yield [0, width / 2 + 1.125, *at(a), *at(b), wa, wb, 10]


# The approach reaches the receiving grade at 60 m and fades out by
# 72 m. An extra 8 m of survey improves the fit but is never drawn.
PORTAL_BLEND_END = 72


def portal_planes(grade, entrance, path, sample, *, width=10.75, slip=True):
    """Continue the exposed road's tangent onto the first tunnel cells."""
    tip = np.array(grade[6:8] if entrance else grade[2:4])
    delta = np.subtract(grade[6:8], grade[2:4])
    length = np.linalg.norm(delta)
    sign = 1 if entrance else -1
    direction = delta * (sign / length)
    z = grade[8] if entrance else grade[4]
    slope = sign * (grade[8] - grade[4]) / length

    def at(d):
        return [*(tip + d * direction).round(3), round(z + d * slope, 2), 0]

    if entrance and slip:
        # The slip lane and its short outer barrier run alongside the
        # through lanes right up to the face. Keep the opposite pier high.
        offset = (width / 2 + 4.625) * direction[::-1] * [1, -1]

        def shoulder(d):
            return [*(tip + d * direction + offset).round(3), *at(d)[2:]]

        for a, b, wa, wb in [(-18, -9, 0, 100), (-9, 2, 100, 100)]:
            yield [0, 2.4, *shoulder(a), *shoulder(b), wa, wb, 5]

    for a, b, wa, wb in [(-15, -6, 0, 100), (-6, 3, 100, 100)]:
        yield [0, width / 2 + 2.125, *at(a), *at(b), wa, wb, 1.5]

    # Rejoin the tunnel on the bend. The lattice near the outside
    # wheels can interpolate from the other bore. Use the centre track
    # to estimate the receiving grade and carry it across the lanes.
    from scipy.interpolate import CubicHermiteSpline
    from scipy.ndimage import gaussian_filter1d

    if path.length < PORTAL_BLEND_END or np.linalg.norm(tip - path.coords[0]) > 0.01:
        raise ValueError('Missing tunnel continuation')
    d = np.arange(0, min(80, path.length) + 1e-6, 2)
    xy = np.array([path.interpolate(i).coords[0] for i in d])
    grid = sample(*xy.T)
    if not np.isfinite(grid).all():
        raise ValueError('Tunnel grade must reach a valid floor')
    # Smooth the tangent through the mapped vertices without moving the mouth.
    padded = np.pad(xy, ((8, 8), (0, 0)), mode='reflect', reflect_type='odd')
    smooth = gaussian_filter1d(padded, 2, axis=0)[8:-8]
    target = np.polynomial.Polynomial.fit(d[-12:], grid[-12:] * 100, 1)
    profile = CubicHermiteSpline([0, 60], [z, target(60)], [slope, target.deriv()(60)])
    prev, weight = at(-3), 100
    for i, dist in enumerate(d[d <= PORTAL_BLEND_END]):
        point = [*smooth[i].round(3), round(float(profile(dist) if dist < 60 else target(dist)), 2), 0]
        u = np.clip((dist - 60) / 12, 0, 1)
        w = round(100 * (1 - u * u * (3 - 2 * u)), 3)
        # The bore has its own level. Use the same clearance as a deck
        # landing so the coarse grid cannot undo the fitted grade partway
        # round a bend. The longitudinal taper rejoins that grid at 72 m.
        yield [-1, width / 2 + 2.125, *prev, *point, weight, w, 10]
        prev, weight = point, w


# The lateral blend in terrain-banks.ts reaches 1.6 m from the wall.
# Keep the previous survey another 5 cm clear on both sides of a tile cut.
RAMP_TRIM = 1.65


def follows_outer_face(run, tile):
    """Keep a surveyed edge that already supports the whole ramp."""
    if not run[0].get('graded') or not tile.get('terraces'):
        return False
    front = np.array([[p['x'], p['y']] for p in run])
    # Look away from the carriageway, across a strip as wide as the
    # fitted bank. An edge under the road cannot replace its outer wall.
    outer = 2 * front - np.array([p['back'] for p in run])
    sections = s.linestrings(np.stack([front, outer], axis=1))
    bounds = s.box(*tile['box'])
    for terrace in tile['terraces']:
        if 'h' in terrace:
            continue
        area = polygons(terrace['polys'])
        if area.is_empty:
            continue
        edge = area.boundary.difference(bounds.boundary)
        if not s.intersects(edge, sections).all():
            continue
        hits = s.intersection(edge, sections)
        # A return, a corner or a change of side is not a continuous
        # supporting contour. Reject clipped ends and multiple crossings.
        if not (s.get_type_id(hits) == s.GeometryType.POINT).all():
            continue
        points = s.get_coordinates(hits)
        if np.all(np.abs(np.diff(np.linalg.norm(points-front, axis=1))) < .5):
            return True
    return False


def trim_overlaps(tile):
    # A previous survey terrace may occupy the same vertical face. Both
    # labels cannot own it. Retain the survey beyond the new cut.
    if not tile.get("terraces"):
        return
    for run in [*tile.get('corridorWalls', ()), *tile.get('corridorHalo', ())]:
        cut = s.LineString([(p['x'], p['y']) for p in run]).buffer(RAMP_TRIM)
        for t in tile['terraces']:
            if 'h' not in t and polygons(t['polys']).intersects(cut):
                t['polys'] = rings(polygons(t['polys']).difference(cut))
        tile['terraces'] = [t for t in tile['terraces'] if t['polys']]


def fit_axes(tiles, edges, width):
    """Fit the through lanes against the median, leaving turn bays on the right."""
    from scipy.ndimage import gaussian_filter1d

    roads = [polygons(t['roads'].get('road', [])) for t in tiles]
    roads.extend(
        polygons(st['deckSurface']['road'])
        for t in tiles
        for st in t.get('structures', [])
        if st['level'] > 0 and st.get('deckSurface', {}).get('road')
    )
    asphalt = s.union_all(roads)
    axis = s.LineString([p for edge in edges for p in edge['pts']])
    ends = np.cumsum([0] + [s.LineString(edge['pts']).length for edge in edges])
    dist = np.unique(np.r_[np.arange(0, axis.length, 2.0), ends])
    points = np.array([axis.interpolate(d).coords[0] for d in dist])
    delta = np.gradient(points, dist, axis=0)
    right = delta[:, ::-1] * [1, -1] / np.linalg.norm(delta, axis=1)[:, None]
    shifts = []
    for p, r in zip(points, right):
        reach = s.LineString([p, p - r * width]).intersection(asphalt)
        left = next((g.length for g in s.get_parts(reach) if g.distance(s.Point(p)) < 0.01), width)
        shifts.append(np.clip(width / 2 - left, 0, 2))
    offsets = gaussian_filter1d(shifts, 4, mode='nearest')
    offsets *= np.clip(dist / 12, 0, 1)
    fitted = points + offsets[:, None] * right
    axes = {}
    for edge, a, b in zip(edges, ends, ends[1:]):
        keep = (dist >= a) & (dist <= b)
        axes[edge['id']] = {
            'pts': np.round(fitted[keep], 4).tolist(),
            'width': width,
            'middle': round(float(np.median(offsets[keep])), 3),
        }
    return axes


def straighten_bed(bed, seam, length):
    """Remove short survey spurs along the straight side of the open cutting."""
    for polygon in bed:
        ring = polygon[0]
        # Start at the tile boundary and follow each side out to the bend.
        # Pin the endpoints, especially the shared vertex in the other tile.
        for direction in (1, -1):
            start = next(
                (
                    i
                    for i, p in enumerate(ring)
                    if abs(p[1] - seam.y) < 0.001
                    and abs(p[0] - seam.x) < 4
                    and ring[(i + direction) % len(ring)][1] > seam.y
                ),
                None,
            )
            if start is None:
                continue
            ordered = [ring[(start + direction * i) % len(ring)] for i in range(len(ring))]
            end = next((i for i, p in enumerate(ordered) if s.Point(p).distance(seam) > length), None)
            if end is None or end < 3:
                continue
            line = s.LineString(ordered[: end + 1]).simplify(1.15)
            new = [list(p) for p in line.coords] + ordered[end + 1 :]
            ring[:] = new[::direction]


def tram_cutting(tile, neighbour, crossing, lidar):
    """Continue both exposed tracks through the tile seam before easing out."""
    continuation = {}
    for rail in neighbour['rails']:
        if rail['kind'] == 'tram':
            pts = rail['pts']
            continuation[tuple(pts[0])] = pts
            continuation[tuple(pts[-1])] = pts[::-1]
    for rail in tile['rails']:
        line = s.LineString(rail['pts'])
        if rail['kind'] != 'tram' or rail.get('tunnel') or line.distance(crossing) > 12:
            continue
        if crossing.distance(s.Point(line.coords[-1])) < crossing.distance(s.Point(line.coords[0])):
            line = s.reverse(line)
        if line.coords[-1] not in continuation:
            continue
        onward = continuation[line.coords[-1]]
        if 'trambed' in neighbour.get('roads', {}):
            straighten_bed(neighbour['roads']['trambed'], s.Point(onward[0]), 14)
        line = s.LineString([*line.coords, *onward[1:]])
        # Keep the surveyed trunks, but leave room for moving trams.
        # Crown estimates from the canopy raster can span both tracks.
        exposed = substring(line, 0, 66)
        for target in (tile, neighbour):
            for tree in target.get('trees', []):
                room = exposed.distance(s.Point(tree[:2])) - 1.65
                tree[4] = min(tree[4], max(1.5, room))
        d = np.linspace(0, min(line.length, 66.0), 34)
        xy = np.array([line.interpolate(i).coords[0] for i in d])
        # Ignore the noisy first few metres at the mouth. Fit a smooth
        # grade through the cutting and carry it back to the tunnel lip.
        z = np.polynomial.Polynomial.fit(d[2:], lidar(*xy[2:].T), 4)(d)
        xy = np.vstack([xy[0] - 1.5 * (xy[1] - xy[0]), xy])
        z = np.r_[z[0] - 1.5 * (z[1] - z[0]), z]
        profile = [[*p.round(3), round(h * 100, 2), 0] for p, h in zip(xy, z)]
        u = np.clip((len(profile) - 1 - np.arange(len(profile))) / 10, 0, 1)
        weight = np.round(100 * u * u * (3 - 2 * u), 2)
        for i, (a, b) in enumerate(itertools.pairwise(profile)):
            segment = s.LineString([a[:2], b[:2]])
            for target in (tile, neighbour):
                if segment.distance(s.box(*target['box'])) < 5.2:
                    target.setdefault('magistrala', []).append([0, 2.15, *a, *b, weight[i], weight[i + 1], 4.0])


def tram_underpass(west, east, services, lidar, invert):
    """Fill the gap between the exposed rails with the actual scheduled paths."""
    tunnels = [next(st for st in tile['structures'] if st['level'] == -1) for tile in (west, east)]
    bore = s.union_all([polygons(t['polys']) for t in tunnels])
    tips = [
        {
            tuple(p)
            for rail in tile['rails']
            if rail['kind'] == 'tram'
            for p in (rail['pts'][0], rail['pts'][-1])
            if bore.distance(s.Point(p)) < 18
        }
        for tile in (west, east)
    ]
    routes = {}
    for service in services:
        start = None
        for i, p in enumerate(service['pts']):
            if tuple(p) not in tips[0] | tips[1]:
                continue
            if start is not None:
                pts = service['pts'][start : i + 1]
                if tuple(p) in tips[0]:
                    pts = pts[::-1]
                if tuple(pts[0]) in tips[0] and tuple(pts[-1]) in tips[1]:
                    route = s.LineString(pts)
                    if route.length < 2 * bore.length and route.intersects(bore):
                        routes[tuple(pts[0])] = route
            start = i
    if len(routes) != 2 or len({r.coords[-1] for r in routes.values()}) != 2:
        raise ValueError('Missing paired tram services through the tunnel')

    # The surveyed bore is offset from the line used by the moving tram.
    # Fit the mask before tile clipping so both bogies stay on the lower level.
    envelope = s.union_all([r.buffer(2.45, cap_style='flat') for r in routes.values()])
    ends = np.array([[r.coords[0], r.coords[-1]] for r in routes.values()])
    z0, z1 = np.median(lidar(*ends.reshape(-1, 2).T).reshape(2, 2), axis=0)
    for tile, tunnel in zip((west, east), tunnels):
        bounds = s.box(*tile['box'])
        tunnel['polys'] = rings(envelope.intersection(bounds))
        for route in routes.values():
            (line,) = lines(route.intersection(bounds))
            tile['deckRails'].append({'level': -1, 'pts': line, 'rail': True})
            tile['rails'].append({'kind': 'tram', 'tunnel': True, 'pts': line})
            # Carry the floor to the exposed ends. The central low point
            # comes from the original below-ground height lattice.
            d = np.linspace(0, route.length, 20)
            u = d / route.length
            z = invert + np.where(
                u < 0.57, (z0 - invert) * (1 - u / 0.57) ** 2, (z1 - invert) * ((u - 0.57) / 0.43) ** 2
            )
            profile = [[*np.round(route.interpolate(v).coords[0], 3), round(h * 100, 2), 0] for v, h in zip(d, z)]
            tile.setdefault('magistrala', []).extend([-1, 4.0, *a, *b] for a, b in itertools.pairwise(profile))
