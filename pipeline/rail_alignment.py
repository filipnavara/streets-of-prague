"""Fit railway nodes to surveyed tracks without switching branches mid-run.

A survey can include a siding missing from OSM, a new layout, or just one side
of a switch. Choose a sequence of survey feet along the *mapped* railway. Then
limit the change of direction and spacing, including at the shared switch nodes.
All coordinates and offsets are in metres.
"""

from collections import defaultdict
from itertools import combinations
import math

import numpy as np
from scipy import sparse
import shapely


def retained_links(points, ways, survey):
    """Physical main-line track left in place during works, in metres.

    A disused spur, an abandoned track bed or a proposed line isn't evidence
    of a missing railway. Require a *mapped* run tied into the live network
    at two different nodes, with a matching survey along its entire length.
    A surveyed continuation under reconstruction can lead out to a platform,
    but cannot itself establish the two connections. Passenger service is a
    separate decision made by the timetable matcher.
    """
    if not len(survey):
        return set()
    tree = shapely.STRtree([shapely.LineString(line) for line in survey if len(line) > 1])
    live = {n for tags, ns in ways.values() if tags.get("railway") == "rail" for n in ns}
    retired, works = {}, {}
    for k, (tags, ns) in ways.items():
        kind = tags.get("railway")
        if kind not in ("disused", "construction") or tags.get(kind + ":railway") != "rail":
            continue
        if tags.get("tunnel", "no") != "no" or len(ns) < 2 or not all(n in points for n in ns):
            continue
        cross = kind == "disused" and tags.get("service") == "crossover"
        if not cross and (tags.get("usage") != "main" or tags.get("service")):
            continue
        # A nearby axis at just the ends can be a pair of crossing tracks.
        # Include the mapped vertices and sample the long chords between them.
        line = shapely.LineString([points[n] for n in ns])
        if line.length < .01:
            continue
        samples = shapely.points(shapely.get_coordinates(shapely.segmentize(line, 3.0)))
        # More latitude for the new layout of a station approach, still less
        # than a track spacing. Never use a single point on a neighbouring line.
        limit = 1.0 if kind == "disused" else 2.5
        if len(set(tree.query(samples, predicate="dwithin", distance=limit)[0])) == len(samples):
            (retired if kind == "disused" else works)[k] = ns

    def components(groups):
        touching = defaultdict(set)
        for key, ns in groups.items():
            for n in ns:
                touching[n].add(key)
        remaining = set(groups)
        while remaining:
            todo = [remaining.pop()]
            keys, nodes = set(), set()
            while todo:
                key = todo.pop()
                keys.add(key)
                for n in groups[key]:
                    nodes.add(n)
                    for other in touching.pop(n, ()):
                        if other in remaining:
                            remaining.remove(other)
                            todo.append(other)
            yield keys, nodes

    keep, extend = set(), set()
    for keys, nodes in components(retired):
        if len(nodes & live) < 2 or not any(ways[k][0].get("usage") == "main" for k in keys):
            continue
        keep.update(keys)
        extend.update(nodes - live)
    for keys, nodes in components(works):
        if nodes & extend:
            keep.update(keys)
    return keep


def runs(neighbours):
    """Undirected runs between buffers and junctions, across OSM way boundaries."""
    seen = set()
    # Do rings last. A ring has no preferred start, so pin its lowest id.
    for start in sorted(neighbours, key=lambda n: (len(neighbours[n]) == 2, n)):
        for end in sorted(neighbours[start]):
            if (start, end) in seen:
                continue
            path = [start]
            while (path[-1], end) not in seen:
                prev = path[-1]
                seen.update(((prev, end), (end, prev)))
                path.append(end)
                if len(neighbours[end]) != 2:
                    break
                end, = neighbours[end] - {prev}
            yield path


