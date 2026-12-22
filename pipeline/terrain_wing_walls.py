"""Follow both surveyed edges of a wing wall away from an abutment.

The front edge often has short high points at the ends of the coping.
Use its plan and its two pavement contacts. Keep all the surveyed grades
of the falling crest. Leave the end alone if either trace is ambiguous.
"""

import gzip

import numpy as np
import shapely as s
from road_height_sources import DATA
from terrain_terrace_joins import load


def trace(lines, origin, outward, *, upper=False):
    """Continue through a unique end-to-end chain. Some surveys record
    the sloping crest separately from the wall's steep return."""
    reach = 25.
    edges = []
    for line in lines:
        if line.distance(s.Point(origin)) > reach:
            continue
        coords = s.get_coordinates(line, include_z=True)
        for a, b in zip(coords, coords[1:]):
            if not np.isfinite([a,b]).all():
                continue
            distance = (b[:2]-a[:2]) @ outward
            if abs(distance) < .75*np.linalg.norm(b[:2]-a[:2]) or abs(distance) < .02:
                continue
            edges.append((a,b) if distance > 0 else (b,a))
    pts = [origin]
    while True:
        candidates = [(np.linalg.norm(a-pts[-1]), a, b) for a,b in edges
                      if np.linalg.norm(a[:2]-pts[-1][:2]) <= (1 if upper and len(pts)==1 else .08)
                      and abs(a[2]-pts[-1][2]) <= (1 if upper and len(pts)==1 else .25)
                      and (b[:2]-pts[-1][:2]) @ outward > .02]
        if not candidates:
            break
        candidates.sort(key=lambda hit: hit[0])
        gap, a, b = candidates[0]
        if len(candidates) > 1 and candidates[1][0] < gap+.08:
            return
        if gap > .25:
            if (a[:2]-origin[:2]) @ outward < .05:
                return
            pts.append(a)
        if (b[:2]-origin[:2]) @ outward > reach:
            break
        pts.append(b)
        if upper and origin[2]-b[2] > 2.5 and not any(
                np.linalg.norm(u-b) < .15 and v[2] < b[2] for u,v in edges):
            break
    if len(pts) > 1:
        return np.array(pts)


def wing(toe, high, outward, survey):
    """Both lines must run toward a common, lower end on the same bank."""
    front = trace(survey['kerb'], toe, outward)
    if front is None:
        return
    back = trace([*survey['kerb'], *survey.get('inner', [])], high, outward, upper=True)
    if back is None or high[2]-back[-1, 2] < 2.5 or np.max(np.diff(back[:, 2])) > .5:
        return
    front = front[:np.argmin(np.linalg.norm(front[:, :2]-back[-1, :2], axis=1))+1]
    if abs(front[-1, 2]-toe[2]) > 1.25 or abs(front[-1, 2]-back[-1, 2]) > .8:
        return
    if np.linalg.norm(front[-1, :2]-back[-1, :2]) > 1.8 or (front[-1, :2]-toe[:2]) @ outward < 3:
        return
    if np.max(abs(front[:, 2]-toe[2])) > 2:
        return
    # Match the two lines by length. A separate set of vertices on the
    # crest should neither kink the face nor move its endpoints.
    def lengths(points):
        return np.r_[0, np.cumsum(np.linalg.norm(np.diff(points[:, :2], axis=0), axis=1))]
    a, b = lengths(front), lengths(back)
    count = int(np.ceil(max(a[-1], b[-1])))
    ds = np.unique(np.r_[np.linspace(0, 1, count+1), a/a[-1], b/b[-1]])
    ds = np.r_[0., ds[1:-1][(ds[1:-1] > .04/count) & (np.diff(ds)[1:] > .04/count)], 1.]
    low = np.column_stack([np.interp(ds, a/a[-1], col) for col in front.T])
    low[:, 2] = np.interp(ds, [0,1], front[[0,-1], 2])
    top = np.column_stack([np.interp(ds, b/b[-1], col) for col in back.T])
    depth = np.linalg.norm(top[:, :2]-low[:, :2], axis=1)
    if (depth.min() < .45 or depth.max() > 7 or min(top[:, 2]-low[:, 2]) < -.1
            or not s.Polygon(np.vstack([low[:, :2], top[::-1, :2]])).is_valid):
        return
    return low, top


