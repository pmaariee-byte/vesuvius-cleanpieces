"""How often a piece leaves its sheet: the error rates of a pack, measured again on public test sheets that I did not make.

    python packs/errors.py pieces/PHerc1299.parquet          one pack or several: both rates, beside those of docs/rolls.json
    python packs/errors.py pieces --json errors.json         a folder of packs, and everything as a file

Needs pyarrow besides this package, and the net. The test sheets are read from where their maker keeps them, in the version that packs/test_sheets.json names, and of the files
only the parts that hold the scroll; the program says how much that is. Nothing of them is stored here.

What is counted. A test sheet is a grid of points traced along one sheet of papyrus; every fourth of them is taken, both ways. At such a point a joined piece lies on the sheet if it
passes within 6 voxels of it along the sheet's normal, and beside the sheet if it passes 9 to 47 voxels from it. A pair is two points of one test sheet: at the first the piece lies on
the sheet, at the second it lies on it (right) or beside it (off). The rate is the share of pairs that are off, for points 1-2 mm and 3-4 mm apart. The sheets are weighted by their size
and by the share of their pairs that one piece reaches. Where no piece passes, nothing is counted. The range is the middle 95 % when the sheets are drawn again 500 times.

There are two sets of test sheets, an older and a larger one; docs/rolls.json says which one the table takes for a scroll, and --larger takes the larger one for all. Of the scrolls of
the prize list the larger set is read only on sheets below the highest third. Sheets on another scan than the pack's are left out."""
import argparse, glob, io, json, multiprocessing, os, sys, time
from concurrent.futures import ThreadPoolExecutor

try:
    import numpy as np
    import requests
    from scipy import ndimage
    from scipy.spatial import cKDTree
    from cleanpieces import packs
    if __name__ == '__main__': import pyarrow
except ImportError as e:
    if __name__ != '__main__': raise
    sys.exit(f'{e}. First, in the folder of the README: pip install . pyarrow')

HERE = os.path.dirname(os.path.abspath(__file__))
ON, BESIDE, REACH, ASIDE, SPREAD = 6., 9., 47., 8., 48.    # voxels: on the sheet up to; beside it from; to; how far along the sheet a point of a piece may lie from the test point it is read at; how far from
                                                         # such points on the sheet a piece still counts as reaching a test point
MM = np.array([1, 2, 3, 4, 6]) * 1000.              # the four classes of distance, in um; the first and the third are printed
DRAWS, PAIRS, CELL = 4000, 6000, 64
G = {}                                              # what the processes that read the sheets share


class Far(io.RawIOBase):
    """a file on the net, read in parts"""
    def __init__(self, url):
        self.url, self.at, self.net = url, 0, requests.Session(); self.net.headers['User-Agent'] = 'cleanpieces'; self.size = int(self.ask(0, 0).headers['Content-Range'].split('/')[1])

    def ask(self, a, b):
        for i in range(8):
            try:
                r = self.net.get(self.url, headers={'Range': f'bytes={a}-{b}'}, timeout=120)
                if r.status_code == 206 and len(r.content) == b - a + 1: return r
                why = r.status_code
            except requests.RequestException as e: why = e
            print(f'  {self.url.rsplit("/", 1)[-1]}: {why}, again', flush=True); time.sleep(5 * (i + 1))
        raise SystemExit(f'{self.url} can not be read')

    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.at
    def seek(self, to, whence=0): self.at = to + (0, self.at, self.size)[whence]; return self.at

    def read(self, n=-1):
        n = self.size - self.at if n is None or n < 0 else min(n, self.size - self.at)
        if n <= 0: return b''
        b = self.ask(self.at, self.at + n - 1).content; self.at += n; return b


