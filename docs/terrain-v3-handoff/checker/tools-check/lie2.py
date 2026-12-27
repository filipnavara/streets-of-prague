import kit
for w,k,I in (("regions","59_60",["1409995295"]),("regions","61_65","1234050504 1509484418 1509484420 1509484421 324755522 488241388 488241404".split()),("census","76_39",["170323681","316093315"])):
    u,d,out,r=kit.tile(w,k); H,N=kit.builder("head",w,k),kit.builder("2H",w,k); tot=0
    for i in I:
        f=lambda b:[(f["status"],round(f.get("inside") or f.get("length") or 0,1),[(c["worst"],c["n"]) for c in f.get("clusters",[])]) for f in b["features"] if f["route"].split("#")[0].split("~")[0]=="OSM/w"+i]
        print(k,i,"H",f(H),"N",f(N),"build:",r.ledger.get("OSM/w"+i))
    # neighbour tile saying otherwise
import glob,json
for i in ("1409995295","1234050504","324755522","488241404","170323681"):
    print(i,[(p.replace("\\","/").split("/runs/2H/")[1],f["status"]) for p in glob.glob(str(kit.X.parent/"s1c/runs/2H/*/reports/*.json")) for f in json.load(open(p,encoding="utf-8")).get("features",[]) if f["route"].startswith("OSM/w"+i)])
