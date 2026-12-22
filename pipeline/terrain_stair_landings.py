"""Connect surveyed steps to the actual ground, including other flights.

LiDAR can describe the right level where the renderer's base mesh has
already jumped to an adjoining terrace. Use the scans for evidence and
sample the built mesh separately for the contact with unmodified ground.
"""

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import shapely as s

# Long enough to see the opposite landing across a short path. Sample
# the mesh twice as often as the scan to catch narrow terrace boundaries.
REACH = 12.
STEP = .125
D = np.arange(0., REACH+STEP, STEP)
SAMPLER = Path(__file__).resolve().parents[1]/'scripts/sample-stair-ground.mjs'


def mesh_samples(overlay, base, ends):
    request = dict(count=len(D), step=STEP, ends=[
        [*e.origin, *e.axis, min(.45, e.width*.25)] for e in ends])
    result = subprocess.run(['node', str(SAMPLER), str(overlay), str(base)],
                            input=json.dumps(request), text=True, stdout=subprocess.PIPE, check=True)
    samples = np.array(json.loads(result.stdout), dtype=float)
    if samples.shape != (len(ends), len(D), 3) or not np.isfinite(samples).all():
        raise ValueError('Missing stair landing ground')
    return samples


@dataclass
class Landing:
    fit: dict
    side: int
    origin: np.ndarray
    axis: np.ndarray
    height: float
    width: float
    hard: float
    building: float
    water: float
    scans: np.ndarray
    ground: np.ndarray | None = None

    @property
    def approach(self):
        return self.fit['approaches'][self.side]

    @property
    def margin(self):
        return self.fit['margin']


def landing_at(fit, side, region, hard, buildings, water, lidar, photo):
    """Measure clear space over the entire width affected by grading."""
    i = -side
    along, h = fit['profile'][i]
    left, right = fit['edges'][i]
    width = right-left
    axis = np.array([fit['dx'], fit['dy']])
    normal = axis[::-1]*[-1, 1]
    origin = np.array([fit['x'], fit['y']])+along*axis+(left+right)*.5*normal
    axis *= 1 if side else -1
    end = origin+REACH*axis
    centre = s.LineString([origin, end])
    front = origin + np.array([-1, 1])[:, None]*(width/2+fit['margin'])*normal
    strip = s.Polygon(np.vstack([front, front[::-1]+REACH*axis]))

    def first(shape):
        points = s.get_coordinates(shape)
        if not len(points):
            return REACH
        return float(np.clip(np.min((points-origin) @ axis), 0, REACH))

    def contact(index, shape):
        hits = index.geometries.take(index.query(shape, predicate='intersects'))
        return first(s.intersection(hits, shape))

    clearance = min(contact(hard, strip), first(strip.difference(region)))
    line = origin + D[::2, None]*axis
    probes = line[:, None] + normal*min(.6, width*.225)*np.array([-1, 0, 1])[None, :, None]
    # A mapped-only flight has photo coverage of the run and its first
    # three metres of landing. Test longer exits against bare earth.
    sources = (lidar,) if fit.get('path') else (lidar, photo)
    scans = [np.median(source(*probes.reshape(-1, 2).T).reshape(-1, 3), axis=1)-h
             for source in sources if source is not None]
    return Landing(fit, side, origin, axis, h, width, clearance, contact(buildings, centre),
                   contact(water, centre), np.array(scans))


def facing(i, ends, index):
    """Find the nearest compatible opposite end. Never pair across traffic."""
    e = ends[i]
    normal = e.axis[::-1]*[-1, 1]
    candidates = []
    for j in index.query(s.Point(e.origin), predicate='dwithin', distance=REACH+e.width):
        other = ends[j]
        if e.fit is other.fit:
            continue
        vector = other.origin-e.origin
        distance, offset = vector @ e.axis, abs(vector @ normal)
        if .3 < distance < REACH and offset < e.width/2+.75:
            candidates.append((distance, offset, int(j)))
    for distance, offset, j in sorted(candidates):
        other = ends[j]
        rise = other.height-e.height
        if e.side == other.side or e.axis @ other.axis > -.85:
            continue
        if distance < 1 or offset > .4*e.width or abs(rise) > .25*distance:
            continue
        if min(e.hard, other.hard, e.building, other.building) < distance*.55+.25:
            continue
        n = round(distance/(2*STEP))+1
        path = e.scans[0, :n]
        if np.isfinite(path).all() and np.max(abs(path-np.linspace(0, rise, n))) <= .4:
            return (j, distance), True
    return None, bool(candidates)


def connect(e, other, distance):
    # A small overlap keeps the middle of the path off the base terrace
    # even with a slight turn between the two stair axes.
    reach = .55*distance
    e.approach[:] = [round(reach, 4), round(e.height+.55*(other.height-e.height), 4)]
    cap = min(reach+e.margin, e.hard-.03, e.building-.10)
    return reach, cap