def section(low, top, foot):
    return [dict(x=x, y=y, lo=round(z, 3), hi=round(h, 3), foot=round(w, 3), shelf=1., back=[a,b])
            for (x,y,z), (a,b,h), w in zip(low.round(4), top.round(4), foot, strict=True)]


def abutment(corners, survey, region, obstacles):
    toe, edge, top = corners
    delta = toe[1, :2]-toe[0, :2]
    length = np.linalg.norm(delta)
    ds = np.linspace(0., 1., int(np.ceil(length))+1)[:, None]
    widths = np.linalg.norm(edge[:, :2]-toe[:, :2], axis=1)
    wall = section(toe[0]+ds*(toe[1]-toe[0]), top[0]+ds*(top[1]-top[0]),
                   widths[0]+ds[:, 0]*(widths[1]-widths[0])-.65)
    runs = []
    for i, sign in enumerate((-1, 1)):
        pair = wing(toe[i], top[i], sign*delta/length, survey)
        if not pair:
            continue
        low, high = pair
        patch = s.Polygon(np.vstack((low[:, :2], high[::-1, :2])))
        if not region.contains(patch.buffer(4)) or patch.intersects(obstacles):
            continue
        add = section(low, high, np.full(len(low), min(3., widths[i]-.65)))[1:]
        wall = add[::-1]+wall if i == 0 else wall+add
        runs.append(pair)
    return wall, runs


def bearing_seats(wall, deck):
    """Return the outline of the support actually under the slab.

    The crest starts to descend on the wing, often before the corner of
    a skewed deck. Leave the surveyed wall alone. A short concrete seat
    on the overlap can meet the underside of the deck at render time.
    """
    front = np.array([(p['x'], p['y']) for p in wall])
    footprint = s.Polygon([*front, *(p['back'] for p in reversed(wall))])
    if not footprint.is_valid:
        return
    # Inset the sides slightly so they don't fight the fascia or stone.
    shape = footprint.intersection(deck).buffer(-.02, join_style='mitre')
    station = np.r_[0, np.cumsum(np.linalg.norm(np.diff(front, axis=0), axis=1))]
    for seat in s.get_parts(s.orient_polygons(shape)):
        if seat.area < .1:
            continue
        xy = s.get_coordinates(s.segmentize(seat.exterior, .5))[:-1]
        at = s.line_locate_point(s.LineString(front), s.points(xy))
        heights = np.interp(at, station, [p['hi'] for p in wall])
        yield np.column_stack((xy, heights)).round(4).tolist()


def replace_wing_traces(tile, wings):
    """A retaining wall may also be mapped as an ordinary wall on
    the slope. Draping both puts a second wall on top of the coping.
    Keep independent fences, cross walls and any line continuing past
    the measured work.
    """
    for front, back in wings:
        footprint = s.Polygon(np.vstack((front[:, :2], back[::-1, :2])))
        along = back[-1, :2] - back[0, :2]
        along /= np.linalg.norm(along)
        keep = []
        for wall in tile.get('walls', []):
            if wall['kind'] == 'wall' and not wall.get('name') and len(wall['pts']) >= 2:
                line = s.LineString(wall['pts'])
                delta = np.subtract(line.coords[-1], line.coords[0])
                if (line.length >= 1 and abs(delta @ along) > .9 * line.length
                        and footprint.covers(line)):
                    continue
            keep.append(wall)
        if 'walls' in tile:
            tile['walls'] = keep


