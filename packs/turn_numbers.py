"""Turn numbers for the pieces of a pack, read off an unrolling of the same scroll: a public one, or your own.

    python packs/turn_numbers.py pieces/PHerc0826.parquet --public                  a publicly available unrolling, read from its own place (half a gigabyte passes through, none of it is stored)
    python packs/turn_numbers.py pieces/PHerc0826.parquet --windings FOLDER         your own: one tifxyz folder a winding, w001, w002 ..., as the spiral fit writes them, in the voxels of the pack
    python packs/turn_numbers.py pieces/PHerc0826.parquet --public --z 6000:7000    only the patches that reach into these slices
    python packs/turn_numbers.py pieces/PHerc0826.parquet --public --mask 0826.png  besides, a picture to lay over that unrolling: where its makers trust it, and where my pieces agree

A patch is a small part of one sheet. Every second point of it looks for the unrolling: the nearest point within 4.5 voxels across the sheet and 24 along it. It votes for the turn the unrolling
has there. The patch gets the number most of its votes agree on, if they are six in ten or more. Written into a new folder, PHerc0826_turns beside the pack (or --out):

    turns.csv           a line for each patch with a number: name, turn, part (where its middle lies on this turn, 0 to 1), votes, votes_agree (the share of them for this turn), points_agree (the share of all
                        points asked that voted for it; the others found another turn or no unrolling), and held (share of the votes on ground where the makers of the public unrolling found the same turn
                        again in other counts; empty where they do not say, and for your own windings)
    summary.json        for the whole pack, or the slices asked for: how many cm2 of the pieces agree with the unrolling, how many lie on another turn of it, how many do not meet it; for the public unrolling
                        the first two also by the mark its makers give to the ground there: trusted; sure (by them as clean as trusted ground); most likely; bridged
    places.csv          where the unrolling steps to another turn inside one patch (4 votes and more): x, y, z, mm2, the turn it has there, the turn of the patch, its name; the largest place first.
                        A patch is one sheet, so there either the unrolling or the patch is wrong
    --mask FILE.png     one byte for every 4th row and column of the map of the public unrolling: 1 trusted, 2 sure, 3 a piece of mine agrees and it has neither mark, 4 a piece of mine has another turn there, 0 nothing of this

Turns count from the inside outwards. A new one begins where the way from the centre line points to +x (scrolls that turn clockwise, CW) or to -x (ACW), as in the spiral fit; which of the two, a public unrolling tells by itself. With --windings a turn
has the number of its folder. The public unrolling comes without numbers: its turns are counted here, from the place where the radius would be nothing, and that place is a guess by some turns.
A piece agrees where its points find the unrolling on the turn most of them vote for. The number itself is read off that unrolling, so agreement says that the unrolling stays on one sheet under the piece,
not that the number is right. A number is as good as the unrolling it comes from. The publicly available one is not mine: dl.ash2txt.org/community-uploads/forrest/volcomp, by its own words preliminary and not checked by hand, under the data terms
of the Vesuvius Challenge. Needs pyarrow besides this package."""
import argparse, csv, glob, hashlib, itertools, json, os, re, sys

import numpy as np
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import breadth_first_order, connected_components, minimum_spanning_tree
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import carry
from cleanpieces import packs, source

ACROSS, ALONG, AGREE, LEAST = 4.5, 24., .6, 4          # voxels, voxels, share of the votes, votes
PLACE = 'https://dl.ash2txt.org/community-uploads/forrest/volcomp/{}/segments/{}'
PUBLIC = {'PHerc' + n: 'max-unroll-202612' + v for v, N in {'27': '1667', '27-vctomo': '0211 0358 1218 1447', '28': '0175A 0826 0841 1545', '28-vctomo': '0125 0139 0191 0257 1203', '28-vctomo-v2': '0813 0814', '29': '0332 0483B 0800 0846B MAN5 Paris4',
          '29-v2': '0846A MANB', '29-vctomo': '0483A 0490A', '29-vctomo-v2': '0343', '30-vctomo': '0175B'}.items() for n in N.split()}          # the version I read; where it lies in a newer volume, packs/carry.py has the map
GRADES = {3: 'trusted', 4: 'sure', 2: 'most likely', 1: 'bridged'}          # 4: ground of grade 2 in their layer "sure"


def wrap(d): return d - np.rint(d)


