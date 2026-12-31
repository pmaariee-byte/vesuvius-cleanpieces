"""The finished packs: one parquet file a scroll, one row a patch (needs pyarrow). The file's head says once what holds for all rows: scroll, scan, surface,
voxel_um, licence and the meaning of the columns."""
import itertools

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

from . import pieces

WHOLE = ((0, 1 << 30),) * 3


def head(path):
    """what the file's head says -> dict of texts"""
    import pyarrow.parquet as pq
    m = {k.decode(): v.decode() for k, v in (pq.read_schema(path).metadata or {}).items() if k != b'ARROW:schema'}
    if not m.get('format', '').startswith('cleanpieces pack'): raise SystemExit(f'{path} is not a pack of pieces')
    return m


def read(path, box=WHOLE, least=0., more=()):
    """the patches whose bounds reach into the box ((z0, z1), (y0, y1), (x0, x1)), of `least` cm2 and more -> dicts with name, long_piece, area_cm2, scale, the columns `more`,
    and g: the grid (rows, columns, 3) x y z, -1 = no point. Parts of the file that lie outside are not read."""
    import pyarrow.parquet as pq
    head(path); P = pq.ParquetFile(path); B = [(k, *s) for k, s in zip('zyx', box)]; at = {P.metadata.row_group(0).column(i).path_in_schema: i for i in range(P.metadata.num_columns)}
    for g in range(P.num_row_groups):
        S = {k: P.metadata.row_group(g).column(at[k]).statistics for k in [a + b for a, *_ in B for b in ('_min', '_max')]}
        if any(S[k + '_max'] and S[k + '_min'] and (S[k + '_max'].max < lo or S[k + '_min'].min >= hi) for k, lo, hi in B): continue
        t = P.read_row_group(g, columns=[*S, 'area_cm2']); keep = t['area_cm2'].to_numpy() >= least
        for k, lo, hi in B: keep = keep & (t[k + '_max'].to_numpy() >= lo) & (t[k + '_min'].to_numpy() < hi)
        keep = np.flatnonzero(keep)
        if not len(keep): continue
        T = P.read_row_group(g, columns=list(dict.fromkeys(['name', 'long_piece', 'area_cm2', 'scale', 'rows', 'columns', *more, *'xyz']))).take(keep).combine_chunks(); one = {k: T[k].to_pylist() for k in T.column_names if k not in 'xyz'}
        for i in range(len(keep)):
            d = {k: v[i] for k, v in one.items()}; h, w = d.pop('rows'), d.pop('columns'); d['g'] = np.stack([T[k][i].values.to_numpy().reshape(h, w) for k in 'xyz'], -1).astype(np.float32); yield d


def from_edge(P, k):
    """The patches P without their points nearer than k grid steps to an edge of the joined piece they belong to (k = 1 takes the edge points themselves). An edge is the border of a patch where no other patch
    of the same joined piece goes on within about 24 voxels, so P must hold those neighbours too: read_from_edge sees to it. A patch of which no whole square of the grid is left is dropped."""
    B = {}; out = []; d = [np.linalg.norm(np.diff(p['g'], axis=1), axis=-1)[(p['g'][:, 1:, 2] > 0) & (p['g'][:, :-1, 2] > 0)] for p in P]; step = float(np.median(np.concatenate(d))) if P else 0.; key = lambda c: (c[:, 0] << 42) + (c[:, 1] << 21) + c[:, 2]
    for p in P: B.setdefault(p['long_piece'], []).append(p)
    for Q in B.values():
        full = [p['g'][..., 2] > 0 for p in Q]; X = np.concatenate([p['g'][o] for p, o in zip(Q, full)]); who = np.repeat(np.arange(len(Q)), [o.sum() for o in full]); border = np.concatenate([(o & ~ndimage.binary_erosion(o))[o] for o in full])
        cell = np.floor(X / 16).astype(np.int64) + 1; u, at = np.unique(key(cell), return_inverse=True); first, last = np.full(len(u), len(Q)), np.full(len(u), -1); np.minimum.at(first, at.ravel(), who); np.maximum.at(last, at.ravel(), who); goes_on = np.zeros(border.sum(), bool)
        for s in itertools.product((-1, 0, 1), repeat=3): v = key(cell[border] + s); j = np.minimum(np.searchsorted(u, v), len(u) - 1); goes_on |= (u[j] == v) & ((first[j] != who[border]) | (last[j] != who[border]))
        edge = X[border][~goes_on]; keep = cKDTree(edge).query(X)[0] >= (k - .5) * step if len(edge) else np.ones(len(X), bool)
        for p, o, m in zip(Q, full, np.split(keep, np.cumsum([o.sum() for o in full])[:-1])):
            left = np.zeros(o.shape, bool); left[o] = m; n = pieces.squares(left).sum()
            if not n: continue
            r, c = [np.flatnonzero(left.any(i)) for i in (1, 0)]; s = np.s_[r[0]:r[-1] + 1, c[0]:c[-1] + 1]; out.append(dict(p, g=np.where(left[..., None], p['g'], -1)[s].astype(np.float32), area_cm2=p['area_cm2'] * float(n / pieces.squares(o).sum())))
    return out


def read_from_edge(path, k, box=WHOLE, least=0.):
    """as read(), but only the points at least k grid steps from an edge (from_edge); least cm2 counts for what is left"""
    P = list(read(path, box))
    if not P: return []
    names = {p['name'] for p in P}; long_ = {p['long_piece'] for p in P}; far = 12 * k + 32; q = [p['g'][p['g'][..., 2] > 0] for p in P]; lo, hi = np.min([v.min(0) for v in q], 0) - far, np.max([v.max(0) for v in q], 0) + far
    if tuple(map(tuple, box)) != WHOLE: P = [p for p in read(path, list(zip(lo[::-1], hi[::-1]))) if p['long_piece'] in long_]          # the patches next to them too: where one goes on is no edge
    return [p for p in from_edge(P, k) if p['name'] in names and p['area_cm2'] >= least]
