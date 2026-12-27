import kit,shapely
E=kit.variant("H")[0]
u,d,out,k=kit.tile("nine","60_62"); g=E.reached(d); b=shapely.box(*out[0])
for w in d["ways"]:
    if w["id"] in g and shapely.LineString(w["pts"][:,:2]).intersects(b): print(w["id"],w["tags"].get("level"),w["tags"].get("name"))
