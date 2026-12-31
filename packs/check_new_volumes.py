"""Does a carried pack lie on the same papyrus in the new volume? The scan itself is asked, in both volumes.

    python packs/check_new_volumes.py pieces/PHerc1218.parquet                                    the places packs/carry.py works out
    python packs/check_new_volumes.py pieces/PHerc1218.parquet --carried carried/PHerc1218.parquet    the places in a finished carried pack

Up to --patches patches, drawn by lot from 12 parts of the file, the same number from each (over 0.03 cm2, none that reaches into the highest third; a part that lies whole in the highest third gives none, so about a third fewer are drawn than asked for; --lot draws others). At each the scan is read along the normal, from 240 um on one side to 240 um on
the other, over a spot of up to 0.35 mm around one point, as one line of brightness: in the old volume, in the new one at the carried place, and in the new one at the old numbers taken as they are
(where the size of a voxel differs, in the same millimetres). Told are the correlations of the lines within 150 um, and how far the new line has to be moved to fit the old one best. Places where the old or the new volume shows nothing at all, or does not reach
(they are cut out along different masks), are counted by themselves and are in none of the other figures; so are patches with too few points. For every patch below 0.5 the row in --out has its place and how much of the compared part is empty (0) in either volume.

The volumes are the organisers' own, read from their open bucket; the maps are not mine (see carry.py). Four to six minutes a pack.
Needs pip install pyarrow "vc-delta3d[zarr]" s3fs aiohttp besides this package, and Python 3.12 or newer for the first of them."""
import argparse, importlib.util, json, os, sys, time

import numpy as np
from scipy.ndimage import map_coordinates

HERE = os.path.dirname(os.path.abspath(__file__)); spec = importlib.util.spec_from_file_location('carry', os.path.join(HERE, 'carry.py')); C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)
OFF = np.arange(-240, 241, 8.); NEAR = np.abs(OFF) <= 150          # um along the normal; the part that is compared


def volume(address):
    """the finest picture of a volume in the open bucket"""
    import vc_delta3d, zarr          # the new volumes are packed with the first one
    try: import vc_delta3d.zarr
    except ImportError: pass
    bucket, path = address.rstrip('/').split('://')[1].split('/', 1); return zarr.open(f's3://{bucket.split(".")[0]}/{path.rsplit("/", 1)[0]}', mode='r', storage_options=dict(anon=True, client_kwargs=dict(region_name='us-east-1')))['0']


def line(A, p, n, um):
    """mean brightness along the normals n through the points p (z y x, voxels of `um`), or None if the spot does not lie in A"""
    q = p[:, None] + n[:, None] * (OFF / um)[None, :, None]; low, high = np.maximum(np.floor(q.min((0, 1))).astype(int) - 1, 0), np.minimum(np.ceil(q.max((0, 1))).astype(int) + 2, A.shape)
    if (high - low < 4).any() or (high - low > 420).any(): return None
    for again in range(4):
        try: B = np.asarray(A[tuple(slice(a, b) for a, b in zip(low, high))]).astype(np.float32); break
        except Exception:
            if again == 3: raise
            time.sleep(3)
    return map_coordinates(B, (q - low).reshape(-1, 3).T, order=1, mode='nearest').reshape(q.shape[:2]).mean(0)


def alike(a, b): a, b = a - a.mean(), b - b.mean(); return float((a * b).sum() / max(np.sqrt((a * a).sum() * (b * b).sum()), 1e-9))


def compare(old, new, p, n, q, m, um_old, um_new):
    """one spot: points p and normals n in the old volume, q and m in the new one -> alike at the carried place, alike at the old numbers (nan where the new volume does not reach there), the best shift in um; 'old' where the old volume shows nothing, 'new' where only the new one shows nothing: both are cut out along a mask"""
    a, b, c = line(old, p, n, um_old), line(new, q, m, um_new), line(new, p * um_old / um_new, n, um_new)
    if a is None or a.std() < 1: return 'old'
    if b is None or b.std() < 1: return 'new'
    return alike(a[NEAR], b[NEAR]), np.nan if c is None else alike(a[NEAR], c[NEAR]), max((alike(a[NEAR], np.interp(OFF[NEAR] + d, OFF, b)), -abs(d), d) for d in np.arange(-88, 89, 2.))[2]


def nothing(A, p, n, um):
    """share of the compared part of a spot where the volume is 0, that is cut away"""
    q = np.rint(p[:, None] + n[:, None] * (OFF[NEAR] / um)[None, :, None]).astype(int).reshape(-1, 3); low = np.maximum(q.min(0), 0); B = np.asarray(A[tuple(slice(a, b + 1) for a, b in zip(low, q.max(0)))]); k = ((q >= low) & (q - low < B.shape)).all(1)
    return round(1 - float((B[tuple((q[k] - low).T)] > 0).sum()) / len(q), 3)


