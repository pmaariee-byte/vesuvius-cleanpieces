"""A downloaded pack -> the same pieces in the frame of the new volume of 23 December 2026.

    python packs/carry.py --list                                   which volume every pack lies in, and which have a map to a new one
    python packs/carry.py pieces/PHerc1218.parquet --try           5,000 points there and back, nothing is written
    python packs/carry.py pieces/PHerc1218.parquet --out carried   writes carried/PHerc1218.parquet

The maps are not mine. They are publicly available, under the MIT licence (its text and its copyright line: maps.LICENSE beside this file; the address: frames.json).
Fetched is the fine_map.json of the pack's own volume, at one fixed commit, 120 kB, and checked against the sum in frames.json. The class Fine reads that file as their own program does.

In the carried pack x, y, z, their bounds, the normals, scale, gap_vx, scan and voxel_um are those of the new volume. The names, block_z, block_y, block_x
and the areas stay as they were measured in the old one. A point that would lie outside of the new volume is left out (-1). Points are rounded to a sixteenth of a voxel. Needs pyarrow besides this package."""
import argparse, hashlib, json, os, sys, tempfile

import numpy as np
from scipy.spatial.distance import cdist

HERE = os.path.dirname(os.path.abspath(__file__))


def frames():
    with open(os.path.join(HERE, 'frames.json'), encoding='utf-8') as f: return json.load(f)


def hats(at, n):
    """weights for reading a table of n values between 0 and 1, straight in between"""
    at = np.clip(at, 0, 1) * (n - 1); low = np.minimum(at.astype(int), n - 2); W = np.zeros((len(at), n)); i = np.arange(len(at)); W[i, low] = 1 - (at - low); W[i, low + 1] = at - low; return W


def pairs(a, b): return (a[:, :, None] * b[:, None, :]).reshape(len(a), -1)


class Fine:
    """A fine_map.json: new = matrix x old + a smooth bend + what the old reconstruction did to a slice (rings: by the distance from the axis; helix: along the
    screw line of the scan; step: slices are missing at one height). Points are z y x in voxels of the full volumes."""
    def __init__(self, data):
        if data.get('form') != 'framemaps-fine/1': raise SystemExit('not a map file of the form framemaps-fine/1')
        m, b = np.array(data['matrix_xyz'], float), data['bend_zyx']; self.old, self.new = str(data['from_volume_id']), str(data['to_volume_id']); self.M, self.t = m[::-1, 2::-1], m[::-1, 3]
        self.centre, self.size, self.terms = np.array(b['centre'], float), float(b['scale']), b['terms']; self.at, self.pull = (np.array(b['points'], float) - self.centre) / self.size, np.array(b['weights'], float)
        self.up, self.flat = np.array(b['height'], float), np.array(b['plane_x'], float) + 1j * np.array(b['plane_y'], float)

    def columns(self, p):
        """what the numbers `height` and `plane` of the file are multiplied with; a shift within the slice is x + iy"""
        one = np.column_stack([np.ones(len(p)), (p - self.centre) / self.size]); up, flat = [one], [one]
        for t in self.terms:
            if t['kind'] == 'step': s = (p[:, :1] > t['height']).astype(float); up.append(s); flat.append(s); continue
            w = p[:, 2] - t['axis_yx'][1] + 1j * (p[:, 1] - t['axis_yx'][0]); r = np.abs(w); out = (w / np.maximum(r, 1e-6))[:, None]; r = r / t['radius']
            if t['kind'] == 'rings': h = hats(r, 12); up += [h, h[:, 1:] * out.real, h[:, 1:] * out.imag]; flat += [h, h[:, 1:] * out, h[:, 1:] * out.conj()]
            elif t['kind'] == 'helix':
                z = p[:, :1]; at = np.mod(np.angle(out[:, 0]) / (2 * np.pi) - np.clip(z[:, 0], t['low'], t['high']) / t['pitch'] - t['jump'], 1.); h, q = hats(at, 12), hats(r, 5)
                up += [hats(at, 24), np.minimum(z - t['low'], 0) / 1000, np.maximum(z - t['high'], 0) / 1000, pairs(h, q)]; flat.append(pairs(h, q[:, 1:]) * out)
            else: raise SystemExit(f'a map with a part this program does not know: {t["kind"]}')
        return np.hstack(up), np.hstack(flat)

    def there(self, p):
        """old -> new"""
        p = np.asarray(p, float); out = np.empty(p.shape)
        for a in range(0, len(p), 20000):
            q = p[a:a + 20000]; up, flat = self.columns(q); s = flat @ self.flat
            out[a:a + 20000] = q @ self.M.T + self.t + np.column_stack([up @ self.up, s.imag, s.real]) - cdist((q - self.centre) / self.size, self.at) @ self.pull
        return out

    def back(self, q, rounds=8):
        """new -> old, by correcting a first guess with the way there. Beside a jump of the screw or a missing slice no place, or two, may lead to q: there it can be off by the jump."""
        q = np.asarray(q, float); L = np.linalg.inv(self.M).T; p = (q - self.t) @ L; left = np.arange(len(q))
        for _ in range(rounds):
            d = (self.there(p[left]) - q[left]) @ L; p[left] -= d; left = left[np.abs(d).max(1) > 1e-6]
            if not len(left): break
        return p


