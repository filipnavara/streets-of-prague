"""Sensitivity to neighbouring crops. This measures repeatability, not accuracy."""
from replay import *
def layers(row,region):
    out={}
    for group in 'zhlp':
        out[group]=unary_union([Polygon(r[0],r[1:]).buffer(0) for item in row['shapes'] if item['group']==group for r in item['polys']]).intersection(region)
    return out
def compare():
    gallery={r['id']:r for r in json.loads((ROOT/'gallery.json').read_text())}
    region=box(80,80,880,880)
    a,b=[layers(gallery[i],region) for i in [17,117]]
    result={}
    for k in a:
        def fraction(p,q):
            return round(p.intersection(q.buffer(6)).area/p.area,3) if p.area else None
        result[k]=dict(single_m2=round(a[k].area/400,2),mosaic_m2=round(b[k].area/400,2),single_near_mosaic=fraction(a[k],b[k]),mosaic_near_single=fraction(b[k],a[k]))
    print(result)
    (ROOT/'stability.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__':compare()