def check(pack, carried=None, path=None, patches=60, old=None, new=None, lot=5):
    """-> one row for docs/new_volumes.json"""
    import pyarrow.parquet as pq
    r, F = C.row_of(pack); P = pq.ParquetFile(pack); rng = np.random.default_rng(lot); found, weak, drawn = [], [], 0; um_new = r['new_voxel_um']; um_old = r['voxel_um'] / 2 ** r['level']; new = volume(r['new_scan']) if new is None else new; old = volume(C.head(pack)['scan']) if old is None else old
    keys = ['x', 'y', 'z', 'nx', 'ny', 'nz']; grid = lambda T, i: [np.stack([np.array(T[k][i].as_py(), float) for k in ks], -1) for ks in (('z', 'y', 'x'), ('nz', 'ny', 'nx'))]
    if carried:
        Q = pq.ParquetFile(carried); H = C.head(carried)
        if H['scan'] != r['new_scan'] or Q.metadata.num_rows != P.metadata.num_rows or Q.num_row_groups != P.num_row_groups: raise SystemExit(f'{carried} is not {pack}, carried')
    else: fine = C.map_of(r, F, C.place(pack), path); turn = np.linalg.inv(fine.M)
    for g in np.unique(np.linspace(0, P.num_row_groups - 1, 12).round().astype(int)):
        T = P.read_row_group(int(g), columns=keys + ['name', 'top_third', 'area_cm2']); U = Q.read_row_group(int(g), columns=keys + ['name']) if carried else None; ok = np.flatnonzero(~np.array(T['top_third'].to_pylist(), bool) & (T['area_cm2'].to_numpy() > .03))
        for i in map(int, rng.permutation(ok)[:patches // min(12, P.num_row_groups) + 1]):
            drawn += 1; p, n = grid(T, i); k = (p[:, 0] > 0) & (np.linalg.norm(n, axis=1) > .5)
            if carried:
                q, m = grid(U, i)
                if T['name'][i] != U['name'][i] or len(q) != len(p): raise SystemExit(f'{T["name"][i]} is not the same patch in {carried}')
                k &= q[:, 0] > 0; q, m = q[k], m[k]
            p, n = p[k], n[k]
            if len(p) < 9: continue
            k = np.flatnonzero(np.linalg.norm(p - p[rng.integers(len(p))], axis=1) * r['voxel_um'] < 350)[:80]; p, n = C.full(p[k], r['level']), n[k]
            if len(p) < 6: continue
            if carried: q, m = q[k], m[k]
            else: q = fine.there(p); m = n @ turn; m /= np.linalg.norm(m, axis=1, keepdims=True)
            s = compare(old, new, p, n, q, m, um_old, um_new); found.append(s)
            if not isinstance(s, str) and s[0] < .5: weak.append(dict(name=str(T['name'][i]), old_zyx=[round(float(v)) for v in p.mean(0)], new_zyx=[round(float(v)) for v in q.mean(0)], alike=round(s[0], 3), shift_um=round(s[2], 1), nothing_old=nothing(old, p, n, um_old), nothing_new=nothing(new, q, m, um_new)))
    none = {k: found.count(k) for k in ('old', 'new')}; small = drawn - len(found); found = [s for s in found if not isinstance(s, str)]
    if not found: raise SystemExit(f'{pack}: no patch could be read in both volumes')
    a, b, d = np.array(found).T; two = lambda v, f=np.nanmedian: round(float(f(v)), 3)
    return dict(scroll=r['scroll'], lot=lot, drawn=drawn, patches=len(found), too_few_points=small, empty_in_the_old_volume=none['old'], empty_in_the_new_volume=none['new'], alike_carried=two(a), alike_old_numbers=two(b), least_alike_carried=two(a, np.min), shift_um_median=round(float(np.median(np.abs(d))), 1), within_2_voxels=round(100 * float((np.abs(d) <= 2 * um_new).mean()), 1), voxel_um=um_new, below_half=weak)


def main(argv=None):
    A = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A.add_argument('pack'); A.add_argument('--carried', help='the same pack, carried: its places are read instead of worked out'); A.add_argument('--map', help='a fine_map.json you have already')
    A.add_argument('--patches', type=int, default=60, help='up to so many patches'); A.add_argument('--lot', type=int, default=5, help='the number the lot starts from'); A.add_argument('--out', help='a json file for the row'); a = A.parse_args(argv); r = check(a.pack, a.carried, a.map, a.patches, lot=a.lot)
    print(f'{r["scroll"]}, {r["patches"]} of {r["drawn"]} patches drawn: the two volumes are alike to {r["alike_carried"]} at the carried places (middle value; the lowest is {r["least_alike_carried"]}) and to {r["alike_old_numbers"]} at the old numbers taken as they are; the best fit lies {r["shift_um_median"]} um away, within two voxels on {r["within_2_voxels"]} %; at {r["empty_in_the_new_volume"]} more the new volume shows nothing, at {r["empty_in_the_old_volume"]} the old one')
    for w in r['below_half']: print(f'  below 0.5: {w["name"]}, {w["alike"]}, best fit {w["shift_um"]} um away; empty there: {100 * w["nothing_old"]:.0f} % in the old volume, {100 * w["nothing_new"]:.0f} % in the new one')
    if a.out:
        with open(a.out, 'w', encoding='utf-8', newline='\n') as f: json.dump(r, f)
    return 0


if __name__ == '__main__': sys.exit(main())
