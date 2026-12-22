"""Recover a buried pedestrian route only from surveyed points on both levels.

The laser can follow an embankment across the whole opening. The ZPS
construction lines, in contrast, distinguish the two toes of the
abutments, the edges of the lower pavement and the lips of the deck.
"""

from collections import defaultdict

import numpy as np
import shapely as s
from terrain_bridge_stairs import deck_contacts
from terrain_edges import polygons, rings
from terrain_quays import ground_obstacles, surface_heights
from terrain_survey import survey_lines
from terrain_wing_walls import abutment, bearing_seats, embankments, fit_bank, replace_wing_traces

LINES = {'010000030002': 'boundary', '010000030402': 'kerb', '010000019902': 'railing',
         '010000032302': 'inner'}


def buried(line, a, b, ground):
    """Screen for high fill between two open stretches of the same low path."""
    if b - a > 48 or min(a, line.length - b) < 6:
        return
    lo, hi = max(0, a-24), min(b+24, line.length)
    d = np.linspace(lo, hi, int((hi-lo)*2)+2)
    xy = s.get_coordinates(s.line_interpolate_point(line, d))
    ground_z = ground(*xy.T)
    if not np.isfinite(ground_z).all():
        return
    top = np.median(ground_z[(d >= a) & (d <= b)])
    low = [np.quantile(ground_z[k], .15) for k in (d < a-5, d > b+5)]
    if abs(low[0] - low[1]) > 1 or max(low) > top - 1.25:
        return
    return d, xy, ground_z, top, np.mean(low)


def segments(lines, point, reach):
    """Only original edges, never a chord across a bend or a split level."""
    for line in lines:
        if line.distance(point) > reach:
            continue
        coords = s.get_coordinates(line, include_z=True)
        for start, end in zip(coords, coords[1:]):
            edge = np.array([start, end])
            if np.isfinite(edge).all() and s.LineString(edge).distance(point) <= reach:
                yield edge


def through_edges(lines, centre, along, cross, half, floor, reach):
    for edge in segments(lines, s.Point(centre), reach):
        offsets = edge[:, :2] - centre
        distances = offsets @ along
        if distances.min() > -half or distances.max() < half:
            continue
        sides = offsets @ cross
        if abs(sides[1] - sides[0]) > np.ptp(distances) * .16:
            continue
        if abs(edge[:, 2].mean() - floor) > 3 or np.ptp(edge[:, 2]) > .8:
            continue
        yield sides.mean(), edge[np.argsort(distances)]


def side_opening(line, a, b, survey, floor):
    """A pavement beside the road under a deck. One surveyed toe is
    continuous. At each end another kerb runs across the low pavement
    while a steep return climbs from the same corner to the high bank.
    """
    points = s.get_coordinates(s.line_interpolate_point(line, [a, b]))
    along = (points[1] - points[0]) / (b-a)
    if np.linalg.norm(along) < .99 or b-a < 6:
        return
    along /= np.linalg.norm(along)
    across = along[::-1] * [1, -1]
    centre, half = points.mean(axis=0), (b-a)/2
    matches = []
    for side, toe in through_edges(survey['kerb'], centre, along, across, half/2, floor, 5):
        if not 1.3 < abs(side) < 4.5 or np.max(abs(toe[:, 2]-floor)) > .45:
            continue
        if np.max(abs((toe[:, :2]-points) @ along)) > 2.25:
            continue
        high, low = [], []
        for count, corner in enumerate(toe, 1):
            for edge in segments(survey['kerb'], s.Point(corner), .25):
                start, end = sorted(edge, key=lambda p: np.linalg.norm(p-corner))
                if np.linalg.norm(start-corner) > .25:
                    continue
                v = end[:2]-corner[:2]
                width, grade = (v @ across)*np.sign(side), end[2]-corner[2]
                if abs(v @ along) > .5*abs(width):
                    continue
                if 1 < width < 7 and max(3., width*1.25) < grade < 11:
                    high.append(end)
                if -7 < width < -abs(side)-1 and abs(end[2]-floor) < .4 and abs(grade) < .4:
                    low.append(end)
            if len(high) != count or len(low) != count:
                break
        else:
            top, edge = np.array(high), np.array(low)
            if np.ptp(top[:, 2]) < .7 and np.ptp(edge[:, 2]) < .4:
                matches.append((toe, edge, top))
    if len(matches) == 1:
        return matches[0]


