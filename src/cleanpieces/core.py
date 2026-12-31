"""The cutter. A surface prediction (a mask that is true on papyrus sheets) is turned into single-sheet pieces.

Surface elements (the centre of the sheet, one per 4-voxel cell, with its normal) -> for each element the next sheet on both sides
-> steps between neighbouring elements, weighted by how flat they are and whether the stack of sheets goes along on both sides
-> a mutex watershed (an element never joins the sheet next to it), once plainly and eight times with shaken weights
-> "clean" pieces keep only the joins that hold in all eight shaken cuts -> each piece is laid flat and sampled as a grid.

VOX is the voxel size in cm. Set it before calling area() or meshes()."""
import numpy as np, numba as nb
import scipy.sparse as sp_
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components as CC
VOX = 7.91e-4                                                                              # cm
@nb.njit(cache=True)
def find(r, i):
    while r[i] != i: r[i] = r[r[i]]; i = r[i]
    return i
def comp(N, p): return CC(coo_matrix((np.ones(len(p), bool), (p[:, 0], p[:, 1])), shape=(N, N)), directed=False)[1]
F = np.array([1, .6, .4, .3, .2], np.float32)
def area(n): return (16 * VOX ** 2 / np.abs(n).sum(1)).astype(np.float64)                 # cm2 of one element: a plane crosses (|nz|+|ny|+|nx|) cells of 4 per 16 voxel2
# ---------- faster again, the same result: one 7-point filter per axis on whole rows, neighbours from the cells, exclusions in a hash table ----------
@nb.njit(fastmath=True, cache=True)
def add1(o, p, w):
    for x in range(o.shape[0]): o[x] += w * p[x]
@nb.njit(fastmath=True, cache=True)
def add2(o, p, q, w):
    for x in range(o.shape[0]): o[x] += w * (p[x] + q[x])
W5_, W7_ = np.array([3, 2, 1], np.float32) / 9, np.array([3, 3, 2, 1], np.float32) / 15
@nb.njit(cache=True)
def put_(tab, key):
    """into the hash table; True if it was new"""
    m = len(tab) - 1; h = (key * np.int64(-7046029254386353131)); h = (h ^ (h >> 29)) & m
    while True:
        if tab[h] == 0: tab[h] = key; return True
        if tab[h] == key: return False
        h = (h + 1) & m
@nb.njit(cache=True)
def has_(tab, key):
    m = len(tab) - 1; h = (key * np.int64(-7046029254386353131)); h = (h ^ (h >> 29)) & m
    while True:
        if tab[h] == 0: return False
        if tab[h] == key: return True
        h = (h + 1) & m
@nb.njit(cache=True)
def mutex2(N, a, b, rep):
    """same rule as mutex(): steps in falling order, rep = the two must never be on one piece. Who excludes whom is kept in a hash table of pairs, the shorter list moves over when two pieces join"""
    r = np.arange(N); M = 2 * int(rep.sum()) + 2; head = np.full(N, -1, np.int64); tail = np.full(N, -1, np.int64); cnt = np.zeros(N, np.int64); size = np.ones(N, np.int64); nxt = np.full(M, -1, np.int64); who = np.zeros(M, np.int64); u = 0; c = 1024
    while c < 4 * M: c *= 2
    tab = np.zeros(c, np.int64); used = 0
    for e in range(len(a)):
        x, y = find(r, a[e]), find(r, b[e])
        if x == y: continue
        key = ((min(x, y) << 32) | max(x, y)) + 1
        if rep[e]:
            if put_(tab, key):
                used += 1
                for s, o in ((x, y), (y, x)):
                    who[u] = o; nxt[u] = -1
                    if head[s] < 0: head[s] = u
                    else: nxt[tail[s]] = u
                    tail[s] = u; cnt[s] += 1; u += 1
            continue
        if cnt[x] and cnt[y] and has_(tab, key): continue
        if cnt[x] > cnt[y] or (cnt[x] == cnt[y] and size[x] > size[y]): big, sm = x, y
        else: big, sm = y, x
        r[sm] = big; size[big] += size[sm]; k = head[sm]
        while k >= 0:                                                                       # the shorter list moves to the bigger piece; what is there already falls out
            k2 = nxt[k]; o = find(r, who[k])
            if put_(tab, ((min(big, o) << 32) | max(big, o)) + 1):
                used += 1; who[k] = o; nxt[k] = -1
                if head[big] < 0: head[big] = k
                else: nxt[tail[big]] = k
                tail[big] = k; cnt[big] += 1
            k = k2
        if used * 10 > len(tab) * 6:
            old = tab; tab = np.zeros(2 * len(old), np.int64); used = 0
            for h in range(len(old)):
                if old[h]:
                    v = old[h] - 1; i, j = v >> 32, v & 0xffffffff
                    if r[i] == i and r[j] == j: put_(tab, old[h]); used += 1
    for i in range(N): r[i] = find(r, i)
    return r
