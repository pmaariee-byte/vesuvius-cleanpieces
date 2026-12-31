"""The error rates on made-up test sheets and a made-up pack, no network: a piece that keeps to its sheet, one that slips to the next sheet half way, one that lies between two sheets."""
import importlib.util, json, os

import numpy as np
import pytest
from scipy.spatial.distance import cdist

pa = pytest.importorskip('pyarrow'); pq = pytest.importorskip('pyarrow.parquet')
spec = importlib.util.spec_from_file_location('errors', os.path.join(os.path.dirname(__file__), '..', 'packs', 'errors.py')); errors = importlib.util.module_from_spec(spec); spec.loader.exec_module(errors)
UM = 10.                                                                                              # so 1 mm is 100 voxels


def grid(y, z=0, side=450, step=10.):
    """a flat sheet of side x side voxels at height y -> grid (rows, columns, 3), z y x"""
    r, c = np.mgrid[:int(side / step), :int(side / step)] * step; return np.stack([r + 1000. + z, np.full(r.shape, float(y)), c + 1000.], -1)


def slipped(z):
    """a piece that lies on the sheet at y = 500 up to x = 1220 and 30 voxels beside it from there on"""
    g = grid(500, z); g[..., 1] += np.where(g[..., 2] >= 1220, 30., 0.); return g


def sheets(*z):
    out = []
    for i, dz in enumerate(z): v = grid(500, dz); N = errors.normals(v, np.ones(v.shape[:2], bool)); out.append((i, v.reshape(-1, 3), N.reshape(-1, 3)))
    return out


def test_right_slipped_and_silent():
    good, bad, between = grid(502), slipped(0), grid(507.5); X = lambda *g: np.concatenate([v.reshape(-1, 3) for v in g]).astype(np.float32); L = lambda *g: np.repeat(np.arange(len(g)), [v[..., 0].size for v in g])
    r = errors.measure(X(good), L(good), sheets(0), UM); assert r['1-2 mm']['off'] == r['3-4 mm']['off'] == 0 and r['1-2 mm']['pairs_on_one_piece'] == 100
    r = errors.measure(X(between), L(between), sheets(0), UM); assert r['1-2 mm']['sheets_that_answer'] == 0                    # 7.5 voxels from the sheet: neither on it nor beside it
    r = errors.measure(X(bad), L(bad), sheets(0), UM); V = bad.reshape(-1, 3)
    d = cdist(V[:, ::2], V[:, ::2]) / 100.; on = V[:, 1] == 500.
    for k, (lo, hi) in (('1-2 mm', (1, 2)), ('3-4 mm', (3, 4))): m = (d >= lo) & (d < hi) & on[:, None]; assert abs(r[k]['off'] - 100 * m[:, ~on].sum() / m.sum()) < 4          # every pair counted, against the draw
    assert r['3-4 mm']['off'] > r['1-2 mm']['off'] > 10


def test_the_command(tmp_path, capsys):
    """a pack and files of test sheets in the makers' layout -> the rates, the sheets above the highest third and on another scan left out"""
    def table(rows): return pa.table(dict(scroll=[r[0] for r in rows], scan=[r[1] for r in rows], **{c: pa.array([np.repeat(np.repeat(r[2][..., i], 4, 0), 4, 1).tolist() for r in rows], pa.list_(pa.list_(pa.float32()))) for i, c in enumerate('zyx')}))
    here, other = 'PHercX/1234-scan.zarr/0', 'PHercX/999-old.zarr/0'
    pq.write_table(table([('PHercX', here, grid(500)), ('PHercY', here, grid(100))]), tmp_path / 'part-00000.parquet', row_group_size=1); pq.write_table(table([('PHercX', here, grid(500, 2000)), ('PHercX', other, grid(530)), ('PHercX', here, grid(500, 6000))]), tmp_path / 'part-00001.parquet', row_group_size=2)
    S = dict(files=str(tmp_path / 'part-{:05d}.parquet'), order='numbers', scrolls=dict(PHercX=dict(megabytes=1, parts={'0': [0], '1': [0, 1]}))); (tmp_path / 's.json').write_text(json.dumps(dict(larger=S, older=dict(S, scrolls={}), highest_third_from_z=dict(PHercX=5000.))))
    P = [grid(501), slipped(2000), grid(500, 6000)]; t = pa.table(dict(long_piece=[7, 8, 9], **{c: pa.array([np.r_[g[..., i].ravel(), -1.].tolist() for g in P], pa.list_(pa.float32())) for i, c in enumerate('zyx')}))
    pq.write_table(t.replace_schema_metadata(dict(format='cleanpieces pack 1', scroll='PHercX', scan='https://x/PHercX/1234-scan.zarr', voxel_um='10')), tmp_path / 'PHercX.parquet', row_group_size=1)
    L = errors.test_sheets(S, 'PHercX', 'https://x/PHercX/1234-scan.zarr', 5000.); assert [n for n, *_ in L] == [0, 1] and all(len(v) == 2025 for _, v, _ in L)
    X, l = errors.near_points(str(tmp_path / 'PHercX.parquet'), L); assert sorted(set(l)) == [7, 8] and len(X) == 4050
    (tmp_path / 'r.json').write_text('[]'); run = lambda *more: errors.main([str(tmp_path / 'PHercX.parquet'), '--sheets', str(tmp_path / 's.json'), '--table', str(tmp_path / 'r.json'), '--json', str(tmp_path / 'o.json'), *more])
    assert run() == 0; o = json.loads((tmp_path / 'o.json').read_text())['PHercX']; assert o['sheets'] == 2 and 0 < o['1-2 mm']['off'] < 50 and o['1-2 mm']['range'][0] <= o['1-2 mm']['off'] <= o['1-2 mm']['range'][1]; assert 'PHercX: 2 test sheets' in capsys.readouterr().out
    (tmp_path / 'r.json').write_text(json.dumps([dict(scroll='PHercX', cm2=1., sheets_set='larger', sheets_1_2mm=o['1-2 mm']['off'] / 100, sheets_3_4mm=.9)])); assert run() == 1 and '1 of 2 rates as in docs/rolls.json' in capsys.readouterr().out
