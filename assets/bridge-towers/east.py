"""Old Town Bridge Tower: an eight-metre arched passage under Parléř's carved east front."""

import math

import numpy as np
from shapely.geometry import Polygon, box

import gate
from common import STONE, VAULT, arch_into, arch_profile, circle, parapet, pinnacle, shield, window
from craft import lathe, rod
from masonry import Plane, plane_at
from statuary import sweep

CENTRE = -0.48
RADIUS = 4.0
SPRING = 2.67
CROWN = 8.00
APPROACH_WALL = [(7.809,4.966),(11.664,5.020),(15.392,5.085)]


def mouth(sign,y):
    # IPR's outer wall planes are skew to the mapped pedestrian centre line.
    return (-5.977 if sign < 0 else 5.723) + 0.03182*y


def floor(mask,masses):
    pavement=Polygon([(mouth(-1,y)-0.25,y) for y in (CENTRE-RADIUS,CENTRE+RADIUS)] +
                     [(mouth(1,y)+0.25,y) for y in (CENTRE+RADIUS,CENTRE-RADIUS)])
    walls=masses[81184].difference(pavement)
    return pavement,walls


def royal(face,x,z,side):
    # Draped seated kings flank the central standing St Vitus. The legs, lap,
    # crown and sceptre project from each niche independently.
    base=face.lift([(x,z)],0.39)[0]
    frame=gate.Oriented(face.mesh,np.stack((-face.right,face.normal,face.up)),base)
    stone="gate-figure"
    face.ledge(x,z-0.18,1.10,0.22,0.85,"gate-weathered")
    face.ledge(x,z+0.12,0.84,0.95,0.58,"gate-carving")
    sweep(frame,[(0,0.25,0.08),(0,0.28,0.28),(0,0.22,0.84),(0,0.08,1.05),(0,0.05,1.23),
                 (0,0.02,1.80),(0,0.02,1.91)],[0.52,0.52,0.43,0.42,0.40,0.34,0.17],
          [0.27,0.24,0.30,0.35,0.21,0.20,0.14],stone,10,0.13)
    sweep(frame,[(0,0.03,1.81),(0,0.12,1.99),(0,0.11,2.14),(0,0.05,2.28)],
          [0.13,0.18,0.20,0.145],[0.12,0.16,0.16,0.13],stone,9)
    lathe(frame,0,0.07,[(2.20,0.20),(2.28,0.22),(2.38,0.20)],"bt-gold",9)
    for t in np.arange(6)*math.pi/3:
        lathe(frame,0.17*math.cos(t),0.07+0.17*math.sin(t),[(2.34,0.045),(2.45,0)],"bt-gold",5)
    for s in (-1,1):
        wrist=(s*0.36,0.46,1.16 if s!=side else 1.65)
        sweep(frame,[(s*0.30,0.05,1.78),(s*0.45,0.15,1.36),wrist],
              [0.15,0.12,0.089],[0.15,0.12,0.08],stone,7)
    rod(frame,(side*0.39,0.48,1.10),(side*0.34,0.45,2.34),0.048,"bt-gold",7)


def parapet_on_square(mesh):
    """The short, stepped north wall beyond the tower, towards Křižovnické náměstí.

    The unobstructed view from under the portal is documented in “Prague CZ
    Old Town Knights of the Cross Square at dawn 065.jpg” (Wikimedia Commons).
    Its dark coping is built in individual stones over two courses of blocks.
    """
    rng=np.random.default_rng(35)
    for (a,b),top in zip(zip(APPROACH_WALL,APPROACH_WALL[1:]),(0.98,0.76)):
        a,b=np.array(a),np.array(b)
        length=np.linalg.norm(b-a)
        along=(b-a)/length
        across=np.array([-along[1],along[0]])
        def block(start,end,half,z0,z1,material):
            base=[a+along*u+across*v for u,v in
                  ((start,-half),(end,-half),(end,half),(start,half))]
            for p,q in zip(base,np.roll(base,-1,axis=0)):
                mesh.face([(*p,z0),(*q,z0),(*q,z1),(*p,z1)],material)
            mesh.face([(*p,z1) for p in base],material)
        # A continuous core closes the narrow joints; it reaches below both
        # the level walking deck and the sloping terrain on its square side.
        block(0,length,0.318,-0.98,top-0.16,"bt-recess")
        for z,h in ((-0.95,top-0.54),(top-0.54,top-0.18)):
            u=0.0
            while u<length-0.01:
                v=min(length,u+float(rng.uniform(0.63,1.13)))
                block(u+0.006,v-0.006,0.34,z+0.009,h-0.008,
                      "bt-quay-light" if rng.random()<0.30 else "bt-quay")
                u=v
        for i in range(4):
            block(i*length/4+0.006,(i+1)*length/4-0.006,0.37,top-0.18,top,"bt-coping")