class Roll:
    """the centre line (rows z y x) and how the scroll turns. part: how far round its turn a point z y x lies, 0 to 1; number of the turn + part grows outwards along the sheet"""
    def __init__(s, line, sense): s.line, s.side = np.asarray(line, float), {'CW': 1, 'ACW': -1}[sense]
    def sense(s): return 'CW' if s.side == 1 else 'ACW'
    def off(s, p): return [p[..., k] - np.interp(p[..., 0], s.line[:, 0], s.line[:, k]) for k in (1, 2)]
    def part(s, p): y, x = s.off(p); return np.mod(np.arctan2(y, s.side * x) / (2 * np.pi), 1.)
    def radius(s, p): return np.hypot(*s.off(p))


def most(group, value, n):
    """for each of n groups: its most frequent value (-9999: none), the share of that value, the number of values"""
    best, top, all_ = np.full(n, -9999), np.zeros(n), np.bincount(group, minlength=n)
    if len(group):
        low = value.min(); wide = int(value.max() - low) + 1; key, c = np.unique(group.astype(np.int64) * wide + value - low, return_counts=True); g, v = key // wide, key % wide + low
        o = np.lexsort((c, g)); best[g[o]] = v[o]; top[g[o]] = c[o]          # within a group the largest count is written last
    return best, top / np.maximum(all_, 1), all_


def count(part, ok):
    """Whole turns for the points of a surface that goes round the roll (a grid), so that turns + part runs on without a jump along rows and columns; -9999: not joined to the largest piece.
    Each row falls into runs (gaps of up to 6 points are passed). By how many turns two runs of neighbouring rows differ, most of their points decide; the best supported of these links join all runs."""
    F, run, n = np.full(ok.shape, np.nan), np.full(ok.shape, -1), 0
    for r in range(len(ok)):
        c = np.flatnonzero(ok[r])
        for q in np.split(c, np.flatnonzero(np.diff(c) > 6) + 1) if len(c) else []: F[r, q] = np.unwrap(part[r, q], period=1); run[r, q] = n; n += 1
    I, J, W, D = [], [], [], []
    for step in (1, 2, 4):
        a, b = run[:-step], run[step:]; m = (a >= 0) & (b >= 0); key, k = np.unique(a[m].astype(np.int64) * n + b[m], return_inverse=True); d, share, votes = most(k, np.rint(F[:-step][m] - F[step:][m]).astype(int), len(key))
        I.append(key // n); J.append(key % n); W.append(share * votes); D.append(d)
    I, J, W, D = map(np.concatenate, (I, J, W, D)); by = {(i, j): d for i, j, d in zip(I.tolist(), J.tolist(), D.tolist())}
    tree = minimum_spanning_tree(coo_matrix((-W, (I, J)), shape=(n, n)).tocsr()); tree = tree + tree.T; piece = connected_components(tree, directed=False)[1]; largest = np.bincount(piece, np.bincount(run[run >= 0], minlength=n)).argmax()
    order, before = breadth_first_order(tree, int(np.flatnonzero(piece == largest)[0]), directed=False); add = np.zeros(n, int)
    for q in order[1:]: p = before[q]; add[q] = add[p] + (by[p, q] if (p, q) in by else -by[q, p])
    on = (run >= 0) & (piece[run] == largest); return np.where(on, np.rint(np.where(on, F, 0) + add[run] - part), -9999).astype(int)


# ---------- the unrolling as points: place z y x, normal, number of the turn + part, whether its number held in other counts, the grade of the ground (0: none is given), the cell of the grid

def points(X, run, held=None, grade=None):
    ok = (X > 0).all(-1); v = np.cross(np.gradient(X, axis=0), np.gradient(X, axis=1)); v /= np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-6); k = ndimage.binary_erosion(ok, np.ones((3, 3)), border_value=1) & np.isfinite(run)
    return X[k].astype(np.float32), v[k].astype(np.float32), run[k].astype(np.float32), np.zeros(k.sum(), bool) if held is None else held[k], np.zeros(k.sum(), np.uint8) if grade is None else grade[k], np.flatnonzero(k)


