"""The outer rim of a roll is not papyrus: wrapping, the edge of the masked scan, and with them the outermost sheet where nothing lies on its outside.

A point is on the rim if on one of its two sides (along the patch's normal)
  no sheet follows: the prediction (its fourth smaller picture, 16 voxels a cell, seen with one cell around) is empty at 50, 66, ... 130 voxels, and
  it is outside of the roll there: the masked scan is empty at 60 voxels (fifth smaller picture, 32 voxels a cell), or 90 to 130 voxels away lies the
  free space around the roll (cells without prediction and without a predicted cell beside them, joined in the slice to its border or to the scan's
  empty part). The slice, not the volume: a hollow in the middle of a roll is open at its ends, but it is no outside.
A joined piece goes, whole, if more than half of its points are on the rim (120 by lot of each patch, seed 0, each patch by its area)."""
import numpy as np
from scipy import ndimage as nd

from . import pieces, source

REACH = 200                                  # voxels above and below the box that are looked at: more than the 130 a point looks around itself


def around(surface, scan, box):
    """-> (prediction seen with one cell around at a sixteenth, the outside at a thirty-second, the scan's empty part at a thirty-second, z of the first cell)
    of the heights around the box, whole slices. surface: address of level 0 of the prediction; scan: address of the masked scan"""
    root, level = surface.replace('\\', '/').rsplit('/', 1)
    if level != '0': raise ValueError('the prediction is not level 0 of a multi-level zarr')
    z = source.Zarr(f'{root}/4'); n = z.shape; a = max((int(box[0, 0]) - REACH) // 32 * 2, 0); b = min(-(-(int(box[0, 1]) + REACH) // 32) * 2, n[0])
    M = z.box([a, 0, 0], [b, n[1], n[2]], mask=True); n = M.shape; s = [(v + 1) // 2 for v in n]; B = np.zeros(s, bool)
    for i in range(2):
        for j in range(2):
            for l in range(2): q = M[i::2, j::2, l::2]; B[:q.shape[0], :q.shape[1], :q.shape[2]] |= q
    near = nd.maximum_filter(M, 3); del M
    scan, level = source.scan_level(scan); k = 2 ** level; c = source.Zarr(f'{scan}/5'); S = c.shape; F = np.zeros(s, bool); lo = a // 2
    G = c.box([lo * k, 0, 0], [min((lo + s[0]) * k, S[0]), min(s[1] * k, S[1]), min(s[2] * k, S[2])], mask=True)
    if k > 1: G = G[k // 4::k, k // 4::k, k // 4::k]                          # a finer scan: its fifth picture is only 32 / k times smaller, one cell of k each way stands for all
    E = np.ones(s, bool); E[:G.shape[0], :G.shape[1], :G.shape[2]] = ~G
    free = ~nd.maximum_filter(B, 3); O = np.zeros(s, bool); L4 = np.ones((3, 3), int); L4[::2, ::2] = 0
    for i in range(s[0]):
        g = free[i] | E[i]; l, k = nd.label(g, L4)
        if not k: continue
        t = np.zeros(k + 1, bool); t[l[E[i]]] = 1; [t.__setitem__(e, True) for e in (l[0], l[-1], l[:, 0], l[:, -1])]; t[0] = 0; O[i] = t[l]
    return near, O, E, a * 16


def look(A, p, size, z0, outside):
    """A at the points p (x y z); outside: what counts where A doesn't reach"""
    i = np.floor((p[:, ::-1] - (z0, 0, 0)) / size).astype(int); ok = ((i >= 0) & (i < A.shape)).all(1); o = np.full(len(p), outside); o[ok] = A[tuple(i[ok].T)]; return o


def on_rim(P, N, W):
    """points and normals (x y z) -> is it on the rim, on one side or the other"""
    near, O, E, z0 = W; r = np.zeros(len(P), bool)
    for s in (-1, 1):
        empty = np.ones(len(P), bool)
        for d in range(50, 131, 16): empty &= ~look(near, P + s * d * N, 16, z0, False)
        out = look(E, P + s * 60 * N, 32, z0, True)
        for d in (90, 110, 130): out |= look(O, P + s * d * N, 32, z0, False)
        r |= empty & out
    return r


def judge(patches, W):
    """-> {joined piece: share of its area that is on the rim}"""
    rng = np.random.default_rng(0); Q = {}
    for p in patches:
        X = p['g'].astype(float); V = X[..., 2] > 0; N = np.rint(pieces.geometry(X, pieces.squares(V))[1] * 1024) / 1024
        k = np.flatnonzero(V); k = rng.choice(k, min(len(k), 120), replace=False); h = on_rim(X.reshape(-1, 3)[k], N.reshape(-1, 3)[k], W)
        o = Q.setdefault(p['long_piece'], [0., 0.]); o[0] += p['area_cm2']; o[1] += p['area_cm2'] * h.mean()
    return {l: r / a for l, (a, r) in Q.items()}


def take_out(patches, surface, scan, box, say):
    """-> (the patches without the pieces on the rim, notes for the summary)"""
    if not patches: return patches, dict(checked=True, pieces=0, cm2=0.)
    why = None
    if not scan: why = 'no masked scan is given (--scan)'
    else:
        try: W = around(surface, scan, box)
        except (ValueError, OSError) as e: why = str(e)
    if why:
        say(f'the outer rim was NOT taken out ({why}): wrapping may be among the pieces'); return patches, dict(checked=False, why=why)
    bad = {l for l, share in judge(patches, W).items() if share > .5}; gone = [p for p in patches if p['long_piece'] in bad]
    say(f'outer rim (wrapping, edge of the scan): {len(bad)} piece(s) taken out, {sum(p["area_cm2"] for p in gone):.3f} cm2')
    return [p for p in patches if p['long_piece'] not in bad], dict(checked=True, pieces=len(bad), cm2=round(sum(p['area_cm2'] for p in gone), 4))
