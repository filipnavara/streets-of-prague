from ed import Ed
r=Ed("plants.py")
r.sub('''def told(rep, zone, route):
    s = {"same": [], "any": []}
''','''def told(rep, zone, route, lines):
    s = {"same": [], "any": []}
    for f in rep["features"]:   # (a walk that is not drawn, where its line goes through the stretch)
        if f["status"] == "absent" and any(zone.intersects(g) for g in lines[f["route"]]):
            v = [f["route"], "absent", *f["at"][:2], None]; s["any"].append(v)
            if f["route"] == route.split("#")[0].split("~")[0]: s["same"].append(v)
''')
r.sub('''    base = {v:''','''    lines = collections.defaultdict(list)
    for w in data["ways"]:
        if len(w["pts"]) > 1: lines[w["id"].split("~")[0]].append(shapely.LineString(w["pts"][:, :2]))
    base = {v:''')
r.sub('told(base[v], zones[n], rid)','told(base[v], zones[n], rid, lines)'); r.sub('told(rep, zones[n], rid)','told(rep, zones[n], rid, lines)')
r.save()