def opening(line, a, b, survey, floor):
    """Match both abutments and the intervening kerb to the same pair of headwalls."""
    points = s.get_coordinates(s.line_interpolate_point(line, [a, b]))
    along = (points[1] - points[0]) / (b-a)
    if np.linalg.norm(along) < .99:
        return
    along /= np.linalg.norm(along)
    cross = along[::-1] * [1, -1]
    centre = points.mean(axis=0)
    args = centre, along, cross, (b-a)/2, floor
    walls = list(through_edges(survey['boundary'], *args, 16))
    kerbs = list(through_edges(survey['kerb'], *args, 5))
    matches = []
    for side, near in walls:
        if not .9 < abs(side) < 4 or np.max(abs(near[:, 2] - floor)) > .6:
            continue
        # The lower transport edge must back up the construction survey
        # at both ends. A single low line can belong to a ditch or a drain.
        guide = [edge for u, edge in kerbs if 1.4 <= abs(side-u) <= 6 and abs(u) < abs(side)
                 and abs(edge[:, 2] - near[:, 2]).max() < .32
                 and abs((edge[:, :2] - near[:, :2]) @ along).max() < 3]
        if not guide:
            continue
        for offset, far in walls:
            if side * offset >= 0 or not 4 <= abs(side-offset) <= 16:
                continue
            if np.max(abs((far[:, :2] - near[:, :2]) @ along)) > 5:
                continue
            ends = np.stack((near, far), axis=1)
            shape = s.Polygon(ends[[0, 0, 1, 1], [0, 1, 1, 0], :2])
            if not shape.is_valid or not shape.buffer(-.8).contains(s.LineString(points)):
                continue
            lips = []
            for mouth in ends:
                choices = []
                for raised in segments(survey['elevated'], s.Point(mouth[0, :2]), 1.5):
                    height = raised[:, 2].mean()
                    if not 2.9 < height - floor < 12 or np.ptp(raised[:, 2]) > 1:
                        continue
                    edge = s.LineString(raised)
                    error = max(edge.distance(s.Point(p)) for p in mouth)
                    if error < 1:
                        across = mouth[1, :2] - mouth[0, :2]
                        choices.append((error, height, raised[np.argsort(raised[:, :2] @ across)]))
                if not choices:
                    break
                lips.append(min(choices, key=lambda match: match[:2])[2])
            if len(lips) == 2 and abs(lips[0][:, 2].mean() - lips[1][:, 2].mean()) < 1:
                matches.append((ends, np.array(lips)))
    if len(matches) == 1:
        return matches[0]


def walkway(line, obs, old, ends, obstacles):
    """Carry the lower path through the fill, fading onto the actual open ground."""
    d, xy, ground, _, _ = obs
    z = ends[:, 0, 2]
    near = ends[:, 0, :2]
    limits = s.line_locate_point(line, s.points(near))
    if limits[1] - limits[0] < 6:
        return
    grade = np.interp(d, limits, z)
    inside = (d >= limits[0]) & (d <= limits[1])
    if not np.isfinite(old).all() or np.sum(inside & (old > grade + 2)) < 6:
        return
    # Require several consecutive observed points at the level of the
    # lower survey on each side, beyond the abutments and any blending.
    agrees = (abs(ground - grade) < .55) & (abs(old - ground) < .35) & (abs(old - grade) < .55)
    centres = np.flatnonzero(np.convolve(agrees, np.ones(7), mode='valid') == 7) + 3
    before, after = centres[d[centres] < limits[0]-3], centres[d[centres] > limits[1]+3]
    if not len(before) or not len(after):
        return
    i, j = before[-1], after[0]
    if np.any((old - grade > 1) & ((d < d[i]) | (d > d[j]))):
        return
    anchors = s.get_coordinates(s.line_interpolate_point(line, limits))
    if np.max(np.linalg.norm(near-anchors, axis=1)) > 3.75:
        return
    # Retain the mapped centre through the opening, including on an
    # oblique approach. Beyond each mouth rejoin the original path.
    pts = np.vstack((xy[i], anchors, xy[j]))
    path = s.LineString(pts)
    if not path.is_simple or s.distance(s.points(xy[i:j+1]), path).max() > 1.15:
        return
    radius = min(4.5, path.distance(obstacles)-.25) if not obstacles.is_empty else 4.5
    if radius < 3:
        return
    samples = np.column_stack((pts, np.r_[old[i], z, old[j]]))
    return dict(w=round(2*radius, 2), feather=1., pts=samples.round(4).tolist())