def own(folder, roll):
    """tifxyz folders w001, w002 ... -> points"""
    import tifffile
    S = []
    for d in sorted(glob.glob(os.path.join(glob.escape(folder), '**', 'w[0-9]*', ''), recursive=True)):
        X = np.stack([tifffile.imread(os.path.join(d, k + '.tif')) for k in 'zyx'], -1).astype(float); ok = (X > 0).all(-1)
        if min(ok.shape) < 2 or not ok.any(): continue
        a = roll.part(X); c = np.broadcast_to((np.arange(ok.shape[1]) + .5) / ok.shape[1], ok.shape); c = min((c, 1 - c), key=lambda c: np.abs(wrap(c - a))[ok].mean())
        S.append(points(X, int(re.search(r'w(\d+)', os.path.basename(d.rstrip('/\\')))[1]) + a + np.where(np.abs(wrap(c - a)) < .25, np.rint(c - a), 0)))          # beside the line where turns begin the column says on which side of it a point belongs
    if not S: raise SystemExit(f'no tifxyz folders w001, w002 ... in {folder}')
    return [np.concatenate(q) for q in zip(*S)]


class Joined:
    """the parts of a large file read as one, 32 MB at a time; each part is held against its sum"""
    def __init__(s, store, parts): s.next, s.b = s.run(store, parts), b''
    def run(s, store, parts):
        for name, size, want in parts:
            h = hashlib.sha256()
            for a in range(0, size, 1 << 25): b = store.get(name, (a, min(a + (1 << 25), size) - 1)); h.update(b); yield b
            if h.hexdigest() != want: raise SystemExit(f'{store.root}/{name} is not the file that files.tsv names')
    def read(s, n):
        while len(s.b) < n: s.b += next(s.next)
        b, s.b = s.b[:n], s.b[n:]; return b


def unrolled(address, every=4, see=None):
    """the folder of the public unrolling, on the web or on disk -> every 4th row and column: places z y x in voxels of its scan (-1: none), whether the turn held, the grade; its strip.json; its centre line; the boxes in which its author found
    the count to slip and asks to leave the numbers out. unroll.map is read as the map/readmap.py beside it does. see(first column, places) and then see(mark, its values) get to see the map in full, block by block"""
    import pyarrow as pa
    store = source.Store(address); about = store.get('strip.json')
    if about is None: raise SystemExit(f'no unrolling of the known form at {address}')
    about = json.loads(about); table = lambda f: [l.split('\t') for l in store.get(f).decode().splitlines()[1:] if l.strip()]; f = Joined(store, [(p, int(n), s) for p, n, s in table('files.tsv') if p.startswith('map/unroll.map.')]); line = b''
    while not line.endswith(b'\n'): line += f.read(1)
    J = json.loads(line); h, w, B = J['h'], J['w'], J['block']; out = lambda n, size: np.frombuffer(pa.decompress(f.read(n), size, codec='zstd'), np.uint8); X, L = [], {}
    for i, n in enumerate(J['xyz']):          # blocks of columns: whole numbers less the point before along the row, then less the one above; first all lowest bytes, then the next ones
        c = min(B, w - i * B); q = out(n, h * c * 12).reshape(4, -1).T.copy().view('<i4').reshape(h, c, 3); q = np.cumsum(np.cumsum(q, 0, dtype='i4'), 1, dtype='i4')
        if see: see(i * B, np.where((q != 0).any(2, keepdims=True), q / J['scale'] * 2 - .5, -1).astype(np.float32))
        q = q[::every, ::every]
        X.append(np.where((q != 0).any(2, keepdims=True), q / J['scale'] * 2 - .5, -1)); print(f'{i + 1} of {len(J["xyz"])} parts of the unrolling read', end='\r', flush=True)
    for k, n in J['maps'].items():
        if k in ('g', 'sure', 'held', 'jump'):
            m = out(n, h * w).reshape(h, w); L[k] = m[::every, ::every].copy()
            if see: see(k, m)
        else: f.read(n)
        if k == 'jump': break
    X = np.concatenate(X, 1).astype(np.float32); no = (L['g'] == 0) | (X <= 0).any(-1); X[no] = -1; L['g'][no] = 0; L['g'][(L['g'] == 2) & (L.get('sure', L['g'] * 0) > 0)] = 4; line = np.array([l.split() for l in store.get('centre-line-z-y-x.txt').decode().splitlines() if l.strip()], float)
    return X, (L['held'] >= 95) & (L['jump'] == 0) if 'held' in L else None, L['g'], about, line, np.array([r[3:9] for r in table(about['flat_slips'])] if about.get('flat_slips') else [], float).reshape(-1, 3, 2)