def vault(mesh):
    path=arch_profile(RADIUS,SPRING,CROWN)
    curved=path[1:-1]
    def pt(t,y,z,offset=0):
        north=CENTRE+y
        west,east=mouth(-1,north),mouth(1,north)
        # Webs rise slightly away from the heavy portal archivolts.
        return np.array([west+(east-west)*t,north,
                         z+max(0,z-SPRING)/(CROWN-SPRING)*0.27*math.sin(t*math.pi)+offset])
    for side in (-1,1):
        north=CENTRE+side*RADIUS
        lo,hi=mouth(-1,north),mouth(1,north)
        f=plane_at(mesh,((lo+hi)/2,north),(side,0),hi-lo,-1.1,SPRING+0.02)
        x=(f.shape.bounds[0]+f.shape.bounds[2])/2
        if side<0:
            f.opening(x-2.0,-0.05,1.20,2.27,style="pointed",trim="gate-weathered",
                      infill="bt-door",frame=0.16,depth=0.30)
        f.finish(STONE)
    # The vault is ribbed across the passage in a net of eight pointed cells.
    nx=16
    for j in range(nx):
        t,u=j/nx,(j+1)/nx
        for k,((y,z),(yy,zz)) in enumerate(zip(curved,curved[1:])):
            s0=k/(len(curved)-1)*2
            s1=(k+1)/(len(curved)-1)*2
            side=int((s0+s1)/2)
            band=j//4
            points=[pt(t,y,z),pt(u,y,z),pt(u,yy,zz),pt(t,yy,zz)]
            mesh.face(points,VAULT,[(t*4-band,s0-side),(u*4-band,s0-side),
                                   (u*4-band,s1-side),(t*4-band,s1-side)])
    def soffit(t, y):
        # The right and left half-arcs have their centre at opposite imposts.
        rise=CROWN-SPRING
        offset=(rise*rise-RADIUS*RADIUS)/(2*RADIUS)
        z=SPRING+math.sqrt(max(0,(RADIUS+offset)**2-(abs(y)+offset)**2))
        return pt(t,y,z,-0.10)
    for j in range(4):
        for side in (-1,1):
            # Two longitudinally offset ribs spring from each wall and meet on
            # the ridge; each crossing is cut by the next pair of diagonal ribs.
            for near,far in ((j/4,(j+0.78)/4),((j+1)/4,(j+0.22)/4)):
                line=[soffit(near+(far-near)*v,side*RADIUS*(1-v)) for v in np.linspace(0,1,16)]
                for a,b in zip(line,line[1:]):
                    rod(mesh,a,b,0.098,"gate-vault-rib",6)
    for t in (0.03,0.97):
        line=[pt(t,y,z,-0.08) for y,z in curved]
        for a,b in zip(line,line[1:]):
            rod(mesh,a,b,0.11,"gate-weathered",7)
    # The open royal crown forms the central boss.
    p=soffit(0.5,0)
    lathe(mesh,p[0],p[1],[(p[2]-0.34,0.25),(p[2]-0.26,0.37),(p[2]-0.17,0.33)],"bt-gold",10)
    for t in np.arange(8)*math.pi/4:
        xy=p[:2]+0.32*np.array([math.cos(t),math.sin(t)])
        lathe(mesh,*xy,[(p[2]-0.19,0.058),(p[2]-0.03,0.018)],"bt-gold",5)


