"""Lesser Town gates: a Romanesque/Renaissance tower, a Gothic tower, and two open arches."""

import math

import numpy as np
from shapely import union_all
from shapely.geometry import Polygon, box

import gate
from common import WEST_STONE, RUST, arch_into, arch_profile, circle, parapet, pinnacle, shield, window
from craft import rod
from masonry import Plane, plane_at

RADIUS=2.98
SPRING=2.94
CROWN=6.85
MOUTHS=(-4.91,4.59)
DEPTH=0.93


def floor(mask,masses):
    parts=[masses[78361],masses[78667]]
    # Ground collision follows both real portals. The middle is a street open
    # to the sky; the passage does not run through either of the two towers.
    for sign,x in zip((-1,1),MOUTHS):
        lo,hi=sorted((x,x-sign*DEPTH))
        for a,b in ((-4.60,-RADIUS),(RADIUS,4.15)):
            parts.append(box(lo,a,hi,b))
    walls=union_all(parts)
    return mask.intersection(box(-5.65,-4.55,5.55,4.14)).difference(walls),walls


def _portal(mesh,side,x):
    end=x-side*DEPTH
    limits=(-4.62,4.19)
    for sign,xx in ((side,x),(-side,end)):
        f=plane_at(mesh,(xx,sum(limits)/2),(0,sign),limits[1]-limits[0],-1.10,8.52)
        mid=f.flat([[xx,0.0,0]])[0,0]
        arch_into(f,mid,RADIUS,SPRING,CROWN,depth=0.28 if xx==x else 0.13)
        a,_,b,d=f.shape.bounds
        f.ledge((a+b)/2,7.77,b-a,0.22,0.22,"gate-weathered")
        f.ledge((a+b)/2,8.39,b-a+0.07,0.13,0.14,"gate-carving")
        if xx==x:
            shield(f,mid-0.60,7.37,0.78,"bt-pale",side+2)
            shield(f,mid+0.60,7.37,0.78,"bt-pale",side+1)
            pinnacle(f,mid,6.99,0.78)
        f.finish(WEST_STONE)
    arch=arch_profile(RADIUS,SPRING,CROWN)
    for (y,z),(yy,h) in zip(arch,arch[1:]):
        p=[(x,y,z),(end,y,z),(end,yy,h),(x,yy,h)]
        mesh.face(p if side<0 else p[::-1],"gate-weathered")
    mesh.face([(min(end,x),limits[0],8.52),(max(end,x),limits[0],8.52),
               (max(end,x),limits[1],8.52),(min(end,x),limits[1],8.52)],"gate-lead")
    for j,y in enumerate((-2.94,0.0,2.94)):
        mesh.box(min(end,x)-0.02,y-0.55,max(end,x)+0.02,y+0.55,8.50,9.24,"gate-weathered")
        f=plane_at(mesh,(x+side*0.025,y),(0,side),1.08,8.51,9.24)
        shield(f,0.54,8.88,0.67,"bt-pale",j+side)
        mesh.box(min(end,x)-0.08,y-0.60,max(end,x)+0.08,y+0.60,9.19,9.31,"gate-carving")


def _tall_face(f,i):
    a,_,b,d=f.shape.bounds
    mid=(a+b)/2
    if i in (18,28):
        window(f,mid+0.91,6.86,1.38,2.03)
        if i==28:
            # Empty niches, surviving brackets and crockets distinguish the
            # unfinished iconographic programme from the Old Town façade.
            for j,dx in enumerate((-2.65,-1.30,0,1.30,2.65)):
                x=mid+dx
                base=13.0+(0.72 if j%2==0 else 0.0)+(1.12 if j==2 else 0)
                f.ledge(x,base-0.34,0.78,0.25,0.43,"gate-weathered")
                gate.ogee(f,x,base+1.86,1.25,1.92)
                for side in (-1,1):
                    f.ledge(x+side*0.54,base,0.15,2.94,0.16,"gate-carving")
                pinnacle(f,x,base+3.00,2.03)
        else:
            window(f,mid,15.10,1.78,3.54,True)
    elif i==23:
        f.opening(mid-0.28,-0.36,1.34,2.56,style="pointed",trim="gate-weathered",
                  infill="bt-door",frame=0.16,depth=0.29)
        window(f,mid+1.0,15.35,1.10,2.27)
    elif i==33:
        window(f,mid-1.16,12.42,1.16,2.58)
    for z in (5.82,11.58,24.34):
        f.ledge(mid,z,b-a,0.17,0.16,"gate-weathered")
    parapet(f)
    f.finish(WEST_STONE)