def select(nodes, neighbours, candidates):
    """Minimum-cost sequence of lateral corrections along each run.

    Prefer a close, parallel axis. The cost of changing offset scales with
    distance along the track: a 1 m change in 80 m is ordinary, in 4 m it is
    usually a jump onto a different branch. The unsnapped point is also an
    option where none of the surveyed axes follow the mapped railway.
    """
    choices = {}
    for n, around in neighbours.items():
        here = candidates.get(n, ())
        shifts = np.array([(0., 0.), *(offset for offset, cost in here)])
        costs = np.array([1.8 if here else 0., *(cost for offset, cost in here)])
        if len(around) != 2:
            # One common position for every route through a switch.
            j = costs.argmin()
            shifts, costs = shifts[[j]], costs[[j]]
        choices[n] = shifts, costs

    selected = {}
    for path in runs(neighbours):
        if path[0] == path[-1]:
            shifts, costs = choices[path[0]]
            j = costs.argmin()
            choices[path[0]] = shifts[[j]], costs[[j]]
        offsets, total = choices[path[0]]
        previous = []
        for a, b in zip(path, path[1:]):
            new, cost = choices[b]
            scale = .20 + .05 * math.dist(nodes[a], nodes[b])
            step = total[:, None] + np.sum((offsets[:, None] - new)**2, axis=2) / scale**2
            previous.append(step.argmin(axis=0))
            total = step.min(axis=0) + cost
            offsets = new
        best = total.argmin()
        for i in reversed(range(len(path))):
            n = path[i]
            selected[n] = choices[n][0][best]
            if i:
                best = previous[i - 1][best]
    return selected


def length(vectors):
    return np.linalg.norm(vectors, axis=1)


def constraints(points, edges, turns, shifts, reach):
    """Bounds on operator @ shifts + initial, either its length or its projection."""
    def rows(ids, weights):
        return sparse.csr_matrix((weights.ravel(), (np.arange(len(ids)).repeat(ids.shape[1]), ids.ravel())),
                                 shape=(len(ids), len(points)))

    # No kink or collapsed segment between an anchored point and a survey gap.
    a, b = edges.T
    along = points[b] - points[a]
    span = length(along)
    edge = rows(edges, np.column_stack((-1 / span, 1 / span)))
    slack = np.zeros(len(points))

    if len(turns):
        # The difference in unit tangents is 2 sin(turn/2). Use the original
        # segment lengths as fixed stations, so the bound is convex. Permit
        # reductions in curvature, and at most ~0.8° of additional bend, less
        # on short segments. Only constrain through movements at a switch.
        a, b, c = points[turns].transpose(1, 0, 2)
        u, v = length(b - a), length(c - b)
        through = np.sum((b - a) * (c - b), axis=1) > .9 * u * v
        u, v = u[through], v[through]
        bend = rows(turns[through], np.column_stack((1 / u, -1 / u - 1 / v, 1 / v)))
        original = bend @ (points - points[0])
        yield bend, original, length(original) + np.minimum(.014, .001 * (u + v)), None
        # A pair of closely spaced OSM nodes can form a dogleg of its own.
        # Allow that segment to straighten if both adjoining turns improve.
        degree = np.bincount(edges.ravel(), minlength=len(points))
        middle = turns[through, 1]
        reduction = length(original) - length(original + bend @ shifts)
        slack[middle] = np.where(degree[middle] == 2, np.maximum(0, reduction), 0)
    a, b = edges.T
    yield edge, np.zeros_like(along), .044 + np.minimum(slack[a], slack[b]), None

    # Couple nearby rails even when they aren't joined in OSM. Compare each
    # node with the point opposite on its neighbour, not the nearest vertex
    # (their stations needn't coincide). Preserve a diverging pair at a switch
    # and keep parallel tracks from being pulled onto the same survey axis.
    clearance = 3.1
    tree = shapely.STRtree(shapely.linestrings(points[edges]))
    p, e = tree.query(shapely.points(points), predicate="dwithin", distance=clearance + 2 * reach)
    a, b = edges[e].T
    t = np.clip(np.sum((points[p] - points[a]) * along[e], axis=1) / span[e]**2, 0, 1)
    toward = points[a] + along[e] * t[:, None] - points[p]
    gap = length(toward)
    relative = length(shifts[p] - shifts[a] - (shifts[b] - shifts[a]) * t[:, None])
    limit = np.maximum(.10 * gap, gap - clearance)
    near = (a != p) & (b != p) & (gap > .0001) & ((gap < 2.8) | (relative > .42 * limit))
    # A foot at the next node on this same track is already constrained by
    # the edge above. It isn't an independent parallel track.
    links = sparse.csr_matrix((np.ones(len(edges)), edges.T), shape=(len(points), len(points)))
    links += links.T
    adjacent = np.asarray(links[p, np.where(t < .5, a, b)]).ravel() > 0
    near &= ~(((t == 0) | (t == 1)) & adjacent)
    ids = np.column_stack((p[near], a[near], b[near]))
    spacing = rows(ids, np.column_stack((np.ones(len(ids)), t[near] - 1, -t[near])))
    # Limit only motion *toward* another track. It must still be possible to
    # separate two parallel tracks that were drawn too close together.
    yield spacing, np.zeros((len(ids), 2)), limit[near], toward[near] / gap[near, None]

    yield sparse.eye(len(points)), np.zeros_like(points), np.full(len(points), reach), None