def elevation(f,sign):
    x=f.flat([[mouth(sign,CENTRE),CENTRE,0]])[0,0]
    a,_,b,d=f.shape.bounds
    arch_into(f,x,RADIUS,SPRING,CROWN)
    for z in (9.52,17.72,25.32):
        f.ledge((a+b)/2,z,b-a+0.03,0.17,0.18,"gate-weathered")
    if sign>0:
        for i,k in enumerate(np.linspace(-4.65,4.65,10)):
            shield(f,x+k,9.12,0.86,("bt-ivory","bt-red","bt-gold","bt-blue")[i%4],i)
        for side in (-1,1):
            xx=x+side*2.50
            royal(f,xx,11.02,side)
            gate.ogee(f,xx,12.95,2.02,2.04)
            window(f,x+side*1.52,19.14,1.25,3.39)
            gate.saint(f,x+side*0.91,20.18,0.88,1+(side>0))
        gate.saint(f,x,11.7,1.41,1)
        gate.ogee(f,x,14.33,2.31,2.58)
        for xx in (x-4.34,x-1.23,x+1.23,x+4.34):
            pinnacle(f,xx,12.54,3.82)
        for xx in np.linspace(x-4.14,x+4.14,7):
            gate.ogee(f,xx,22.17,1.09,1.70)
    else:
        f.ledge(x,10.81,2.82,5.60,0.22,"gate-soot")
        f.ledge(x,11.19,2.13,3.37,0.26,"bt-pale")
        for j in range(12):
            f.ledge(x,11.50+j*0.19,1.62-(j%3)*0.12,0.032,0.275,"gate-weathered")
        for dx in (-2.62,-1.76,1.76,2.62):
            window(f,x+dx,18.86,0.79,2.82)
        for xx in np.linspace(x-4.15,x+4.15,9):
            gate.ogee(f,xx,21.64,0.96,2.25)
            pinnacle(f,xx+0.46,18.10,4.62)
    parapet(f)
    f.finish(STONE)


def build(mesh, records):
    for i,(k,r,holes) in enumerate(records[81184]):
        if k==2 or np.linalg.norm(np.cross(r-r[0],np.roll(r-r[0],-1,axis=0)).sum(0))<0.0001:
            continue
        low,high=r[:,2].min(),r[:,2].max()
        if k==1 and high<23:  # solid floor of the generic survey tower
            continue
        if k==0 and high<1 and np.abs(r[:,0]).max()<4.25 and np.abs(r[:,1]-CENTRE).max()<4.4:
            continue
        f=Plane(mesh,r,holes)
        if f.shape.is_empty: continue
        if k==1:
            f.textured(f.shape,gate.ROOF if abs(f.normal[2])<0.93 else "gate-lead")
        elif i in (12,24):
            elevation(f,1 if i==12 else -1)
        elif i in (18,1,11,40,41,42):
            a,_,b,d=f.shape.bounds
            if b-a>6:
                for j,z in enumerate((12.6,20.0)):
                    for dx in (-1.75,1.75):
                        window(f,(a+b)/2+dx,z,1.28,2.8)
                for z in (9.52,17.72,25.32):
                    f.ledge((a+b)/2,z,b-a,0.18,0.20,"gate-weathered")
                parapet(f)
            elif i==41:
                for j,z in enumerate((4.1,8.2,12.7,17.1,21.6,25.6)):
                    window(f,(a+b)/2+(-1)**j*0.55,z,0.53,1.09)
            f.finish(STONE)
        else:
            f.finish(STONE)
    vault(mesh)
    parapet_on_square(mesh)
    # Ridge finials and four pinnacles above the original surveyed slate roofs.
    tips={tuple(np.round(row,2)) for kind,r,_ in records[81184] if kind==1
          for row in r if row[2]>40 or 33.25<row[2]<33.45}
    for x,y,z in tips:
        rod(mesh,(x,y,z-0.05),(x,y,z+1.64),0.058,"gate-lead",7)
        circle(mesh,(x,y),z+1.38,0.17,0.34)
