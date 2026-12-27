from ed import Ed
e=Ed("../repo/pipeline/terrain3/expect.py")
e.sub('''def joints(ridden):
    """[Problem] where a way that is judged by its ends meets another on its floor, and nobody could walk
    from one to the other: their floors are over JUMP apart there, or the other has a step that high
    within MEETS of it. What is known of a hidden floor may be further off than that floor is wrong;
    what it joins says it all the same. `ridden`: {route: (points on the floor, z_at, its problems)}."""
    out, parts = [], collections.defaultdict(list)
''','''def joints(ridden, stairs=frozenset()):
    """[Problem] where a way that is judged by its ends meets another on its floor, and nobody could walk
    from one to the other: their floors are over JUMP apart there, or the other has a step that high
    within MEETS of it. What is known of a hidden floor may be further off than that floor is wrong;
    what it joins says it all the same. `ridden`: {route: (points on the floor, z_at, its problems)}.
    And a whole floor below ground, of one height from way to way, that most of its flights (`stairs`,
    the ways that are; two at least) end over or under: every way of it is told, whether or not a
    flight joins that way itself."""
    out, parts = [], collections.defaultdict(list)
''')
e.sub('''    for rid, (p, z_at, _) in ridden.items():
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
''','''    floor = {rid: rid for rid, (p, z_at, _) in ridden.items() if getattr(z_at, "buried", False) and rid.split("#")[0] not in stairs and len(p)}

    def whole(rid):
        while floor[rid] != rid:
            rid = floor[rid]
        return rid
    for i in floor:  # (the parts of one way are one floor, whatever cuts it at the tile's edge)
        floor[whole(i)] = whole(next(k for k in parts[i.split("#")[0]] if k in floor))
    ends = collections.defaultdict(dict)
    for rid, (p, z_at, _) in ridden.items():
        for xy, other in getattr(z_at, "meets", ()):
            here = at(rid, xy)
            if here is None:
                continue  # (not in this part of it)
            for o in parts[other]:
                there = at(o, xy)
                if there is None:
                    continue
                off = here[0] - there[0]
                if rid in floor and o in floor and abs(off) <= JUMP:
                    floor[whole(o)] = whole(rid)
                if abs(off) <= JUMP:
                    near = [float(t.split()[0]) for c, w, _, t in ridden[o][2] if c == "step" and np.hypot(*(np.asarray(w)[:2] - xy)) <= MEETS]
                    off = -max(near, key=abs, default=0.0)
                if rid in floor and other in stairs:
                    ends[rid][other] = off
                # (Where its height is known it is judged by that.)
                if abs(off) > JUMP and z_at(np.asarray(xy))[1]:
                    out.append(Problem("step", rid, (*xy, float(here[0])), f"{off:+.2f} m where {other} meets it", mesh="collision"))
    flights = collections.defaultdict(dict)
    for rid, q in ends.items():
        flights[whole(rid)].update(q)
    for rid in floor:
        q = np.array(list(flights[whole(rid)].values()))
        for side in (q > JUMP, q < -JUMP):
            if len(q) > 1 and side.sum() > len(q) / 2:
                p = ridden[rid][0]
                out.append(Problem("step", rid, tuple(np.round(p[len(p) // 2], 2).tolist()), f"{np.median(q[side]):+.2f} m from {side.sum()} of the {len(q)} flights that join its floor", mesh="collision"))
    return out
''')
e.sub('''    problems += joints(ridden)
''','''    problems += joints(ridden, {w["id"] for w in data["ways"] if w["tags"].get("highway") == "steps"})
''')
e.sub('''            return result
    meets = collections''' if 0 else '''        return result
    meets = collections''','''        hid.update(buried)
        return result
    hid = set()   # the walks LiDAR is not read on: their heights are what their ends say
    meets = collections''')
e.sub('''        z.meets = sorted(meets[rid])
''','''        z.meets, z.buried = sorted(meets[rid]), rid in hid
''')
e.save()