def normals(g, ok):
    """the normal at every point of a grid (rows, columns, 3), from its neighbours"""
    f = np.where(ok[..., None], g, np.nan); p = np.pad(f, ((1, 1), (1, 1), (0, 0)), constant_values=np.nan)
    def along(a, b): x, y = p[a], p[b]; d = x - y; d = np.where(np.isnan(d), x - f, d); return np.where(np.isnan(d), f - y, d)
    s, up, down = slice(1, -1), slice(2, None), slice(None, -2); n = np.cross(along((up, s), (down, s)), along((s, up), (s, down))); return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)


def grids(S, scroll, scan, top=None, every=4):
    """the test sheets of a scroll on this scan, every so many-th point both ways -> [(number, grid z y x, -1 where it is empty)]; the number starts the draws, so it follows the order of the files"""
    import pyarrow as pa, pyarrow.parquet as pq
    def part(a):
        file, groups = a; url = S['files'].format(int(file)); out = []; f = pq.ParquetFile(pa.PythonFile(Far(url), mode='r') if url.startswith('http') else url, buffer_size=1 << 24, pre_buffer=False)
        for g in groups:
            who = f.read_row_group(g, columns=['scroll', 'scan']).to_pydict(); rows = {i for i, s in enumerate(who['scroll']) if s == scroll}
            for i, t in enumerate(f.iter_batches(1, row_groups=[g], columns=['x', 'y', 'z'], use_threads=False) if rows else ()):          # sheet by sheet: one group can be 480 MB
                if i > max(rows): break
                if i not in rows: continue
                v = np.stack([np.array(t[c][0].values.flatten(), np.float32).reshape(len(t[c][0]), -1)[::every, ::every] for c in 'zyx'], -1); v[~(v >= 0).all(-1)] = -1
                out.append(((int(file), g, i), str(who['scan'][i]), v))
        return out
    with ThreadPoolExecutor(6) as ex: L = [x for p in ex.map(part, S['scrolls'][scroll]['parts'].items()) for x in p]
    L.sort(key=(lambda x: '_'.join(map(str, x[0])) + '.') if S['order'] == 'text' else (lambda x: x[0])); L = [v for _, s, v in L if s.split('/')[-2] in scan and not (top and v[..., 0].max() >= top)]
    return list(enumerate(v for v in L if S['order'] != 'text' or (v >= 0).all(-1).sum() >= 9))


def test_sheets(S, scroll, scan, top=None):
    """the test sheets of a scroll -> [(number, points z y x, normals)]"""
    out = []
    for no, v in grids(S, scroll, scan, top):
        v = v.astype(float); ok = (v >= 0).all(-1)
        if ok.sum() < 9: continue
        N = normals(v, ok)[ok]; h = np.isfinite(N).all(1)
        if h.sum() >= 9: out.append((no, v[ok][h], N[h]))
    return out


def near_points(path, sheets):
    """the points of a pack that lie near a test sheet -> z y x, number of the joined piece"""
    import pyarrow.parquet as pq
    k = np.unique(np.concatenate([np.unique(np.floor(V / CELL).astype(int), axis=0) for _, V, _ in sheets]), axis=0); D = np.zeros(k.max(0) + 3, bool); D[tuple(k.T)] = True
    D = ndimage.binary_dilation(D, np.ones((3, 3, 3), bool), iterations=int(np.ceil((REACH + ASIDE) / CELL))); P = pq.ParquetFile(path); X, L = [], []
    for g in range(P.num_row_groups):
        t = P.read_row_group(g, columns=['x', 'y', 'z', 'long_piece']).combine_chunks(); a = [t[c].chunk(0) for c in 'zyx']; p = np.stack([c.flatten().to_numpy(zero_copy_only=False) for c in a], 1).astype(np.float32)
        l = np.repeat(t['long_piece'].to_numpy(), np.diff(a[0].offsets.to_numpy())); i = np.floor(p / CELL).astype(int); keep = (p[:, 0] > 0) & (i >= 0).all(1) & (i < D.shape).all(1); keep[keep] = D[tuple(i[keep].T)]; X.append(p[keep]); L.append(l[keep])
    return np.concatenate(X), np.concatenate(L)


