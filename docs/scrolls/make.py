"""One picture a scroll: a slice at half the height of its pieces, the scan in grey, every joined piece in one colour, as a rule another than its neighbours.

    python docs/scrolls/make.py pieces out                 all packs of the folder; writes out/PHerc....jpg and out/gallery.json
    python docs/scrolls/make.py pieces out PHerc1218       this scroll only (--noscan: the pieces alone, no download)
    python docs/scrolls/make.py --small docs/scrolls       the small pictures, 360 points wide, from the large ones

Needs pyarrow, opencv-python, zarr 2 and s3fs besides this package; the slices of the scans are read from the open bucket."""
import os, sys
if '--small' in sys.argv:
    from PIL import Image
    D = sys.argv[-1]; os.makedirs(D + '/small', exist_ok=True)
    for f in sorted(os.listdir(D)):
        if f.endswith('.jpg'): i = Image.open(f'{D}/{f}'); i.resize((360, round(360 * i.height / i.width)), Image.LANCZOS).save(f'{D}/small/{f}', quality=80)
    sys.exit()
import sys, os, json, glob, time, numpy as np, pyarrow.parquet as pq, cv2
from multiprocessing import Pool
PAL = np.array([(230, 70, 60), (60, 160, 240), (70, 200, 90), (250, 200, 50), (190, 90, 220), (250, 140, 40), (60, 210, 210), (240, 110, 170), (150, 210, 50), (120, 120, 250)], np.uint8)[:, ::-1]
def crossing(X, Z):
    best = None
    for G in (X, X.transpose(1, 0, 2)):
        ok = G[..., 2] > 0; a, b = G[:-1], G[1:]; m = ok[:-1] & ok[1:] & ((a[..., 2] - Z) * (b[..., 2] - Z) <= 0) & (a[..., 2] != b[..., 2]); t = np.where(m, (Z - a[..., 2]) / np.where(m, b[..., 2] - a[..., 2], 1), 0)[..., None]; P = a + t * (b - a); k = m.any(0); i = m.argmax(0); q = P[i, np.arange(P.shape[1])][:, :2]; q[~k] = np.nan
        if best is None or k.sum() > best[0]: best = (k.sum(), q)
    return best[1]
def scan_slice(url, Z, up):
    import zarr, s3fs
    b, lv = url.rstrip('/').rsplit('/', 1); s = s3fs.S3FileSystem(anon=True, client_kwargs=dict(region_name='us-east-1')); g = zarr.open(s3fs.S3Map(b.split('amazonaws.com/')[0].split('//')[1].split('.')[0] + '/' + b.split('amazonaws.com/')[1], s3=s), 'r'); a = g[str(int(lv) + up)]; q = np.asarray(a[min(int(Z / 2 ** up), a.shape[0] - 1)]); v = q[q > 0]; lo, hi = np.percentile(v, [1, 99.7]) if len(v) else (0, 1); return np.clip((q.astype(np.float32) - lo) / (hi - lo), 0, 1) * (q > 0)
