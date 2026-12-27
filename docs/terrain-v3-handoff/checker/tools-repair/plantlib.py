"""Plants: a kept solve with some of its floors moved or taken away."""
import copy, types, numpy as np, shapely
def owners(r): return np.array([str(o) for o in r.mesh.owner], object)
def moved(r, pick, dz):
    """r with the triangles `pick` moved by dz (None: taken away). Only the mesh is new."""
    q = copy.copy(r); q.mesh = copy.copy(r.mesh); sh = np.asarray(r.mesh.t).shape
    T = np.array(r.mesh.t, float).reshape(-1, 3, 3)
    if dz is None: T[pick] = np.array([[-1e5, -1e5, 0], [-1e5 + 1, -1e5, 0], [-1e5, -1e5 + 1, 0]])
    else: T[pick, :, 2] += dz
    q.mesh.t = T.reshape(sh); return q