def full(p, level): return p * 2 ** level + (2 ** level - 1) / 2          # a pack cut on level 2 of a scan counts every 4th voxel: its voxel q is the middle of 4q to 4q + 3


def row_of(pack):
    """the pack's row in frames.json; ends if its volume is another one or if there is no map"""
    from cleanpieces import packs
    H = packs.head(pack); F = frames(); r = next((r for r in F['packs'] if r['scroll'] == H['scroll']), None); scan = H['scan'].rstrip('/').split('/')[-2:]
    if 'carried' in H: raise SystemExit(f'{pack} has been carried already: {H["carried"]}')
    if not r or not scan[0].startswith(r['volume']) or int(scan[1]) != r['level']: raise SystemExit(f'{pack} lies in {H["scan"]}; frames.json knows no such pack')
    if not r['new_volume']: raise SystemExit(f'{r["scroll"]} lies in volume {r["volume"]}; there is no map to a newer one in frames.json')
    return r, F


def head(pack):
    from cleanpieces import packs
    return packs.head(pack)


def place(pack, out=None):
    """the folder a map is kept in: beside the pack, or where nothing can be written there, the folder of --out, or the one for temporary files"""
    beside = os.path.dirname(os.path.abspath(pack))
    try:
        with tempfile.TemporaryFile(dir=beside): return beside
    except OSError: return out or tempfile.gettempdir()


def map_of(r, F, folder, path=None):
    """the map of this row: the file given, the one fetched before, or a new download"""
    import urllib.request
    path = path or os.path.join(folder, f'{r["scroll"]}_{r["volume"]}-{r["new_volume"]}_fine_map.json')
    if not os.path.exists(path):
        with urllib.request.urlopen(F['maps_from'] + r['map'], timeout=60) as f: b = f.read()
        if hashlib.sha256(b).hexdigest() != r['sha256']: raise SystemExit('the map that came is not the one frames.json names')
        with open(path, 'wb') as f: f.write(b)
        print(f'fetched {path} from {F["project"]} ({F["licence"]})')
    with open(path, encoding='utf-8') as f: fine = Fine(json.load(f))
    if (fine.old, fine.new) != (r['volume'], r['new_volume']): raise SystemExit(f'{path} leads from {fine.old} to {fine.new}, not from {r["volume"]} to {r["new_volume"]}')
    return fine


def carry_rows(T, fine, level, shape):
    """one table of patches -> the same table in the new frame, and how many points fell out of the new volume"""
    import pyarrow as pa
    P, N = [np.stack([T[k].combine_chunks().flatten().to_numpy(zero_copy_only=False) for k in ks], -1).astype(float) for ks in (('z', 'y', 'x'), ('nz', 'ny', 'nx'))]; ok = P[:, 0] > 0
    new = np.full(P.shape, -1.); new[ok] = fine.there(full(P[ok], level)); lost = ok & ((new < 0) | (new > np.array(shape) - 1)).any(1); new[lost] = -1; ok &= ~lost
    N = N @ np.linalg.inv(fine.M); N = np.where(ok[:, None], N / np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None], 0); times = 2 ** level * abs(np.linalg.det(fine.M)) ** (1 / 3)
    ends = np.r_[0, np.cumsum(T['rows'].to_numpy().astype(np.int64) * T['columns'].to_numpy())]; assert ends[-1] == len(P); put = {}; new, N = [(np.round(v * k) / k).astype(np.float32) for v, k in ((new, 16), (N, 1024))]          # finer steps would only make the file larger: the packs have eighths of a voxel
    far = np.where(ok[:, None], new, np.inf), np.where(ok[:, None], new, -np.inf); low, high = np.minimum.reduceat(far[0], ends[:-1]), np.maximum.reduceat(far[1], ends[:-1]); low[~np.isfinite(low)] = high[~np.isfinite(high)] = -1
    for i, k in enumerate('zyx'): put.update({k: pa.ListArray.from_arrays(ends.astype(np.int32), new[:, i]), 'n' + k: pa.ListArray.from_arrays(ends.astype(np.int32), N[:, i]), k + '_min': low[:, i], k + '_max': high[:, i]})
    put['gap_vx'] = T['gap_vx'].to_numpy() * times; put['scale'] = [[v / times for v in s] for s in T['scale'].to_pylist()]
    for k, v in put.items():
        if k in T.column_names: j = T.column_names.index(k); T = T.set_column(j, T.schema.field(j), v.cast(T.schema.field(j).type) if isinstance(v, pa.Array) else pa.array(v, T.schema.field(j).type))
    return T, int(lost.sum())


