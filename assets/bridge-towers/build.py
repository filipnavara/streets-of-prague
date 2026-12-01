"""Rebuild Charles Bridge's eastern tower and the paired Lesser Town gateway.

Run with the pipeline interpreter from any working directory. CityGML provides
three measured tower shells. The gateways and heraldry follow Prague City
Tourism's Old Town Bridge Tower and Lesser Town Bridge Towers descriptions.
"""

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from pyproj import Transformer
from shapely import union_all
from shapely.geometry import Polygon

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for folder in ("pipeline","assets/old-town-square","assets/prague-castle","assets/national-theatre","assets/municipal-house"):
    sys.path.insert(0,str(ROOT/folder))
from craft import Atlas, Building
from ipr_buildings import CACHE, buildings, krovak_to_local
from landmark_colours import pack_glb, parse_glb
from masonry import polygons
from osm_area import AREAS
from common import COLORS, images

# In the full-city survey frame, x follows the mapped pedestrian way to the
# east. Elevations are its deck/pavement levels, above the foundation masonry.
SITES = {
    "east": ("mostecka", "Old_Town_Bridge_Tower", "old-town-bridge-tower.glb",
             (-3720.855,2951.70), -13.54, 194.56, (81184,)),
    "west": ("lesser-town-bridge-towers", "Lesser_Town_Bridge_Towers", "lesser-town-bridge-towers.glb",
             (-4204.54,3069.16), -2.90, 192.0, (78361,78667)),
}


def outline(shape):
    return [[np.round(r.coords[:-1],3).tolist() for r in (p.exterior,*p.interiors)] for p in polygons(shape)]


def compile_sites(placements_only):
    w,s,e,n=AREAS["praha"]
    crs=f"+proj=tmerc +lat_0={(s+n)/2} +lon_0={(w+e)/2} +ellps=WGS84 +units=m"
    tr=krovak_to_local(crs)
    geo=Transformer.from_crs(crs,4326,always_xy=True)
    records={int(bid[1:]):fs for bid,fs in buildings(CACHE/"BD3_Prah_7-1.gml")
             if int(bid[1:]) in (81184,78361,78667)}
    tile=json.loads((ROOT/"public/data/praha_now/tiles/52_64.json").read_text())
    connector=next(b for b in tile["buildings"] if b["id"]=="way/460016966")
    for end,(name,node,filename,anchor,degrees,elevation,ids) in SITES.items():
        angle=math.radians(degrees)
        axes=np.array([[math.cos(angle),-math.sin(angle)],[math.sin(angle),math.cos(angle)]])
        def local(p):
            x,y=tr.transform(*p[:,:2].T)
            return np.column_stack(((np.column_stack((x,y))-anchor)@axes,p[:,2]-elevation))
        surfaces={ident:[(k,local(p),[local(h) for h in hs]) for k,p,hs in records[ident]] for ident in ids}
        masses={ident:union_all([Polygon(p[:,:2],[h[:,:2] for h in hs]).buffer(0) for k,p,hs in fs
                                 if k in (1,2)]) for ident,fs in surfaces.items()}
        mask=union_all(list(masses.values()))
        if end=="west":
            rings=[(np.array(r)-anchor)@axes for r in connector["rings"]]
            mask=mask.union(Polygon(rings[0],rings[1:]))
        placement=dict(name=name,origin=geo.transform(*anchor),axis=geo.transform(*(anchor+100*axes[:,0])),
                       elevation=elevation,polygons=outline(mask.buffer(0.35,join_style="mitre").simplify(0.04)))
        (HERE/f"{end}.json").write_text(json.dumps(placement,separators=(",",":"))+"\n")
        if placements_only:
            continue
        import east,west
        design=east if end=="east" else west
        mesh=Building(Atlas(1024,images(),COLORS))
        design.build(mesh,surfaces)
        path=ROOT/"public"/filename
        mesh.save(path,node,"Survey © IPR Praha, CC BY 4.0. Map © OpenStreetMap contributors. See assets/SOURCES.md.",extent=64)
        walk,walls=design.floor(mask,masses)
        doc,blob=parse_glb(path.read_bytes())
        floor={"pavement":outline(walk.difference(walls)),"walls":outline(walls)}
        if end=="east":
            floor["replacedWalls"]=[east.APPROACH_WALL]
        doc["nodes"][0]["extras"]={"walkingFloor":floor}
        path.write_bytes(pack_glb(doc,blob))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--placement-only",action="store_true")
    compile_sites(parser.parse_args().placement_only)