def match_short_end(e):
    """A kerb can leave no room to taper. Share a small correction among risers."""
    k = max(1, round(e.margin/STEP))
    contact = e.ground[k:k+3]
    change = np.median(contact[:, 1])-e.height
    if abs(change) > 1 or np.max(np.ptp(contact, axis=1)) > .5:
        return
    fit = e.fit
    heights = np.array(fit['profile'])[:, 1]
    rise = heights[-1]-heights[0]
    steps = np.diff(heights)
    steps = steps[steps > 0]
    sign = 1 if e.side else -1
    # Keep every riser in the original plausible height range.
    lower = max(.105/steps.min()-1, -.4)
    upper = .20/steps.max()-1
    change = np.clip(sign*change, lower*rise, upper*rise)*sign
    fraction = (heights-heights[0])/rise
    heights += np.clip(change, -.68, .68)*(fraction if e.side else 1-fraction)
    for p, h in zip(fit['profile'], heights):
        p[1] = round(float(h), 4)
    fit['low'], fit['high'] = fit['profile'][0][1], fit['profile'][-1][1]
    e.approach[1] = fit['profile'][-e.side][1]


def measured_exit(e, limit):
    """Cross a false terrace only when a scan continues to the same level.

    The centre and one neighbour must return to the landing. The third
    probe can legitimately be on the far side of the retaining wall.
    """
    cap = min(7., limit)
    raw = e.ground[:, 1]-e.height
    for measured in e.scans:
        scan = np.interp(D, D[::2], measured)
        for k in range(round(1/STEP), int((cap-.06)/STEP)+1):
            length = D[k]
            if not np.isfinite(scan[:k+1]).all() or abs(scan[k]-raw[k]) > .32 or abs(scan[k]) > .35*length:
                continue
            if (np.max(abs(scan[:k+1]-np.linspace(0, raw[k], k+1))) > .65 or
                    np.max(abs(np.diff(scan[:k+1]))) > .30):
                continue
            tail = e.ground[k:k+5]
            if np.max(abs(np.diff(tail[:, 1]))) > .35 or np.min(abs(tail[:, ::2]-tail[:, 1:2])) > .35:
                continue
            if np.max(abs(raw[:k]-np.linspace(0, raw[k], k))) < 1.:
                continue
            e.approach[:] = [length, round(float(e.ground[k, 1]), 4)]
            # Return to the unmodified ground while the same terrace
            # is still beneath the path, before its next retaining edge.
            return length, min(cap, length+min(e.margin, .5))


def separate_walk(e, paths, target, end):
    """Find a path on another terrace before extending a landing onto it.

    A long fade can make the flight centre look smooth while carving a
    trench across a real walk further up the bank. Require half a metre
    where the centre and both sides of the mesh agree with bare earth.
    """
    bare = np.interp(D, D[::2], e.scans[0])
    agree = (np.max(abs(e.ground-e.height-bare[:, None]), axis=1) < .45) & (abs(bare-target) > 1.)
    count = round(.5/STEP)+1
    supported = np.convolve(agree, np.ones(count), 'valid') == count
    distances = D[:len(supported)]
    near = distances[supported & (distances >= max(2.5, e.approach[0]+.5)) & (distances < end)]
    if not len(near):
        return None
    points = s.points(e.origin + near[:, None]*e.axis)
    hits, _ = paths.query(points, predicate='dwithin', distance=(e.width+e.margin)/2)
    if len(hits):
        return near[hits.min()]-.5