def strip(address, pack, line, sense, see=None):
    """the public unrolling -> points; what brings the pack's points into its volume; the roll; the boxes to leave out; the grades on its grid. How the scroll turns, the unrolling says itself: the way in which the count grows outwards. sense is only tried first"""
    X, held, grade, about, its_line, slips = unrolled(address, see=see); there = frame(pack, about['scan']); roll = Roll(its_line if line is None else there(line), sense or 'CW'); ok = X[..., 0] > 0; r = roll.radius(X)
    for said in (sense, None):
        a = np.where(ok, roll.part(X), 0.); T = count(a, ok); run = np.where(T > -9999, T + a, np.nan); m = np.isfinite(run)
        if np.corrcoef(run[m], r[m])[0, 1] > 0:
            if sense != said: print(f'counted along this unrolling the turns grow outwards if the scroll turns {roll.sense()}, not {sense}: {roll.sense()} is taken')
            return points(X, run, held, grade), there, roll, slips, grade
        roll.side = -roll.side
    raise SystemExit('counted along the unrolling the turns grow outwards in neither direction: is the centre line right?')


def frame(pack, scan):
    """what brings points z y x of the pack into the volume of the unrolling: nothing, other steps on the same volume, or the map that packs/carry.py fetches"""
    def where(s):
        m = re.search(r'/volumes/(\d+)[^/]*/?(\d*)/?$', s)
        if not m: raise SystemExit(f'no volume is named in {s}')
        return m[1], int(m[2] or 0)
    (old, a), (new, b) = where(packs.head(pack)['scan']), where(scan); to = lambda p: (carry.full(np.asarray(p, float), a) - (2 ** b - 1) / 2) / 2 ** b
    if old == new: return to
    r, F = carry.row_of(pack)
    if (r['new_volume'], b) != (new, 0): raise SystemExit(f'the pack lies in volume {old}, the unrolling in {new}, and frames.json has no map between them')
    fine = carry.map_of(r, F, os.path.dirname(os.path.abspath(pack))); return lambda p: fine.there(carry.full(np.asarray(p, float), a))


# ---------- the votes