def retained_walk(line, obs, old, corners, deck, obstacles, survey, region):
    """Keep the back of the wall on the high bank, its face on the low
    boundary, and end the correction on the unchanged pavement."""
    toe, edge, top = corners
    d, xy, ground, _, floor = obs
    if not np.isfinite(old).all() or np.max(abs(deck.mean()-top[:, 2])) > 1.65:
        return
    middle = (toe+edge)/2
    lo, hi = s.line_locate_point(line, s.points(middle[:, :2]))
    if hi-lo < 5 or s.distance(s.points(middle[:, :2]), line).max() > .85:
        return
    inside = (lo < d) & (d < hi)
    if np.sum(inside & (old > floor+1.15)) < 5:
        return
    outside = (abs(ground-floor) < .45) & (abs(old-ground) < .32) & (abs(old-floor) < .45)
    ends = np.flatnonzero(np.convolve(outside, np.ones(3), mode='valid') == 3) + 1
    before, after = ends[d[ends] < lo-3], ends[d[ends] > hi+3]
    if not len(before) or not len(after):
        return
    i, j = before[-1], after[0]
    if max(lo-d[i], d[j]-hi) > 5:
        return
    wall, wings = abutment(corners, survey, region, obstacles)
    frame = s.Polygon([(q['x'], q['y']) for q in wall]+[q['back'] for q in wall[::-1]])
    if not frame.is_valid:
        return
    limits = s.line_locate_point(line, s.points([[q['x'], q['y']] for q in (wall[0],wall[-1])]))
    # Continue on the actual pavement centre through the wall returns.
    # Tapering back to the mapped line at the corner leaves a ridge on
    # the outer half of the footway at an oblique entrance.
    offset = middle[:, :2]-s.get_coordinates(s.line_interpolate_point(line, [lo, hi]))
    def extend(k, sign, limit, shift):
        while (0 < k < len(xy)-1 and outside[k+sign] and (d[k]-limit)*sign < 2):
            point = s.Point(xy[k+sign]+shift)
            if not obstacles.is_empty and point.distance(obstacles) < 1.65:
                break
            k += sign
        return k
    i = extend(i, -1, limits[0], offset[0])
    j = extend(j, 1, limits[1], offset[1])
    pts = np.vstack((np.r_[xy[i]+offset[0], old[i]], middle, np.r_[xy[j]+offset[1], old[j]]))
    path = s.LineString(pts[:, :2])
    if (not path.is_simple or (not obstacles.is_empty and path.distance(obstacles) < 1.4) or
            s.distance(s.points(xy[i:j+1]), path).max() > .9):
        return
    # An oblique corner needs the full sill width outside the wall,
    # including the ends of the old terrace which cuts across it.
    radius = np.max(np.linalg.norm(middle[:, :2]-toe[:, :2], axis=1))+.7
    mask = path.buffer(radius+.1).difference(frame.buffer(.1)).difference(obstacles.buffer(.08))
    if not mask.contains(path):
        return
    return dict(w=round(2*radius, 3), feather=.65, pts=pts.round(4).tolist(),
                footprint=rings(mask, precision=None)), wall, wings


