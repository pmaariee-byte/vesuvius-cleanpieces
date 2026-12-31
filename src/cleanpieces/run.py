"""The whole way: a scroll or a surface prediction and a box -> tifxyz patches, a table and a picture."""
import csv, json, math, os, shutil, time, uuid
import numpy as np

from . import __version__, core, cut, join, pieces, rim, source, stretch, ties
from .memory import peak
from .picture import picture

LONG_LEAST, PATCH_LEAST = .05, .01        # cm2: a joined piece that is kept, a patch that is written
DEFAULT_BOX = {'PHerc0125': ((10336, 10784), (3616, 4064), (4512, 4960))}       # one block of sheet-rich papyrus, z y x
MARGIN = (cut.SIZE - cut.STEP_BLOCK) // 2


def resolve(name, um=None, scan=None, centre=None):
    """a scroll name of the list, or an address of a surface prediction -> (name, array, um, scan address, centre line address)"""
    known = source.scrolls()
    if name in known:
        k = known[name]; return name, source.Zarr(k['surface']), um or k['um'], scan or k['scan'], centre or k['centre_line']
    if not (name.startswith(('http://', 'https://')) or os.path.isdir(name)): raise SystemExit(f'"{name}" is neither a folder, a web address nor one of: {", ".join(known)}')
    a, found = source.open_array(name)
    if not (um or found): raise SystemExit('the voxel size is not written in this zarr: give it with --um (micrometres)')
    return 'surface', a, um or found, scan, centre