def number(pack, box, roll, S, there=lambda p: np.asarray(p, float), slips=(), only=None):
    """-> a dict for each patch with a number; the places where the unrolling has another turn than the patch; how many patches were asked, and their cm2; for each point of the unrolling how many votes of these patches agree and how many do not"""
    P, N, R, H, G, _ = S; tree = cKDTree(P); done, places, todo, seen, cm2, there_ = [], [], filter(only, packs.read(pack, box)), 0, 0., np.zeros((2, len(P)), int)
    while some := list(itertools.islice(todo, 1500)):
        full = [p['g'][..., 2] > 0 for p in some]; at = np.split(there(np.concatenate([p['g'][k][:, ::-1] for p, k in zip(some, full)])), np.cumsum([k.sum() for k in full])[:-1]); Q = []; seen += len(some)
        for i, (p, k, x) in enumerate(zip(some, full, at)):
            a = np.zeros(k.shape); a[k] = roll.part(x); mid = np.angle(np.exp(2j * np.pi * a[k]).mean()) / (2 * np.pi); f = mid + wrap(a - mid)          # the part of the turn, running on over the patch
            if np.abs(f - mid)[k].max() > .4: t = count(a, k); k = k & (t > -9999); f = t + a          # the patch goes round most of a turn or more
            half = np.zeros(k.shape, bool); half[::2, ::2] = True; X = np.zeros((*k.shape, 3)); X[full[i]] = x; half &= k; p.update(ok=k, f=f, asked=int(half.sum()), mid=X[k].mean(0)); Q.append((X[half], np.full(half.sum(), i), f[half], a[half], np.argwhere(half)))
        X, who, f, a, ij = [np.concatenate(q) for q in zip(*Q)]; d, j = tree.query(X, k=min(10, max(len(P), 2)), distance_upper_bound=np.hypot(ACROSS, ALONG), workers=-1); best, hit = np.full(len(X), np.inf), np.full(len(X), -1)
        for c in range(d.shape[1]):
            m = np.flatnonzero(np.isfinite(d[:, c])); s = j[m, c]; o = np.abs(((X[m] - P[s]) * N[s]).sum(1)); l = np.sqrt(np.maximum(d[m, c] ** 2 - o ** 2, 0)); g = (o <= ACROSS) & (l <= ALONG) & (o + .15 * l < best[m]); hit[m[g]] = s[g]; best[m[g]] = (o + .15 * l)[g]
        m = np.flatnonzero(hit >= 0); s = hit[m]; who, ij = who[m], ij[m]; its = np.mod(R[s], 1.); t = np.rint(R[s] + wrap(a[m] - its) - f[m]).astype(int); b, share, votes = most(who, t, len(some)); yes = t == b[who]; held = np.bincount(who, H[s], len(some)) / np.maximum(votes, 1); has = np.zeros(len(some), bool)
        for i, p in enumerate(some):
            if share[i] < AGREE or votes[i] < max(LEAST, .1 * p['asked']) or any(((q[:, 0] <= p['mid']) & (p['mid'] < q[:, 1])).all() for q in slips): continue
            by = lambda k: np.bincount(G[s[(who == i) & k]], minlength=5) * p['area_cm2'] / p['asked']; has[i] = True; run = p['f'] + b[i]; middle = float(run[p['ok']].mean()); done.append(dict(name=p['name'], run=middle, agree=float(share[i]), votes=int(votes[i]), points=float(share[i] * votes[i] / p['asked']), held=float(held[i]), cm2=p['area_cm2'], agrees=by(yes), other=by(~yes), radius=float(roll.radius(p['mid'])))); no = np.flatnonzero((who == i) & ~yes)
            for other in np.unique(t[no]):
                e = ij[no[t[no] == other]] // 2; grid = np.zeros(e.max(0) + 1, bool); grid[tuple(e.T)] = True; lab, n = ndimage.label(grid, np.ones((3, 3))); one = 400 * p['area_cm2'] / p['ok'].sum()          # mm2 a vote stands for
                for q in np.flatnonzero(np.bincount(lab.ravel(), minlength=n + 1)[1:] >= LEAST) + 1: z = np.argwhere(lab == q) * 2; places.append((*p['g'][tuple(z[((z - z.mean(0)) ** 2).sum(1).argmin()])].tolist(), len(z) * one, middle + other - b[i], middle, p['name']))
        for c, k in enumerate((yes, ~yes)): there_[c] += np.bincount(s[k & has[who]], minlength=len(P))
        cm2 += sum(p['area_cm2'] for p in some); print(f'{len(done):,} of {seen:,} patches have a number', end='\r', flush=True)
    print(); return done, places, seen, cm2, there_


def mask(file, grade, cell, there):
    """the picture of --mask: the marks of the unrolling's makers, then the votes of the patches; a cell with more votes for another turn than for this one is 4 whatever its mark"""
    from PIL import Image
    M = np.zeros(grade.shape, np.uint8); M[grade == 3] = 1; M[grade == 4] = 2; m = M.ravel(); agree, other = there; at = cell[(agree > 0) & (agree >= other)]; m[at[m[at] == 0]] = 3; m[cell[other > agree]] = 4
    I = Image.frombytes('P', M.shape[::-1], M.tobytes()); I.putpalette([0, 0, 0, 0, 114, 178, 86, 180, 233, 240, 228, 66, 213, 94, 0]); I.save(file); return np.bincount(m, minlength=5)


