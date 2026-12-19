"""Use the same robust road fit for a city as for a local window.

Only the first two and last two stations of a road enter equations on
other roads. Eliminate the interior with a banded Cholesky solve, solve
one sparse system for all the junctions, then recover the interiors.
This keeps the junction constraints across every tile and district.
"""

from functools import lru_cache

import numpy as np
from scipy.linalg import solveh_banded
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve


@lru_cache(maxsize=256)
def boundary(count):
    """Unknowns retained per road and their locations in the lower band."""
    k = 2*count
    keep = np.r_[0:4, k-4:k] if k > 8 else np.arange(k)
    # The last row of the lookup is zero, outside the band.
    index = np.minimum(abs(keep[:, None]-keep), 5), np.minimum(keep[:, None], keep)
    return keep, index


def condense(scan, offsets, ds, estimate):
    """Schur complement of one road, with an affine map back to its stations."""
    n = len(scan)
    # Alternating height and crossfall. The second difference on
    # height spans four columns. Crossfall couples adjacent stations.
    band = np.zeros((6, 2*n))
    rhs = np.zeros(2*n)
    known = np.isfinite(scan)
    w = known.astype(float)
    if estimate is not None:
        residual = estimate[::2, None] + estimate[1::2, None]*offsets - scan
        w *= .10 / np.maximum(.10, np.abs(residual))
    if not known.all():
        # Missing returns have no observation, including in the reweighting.
        w[~known] = 0.
        scan = np.where(w, scan, 0.)
    band[0, ::2] = w.sum(axis=1)
    band[0, 1::2] = w @ (offsets**2) + 4**2
    band[0, [1,-1]] += 100**2 - 4**2
    band[1, ::2] = w @ offsets
    rhs[::2] = (w*scan).sum(axis=1)
    rhs[1::2] = (w*scan) @ offsets

    band[0, 1:-2:2] += 15**2
    band[0, 3::2] += 15**2
    band[2, 1:-2:2] -= 15**2
    k = (100 / ds**2)**2
    band[0, :-4:2] += k
    band[0, 2:-2:2] += 4*k
    band[0, 4::2] += k
    band[2, :-4:2] -= 2*k
    band[2, 2:-2:2] -= 2*k
    band[4, :-4:2] += k
    keep, sub = boundary(n)
    if n <= 4:
        return band[sub], rhs, None

    # Coupling from each retained variable to the interior. Only the
    # first and last four rows can be nonzero, even on a long street.
    end = 2*n-4
    coupling = np.zeros((end-4, 8))
    for j in range(4):
        h = min(j+1, end-4)
        offsets_in_band = np.arange(4-j, 4-j+h)
        coupling[:h, j] = band[offsets_in_band, j]
        coupling[-h:, 7-j] = band[offsets_in_band[::-1], np.arange(end-h,end)]
    solution = solveh_banded(band[:5, 4:end], np.column_stack([rhs[4:end], coupling]),
                             lower=True, check_finite=False, overwrite_b=True)
    update = coupling.T @ solution
    return band[sub]-update[:, 1:], rhs[keep]-update[:, 0], solution


def solve_network(sections, joins, count):
    """Shared station IDs are shared unknowns, even at a district boundary."""
    if not sections or not any(np.isfinite(s[0]).any() for s in sections):
        raise ValueError('No survey samples')
    positions = []
    variables = np.full(2*count, -1, np.int32)
    for scan, _, _, ids in sections:
        p = (2*np.asarray(ids, dtype=np.int32)[:, None]+[0,1]).ravel()
        positions.append(p)
        variables[p[boundary(len(scan))[0]]] = 0
    outside = np.flatnonzero(variables == 0)
    variables[outside] = np.arange(len(outside))
    indices = [variables[p[boundary(len(p)//2)[0]]] for p in positions]
    rows = np.concatenate([np.repeat(a,len(a)) for a in indices])
    cols = np.concatenate([np.tile(a,len(a)) for a in indices])
    shape = (len(outside),)*2
    # Matching longitudinal grades on opposing incident arms.
    rr, cc, vv = [], [], []
    for row, _ in joins:
        for i, x in row.items():
            for j, y in row.items():
                rr.append(variables[i])
                cc.append(variables[j])
                vv.append(x*y)
    links = coo_matrix((vv, (rr, cc)), shape=shape).tocsr()
    values = np.empty(len(rows))
    solution = None
    for _ in range(8):
        rhs = np.zeros(len(outside))
        back = []
        start = 0
        for (scan, offsets, ds, _), p, keep in zip(sections, positions, indices, strict=True):
            block, local, mapping = condense(scan, offsets, ds, None if solution is None else solution[p])
            stop = start+block.size
            values[start:stop] = block.ravel()
            start = stop
            np.add.at(rhs, keep, local)
            back.append(mapping)
        matrix = coo_matrix((values, (rows, cols)), shape=shape).tocsr() + links
        x = spsolve(matrix, rhs)
        if not np.isfinite(x).all():
            raise ValueError('Unconstrained network')
        solution = np.empty(2*count)
        solution[outside] = x
        for p, keep, mapping in zip(positions, indices, back, strict=True):
            if mapping is not None:
                solution[p[4:-4]] = mapping[:,0] - mapping[:,1:] @ x[keep]
    return solution
