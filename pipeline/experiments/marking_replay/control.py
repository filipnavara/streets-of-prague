"""Hold model output constant in the centre and vary only the use of neighbouring crops."""
from stability import *
from export import rings
def replay(s):
    a=Scene(s).run()
    return dict(shapes=[dict(group=k['group'],polys=rings(shape,1)) for k,shape,_ in a.accepted])
s=json.loads((HERE/'manifest.json').read_text())[-1]
single=replay(dict(s,crops=[c for c in s['crops'] if c['dx']==c['dy']==0]))
mosaic=json.loads((ROOT/'gallery.json').read_text())[-1]
region=box(80,80,880,880)
a,b=layers(single,region),layers(mosaic,region)
back=layers(replay(dict(s,crops=s['crops'][::-1])),region)
result={}
for k in a:
    assert b[k].symmetric_difference(back[k]).area<.01
    def fraction(p,q):return round(p.intersection(q.buffer(6)).area/p.area,3) if p.area else None
    result[k]=dict(single_m2=round(a[k].area/400,2),mosaic_m2=round(b[k].area/400,2),single_near_mosaic=fraction(a[k],b[k]),mosaic_near_single=fraction(b[k],a[k]))
print(result)
(ROOT/'control.json').write_text(json.dumps(result,indent=2))