def main(argv=None):
    A = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A.add_argument('pack'); A.add_argument('--public', nargs='?', const='-', help='a publicly available unrolling of the whole scroll; an address or a folder after it: another one of the same form'); A.add_argument('--windings', help='the folder with your windings'); A.add_argument('--mask', metavar='FILE.png', help='with --public: where it is trusted and where my pieces agree, on its own grid')
    A.add_argument('--z', help='first:last slice'); A.add_argument('--out', help='the folder to make; must not exist yet'); A.add_argument('--centre', help='centre line, JSON with control_points in the voxels of the pack'); A.add_argument('--sense', choices=['CW', 'ACW'], help='how the scroll turns outwards'); a = A.parse_args(argv)
    if (a.public is None) == (a.windings is None): A.error('give one of --public and --windings')
    if a.mask and a.windings: A.error('--mask goes with --public')
    out = a.out or os.path.splitext(a.pack)[0] + '_turns'; scroll = packs.head(a.pack)['scroll']; box = [tuple(map(int, a.z.split(':'))) if a.z else packs.WHOLE[0], *packs.WHOLE[1:]]
    if os.path.exists(out): A.error(f'{out} is there already')
    with open(os.path.join(HERE, '..', 'fit', 'scrolls_cpu.json'), encoding='utf-8') as f: known = json.load(f).get(scroll, {})
    line, sense = a.centre or known.get('line'), a.sense or known.get('sense'); line = line and source.centre_line(line if a.centre or '://' in line else os.path.join(HERE, '..', 'fit', line))
    if a.windings:
        if line is None or not sense: A.error(f'the centre line of {scroll} and how it turns are not known here: give --centre and --sense')
        roll = Roll(line, sense); S = own(a.windings, roll); done, places, seen, cm2, _ = number(a.pack, box, roll, S); add = 0; address = a.windings
    else:
        address = a.public if a.public != '-' else PLACE.format(scroll, PUBLIC[scroll]) if scroll in PUBLIC else A.error(f'no public unrolling of {scroll} is known here; give its address'); print(f'{address}\nis not mine; how good it is says the README.txt there')
        S, there, roll, slips, grade = strip(address, a.pack, line, sense); done, places, seen, cm2, votes = number(a.pack, box, roll, S, there, slips); add = 0
        if len(done) > 1: u = np.array([d['run'] for d in done]); slope, at0 = np.polyfit(u, [d['radius'] for d in done], 1); add = max(int(np.rint(at0 / slope)), 1 - int(np.floor(u.min())))
    if not done: raise SystemExit('no patch there has a number')
    if a.mask: print(f'{a.mask}: a point for every 4th row and column of its map, {grade.shape[1]:,} x {grade.shape[0]:,};', ', '.join(f'{n:,} {k}' for n, k in zip(mask(a.mask, grade, S[5], votes), ('nothing', 'trusted', 'sure', 'my pieces agree, neither mark', 'my pieces have another turn'))))
    os.makedirs(out); held = a.windings is None and bool(S[3].any())
    with open(os.path.join(out, 'turns.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['name', 'turn', 'part', 'votes', 'votes_agree', 'points_agree', 'held']); w.writerows([d['name'], int(np.floor(d['run'])) + add, f"{d['run'] % 1:.3f}", d['votes'], f"{d['agree']:.2f}", f"{d['points']:.2f}", f"{d['held']:.2f}" if held else ''] for d in done)
    with open(os.path.join(out, 'places.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['x', 'y', 'z', 'mm2', 'turn_there', 'turn_of_patch', 'name']); w.writerows([*(f'{v:.0f}' for v in q[:3]), f'{q[3]:.2f}', int(np.floor(q[4])) + add, int(np.floor(q[5])) + add, q[6]] for q in sorted(places, key=lambda q: -q[3]))
    t = [int(np.floor(d['run'])) + add for d in done]; A_, O, all_ = sum(d['agrees'] for d in done), sum(d['other'] for d in done), sum(d['cm2'] for d in done); by = lambda v: {g: round(float(v[k]), 1) for k, g in GRADES.items()} if a.windings is None else None
    J = dict(scroll=scroll, unrolling=address, slices=a.z, patches=seen, cm2=round(cm2, 1), patches_with_a_number=len(done), cm2_with_a_number=round(all_, 1), turns=[min(t), max(t)], sense=roll.sense(), cm2_agree=round(float(A_.sum()), 1), cm2_agree_by_grade=by(A_), cm2_on_another_turn=round(float(O.sum()), 1), cm2_on_another_turn_by_grade=by(O),
             cm2_beside_the_unrolling=round(float(all_ - A_.sum() - O.sum()), 1), places_with_another_turn=len(places))
    with open(os.path.join(out, 'summary.json'), 'w', encoding='utf-8') as f: json.dump(J, f, indent=1)
    print(f"{len(done):,} of {seen:,} patches have a number, turns {min(t)} to {max(t)}. Of their {all_:,.1f} cm2 {A_.sum():,.1f} agree with the unrolling{'' if a.windings else ' (' + ', '.join(f'{g} {v:,.1f}' for g, v in by(A_).items()) + ')'}, {O.sum():,.1f} lie on another turn of it, "
          f"{J['cm2_beside_the_unrolling']:,.1f} do not meet it. {len(places):,} places with another turn -> {out}"); return 0


if __name__ == '__main__': sys.exit(main())
