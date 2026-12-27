"""phase3.py: phase.py's two last lines again by the count of phase2.py (wall of one run further than 3 cm from the other's), from the kept walls"""
import shapely, phase as P, ab2 as A
def moved(name, pairs):
    both = dif = 0.0
    for a, b in pairs:
        x = a["box"]; z = shapely.box(x[0] - 72, x[1] - 72, x[2] + 72, x[3] + 72); ga, gb = shapely.intersection(a["g"], z), shapely.intersection(b["g"], z)
        both += ga.length + gb.length; dif += ga.difference(gb.buffer(0.03)).length + gb.difference(ga.buffer(0.03)).length
    print(name, "wall in both runs together %.0f m, in one only %.0f m, share %.2f %%" % (both, dif, 100 * dif / both))
moved("ten tiles, tile-metre LiDAR against the same grid moved 1.25 m (0.25 m in phase):", [(P.get(t, 0.0), P.get(t, 1.25)) for t in P.TILES])