def one(a):
    p, out, scan = a; T0 = time.time(); P = pq.ParquetFile(p, memory_map=True); m = {k.decode(): v.decode() for k, v in P.schema_arrow.metadata.items() if len(k) < 20}; S = m['scroll']; zz = pq.read_table(p, columns=['z_min', 'z_max', 'area_cm2']); lo, hi = np.array(zz['z_min']), np.array(zz['z_max']); Z = float(np.rint((lo.min() + hi.max()) / 2 / 4) * 4 + 2); L = {}; start = 0; n = 0
    for g in range(P.num_row_groups):
        r = P.metadata.row_group(g).num_rows; k = np.flatnonzero((lo[start:start + r] < Z) & (hi[start:start + r] > Z)); start += r
        if not len(k): continue
        t = P.read_row_group(g, columns=['long_piece', 'rows', 'columns', 'x', 'y', 'z']).take(k)
        for j in range(len(k)):
            X = np.stack([np.array(t[c][j].values, np.float32) for c in 'xyz'], -1).reshape(t['rows'][j].as_py(), t['columns'][j].as_py(), 3); q = crossing(X, Z)
            if np.isfinite(q[:, 0]).sum() > 1: L.setdefault(t['long_piece'][j].as_py(), []).append(q); n += 1
    up = 2; F = 2 ** up; A = np.concatenate([q[np.isfinite(q[:, 0])] for l in L.values() for q in l]); size = (A.max(0) / F + 60).astype(int); B = scan_slice(m['scan'], Z, up) if scan else np.zeros((size[1], size[0]), np.float32); x0, y0 = np.maximum((A.min(0) / F - 40).astype(int), 0); x1, y1 = np.minimum((A.max(0) / F + 40).astype(int), [B.shape[1], B.shape[0]]); B = B[y0:y1, x0:x1]; K = 2 if max(B.shape) < 1500 else 1; J = cv2.resize((B ** .8 * 150).astype(np.uint8), None, fx=K, fy=K, interpolation=cv2.INTER_CUBIC); J = cv2.cvtColor(J, cv2.COLOR_GRAY2BGR); near = np.zeros((*J.shape[:2], len(PAL)), bool); length = 0.; to = lambda q: ((q / F - [x0, y0]) * K)
    size_of = {l: sum(np.nansum(np.where((d := np.hypot(*np.diff(q, axis=0).T)) < 60, d, 0)) for q in v) for l, v in L.items()}; rng = np.random.default_rng(0)
    for l in sorted(L, key=lambda l: -size_of[l]):
        Q = [to(q) for q in L[l]]; at = np.concatenate([q[np.isfinite(q[:, 0])] for q in Q]).astype(int); at = np.clip(at, 0, [J.shape[1] - 1, J.shape[0] - 1]); used = near[at[:, 1], at[:, 0]].mean(0) + rng.random(len(PAL)) * .02; c = int(used.argmin()); mask = np.zeros(J.shape[:2], np.uint8)
        x_, y_ = at.min(0) - 20; X_, Y_ = at.max(0) + 20; x_, y_ = max(x_, 0), max(y_, 0); sub = np.zeros((Y_ - y_, X_ - x_), np.uint8)
        for q in Q:
            for i in range(len(q) - 1):
                if np.isfinite(q[i, 0]) and np.isfinite(q[i + 1, 0]) and np.hypot(*(q[i + 1] - q[i])) < 60 * K / F: cv2.line(J, tuple(map(int, np.rint(q[i] * 16))), tuple(map(int, np.rint(q[i + 1] * 16))), PAL[c].tolist(), 2 * K, cv2.LINE_AA, 4); cv2.line(sub, tuple(map(int, q[i] - [x_, y_])), tuple(map(int, q[i + 1] - [x_, y_])), 1, 14 * K)
        w = near[y_:Y_, x_:X_, c]; w |= sub[:w.shape[0], :w.shape[1]] > 0; length += size_of[l]
    big = 1600 / max(J.shape[:2]); J = cv2.resize(J, None, fx=big, fy=big, interpolation=cv2.INTER_AREA) if big < 1 else J; cv2.imwrite(f'{out}/{S}.jpg', J, [cv2.IMWRITE_JPEG_QUALITY, 82]); r = dict(scroll=S, slice=int(Z), joined_pieces=len(L), patches=n, sheet_cm=round(float(length) * float(m['voxel_um']) / 1e4, 1), cm2=round(float(np.array(zz['area_cm2']).sum()), 1), width_mm=round((x1 - x0) * F * float(m['voxel_um']) / 1e3, 1), px=list(J.shape[:2]), seconds=round(time.time() - T0)); print(json.dumps(r), flush=True); return r
if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if x != '--noscan']; os.makedirs(a[1], exist_ok=True); F_ = sorted(glob.glob(a[0] + '/**/PHerc*.parquet', recursive=True), key=os.path.getsize); F_ = [f for f in F_ if len(a) < 3 or os.path.basename(f)[:-8] in a[2:]]; scan = '--noscan' not in sys.argv
    if len(F_) < 3: R = [one((f, a[1], scan)) for f in F_]
    else:
        R = []
        with Pool(4) as pool:
            for f, r in [(f, pool.apply_async(one, ((f, a[1], scan),))) for f in F_]:
                try: R.append(r.get(3600))
                except Exception as e: print('FAILED', f, repr(e)[:500], flush=True)
    json.dump(R, open(a[1] + '/gallery.json', 'w'), indent=1); print('FINISHED', len(R))