def extend_deck(slab, ends, roof, bridge):
    """Carry the measured earth shoulders out to the lips. Keep the original lane profile."""
    surface = slab.get('deckSurface')
    if not surface or not surface.get('road'):
        return
    mask = polygons(slab['polys'])
    apron = s.Polygon(ends[[0, 0, 1, 1], [0, 1, 1, 0], :2])
    if not mask.intersects(apron) or not apron.is_valid:
        return
    extra = apron.difference(mask)
    if extra.area < 5 or np.max(roof) > np.min(bridge) + .25:
        return
    centres = ends[:, :, :2].mean(axis=1)
    across = (ends[:, 1, :2] - ends[:, 0, :2]).mean(axis=0)
    normal = across[::-1] * [1, -1] / np.linalg.norm(across)
    if normal @ (centres[1]-centres[0]) < 0:
        normal *= -1
    mid = centres.mean(axis=0)
    limits = (centres-mid) @ normal
    if not limits[0] < -4 < 4 < limits[1]:
        return
    # The span's height samples are inside the existing deck. The
    # added strips have a linear embankment profile on either side.
    section = s.LineString(centres)
    bed = section.intersection(mask)
    if bed.is_empty or bed.length < 2:
        return
    span = (s.get_coordinates(bed) - mid) @ normal
    lo, hi = span.min(), span.max()
    if lo - limits[0] < 1 or limits[1] - hi < 1:
        return
    # Float32 mesh vertices on a polygon edge may lie just outside it.
    # Give the sampler a margin, keeping the drawn outline exact and
    # the original deck entirely out of the embankment profile.
    support = apron.buffer(.08, join_style='mitre').difference(mask)
    outer = (s.get_coordinates(support)-mid) @ normal
    d = np.array([outer.min()-.1, limits[0], lo, hi, limits[1], outer.max()+.1])
    xyz = np.column_stack((mid + d[:, None]*normal, [roof[0], roof[0], bridge[0], bridge[-1], roof[1], roof[1]]))
    slab.setdefault('ramps', []).append(dict(w=round(float(2*np.linalg.norm(across)+4), 2),
        pts=xyz.round(4).tolist(), footprint=rings(support, precision=None)))
    slab['polys'] = rings(mask.union(apron), precision=None)
    surface['grass'] = rings(polygons(surface.get('grass', [])).union(extra), precision=None)
    surface.setdefault('abutments', []).append(dict(ends=ends.round(4).tolist(), roof=roof.round(3).tolist()))
    return True