def carry(pack, out, path=None):
    """writes the carried pack -> its address"""
    import pyarrow.parquet as pq
    r, F = row_of(pack); to = os.path.join(out, os.path.basename(pack))
    if os.path.exists(to): raise SystemExit(f'{to} is there already')
    os.makedirs(out, exist_ok=True); fine = map_of(r, F, place(pack, out), path); P = pq.ParquetFile(pack); H = dict(P.schema_arrow.metadata); H.pop(b'ARROW:schema', None); lost = 0
    H.update({b'scan': r['new_scan'].encode(), b'voxel_um': str(r['new_voxel_um']).encode(), b'carried': (f'from volume {r["volume"]} to volume {r["new_volume"]} with {r["map"]} of {F["project"]} ({F["licence"]}); the name, '
              'block_z, block_y, block_x, area_cm2 and long_cm2 are those of the old volume, and so is the surface prediction named here').encode()})
    M = P.metadata.row_group(0); split = [p for p in (M.column(i).path_in_schema for i in range(M.num_columns)) if p.split('.')[0] in ('x', 'y', 'z', 'nx', 'ny', 'nz')]          # stored byte by byte, as in my packs: a third of the size
    with pq.ParquetWriter(to + '.part', P.schema_arrow.with_metadata(H), compression='zstd', compression_level=9, use_dictionary=False, use_byte_stream_split=split) as W:
        for g in range(P.num_row_groups): T, n = carry_rows(P.read_row_group(g), fine, r['level'], r['new_shape']); lost += n; W.write_table(T.replace_schema_metadata(H), row_group_size=len(T)); print(f'part {g + 1} of {P.num_row_groups}', end='\r', flush=True)
    os.replace(to + '.part', to); print(f'{to}: {P.metadata.num_rows:,} patches in volume {r["new_volume"]}, voxel {r["new_voxel_um"]} um' + (f'; {lost:,} points lie outside of it and are left out' if lost else '')); return to


def there_and_back(pack, path=None, n=5000):
    """some points of the pack, evenly over the file -> (points in the old volume, in the new one, back again), all z y x in full voxels"""
    import pyarrow.parquet as pq
    r, F = row_of(pack); fine = map_of(r, F, place(pack), path); P = pq.ParquetFile(pack); G = np.unique(np.linspace(0, P.num_row_groups - 1, 10).round().astype(int)); A = []
    for g in G: T = P.read_row_group(int(g), columns=['z', 'y', 'x']); p = np.stack([T[k].combine_chunks().flatten().to_numpy(zero_copy_only=False) for k in 'zyx'], -1); p = p[p[:, 0] > 0]; A.append(p[np.unique(np.linspace(0, len(p) - 1, -(-n // len(G))).astype(int))])
    p = full(np.concatenate(A).astype(float), r['level']); q = fine.there(p); return p, q, fine.back(q), r


def main(argv=None):
    A = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A.add_argument('pack', nargs='?'); A.add_argument('--out', help='folder for the carried pack'); A.add_argument('--try', dest='trial', action='store_true', help='5,000 points there and back')
    A.add_argument('--map', help='a fine_map.json you have already; default: fetched once and kept beside the pack, or in the folder of --out where nothing can be written beside it'); A.add_argument('--list', action='store_true'); a = A.parse_args(argv)
    if a.list:
        for r in frames()['packs']: print(f'{r["scroll"]:12} {r["volume"]}{", every 4th voxel" if r["level"] == 2 else ""}' + (f' -> {r["new_volume"]}, map of grade {r["grade"]}' if r['new_volume'] else ''))
        return 0
    if not a.pack or a.trial == bool(a.out): A.error('give a pack and one of --out and --try, or --list')
    if a.out: carry(a.pack, a.out, a.map); return 0
    p, q, b, r = there_and_back(a.pack, a.map); d = np.linalg.norm(b - p, axis=1); s = np.linalg.norm(q - p, axis=1)
    print(f'{len(p):,} points of {r["scroll"]}, volume {r["volume"]} -> {r["new_volume"]} and back: ' + ('' if r['level'] else f'the new place is {np.median(s):.1f} voxels from the old one in the middle, {s.max():.1f} at most; ')
          + f'after the way back the largest difference is {d.max():.6f} voxels, {int((d > .001).sum())} points are off by more than 0.001'); return 0


if __name__ == '__main__': sys.exit(main())
