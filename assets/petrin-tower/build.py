"""Rebuild Petřínská rozhledna from its surveyed seat and measured elevations.

The model is in metres east/north/up. IPR's 82876 octagon sets the centre and
orientation. The operator's 21.65 m anchor diagonal sets the steel feet; OSM
way 7645353 follows the wider perimeter of the paved visitor terrace.

Architectural dimensions: Prague City Tourism, Petřín Tower
(https://praguecitytourism.com/care-for-cultural-heritage-and-operation-of-important-monuments/petrin-tower/).
Steel and pavilion details: EXCON's reconstruction record (https://www.excon.cz/file_download/139)
and the Wikimedia Commons photographs “Petřín Lookout Tower from base” and “Petřín 2”.
All materials are procedural.
"""

import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from pyproj import Transformer
from shapely import union_all
from shapely.geometry import Point, Polygon

ROOT = Path(__file__).resolve().parents[2]
for folder in ("pipeline", "assets/old-town-square", "assets/prague-castle"):
    sys.path.insert(0, str(ROOT / folder))

from craft import Atlas, Building, lathe
from ipr_buildings import CACHE, buildings, krovak_to_local
from landmark_colours import pack_glb, parse_glb
from masonry import plane_at
from osm_area import AREAS

COLORS = {
    "steel": (149, 154, 153), "steel-light": (178, 181, 176), "steel-edge": (116, 124, 126),
    "shadow": (87, 94, 94), "roof": (129, 137, 137), "copper": (148, 127, 105),
    "pavilion": (224, 219, 194), "moulding": (235, 230, 209), "stone": (174, 169, 153),
    "sandstone": (153, 153, 137), "lift": (155, 159, 152), "tread": (132, 112, 90),
}
GALLERY = 20.25
TOP_GALLERY = 51.00


def atlas():
    images = {}
    y, x = np.mgrid[:120, :96]
    for key, base, cols, rows in [
        ("window", (91, 109, 112), 2, 4), ("cabin", (101, 125, 137), 4, 2),
        ("door", (101, 117, 113), 2, 5),
    ]:
        shade = 9 * np.sin(x / 23 + y / 48) + np.where(y < 37 + 5 * np.cos(x / 12), 10, -8)
        im = Image.fromarray(np.uint8(np.clip(base + shade[:, :, None], 0, 255)))
        d = ImageDraw.Draw(im)
        for i in range(cols + 1):
            u = min(94, i * 95 / cols)
            d.line((u, 0, u, 119), fill=(179, 183, 174), width=2)
        for j in range(rows + 1):
            v = min(118, j * 119 / rows)
            d.line((0, v, 95, v), fill=(179, 183, 174), width=2)
        if key == "door":
            d.rectangle((0, 87, 95, 119), fill=(132, 141, 135))
            for u in (4, 50):
                d.rectangle((u, 90, u + 40, 113), outline=(104, 115, 109), width=2)
            d.line((47, 1, 47, 118), fill=(78, 88, 85), width=2)
        images[key] = im
    # Inscriptions from the two plaques flanking the main door; lettering and
    # frame are newly drawn. No photographs are embedded in the model.
    for key, title, lines in [
        ("data-plaque", "ZÁKLADNÍ ÚDAJE", ["O ROZHLEDNĚ", "", "VÝŠKA I. PATRA", "20 m",
                                          "POČET SCHODŮ", "299", "", "ROZHLEDNA", "NA PETŘÍNĚ"]),
        ("year-plaque", "ROKU 1891", ["PŘI POŘÁDÁNÍ", "ZEMSKÉ JUBILEJNÍ", "VÝSTAVY V PRAZE",
                                       "", "BYLA POSTAVENA", "TATO ROZHLEDNA", "", "1891"]),
    ]:
        im = Image.new("RGB", (108, 158), (104, 59, 52))
        d = ImageDraw.Draw(im)
        d.rectangle((3, 3, 104, 154), outline=(169, 132, 105), width=2)
        d.text((54, 18), title, font=ImageFont.load_default(size=9), anchor="mm", fill=(218, 191, 157))
        for j, text in enumerate(lines):
            d.text((54, 37 + 12 * j), text, font=ImageFont.load_default(size=7), anchor="mm",
                   fill=(204, 174, 144))
        images[key] = im
    return Atlas(512, images, COLORS)