def channel_bank(tile, ramp, ends, guides, ground, obstacles):
    """Rejoin a railing cut by the street above a lower path. Require a
    continuous measured rail, and a second continuous low surface on its
    far side. Do not extrapolate a drop from the railing alone."""
    near, far = ends[:, 0], ends[:, 1]
    walk = s.LineString([p[:2] for p in ramp['pts']])
    along = near[1, :2]-near[0, :2]
    along /= np.linalg.norm(along)
    normal = along[::-1]*[1, -1]
    if normal @ (far[0, :2]-near[0, :2]) < 0:
        normal *= -1
    for guide in guides:
        if guide.length < walk.length or guide.distance(walk) > 5:
            continue
        limits = s.line_locate_point(guide, s.points(near[:, :2]))
        if limits[0] > limits[1]:
            guide, limits = s.reverse(guide), guide.length-limits
        if limits[1]-limits[0] < walk.length*.65 or min(limits[0], guide.length-limits[1]) < 4:
            continue
        ds = np.linspace(limits[0]-4, limits[1]+4, int(limits[1]-limits[0])+10)
        rail = s.get_coordinates(s.line_interpolate_point(guide, ds), include_z=True)
        z = np.interp(ds, limits, near[:, 2])
        xy = rail[:, :2]
        width = (xy-near[0, :2]) @ normal
        if not (np.isfinite(rail).all() and np.all(abs(rail[:, 2]-z-1.05) < .35) and
                width.min() > 2 and np.all(np.diff(xy @ along) > .7)):
            continue
        # A channel at the foot of the wall should be visible to the
        # laser on a strip below the lip, clear of the far abutment.
        if np.max((xy-far[0, :2]) @ normal) > -3.4:
            continue
        rows = [ground(*(xy+w*normal).T) for w in (2.3, 2.7, 3.1)]
        lower = np.median(np.asarray(rows, dtype=float), axis=0)
        if (not np.isfinite(lower).all() or np.ptp(lower) > .65
                or not np.all((z-lower > 1.) & (z-lower < 3.5))):
            continue
        front = xy+.1*normal
        back = front-3.1*normal
        patch = s.Polygon(np.vstack((front, back[::-1]))).buffer(2.7)
        if not s.box(*tile['box']).contains(patch) or patch.intersects(obstacles):
            continue
        radius = min(ramp['w']/2, walk.distance(s.LineString(front))-.12)
        if radius < 2:
            continue
        # Only bridge a gap between actual ends of the same ground rail.
        tips = []
        for fence in tile.get('fences', []):
            if fence['kind'] != 'railing' or fence.get('level'):
                continue
            for pt in (fence['pts'][0], fence['pts'][-1]):
                t = guide.project(s.Point(pt))
                if limits[0] < t < limits[1] and s.Point(pt).distance(guide) < .18:
                    tips.append((t, pt, fence))
        if len(tips) != 2 or tips[0][2] is tips[1][2]:
            continue
        (a, start, fence), (b, end, _) = sorted(tips, key=lambda x: x[0])
        if b-a < 3 or s.hausdorff_distance(s.LineString([start, end]), s.LineString(
                s.get_coordinates(s.line_interpolate_point(guide, np.linspace(a, b, 13))))) > .2:
            continue
        for _, _, tip in tips:
            tip.update(quay=True, look=1)
        tile['fences'].append(dict(fence, pts=[start, end]))
        ramp['w'] = round(2*radius, 3)
        # Under a bridge the buffered path can overlap the surveyed
        # verge. Follow the measured kerb up to the strip at the rail.
        strip = s.Polygon(np.vstack((front, near[::-1, :2]))).buffer(0)
        areas, roads = tile.setdefault('areas', {}), tile.get('roads', {})
        grass = polygons(areas.get('dtm_green', [])).intersection(strip)
        if roads.get('dirt') and not grass.is_empty:
            roads['dirt'] = rings(polygons(roads['dirt']).difference(grass), precision=None)
        areas.setdefault('ipr_lawn', []).extend(rings(strip, precision=None))
        blend = np.minimum(1, np.minimum(ds-ds[0], ds[-1]-ds)/3)
        return [dict(x=x, y=y, lo=round(lo, 3), hi=round(hi, 3), foot=2.65,
                     back=rear.round(4).tolist(), shelf=round(weight, 3))
                for (x,y), rear, lo, hi, weight in zip(front.round(4), back, lower, z, blend, strict=True)]


def write_floor(tile, ramp, path):
    ramp['walk'] = True
    tile.setdefault('quayWalks', []).append(ramp)
    # The original survey profiles are applied *after* ground fitting.
    # Limit only overhanging ground ends that can reach the lower walk.
    for p in tile.get('magistrala', []):
        if p[0] or len(p) != 10:
            continue
        for i in (2, 6):
            if s.Point(*p[i:i+2]).distance(path) < p[1] + 3 + ramp['w']/2:
                p.extend([None, None, 2.4])
                break


