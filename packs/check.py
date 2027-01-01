"""Two checks of the pieces on your own machine.

    python packs/check.py pieces                                                    pieces, patches and cm2 of the packs in this folder, beside docs/rolls.json
    python packs/check.py pieces/PHerc0009B.parquet --cut out/PHerc0009B_whole      how much of the pack a new cut gives back, and how much of the cut lies on the pack

The second one is for a cut of the whole scroll (--whole); in a box the pieces at its edges come out different. It takes every third point along both
ways of every patch; a point counts if the other side has one within 3 voxels across the sheet and 28 along it. Needs pyarrow besides this package."""
import argparse, glob, json, os, sys

try:
    import numpy as np
    from cleanpieces import packs, pieces
    if __name__ == '__main__': import pyarrow
except ImportError as e:
    if __name__ != '__main__': raise
    sys.exit(f'{e}. First, in the folder of the README: pip install . pyarrow')

ROLLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'docs', 'rolls.json')


def count(path):
    """scroll, joined pieces, patches, cm2 of one pack"""
    import pyarrow.parquet as pq
    t = pq.read_table(path, columns=['long_piece', 'area_cm2']); return packs.head(path)['scroll'], len(np.unique(t['long_piece'].to_numpy())), len(t), float(t['area_cm2'].to_numpy().astype(float).sum())


def counts(paths):
    """prints every pack beside its row of rolls.json; True if all agree"""
    with open(ROLLS, encoding='utf-8') as f: want = {r['scroll']: (r['joined_pieces'], r['patches'], r['cm2']) for r in json.load(f)}
    good, A = True, []
    for p in paths:
        n, a, b, c = count(p); w = want.get(n); same = w is not None and (a, b) == w[:2] and abs(c - w[2]) < .01 + 1e-5 * w[2]; good &= same; A.append((a, b, c))
        print(f'{n}: {a:,} pieces, {b:,} patches, {c:,.1f} cm2 -', 'as in docs/rolls.json' if same else f'docs/rolls.json has {w}')
    print(f'{len(A)} packs: {sum(a for a, _, _ in A):,} pieces, {sum(b for _, b, _ in A):,} patches, {sum(c for *_, c in A):,.0f} cm2'); return good


def some(X, first):
    """every third grid point along both ways, or all of a patch that is too small for that"""
    V = X[..., 2] > 0; k = np.zeros(V.shape, bool); k[first::3, first::3] = True; k &= V; return k if k.any() else V


def cut_points(folder):
    """points and normals of a cut's patches, from its tifxyz folders"""
    import tifffile
    P, N = [], []
    for d in sorted(glob.glob(os.path.join(glob.escape(folder), 'patches', '*.tifxyz'))):
        X = np.stack([tifffile.imread(os.path.join(d, k + '.tif')) for k in 'xyz'], -1).astype(float); k = some(X, 0); P.append(X[k]); N.append(pieces.geometry(X, pieces.squares(X[..., 2] > 0))[1][k])
    if not P: raise SystemExit(f'no patches in {folder}')
    return np.concatenate(P).astype(np.float32), np.concatenate(N).astype(np.float32)


def shares(A, N, B):
    """% of B that A gives back, % of A that lies on B"""
    from scipy.spatial import cKDTree
    T = cKDTree(B); on, back = np.zeros(len(A), bool), np.zeros(len(B), bool); N = N / (np.linalg.norm(N, axis=1)[:, None] + 1e-9)
    for a in range(0, len(A), 12000):
        d, j = T.query(A[a:a + 12000], k=24, distance_upper_bound=48., workers=-1); d, j = d.reshape(len(d), -1), j.reshape(len(d), -1)
        i, c = np.nonzero(np.isfinite(d)); j = j[i, c]; i += a; v = B[j] - A[i]; o = np.abs((v * N[i]).sum(1)); s = (o <= 3) & ((v ** 2).sum(1) - o ** 2 <= 28 ** 2); on[i[s]] = True; back[j[s]] = True
    return 100 * back.mean(), 100 * on.mean()


def held(pack, folder):
    """a new cut of the whole scroll against the pack -> (% found again, % of the cut on the pack, points of the pack, points of the cut)"""
    with open(os.path.join(folder, 'summary.json'), encoding='utf-8') as f: box = json.load(f)['box_zyx']
    if any(lo for lo, _ in box): raise SystemExit(f'{folder} is the cut of a box; only the cut of a whole scroll can be held against its pack')
    A, N = cut_points(folder); B = np.concatenate([p['g'][some(p['g'], 1)] for p in packs.read(pack)]); return *shares(A, N, B), len(B), len(A)


def main(argv=None):
    A = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A.add_argument('packs', nargs='+', help='packs, or folders with packs'); A.add_argument('--cut', help='the folder of a new cut of the whole scroll, such as out/PHerc0009B_whole'); a = A.parse_args(argv)
    P = [q for p in a.packs for q in (sorted(glob.glob(os.path.join(glob.escape(p), '*.parquet'))) if os.path.isdir(p) else [p])]
    if not P: A.error('no packs there')
    if not a.cut: return 0 if counts(P) else 1
    if len(P) != 1: A.error('--cut wants one pack')
    found, on, b, n = held(P[0], a.cut); print(f'{found:.2f} % of the pack is found again ({b:,} points looked at), {on:.2f} % of the cut lies on the pack ({n:,} points)'); return 0


if __name__ == '__main__': sys.exit(main())
