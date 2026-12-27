from ed import Ed
r=Ed("rules.py")
r.sub('''    whatever floor is over it, blames nothing that crosses it, and lends no other way its height."""
    return t.get("highway") in WALKS and t.get("bridge", "no") == "no" and floors(t)[0] <= -2


def climb(w):
\'\'\')
''','''    whatever floor is over it, blames nothing that crosses it, and lends no other way its height. (But
    `reached`.)"""
    return t.get("highway") in WALKS and t.get("bridge", "no") == "no" and floors(t)[0] <= -2


def reached(data):
    """The walks two storeys down or more that a path in the open leads onto without a step: the map counts
    the floors from a street far above, and the ground itself may be their floor. Where it is, they are
    judged on it as any other (`judge`)."""
    at, todo, got = collections.defaultdict(list), [], set()
    ends = lambda w: (tuple(np.round(w["pts"][k][:2], 1)) for k in (0, -1))
    for w in data["ways"]:
        t = w["tags"]
        if len(w["pts"]) < 2 or t.get("highway") not in WALKS - {"steps"} or t.get("bridge", "no") != "no":
            continue
        if absent(t):
            for p in {tuple(p) for p in np.round(w["pts"][:, :2], 1)}:
                at[p].append(w)
        elif floors(t) == (0, 0) and layer(t) == 0 and not any(t.get(k, "no") != "no" for k in ("tunnel", "covered", "indoor")):
            todo += ends(w)
    while todo:
        for w in at.pop(todo.pop(), ()):
            if w["id"] not in got:
                got.add(w["id"])
                todo += [tuple(p) for p in np.round(w["pts"][:, :2], 1)]
    return got


def climb(w):
\'\'\')
''')
r.sub('''w["tags"].get("highway") in WALKS) and not absent(w["tags"])]
    spans\'\'\')''','''w["tags"].get("highway") in WALKS) and (w["id"] in level_ or not absent(w["tags"]))]
    spans\'\'\')
    e.sub(\'\'\'    """[(route id, mode''' if 0 else '''w["tags"].get("highway") in WALKS) and (w["id"] in level_ or not absent(w["tags"]))]
    spans\'\'\')''')
r.sub('''(kind in ROADS or kind in WALKS) and not absent(w["tags"]):''','''(kind in ROADS or kind in WALKS) and (w["id"] in level_ or not absent(w["tags"])):''')
r.sub('''        if len(w["pts"]) > 1 and absent(w["tags"]):
            g =''','''        if len(w["pts"]) > 1 and absent(w["tags"]) and w["id"] not in lying:
            g =''')
r.save()
