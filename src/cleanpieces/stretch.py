"""Leaves the stretched patches out: those whose middle step between neighbouring points, along the rows or the columns, is under 8 or over 12.5 voxels
(the cut's step is 10). Their points lie on the sheet as well as others do, only the flat picture is not true to scale.

A joined piece that loses patches is looked at again: which of the rest still touch? Two patches touch if at least 3 points on their edges lie within 15 voxels
of one of the other's edge points, and less than 5 off along the normal. Parts that only a stretched patch held together become pieces of their own (the largest
keeps the number); a part whose share of the joined piece's area falls under .05 cm2 goes, as everywhere here. Everything else stays as it was."""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components as CC
from scipy.spatial import cKDTree

from . import pieces


def steps(X, V):
    """middle distance of neighbouring points, in steps of the cut, along the rows and along the columns"""
    return [float(np.median(np.linalg.norm(np.diff(X.astype(np.float64), axis=k), axis=2)[v])) / pieces.STEP for k, v in ((0, V[1:] & V[:-1]), (1, V[:, 1:] & V[:, :-1])) if v.any()]


def edge(p):
    """points on the edge of a patch, and their normals"""
    X = p['g'].astype(float); V = X[..., 2] > 0; N = np.rint(pieces.geometry(X, pieces.squares(V))[1] * 1024) / 1024
    P = np.pad(V, 1); s = sum(np.roll(P, (a, b), (0, 1)).astype(int) for a in (-1, 0, 1) for b in (-1, 0, 1)); E = V & (s[1:-1, 1:-1] < 9); return X[E], N[E]


def touching(E, reach=15., off=5., least=3):
    """E: [(edge points, normals)] of the patches of one piece -> pairs that touch"""
    P, N = np.concatenate([e[0] for e in E]), np.concatenate([e[1] for e in E]); w = np.repeat(np.arange(len(E)), [len(e[0]) for e in E]); d, j = cKDTree(P).query(P, k=min(40, len(P)), distance_upper_bound=reach)
    i, c = np.nonzero(np.isfinite(d)); j = j[i, c]; f = w[i] != w[j]; i, j = i[f], j[f]; f = np.abs(((P[j] - P[i]) * N[i]).sum(1)) < off; i, j = i[f], j[f]
    u = np.unique(np.stack([w[i], w[j], i], 1), axis=0); p, n = np.unique(u[:, :2], axis=0, return_counts=True); return p[n >= least]


def comps(pairs, n, keep=None):
    p = pairs if keep is None else pairs[keep[pairs[:, 0]] & keep[pairs[:, 1]]]; return CC(coo_matrix((np.ones(len(p)), (p[:, 0], p[:, 1])), (n, n)), directed=False)[1]


def take_out(patches, say, long_least=.05):
    """-> (the patches without the stretched ones, notes for the summary)"""
    bad = []
    for p in patches: s = steps(p['g'], p['g'][..., 2] > 0); bad.append(min(s, default=1.) < .8 or max(s, default=1.) > 1.25)
    bad = np.array(bad, bool); note = dict(patches=int(bad.sum()), cm2=round(float(sum(p['area_cm2'] for p, b in zip(patches, bad) if b)), 4), small_parts_gone_cm2=0., new_parts=0)
    if not bad.any(): return patches, note
    new = max(p['long_piece'] for p in patches) + 1; go = set(np.flatnonzero(bad).tolist()); K = {}
    for k, p in enumerate(patches): K.setdefault(p['long_piece'], []).append(k)
    for l in sorted({patches[k]['long_piece'] for k in go}):
        k = np.array(K[l]); keep = ~bad[k]; a = np.array([patches[i]['area_cm2'] for i in k]); long_ = patches[k[0]]['long_cm2']
        if not keep.any(): continue
        if len(k) > 1: q = touching([edge(patches[i]) for i in k]); was = comps(q, len(k)); now = comps(q, len(k), keep)
        else: was = now = np.zeros(len(k), int)
        P, first = [], []
        for c in np.unique(was):                                                           # what hung together before and still does stays one piece, whatever this rough look says about the rest
            s = [np.flatnonzero((was == c) & keep & (now == t)) for t in np.unique(now[(was == c) & keep])]; s.sort(key=lambda x: -a[x].sum()); first += s[:1]; P += s[1:]
        P = sorted([np.concatenate(first)] + P, key=lambda x: -a[x].sum()); note['new_parts'] += len(P) - 1
        for t, x in enumerate(P):
            c = long_ * a[x].sum() / a.sum()
            if c < long_least: go |= set(k[x].tolist()); note['small_parts_gone_cm2'] += float(a[x].sum()); continue
            for i in k[x]: patches[i].update(long_piece=l if t == 0 else new, long_cm2=float(c))
            new += t > 0
    note['small_parts_gone_cm2'] = round(note['small_parts_gone_cm2'], 4); say(f'stretched patches: {note["patches"]} taken out, {note["cm2"]:.3f} cm2')
    return [p for i, p in enumerate(patches) if i not in go], note