def level_apron(e):
    """Keep a short landing level where bare earth turns down a wall.

    The last laser cell before a drop can slope away from the actual
    step. Require both the beginning of the scan and two tracks of the
    existing pavement to support the landing. A real sloping path or a
    continuous flight should keep its measured grade.
    """
    length, height = e.approach
    sign = 1 - 2*e.side
    if not 0 < length <= 1.5 or sign*(height - e.height) <= .2:
        return
    k = round(length/STEP)
    scan = e.scans[0]
    if (np.min(abs(scan[1:k//2+1])) > .15 or
            not np.all(sign*scan[k//2+3:k//2+5] > .85)):
        return
    patch = e.ground[k//2:k+1]
    error = np.max(abs(patch-e.height), axis=0)
    if error[1] < .16 and min(error[::2]) < .16:
        e.approach[1] = round(float(np.median(patch[:, 1])), 4)


def transition(e, neighbour, paths=None):
    """Keep good landings. Otherwise find the shortest safe return to the mesh."""
    if not neighbour:
        level_apron(e)
    raw = e.ground[:, 1]-e.height
    length, height = e.approach
    reach = length+e.margin
    target = np.minimum(1., D/max(.01, length))*(height-e.height)
    keep = (length, reach)

    def peak(start, end):
        # Same smoothstep as profileAt in src/map/stairFit.ts.
        t = np.clip((D-start)/(end-start), 0, 1)
        z = target+(raw-target)*t*t*(3-2*t)
        return np.max(abs(np.diff(z)[:int(np.ceil(end/STEP))]))

    best = peak(*keep)
    if best < .12:
        return keep
    cap = min(10., max(reach, min(e.hard, e.building-.35)-.05))
    start = min(length, 1.)
    # A steep bank may begin just beyond a perfectly sound path.
    # Return to the unmodified ground on the flat, before that bank.
    # Never shorten one half of a shared landing.
    if not neighbour:
        for k in range(round(1.5/STEP), round(reach/STEP), 2):
            window = slice(k-2, k+3)
            if np.max(abs(raw[window]-target[window])) > .3:
                continue
            if np.max(abs(np.diff(raw[window]))) > .1:
                continue
            agreement = abs(e.scans[:, k//2]-raw[k])
            if np.any(agreement < .32) and peak(0., D[k]) < .095:
                return 0., D[k]
    if best > .16:
        exit = measured_exit(e, cap)
        if exit:
            return exit
    # On a quay the ground can be the top of a wall. Tapering up onto it
    # and then down into water is not a continuous landing.
    if e.water < cap+1 and best > .35 and abs(raw[round(cap/STEP)]) > 1:
        return None
    if cap < .9 and not length:
        if e.water < 1 and np.max(abs(raw[:4])) > 1.3:
            return None
        if best > .155:
            match_short_end(e)
        return keep
    answer = keep
    for end in [reach, *np.arange(reach+.5, cap, .5), cap]:
        value = peak(start, end)
        if value < best:
            best, answer = value, (start, end)
        if best < .10:
            break
    if paths is not None and answer[1] > reach+.01:
        limit = separate_walk(e, paths, target, answer[1])
        if limit is not None:
            # Keep the first metre of landing. End on the original
            # surface before the wall if it already agrees there.
            stops = D[(D >= max(2., start+1)) & (D <= limit)]
            if len(stops):
                stop = min(stops, key=lambda distance: peak(start, distance))
                if peak(start, stop) <= max(.18, best):
                    return start, stop
    return answer


def finish_landings(flights, tiles, region, obstacles, lidar, photo, sample, entrance=None):
    """Solve both ends before copying any grades to neighbouring tiles."""
    if not flights:
        return
    hard, buildings, _ = obstacles
    water = s.STRtree([s.Polygon(p[0], p[1:]).buffer(0) for t in tiles.values()
                       for p in t.get('areas', {}).get('water', [])])
    ends = [landing_at(fit, side, region, hard, buildings, water, lidar, photo)
            for fit, _ in flights for side in (0, 1)]
    for e, grid in zip(ends, sample(ends), strict=True):
        e.ground = grid
    index = s.STRtree([s.Point(e.origin) for e in ends])
    matches = [facing(i, ends, index) for i in range(len(ends))]
    paths = s.STRtree([s.LineString(w['pts']) for tile in tiles.values() for w in tile.get('walk', [])
                       if w['hw'] in ('footway', 'cycleway', 'path', 'pedestrian') and len(w['pts']) > 1
                       and not (w.get('level') or w.get('bridge') or w.get('tunnel'))])
    fades = [transition(e, near, None if match else paths) for e, (match, near) in zip(ends, matches)]
    rejected = {i//2 for i, fade in enumerate(fades) if fade is None}
    connected_feet = set()
    for i, (match, _) in enumerate(matches):
        if not match or not ends[i].side or i//2 in rejected:
            continue
        j, dist = match
        reverse = matches[j][0]
        if not reverse or reverse[0] != i or j//2 in rejected:
            continue
        connected_feet.add(j)
        fades[i] = connect(ends[i], ends[j], dist)
        fades[j] = connect(ends[j], ends[i], reverse[1])
        # Preserve the measured discrepancy for independent walking audits.
        row, other = flights[i//2][1], flights[j//2][1]
        row['connects'] = [other['tile'], other['index']]
        n = max(1, round(dist/(2*STEP)))
        row['gapError'] = round(float(max(
            np.max(abs(e.ground[:n:2, 1]-e.height-e.scans[0, :len(e.ground[:n:2])]))
            for e in (ends[i], ends[j]))), 3)
    for i, (fit, record) in enumerate(flights):
        if i in rejected:
            record['result'] = 'unconfirmed landing'
            continue
        pair = fades[2*i:2*i+2]
        if entrance and 2*i not in connected_feet:
            connection = entrance(ends[2*i], D)
            if connection:
                pair[0] = connection
                record['entrance'] = True
        if any(a != l or abs(b-l-fit['margin']) > .0001
               for (a, b), (l, _) in zip(pair, fit['approaches'])):
            fit['fades'] = np.round(pair, 4).tolist()
