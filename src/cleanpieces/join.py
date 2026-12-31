"""Joining pieces across blocks: two pieces are one if they lie on the same place in the overlap, and never if they are seen to lie next to each other."""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components as CC
from .core import mutex2

SETS = ('clean', 'plain')


def pairs_(P, least):
    P = [(a.astype(np.int64) << 16) | b for a, b in P]; u, c = np.unique(np.concatenate(P), return_counts=True); f = c >= least; return u[f] >> 16, u[f] & 65535, c[f]


def crossing(A, B, N_, near=40, sets=SETS):
    """A, B: two finished blocks that overlap. For each set: pieces that share cells (how many; all cells that either shares with the other block; is there a contradiction), and pieces that lie one sheet apart (how many rays)"""
    lo, hi = np.maximum(A['lo'], B['lo']) // 4, (np.minimum(A['lo'], B['lo']) + N_) // 4; I = []; O = {}
    for Z in (A, B): g = Z['zc'].astype(np.int64) + Z['lo'] // 4; f = np.flatnonzero(((g >= lo) & (g < hi)).all(1)); g = g[f] - lo; d = hi - lo; u, i = np.unique((g[:, 0] * d[1] + g[:, 1]) * d[2] + g[:, 2], return_index=True); I.append((u, f[i]))
    _, x, y = np.intersect1d(I[0][0], I[1][0], assume_unique=True, return_indices=True); a, b = A['z'][I[0][1][x]], B['z'][I[1][1][y]]
    for k, h in zip(SETS, (0, 3)):
        if k not in sets: continue
        g = (a[:, h] >= 0) & (b[:, h] >= 0); x, y, c = pairs_([(a[g, h], b[g, h])], 1); M = []
        for la, lb in ((a[:, h + 1], b[:, h]), (a[:, h + 2], b[:, h]), (a[:, h], b[:, h + 1]), (a[:, h], b[:, h + 2])): g = (la >= 0) & (lb >= 0); M.append((la[g], lb[g]))
        ta, tb = np.bincount(x, c, 1)[x] if len(x) else c, np.bincount(y, c, 1)[y] if len(x) else c; bad = np.zeros(len(x), np.uint8); good = np.flatnonzero(c >= near)
        for me, it, T_ in ((x, y, B['t'][k]), (y, x, A['t'][k])):                            # a piece on two pieces of the other block that are neighbours there: neither join is to be trusted
            u, n_ = np.unique(me[good], return_counts=True)
            for v in u[n_ > 1]:
                z = good[me[good] == v]
                if 'xs' not in T_: xa, xb, xn = T_['xa'].astype(np.int64), T_['xb'].astype(np.int64), T_['xn']; T_['xs'] = dict(zip(((xa << 16) | xb).tolist(), xn.tolist()))
                for i1 in range(len(z)):
                    for i2 in range(i1 + 1, len(z)):
                        p, q = int(it[z[i1]]), int(it[z[i2]]); n1 = T_['xs'].get((min(p, q) << 16) | max(p, q), 0)
                        if n1: bad[[z[i1], z[i2]]] |= 1 + 2 * (n1 >= 10)                       # 1: three rays or more say so, 2: ten or more
        g = c >= 10; O[k] = dict(k=np.minimum(np.stack([x, y, c, ta, tb, bad], 1)[g], 65535).astype(np.int32).reshape(-1, 6), m=np.minimum(np.stack(pairs_(M, 3), 1), 65535).astype(np.int32).reshape(-1, 3))
    return O


def joined(t, rays=3, cells=40, pure=.8, mend=True):
    """-> number of the joined piece for every piece, in the order of (block number, piece); order; notes"""
    nb_ = int(t['b'].max()) + 1; cnt = np.zeros(nb_ + 1, np.int64); cnt[t['b'] + 1] = t['n']; off = np.cumsum(cnt); N = int(off[-1]); o4 = off.astype(np.int32); u, v = o4[t['pa']] + t['k'][:, 0], o4[t['pb']] + t['k'][:, 1]; c, ta, tb, bad = [t['k'][:, i].astype(np.int32) for i in range(2, 6)]
    good = c >= cells; bad = (bad & (1 if rays <= 3 else 2)) > 0; share = np.maximum(c / ta, c / tb); g = good & ~bad & (share >= pure); a, b = np.minimum(u, v)[g], np.maximum(u, v)[g]; o = np.lexsort((b, a, -c[g])); a, b = a[o], b[o]; note = dict(pieces=N, contacts=int(good.sum()), contradicted=int((good & bad).sum()), unsure=int((good & ~bad & (share < pure)).sum()), joins=len(a)); del u, v, c, ta, tb, bad, good, share, g
    comp = CC(coo_matrix((np.ones(len(a), bool), (a, b)), shape=(N, N)), directed=False)[1]; many, X = 0, [(np.zeros(0, np.int32),) * 2]
    for bx, xa, xb, xn, pa, pb, m in t['more']():
        f = xn >= rays; p, q = o4[bx[f]] + xa[f], o4[bx[f]] + xb[f]
        if mend: p, q = np.r_[p, o4[pa] + m[:, 0]], np.r_[q, o4[pb] + m[:, 1]]
        many += len(p); e = comp[p] == comp[q]; X.append((p[e], q[e]))
    xa, xb = [np.concatenate(v) for v in zip(*X)]; note.update(neighbours=many, neighbours_that_matter=len(xa))
    root = mutex2(N, np.r_[xa, a].astype(np.int64), np.r_[xb, b].astype(np.int64), np.r_[np.ones(len(xa), bool), np.zeros(len(a), bool)]); note['refused'] = int((root[a] != root[b]).sum()); r2 = np.unique(root, return_inverse=True)[1].ravel().astype(np.int32); on = np.zeros(int(r2.max()) + 1)
    for bx, xa, xb, xn, pa, pb, m in t['more'](): p = r2[o4[bx] + xa]; e = p == r2[o4[bx] + xb]; on += np.bincount(p[e], xn[e], len(on)); p = r2[o4[pa] + m[:, 0]]; e = p == r2[o4[pb] + m[:, 1]]; on += np.bincount(p[e], m[e, 2], len(on))
    k = np.argsort(t['b'], kind='stable'); st = np.r_[0, np.cumsum(t['n'])]; perm = np.concatenate([np.arange(st[i], st[i + 1]) for i in k]) if len(k) else np.zeros(0, int); own, size = t['own'][perm], t['size'][perm]; area = np.bincount(r2, own, len(on)); note.update(joined=len(area), up05=int((area >= .05).sum()), cm2_up05=float(area[area >= .05].sum()), cm2_all=float(area.sum()), largest=float(area.max()), alone05=float(size[size >= .05].sum()), on_themselves=int(((on >= 10) & (area >= .05)).sum()))
    return r2, off, perm, area, note
