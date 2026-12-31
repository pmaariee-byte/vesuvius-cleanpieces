"""One block: cut the surface prediction into pieces, lay every clean piece out as a grid, and note what the joining needs."""
import numpy as np
from . import core

SIZE, STEP_BLOCK = 512, 448              # blocks of 512 voxels, one every 448: neighbours overlap by 64
LEAST, CRUMB = .02, .003                 # cm2: smallest grid that is kept, smallest piece that is numbered


def number(S, ar):
    """pieces under CRUMB cm2 go, the others get numbers from 0"""
    size = np.bincount(S, ar); L = np.where(size[S] >= CRUMB, S, -1); u, L2 = np.unique(L, return_inverse=True); return L2.astype(np.int32).ravel() - int(u[0] == -1)


def at_(L, j): return np.where(j >= 0, L[j], -1)


def cut_block(m, um, lo, near=()):
    """m: bool mask [z, y, x] of one block with the corner lo; near: offsets (in blocks) of the neighbouring blocks that are cut too.
    Returns a dict: 'found' (cm2 of sheet seen), and if the block holds sheet: 't' (tables of the clean and the plain pieces),
    'z'/'zc' (which piece sits where in the overlaps), 'grids' (z y x, in voxels, -1 = empty), 'gp' (piece of each grid), 'ga' (cm2)."""
    core.VOX = um * 1e-4; lo = np.array(lo); near = np.array(near, int).reshape(-1, 3); N_ = m.shape[0]; o = dict(lo=lo, found=0.)
    if m.sum() < 5000: return o
    q, n, T = core.elements5(m)
    if len(q) < 200: return o
    c = np.clip((q // 4).astype(np.int64), 0, N_ // 4 - 1); cell = np.full((N_ // 4,) * 3, -1, np.int32); cell[tuple(c.T)] = np.arange(len(q)); J, W = core.beside2(m, cell, q, n, T, 60.); del cell
    try: p, same, S = core.cuts5(q, n, J, 0)
    except ValueError: return o
    ar = core.area(n).astype(np.float32); o['found'] = float(ar.sum()); own = np.ones(len(q), bool)
    for d in range(3):                                                                  # every place counts once: in an overlap each block has its half
        e = np.zeros(3, int); e[d] = 1; ov = (N_ - STEP_BLOCK) // 2
        if (near == e).all(1).any(): own &= q[:, d] < N_ - ov
        if (near == -e).all(1).any(): own &= q[:, d] >= ov
    zone = np.zeros(len(q), bool)
    for e in near: zone |= np.all([(c[:, d] >= STEP_BLOCK // 4) if e[d] > 0 else (c[:, d] < (N_ - STEP_BLOCK) // 4) if e[d] < 0 else np.ones(len(q), bool) for d in range(3)], 0)
    i = np.flatnonzero(zone); Z = []; o['t'] = {}
    for k in ('clean', 'plain'):
        L = number(S[k], ar); K = int(L.max(initial=-1)) + 1; assert K < 32000; e = (L[p[:, 0]] == L[p[:, 1]]) & (L[p[:, 0]] >= 0); j = L[p[e][:, 0]]; f = L >= 0; a_, b_, r = core.nextto(J, n, L); f3 = r >= 3; w = np.isfinite(W) & f[:, None]; h = np.repeat(L, 2)[w.ravel()]
        o['t'][k] = dict(size=np.bincount(L[f], ar[f], K).astype(np.float32), own=np.bincount(L[f & own], ar[f & own], K).astype(np.float32), held=(np.bincount(j, same[e] >= 8, K) / np.maximum(np.bincount(j, minlength=K), 1)).astype(np.float32), gap=(np.bincount(h, W.ravel()[w.ravel()], K) / np.maximum(np.bincount(h, minlength=K), 1)).astype(np.float32),
                         xa=a_[f3].astype(np.int16), xb=b_[f3].astype(np.int16), xn=np.minimum(r[f3], 65535).astype(np.uint16)); Z += [L[i], at_(L, J[i, 0]), at_(L, J[i, 1])]
        if k == 'clean': Lc = L
    Z = np.stack(Z, 1).astype(np.int16) if len(i) else np.zeros((0, 6), np.int16); f = (Z >= 0).any(1); o['zc'], o['z'] = c[i][f].astype(np.uint8), Z[f]; h = np.lexsort(o['zc'].T[::-1]); o['zc'], o['z'] = o['zc'][h], o['z'][h]
    to = np.full(int(S['clean'].max()) + 1, -1); to[S['clean']] = Lc; G = core.meshes(q, n, p, S['clean'], same, ar.astype(np.float64), lo, LEAST)
    o['grids'] = [np.where(g[..., :1] >= 0, np.rint((g.astype(np.float64) - lo) * 8) / 8 + lo, -1).astype(np.float32) for g, *_ in G]        # points to an eighth of a voxel
    o['gp'] = np.array([to[x[3]] for x in G], np.int16); o['ga'] = np.array([x[1] for x in G], np.float32); return o


def save(o, path):
    """one finished block as one file, written beside and then put in place"""
    import os
    D = dict(lo=o['lo'], found=o['found'])
    if 't' in o:
        for k, t in o['t'].items(): D.update({f't_{k}_{x}': v for x, v in t.items()})
        D.update(z=o['z'], zc=o['zc'], gp=o['gp'], ga=o['ga'], n_grids=len(o['grids'])); D.update({f'g{i}': g for i, g in enumerate(o['grids'])})
    with open(path + '.tmp', 'wb') as f: np.savez_compressed(f, **D)
    os.replace(path + '.tmp', path)


def load(path):
    with np.load(path) as z:
        o = dict(lo=z['lo'], found=float(z['found']))
        if 'n_grids' in z:
            o['t'] = {k: {x[len(k) + 3:]: z[x] for x in z.files if x.startswith(f't_{k}_')} for k in ('clean', 'plain')}
            o.update(z=z['z'], zc=z['zc'], gp=z['gp'], ga=z['ga'], grids=[z[f'g{i}'] for i in range(int(z['n_grids']))])
    return o
