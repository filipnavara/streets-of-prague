"""Stone openings, heraldry and architectural details used at the two bridge gates."""

import math

import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Point, Polygon

import gate  # Prašná brána's sculpted figures, mouldings, quarried glass and roof slate
from craft import lathe, rod
from masonry import Plane
from materials import SCALE

STONE, WEST_STONE, RUST, VAULT = "bridge-ashlar", "lesser-ashlar", "judith-rustication", "painted-vault"
COLORS = {**gate.COLORS, "bt-pale": (176,157,126), "bt-recess": (86,80,74),
          "bt-metal": (115,118,110), "bt-gold": (204,165,83), "bt-red": (157,80,61),
          "bt-blue": (76,103,114), "bt-ivory": (192,182,154), "bt-green": (117,131,117),
          "sandstone": (131,118,99), "bt-quay": (108,104,96),
          "bt-quay-light": (121,117,107), "bt-coping": (97,96,88)}


def images():
    tex = gate.images()
    rng = np.random.default_rng(1402)
    for name, colour in ((STONE,(132,125,114)), (WEST_STONE,(167,151,126)), (RUST,(164,157,138))):
        dims = 384
        base = np.zeros((dims,dims,3), dtype=np.float64)
        for j in range(12):
            x0 = -int(rng.integers(30,70))
            while x0<dims:
                width = int(rng.integers(43,85))
                tint = rng.normal(0,12 if name!=RUST else 9)
                rgb = np.array(colour)+tint+rng.normal(0,1.3,3)
                y = j*32
                l,r = max(0,x0),min(dims,x0+width)
                if r>l:
                    base[y:y+32,l:r] = rgb
                    base[y+30:y+32,l:r] -= 14 if name!=RUST else 25
                    if x0>=0: base[y:y+32,x0:x0+2] -= 14 if name!=RUST else 25
                    base[y+1:y+2,l:r] += 11
                    if name==RUST:
                        base[y+5:y+6,l:r] -= 10
                        base[y+26:y+27,l:r] -= 10
                x0+=width
        noise = rng.normal(0,3.4,(dims,dims))
        from scipy.ndimage import gaussian_filter
        noise += gaussian_filter(noise,4.0,mode="wrap")*8
        speck = rng.random((dims,dims)) < 0.025
        base += (noise-speck*9)[:,:,None]
        tex[name] = Image.fromarray(np.uint8(np.clip(base,0,255)))
    # Painted kingfisher in a knotted wreath, the emblem on the eight cells of
    # the medieval net vault. Repeated panels are set between actual stone ribs.
    im = Image.new("RGB",(156,164),(167,151,126))
    d=ImageDraw.Draw(im)
    d.ellipse((35,35,121,119),outline=(125,98,68),width=4)
    d.arc((39,39,117,115),18,335,fill=(201,179,128),width=4)
    d.polygon([(43,115),(65,102),(58,135)],fill=(110,113,99))
    d.polygon([(70,108),(87,109),(89,132)],fill=(136,116,91))
    d.polygon([(52,94),(76,73),(84,55),(93,49),(103,53),(100,63),(91,65),(85,87),(71,102)],
              fill=(68,102,108))
    d.polygon([(74,84),(82,64),(87,73),(83,91),(63,100)],fill=(155,110,66))
    d.polygon([(97,56),(118,54),(99,59)],fill=(75,72,61))
    d.ellipse((94,53,97,56),fill=(43,42,38))
    tex[VAULT]=im
    slate=np.asarray(tex[gate.ROOF]).astype(float)*0.84+np.array((27,41,26))
    tex["judith-roof"]=Image.fromarray(np.uint8(np.clip(slate,0,255)))
    SCALE["judith-roof"]=(2.0,2.4)
    door=Image.new("RGB",(80,144),(86,67,52))
    drawer=ImageDraw.Draw(door)
    for x in range(0,81,10):
        drawer.line((x,0,x,144),fill=(59,49,39),width=2)
    for z in (29,85,118):
        drawer.rectangle((0,z,79,z+4),fill=(77,77,66))
        for x in (6,34,72):
            drawer.ellipse((x-1,z+1,x+1,z+3),fill=(141,136,109))
    tex["bt-door"]=door
    SCALE.update({STONE:(6.3,4.7),WEST_STONE:(6.3,4.7),RUST:(6.6,4.8)})
    return tex


def circle(mesh, xy, z, radius, height, mat="bt-gold"):
    lathe(mesh,*xy,[(z,radius*0.44),(z+height*0.22,radius),(z+height*0.56,radius*1.04),
                    (z+height*0.83,radius*0.65),(z+height,radius*0.16)],mat,10)