def one_sheet(sheet):
    """what the pieces say on one test sheet: its points | pairs right, off, reached by one piece, drawn; each for the four classes of distance"""
    no, V, N = sheet; X, label = G['X'], G['label']; draw = np.random.default_rng(100 + no); right, off, reached = np.zeros(4), np.zeros(4), np.zeros(4); classes = MM / G['um']
    def far(a, b): return np.digitize(np.linalg.norm(V[a] - V[b], axis=1), classes) - 1
    def count(k): return np.bincount(k[(k >= 0) & (k < 4)], minlength=4)
    a, b = draw.integers(0, len(V), PAIRS), draw.integers(0, len(V), PAIRS); k = far(a, b); m = V.mean(0); c = np.array(G['tree'].query_ball_point(m, float(np.linalg.norm(V - m, axis=1).max()) + REACH - 1), int)
    if len(c):
        d, j = cKDTree(V).query(X[c], distance_upper_bound=REACH); h = np.isfinite(d); c, j = c[h], j[h]; v = X[c] - V[j]; o = (v * N[j]).sum(1); aside = np.sqrt(np.maximum((v ** 2).sum(1) - o ** 2, 0)); o = np.abs(o)
        h = (aside <= ASIDE) & ((o <= ON) | (o >= BESIDE)); q = np.unique(np.stack([j[h], label[c[h]], o[h] <= ON], 1), axis=0); on = np.flatnonzero(q[:, 2] == 1); one = np.zeros(PAIRS, bool)
        for l in np.unique(q[on, 1]):
            all_, on_ = np.flatnonzero(q[:, 1] == l), on[q[on, 1] == l]; x, y = draw.choice(on_, DRAWS), draw.choice(all_, DRAWS); w = len(on_) * len(all_) / DRAWS; e = far(q[x, 0], q[y, 0]); good = q[y, 2] == 1
            right += w * count(e[good]); off += w * count(e[~good]); t = np.isfinite(cKDTree(V[q[on_, 0]]).query(V, distance_upper_bound=SPREAD)[0]); one |= t[a] & t[b]
        reached = count(k[one])
    return np.r_[len(V), right, off, reached, count(k)]


def rates(R):
    """rows of one_sheet -> [share of pairs off, share of pairs that one piece reaches] in %, for 1-2 mm and 3-4 mm"""
    n, right, off, reached, drawn = R[:, 0:1], R[:, 1:5], R[:, 5:9], R[:, 9:13], R[:, 13:17]; T = right + off; c = n * reached / np.maximum(drawn, 1) * (T > 0)
    e = (off / np.maximum(T, 1e-9) * c).sum(0) / np.maximum(c.sum(0), 1e-9); r = (n * reached / np.maximum(drawn, 1)).sum(0) / np.maximum((n * (drawn > 0)).sum(0), 1); return 100 * np.stack([e, r], 1)[[0, 2]]


def measure(X, label, sheets, um):
    """points of the pieces (z y x) with the number of their joined piece, against test sheets -> both rates with their ranges"""
    G.update(X=X, label=label, um=um, tree=cKDTree(X)); n = os.cpu_count() or 1
    if 'fork' in multiprocessing.get_all_start_methods() and n > 1 and len(sheets) > 20 and sys.platform != 'darwin':
        with multiprocessing.get_context('fork').Pool(n) as p: R = np.stack(p.map(one_sheet, sheets, chunksize=8))
    else: R = np.stack([one_sheet(s) for s in sheets])
    draw = np.random.default_rng(7); B = np.array([rates(R[draw.integers(0, len(R), len(R))])[:, 0] for _ in range(500)]); lo, hi = np.percentile(B, [2.5, 97.5], axis=0); e = rates(R)
    return {k: dict(off=round(float(e[i, 0]), 3), range=[round(float(lo[i]), 2), round(float(hi[i]), 2)], pairs_on_one_piece=round(float(e[i, 1]), 1), sheets_that_answer=int((R[:, 1 + 2 * i] + R[:, 5 + 2 * i] > 0).sum())) for i, k in enumerate(('1-2 mm', '3-4 mm'))}