def exclusion2(J):
    i = np.repeat(np.arange(len(J), dtype=np.int64), 2); j = J.ravel().astype(np.int64); k = j >= 0; i, j = i[k], j[k]; u = np.unique((np.minimum(i, j) << 32) | np.maximum(i, j)); return np.stack([u >> 32, u & 0xffffffff], 1)
# ---------- the voxels of the mask row by row: all normals of a row at once, walks in whole numbers on a mask with a rim ----------
@nb.njit(fastmath=True, cache=True)
def eigrow(a, b, c, d, e, f, m, v0, v1, v2):
    """largest eigenvector of m symmetric 3x3 matrices, as in top()"""
    tiny = np.float32(1e-30)
    for _ in range(4):
        for x in range(m):
            a_, b_, c_, d_, e_, f_ = a[x], b[x], c[x], d[x], e[x], f[x]; A = a_ * a_ + b_ * b_ + c_ * c_; B = a_ * b_ + b_ * d_ + c_ * e_; C = a_ * c_ + b_ * e_ + c_ * f_; D = b_ * b_ + d_ * d_ + e_ * e_; E = b_ * c_ + d_ * e_ + e_ * f_; G = c_ * c_ + e_ * e_ + f_ * f_; s = np.float32(1) / (A + D + G + tiny); a[x] = A * s; b[x] = B * s; c[x] = C * s; d[x] = D * s; e[x] = E * s; f[x] = G * s
    for x in range(m):
        ua = (a[x] >= d[x]) & (a[x] >= f[x]); ud = d[x] >= f[x]; p = a[x] if ua else (b[x] if ud else c[x]); q = b[x] if ua else (d[x] if ud else e[x]); r = c[x] if ua else (e[x] if ud else f[x]); s = np.float32(1) / np.sqrt(p * p + q * q + r * r + tiny); v0[x] = p * s; v1[x] = q * s; v2[x] = r * s
# ---------- surface elements from a tensor at half resolution, and only from voxels near the middle of the sheet ----------
@nb.njit(fastmath=True, cache=True)
def firz(a, b, w):
    """symmetric filter along z, y, x on whole rows, nothing outside; result in a"""
    Z, Y, X = a.shape; r = len(w) - 1; row = np.zeros(X + 2 * r, np.float32)
    for z in range(Z):
        for y in range(Y):
            o = b[z, y]; o[:] = 0; add1(o, a[z, y], w[0])
            for k in range(1, r + 1):
                if z >= k and z + k < Z: add2(o, a[z - k, y], a[z + k, y], w[k])
                elif z >= k: add1(o, a[z - k, y], w[k])
                elif z + k < Z: add1(o, a[z + k, y], w[k])
    for z in range(Z):
        for y in range(Y):
            row[:] = 0; o = row[r:r + X]; add1(o, b[z, y], w[0])
            for k in range(1, r + 1):
                if y >= k and y + k < Y: add2(o, b[z, y - k], b[z, y + k], w[k])
                elif y >= k: add1(o, b[z, y - k], w[k])
                elif y + k < Y: add1(o, b[z, y + k], w[k])
            p = a[z, y]; p[:] = 0; add1(p, o, w[0])
            for k in range(1, r + 1): add2(p, row[r - k:r - k + X], row[r + k:r + k + X], w[k])
