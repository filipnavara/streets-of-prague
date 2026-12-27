import sys
exec(open(__file__.replace('r2.py','r1.py'),encoding='utf-8').read().split("s=open(B+'corridors.py'")[0])
ed('corridors.py',('''    return lambda xy: f(np.asarray(xy, float) - o)
''','''    height = lambda xy: f(np.asarray(xy, float) - o)
    height.edge = p
    return height
'''))
ed('fill.py',('import shapely.ops\n','import shapely.ops\nfrom scipy.spatial import cKDTree\n'),('''    if len(lines):
        from scipy.spatial import cKDTree
''','''    if len(lines):
'''))