def embankments(ends, lips, ramp, road, ground, owner, obstacles):
    """Keep the soil on each side of an opening at its own surveyed grade.

    The bridge mesh carries the strip directly over the lower path. Where
    the same two lips continue past both abutments, the high sides belong
    to the ground. The laser must see the bank over most of each strip.
    """
    profile = np.asarray(ramp['pts'])
    along = profile[-1, :2] - profile[0, :2]
    along /= np.linalg.norm(along)
    across = along[::-1] * [1, -1]
    if across @ (ends[0, 1, :2] - ends[0, 0, :2]) < 0:
        across *= -1
    avoid = obstacles.buffer(.2)
    for side, outward in enumerate((-across, across)):
        widths = (lips[:, side, :2] - ends[:, side, :2]) @ outward
        if widths.min() < 3 or widths.max() > 25:
            continue
        a, b = ends[:, side]
        length = np.linalg.norm(b[:2] - a[:2])
        t = np.linspace(0, 1, int(np.ceil(2 * length)) + 1)
        edge = a + t[:, None] * (b - a)
        # Lap the masonry over the edge of the soffit. The slab now
        # sees a supported edge instead of building a parapet down the
        # middle of the bank. Shorten sections at an approach road and
        # taper its neighbours into it without a notch.
        front = edge[:, :2] - .08 * outward
        width = widths[0] + t * (widths[1] - widths[0]) + .08
        if not avoid.is_empty:
            rays = s.linestrings(np.stack([front, front + width[:, None] * outward], axis=1))
            blocked = s.intersection(rays, avoid)
            reach = s.distance(s.points(front), blocked)
            width = np.fmin(width, reach)
            width = np.min(width[None, :] + .6 * length * abs(t[:, None] - t), axis=1)
        back = front + width[:, None] * outward
        strip = s.Polygon(np.vstack((front, back[::-1])))
        if (width.min() < 2 or not strip.is_valid or strip.intersects(obstacles)
                or not owner.contains(strip.buffer(.25))):
            continue
        # Follow the same crossfall as the roof. A long bank beside a
        # descending road must stay below its lowest supported pavement.
        z = np.interp(front @ along, profile[:, :2] @ along, profile[:, 2])
        xy = front[:, None] + np.linspace(.1, .9, 11)[None, :, None] * (back - front)[:, None]
        scan = ground(*xy.reshape(-1, 2).T).reshape(xy.shape[:2])
        if (not np.isfinite(scan).all() or np.mean(abs(scan - z[:, None]) < 1) < .75
                or np.min(z - edge[:, 2]) < 2):
            continue
        rows = s.linestrings(np.stack([front, back], axis=1))
        verge = np.clip(s.distance(rows, road) / 1.35, 0, 1)
        beneath = z + np.clip(np.quantile(scan, .2, axis=1) - z, -.6, 0) - .21
        top = beneath + verge * (z - .035 - beneath)
        wall = section(np.column_stack((front, edge[:, 2])), np.column_stack((back, top)),
                       np.ones(len(edge)))
        for station in wall:
            station['section'] = True
        yield wall, strip


def raise_fill(mesh, strips, opening, ground, obstacles, region):
    """The original cut for a bridge can leave a trench *behind* its
    supports. Recover only suppressed unlabelled vertices in the soil.
    Never raise the opening, other terraces, streets or a tile edge.
    """
    xy, ids, side, base, first, more = mesh
    strips = s.union_all(strips)
    points = s.points(xy)
    weight = np.minimum.reduce([
        (6 - s.distance(points, strips)) / 4,
        (s.distance(points, opening) - 1.2) / 2.8,
        (s.distance(points, region.boundary) - 2) / 3,
    ])
    if not obstacles.is_empty:
        weight = np.minimum(weight, s.distance(points, obstacles) / 1.8)
    weight = np.clip(weight[ids], 0, 1)
    heights = np.r_[first, more]
    old = base + .01 * heights
    z = ground(*xy.T)[ids]
    use = (side == 0) & (weight > 0) & np.isfinite(z) & (z > old + .4)
    target = old[use] + weight[use] * (z[use] - old[use] - .08)
    heights[use] = np.rint((target-base) * 100).clip(0, 65535)
    first[:], more[:] = heights[:len(first)], heights[len(first):]
    return int(use.sum())


