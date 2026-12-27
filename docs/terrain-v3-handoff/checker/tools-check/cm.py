import json,kit
for k in("76_39","104_73"):
    a=json.load(open(kit.X/f"out/meas/rep/{k}.json",encoding="utf-8")); b=kit.builder("2H","census",k); print(k,a.get("checker"),a["features"]==b["features"],a.get("clusters"))