def _judith_gable(mesh, f, height):
    a,_,b,_=f.shape.bounds
    cx=(a+b)/2
    # The stepped dormer sits on the eaves; the tall green chisel roof rises
    # behind it. Sills, corner volutes and paired small attic lights cast shadow.
    path=[(-2.87,0),(-2.87,0.40),(-1.99,0.51),(-1.68,0.84),(-1.68,1.48),
          (-1.22,1.48),(-1.03,1.77),(-1.03,2.33),(-0.49,2.40),(0,2.82),
          (0.49,2.40),(1.03,2.33),(1.03,1.77),(1.22,1.48),(1.68,1.48),
          (1.68,0.84),(1.99,0.51),(2.87,0.40),(2.87,0)]
    coords=np.array([(cx+x,height+z) for x,z in path[::-1]])
    world=f.lift(coords,0.12)
    ff=Plane(mesh,world)
    center=ff.flat(f.lift([(cx,height)],0.12))[0,0]
    for dx in (-0.60,0.60):
        ff.opening(center+dx,height+0.58,0.64,0.90,trim="gate-weathered",
                   infill=gate.GLASS,frame=0.11,depth=0.14)
    ff.strip(coords0:=ff.flat(world),coords0,0,-0.46,"gate-weathered")
    ff.finish(RUST)
    for j in (0.40,1.48):
        span=5.8 if j<1 else 3.52
        ff.ledge(center,height+j,span,0.11,0.20,"gate-weathered")


def build(mesh, records):
    for ident,faces in records.items():
        for i,(k,r,holes) in enumerate(faces):
            if k==2 or np.linalg.norm(np.cross(r-r[0],np.roll(r-r[0],-1,axis=0)).sum(0))<0.0001:
                continue
            if k==1 and r[:,2].max()<14:
                continue
            f=Plane(mesh,r,holes)
            if f.shape.is_empty: continue
            if k==1:
                f.textured(f.shape,("judith-roof" if ident==78667 else gate.ROOF)
                           if abs(f.normal[2])<0.94 else "gate-lead")
            elif ident==78361 and i in (18,23,28,33):
                _tall_face(f,i)
            elif ident==78667:
                a,_,b,d=f.shape.bounds
                mid=(a+b)/2
                if b-a>4:
                    for z in (5.13,9.22,12.81):
                        for dx in ((-1.69,1.69) if b-a>6 else (0,)):
                            window(f,mid+dx,z,1.10,1.74)
                    f.ledge(mid,d-0.38,b-a+0.07,0.24,0.35,"gate-weathered")
                    if i in (22,24):
                        _judith_gable(mesh,f,d)
                f.finish(RUST)
            else:
                f.finish(WEST_STONE)
    for ident,fs in records.items():
        top=max(r[:,2].max() for k,r,h in fs)
        peaks={tuple(np.round(p,2)) for k,r,_ in fs if k==1 for p in r
               if abs(p[2]-top)<0.02 or (ident==78361 and 35.4<p[2]<35.9)}
        for x,y,z in peaks:
            rod(mesh,(x,y,z-0.10),(x,y,z+(1.44 if ident==78361 else 1.65)),0.057,"gate-lead",7)
            if ident==78361:
                circle(mesh,(x,y),z+1.05,0.17,0.42)
    for side,x in zip((-1,1),MOUTHS):
        _portal(mesh,side,x)