def main(argv=None):
    A = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A.add_argument('packs', nargs='+', help='packs (.parquet), or folders of them')
    A.add_argument('--larger', action='store_true', help='take the larger set of test sheets for every scroll'); A.add_argument('--json', help='write everything to this file')
    A.add_argument('--reach', type=float, default=REACH, metavar='VOXELS', help='how far from the test sheet a piece that has left it is looked for (default: 47)')
    A.add_argument('--sheets', default=os.path.join(HERE, 'test_sheets.json'), help=argparse.SUPPRESS); A.add_argument('--table', default=os.path.join(HERE, '..', 'docs', 'rolls.json'), help=argparse.SUPPRESS); a = A.parse_args(argv)
    globals().update(REACH=a.reach); paths = [q for p in a.packs for q in (sorted(glob.glob(os.path.join(p, '*.parquet'))) if os.path.isdir(p) else [p])]
    if not paths: A.error('no pack there')
    with open(a.sheets, encoding='utf-8') as f: S = json.load(f)
    with open(a.table, encoding='utf-8') as f: T = {r['scroll']: r for r in json.load(f)}
    O, same = {}, []
    for p in sorted(paths, key=os.path.getsize):
        h = packs.head(p); s = h['scroll']; row = T.get(s, {}); which = 'larger' if a.larger or row.get('sheets_set') != 'older' else 'older'; t0 = time.time()
        if s not in S[which]['scrolls']: print(f'{s}: no public test sheet of this scroll', flush=True); continue
        print(f"{s}: reading its test sheets, {S[which]['scrolls'][s]['megabytes']:,} MB", flush=True); L = test_sheets(S[which], s, h['scan'], S['highest_third_from_z'].get(s) if which == 'larger' else None)
        if not L: print(f'{s}: no test sheet on the scan of this pack', flush=True); continue
        X, label = near_points(p, L); O[s] = r = dict(set=which, sheets=len(L), cm2=row.get('cm2'), **measure(X, label, L, float(h['voxel_um']))); old = row.get('also_on_the_larger_set') if which == 'larger' and row.get('sheets_set') == 'older' else None
        want = [old and old['off_1_2mm'], old and old['off_3_4mm']] if old else [row.get(k) and 100 * row[k] for k in ('sheets_1_2mm', 'sheets_3_4mm')]; txt = []
        for (k, v), w in zip([(k, r[k]) for k in ('1-2 mm', '3-4 mm')], want): txt.append(f"{k} {v['off']:.1f} % ({v['range'][0]:.1f} to {v['range'][1]:.1f}), docs/rolls.json: " + (f'{w:.1f} %' if w is not None else '-')); same += [abs(v['off'] - w) < .1] if w is not None else []
        print(f"{s}: {len(L):,} test sheets ({which} set). Off: " + '; '.join(txt) + f' [{time.time() - t0:.0f} s]', flush=True)
    if len(O) > 1 and all(r['cm2'] for r in O.values()):
        for k in ('1-2 mm', '3-4 mm'): R = [r for r in O.values() if r[k]['sheets_that_answer']]; w = [r['cm2'] for r in R]; print(f"averaged by area over {len(R)} scrolls, {k}: {np.average([r[k]['off'] for r in R], weights=w):.2f} % off; on one piece lie {np.average([r[k]['pairs_on_one_piece'] for r in R], weights=w):.0f} % of the pairs")
    print(f'{sum(same)} of {len(same)} rates as in docs/rolls.json (to 0.1 points)')
    if a.json:
        with open(a.json, 'w', encoding='utf-8') as f: json.dump(O, f, indent=1)
    return 0 if all(same) else 1


if __name__ == '__main__': sys.exit(main())
