"""pics.py: the walls of today, AF and walls.py side by side over shaded LiDAR. Witnesses: both tiles beside their shared edge, each half drawn from its own tile (blue and orange), and in the 6 m on each side of it both on top of each other."""
import pickle, sys, numpy as np, shapely
from PIL import Image, ImageDraw, ImageFont
import common as K
W = K.walls(); from terrain3.faces import outline
F = lambda s: ImageFont.truetype("C:/Windows/Fonts/arial.ttf", s)
def old(t):
    f = K.PROBE / "out/old" / f"{t}.pkl"; f = f if f.exists() else K.P / "out/old" / f"{t}.pkl"; return pickle.loads(f.read_bytes())
def panel(view, k, d, layers, title):
    x0, y0, x1, y1 = view; w, h = int((x1 - x0) * k), int((y1 - y0) * k); l = d["lidar"]; X, Y = np.meshgrid(x0 + (np.arange(w) + .5) / k, y1 - (np.arange(h) + .5) / k); z = l.at(np.c_[X.ravel(), Y.ravel()]).reshape(h, w)
    gy, gx = np.gradient(z, 1 / k); s = np.clip(205 + 55 * (gx - gy) / np.sqrt(1 + gx**2 + gy**2), 90, 255); im = Image.fromarray(np.repeat(s[..., None], 3, 2).astype(np.uint8)); dr = ImageDraw.Draw(im, "RGBA"); xy = lambda c: [((x - x0) * k, (y1 - y) * k) for x, y in c]
    v = shapely.box(*view)
    def poly(g, c):
        for q in shapely.get_parts(shapely.intersection(g, v)):
            if q.geom_type == "Polygon" and not q.is_empty: dr.polygon(xy(q.exterior.coords), fill=c)
    hs = shapely.union_all([outline(a) for a in d["data"]["areas"] if a["kind"] == "building"]); poly(d["over"], (120, 170, 120, 90)); poly(hs, (150, 130, 190, 110))
    for s in W.pieces(d["data"], view): dr.line(xy(s.reshape(2, 2)), fill=(90, 90, 90, 130), width=1)
    for g, c, wd in layers:
        for q in shapely.get_parts(shapely.intersection(g, v)):
            if q.geom_type == "LineString" and q.length: dr.line(xy(q.coords), fill=c, width=wd)
    dr.rectangle((0, 0, w, 30), fill=(255, 255, 255, 235)); dr.text((6, 5), title, fill=(0, 0, 0), font=F(18)); return im
def sheet(name, ims, note):
    w = sum(i.width for i in ims) + 10 * (len(ims) - 1); out = Image.new("RGB", (w, ims[0].height + 34), "white"); x = 0
    for i in ims: out.paste(i, (x, 0)); x += i.width + 10
    ImageDraw.Draw(out).text((6, ims[0].height + 7), note, fill=(0, 0, 0), font=F(17)); out.save(K.P / "pics" / f"{name}.png"); print(name, out.size)
BLUE, ORANGE, RED, GREEN = (0, 80, 230, 255), (240, 120, 0, 255), (215, 0, 40, 255), (0, 130, 60, 200)
def new(t, past=24.): d = K.load(t, 100); return d, W.Walls(d["data"], d["lidar"], d["box"], d["over"], past=past)
def pair(a, b):
    (da, wa), (db, wb) = new(a, 72.), new(b, 72.); A, B = da["box"], db["box"]; oa, ob = old(a), old(b); vert = A[1] == B[1]; e = B[0] if vert else B[1]
    view = [e - 50, A[1], e + 50, A[3]] if vert else [A[0], e - 50, A[2], e + 50]; k = 5 if vert else 3.2
    ha, hb = (shapely.box(-1e6, -1e6, e + 6, 1e6), shapely.box(e - 6, -1e6, 1e6, 1e6)) if vert else (shapely.box(-1e6, -1e6, 1e6, e + 6), shapely.box(-1e6, e - 6, 1e6, 1e6)); ed = shapely.LineString([(e, -1e6), (e, 1e6)] if vert else [(-1e6, e), (1e6, e)]); band = ed.buffer(5.5).intersection(shapely.box(*view)); ims = []
    for n, g, h in (("today", oa["today"], ob["today"]), ("AF", oa["af"], ob["af"]), ("walls.py", wa.geometry(), wb.geometry())):
        g0, h0 = g.intersection(band), h.intersection(band); df = g0.difference(h0.buffer(.06)).length + h0.difference(g0.buffer(.06)).length
        ims.append(panel(view, k, da if not vert else da, [(ed, (0, 0, 0, 160), 1), (g.intersection(ha), BLUE, 6), (h.intersection(hb), ORANGE, 3)], f"{n}: differs {df:.1f} m by the edge"))
    sheet(f"witness-{a}-{b}", ims, f"Blue: walls found from {a}. Orange: from {b}. Violet: survey buildings. Green: decks, roofs. Thin: surveyed lines. Black: the edge.")
def tile(t):
    d, w = new(t); o = old(t); v = d["box"]; B = shapely.box(*v); g = w.geometry(); ims = []
    for n, x, more in (("today", o["today"], []), ("AF", o["af"], []), ("walls.py", g, [(w.of(W.EDGE), GREEN, 2)])): ims.append(panel(v, 3.2, d, [*more, (x, RED, 4)], f"{t} {n}: {x.intersection(B).length:.0f} m of wall"))
    sheet(f"tile-{t}", ims, "Red: walls. Green lines (walls.py only): edges of a cover, where the land is to be cut and no wall is claimed. Violet: survey buildings. Green areas: decks, roofs.")
if __name__ == "__main__":
    [pair(*e) for e in (("59_62", "60_62"), ("60_62", "61_62"), ("61_62", "62_62"), ("59_63", "60_63"))]; [tile(t) for t in ("54_78", "50_76", "38_67", "52_66")]
