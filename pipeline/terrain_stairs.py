"""Fit outdoor stair surfaces from DTM footprints and independent ground samples."""

from collections import Counter
from dataclasses import dataclass, replace

import numpy as np
import shapely as s
from scipy.ndimage import gaussian_filter1d, median_filter
from terrain_stair_landings import finish_landings


@dataclass
class Run:
    origin: np.ndarray
    axis: np.ndarray
    distances: np.ndarray
    edges: np.ndarray
    low: float
    high: float
    railing: bool = False

    @property
    def normal(self):
        return self.axis[::-1] * [-1, 1]

    @property
    def length(self):
        return self.distances[-1]

    def points(self, distances, offsets):
        return self.origin + np.asarray(distances)[..., None]*self.axis + np.asarray(offsets)[..., None]*self.normal

    def cross(self, distances):
        return np.column_stack([np.interp(distances, self.distances, edge) for edge in self.edges.T])


def footprint(run, d, edges):
    left, right = (run.points(d, w) for w in edges.T)
    return s.Polygon(np.vstack((left, right[::-1])))


def survey_run(flight):
    """Recover the climb direction, both side traces and the foot below tread one."""
    treads = flight['t']
    if len(treads) < 2:
        return None, 'single tread'
    levels = np.array([t[0] for t in treads])
    step = (levels[-1]-levels[0])/(len(levels)-1)
    if not .1 <= step <= .22 or np.max(abs(np.diff(levels)-step)) > .025:
        return None, 'inconsistent risers'
    rings = [s.Polygon(np.reshape(t[1:], (-1, 2))) for t in treads]
    # The strips were clipped and individually simplified to centimetres.
    # Close hairline gaps, never connect separate arms through a landing.
    shape = s.union_all(s.buffer(rings, .015, join_style='mitre')).buffer(-.015, join_style='mitre').simplify(.015)
    # A mitre at a clipped tread can leave a zero-width hole outside the
    # shell. Rebuild that outline before cutting it or measuring coverage.
    if not shape.is_valid:
        shape = shape.buffer(0)
    if shape.geom_type != 'Polygon' or shape.is_empty or not shape.is_valid:
        return None, 'split outline'
    centres = s.get_coordinates(s.centroid(rings))
    if len(centres) != len(rings):
        return None, 'empty strip'
    # Fit the line through the centres. A tapered end should not dictate
    # the whole axis. For rectangular steps use the surveyed sides.
    axis = (levels-levels.mean()) @ centres
    if np.linalg.norm(axis) < .001:
        return None, 'ambiguous axis'
    axis /= np.linalg.norm(axis)
    with np.errstate(divide='ignore', invalid='ignore'):
        box = shape.minimum_rotated_rectangle
    if box.area > 0 and shape.area > .83*box.area:
        sides = np.diff(s.get_coordinates(box)[:3], axis=0)
        lengths = np.linalg.norm(sides, axis=1)
        sides /= lengths[:, None]
        # On broad shallow steps a small skew can shift the tread
        # centroids farther across than up. A cut spanning the long
        # side is direct evidence that the short side is the run.
        cuts = [np.subtract(t[1:3], t[-2:]) for t in flight.get('n', []) if len(t) >= 5]
        if cuts:
            front = np.median(abs(np.array(cuts) @ sides.T), axis=0)
            across = int(np.argmax(lengths))
            if (front[across] > .8*lengths[across] and front[1-across] < .5*lengths[1-across] and
                    abs(sides[1-across] @ axis) > 1e-4):
                axis = sides[1-across]*np.sign(sides[1-across] @ axis)
        edge = sides[np.argmax(abs(sides @ axis))]
        if abs(edge @ axis) > .85:
            axis = edge*np.sign(edge @ axis)
    normal = axis[::-1]*[-1, 1]
    station = (centres-centres[0]) @ axis
    if np.min(np.diff(station)) < -.2 or np.mean(np.diff(station) <= 0) > .2:
        return None, 'turning flight'
    offsets = (s.get_coordinates(shape)-centres[0]) @ axis
    length = np.ptp(offsets)
    if length < .4 or length > 100:
        return None, 'length'
    origin = centres[0] + offsets.min()*axis
    d = np.linspace(.015, length-.015, int(np.ceil(length/.12))+1)
    xy = origin + d[:, None]*axis
    radius = shape.length
    cuts = s.intersection(s.linestrings(np.stack((xy-radius*normal, xy+radius*normal), axis=1)), shape)
    # Rounding per-strip polygons can leave centimetre holes. Ignore
    # these without spanning a void between distinct stair arms.
    points, at = s.get_coordinates(cuts, return_index=True)
    lo, hi = np.full(len(d), np.inf), np.full(len(d), -np.inf)
    lateral = (points-origin) @ normal
    np.minimum.at(lo, at, lateral)
    np.maximum.at(hi, at, lateral)
    widths = hi-lo
    split = widths-s.length(cuts) > .16
    discarded = 0.
    for i in np.flatnonzero(split):
        # A small return or bay in an otherwise straight side can split a
        # cut. Keep the main arm only, never pave across a slot between arms.
        parts = sorted(s.get_parts(cuts[i]), key=lambda p: p.length, reverse=True)
        discarded += cuts[i].length-parts[0].length
        lateral = (s.get_coordinates(parts[0])-origin) @ normal
        lo[i], hi[i] = lateral.min(), lateral.max()
        widths[i] = hi[i]-lo[i]
    if discarded*(d[1]-d[0]) > shape.area*.05:
        return None, 'split section'
    # Oblique end cuts converge to a point. Grade only the connected
    # strip with room to walk, and preserve the original outline elsewhere.
    use = widths >= max(.68, np.median(widths)*.48)
    if not use.any():
        return None, 'narrow'
    a, b = np.flatnonzero(use)[[0,-1]]
    if b-a < 3 or not use[a:b+1].all():
        return None, 'pinched outline'
    # A landing may flare several times wider than the flight. Require
    # a continuous walkable strip across successive survey cuts instead
    # of limiting the mouth by the width of the narrowest run.
    if np.min(np.minimum(hi[a:b], hi[a+1:b+1])-np.maximum(lo[a:b], lo[a+1:b+1])) < .6:
        return None, 'pinched outline'
    edges = np.column_stack((lo[use], hi[use]))
    edges = gaussian_filter1d(edges, 1.2, axis=0, mode='nearest')
    d = d[use]
    run = Run(origin+d[0]*axis, axis, d-d[0], edges, levels[0]-step, levels[-1])
    strip = footprint(run, run.distances, edges)
    if not strip.is_valid or strip.area < .8*shape.area or strip.difference(shape).area > .035*strip.area:
        return None, 'incomplete footprint'
    return run, None


