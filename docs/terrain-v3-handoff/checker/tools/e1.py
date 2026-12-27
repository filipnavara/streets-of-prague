from ed import Ed
e=Ed("../repo/pipeline/terrain3/expect.py")
e.sub('''HIDDEN = 1.2  # m: how far a floor may be from a height only the street's known ends give
''','''HIDDEN = 1.2  # m: the most a floor may be from a height only the street's known ends give
# How far it may be, by the way to the nearest known height: what its height may be wrong by, a metre of the way.
GRADE_DOUBT = 0.12   # a street or a path that may climb (no steeper than most of the city's do)
LEVEL_DOUBT = 0.01   # a floor mapped on one level below
STEPS_DOUBT = 0.15   # ... of its climb: a flight whose steps are counted (a step is 0.14 to 0.18 m)
FLIGHT_DOUBT = 0.4   # ... of its climb: one whose steps are not (as the solver has it)
MEETS = 2.0   # m along a way from where it meets another that a step in it is one between the two
''')
e.sub('''from scipy.sparse.csgraph import connected_components
''','''from scipy.sparse.csgraph import connected_components, dijkstra
''')
e.sub('''            links += [(a, b, max(d * stiff, 0.02), (up or 0.0) * d / g.length) for a, b, d in zip(ids[:-1], ids[1:], np.diff(s)) if a != b]
''','''            steps_ = mode == "way" and tags.get("highway") == "steps"
            doubt = (STEPS_DOUBT if tags.get("step_count", "").isdigit() else FLIGHT_DOUBT) * abs(up) / g.length if up is not None else STAIR_SLOPE if steps_ else LEVEL_DOUBT if stiff == 0.05 else GRADE_DOUBT
            links += [(a, b, max(d * stiff, 0.02), (up or 0.0) * d / g.length, d * doubt) for a, b, d in zip(ids[:-1], ids[1:], np.diff(s)) if a != b]
''')
e.sub('''            kept.append((rid, g, s, np.array(ids), found))
        for point, ends in tips_of.items():
            links += [(node[a], node[b], 0.05, 0.0) for a in ends for b in at_point[point] if a != b and not apart(a, b)]
        for keys in at_point.values():
            links += [(node[a], node[b], 0.05, 0.0) for a in keys for b in keys if a[3] == b[3] and a[-1] is None and b[-1] is not None]
        for i, (a, p) in enumerate(tips):
            links += [(a, b, 0.5, 0.0) for b, q in tips[i + 1:] if a != b and np.hypot(*(p - q)) < 0.7]
''','''            kept.append((rid, g, s, np.array(ids), found))
        for point, ends in tips_of.items():
            links += [(node[a], node[b], 0.05, 0.0, 0.0) for a in ends for b in at_point[point] if a != b and not apart(a, b)]
        for keys in at_point.values():
            links += [(node[a], node[b], 0.05, 0.0, 0.0) for a in keys for b in keys if a[3] == b[3] and a[-1] is None and b[-1] is not None]
        for i, (a, p) in enumerate(tips):
            links += [(a, b, 0.5, 0.0, 0.0) for b, q in tips[i + 1:] if a != b and np.hypot(*(p - q)) < 0.7]
        # Which ways meet on one floor, and where: each at a point of the map, at the same node or at
        # one's end (as the heights are joined).
        users = collections.defaultdict(set)
        for (rid, _, mode, _), (_, g, s, ids, _) in zip(lines, kept):
            for n in ids.tolist() if mode == "way" else ():
                users[n].add(rid)
        for point, keys in at_point.items():
            ends = tips_of.get(point, ())
            for a in keys if point[0] == "way" else ():
                for b in keys:
                    if a == b or not apart(a, b) and (a in ends or b in ends):
                        for rid in users[node[a]]:
                            meets[rid] |= {(point[1:], o) for o in users[node[b]] if o != rid}
''')
e.sub('''        a, b, d, up = (np.array(v) for v in zip(*links))
        net =''','''        a, b, d, up, loose = (np.array(v) for v in zip(*links))
        net =''')
e.sub('''        height = between(sure, height)
        # On or under''','''        # (How far each is from what is known, by what the way there may be wrong by.)
        known_ = np.flatnonzero(sure)
        doubt = dijkstra(sparse.coo_matrix((np.maximum(np.r_[loose, loose], 1e-9), (np.r_[a, b], np.r_[b, a])), (n, n)).tocsr(), False, known_, min_only=True) if len(known_) else np.full(n, np.inf)
        height = between(sure, height)
        # On or under''')
e.sub('''np.where(ok | own, 0.0, HIDDEN), how)
        return result
    along = through()
''','''np.where(ok | own, 0.0, np.minimum(doubt[ids], HIDDEN)), how)
        return result
    meets = collections.defaultdict(set)  # {way: {(point, another way that meets it there on its floor)}}
    along = through()
''')
e.sub('''        z.how = lambda p: int(how[np.abs(s - g.project(shapely.Point(p))).argmin()])
''','''        z.how = lambda p: int(how[np.abs(s - g.project(shapely.Point(p))).argmin()])
        z.meets = sorted(meets[rid])
''')
e.sub('''def judge(data, output, render, collision):
''','''def joints(ridden):
    """[Problem] where a way that is judged by its ends meets another on its floor, and nobody could walk
    from one to the other: their floors are over JUMP apart there, or the other has a step that high
    within MEETS of it. What is known of a hidden floor may be further off than that floor is wrong;
    what it joins says it all the same. `ridden`: {route: (points on the floor, z_at, its problems)}."""
    out, parts = [], collections.defaultdict(list)
    for rid in ridden:
        parts[rid.split("#")[0]].append(rid)

    def at(rid, xy):
        """The floor a route has at a point of it, and how far along it is; or None."""
        p = ridden[rid][0]
        k = int(np.hypot(*(p[:, :2] - xy).T).argmin()) if len(p) else -1
        return (p[k, 2], k) if k >= 0 and np.hypot(*(p[k, :2] - xy)) <= STEP else None
    for rid, (p, z_at, _) in ridden.items():
        for xy, other in getattr(z_at, "meets", ()):
            here = at(rid, xy)
            if here is None or not z_at(np.asarray(xy))[1]:
                continue  # (not in this part of it, or where its height is known: there it is judged by that)
            for o in parts[other]:
                there = at(o, xy)
                if there is None:
                    continue
                off = here[0] - there[0]
                if abs(off) <= JUMP:
                    q = ridden[o][0]
                    near = [float(t.split()[0]) for c, w, _, t in ridden[o][2] if c == "step" and np.hypot(*(np.asarray(w) - xy)) <= MEETS]
                    off = max(near, key=abs, default=0.0)
                if abs(off) > JUMP:
                    out.append(Problem("step", rid, (*xy, float(here[0])), f"{off:+.2f} m where {other} meets it", mesh="collision"))
    return out


def judge(data, output, render, collision):
''')
e.sub('''    made, problems, notes, unknown = [], [], {}, set()
''','''    made, problems, notes, unknown, ridden = [], [], {}, set(), {}
''')
e.sub('''            unknown.add(rid)
            continue
''','''            unknown.add(rid)
            continue
        ridden[rid] = pts, z, bad
''')
e.sub('''    expect = Expect({r[0]: r[2].length for r in routes if r[0] not in unknown}''','''    problems += joints(ridden)
    expect = Expect({r[0]: r[2].length for r in routes if r[0] not in unknown}''')
e.save()
