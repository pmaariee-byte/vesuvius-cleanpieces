"""Stand-in for the compiled vc_spiral.spiral_sampling.PatchSamplingAtlas, from the contract in fit_spiral.py and theta_crossing_map.py: for tests on the laptop, and in the run only if the compiled one is missing."""
import numpy as np, scipy.sparse as sp
from scipy.sparse.csgraph import breadth_first_order, connected_components
class PatchSamplingAtlas:
    def __init__(s, masks):
        s.n = np.array([int(m.sum()) for m in masks], np.int64); s.off = np.r_[0, np.cumsum(s.n)]; s.ij = np.concatenate([np.argwhere(m) for m in masks]).astype(np.int64) if len(masks) else np.zeros((0, 2), np.int64); s.own = np.repeat(np.arange(len(masks)), s.n); s.idx = []
        node, par, ext, pairs = [], [], [], []
        for k, m in enumerate(masks):
            q = np.full((m.shape[0] + 2, m.shape[1] + 2), -1, np.int64); q[1:-1, 1:-1][m] = np.arange(s.n[k]); s.idx.append(q); e = []
            for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
                a = q[:-1, 1:-1]; b = q[dy:q.shape[0] - 1 + dy, 1 + dx:q.shape[1] - 1 + dx]; ok = (a >= 0) & (b >= 0); e.append(np.stack([a[ok], b[ok]], 1))
            e = np.concatenate(e); pairs.append(e + s.off[k]); n = int(s.n[k]); g = sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)).tocsr(); g = (g + g.T).tocsr(); nc, lab = connected_components(g, directed=False)
            kids = [[] for _ in range(n)]; p = np.full(n, -1)
            roots = [int(np.flatnonzero(lab == c)[0]) for c in range(nc)]
            for r in roots:
                o, pr = breadth_first_order(g, r, directed=False)
                for c in o[1:]: p[c] = pr[c]; kids[pr[c]].append(int(c))
            order, end = [], np.zeros(n, np.int64)
            for r in roots:                                              # preorder by hand; a node's subtree is one run of it
                st = [(r, 0)]; order.append(r)
                while st:
                    v, i = st.pop()
                    if i < len(kids[v]): st.append((v, i + 1)); w = kids[v][i]; order.append(w); st.append((w, 0))
                    else: end[v] = len(order)
            order = np.array(order, np.int64); node.append(order + s.off[k]); par.append(np.where(p[order] < 0, order, p[order]) + s.off[k]); ext.append(end[order] + s.off[k])
        z = np.zeros(0, np.int64); s.node, s.par, s.ext = [np.concatenate(a) if a else z for a in (node, par, ext)]; s.pairs = np.concatenate(pairs) if pairs else np.zeros((0, 2), np.int64)
    def valid_counts(s): return s.n
    def total_valid_cells(s): return int(s.off[-1])
    def memory_stats(s): return dict(num_valid_cells=int(s.off[-1]), persistent_bytes=int(s.ij.nbytes * 4))
    def node_ijs(s, o): return dict(patch_indices=s.own[o], ijs=s.ij[o].astype(np.float32))
    def cell_node_ordinals(s, p, c): return np.array([s.idx[a][i + 1, j + 1] + s.off[a] for a, (i, j) in zip(p, c)], np.int64)
    def tree_chunk(s, lo, hi): return dict(node_ordinals=s.node[lo:hi], parent_ordinals=s.par[lo:hi], exit_positions=s.ext[lo:hi])
    def neighbor_chunk(s, cursor, slots): N = int(s.off[-1]) * 4; b = min(N, cursor + slots); f = lambda c: int(len(s.pairs) * c // max(N, 1)); return dict(next_cursor=b, node_pairs=s.pairs[f(cursor):f(b)])
    def sample_patch_points(s, p, cap, seed): r = np.random.default_rng(seed); o = s.off[p][:, None] + np.floor(r.random((len(p), cap)) * s.n[p][:, None]).astype(np.int64); ij = s.ij[o] + r.random((len(p), cap, 2)) * .9999; return dict(ijs=ij.astype(np.float32), counts=np.full(len(p), cap, np.int64), node_ordinals=o)
