import json, sys; from pathlib import Path
O = Path(__file__).resolve().parents[1] / "out"
K = [("strict over 0.5 m", "new or grown faults over 0.5 m"), ("grown <0.05", "grew by up to 0.05 m"), ("fallback", "longer fallback"), ("foot new", "new footpath faults"), ("foot grown", "footpath faults that grew past"), ("worse decks", "places of decks"), ("foot nearer/further", "footpath, nearer"), ("land nearer/further", "land, nearer"), ("foot >1m", "footpath, area over"), ("land >1m", "land, area over"), ("lidar >1m", "open land over 1 m")]
for p in sys.argv[1:]:
    I = json.loads((O / f"gate-{p}.json").read_text(encoding="utf-8"))["items"]; print("==", p, "names asked", sum(len(i.get("names") or []) for i in I if i["state"] in ("fail", "open") and any(k in i["item"] for _, k in K[:5])), [ (i["item"][:70], i["state"]) for i in I if i["state"] in ("fail","open") and not any(k in i["item"] for _, k in K)])
    for n, k in K: print("  ", n, "|", " | ".join(f"{i['item'].split(':')[0]} {i['state']} {i['m2'] if i.get('m2') else len(i.get('names') or [])}" for i in I if k in i["item"] and "platform" not in i["item"]))