def project(target, movable, bounds):
    """Closest feasible offsets in least squares, keeping unsurveyed nodes fixed.

    Project against all bounds together. A local correction to a bad turn
    otherwise often just moves the kink by one node. The zero field (OSM) is
    feasible. Use accelerated proximal gradient on the dual: each row shrinks
    one 2D residual toward zero, and the transpose shares the correction among
    its nodes. Rows with slack and no active neighbour leave an exact survey
    match unchanged.
    """
    matrices, initial, limits, axes = zip(*bounds)
    matrix = sparse.vstack(matrices, format="csr")[:, movable]
    norm = np.sqrt(np.asarray(matrix.power(2).sum(axis=1)).ravel())
    used = norm > 1e-8
    scale = norm[used]
    op = matrix[used].multiply(1 / scale[:, None]).tocsr()
    radius = np.concatenate(limits)[used] / scale
    axis = np.vstack([v if v is not None else np.zeros_like(p) for v, p in zip(axes, initial)])[used]
    directed = np.flatnonzero(length(axis))
    direction = axis[directed]
    residual = op @ target[movable] + np.vstack(initial)[used] / scale[:, None]
    # Absolute row sums bound the steps for the dual Hessian op @ op.T.
    absolute = abs(op)
    step = 1 / (absolute @ (absolute.T @ np.ones(len(radius))))
    dual = previous = np.zeros_like(residual)
    for i in range(600):
        error = residual - op @ (op.T @ dual)
        if i % 20 == 0:
            size = length(error)
            size[directed] = np.sum(error[directed] * direction, axis=1)
            if np.all((size - radius) * scale < .0005):
                break
        trial = dual + error * step[:, None]
        trial[directed] = direction * np.maximum(0, np.sum(trial[directed] * direction, axis=1))[:, None]
        updated = trial * np.maximum(0, 1 - step * radius / np.maximum(length(trial), 1e-12))[:, None]
        dual = updated + (updated - previous) * (i / (i + 3))
        previous = updated
    result = target.copy()
    result[movable] -= op.T @ dual
    return result


def align(nodes, ways, candidates, reach):
    """One position per OSM node, also where several surveyed axes are plausible."""
    if not candidates:
        return {}
    neighbours = defaultdict(set)
    for way in ways:
        nds = [n for n in way if n in nodes]
        for a, b in zip(nds, nds[1:]):
            if math.dist(nodes[a], nodes[b]) > .001:
                neighbours[a].add(b)
                neighbours[b].add(a)

    selected = select(nodes, neighbours, candidates)
    ids = sorted(neighbours)
    if not ids:
        return {}
    index = {n: i for i, n in enumerate(ids)}
    edges = np.array([(index[a], index[b]) for a in ids for b in sorted(neighbours[a]) if a < b])
    turns = np.array([(index[a], index[b], index[c]) for b in ids
                      for a, c in combinations(sorted(neighbours[b]), 2)])
    points = np.array([nodes[n] for n in ids])
    shifts = np.array([selected[n] for n in ids])
    movable = np.array([n in candidates for n in ids])
    fitted = project(shifts, movable, constraints(points, edges, turns, shifts, reach))
    return {n: tuple(q) for n, q in zip(ids, points + fitted) if n in candidates}