def stair_profile(distance, z, low, high):
    """Keep local flats between sustained climbs. Fit equal risers on each run."""
    rise = high - low
    slope = np.gradient(gaussian_filter1d(z, 1), distance)
    flat = slope < min(.20, .55 * rise / distance[-1])
    changes = np.flatnonzero(np.diff(np.r_[False, flat, False]))
    runs = [(0., low)]
    for i, j in changes.reshape(-1, 2):
        a, b = distance[i], distance[j - 1]
        h = float(np.median(z[i:j]))
        if b-a < .7 or np.ptp(z[i:j]) > .24:
            continue
        if i == 0 and abs(h-low) < .22 and distance[-1]-b >= .65:
            runs.append((b, low))
        elif j == len(z) and abs(h-high) < .22 and a-runs[-1][0] >= .65:
            runs.append((a, high))
        elif a-runs[-1][0] >= 1.5 and distance[-1]-b >= 1.5 and h-runs[-1][1] > .48 and high-h > .48:
            runs.extend([(a,h), (b,h)])
    runs.append((distance[-1], high))
    profile = [[0., low]]
    for (a, h), (b, k) in zip(runs, runs[1:]):
        if k == h:
            profile.append([b, k])
            continue
        # DTM estimates the count. Keep the tread and riser plausible
        # together when the usable run is shorter than the outline.
        least = max(2, int(np.ceil((k-h)/.20)), int(np.ceil((b-a)/1.2)))
        most = min(int((b-a)/.22), int((k-h)/.105))
        if least > most:
            return None
        n = min(most, max(least, round((k-h)/.16)))
        for i in range(1, n + 1):
            profile.append([a + (b - a) * i / n, h + (k - h) * i / n])
    return np.round(profile, 4).tolist()