def blocks(box, shape):
    """corners of the blocks (512 voxels, one every 448) whose own part touches the box"""
    R = []
    for (a, b), s in zip(box, shape):
        last = max(math.ceil((s - cut.SIZE) / cut.STEP_BLOCK), 0); i0, i1 = [min(max((v - MARGIN) // cut.STEP_BLOCK, 0), last) for v in (a, b - 1)]; R.append(range(i0, i1 + 1))
    return [(z * cut.STEP_BLOCK, y * cut.STEP_BLOCK, x * cut.STEP_BLOCK) for z in R[0] for y in R[1] for x in R[2]]


def with_sheet(array, todo, least=60):
    """the blocks that hold any sheet to speak of (more than `least` cells in the prediction's fourth smaller picture, 16 voxels a cell); all of them if there is no such picture"""
    root, level = array.address.replace('\\', '/').rsplit('/', 1)
    try: assert level == '0'; z = source.Zarr(f'{root}/4'); assert all(abs(a - b / 16) < 1.5 for a, b in zip(z.shape, array.shape))
    except (ValueError, AssertionError): return todo
    h = cut.SIZE // 16; hold = []
    for z0 in sorted({lo[0] for lo in todo}):
        M = z.box((z0 // 16, 0, 0), (z0 // 16 + h, *z.shape[1:]), mask=True)
        hold += [lo for lo in todo if lo[0] == z0 and M[:, lo[1] // 16:lo[1] // 16 + h, lo[2] // 16:lo[2] // 16 + h].sum() > least]
    return hold or todo[:1]


ARRAYS = {}


def cut_one(address, um, lo, near, path):
    """one block, read, cut and written to its file -> what is said about it. Also what a side process does"""
    if address not in ARRAYS: ARRAYS[address] = source.Zarr(address)
    t = time.time(); m = ARRAYS[address].box(lo, [v + cut.SIZE for v in lo], mask=True); t1 = time.time(); o = cut.cut_block(m, um, lo, near); cut.save(o, path)
    return f'at z y x {lo}: read {t1 - t:.0f} s, cut {time.time() - t1:.0f} s, {o["found"]:.2f} cm2 of sheet seen'


def cut_all(array, um, todo, folder, say, jobs=1):
    """every block cut, or taken from the folder if it is there already (this is what makes a stopped run go on). jobs: how many blocks at the same time, each in a process of its own"""
    os.makedirs(folder, exist_ok=True); have = set(todo); paths, left = [], []
    for n, lo in enumerate(todo):
        near = [e for e in np.ndindex(3, 3, 3) for e in [tuple(v - 1 for v in e)] if any(e) and tuple(l + d * cut.STEP_BLOCK for l, d in zip(lo, e)) in have]
        bits = sum(1 << ((e[0] + 1) * 9 + (e[1] + 1) * 3 + e[2] + 1) for e in near); paths.append(os.path.join(folder, '%05d_%05d_%05d_%07x.npz' % (*lo, bits)))
        if os.path.exists(paths[-1]): say(f'block {n + 1} of {len(todo)}: cut before')
        else: left.append((array.address, um, lo, near, paths[-1]))
    ARRAYS[array.address] = array; done = len(todo) - len(left)
    if jobs > 1 and len(left) > 1:
        import multiprocessing as mp
        from concurrent.futures import ProcessPoolExecutor, as_completed
        mid = np.mean([a[2] for a in left], 0); left.sort(key=lambda a: float(((np.array(a[2]) - mid) ** 2).sum()))
        done += 1; say(f'block {done} of {len(todo)} {cut_one(*left.pop(0))}')                # one from the middle first, alone: numba compiles once and not in every process
        for v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ.setdefault(v, '1')
        with ProcessPoolExecutor(min(jobs, len(left), 61 if os.name == 'nt' else jobs), mp_context=mp.get_context('spawn')) as ex:
            F = [ex.submit(cut_one, *a) for a in left]
            try:
                for f in as_completed(F): done += 1; say(f'block {done} of {len(todo)} {f.result()}')
            except BaseException: ex.shutdown(wait=False, cancel_futures=True); raise
        left = []
    for a in left: done += 1; say(f'block {done} of {len(todo)} {cut_one(*a)}')
    return [cut.load(p) for p in paths]


def join_all(B):
    """-> for every block where its pieces start, the joined piece of every piece, the area of every joined piece"""
    at = {tuple(int(v) for v in o['lo']): i for i, o in enumerate(B)}; G = dict(pa=[], pb=[], k=[]); M = [(np.zeros(0, np.int32), np.zeros(0, np.int32), np.zeros((0, 3), np.uint16))]
    for i, o in enumerate(B):
        for e in np.ndindex(3, 3, 3):
            j = at.get(tuple(int(v) + (d - 1) * cut.STEP_BLOCK for v, d in zip(o['lo'], e)))
            if j is None or j >= i or 't' not in o or 't' not in B[j]: continue
            C = join.crossing(B[j], o, cut.SIZE, sets=('clean',))['clean']; G['k'].append(C['k'].astype(np.int32)); G['pa'].append(np.full(len(C['k']), j)); G['pb'].append(np.full(len(C['k']), i)); M.append((np.full(len(C['m']), j), np.full(len(C['m']), i), C['m'].astype(np.uint16)))
    T = [o['t']['clean'] if 't' in o else None for o in B]; n = np.array([len(t['size']) if t else 0 for t in T], np.int64); off = np.r_[0, np.cumsum(n)]
    if not off[-1]: return off, np.zeros(0, int), np.zeros(0)
    col = lambda x: np.concatenate([t[x] for t in T if t]); who = np.concatenate([np.full(len(t['xa']), i) for i, t in enumerate(T) if t]); xa, xb, xn = col('xa'), col('xb'), col('xn'); across = [np.concatenate(v) for v in zip(*M)]
    t = dict(b=np.arange(len(B)), n=n, size=col('size'), own=col('own'), pa=np.concatenate(G['pa'] or [np.zeros(0, int)]).astype(np.int64), pb=np.concatenate(G['pb'] or [np.zeros(0, int)]).astype(np.int64),
             k=np.concatenate(G['k'] or [np.zeros((0, 6), np.int32)]), more=lambda: iter([(who, xa, xb, xn, *across)]))
    r, _, _, area, _ = join.joined(t); return off, r, area


def patches_of(B, off, long_, cm2, box, um, shape, scan, line, say):
    """the grids of all blocks -> finished patches: kept joined pieces only, overlaps halved, cut at the box, the side to the inside found"""
    um2 = (um * 1e-4) ** 2; with_ = [o for o in B if 't' in o]; holds = {tuple(int(v) for v in o['lo']) for o in with_ if len(o['t']['clean']['size'])}
    kept = [(b, o, g) for b, o in enumerate(B) if 't' in o for g in range(len(o['grids'])) if cm2[long_[off[b] + o['gp'][g]]] >= LONG_LEAST]
    if not kept: return []
    side = None
    if line: side, _ = pieces.inside([o['grids'][g] for _, o, g in kept], source.centre_line(line))
    empty = seen_by(scan, box, say); top = 2 * shape[0] // 3 - int(np.ceil(80 / um)); O, ids = [], {}
    for n, (b, o, g) in enumerate(kept):
        P, lo, p = o['grids'][g], o['lo'], int(o['gp'][g]); there = np.array([tuple(int(v + (d - 1) * cut.STEP_BLOCK) for v, d in zip(lo, e)) in holds for e in np.ndindex(3, 3, 3)])
        X = P[..., ::-1].copy(); own = pieces.cut_off(P, lo, cut.SIZE, cut.STEP_BLOCK, there) & pieces.in_box(P, box) & pieces.squares(P[..., 0] > 0)
        for f, V in pieces.parts(own):
            if pieces.geometry(X, f)[0] * um2 < PATCH_LEAST: continue
            if X[V][:, 2].std() < 1.5 or empty(X[V]): continue                           # exactly at one height, or where the scan holds nothing: no papyrus
            d = pieces.patch(X, V, side is None or side[n] >= 0, um); l = int(long_[off[b] + p]); t = o['t']['clean']
            k = ids[b] = ids.get(b, -1) + 1; i = 'z%05d-y%05d-x%05d-%03d' % (*(int(v) for v in lo), k); gap = float(t['gap'][p])             # corner of the block, number inside it
            d.update(id=i, long_piece=l, long_cm2=float(cm2[l]), share_held=float(t['held'][p]), gap_vx=gap if gap > 0 else None, side_sure=0. if side is None else min(abs(float(side[n])), 1.), top_third=bool(d['bbox'][1][2] >= top), block=[int(v) for v in lo]); O.append(d)
    return O


def seen_by(scan, box, say):
    """the published scans are masked: outside the roll they hold nothing, and there the prediction now and then draws a surface.
    -> a function that says whether more than half of a patch's points lie where the scan is empty (looked up in the scan's fifth smaller picture)"""
    if not scan: return lambda p: False
    try:
        root, level = source.scan_level(scan); f = 2 ** (5 - level); z = source.Zarr(f'{root}/5'); lo = np.maximum(box[:, 0] // f - 2, 0); hi = np.minimum(box[:, 1] // f + 3, z.shape); F = z.box(lo, hi, mask=True)
    except (ValueError, OSError) as e: say(f'the scan could not be read ({e}): patches in empty places are not taken out'); return lambda p: False
    def empty(p): i = np.clip(np.floor(p[:, ::-1] / f).astype(int) - lo, 0, np.array(F.shape) - 1); return F[tuple(i.T)].mean() < .5
    return empty


def measured_scale(X):
    """grid points per voxel along the columns and the rows, from the points themselves (the middle distance of neighbours), as the organisers' renderer checks it"""
    V = X[..., 2] > 0; P = X.astype(np.float64); out = []
    for a, v in ((1, V[:, 1:] & V[:, :-1]), (0, V[1:] & V[:-1])): out.append(1 / float(np.median(np.linalg.norm(np.diff(P, axis=a), axis=2)[v])) if v.any() else 1 / pieces.STEP)
    return out


def write(out, name, patches, um, scan, licence):
    folder = os.path.join(out, 'patches'); os.makedirs(folder, exist_ok=True)
    for d in os.listdir(folder):                                                       # what an earlier run of this command left
        if d.endswith('.tifxyz'): shutil.rmtree(os.path.join(folder, d))
    for r in patches:
        X = r['g']; full = f'{name}-{r["id"]}'; meta = dict(type='seg', format='tifxyz', uuid=str(uuid.uuid5(uuid.NAMESPACE_OID, full)), name=full, scale=measured_scale(X), bbox=[[float(v) for v in r['bbox'][0]], [float(v) for v in r['bbox'][1]]], area_vx2=round(r['area_cm2'] / (um * 1e-4) ** 2, 1), area_cm2=round(r['area_cm2'], 6),
                                  scroll=name, scan=scan, voxel_um=round(um, 4), long_piece=r['long_piece'], long_cm2=round(r['long_cm2'], 4), share_held=round(r['share_held'], 3), gap_vx=None if r['gap_vx'] is None else round(r['gap_vx'], 2), side_sure=round(r['side_sure'], 3), top_third=r['top_third'], licence=licence)
        d = os.path.join(folder, f'{name}-{r["id"]}.tifxyz'); os.makedirs(d)
        for f, v in pieces.tifxyz(X, meta).items():
            with open(os.path.join(d, f), 'wb') as h: h.write(v)
    with open(os.path.join(out, 'pieces.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['name', 'area_cm2', 'long_piece', 'long_cm2', 'share_held', 'gap_vx', 'side_sure', 'top_third', 'block_z', 'block_y', 'block_x', 'z_min', 'z_max'])
        for r in sorted(patches, key=lambda r: -r['area_cm2']):
            w.writerow([f'{name}-{r["id"]}', f'{r["area_cm2"]:.5f}', r['long_piece'], f'{r["long_cm2"]:.5f}', f'{r["share_held"]:.3f}', '' if r['gap_vx'] is None else f'{r["gap_vx"]:.2f}', f'{r["side_sure"]:.3f}', int(r['top_third']), *r['block'], int(r['bbox'][0][2]), int(r['bbox'][1][2])])


def draw(out, name, array, scan, box, patches, say):
    mid = (box[0, 0] + box[0, 1]) // 2; zs = range(box[0, 0] + 8, box[0, 1] - 7, 16)
    z = max(zs, key=lambda z: (sum(r['area_cm2'] for r in patches if r['bbox'][0][2] < z < r['bbox'][1][2]), -abs(z - mid))) if len(zs) else mid
    lo, hi = (z, box[1, 0], box[2, 0]), (z + 1, box[1, 1], box[2, 1]); mask = array.box(lo, hi, mask=True)[0]; ct = None
    if scan:
        try: ct = source.Zarr('/'.join(map(str, source.scan_level(scan)))).box(lo, hi)[0]
        except (ValueError, OSError) as e: say(f'the scan could not be read ({e}): the picture shows the prediction only')
    picture(os.path.join(out, 'cross_section.png'), int(z), box, ct, mask, [(r['long_piece'], r['g']) for r in patches], f'{name}, z = {z}')


def run(name, box=None, out=None, um=None, scan=None, centre=None, pictures=True, say=print, keep_rim=False, jobs=1):
    t0 = time.time(); name, array, um, scan, line = resolve(name, um, scan, centre)
    if box is None:
        if name not in DEFAULT_BOX: raise SystemExit('give a box: --box z0:z1,y0:y1,x0:x1, or --whole')
        box = DEFAULT_BOX[name]
    whole = isinstance(box, str) and box == 'whole'
    if whole: box = [(0, n) for n in array.shape]
    box = np.array(box, int); box = np.stack([np.clip(box[:, 0], 0, array.shape), np.clip(box[:, 1], 0, array.shape)], 1)
    if (box[:, 1] <= box[:, 0]).any(): raise SystemExit(f'the box lies outside the array of shape {array.shape} (z y x)')
    out = out or os.path.join('out', f'{name}_whole' if whole else '%s_z%d-%d_y%d-%d_x%d-%d' % (name, *box.ravel())); os.makedirs(out, exist_ok=True)
    key = dict(version=__version__, surface=array.address, um=um); kf = os.path.join(out, 'blocks', 'source.json')
    if os.path.exists(kf):
        with open(kf, encoding='utf-8') as f:
            if json.load(f) != key: raise SystemExit(f'{out} holds blocks of another source: use another --out')
    todo = blocks(box, array.shape)
    if whole: every = len(todo); todo = with_sheet(array, todo); say(f'the whole scroll: {len(todo)} of {every} blocks hold sheet')
    say(f'{name}: {len(todo)} block(s), voxel {um} um, about {len(todo) * 512 ** 3 / 1e9:.1f} GB of voxels to stream; writing to {out}')
    os.makedirs(os.path.dirname(kf), exist_ok=True)
    with open(kf, 'w', encoding='utf-8') as f: json.dump(key, f)
    B = cut_all(array, um, todo, os.path.join(out, 'blocks'), say, jobs); cut_s = time.time() - t0; say(f'all blocks cut after {cut_s:.0f} s; joining')
    off, long_, cm2 = join_all(B); P = patches_of(B, off, long_, cm2, box, um, array.shape, scan, line, say)
    P, wrapping = (P, dict(checked=False, why='--keep-rim')) if keep_rim else rim.take_out(P, array.address, scan, box, say)
    P, stretched = stretch.take_out(P, say)
    known = source.scrolls().get(name); licence = 'CC BY-NC 4.0; cut from the surface prediction m7, Vesuvius Challenge (Angelotti et al.)' if known else f'as the licence of the source: {array.address}'
    linked = ties.write(os.path.join(out, 'same_windings.json'), P)
    write(out, name, P, um, '/'.join(map(str, source.scan_level(scan))) if scan else None, licence)
    if pictures: draw(out, name, array, scan, box, P, say)
    S = dict(source=name, surface=array.address, box_zyx=box.tolist(), voxel_um=um, blocks=len(B), patches=len(P), joined_pieces=len({r['long_piece'] for r in P}), same_winding_collections=linked, cm2=round(sum(r['area_cm2'] for r in P), 4), sheet_seen_in_the_blocks_cm2=round(sum(o['found'] for o in B), 3), side_from_centre_line=bool(line), outer_rim=wrapping, stretched=stretched, seconds_until_cut=round(cut_s, 1), seconds=round(time.time() - t0, 1), peak_memory_mb=peak(), version=__version__)
    with open(os.path.join(out, 'summary.json'), 'w', encoding='utf-8') as f: json.dump(S, f, indent=1)
    say(f'{S["patches"]} patches on {S["joined_pieces"]} joined pieces, {S["cm2"]} cm2, in {S["seconds"]:.0f} s, at most {S["peak_memory_mb"]} MB of memory -> {out}')
    return S