def settle_bank(mesh, wings, ground, obstacles, region):
    """Where the original terrace continues flat behind a falling wall,
    restore the measured bank on that terrace only. Leave the opposite
    height at every breakline, adjacent streets and tile edges intact.
    """
    xy, ids, side, base, first, more = mesh
    old = base + .01*np.r_[first, more]
    weight = np.zeros(len(old))
    if not len(old) or not np.any(side > 1):
        return 0
    z = ground(*xy.T)
    for low, high in wings:
        v = high[-1, :2]-high[0, :2]
        length = np.linalg.norm(v)
        if length < 2:
            continue
        v /= length
        n = v[::-1]*[1,-1]
        if n @ (high[0,:2]-low[0,:2]) < 0:
            n *= -1
        local = xy-high[0, :2]
        along = local @ v
        across = local @ n
        # The downhill tip is the independent check: the survey and
        # the ground scan meet while the original terrace stays high.
        end = high[-1]
        near = np.linalg.norm(xy-end[:2], axis=1) < 1.5
        observed = near & (abs(z-end[2]) < .9)
        stuck = observed[ids] & (side > 1) & (old-end[2] > 2.5) & (abs(old-high[0,2]) < 1.5)
        labels, counts = np.unique(side[stuck], return_counts=True)
        if len(labels) != 1 or counts[0] < 2:
            continue
        depth = high[0,2]-end[2]
        blend = np.minimum.reduce([along/(length*.35), (length+depth-along)/(depth*.65),
                                   (2*depth-across)/(.7*depth), (across+1.2)/.8])
        blend = np.clip(blend, 0, 1)
        selected = ((side == labels[0]) & (blend[ids] > 0) & np.isfinite(z[ids]) &
                    (old > z[ids]+.13) & (old <= high[0,2]+1.5) & (z[ids] > min(end[2],low[-1,2])-1))
        if not selected.any():
            continue
        pts = s.points(xy[ids[selected]])
        if not s.contains(region.buffer(-.5), pts).all():
            continue
        if not obstacles.is_empty:
            selected[selected] = s.distance(pts, obstacles) > .3
        weight[selected] = np.maximum(weight[selected], blend[ids[selected]])
    use = weight > 0
    target = np.r_[first,more]
    target[use] = np.rint((old[use]+weight[use]*(z[ids[use]]-old[use])-base)*100).clip(0,65535)
    first[:], more[:] = target[:len(first)], target[len(first):]
    return int(use.sum())


def backfill(mesh, wall, ground, obstacles, region):
    """Rejoin the bank behind a measured abutment.

    An old terrace break sometimes runs *inside* the new wall. Its
    separate upper and lower vertices would put another vertical face
    through the slope. Both copies now belong to the same bank. Use
    the bare scan there and taper into the soil behind the crest.
    """
    xy, ids, side, base, first, more = mesh
    front = s.LineString([(p['x'], p['y']) for p in wall])
    back = s.LineString([p['back'] for p in wall])
    strip = s.Polygon([*front.coords, *back.coords[::-1]])
    if not strip.is_valid:
        return 0
    # Keep the low pavement, even where the shoulder of a skewed
    # return overlaps the opening. Never modify a shared tile edge.
    area = strip.union(back.buffer(3, cap_style='flat')).difference(front.buffer(.35))
    if not obstacles.is_empty:
        area = area.difference(obstacles.buffer(.3))
    if not region.buffer(-.5).contains(area):
        return 0
    use = s.contains_xy(area, *xy.T)
    use[ids[side == 1]] = False
    if not use.any():
        return 0
    z = np.full(len(xy), np.nan)
    z[use] = ground(*xy[use].T)
    pts = s.points(xy[use])
    edge = s.line_locate_point(back, pts)
    station = np.r_[0, np.cumsum(np.linalg.norm(np.diff(back.coords, axis=0), axis=1))]
    peak = np.interp(edge, station, [p['hi'] for p in wall])
    toe = np.interp(edge, station, [p['lo'] for p in wall])
    behind = s.distance(pts, back)
    mix = np.clip((3-behind)/1.5, 0, 1)
    mix[s.contains(strip, pts)] = 1
    weight = np.zeros(len(xy))
    supported = (z[use] >= toe-.3) & (z[use] < peak+1.5+behind*1.6)
    weight[use] = np.where(supported, mix, 0)
    heights = np.r_[first, more]
    old = base + .01*heights
    pick = (weight[ids] > 0) & (abs(z[ids]-old) > .02)
    updated = old[pick]+weight[ids[pick]]*(z[ids[pick]]-old[pick])
    heights[pick] = np.rint((updated-base)*100).clip(0, 65535)
    first[:], more[:] = heights[:len(first)], heights[len(first):]
    return int(pick.sum())


def fit_bank(key, tile, wings, ground, obstacles, region, out, *, opening=None, wall=None):
    if not wings or out is None:
        return
    folder = out / DATA.name / 'tiles'
    source = load(key, tile, folder)
    if source is not None:
        name, raw, mesh = source
        if opening is None:
            count = settle_bank(mesh, wings, ground, obstacles, region)
            if wall:
                count += backfill(mesh, wall, ground, obstacles, region)
        else:
            count = raise_fill(mesh, wings, opening, ground, obstacles, region)
        if count:
            (folder/(name+'.gz')).write_bytes(gzip.compress(raw, mtime=0))