def registered_rise(traces, target, photo, probes, length):
    """Distinguish a vertical offset from disagreement about the climb."""
    z = np.median(traces, axis=1)
    shift = z-target
    rise = target[-1]-target[0]
    change = z[-1]-z[0]
    if (np.max(np.ptp(traces, axis=1)) > .45 or
            not .095 < change/length < .80 or
            np.max(abs(shift)) > 2.5):
        return False
    # The outline's elevations and bare earth describe a parallel
    # flight. On narrow steps a second scan is often just the canopy.
    small = (abs(np.median(shift)) <= 1 and np.max(abs(shift-np.median(shift))) <= .32
             and np.all(abs(traces[-1]-traces[0]-rise) < .3*rise)
             and np.max(np.maximum.accumulate(traces,axis=0)-traces) < .16)
    if small:
        return True
    if photo is None or not .55*rise <= change <= 1.45*rise:
        return False
    # Larger offsets require two independent observations of the
    # same ground, including the foot and head of the stairs.
    match = np.median(photo(*probes.reshape(-1,2).T).reshape(-1,3), axis=1)
    aligned = abs(match-z) < .35
    ends = max(2, len(z)//5)
    return (np.mean(aligned) >= .7 and aligned[:ends].any() and aligned[-ends:].any()
            and abs(np.median(shift)) < 1.6 and np.max(abs(shift-np.median(shift))) <= max(.5, .15*rise))


def confirmed_profile(run, mapped, lidar, photo):
    """Never use a path tag alone as evidence for a particular elevation."""
    rise = run.high-run.low
    if not .095 <= rise/run.length <= .87:
        return None, 'implausible grade'
    d = np.linspace(0, run.length, max(6, int(np.ceil(run.length*4))+1))
    edges = run.cross(d)
    probes = run.points(d[:,None], edges.mean(axis=1)[:,None] + np.diff(edges,axis=1)*[-.22,0,.22])
    target = np.linspace(run.low, run.high, len(d))
    failure = 'unconfirmed height'
    for sample, name in [(lidar, 'lidar'), (photo, 'photo')]:
        if sample is None:
            continue
        traces = sample(*probes.reshape(-1,2).T).reshape(-1,3)
        z = np.median(traces, axis=1)
        if not np.isfinite(z).all():
            continue
        # The smaller the climb the less discrepancy we can tolerate.
        # Reject a level slab or a flight ascending in the wrong direction.
        error = abs(z-target)
        top = min(.85, .3 + .24*rise)
        if mapped:
            top = max(top, .65)
        measured = z[-1]-z[0]
        if measured < .25*rise or np.max(np.maximum.accumulate(z)-z) > .38:
            continue
        # A skew plane through the outline may put an end in the bank.
        # When all three ground traces show a consistent climb, use the
        # scan to constrain that end. Never borrow the level of a roof.
        if np.max(error) > top:
            near = (np.max(error) <= min(1.5, .55+.6*rise) and .5*rise <= measured <= 1.6*rise and
                    abs(np.median(z-target)) <= .65)
            # On short flights the survey plane is especially sensitive to
            # a slanted first or last cut. Allow a new rise only when each
            # independent ground trace climbs steadily at the same grade.
            consistent = (name == 'lidar' and np.max(error) < 1 and np.mean(error) < .7 and
                          np.min(traces[-1]-traces[0]) > .2 and np.max(np.ptp(traces,axis=1)) < .5 and
                          np.max(np.maximum.accumulate(traces,axis=0)-traces) < .12 and
                          .1 < measured/run.length < .8)
            matched = (name == 'lidar' and np.mean(error) < .6 and np.max(error) < 1 and
                       np.all((traces[-1]-traces[0] > .7*rise) & (traces[-1]-traces[0] < 1.35*rise)) and
                       .1 < measured/run.length < .8)
            if not (near or consistent or matched or
                    (name == 'lidar' and registered_rise(traces, target, photo, probes, run.length))):
                continue
        low, high = run.low, run.high
        if name == 'lidar':
            # Interpolation pulls the scan ends into a steep flight.
            # Bracket each landing between the scan at the edge and the
            # first half-metre beyond. Correct both ends together.
            if max(error[0], error[-1]) > .35:
                ends = probes[[0,-1]] + np.array([-.5,.5])[:,None,None]*run.axis
                beyond = sample(*ends.reshape(-1,2).T).reshape(2,3)
                inner = z[[0,-1]]
                outer = np.median(beyond,axis=1)
                usable = (np.ptp(beyond,axis=1) < .5) & (abs(outer-inner) < .4)
                outer = np.where(usable, outer, inner)
                low, high = np.clip([low, high], np.minimum(inner,outer), np.maximum(inner,outer))
        profile = stair_profile(d, z, low, high)
        if profile:
            return profile, name
        failure = 'tread spacing'
    return None, failure


def neighbouring(tree, shape, reach):
    return tree.geometries.take(tree.query(shape, predicate='dwithin', distance=reach))


def stair_obstacles(tiles):
    """Use a common index so a tile cut cannot hide a nearby carriageway."""
    hard, buildings, paths = [], [], []
    for tile in tiles.values():
        for layer, key in [('areas','water'), ('roads','road')]:
            hard.extend(s.Polygon(p[0],p[1:]).buffer(0) for p in tile.get(layer, {}).get(key, []))
        buildings.extend(s.Polygon(p[0],p[1:]).buffer(0) for p in tile.get('solid', []))
        for way in tile.get('drive', []):
            if not (way.get('level') or way.get('bridge') or way.get('tunnel')):
                # The road polygons above protect the surveyed surface.
                # The nominal lane buffer fills gaps in that coverage.
                # Stop this extra buffer at the kerb on each side.
                line = s.LineString(way['pts'])
                half = way['width']/2
                kerb = way.get('kerb')
                if kerb and min(kerb) > 0:
                    right, left = (min(half, w) for w in kerb)
                    half = min(right, left)
                    if left != right:
                        hard.append(line.buffer(left if left > right else -right, single_sided=True))
                hard.append(line.buffer(half))
        for way in tile.get('rails', []):
            if not (way.get('level') or way.get('bridge') or way.get('tunnel')):
                hard.append(s.LineString(way['pts']).buffer(1.6))
        for way in tile.get('walk', []):
            if way['hw']=='steps' and not (way.get('level') or way.get('bridge') or way.get('tunnel')):
                paths.append(s.LineString(way['pts']))
    return s.STRtree(hard), s.STRtree(buildings), s.STRtree(paths)


def clearance(shape, region, blocked):
    if not region.contains(shape):
        return 0.
    gap = region.boundary.distance(shape)
    if not blocked.is_empty:
        gap = min(gap, blocked.distance(shape))
    # The outer corner is at most sqrt(2) margins from the stone.
    return min(1.5, gap/1.42)


def clear_strip(run, blocked):
    """Trim grazing corners, without moving a flight away from its survey.

    Intersect each surveyed cross section with free space. Retain only the
    piece containing the original centre. A road crossing the stair or a
    substantial loss of width or length disqualifies the whole flight.
    """
    d, edges = run.distances, run.edges
    pts = run.points(d[:,None], edges)
    cuts = s.difference(s.linestrings(pts), blocked.buffer(.42))
    mid = edges.mean(axis=1)
    clipped = edges.copy()
    keep = np.zeros(len(d), dtype=bool)
    for i, cut in enumerate(cuts):
        for part in s.get_parts(cut):
            if part.length < max(.68, .68*np.ptp(edges[i])):
                continue
            a, b = (s.get_coordinates(part)[[0,-1]]-run.origin) @ run.normal
            if a+.3 <= mid[i] <= b-.3:
                clipped[i] = a, b
                keep[i] = True
                break
    if not keep.any():
        return None
    a, b = np.flatnonzero(keep)[[0,-1]]
    if not keep[a:b+1].all() or d[a]+run.length-d[b] > min(.55, .20*run.length):
        return None
    strip = footprint(run, d[keep], clipped[keep])
    if strip.area < .80*footprint(run, d, edges).area:
        return None
    return Run(run.origin+d[a]*run.axis, run.axis, d[keep]-d[a], clipped[keep], run.low, run.high, run.railing)


def landing(run, sign, height, edge, margin, region, blocked, lidar, photo):
    """Continue the walking grade over a measured landing, off the traffic surface."""
    start = 0 if sign < 0 else run.length
    mid = edge.mean()
    w = np.diff(edge)[0]/2
    probes = np.arange(.5, 3.1, .5)
    pts = run.points(start+sign*probes[:,None], mid + w*np.array([-.45, 0, .45]))
    traces = [sample(*pts.reshape(-1,2).T).reshape(-1,3) for sample in (lidar, photo) if sample]
    result, room = [0., height], margin
    for i, distance in enumerate(probes):
        # A bare-earth grid can fall below a landing on a retaining wall.
        # The photo mesh may recover it, but only near the known step height.
        for trace in traces:
            values = trace[i]
            z = float(np.median(values))
            # A sloping path before or after a flight is not a flat
            # landing. Follow a continuous grade, not a jump between levels.
            # A wall on one side of the landing can be several metres
            # higher. Require the middle trace and at least one of the
            # neighbours to agree on the height.
            pair = abs(values[1]-z) <= .12 and np.min(abs(values[::2]-z)) <= .30
            if (np.isfinite(values).all() and (np.ptp(values) <= .6 or pair) and
                    abs(z-height) <= .20+.45*distance and abs(z-result[1]) <= .41):
                break
        else:
            break
        band = footprint(run, [start, start+sign*distance], np.stack([edge, edge]))
        gap = clearance(band, region, blocked)
        if gap < min(.55, margin):
            break
        result, room = [distance, round(z,3)], min(room, gap)
    return result, room


def side_heights(run, along, heights, edges, margin, lidar):
    sides = []
    for side, sign in enumerate([-1, 1]):
        probes = run.points(along, edges[:, side]+sign*min(margin, 1.3))
        shelf = lidar(*probes.T)
        if not np.isfinite(shelf).all() or np.max(abs(shelf-heights)) > 8:
            sides.append(None)
            continue
        # Samples belong to risers and can be metres apart over a
        # landing. Filter in metres instead of taking shorter cuts on
        # steep flights than on the flat terraces.
        grid = np.linspace(0, along[-1], int(np.ceil(along[-1]*5))+1)
        smooth = np.interp(grid, along, shelf)
        smooth = gaussian_filter1d(median_filter(smooth, 5, mode='nearest'), 4, mode='nearest')
        shelf = np.interp(along, grid, smooth)
        # A coping is made of straight runs. Suppress small oscillations
        # in the adjacent bank without losing the major breaks in grade.
        trace = s.LineString(np.column_stack([along, shelf])).simplify(.32)
        shelf = np.interp(along, *s.get_coordinates(trace).T)
        sides.append(shelf.round(3).tolist() if np.mean(abs(shelf-heights) > .85) > .35 else None)
    return sides


def paved_sides(run, along, edges, sides, region, obstacles, lidar, photo, *, lower=False):
    """Confirm a level walk beside a flight and beyond its opposite landing."""
    widths = [0., 0.]
    if photo is None:
        return widths
    for i, sign in enumerate([-1, 1]):
        shelf = sides[i]
        if shelf is None or np.ptp(shelf) > .4:
            continue
        if lower:
            if abs(shelf[0]-run.low) > .35 or shelf[-1] > run.high-.85:
                continue
        elif shelf[0] < run.low+.85:
            continue
        # A lower walk must continue beside the high landing and vice versa.
        start = 0 if lower else -2
        d = np.linspace(start, start+along[-1]+2, int(np.ceil((along[-1]+2)*2))+1)
        edge = np.interp(d, along, edges[:, i])
        target = np.interp(d, along, shelf)
        for width in ((2.4,) if lower else (3., 2.4)):
            # The ground mesh can carry the high landing out over a lower
            # walk. Check up to the wall and require visibility on each
            # trace so a distant flat path cannot hide a sloping bank.
            profile = np.array([.5, .75, .9, 1., 1.3, 1.85, width] if lower else
                               [.5, 1.3, (width+1.3)/2, width])
            q = run.points(d[:, None], edge[:, None] + sign*profile)
            band = s.Polygon(np.vstack([q[:, 0], q[::-1, -1]]))
            if not band.is_valid or not region.contains(band) or any(
                    len(neighbouring(tree, band, .15)) for tree in obstacles):
                continue
            x, y = q[:, 1:].reshape(-1, 2).T
            datum = np.repeat(target, len(profile)-1)
            if not np.all(abs(lidar(x,y)-datum) < .35):
                continue
            visible = (abs(photo(x,y)-datum) < .35).reshape(len(d), -1)
            if (visible.mean(axis=0).min() if lower else visible.mean()) >= .8:
                widths[i] = width
                break
    return widths


def crossing_run(run, paths, lidar, photo):
    """The technical map supplies outlines, not individual nosings.
    A plane through the boundary heights can slope across a flight.
    Require a traversing mapped stair and a measured climb in that
    direction before replacing the inferred treads."""
    if photo is None:
        return
    shape = footprint(run, run.distances, run.edges)
    with np.errstate(divide='ignore', invalid='ignore'):
        box = shape.minimum_rotated_rectangle
    if not box.area or shape.area < .88*box.area:
        return
    sides = np.diff(s.get_coordinates(box)[:3], axis=0)
    lengths = np.linalg.norm(sides, axis=1)
    sides /= lengths[:, None]
    k = np.argmin(abs(sides @ run.axis))
    axis = sides[k]
    length, width = lengths[k], lengths[1-k]
    if abs(axis @ run.axis) > .35 or not (1.6 <= length <= 16 and 1.4 <= width <= 12):
        return
    crossing = False
    for path in neighbouring(paths, shape, 0):
        points = s.get_coordinates(path)
        for a, b in zip(points, points[1:]):
            segment = s.LineString([a, b])
            if segment.intersection(shape).length < .78*length:
                continue
            if abs((a-b) @ axis) < .96*segment.length:
                return
            crossing = True
    if not crossing:
        return
    centre = np.array(box.centroid.coords[0])
    d = np.linspace(0, length, 1 + int(np.ceil(length*4)))
    across = min(.65, width*.28)
    normal = axis[::-1]*[-1, 1]
    points = centre + (d-length/2)[:, None]*axis
    probes = points[:, None] + np.array([-across, 0, across])[:, None]*normal
    bare = lidar(*probes.reshape(-1, 2).T).reshape(-1, 3)
    if not np.isfinite(bare).all():
        return
    if np.median(bare[0]) > np.median(bare[-1]):
        axis = -axis
        bare, probes = bare[::-1], probes[::-1]
    low, high = np.median(bare[[0, -1]], axis=1)
    rise = high-low
    if not (.22 <= rise/length <= .68 and .5 <= rise/(run.high-run.low) <= 1.65
            and np.min(bare[-1]-bare[0]) > .65*rise
            and np.max(np.maximum.accumulate(bare, axis=0)-bare) < .16
            and np.median(np.ptp(bare, axis=1)) < .28 and np.max(np.ptp(bare, axis=1)) < .7):
        return
    # Some of the flight may be under trees. Require exposed samples
    # near both landings and through the climb.
    top = photo(*probes.reshape(-1, 2).T).reshape(-1, 3)
    seen = np.any(abs(top-bare) < .28, axis=1)
    if not (seen[:2].any() and seen[-2:].any() and seen.mean() >= .65):
        return
    return Run(centre - axis*length/2, axis, d, np.tile([-width/2, width/2], (len(d), 1)),
               float(low), float(high))


def stair_fit(flight, region, obstacles, lidar, photo):
    """Return a fit, its ground footprint and the source or reason for leaving it alone."""
    run, reason = survey_run(flight)
    if run is None:
        return None, None, reason
    result = fit_run(run, region, obstacles, lidar, photo)
    if result[2] == 'unconfirmed height':
        alternate = crossing_run(run, obstacles[2], lidar, photo)
        if alternate is not None:
            fit, shape, reason = fit_run(alternate, region, obstacles, lidar, photo)
            if fit is not None:
                # Once the ascent turns, the old walk can cross the new
                # retaining wall. Keep its collision on the fitted sides.
                fit['reoriented'] = True
                return fit, shape, 'reoriented ' + reason
    return result


def fit_run(run, region, obstacles, lidar, photo):
    hard, buildings, paths = obstacles
    shape = footprint(run, run.distances, run.edges)
    blocked = s.union_all(neighbouring(hard, shape, 6))
    if not blocked.is_empty and blocked.distance(shape) < .36:
        run = clear_strip(run, blocked)
        if run is None:
            return None, None, 'traffic or water'
    centre = s.LineString(run.points(run.distances, run.edges.mean(axis=1)))
    if not region.contains(centre):
        return None, None, 'region boundary'
    if len(neighbouring(buildings, centre, .12)):
        return None, None, 'building'
    # A ground path can be split into many edges at a crossing or landing.
    # An untagged survey instead needs independent confirmation of the rise.
    reach = np.median(np.diff(run.edges, axis=1))*.55
    nearby = neighbouring(paths, centre, reach)
    mapped = len(nearby) and s.union_all(s.buffer(nearby, reach)).covers(centre)
    profile, reason = confirmed_profile(run, mapped, lidar, photo)
    if not profile:
        return None, None, reason
    along, levels = np.array(profile).T
    # The survey outline can have a different vertical datum. Classify
    # adjacent paving against the fitted landings, just like the treads.
    run = replace(run, low=levels[0], high=levels[-1])
    edges = run.cross(along).round(4)
    shape = footprint(run, along, edges)
    # Bound the entire blend (including the outer corner) by the true
    # footprint rather than the widest tread plus an arbitrary setback.
    if not region.contains(shape):
        return None, None, 'region boundary'
    margin = clearance(shape, region, blocked)
    if margin < .25:
        return None, None, 'traffic or water'
    approaches = []
    for i, sign in [(0, -1), (-1, 1)]:
        approach, room = landing(run, sign, levels[i], edges[i], margin, region, blocked, lidar, photo)
        if reason == 'photo' and not approach[0]:
            # A photo surface on a roof, dock or deck is not evidence
            # that the ground connects to it at the end of the flight.
            pt = run.points(along[i], edges[i].mean())
            z = lidar(*pt[:,None])[0]
            if not np.isfinite(z) or abs(z-levels[i]) > .85:
                return None, None, 'unconfirmed landing'
        approaches.append(approach)
        margin = min(margin, room)
    sides = side_heights(run, along, levels, edges, margin, lidar)
    fit = dict(sides=sides, approaches=approaches, x=run.origin[0], y=run.origin[1],
               dx=run.axis[0], dy=run.axis[1], length=along[-1], half=float(np.max(abs(edges))),
               margin=margin, low=levels[0], high=levels[-1], count=len(along)-1,
               profile=profile, edges=edges.tolist())
    widths = paved_sides(run, along, edges, sides, region, obstacles, lidar, photo)
    if any(widths):
        fit['sideWidths'] = widths
    lower = paved_sides(run, along, edges, sides, region, obstacles, lidar, photo, lower=True)
    if any(lower):
        fit['lowerSides'] = [bool(width) for width in lower]
    return fit, shape, ('mapped ' if mapped else 'survey ')+reason


def railing_width(axis, width, railings, lidar, xy, bare, top):
    """Bound a partly obscured stair by an independent 3-D railing at ground height."""
    # A canopy may obscure part of the climb. A uniformly covered stair,
    # a gap in either survey or a lower photo surface cannot confirm it.
    if np.min(top - bare) < -.45 or np.mean(abs(top - bare) < .5) < .3 or np.max(top - bare) < 1.:
        return None
    tangent = (xy[-1] - xy[0]) / axis.length
    normal = tangent[::-1] * [-1, 1]
    d = np.linspace(0, axis.length, len(xy))
    edges = []
    for line in neighbouring(railings, axis, 2.5):
        xyz = s.get_coordinates(line, include_z=True)
        delta = xyz[:, :2] - xy[0]
        along, side = delta @ tangent, delta @ normal
        h = xyz[:, 2]
        if (np.ptp(side) > .5 or np.min(abs(side)) < .85 or np.max(abs(side)) > 2. or
                np.ptp(np.clip(along, 0, axis.length)) < .65 * axis.length or np.ptp(h) < 1.):
            continue
        if np.all(abs(h - np.interp(along, d, bare)) < .5):
            edges.append(np.min(abs(side)))
    if not edges:
        return None
    # Stay a quarter metre inside the nearest rail. Check both edges of
    # the proposed walking strip against the bare-earth centre trace.
    for half in np.arange(min(1.45, width * .5, min(edges) - .25), .569, -.1):
        q = xy[:, None] + np.array([-.8, .8])[None, :, None] * half * normal
        sides = lidar(*q.reshape(-1, 2).T).reshape(-1, 2)
        error = abs(sides - bare[:, None])
        if np.max(error) <= .65 and np.quantile(error, .9) <= .4:
            return float(half)
    return None


def measured_run(axis, width, lidar, photo, *, width_probe=.65, railings=None):
    """Use a mapped axis only where two surveys confirm the climb."""
    if not (3 <= axis.length <= 32 and len(axis.coords) == 2 and width):
        return None
    origin, end = s.get_coordinates(axis)
    tangent = (end - origin) / axis.length
    normal = tangent[::-1] * [-1, 1]
    distance = np.linspace(0, axis.length, int(np.ceil(axis.length * 4)) + 1)
    xy = origin + distance[:, None] * tangent
    bare, top = lidar(*xy.T), photo(*xy.T)
    if not np.all(np.isfinite(bare + top)):
        return None
    if bare[0] > bare[-1]:
        origin, tangent = end, -tangent
        bare, top, xy = bare[::-1], top[::-1], xy[::-1]
    rise = bare[-1] - bare[0]
    spread = abs(bare - top)
    if (rise < 1.1 or not .22 <= rise / axis.length <= .69 or
            np.max(np.maximum.accumulate(bare) - bare) > .14 or np.max(np.diff(bare)) > .3 or
            np.max(abs(bare - np.linspace(bare[0], bare[-1], len(bare)))) > .72):
        return None
    if (spread.max() > .48 or np.median(spread) > .18 or
            np.max(np.maximum.accumulate(top) - top) > .28 or np.max(np.diff(top)) > .44):
        if railings is not None:
            half = railing_width(axis, width, railings, lidar, xy, bare, top)
            if half is not None:
                # The landing may meet a kerb at an angle. Retain the
                # measured sections for the normal clearance check.
                return Run(origin, tangent, distance, np.tile([-half, half], (len(distance), 1)),
                           bare[0], bare[-1], railing=True)
        return None

    # A trace along a retaining wall may look like stairs. Require a
    # pedestrian-width strip climbing beside it on both sides.
    for half in np.arange(min(1.45, width * .5), .569, -.1):
        probes = xy[:, None] + np.array([-width_probe, width_probe])[None, :, None] * half * normal
        surface = photo(*probes.reshape(-1, 2).T).reshape(-1, 2)
        floor = lidar(*probes.reshape(-1, 2).T).reshape(-1, 2)
        deviation = abs(surface - top[:, None])
        if (np.all(np.isfinite(surface + floor)) and np.quantile(deviation, .9) <= .52 and
                deviation.max() <= .88 and np.max(np.ptp(floor, axis=1)) <= 1.8):
            return Run(origin, tangent, np.array([0., axis.length]),
                       np.tile([-half, half], (2, 1)), bare[0], bare[-1])


def measured_turn(axis, width, lidar, photo):
    """Split an isolated bend only if both surveys show a common level landing."""
    if len(axis.coords) != 3 or not width:
        return
    points = s.get_coordinates(axis)
    legs = np.diff(points, axis=0)
    lengths = np.linalg.norm(legs, axis=1)
    if min(lengths) < 3.5 or max(lengths) > 34:
        return
    directions = legs / lengths[:, None]
    dot = directions[0] @ directions[1]
    if not -.5 < dot < .8:
        return
    bare, top = lidar(*points.T), photo(*points.T)
    if (not np.all(np.isfinite(bare+top)) or np.max(abs(top-bare)) > .48 or
            min(abs(np.diff(bare))) < 1.1 or np.prod(np.diff(bare)) <= 0):
        return
    if bare[0] > bare[2]:
        points, directions = points[::-1], -directions[::-1]
    a, bend, b = points
    half_angle = np.sqrt((1-dot)/(1+dot))
    for half in np.arange(min(1.45, width*.5), .569, -.1):
        # The inside corners of the two runs, including their masonry,
        # meet at the angle bisector. Keep the two sets of treads apart.
        gap = max(.65, (half+.25)*half_angle)
        if gap > 1.8 or min(lengths)-gap < 3:
            continue
        low = bend-gap*directions[0]
        high = bend+gap*directions[1]
        runs = [measured_run(s.LineString(endpoints), 2*half, lidar, photo, width_probe=.9)
                for endpoints in [(a, low), (high, b)]]
        if any(run is None or run.edges[0, 1] < half-.01 for run in runs):
            continue
        along = np.linspace(-gap, gap, 13)
        xy = bend + along[:, None]*directions[(along > 0).astype(int)]
        z, h = lidar(*xy.T), photo(*xy.T)
        if (not np.all(np.isfinite(z+h)) or abs(z-bare[1]).max() > .12 or
                abs(h-bare[1]).max() > .22):
            continue
        level = float(np.median(z))
        return replace(runs[0], high=level), replace(runs[1], low=level)


def fit_turn(axis, width, region, obstacles, survey, lines, boxes, lidar, photo):
    runs = measured_turn(axis, width, lidar, photo)
    if not runs:
        return
    half = runs[0].edges[0, 1]
    landing = s.LineString([runs[0].points(runs[0].length, 0), axis.coords[1], runs[1].origin])
    platform = landing.buffer(half, cap_style='flat')
    shape = s.union_all([platform, *(footprint(r, r.distances, r.edges) for r in runs)])
    owners = boxes.query(shape.buffer(4), predicate='within')
    if (len(owners) != 1 or not region.contains(shape) or
            len(survey.query(shape, predicate='dwithin', distance=.6)) or
            len(lines.query(shape, predicate='dwithin', distance=.14)) != 1 or
            any(len(neighbouring(tree, platform, .25)) for tree in obstacles[:2])):
        return
    fits = [fit_run(run, region, obstacles, lidar, photo) for run in runs]
    for run, (fit, _, _) in zip(runs, fits):
        if not fit or abs(fit['length']-run.length) > .01:
            return
    lower, upper = (fit for fit, _, _ in fits)
    if abs(lower['high']-upper['low']) > .01:
        return
    gap = np.linalg.norm(np.asarray(axis.coords[1])-runs[1].origin)
    for side, (fit, _, _) in zip((1, 0), fits):
        fit['approaches'][side] = [round(float(gap), 4), round((lower['high']+upper['low'])/2, 4)]
    return owners[0], fits


def mapped_runs(region, obstacles, boxes, owners, report, lidar, photo, railings=None):
    """Fill holes in the technical map without doubling or displacing a surveyed flight."""
    paths = {w['id']: w for t in owners for w in t.get('walk', []) if w['hw'] == 'steps'}
    lines = s.STRtree([s.LineString(w['pts']) for w in paths.values() if len(w['pts']) > 1])
    footprints = []
    for t in owners:
        for fl in t.get('flights', []):
            pts = np.vstack([np.reshape(q[1:], (-1, 2)) for q in fl['t']])
            footprints.append(s.MultiPoint(pts).convex_hull)
    survey = s.STRtree(footprints)
    claimed = set()
    for way in paths.values():
        if (way.get('bridge') or way.get('tunnel') or way.get('level') or way.get('levels') or
                len(way['pts']) < 2):
            continue
        axis = s.LineString(way['pts']).simplify(.12)
        if not region.contains(axis) or len(lines.query(axis, predicate='dwithin', distance=.65)) != 1:
            continue
        if len(axis.coords) == 3:
            turn = fit_turn(axis, way.get('width'), region, obstacles, survey, lines, boxes, lidar, photo)
            if turn:
                owner, fits = turn
                tile = owners[owner]
                for side, (fit, shape, reason) in zip((1, 0), fits):
                    point = shape.centroid
                    row = dict(tile=f"{tile['i']}_{tile['j']}", x=point.x, y=point.y, way=way['id'],
                               bend=side, survey=False, result=reason)
                    yield tile, dict(fit, path=way['id']), shape, row, None
            continue
        run = measured_run(axis, way.get('width'), lidar, photo, railings=railings)
        if run is None:
            continue
        area = footprint(run, run.distances, run.edges)
        if len(lines.query(area, predicate='dwithin', distance=.14)) != 1:
            continue
        existing = survey.query(area, predicate='dwithin', distance=.6)
        previous = None
        if len(existing):
            if run.railing or len(existing) != 1:
                continue
            k = existing[0]
            previous = report[k]
            if (k in claimed or previous['result'] != 'unconfirmed height' or
                    axis.intersection(footprints[k].buffer(.3)).length < .9 * axis.length or
                    footprints[k].intersection(area).area < .60 * area.area):
                continue
        fit, shape, reason = fit_run(run, region, obstacles, lidar, photo)
        if fit is None:
            continue
        # A mapped run without a source owner is drawn only once. Its
        # approaches can still extend into the next tile via stairHalo.
        matches = boxes.query(shape.buffer(4), predicate='within')
        if len(matches) != 1:
            continue
        tile = owners[matches[0]]
        key = f"{tile['i']}_{tile['j']}"
        if previous and key != previous['tile']:
            continue
        if previous:
            claimed.add(k)
        point = shape.centroid
        row = dict(tile=key, x=point.x, y=point.y, way=way['id'], survey=bool(previous), result=reason)
        if run.railing:
            row['railing'] = True
        yield tile, dict(fit, path=way['id']), shape, row, previous


def distinct_flights(flights, lidar):
    """Keep one tread layout when surveys repeat the same stair outline."""
    def rank(flight):
        run, _ = survey_run(flight)
        if run is None:
            return (False, -np.inf)
        xy = run.points(run.distances, run.edges.mean(axis=1))
        observed = lidar(*xy.T)
        z = run.low + (run.high-run.low)*run.distances/run.length
        errors = abs(observed-z)
        errors = errors[np.isfinite(errors)]
        return (True, -np.median(errors) if len(errors) else -np.inf)

    def outline(flight):
        return s.union_all([s.Polygon(np.reshape(t[1:], (-1, 2))).buffer(0) for t in flight['t']])

    unique, bounds = [], []
    for flight in flights:
        if flight in unique:
            continue
        treads = flight['t']
        points = np.vstack([np.reshape(t[1:], (-1, 2)) for t in treads])
        box = np.r_[points.min(axis=0), points.max(axis=0)]
        for i, other in enumerate(bounds):
            if np.max(abs(box-other)) > .03:
                continue
            # Keep stacked flights and different arms of the same stairs.
            if any(abs(treads[j][0]-unique[i]['t'][j][0]) > .75 for j in (0, -1)):
                continue
            a, b = outline(flight), outline(unique[i])
            if not (a.buffer(.03).covers(b) and b.buffer(.03).covers(a)):
                continue
            if rank(flight) > rank(unique[i]):
                unique[i], bounds[i] = flight, box
            break
        else:
            unique.append(flight)
            bounds.append(box)
    return unique


def separate_edges(fits):
    """Keep neighbouring flights from setting the height of each other's stone.

    Reconstructing the axes of two touching stair polygons independently
    can leave a sliver of shared ground. Only take this out of a side
    edge, never change the grade or shorten a landing.
    """
    def geometry(fit):
        origin = np.array([fit['x'], fit['y']])
        axis = np.array([fit['dx'], fit['dy']])
        d, z = np.asarray(fit['profile']).T
        edges = np.array(fit['edges'])
        run = Run(origin, axis, d, edges, z[0], z[-1])
        return run, footprint(run, d, edges)

    def cut(fit, overlap):
        run, _ = geometry(fit)
        delta = s.get_coordinates(overlap)-run.origin
        d, w = delta @ run.axis, delta @ run.normal
        left, right = run.cross(d).T
        # Express the overlap as a fraction of the available margin.
        # This preserves the narrow end of a taper on a long landing.
        side = 0 if np.max(w-left) < np.max(right-w) else 1
        depth = w-left if side == 0 else right-w
        along = run.distances
        lo = max(0, np.searchsorted(along, d.min(), side='right')-1)
        hi = np.searchsorted(along, d.max())+1
        part = run.edges[lo:hi]
        width = part[:, 1]-part[:, 0]
        # At most one stringer thickness. Keep at least four fifths of
        # every tread and 90 cm of usable width between the two edges.
        room = np.minimum(.22, np.minimum(.2*width, width-.9))
        available = np.interp(d, along[lo:hi], room)
        if room.min() <= 0 or np.any(depth+.003 > available):
            return
        shift = room*np.max((depth+.003)/available)
        part[:, side] += shift if side == 0 else -shift
        return np.max(shift/width), run.edges.round(4).tolist()

    if len(fits) < 2:
        return
    shapes = [geometry(f)[1] for f in fits]
    index = s.STRtree(shapes)
    for i, shape in enumerate(shapes):
        for j in sorted(index.query(shape, predicate='intersects')):
            if j <= i:
                continue
            overlap = shapes[i].intersection(shapes[j])
            if overlap.area <= 1e-8:
                continue
            # A stacked path is a separate surface in its own right.
            z = []
            for k in (i, j):
                run, _ = geometry(fits[k])
                u = (s.get_coordinates(overlap)-run.origin) @ run.axis
                z.append(np.interp(u, *np.asarray(fits[k]['profile']).T))
            if np.max(abs(z[0]-z[1])) > .85:
                continue
            options = [(c[0], k, c[1]) for k in (i, j) if (c := cut(fits[k], overlap))]
            for _, k, edges in sorted(options):
                other = j if k == i else i
                narrowed = geometry(dict(fits[k], edges=edges))[1]
                if narrowed.disjoint(shapes[other]):
                    fits[k]['edges'] = edges
                    shapes[k] = narrowed
                    break


def clear_stair_routes(tiles, region, obstacles):
    # A shortened graph edge can still have copies in neighbouring tiles.
    # Leave shared edges alone even if the new route fits in a single tile.
    owners = Counter(way.get('id') for tile in tiles.values()
                     for way in tile.get('walk', []) if way['hw'] == 'steps')
    for tile in tiles.values():
        if tile.get('stairFits') and tile.get('solid'):
            _route_on_stairs(tile, owners, region, obstacles)


def _route_on_stairs(tile, owners, region, obstacles):
    """Keep the walking graph on the treads when a mapped bend cuts through a house.

    Do not carve a passage in the building. A projected footprint can be a
    real wall even if a mapped step line crosses it. Wrap a taut line around
    the obstacle, but only within the mapped width and with independent
    evidence that it still crosses the full survey flight.
    """
    flights = [f for f in tile.get('stairFits', []) if not f.get('path') and not f.get('turn')]
    if not flights:
        return
    hard, buildings, _ = obstacles
    bounds = s.box(*tile['box'])
    for way in tile.get('walk', []):
        if (way['hw'] != 'steps' or way.get('level') or way.get('levels') or way.get('bridge')
                or way.get('tunnel') or len(way['pts']) < 2 or not way.get('id') or owners[way['id']] != 1):
            continue
        line = s.LineString(way['pts'])
        half = min(1.5, way.get('width', 0)/2)
        if (not line.is_simple or line.is_ring or half < .5
                or not len(buildings.query(line, predicate='intersects'))):
            continue
        corridor = line.buffer(half)
        if not bounds.contains(corridor) or not region.contains(corridor):
            continue
        walls = s.union_all(neighbouring(buildings, line, half+.6))
        obstacle = walls.buffer(.55, quad_segs=3).intersection(corridor)
        hull = obstacle.union(line.boundary).convex_hull
        if hull.geom_type != 'Polygon':
            continue
        ring = list(hull.exterior.coords)[:-1]
        a, b = line.coords[0], line.coords[-1]
        if a not in ring or b not in ring:
            continue
        ring = ring[ring.index(a):] + ring[:ring.index(a)]
        j = ring.index(b)
        candidates = [s.LineString([a, *np.round(arc, 2).tolist(), b])
                      for arc in (ring[1:j], ring[:j:-1])]
        for route in sorted(candidates, key=lambda g: g.length):
            if (not corridor.covers(route) or route.distance(walls) < .5 or
                    len(hard.query(route, predicate='dwithin', distance=.35))):
                continue
            if any(s.LineString([p[:2] for p in edge['pts']]).distance(route) < .35
                   for key in ('walls', 'fences', 'stepLines') for edge in tile.get(key, [])
                   if len(edge['pts']) > 1):
                continue
            if any(on_flight(route, f) for f in flights):
                way['pts'] = s.get_coordinates(route).tolist()
                break


def on_flight(route, fit):
    """Check all the surveyed cuts, leaving room either side of the walker."""
    axis = np.array([fit['dx'], fit['dy']])
    mid = [fit['x'], fit['y']] + np.array(fit['profile'])[:, :1]*axis
    edges = np.array(fit['edges']) + [.30, -.30]
    if np.any(edges[:, 0] >= edges[:, 1]):
        return False
    cuts = s.linestrings(mid[:, None] + edges[:, :, None]*(axis[::-1]*[-1, 1]))
    return bool(s.intersects(cuts, route).all())



def fit_steps(tiles, region, lidar, photo=None, *, ground=None, entrance=None, mapped=None, railings=None,
              measure_climbs=None):
    """Fit once, draw once and give adjacent tiles matching ground at their edges."""
    obstacles = stair_obstacles(tiles)
    boxes = s.STRtree([s.box(*t['box']) for t in tiles.values()])
    neighbours = list(tiles.values())
    report, candidates = [], []
    for tile in neighbours:
        tile.pop('stairFits', None)
        tile.pop('stairHalo', None)
        tile.pop('pathMargins', None)
    for (i,j), tile in tiles.items():
        unique = distinct_flights(tile.get('flights', []), lidar)
        if not unique:
            continue
        tile['flights'] = unique
        for index, flight in enumerate(unique):
            points = np.vstack([np.reshape(t[1:],(-1,2)) for t in flight['t']])
            pt = s.MultiPoint(points).convex_hull.centroid
            row = dict(tile=f'{i}_{j}', index=index, x=pt.x, y=pt.y, treads=len(flight['t']))
            report.append(row)
            if not region.contains(pt):
                row['result'] = 'outside region'
                continue
            fit, shape, reason = stair_fit(flight, region, obstacles, lidar, photo)
            row['result'] = reason
            if fit is None:
                continue
            candidates.append((tile, dict(index=index, **fit), shape, row))
    replacements = []
    if mapped is not None and photo is not None:
        counts = {}
        for tile, fit, shape, row, previous in mapped_runs(
                region, obstacles, boxes, neighbours, report, lidar, photo, railings):
            key = row['tile']
            if previous:
                index = previous['index']
                replacements.append((previous, row))
            else:
                index = counts.get(key, len(tile.get('flights', [])))
                counts[key] = index + 1
            row['index'] = fit['index'] = index
            mapped.append(row)
            candidates.append((tile, fit, shape, row))
    if ground is not None:
        finish_landings([(fit, row) for _, fit, _, row in candidates],
                        tiles, region, obstacles, lidar, photo, ground, entrance)
    # Both runs belong to one mapped path. If an outer landing is
    # unsafe, leave the whole path on its original surface.
    rejected = {r['way'] for _, _, _, r in candidates if 'bend' in r and r['result'] == 'unconfirmed landing'}
    separate_edges([f for _, f, _, r in candidates if r['result'] != 'unconfirmed landing'
                    and not ('bend' in r and r['way'] in rejected)])
    next_index, renumbered = {}, {}
    for tile, fit, shape, row in candidates:
        if 'bend' in row and row['way'] in rejected:
            row['result'] = 'unconfirmed landing'
        if row['result'] == 'unconfirmed landing':
            continue
        if 'bend' in row:
            # At the bend the exit is sideways. End the longitudinal blend
            # within the shared platform, before it crosses the far side.
            i = row['bend']
            gap = fit['approaches'][i][0]
            fades = fit.setdefault('fades', [[d, d+fit['margin']] for d, _ in fit['approaches']])
            fades[i] = [gap, round(gap+min(fit['half']+.2, fit['margin']), 4)]
        if row.get('survey') is False:
            # Keep indices dense even if a preceding landing was rejected.
            key = row['tile']
            index = next_index.get(key, len(tile.setdefault('flights', [])))
            renumbered[key, row['index']] = index
            row['index'] = fit['index'] = index
            next_index[key] = index + 1
        tile.setdefault('stairFits', []).append(fit)
        # The owner alone emits stone. Other tiles share the continuous
        # walking surface, including approaches and shoulders.
        reach = max(a[0] for a in fit['approaches'])+fit['margin']
        if 'fades' in fit:
            reach = max(a[1] for a in fit['fades'])
        spread = max(fit['margin'], *fit.get('sideWidths', [0]))
        for k in boxes.query(shape, predicate='dwithin', distance=reach+spread+2):
            if neighbours[k] is not tile:
                neighbours[k].setdefault('stairHalo', []).append(dict(fit, index=-1))
    for _, _, _, row in candidates:
        if 'connects' in row:
            key, other = row['connects']
            row['connects'][1] = renumbered.get((key, other), other)
    for previous, row in replacements:
        if row['result'] != 'unconfirmed landing':
            previous.update(row)
    if measure_climbs is not None:
        from terrain_stair_grades import preserve_climbs
        preserve_climbs(tiles, region, obstacles[0], lidar, measure_climbs)
    clear_stair_routes(tiles, region, obstacles)
    return report
