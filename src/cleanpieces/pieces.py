"""From the grids of the blocks to finished patches: overlaps halved, connected parts, which side faces the inside of the roll, and tifxyz folders."""
import io, json
import numpy as np, numba as nb
from scipy.ndimage import label
from .core import STEP

STEP = int(STEP)


@nb.njit(cache=True)
def mine_(P, lo, size, step, there, G):
    """G: the squares of the grid P (z y x) that belong to this block. An overlap is halved between the blocks that see it; `there` says which of the 27 places around hold a block with pieces"""
    H, W = P.shape[:2]; n = 0; t = np.zeros(3); home = np.zeros(3, np.int64); h = (size - step) / 2
    for r in range(H - 1):
        for c in range(W - 1):
            if P[r, c, 0] <= 0 or P[r + 1, c, 0] <= 0 or P[r, c + 1, 0] <= 0 or P[r + 1, c + 1, 0] <= 0: continue
            cost = 0
            for d in range(3):
                t[d] = (P[r, c, d] + P[r + 1, c, d] + P[r, c + 1, d] + P[r + 1, c + 1, d]) / 4 - lo[d]; home[d] = -1 if t[d] < h else 1 if t[d] >= size - h else 0; cost += home[d] != 0
            ok = True
            if cost:
                for e in range(27):
                    if e == 13 or not there[e]: continue
                    f = (e // 9 - 1, e // 3 % 3 - 1, e % 3 - 1); k = 0; sees = True
                    for d in range(3): sees &= f[d] == 0 or (f[d] < 0 and t[d] < size - step) or (f[d] > 0 and t[d] >= step); k += f[d] != home[d]
                    if sees and (k < cost or (k == cost and e < 13)): ok = False; break
            G[r, c] = ok; n += ok
    return n


def squares(K): return K[:-1, :-1] & K[1:, :-1] & K[:-1, 1:] & K[1:, 1:]
def corners(g): V = np.zeros((g.shape[0] + 1, g.shape[1] + 1), bool); V[:-1, :-1] |= g; V[1:, :-1] |= g; V[:-1, 1:] |= g; V[1:, 1:] |= g; return V
def closed(g):
    """a square stands exactly where all its four corners stand, so that a reader who only sees points (tifxyz) finds the same surface"""
    while True:
        V = corners(g); e = squares(V) & ~g
        if not e.any(): return g, V
        V[:-1, :-1][e] = False; g = g & squares(V)
def parts(G):
    """connected parts (squares that share an edge) -> [(squares, points)]"""
    L, n = label(G); O = []
    for i in range(1, n + 1):
        g = L == i; q, V = closed(g); O += [(g, V)] if q.sum() == g.sum() else parts(q)
    return O
@nb.njit(cache=True)
def normals_(X, F, N):
    """X: points x y z, F: squares, N: unit normals, a square is two triangles, parted between its upper right and lower left corner, each counted by its area -> area in square voxels"""
    H, W = F.shape; s = 0.; N[:] = 0
    for r in range(H):
        for c in range(W):
            if not F[r, c]: continue
            for i, j, k in (((r, c), (r + 1, c), (r, c + 1)), ((r, c + 1), (r + 1, c), (r + 1, c + 1))):
                p, q, w = X[i[0], i[1]], X[j[0], j[1]], X[k[0], k[1]]; a0, a1, a2 = q[0] - p[0], q[1] - p[1], q[2] - p[2]; b0, b1, b2 = w[0] - p[0], w[1] - p[1], w[2] - p[2]; m0, m1, m2 = a1 * b2 - a2 * b1, a2 * b0 - a0 * b2, a0 * b1 - a1 * b0; s += (m0 * m0 + m1 * m1 + m2 * m2) ** .5 / 2
                for v in (i, j, k): N[v[0], v[1], 0] += m0; N[v[0], v[1], 1] += m1; N[v[0], v[1], 2] += m2
    for r in range(H + 1):
        for c in range(W + 1):
            l = (N[r, c, 0] ** 2 + N[r, c, 1] ** 2 + N[r, c, 2] ** 2) ** .5
            if l > 0: N[r, c, 0] /= l; N[r, c, 1] /= l; N[r, c, 2] /= l
    return s
def geometry(X, F): N = np.zeros(X.shape); return normals_(X, F, N), N


# ---------- which side is the inside? ----------
@nb.njit(cache=True)
def cells_(X, N, V, size, key, S):
    """sums of the normals of one grid in each cell of the lattice (size voxels) -> how many cells"""
    n = 0
    for r in range(V.shape[0]):
        for c in range(V.shape[1]):
            if not V[r, c]: continue
            k = ((np.int64(X[r, c, 2] // size) << 40) | (np.int64(X[r, c, 1] // size) << 20)) | np.int64(X[r, c, 0] // size); i = 0
            while i < n and key[i] != k: i += 1
            if i == n: key[n] = k; S[n] = 0; n += 1
            for d in range(3): S[i, d] += N[r, c, d]
            S[i, 3] += 1
    return n


def inside(grids, ln, size=64, pull=.1, rounds=300):
    """For every grid (z y x): +1 if its normal points to the inside, -1 if not, times how far it and its surroundings agree (0 to 1). The way to the centre line says it where the sheet lies across that way;
    where it doesn't (flattened and folded places) the sheets around decide: grids that run side by side through one cell of the lattice face the same way, also from one block to the next.
    An even average over that net (each value the mean of its neighbours, held by the clear places)."""
    key, S = np.zeros(4000, np.int64), np.zeros((4000, 4)); K, T, C = [], [], []
    for P in grids:
        X = P[..., ::-1].copy(); f = squares(P[..., 0] > 0); N = geometry(X, f)[1]; n = cells_(X, N, corners(f), size, key, S); K.append(key[:n].copy()); T.append(np.rint(S[:n, :3] / S[:n, 3:] * 127).astype(np.int8)); C.append(S[:n, 3].astype(np.uint16))
    i = len(K)
    node = np.repeat(np.arange(i, dtype=np.int32), [len(k) for k in K]); K = np.concatenate(K); T = np.concatenate(T).astype(np.float32) / 127; n = np.concatenate(C).astype(np.float32); u, c = np.unique(K, return_inverse=True); c = c.ravel().astype(np.int32); del K, C
    D = np.zeros((len(u), 3), np.float32)
    for a in range(0, len(u), 200000):                                                     # the main direction of the normals in each cell, sign left open
        o = np.flatnonzero((c >= a) & (c < a + 200000)); M = np.zeros((min(200000, len(u) - a), 3, 3))
        for x in range(3):
            for y in range(3): M[:, x, y] = np.bincount(c[o] - a, T[o, x] * T[o, y] * n[o], len(M))
        D[a:a + 200000] = np.linalg.eigh(M)[1][:, :, 2]
    w = n * np.einsum('ij,ij->i', T, D[c]); mid = (np.stack([u & 1048575, (u >> 20) & 1048575, u >> 40], 1) + .5) * size; e = np.stack([np.interp(mid[:, 2], ln[:, 0], ln[:, 2]), np.interp(mid[:, 2], ln[:, 0], ln[:, 1])], 1) - mid[:, :2]; e /= np.linalg.norm(e, axis=1)[:, None] + 1e-9
    f = np.einsum('ij,ij->i', T[:, :2], e[c].astype(np.float32)); own = np.bincount(node, n * f, i) / np.bincount(node, n, i); q = pull * np.bincount(node, n * f ** 3, i); den = np.bincount(node, np.abs(w), i) + pull * np.bincount(node, n * np.abs(f) ** 3, i) + 1e-9; dc = np.bincount(c, np.abs(w), len(u)) + 1e-9; s = np.sign(own) * np.abs(own) ** 3; del T, D, e, mid, u, n, f
    for _ in range(rounds): sc = np.bincount(c, w * s[node], len(dc)) / dc; s = (np.bincount(node, w * sc[c], i) + q) / den
    return s, own


# ---------- one patch ----------
def stand(X, V, inward):
    """turned by quarters and mirrored: rows up the scan, normal (row x column) to the inside. inward: does the normal of X as it comes point there?"""
    def dz(X, V): a = V[1:] & V[:-1]; b = V[:, 1:] & V[:, :-1]; return (X[1:, :, 2] - X[:-1, :, 2])[a].mean(), (X[:, 1:, 2] - X[:, :-1, 2])[b].mean()
    r, c = dz(X, V); turn = False
    if abs(c) > abs(r): X, V, r, c, turn = X.swapaxes(0, 1), V.T, c, r, True
    if r < 0: X, V, r, turn = X[::-1], V[::-1], -r, not turn
    if turn == inward: X, V, c = X[:, ::-1], V[:, ::-1], -c
    return X.copy(), V.copy(), r, c
def patch(X, V, inward, um):
    """-> everything about one patch that its points alone say"""
    X = np.where(V[..., None], X, -1.); r, c = np.flatnonzero(V.any(1)), np.flatnonzero(V.any(0)); s = np.s_[r[0]:r[-1] + 1, c[0]:c[-1] + 1]; X, V, zr, zc = stand(X[s], V[s], inward); f = squares(V); area = geometry(X, f)[0]
    p = X[V]
    return dict(bbox=[p.min(0).tolist(), p.max(0).tolist()], area_cm2=area * (um * 1e-4) ** 2, g=X.astype(np.float32))

def cut_off(P, lo, size, step, there):
    """the squares of the grid P that belong to the block with the corner lo"""
    G = np.zeros((P.shape[0] - 1, P.shape[1] - 1), bool); mine_(P, lo.astype(float), size, step, there, G); return G


def in_box(P, box):
    """the squares of the grid P (z y x) whose middle lies in the box"""
    m = (P[1:, 1:] + P[:-1, :-1] + P[1:, :-1] + P[:-1, 1:]) / 4; return ((m >= box[:, 0]) & (m < box[:, 1])).all(-1)


def tifxyz(X, meta):
    """X: (rows, columns, 3) x y z, -1 = no point -> {file name: bytes} of one tifxyz folder"""
    import tifffile
    O = {}
    for k, name in enumerate('xyz'):
        b = io.BytesIO(); tifffile.imwrite(b, X[..., k].astype('<f4'), photometric='minisblack', compression=None, metadata=None, software=None); O[name + '.tif'] = b.getvalue()
    O['meta.json'] = json.dumps(meta, indent=1).encode(); return O
