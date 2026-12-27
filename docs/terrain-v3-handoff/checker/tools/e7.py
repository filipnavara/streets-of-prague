from ed import Ed
r=Ed("rules.py")
r.sub('''    e.sub(\'\'\'    result["order"], result["joins"] = expect.order, expect.joins
\'\'\',''','''    e.sub(\'\'\'    streets = [w for w in data["ways"] if len(w["pts"]) > 1 and (w["tags"].get("highway") in ROADS\'\'\',\'\'\'    level_ = reached(data)
    streets = [w for w in data["ways"] if len(w["pts"]) > 1 and (w["tags"].get("highway") in ROADS\'\'\')
    e.sub(\'\'\'    problems += joints(ridden, {\'\'\',\'\'\'    # A walk mapped far down that opens onto the ground lies on it where its ride is clean; where it is
    # not, the ground is not its floor, and it has none.
    deep = {w["id"] for w in data["ways"] if absent(w["tags"])}
    lying = {i for i in reached(data) if any(rid.split("#")[0] == i for rid in ridden)}
    off = collections.defaultdict(list)
    for p in problems:
        off[p.route.split("#")[0]].append(p.detail)
    lying -= off.keys()
    kept = lambda rid: rid.split("#")[0] not in deep or rid.split("#")[0] in lying
    problems, made = [p for p in problems if kept(p.route)], [m for m in made if kept(m.id)]
    ridden, notes = ({k: v for k, v in q.items() if kept(k)} for q in (ridden, notes))
    routes = [q for q in routes if kept(q[0])]
    problems += joints(ridden, {\'\'\')
    e.sub(\'\'\'    result["order"], result["joins"] = expect.order, expect.joins
\'\'\',''')
r.sub('''f"not drawn: {-min(k for _, k in v):g} storeys down") for i''','''f"not drawn: {-min(k for _, k in v):g} storeys down" + (f"; what is there is not its floor: {off[i][0]}" if off.get(i) else "")) for i''')
r.save()