def passages(m, tiles, region, ground, out, missing, *, survey=None):
    """Repair only a complete opening inside a tile with both surveys and clear approaches."""
    candidates = []
    for way, level, line, a, b in missing:
        obs = buried(line, a, b, ground)
        if obs is None:
            continue
        key = m.tile_of(*line.interpolate((a+b)/2).coords[0])
        tile = tiles.get(key)
        if not tile or not region.contains(s.LineString(obs[1])):
            continue
        candidates.append((key, way, level, line, a, b, obs))
    if not candidates:
        return {}
    if survey is None:
        axes = [s.LineString(r[-1][1]) for r in candidates]
        survey = survey_lines(m, axes, LINES, 16, raised='elevated')
    pending, query = [], []
    for key, way, level, line, a, b, obs in candidates:
        tile = tiles[key]
        slab = next((t for t in tile['structures'] if t['level'] == level), None)
        if not slab:
            continue
        match = opening(line, a, b, survey, obs[-1]) if obs[3]-obs[-1] > 2.8 else None
        side = None if match else side_opening(line, a, b, survey, obs[-1])
        if not (match or side):
            continue
        footprint = s.convex_hull(s.MultiPoint(np.vstack(side if side else match[0])[:, :2]))
        if not region.contains(footprint) or not s.box(*tile['box']).contains(footprint):
            continue
        obstacles = ground_obstacles(tile, overhead=level if side else None)
        # A railway normally continues on the bank behind its own
        # abutment. Test clearance across the actual lowered opening.
        walk = s.convex_hull(s.MultiPoint(np.vstack(side[:2])[:, :2])) if side else footprint
        if walk.intersects(obstacles) or any(
                footprint.distance(s.LineString([p[:2] for p in r['pts']])) < r['w']/2 for r in tile.get('quayWalks', [])):
            continue
        points = s.get_coordinates(s.line_interpolate_point(line, np.linspace(a, b, 5)[1:-1]))
        pending.append((key, way, slab, line, obs, match, side, obstacles))
        query.extend([[p, p, level] for p in points.tolist()])
    if not pending:
        return {}
    decks = np.array(deck_contacts(out, query), float)[:, 2].reshape(-1, 3)
    surfaces = surface_heights(out, [row[4][1] for row in pending])
    changes = defaultdict(list)
    for (key, way, slab, line, obs, match, side, obstacles), levels, old in zip(pending, decks, surfaces, strict=True):
        if not np.isfinite(levels).all() or min(levels)-obs[-1] < 3.:
            continue
        tile = tiles[key]
        owner = s.box(*tile['box']).intersection(region)
        if side:
            fit = retained_walk(line, obs, old, side, levels, obstacles, survey, owner)
            if not fit:
                continue
            ramp, wall, wings = fit
            z = side[0][:, 2]
        else:
            ends, lips = match
            ramp = walkway(line, obs, old, ends, obstacles)
            if not ramp or abs(levels - obs[3]).max() > .85:
                continue
            z = ends[:, 0, 2]
        path = s.LineString([pt[:2] for pt in ramp['pts']])
        patch = path.buffer(ramp['w']/2+.05)
        if not region.contains(patch) or not s.box(*tile['box']).contains(patch):
            continue
        if side:
            wall[0]['abutment'] = True
            tile.setdefault('corridorWalls', []).append(wall)
            seats = list(bearing_seats(wall, polygons(slab['polys'])))
            if seats:
                slab.setdefault('bearingSeats', []).extend(seats)
            replace_wing_traces(tile, wings)
            fit_bank(key, tile, wings, ground, obstacles, owner, out, wall=wall)
        else:
            if not extend_deck(slab, ends, lips[:, :, 2].mean(axis=1), levels):
                continue
            # The canopy raster includes the slope above the path.
            # Do not place trees on the floor through the roof.
            covered = s.convex_hull(s.MultiPoint(np.vstack(ends)[:, :2]))
            areas = tile.setdefault('areas', {})
            areas.setdefault('no_trees', []).extend(rings(covered.buffer(.8)))
            bank = channel_bank(tile, ramp, ends, survey.get('railing', []), ground, obstacles)
            if bank:
                tile.setdefault('corridorWalls', []).append(bank)
            road = polygons(slab['deckSurface']['road'])
            strips = []
            for wall, strip in embankments(ends, lips, slab['ramps'][-1], road, ground, owner, obstacles):
                # The low grade covers the path right up to the wall.
                # Never apply it to the bank behind the same face.
                strips.append(strip)
                tile.setdefault('corridorWalls', []).append(wall)
            if strips:
                banks = s.union_all(strips)
                ramp['footprint'] = rings(patch.difference(banks.buffer(.08)), precision=None)
                slab['deckSurface'].setdefault('backfill', []).extend(rings(banks.simplify(.02)))
                areas.setdefault('ipr_lawn', []).extend(rings(banks.difference(road)))
                fit_bank(key, tile, strips, ground, obstacles, owner, out, opening=covered)
        write_floor(tile, ramp, path)
        changes[key].append(dict(way=way, deck=float(levels[1]), height=float(z.mean()),
                                 length=path.length, abutments=1 if side else 2))
    return changes
