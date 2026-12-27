"""pic.py OUT.png A B SET TILE ROUTE X Y [TITLE]: plan of A's and B's top floors and the photo mesh (12 m), and the section along the route: every sheet of A (blue) and B (red), the photo mesh's top (green)"""
import json, pickle, sys
from pathlib import Path
import numpy as np, shapely
from PIL import Image, ImageDraw, ImageFont
O = Path(__file__).resolve().parents[1]; out, A, B, s, t, rid, x, y = sys.argv[1:9]; x, y = float(x), float(y); title = sys.argv[9] if len(sys.argv) > 9 else ""
from terrain3.spikes import records as R; from terrain3 import sources as S; from terrain3_compare import photo as P
ix = json.loads((R.MAP / "index.json").read_text(encoding="utf-8")); box = R.tile_box(*map(int, t.split("_")), ix); W, C = 8.0, P.CELL
F, f = (ImageFont.truetype("C:/Windows/Fonts/arial.ttf", n) for n in (22, 16)); im = Image.new("RGB", (1500, 1010), "white"); g = ImageDraw.Draw(im); g.text((10, 6), f"{s}/{t} {rid} @{x:.1f},{y:.1f}  {title}"[:125], fill="black", font=F)
try: photo = P.photo(box, S.Frame(R.BBOX).crs)[0]
except Exception: photo = None
fl = [np.load(O / "runs" / r / s / "floors" / f"{t}.npy").astype(float) for r in (A, B)]
i0, j0 = int((y - W - box[1]) / C), int((x - W - box[0]) / C); n = int(2 * W / C)
def cut(z):
    v = np.full((n, n), np.nan); a, b = max(i0, 0), max(j0, 0); c = z[a:max(i0 + n, 0), b:max(j0 + n, 0)]; v[a - i0:a - i0 + c.shape[0], b - j0:b - j0 + c.shape[1]] = c; return np.where(np.isfinite(v), v, np.nan)
Z = [cut(v) for v in fl] + ([cut(photo)] if photo is not None else []); mid = np.nanmedian(Z[0]) if np.isfinite(Z[0]).any() else 0; lo, hi = mid - 3, mid + 3
b = (int(x - 60), int(y - 60), int(x + 60), int(y + 60)); rec = R.read_box(b, chosen=R.picked(b)); lines = [np.asarray(w["pts"], float)[:, :2] for w in rec["ways"] if rid.split("#")[0] in (w["id"], w["id"].replace("way/", "OSM/w"))] or [np.asarray(w["pts"], float)[:, :2] for w in rec["rails"] if w["id"].split("/")[1] == rid.split("/")[1].split("@")[0]]
for k, (name, z) in enumerate(zip((A, B, "photo mesh"), Z + [None])):
    ox, oy, L = 10 + k * 495, 60, 480; g.text((ox, 38), name if z is not None else "no photo mesh here", fill="black", font=f)
    if z is None: continue
    dx, dy = np.gradient(z, C, axis=1), np.gradient(z, C, axis=0); sh = np.clip((1 - .6 * dx + .6 * dy) / np.sqrt(1 + dx ** 2 + dy ** 2), .2, 1.4) / 1.4; h = np.clip((z - lo) / (hi - lo), 0, 1); rgb = np.stack([sh * (90 + 165 * h), sh * 200, sh * (255 - 165 * h)], -1); rgb = np.where(np.isfinite(rgb), rgb, 40).astype(np.uint8)[::-1]
    im.paste(Image.fromarray(rgb).resize((L, L), 0), (ox, oy)); q = lambda p: (ox + (p[0] - x + W) / (2 * W) * L, oy + L - (p[1] - y + W) / (2 * W) * L)
    for l in lines:
        l = shapely.intersection(shapely.LineString(l), shapely.box(x - W, y - W, x + W, y + W))
        for c in shapely.get_parts(l):
            if c.geom_type == "LineString": g.line([q(p) for p in shapely.get_coordinates(c)], fill="black", width=2)
    g.ellipse([ox + L / 2 - 7, oy + L / 2 - 7, ox + L / 2 + 7, oy + L / 2 + 7], outline="red", width=2)
if lines:
    l = min((shapely.LineString(v) for v in lines), key=lambda v: v.distance(shapely.Point(x, y))); m = l.project(shapely.Point(x, y)); st = np.arange(max(m - W, 0), min(m + W, l.length), .1); pts = shapely.get_coordinates(shapely.line_interpolate_point(l, st)); ZX = lambda a: 60 + (a - m + W) / (2 * W) * 1400; dots = []
    for r, col in ((A, (40, 80, 220)), (B, (220, 40, 40))):
        T = np.asarray(pickle.loads((O / "runs" / r / s / "mesh" / f"{t}.pkl").read_bytes())["r"].mesh.t, float); T = T[(T[:, :, 0].min(1) < x + W + 1) & (T[:, :, 0].max(1) > x - W - 1) & (T[:, :, 1].min(1) < y + W + 1) & (T[:, :, 1].max(1) > y - W - 1)]
        N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); T, N = T[np.abs(N[:, 2]) > 1e-7], N[np.abs(N[:, 2]) > 1e-7]; a, k = shapely.STRtree(shapely.points(pts)).query(shapely.polygons(T[:, :, :2]), predicate="intersects")
        dots.append((col, st[k], T[a, 0, 2] - ((pts[k] - T[a, 0, :2]) * N[a, :2]).sum(1) / N[a, 2]))
    zz = [p[5] for r in (B,) for p in json.loads((O / "runs" / r / s / "reports" / f"{t}.json").read_text(encoding="utf-8"))["problems"] if p[0] == rid and np.hypot(p[3] - x, p[4] - y) < W and p[5] is not None]
    c = np.median(zz) if zz else mid; lo, hi = c - 4.5, c + 6.5; Y = lambda z: 990 - (z - lo) / (hi - lo) * 420
    for z in range(int(np.ceil(lo)), int(hi) + 1): g.line([(60, Y(z)), (1460, Y(z))], fill=(225, 225, 225)); g.text((8, Y(z) - 9), str(z), fill="grey", font=f)
    for k, (col, a, z) in enumerate(dots):
        for u, v in zip(a, z):
            if lo < v < hi: e = 3 - k; g.ellipse([ZX(u) - e, Y(v) - e, ZX(u) + e, Y(v) + e], fill=col)
    if photo is not None:
        for u, p in zip(st, pts):
            i, j = int((p[1] - box[1]) / C), int((p[0] - box[0]) / C)
            if 0 <= i < photo.shape[0] and 0 <= j < photo.shape[1] and lo < photo[i, j] < hi: g.ellipse([ZX(u) - 2, Y(photo[i, j]) - 2, ZX(u) + 2, Y(photo[i, j]) + 2], fill=(0, 150, 60))
    g.line([(ZX(m), 570), (ZX(m), 990)], fill=(230, 170, 170)); g.text((60, 548), f"along the route, 16 m: {A} blue, {B} red, photo mesh green", fill="black", font=f)
im.save(out)
