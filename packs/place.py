"""Where the pieces lie on the sheet: how far, across the papyrus, from public test sheets that I did not make.

    python packs/place.py pieces/PHerc1218.parquet        one pack or several: one window of each scroll, beside the figures of docs/place.json
    python packs/place.py pieces --json place.json        a folder of packs, and everything as a file

Needs pyarrow besides this package, and the net. The test sheets are read as in packs/errors.py (address and version: packs/test_sheets.json); nothing of them is stored here.

What is measured. Every fourth point of a test sheet, both ways, is a place. The nearest point of a piece is looked for, no more than 7.5 voxels along the sheet; the distance is taken along the
piece's normal, + if the piece lies further from the scroll's centre than the test sheet. A piece with four such places or more gives one figure, their median. The table has the median and the quarter
points over the pieces, and the share of the pieces that lie within 1 and within 2 voxels.

The limit. Only distances up to half a winding count (half of the spacing that the fit of the window starts from), and at most 7 voxels: beyond that it can't be said which sheet is meant. So a piece on the wrong sheet does not show here; for that stand the error
rates (packs/errors.py). The windows are taken from the tables of fits, one a scroll: where there is a choice, the one with the largest
area of test sheets that lies below the scroll's highest third."""
import argparse, glob, json, os, sys, time

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import errors
from cleanpieces import packs

HERE = os.path.dirname(os.path.abspath(__file__))
ASIDE, PLACES, MOST = 7.5, 4, 7.          # voxels along the sheet; places a piece needs; voxels across the sheet


def distances(patches, points, centre_yx, limit):
    """patches (grids x y z, -1 = no point) and points of test sheets (z y x) -> for each place that counts: signed distance, number of the patch, number of the point"""
    X, N, I = [], [], []
    for i, g in enumerate(patches):
        g = np.asarray(g, np.float32)[..., ::-1]; ok = (g >= 0).all(-1)
        if min(ok.shape) < 3: continue
        o = ok[1:-1, 1:-1] & ok[1:-1, 2:] & ok[1:-1, :-2] & ok[2:, 1:-1] & ok[:-2, 1:-1]; n = np.cross(g[1:-1, 2:] - g[1:-1, :-2], g[2:, 1:-1] - g[:-2, 1:-1]); l = np.linalg.norm(n, axis=-1); o &= l > 0
        X.append(g[1:-1, 1:-1][o]); N.append(n[o] / l[o][:, None]); I.append(np.full(int(o.sum()), i))
    X, N, I = np.concatenate(X), np.concatenate(N), np.concatenate(I); out = X[:, 1:] - np.array(centre_yx, np.float32); s = (N[:, 1:] * out).sum(1) / np.maximum(np.linalg.norm(out, axis=1), 1e-6)
    k = np.abs(s) > .3; X, N, I = X[k], N[k] * np.sign(s[k])[:, None], I[k]          # where the normal hardly points out or in, further out can't be told
    d, j = cKDTree(X).query(points, distance_upper_bound=np.hypot(ASIDE, limit)); q = np.flatnonzero(np.isfinite(d)); j = j[q]; v = X[j] - points[q]; e = (v * N[j]).sum(1); aside = np.sqrt(np.maximum((v ** 2).sum(1) - e ** 2, 0))
    k = (aside < ASIDE) & (np.abs(e) < limit); return e[k], I[j[k]], q[k]


def one_each(e, piece):
    """one figure a piece: the median of its places, for pieces with enough of them"""
    o = np.argsort(piece, kind='stable'); _, n = np.unique(piece, return_counts=True); return np.array([np.median(x) for x in np.split(e[o], np.cumsum(n)[:-1]) if len(x) >= PLACES])


def window(row, pack, sheets):
    lo, hi = (int(x.replace(',', '')) for x in row['slices'].split('-')); limit = min(row['start_spacing_voxels'] / 2, MOST); P = [v.reshape(-1, 3) for v in sheets]; P = [p[(p[:, 0] >= lo) & (p[:, 0] < hi)] for p in P]
    no = np.repeat(np.arange(len(P)), [len(p) for p in P]); e, i, q = distances((p['g'] for p in packs.read(pack, ((lo, hi), *packs.WHOLE[1:]))), np.concatenate(P), row['centre_yx'], limit); m = one_each(e, i)
    return dict(row, limit_voxels=limit, pieces=len(m), test_sheets=len(np.unique(no[q])), places=len(e), median=round(float(np.median(m)), 2), quarters=[round(float(x), 2) for x in np.percentile(m, [25, 75])],
                within_1_voxel=round(100 * float((np.abs(m) <= 1).mean()), 1), within_2_voxels=round(100 * float((np.abs(m) <= 2).mean()), 1))


def main(argv=None):
    A = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A.add_argument('packs', nargs='+', help='packs (.parquet), or folders of them'); A.add_argument('--json', help='write everything to this file')
    A.add_argument('--table', default=os.path.join(HERE, '..', 'docs', 'place.json'), help=argparse.SUPPRESS); a = A.parse_args(argv); files = {os.path.basename(q)[:-8]: q for p in a.packs for q in (glob.glob(os.path.join(p, '*.parquet')) if os.path.isdir(p) else [p])}
    with open(a.table, encoding='utf-8') as f: T = json.load(f)
    with open(os.path.join(HERE, 'test_sheets.json'), encoding='utf-8') as f: S = json.load(f)
    O, same = [], []
    for row in T['windows']:
        s = row['scroll'].replace('. ', '')
        if s not in files: continue
        t = time.time(); L = [v for _, v in errors.grids(S[row['sheets_set']], s, packs.head(files[s])['scan'])]; r = window(row, files[s], L); O.append(r)
        if 'median' in row: same.append(abs(r['median'] - row['median']) < .05)
        print(f"{row['scroll']}, slices {row['slices']}: {r['pieces']:,} pieces on {r['test_sheets']:,} test sheets, median {r['median']:+.2f} voxels (quarter points {r['quarters'][0]:+.2f} and {r['quarters'][1]:+.2f}), within 1 voxel {r['within_1_voxel']:.0f} %, within 2 {r['within_2_voxels']:.0f} %"
              + (f"; docs/place.json: {row['median']:+.2f}" if 'median' in row else '') + f' [{time.time() - t:.0f} s]', flush=True)
    if a.json:
        with open(a.json, 'w', encoding='utf-8') as f: json.dump(dict(T, windows=O), f, indent=1)
    print(f'{sum(same)} of {len(same)} medians as in docs/place.json (to 0.05 voxels)'); return 0 if all(same) else 1


if __name__ == '__main__': sys.exit(main())
