import kit,shapely,numpy as np,collections,sys
E=kit.variant("H")[0]
for w,ts in (("nine",kit.NINE),("regions",["61_65","58_64","59_59","55_59","60_64","58_65","65_65"]),("census",["76_39","82_71"])):
    for t in ts:
        u,d,out,k=kit.tile(w,t); b=shapely.box(*out[0]); W=[x for x in d["ways"] if len(x["pts"])>1 and (x["tags"].get("highway") in E.WALKS or x["tags"].get("highway") in E.ROADS)]
        at=collections.defaultdict(list)
        for x in W:
            for p in {tuple(q) for q in np.round(x["pts"][:,:2],1)}: at[p].append(x)
        deep=[x for x in W if E.absent(x["tags"]) and shapely.LineString(x["pts"][:,:2]).intersects(b)]
        flat=lambda x: x["tags"]["highway"]!="steps"
        openw=lambda x: not E.absent(x["tags"]) and flat(x) and E.below(x["tags"]) is None and E.layer(x["tags"])==0 and x["tags"].get("tunnel","no")=="no" and x["tags"].get("covered","no")=="no" and x["tags"].get("indoor","no")=="no"
        got=[]
        for x in deep:
            if flat(x):
                o=[y for e in(0,-1) for y in at[tuple(np.round(x["pts"][e][:2],1))] if openw(y)]
                if o: got.append((x["id"],x["tags"].get("level"),x["tags"].get("tunnel"),[(y["id"],y["tags"].get("level"),y["tags"]["highway"]) for y in o]))
        print(w,t,"deep",len(deep),"opens",len(got),got[:6])