@nb.njit(fastmath=True, cache=True)
def tile5(M, z0, y0, x0, lo, hi, out, onn, oT, f, b, near, h, hb, V, w5, wh, P, lim):
    """M starts at an even voxel. h: six products on a grid of 2 voxels; near: small slope of the smoothed mask = near the middle of the sheet"""
    Z, Y, X = M.shape; f = f[:Z, :Y, :X]; b = b[:Z, :Y, :X]; Zh, Yh, Xh = (Z + 1) // 2, (Y + 1) // 2, (X + 1) // 2; h = h[:, :Zh, :Yh, :Xh]; hb = hb[:Zh, :Yh, :Xh]; PA = P.shape[1] * P.shape[2]; PB = P.shape[2]; pf = P.reshape(-1)
    pf[:] = 0
    for z in range(Z):
        for y in range(Y):
            for x in range(X): f[z, y, x] = M[z, y, x]; P[z + 10, y + 10, x + 10] = M[z, y, x]
    firz(f, b, w5); h[:] = 0; A, B, C, S = np.zeros(X, np.float32), np.zeros(X, np.float32), np.zeros(X, np.float32), np.zeros(X, np.float32); T = np.zeros((6, X + 2), np.float32)
    for z in range(Z):
        for y in range(Y):
            if z < 1 or y < 1 or z > Z - 2 or y > Y - 2: near[z, y, :X] = 0; continue
            A[:] = f[z + 1, y]; add1(A, f[z - 1, y], np.float32(-1)); B[:] = f[z, y + 1]; add1(B, f[z, y - 1], np.float32(-1)); p = f[z, y]
            for x in range(1, X - 1): C[x] = p[x + 1] - p[x - 1]
            A[0] = B[0] = C[0] = A[X - 1] = B[X - 1] = C[X - 1] = 0
            for x in range(X): T[0, x] = A[x] * A[x]; T[1, x] = A[x] * B[x]; T[2, x] = A[x] * C[x]
            for x in range(X): T[3, x] = B[x] * B[x]; T[4, x] = B[x] * C[x]; T[5, x] = C[x] * C[x]
            for x in range(X): S[x] = T[0, x] + T[3, x] + T[5, x]
            n_ = near[z, y]; mm = M[z, y]
            for x in range(X): n_[x] = mm[x] & (S[x] < lim)
            for k in range(6):
                o = h[k, z // 2, y // 2]; t = T[k]
                for x in range(Xh): o[x] += t[2 * x] + t[2 * x + 1]
    for k in range(6): firz(h[k], hb, wh)
    for z in range(Zh):
        for y in range(Yh): eigrow(h[0, z, y], h[1, z, y], h[2, z, y], h[3, z, y], h[4, z, y], h[5, z, y], Xh, V[0, z, y], V[1, z, y], V[2, z, y])
    cz, cy, cx = (hi[0] - lo[0] + 3) // 4, (hi[1] - lo[1] + 3) // 4, (hi[2] - lo[2] + 3) // 4; best = np.full((cz, cy, cx), 9., np.float32); idx = np.full((cz, cy, cx), -1, np.int64); u = 0
    for z in range(lo[0] - z0, hi[0] - z0):
        for y in range(lo[1] - y0, hi[1] - y0):
            n_ = near[z, y]
            for x in range(lo[2] - x0, hi[2] - x0):
                if not n_[x]: continue
                n0, n1_, n2_ = V[0, z // 2, y // 2, x // 2], V[1, z // 2, y // 2, x // 2], V[2, z // 2, y // 2, x // 2]; s0, s1, s2 = int(n0 * 16384), int(n1_ * 16384), int(n2_ * 16384); p0 = q0 = ((z + 10) << 16) + 32768; p1 = q1 = ((y + 10) << 16) + 32768; p2 = q2 = ((x + 10) << 16) + 32768; e0 = e1 = -1; k = 0
                while k < 28:
                    k += 1
                    if e0 < 0:
                        p0 += s0; p1 += s1; p2 += s2
                        if not pf[(p0 >> 16) * PA + (p1 >> 16) * PB + (p2 >> 16)]: e0 = k
                    if e1 < 0:
                        q0 -= s0; q1 -= s1; q2 -= s2
                        if not pf[(q0 >> 16) * PA + (q1 >> 16) * PB + (q2 >> 16)]: e1 = k
                    if e0 > 0:
                        if e1 > 0 or k - e0 > 3: break
                    elif e1 > 0 and k - e1 > 3: break
                r0 = (e0 if e0 > 0 else k) * .25 - .25; r1 = (e1 if e1 > 0 else k) * .25 - .25; d = (r0 - r1) / 2
                if abs(d) > .4 or (e0 < 0 and e1 < 0): continue
                pz, py, px = z + z0 + d * n0, y + y0 + d * n1_, x + x0 + d * n2_; i, j, k = int((pz - lo[0]) // 4), int((py - lo[1]) // 4), int((px - lo[2]) // 4)
                if i < 0 or j < 0 or k < 0 or i >= cz or j >= cy or k >= cx: continue
                e = (pz - lo[0] - 4 * i - 2) ** 2 + (py - lo[1] - 4 * j - 2) ** 2 + (px - lo[2] - 4 * k - 2) ** 2
                if idx[i, j, k] < 0: idx[i, j, k] = u; u += 1; best[i, j, k] = e
                elif e < best[i, j, k]: best[i, j, k] = e
                else: continue
                o = idx[i, j, k]; out[o, 0] = pz; out[o, 1] = py; out[o, 2] = px; onn[o, 0] = n0; onn[o, 1] = n1_; onn[o, 2] = n2_; oT[o] = r0 + r1 + 1
    return u
WH_ = np.array([.4, .3], np.float32); LIM = 9.
def elements5(m, S=128, H=10, lim=LIM):
    """m: bool mask [z, y, x] -> centres q, normals n, thickness T"""
    Q, N, T = [], [], []; out = np.zeros(((S // 4) ** 3 + 64, 3), np.float32); onn = np.zeros_like(out); oT = np.zeros(len(out), np.float32); s = S + 2 * H; f, b, near = np.zeros((s, s, s), np.float32), np.zeros((s, s, s), np.float32), np.zeros((s, s, s), np.bool_); e = s // 2 + 1; h, hb, V = np.zeros((6, e, e, e), np.float32), np.zeros((e, e, e), np.float32), np.zeros((3, e, e, e), np.float32); P = np.zeros((s + 20,) * 3, np.uint8)
    for z in range(0, m.shape[0], S):
        for y in range(0, m.shape[1], S):
            for x in range(0, m.shape[2], S):
                a = [max(0, v - H) for v in (z, y, x)]; c = [min(s_, v + S + H) for s_, v in zip(m.shape, (z, y, x))]; M = np.ascontiguousarray(m[a[0]:c[0], a[1]:c[1], a[2]:c[2]])
                if not M.any(): continue
                lo = np.array([z, y, x]); hi = np.minimum(lo + S, m.shape); u = tile5(M, a[0], a[1], a[2], lo, hi, out, onn, oT, f, b, near, h, hb, V, W5_, WH_, P, lim); Q.append(out[:u].copy()); N.append(onn[:u].copy()); T.append(oT[:u].copy())
    if not Q: return np.zeros((0, 3), np.float32), np.zeros((0, 3), np.float32), np.zeros(0, np.float32)
    Q, N, T = np.concatenate(Q), np.concatenate(N), np.concatenate(T); k = np.isfinite(Q).all(1) & np.isfinite(N).all(1) & (np.abs(N).sum(1) > .9) & (T <= 13); return Q[k], N[k], T[k]
# ---------- steps between neighbours, straight from the cells ----------
@nb.njit(fastmath=True, cache=True)
def steps_(q, n, J, cell, r, P, W, B):
    """same pairs, weights and marks as steps(); needs one element per cell of 4 voxels. -> how many"""
    Z, Y, X = cell.shape; u = 0; r2 = r * r
    for z in range(Z):
        for y in range(Y):
            for x in range(X):
                i = cell[z, y, x]
                if i < 0: continue
                for dz in range(0, 3):
                    for dy in range(-2, 3):
                        for dx in range(-2, 3):
                            if dz == 0 and (dy < 0 or (dy == 0 and dx <= 0)): continue
                            a, b, c = z + dz, y + dy, x + dx
                            if a >= Z or b < 0 or c < 0 or b >= Y or c >= X: continue
                            j = cell[a, b, c]
                            if j < 0: continue
                            d0, d1, d2 = q[j, 0] - q[i, 0], q[j, 1] - q[i, 1], q[j, 2] - q[i, 2]; dd = d0 * d0 + d1 * d1 + d2 * d2
                            if dd > r2: continue
                            co = n[i, 0] * n[j, 0] + n[i, 1] * n[j, 1] + n[i, 2] * n[j, 2]; s = 1. if co >= 0 else -1.; co = abs(co)
                            if co <= .75: continue
                            h0, h1, h2 = n[i, 0] + s * n[j, 0], n[i, 1] + s * n[j, 1], n[i, 2] + s * n[j, 2]; hl = (h0 * h0 + h1 * h1 + h2 * h2) ** .5 + 1e-9; dn = abs(d0 * h0 + d1 * h1 + d2 * h2) / hl; dt = max(dd - dn * dn, 0.) ** .5
                            if dn >= 1.2 + .25 * dt or dt <= 1: continue
                            bad = 0
                            for side in (0, 1):
                                A = J[i, side]; Bb = J[j, side if s > 0 else 1 - side]
                                if (A < 0) != (Bb < 0): bad += 1
                                elif A >= 0 and Bb >= 0:
                                    e0, e1, e2 = q[A, 0] - q[Bb, 0], q[A, 1] - q[Bb, 1], q[A, 2] - q[Bb, 2]; off = abs(e0 * n[A, 0] + e1 * n[A, 1] + e2 * n[A, 2])
                                    if off > 3 + .25 * dt or e0 * e0 + e1 * e1 + e2 * e2 > 196: bad += 2
                            P[u, 0] = min(i, j); P[u, 1] = max(i, j); W[u] = co * np.exp(-(dn / 1.5) ** 2); B[u] = bad; u += 1
    return u
def steps3(q, n, J, shape):
    cell = np.full(tuple((s + 3) // 4 for s in shape), -1, np.int32); cell[tuple(np.clip((q // 4).astype(np.int64), 0, np.array(cell.shape) - 1).T)] = np.arange(len(q)); m = 14 * len(q) + 100; P, W, B = np.zeros((m, 2), np.int32), np.zeros(m, np.float32), np.zeros(m, np.int8); u = steps_(q, n, J, cell, 6.5, P, W, B); return P[:u].copy(), W[:u].copy(), B[:u].copy()
# ---------- next sheet by whole-number walks; sorting by 16-bit weights ----------
@nb.njit(fastmath=True, cache=True)
def beside_(pf, PA, PB, R, cell, q, n, T, tmax, J, W):
    for i in range(len(q)):
        for s in (0, 1):
            g = 1. if s == 0 else -1.; t = T[i] / 2 + .5; n0, n1, n2 = g * n[i, 0], g * n[i, 1], g * n[i, 2]; p0 = int((q[i, 0] + t * n0 + R + .5) * 65536); p1 = int((q[i, 1] + t * n1 + R + .5) * 65536); p2 = int((q[i, 2] + t * n2 + R + .5) * 65536); s0, s1, s2 = int(n0 * 32768), int(n1 * 32768), int(n2 * 32768); st = 0; t1 = 0.
            while t < tmax:
                v = pf[(p0 >> 16) * PA + (p1 >> 16) * PB + (p2 >> 16)]
                if v == 2: break                                                            # outside of the block
                if st == 0:
                    if v == 0: st = 1
                elif st == 1:
                    if v == 1: st = 2; t1 = t
                elif v == 0:
                    tm = (t1 + t) / 2; x0 = q[i, 0] + tm * n0; x1 = q[i, 1] + tm * n1; x2 = q[i, 2] + tm * n2; best = 16.; k = -1
                    for da in (-1, 0, 1):
                        for db in (-1, 0, 1):
                            for dc in (-1, 0, 1):
                                aa = int(x0 // 4) + da; bb = int(x1 // 4) + db; cc = int(x2 // 4) + dc
                                if aa < 0 or bb < 0 or cc < 0 or aa >= cell.shape[0] or bb >= cell.shape[1] or cc >= cell.shape[2]: continue
                                e = cell[aa, bb, cc]
                                if e < 0: continue
                                d = (q[e, 0] - x0) ** 2 + (q[e, 1] - x1) ** 2 + (q[e, 2] - x2) ** 2
                                if d < best: best = d; k = e
                    J[i, s] = k; W[i, s] = tm; break
                t += .5; p0 += s0; p1 += s1; p2 += s2
def beside2(m, cell, q, n, T, tmax, R=10):
    """same as beside(); a rim of 2s round the block says 'outside'"""
    P = np.full(tuple(s + 2 * R for s in m.shape), 2, np.uint8); P[R:-R, R:-R, R:-R] = m; J = np.full((len(q), 2), -1, np.int32); W = np.full((len(q), 2), np.nan, np.float32); beside_(P.ravel(), P.shape[1] * P.shape[2], P.shape[2], R, cell, q, n, T, tmax, J, W); return J, W
def cut_once3(N, p, w, X, wmin):
    k = w > wmin; p, w = p[k], w[k]; o = np.argsort((65535 * (1 - w / (w.max() if len(w) else 1))).astype(np.uint16), kind='stable'); p = p[o]; a = np.r_[X[:, 0], p[:, 0]].astype(np.int64); b = np.r_[X[:, 1], p[:, 1]].astype(np.int64); return mutex2(N, a, b, np.r_[np.ones(len(X), bool), np.zeros(len(p), bool)])
def cuts5(q, n, J, seed=0):
    """cuts4() with the faster sorting"""
    N = len(q); p, w, bad = steps3(q, n, J, np.ceil(q.max(0)).astype(int) + 5); X = exclusion2(J); w = w * F[np.minimum(bad, 4)]; rng = np.random.default_rng(seed); one = cut_once3(N, p, w, X, .05); same = np.zeros(len(p), np.int8); ok4 = None
    for k in range(8):
        g = np.flatnonzero(rng.random(len(p)) < .7); S = cut_once3(N, p[g], w[g] ** rng.uniform(.5, 1.5) * np.exp(rng.normal(0, .5, len(g))).astype(np.float32), X, .02); same += S[p[:, 0]] == S[p[:, 1]]
        if k == 3: ok4 = same >= 4
    return p, same, dict(clean=comp(N, p[same >= 8]), plain=one, clean4=comp(N, p[ok4]))
def nextto(J, n, L):
    """pairs of pieces that lie next to each other in the stack, one or two sheets apart, and how many rays say so"""
    i = np.flatnonzero(L >= 0); A, B = [], []
    for s in (0, 1):
        j = J[i, s]; g = j >= 0; a, j = i[g], j[g]; A.append(L[a]); B.append(L[j]); s2 = np.where((n[a] * n[j]).sum(1) > 0, s, 1 - s); k = J[j, s2]; h = k >= 0; A.append(L[a[h]]); B.append(L[k[h]])
    A, B = np.concatenate(A), np.concatenate(B); g = (A >= 0) & (B >= 0) & (A != B); A, B = np.minimum(A[g], B[g]), np.maximum(A[g], B[g]); u, c = np.unique((A.astype(np.int64) << 32) | B.astype(np.int64), return_counts=True); return u >> 32, u & 0xffffffff, c
STEP = 10.
@nb.njit(cache=True)
def spread(N, ptr, idx, n, S):
    """one common side for the normals of each piece, passed on from neighbour to neighbour"""
    s = np.zeros(N, np.int8); q = np.empty(N, np.int64)
    for a in range(N):
        if s[a] or S[a] < 0: continue
        s[a] = 1; q[0] = a; h, t = 0, 1
        while h < t:
            i = q[h]; h += 1
            for k in range(ptr[i], ptr[i + 1]):
                j = idx[k]
                if s[j]: continue
                c = n[i, 0] * n[j, 0] + n[i, 1] * n[j, 1] + n[i, 2] * n[j, 2]; s[j] = s[i] if c >= 0 else -s[i]; q[t] = j; t += 1
    return s
def flatten(q, n, p, S):
    """even coordinates (u along the axis the piece bends around, v across it) for all pieces at once; S: piece of each element, -1 = none"""
    N = len(q); k = (S[p[:, 0]] == S[p[:, 1]]) & (S[p[:, 0]] >= 0); e = p[k]; A = sp_.csr_matrix((np.ones(2 * len(e), np.float32), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(N, N)); s = spread(N, A.indptr.astype(np.int64), A.indices.astype(np.int64), n.astype(np.float32), S.astype(np.int64)); m = n * s[:, None]; K = int(S.max()) + 1; M = np.zeros((K, 3, 3)); g = S >= 0
    for a in range(3):
        for b in range(3): M[:, a, b] = np.bincount(S[g], m[g, a] * m[g, b], K)
    d = np.linalg.eigh(M)[1][:, :, 0]; d *= np.where(d[np.arange(K), 0] < 0, -1, 1)[:, None]                                   # smallest eigenvector: at right angles to all normals; made to point up
    dd = d[np.maximum(S, 0)]; t = dd - (dd * m).sum(1)[:, None] * m; t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9; b = np.cross(m, t); D = q[e[:, 1]] - q[e[:, 0]]; deg = np.bincount(np.r_[e[:, 0], e[:, 1]], minlength=N); L = (sp_.diags(deg + 1e-4) - A.astype(np.float64)).tocsc(); R = np.zeros((N, 2))
    for c, f in ((0, t), (1, b)): v = ((f[e[:, 0]] + f[e[:, 1]]) / 2 * D).sum(1); R[:, c] = np.bincount(e[:, 1], v, N) - np.bincount(e[:, 0], v, N)
    i = np.flatnonzero(g & (deg > 0)); o = np.full((N, 2), np.nan); L = L.tocsr()[i][:, i]; y = walk(N, A.indptr.astype(np.int64), A.indices.astype(np.int64), q.astype(np.float64), t.astype(np.float64), b.astype(np.float64), S.astype(np.int64))[i]; o[i] = np.stack([solve(L, R[i, c], y[:, c]) for c in (0, 1)], 1); return o
@nb.njit(cache=True)
def walk(N, ptr, idx, q, t, b, S):
    """starting guess: add up the steps from neighbour to neighbour, starting at one point of each piece"""
    o = np.full((N, 2), np.nan); Q = np.empty(N, np.int64)
    for a in range(N):
        if S[a] < 0 or o[a, 0] == o[a, 0]: continue
        o[a] = 0.; Q[0] = a; h, e = 0, 1
        while h < e:
            i = Q[h]; h += 1
            for k in range(ptr[i], ptr[i + 1]):
                j = idx[k]
                if o[j, 0] == o[j, 0]: continue
                u = v = 0.
                for c in range(3): d = q[j, c] - q[i, c]; u += (t[i, c] + t[j, c]) / 2 * d; v += (b[i, c] + b[j, c]) / 2 * d
                o[j, 0] = o[i, 0] + u; o[j, 1] = o[i, 1] + v; Q[e] = j; e += 1
    return o
def solve(L, b, x, most=60):
    """conjugate gradients with the diagonal as helper: takes the small errors out of the starting guess (slow, wide errors stay and don't matter)"""
    d = 1 / L.diagonal(); r = b - L @ x; z = d * r; p = z.copy(); rz = r @ z
    for _ in range(most):
        A = L @ p; a = rz / (p @ A + 1e-30); x = x + a * p; r = r - a * A
        if np.sqrt((d * r) @ (d * r) / len(r)) < .005: break
        z = d * r; n = r @ z; p = z + n / rz * p; rz = n
    return x
@nb.njit(cache=True)
def grid(uv, q, st, R=9., far=3.2, close=5.):
    """grid of one piece: points by a weighted flat fit in the even coordinates; left empty at the rim, in holes and where the piece's points don't lie on one smooth sheet"""
    lo0, lo1 = uv[:, 0].min(), uv[:, 1].min(); H, W = int((uv[:, 0].max() - lo0) / st) + 2, int((uv[:, 1].max() - lo1) / st) + 2; H2, W2 = 2 * H + 1, 2 * W + 1; G = np.full((H2, W2, 3), -1., np.float32); ok = np.zeros((H2, W2), np.bool_)
    nb_, nw = int((uv[:, 0].max() - lo0) / R) + 1, int((uv[:, 1].max() - lo1) / R) + 1; head = np.full((nb_, nw), -1, np.int64); nx = np.full(len(uv), -1, np.int64)
    for i in range(len(uv)): a, b = int((uv[i, 0] - lo0) / R), int((uv[i, 1] - lo1) / R); nx[i] = head[a, b]; head[a, b] = i
    for r in range(H2):                                                                   # half steps: the points between are only used to test that a square has no hole
        for c in range(W2):
            if (r + c) % 2: continue                                                       # corners (even, even) and centres (odd, odd)
            u, v = lo0 + r * st / 2, lo1 + c * st / 2; a, b = int((u - lo0) / R), int((v - lo1) / R); S = np.zeros((3, 3)); Y = np.zeros((3, 3)); near = 1e9; cnt = 0
            for aa in range(max(a - 1, 0), min(a + 2, nb_)):
                for bb in range(max(b - 1, 0), min(b + 2, nw)):
                    i = head[aa, bb]
                    while i >= 0:
                        du, dv = uv[i, 0] - u, uv[i, 1] - v; d = du * du + dv * dv
                        if d < R * R:
                            w = np.exp(-d / 25.); cnt += 1; near = min(near, d); f = (1., du, dv)
                            for x in range(3):
                                for y in range(3): S[x, y] += w * f[x] * f[y]; Y[x, y] += w * f[x] * q[i, y]
                        i = nx[i]
            if cnt < 5 or near > close * close: continue
            m0 = (S[0, 1] ** 2 + S[0, 2] ** 2) ** .5 / S[0, 0]
            if m0 > far: continue
            S[1, 1] += 1e-3 * S[0, 0]; S[2, 2] += 1e-3 * S[0, 0]; X = np.linalg.solve(S, Y); g1 = (X[1] ** 2).sum() ** .5; g2 = (X[2] ** 2).sum() ** .5
            if not (.65 < g1 < 1.5 and .65 < g2 < 1.5): continue
            e = 0.; s0 = 0.
            for aa in range(max(a - 1, 0), min(a + 2, nb_)):
                for bb in range(max(b - 1, 0), min(b + 2, nw)):
                    i = head[aa, bb]
                    while i >= 0:
                        du, dv = uv[i, 0] - u, uv[i, 1] - v; d = du * du + dv * dv
                        if d < R * R:
                            w = np.exp(-d / 25.); s0 += w
                            for y in range(3): e += w * (X[0, y] + du * X[1, y] + dv * X[2, y] - q[i, y]) ** 2
                        i = nx[i]
            if (e / s0) ** .5 > 1.8: continue
            for y in range(3): G[r, c, y] = X[0, y]
            ok[r, c] = True
    P = np.full((H + 1, W + 1, 3), -1., np.float32); K = np.zeros((H + 1, W + 1), np.bool_)
    for r in range(H + 1):
        for c in range(W + 1):
            if ok[2 * r, 2 * c]: K[r, c] = True; P[r, c] = G[2 * r, 2 * c]
    for _ in range(20):                                                                   # squares with a hole in the middle, an edge too long or too short: take away one corner
        n = 0
        for r in range(H):
            for c in range(W):
                if not (K[r, c] and K[r + 1, c] and K[r, c + 1] and K[r + 1, c + 1]): continue
                bad = not ok[2 * r + 1, 2 * c + 1]; A, B, C, D = P[r, c], P[r, c + 1], P[r + 1, c + 1], P[r + 1, c]
                for x, y in ((A, B), (B, C), (C, D), (D, A)):
                    l = ((x - y) ** 2).sum() ** .5
                    if l > 1.7 * st or l < .5 * st: bad = True
                if not bad:
                    mid = (A + B + C + D) / 4
                    if ((mid - G[2 * r + 1, 2 * c + 1]) ** 2).sum() > 9.: bad = True
                if bad:                                                                    # the corner with the fewest filled neighbours goes
                    best, wr, wc = 99, r, c
                    for i, j in ((r, c), (r, c + 1), (r + 1, c), (r + 1, c + 1)):
                        k = 0
                        for x in range(max(i - 1, 0), min(i + 2, H + 1)):
                            for y in range(max(j - 1, 0), min(j + 2, W + 1)): k += K[x, y]
                        if k < best: best, wr, wc = k, i, j
                    K[wr, wc] = False; n += 1
        if n == 0: break
    return P, K
def squares(K): return K[:-1, :-1] & K[1:, :-1] & K[:-1, 1:] & K[1:, 1:]
def sheets(P, K, lo, least):
    """the connected parts of a grid (squares that share an edge), each at least `least` cm2, cropped, empty points -1, in the scan's voxels"""
    from scipy.ndimage import label
    o = []; s = squares(K); l, n = label(s)
    for i in range(1, n + 1):
        g = l == i
        while True:                                                                       # corners of two parts may close a square that was refused: such a corner goes, and the squares that use it
            r, c = np.nonzero(g); V = np.zeros(K.shape, bool); V[r, c] = V[r + 1, c] = V[r, c + 1] = V[r + 1, c + 1] = True; e = squares(V) & ~g
            if not e.any() or not len(r): break
            y, x = np.nonzero(e); V[y, x] = False; g = g & squares(V)
        if len(r) < 4: continue
        A, B, C, D = P[r, c], P[r, c + 1], P[r + 1, c + 1], P[r + 1, c]; a = float((np.linalg.norm(np.cross(B - A, C - A), axis=1) + np.linalg.norm(np.cross(C - A, D - A), axis=1)).sum() / 2) * VOX ** 2
        if a < least: continue
        r0, r1, c0, c1 = r.min(), r.max() + 2, c.min(), c.max() + 2; o.append((np.where(V[..., None], P + np.float32(lo), -1).astype(np.float32)[r0:r1, c0:c1], a))
    return o
def meshes(q, n, p, S, same, ar, lo, need=.05):
    """all pieces of one block -> [(grid, cm2, share of its joins that hold in all shaken runs, piece)]"""
    size = np.bincount(S, ar); big = np.flatnonzero(size >= need); m = np.full(len(size), -1); m[big] = np.arange(len(big)); T = m[S]
    if not len(big): return []
    uv = flatten(q, n, p, T); o = []; j = T[p[:, 0]]; g = (j == T[p[:, 1]]) & (j >= 0); held = np.bincount(j[g], same[g] >= 8, len(big)) / np.maximum(np.bincount(j[g], minlength=len(big)), 1)
    for x in range(len(big)):
        k = np.flatnonzero((T == x) & np.isfinite(uv[:, 0]))
        if len(k) < 30: continue
        P, K = grid(uv[k], q[k].astype(np.float64), STEP); o += [(Q, a, float(held[x]), int(big[x])) for Q, a in sheets(P, K, lo, need)]
    return o