def shield(face,x,z,scale,colour,mark=0):
    outline=np.array([(-0.49,0.42),(0.49,0.42),(0.46,-0.01),(0.31,-0.32),(0,-0.55),(-0.31,-0.32),(-0.46,-0.01)])
    face.relief(outline*scale+[x,z],0.17,"gate-carving")
    face.relief(outline*scale*0.81+[x,z],0.195,colour,0.17)
    if mark%3==0:  # wings, head and claws of a heraldic eagle
        motif=[(-0.28,0.20),(-0.12,0.11),(0.00,0.15),(-0.05,0.27),(0.12,0.24),(0.07,0.10),
               (0.27,0.21),(0.20,-0.03),(0.08,-0.04),(0.16,-0.20),(0,-0.13),(-0.16,-0.21),
               (-0.08,-0.04),(-0.21,-0.02)]
    elif mark%3==1:  # rampant lion in silhouette
        motif=[(-0.27,-0.22),(-0.11,-0.12),(-0.05,-0.03),(-0.18,0.03),(-0.11,0.17),(-0.21,0.25),
               (-0.06,0.21),(0.01,0.11),(0.10,0.20),(0.24,0.12),(0.16,0.05),(0.24,-0.03),
               (0.06,0.00),(0.01,-0.12),(0.12,-0.23),(-0.02,-0.22),(-0.11,-0.16)]
    else:
        motif=[(-0.26,-0.19),(0.27,0.12),(0.27,0.25),(-0.26,-0.06)]
    face.relief(np.array(motif)*scale+[x,z],0.207,"bt-ivory" if colour=="bt-red" else "gate-soot",0.195)


def arch_profile(radius,spring,crown,base=-1.05):
    # Two circular arcs meet at the apex. The arc starts vertical at the spring.
    rise=crown-spring
    offset=(rise*rise-radius*radius)/(2*radius)
    rr=radius+offset
    ts=np.linspace(0,math.acos(offset/rr),20)
    flank=np.column_stack((-offset+rr*np.cos(ts),spring+rr*np.sin(ts)))
    return np.vstack(([radius,base],flank,flank[-2::-1]*[-1,1],[-radius,base]))


def arch_into(face, x, r, spring, crown, depth=0.37, layers=True):
    inner=arch_profile(r,spring,crown)
    face.cuts.append(Polygon(inner+[x,0]))
    if not layers:
        return
    profiles=[(r+0.38,0),(r+0.32,depth*0.6),(r+0.22,depth),(r+0.125,depth*0.45),(r+0.060,depth*0.54),(r,0)]
    for j,((radius,off),(radius2,off2)) in enumerate(zip(profiles,profiles[1:])):
        p=arch_profile(radius,spring,crown+radius-r)+[x,0]
        q=arch_profile(radius2,spring,crown+radius2-r)+[x,0]
        for k in range(len(p)-1):
            face.mesh.face([*face.lift(p[k:k+2],off),*face.lift(q[k:k+2][::-1],off2)],
                           "gate-carving" if (k//2+j)%3 else "gate-weathered")
        if j in (1,3):
            gate.mould(face,p,0.060,off+0.004,"gate-weathered")


def pinnacle(face,x,z,height):
    xy=face.lift([(x,z)],0.22)[0][:2]
    lathe(face.mesh,*xy,[(z,0.19),(z+height*0.54,0.14),(z+height*0.65,0.21),
                          (z+height*0.94,0.075),(z+height,0)],"gate-carving",6)
    for i in range(3):
        q = float(z + height*(0.62+i*0.105))
        lathe(face.mesh,*xy,[(q,0.11),(q+0.12,0.21-i*0.03),(q+0.22,0.07)],"gate-weathered",5)


def window(face,x,z,w,h,pointed=False):
    if face.opening(x,z,w,h,style="pointed" if pointed else "square",
                    infill=gate.GLASS,trim="gate-weathered",frame=0.17,depth=0.38):
        face.ledge(x,z-0.16,w+0.33,0.16,0.24,"gate-carving")
        if w>1.3:
            face.ledge(x,z+0.18,0.095,h*0.70,0.008,"gate-carving")


def parapet(face):
    a,b,c,d=face.shape.bounds
    wt=c-a
    n=max(1,round(wt/1.53))
    for j in range(n):
        xx=a+(j+0.5)*wt/n
        face.opening(xx,d-1.10,wt/n*0.63,0.65,style="round",infill="bt-recess",
                     trim="gate-carving",frame=0.105,depth=0.36)
    face.ledge((a+c)/2,d-1.48,wt,0.22,0.22,"gate-weathered")
    face.ledge((a+c)/2,d-0.13,wt,0.14,0.23,"gate-carving")