def ring(radius, phase):
    angles = phase + np.arange(8) * math.tau / 8
    return radius * np.column_stack((np.cos(angles), np.sin(angles)))


def xyz(xy, z):
    return np.array([xy[0], xy[1], z])


def beam(mesh, a, b, width, material="steel", depth=None):
    """Four sides of a rolled member; the ends meet another member, gusset or slab."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    axis = b - a
    axis /= np.linalg.norm(axis)
    lateral = np.cross((0, 0, 1), axis)
    if np.linalg.norm(lateral) < 0.01:
        lateral = np.array([1.0, 0.0, 0.0])
    else:
        lateral /= np.linalg.norm(lateral)
    normal = np.cross(axis, lateral)
    u, v = lateral * (width / 2), normal * ((depth or width) / 2)
    offsets = (u + v, -u + v, -u - v, u - v)
    for i, p in enumerate(offsets):
        q = offsets[(i + 1) % 4]
        mesh.face([a + p, a + q, b + q, b + p], material)


def band(mesh, radius0, radius1, z0, z1, material, phase):
    low, high = ring(radius0, phase), ring(radius1, phase)
    for i in range(8):
        j = (i + 1) % 8
        mesh.face([xyz(low[i], z0), xyz(low[j], z0), xyz(high[j], z1), xyz(high[i], z1)], material)


def deck(mesh, inner, outer, z, phase, down=False):
    a, b = ring(inner, phase), ring(outer, phase)
    for i in range(8):
        j = (i + 1) % 8
        points = [xyz(a[i], z), xyz(b[i], z), xyz(b[j], z), xyz(a[j], z)]
        mesh.face(points[::-1] if down else points, "roof")


def top_rail(mesh, points, z, width, material="steel-light"):
    for a, b in zip(points, np.roll(points, -1, axis=0)):
        beam(mesh, xyz(a, z), xyz(b, z), width, material)


def pavilion(mesh, phase):
    # The cream pavilion sits behind the iron arcade, leaving a covered walk.
    # The mapped approach meets the south facet of the octagon.
    walls = ring(8.81, phase)
    roof = ring(10.03, phase)
    feet = ring(10.825, phase)
    for i, (a, b) in enumerate(zip(walls, np.roll(walls, -1, axis=0))):
        right = b - a
        width = np.linalg.norm(right)
        right /= width
        centre = (a + b) / 2
        f = plane_at(mesh, centre, right, width, -0.75, 4.68)
        mid = width / 2
        front = centre[1] < -7.5
        if front:
            f.opening(mid, -0.05, 2.03, 3.28, trim="moulding", infill="door", frame=0.16, depth=0.32)
            f.ledge(mid, 3.16, 2.39, 0.18, 0.26, "moulding")
            for sign, plaque in ((-1, "data-plaque"), (1, "year-plaque")):
                x = mid + sign * 2.20
                f.opening(x, 1.10, 1.26, 1.90, trim="moulding", infill=plaque, frame=0.13, depth=0.07)
                roofline = [(x-0.69,3.02),(x-0.45,3.09),(x-0.25,3.26),(x,3.32),
                            (x+0.25,3.26),(x+0.45,3.09),(x+0.69,3.02)]
                f.relief(roofline + [(u, v+0.10) for u, v in roofline[::-1]], 0.13, "moulding")
        else:
            for j, x in enumerate(np.linspace(mid - 1.77, mid + 1.77, 3)):
                door = i in (0, 2) and j == 1
                f.opening(x, 0.04 if door else 0.89, 1.43, 3.12 if door else 2.40,
                          trim="moulding", infill="door" if door else "window", frame=0.12, depth=0.22)
                if not door:
                    f.ledge(x, 0.79, 1.65, 0.12, 0.20, "moulding")
        for z in np.arange(0.39, 4.41, 0.53):
            f.bands.append((z, z+0.035, "stone"))
        f.bands.append((-0.75, 0.21, "stone"))
        f.finish("pavilion")

        # Spandrels between the legs: broad open entrance arch surmounted by
        # graduated circular holes punched all the way through the rolled plate.
        mid_side = (roof[i] + roof[(i+1) % 8]) / 2
        span = np.linalg.norm(roof[(i+1) % 8] - roof[i])
        plate = plane_at(mesh, mid_side, right, span, 2.63, 4.71)
        r = span / 2
        ts = np.linspace(0, math.pi, 33)
        arch = Polygon([(0.11, 2.55), (span-0.11, 2.55)] +
                       [(r+(r-0.11)*math.cos(t), 2.62+1.76*math.sin(t)) for t in ts])
        plate.cuts.append(arch)
        for left in (True, False):
            for x, z, rad in [(0.64,4.14,0.43),(1.38,4.44,0.19),(0.37,3.43,0.17)]:
                x = x if left else span-x
                hole = Point(x, z).buffer(rad, quad_segs=7)
                plate.cuts.append(hole)
                outer = np.array(hole.exterior.coords[:-1])
                plate.strip(outer, outer, 0.0, -0.12, "steel-edge")
        arc_pts = [(r+(r-0.11)*math.cos(t), 2.62+1.76*math.sin(t)) for t in ts]
        for p,q in zip(arc_pts,arc_pts[1:]):
            beam(mesh, *plate.lift([p,q],0.035), 0.082, "steel-light")
        metal = plate.shape.difference(union_all(plate.cuts))
        plate.fill(metal, "steel")
        # Give the inner face of the roof arcade outward-facing normals too.
        inside = plane_at(mesh, mid_side - 0.12*plate.normal[:2], -right, span, 2.63, 4.71)
        inside.fill(metal, "steel-edge")

    for foot in feet:
        lathe(mesh, *foot, [(-0.88,0.61),(0.05,0.61),(0.25,0.53),(0.36,0.43)], "stone", 8)
    band(mesh, 10.02, 10.15, 4.64, 4.83, "steel-edge", phase)
    band(mesh, 10.15, 10.15, 4.83, 4.96, "steel-light", phase)
    band(mesh, 10.15, 1.85, 4.96, 7.47, "roof", phase)
    deck(mesh, 8.68, 10.03, 4.66, phase, down=True)
    for outer, inner in zip(roof, ring(1.85, phase)):
        beam(mesh, xyz(outer, 4.98), xyz(inner, 7.49), 0.065, "steel-edge")
    for foot, head in zip(feet, roof):
        beam(mesh, xyz(foot, 0.25), xyz(head, 4.87), 0.36, "steel", 0.42)


def skeleton(mesh, phase):
    # Radii fitted to IPR's 12.36, 20.25, 28.86 and 50.86 m sections.
    levels = [(4.84,9.98),(8.64,8.35),(12.36,6.85),(16.27,5.97),(20.25,5.55),
              (23.76,4.84),(26.42,4.26),(28.86,3.80),(31.67,3.43),(34.55,3.12),
              (37.50,2.88),(40.56,2.66),(43.73,2.48),(47.08,2.28),(50.86,2.10)]
    for (z, r), (h, s) in zip(levels, levels[1:]):
        low, high = ring(r, phase), ring(s, phase)
        scale = np.interp(z, (5,20,51), (1.0,0.82,0.64))
        top_rail(mesh, low, z, 0.125*scale)
        for i in range(8):
            j = (i+1) % 8
            a, b = xyz(low[i], z), xyz(high[i], h)
            c, d = xyz(low[j], z), xyz(high[j], h)
            beam(mesh, a, b, 0.245*scale, "steel-light", 0.28*scale)
            # Doubled rolled angle at each main leg; projecting gusset plates
            # tie the X diagonals to these chords at every horizontal ring.
            radial = low[i]/np.linalg.norm(low[i])
            off = np.array([*radial,0]) * (0.13*scale)
            beam(mesh, a+off, b+off, 0.20*scale, "steel", 0.048*scale)
            beam(mesh, a, d, 0.155*scale, "steel", 0.071*scale)
            beam(mesh, c, b, 0.155*scale, "steel-light", 0.071*scale)
            panel_normal = (radial + low[j]/r)
            panel_normal /= np.linalg.norm(panel_normal)
            tangent = np.array([-panel_normal[1],panel_normal[0],0])
            outward = np.array([*panel_normal,0])*0.07*scale
            for origin in (a, c):
                mid = origin+outward
                dxy = 0.19*scale*tangent
                dz = np.array([0,0,0.26*scale])
                mesh.face([mid-dxy, mid+dxy, mid+dxy*0.56+dz, mid-dxy*0.56+dz], "steel-edge")
    top_rail(mesh, ring(levels[-1][1], phase), levels[-1][0], 0.17)


def gallery(mesh, phase, z, outer, inner, height, upper=False):
    a, b = ring(outer, phase), ring(inner, phase)
    band(mesh, outer-0.27, outer-0.18, z-0.43, z-0.29, "steel-edge", phase)
    band(mesh, outer-0.18, outer, z-0.29, z-0.10, "steel", phase)
    band(mesh, outer, outer, z-0.10, z+0.03, "steel-light", phase)
    deck(mesh, 1.92, outer, z+0.03, phase)
    deck(mesh, 1.92, outer-0.16, z-0.25, phase, down=True)
    for i in range(8):
        j = (i+1) % 8
        side = a[j]-a[i]
        # Cantilever brackets land directly on the sloping tower chords.
        anchor_radius = 2.19 if upper else 5.79
        beam(mesh, xyz(b[i]*(anchor_radius/inner), z-2.27), xyz(a[i], z-0.13), 0.18, "steel")
        if not upper:
            # Fine diamond lattice on the open lower observation terrace.
            for t in (0.0, 0.5):
                mid = a[i]+t*side
                beam(mesh, xyz(mid, z), xyz(mid, z+1.24), 0.093)
            for cell in range(16):
                for sign in (-1, 1):
                    end = cell + sign*3
                    start_t, end_t = cell/16, end/16
                    end_at = np.clip(end_t, 0, 1)
                    if abs(end_at-start_t)<0.001:
                        continue
                    rise = (end_at-start_t)/(end_t-start_t)
                    beam(mesh, xyz(a[i]+start_t*side, z+0.14),
                         xyz(a[i]+end_at*side, z+0.14+0.90*rise), 0.046, "steel-light")
        p, q = b[i], b[j]
        width = np.linalg.norm(q-p)
        right = (q-p) / width
        front = plane_at(mesh, (p+q)/2, right, width, z+0.04, z+height)
        if upper:
            front.opening(width/2, z+0.82, width-0.18, height-1.05, trim="steel",
                          infill="cabin", frame=0.07, depth=0.12)
        else:
            front.opening(width/2, z+1.09, width-0.15, height-1.25, style="round",
                          trim="steel-light", infill="cabin", frame=0.075, depth=0.12)
        front.finish("steel")
    if not upper:
        for h in (0.11,1.12,1.23):
            top_rail(mesh, a, z+h, 0.082)
    cap_radius = inner*0.83 if upper else inner-0.42
    cap_height = height+(0.76 if upper else 0.40)
    band(mesh, inner, inner+0.12, z+height, z+height+0.12, "steel-edge", phase)
    band(mesh, inner+0.12, cap_radius, z+height+0.12, z+cap_height, "copper" if upper else "roof", phase)
    deck(mesh, 0.27 if upper else 1.92, cap_radius, z+cap_height, phase)


def stairs(mesh, phase):
    # Two independent helical flights climb around the original lift tube. At
    # their outer edge each tread is broad enough to read through the ironwork.
    lathe(mesh, 0, 0, [(0,0.82),(55.88,0.82)], "lift", 16)
    count = 299
    turns = 8.0
    dz = TOP_GALLERY/count
    da = math.tau*turns/count
    for start in (phase, phase+math.pi):
        def step(i, r, lift=0):
            theta = start+i*da
            return np.array([r*math.cos(theta),r*math.sin(theta),i*dz+lift])
        for i in range(count):
            if (i+1)*dz < 6.9:  # concealed within the roof of the public pavilion
                continue
            t = start+i*da
            u = t+da*0.985
            p, q = np.array([math.cos(t),math.sin(t)]), np.array([math.cos(u),math.sin(u)])
            h = i*dz
            inner, outer = 0.85, 1.77
            corners = [xyz(inner*p,h),xyz(outer*p,h),xyz(outer*q,h),xyz(inner*q,h)]
            mesh.face(corners, "tread")
            lower = [v-[0,0,0.075] for v in corners]
            mesh.face(lower[::-1], "tread")
            for j in (0,1):
                k = j+1
                mesh.face([lower[j],lower[k],corners[k],corners[j]],
                          "steel-edge" if j else "tread")
        for i in range(40,count,3):
            j = min(i+3,count)
            beam(mesh, step(i,1.78,-0.09),step(j,1.78,-0.09),0.10,"steel-edge",0.17)
            beam(mesh, step(i,1.78,1.03),step(j,1.78,1.03),0.072,"steel-light")
            beam(mesh, step(i,1.78,0.04),step(i,1.78,1.03),0.053,"steel")
            beam(mesh, step(i,1.78,0.09),step(j,1.78,0.98),0.035,"steel-light")
            beam(mesh, step(i,1.78,0.98),step(j,1.78,0.09),0.035,"steel-light")


def aerial(mesh, phase):
    # A preserved pyramid above the upper roof reaches 58.70 m. The later
    # slender antenna and the open frames of its equipment extend above it.
    base = ring(1.69, phase)
    apex = np.array([0.,0.,58.70])
    for xy in base:
        beam(mesh, xyz(xy,55.70), apex, 0.10, "steel-edge")
    lathe(mesh,0,0,[(55.7,0.31),(58.7,0.29),(64.9,0.14),(65.5,0.045)],"steel-edge",10)
    for z in (58.8,60.5,62.2,63.9):
        for t in (phase,phase+math.pi/2,phase+math.pi,phase+3*math.pi/2):
            out = np.array([math.cos(t),math.sin(t)])
            tangent = np.array([-out[1],out[0]])
            left, right = 0.72*out-0.35*tangent, 0.72*out+0.35*tangent
            loop = [xyz(left,z-0.47),xyz(right,z-0.47),xyz(right,z+0.63),xyz(left,z+0.63)]
            for a,b in zip(loop,np.roll(loop,-1,axis=0)):
                beam(mesh,a,b,0.046,"steel")
            beam(mesh, xyz(out*0.12,z), xyz(out*0.72,z), 0.076)


def surveyed_site():
    w, s, e, n = AREAS["praha"]
    crs = f"+proj=tmerc +lat_0={(s+n)/2} +lon_0={(w+e)/2} +ellps=WGS84 +units=m"
    tr = krovak_to_local(crs)
    rec = next(faces for bid, faces in buildings(CACHE/"BD3_Prah_7-1.gml") if bid == "_82876")
    base = next(pts for kind, pts, _ in rec if kind == 2)
    xy = np.column_stack(tr.transform(*base[:,:2].T))
    center = xy.mean(0)
    radial = xy[np.argmax(xy[:,0])]-center
    phase = math.atan2(radial[1],radial[0])
    data = ROOT / "public/data/praha_now"
    cfg = json.loads((data / "index.json").read_text())
    i,j = np.floor((center+cfg["origin"])/cfg["tile"]).astype(int)
    tile = json.loads((data/f"tiles/{i}_{j}.json").read_text())
    osm = next(b for b in tile["buildings"] if b["id"]=="way/7645353")
    rings = [np.asarray(r)-center for r in osm["rings"]]
    terrace = Polygon(rings[0],rings[1:])
    mask = terrace.union(Polygon(xy-center)).buffer(0.23,join_style="mitre")
    geo = Transformer.from_crs(crs,4326,always_xy=True)
    site = dict(name="petrin-tower", origin=geo.transform(*center), axis=geo.transform(*(center+[100,0])),
                elevation=round(float(base[:,2].min()),3), polygons=outline(mask))
    return phase, terrace, site


def outline(shape):
    pieces = shape.geoms if shape.geom_type=="MultiPolygon" else [shape]
    return [[np.round(r.coords[:-1],3).tolist() for r in (p.exterior,*p.interiors)] for p in pieces]


if __name__ == "__main__":
    phase, terrace, site = surveyed_site()
    mesh = Building(atlas())
    pavilion(mesh,phase)
    skeleton(mesh,phase)
    gallery(mesh,phase,GALLERY,6.89,5.57,3.02)
    gallery(mesh,phase,TOP_GALLERY,3.64,3.64,3.80,upper=True)
    stairs(mesh,phase)
    aerial(mesh,phase)
    path = ROOT / "public/petrin-tower.glb"
    mesh.save(path,"Petrin_lookout_tower","Survey © IPR Praha, CC BY 4.0; map © OpenStreetMap contributors. See assets/SOURCES.md.",extent=70)
    walls = union_all([Polygon(ring(8.81,phase))] +
                      [Point(p).buffer(0.61,quad_segs=8) for p in ring(10.825,phase)])
    doc, blob = parse_glb(path.read_bytes())
    doc["nodes"][0]["extras"] = {"walkingFloor": {"pavement": outline(terrace.difference(walls)), "walls": outline(walls)}}
    path.write_bytes(pack_glb(doc,blob))
    Path(__file__).with_name("placement.json").write_text(json.dumps(site,separators=(",",":"))+"\n")
