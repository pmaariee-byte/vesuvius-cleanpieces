"""A small made-up pack -> tifxyz folders: the right patches, the same points, the ties; the folders held against the pack again; the pack counted."""
import importlib.util, json, os

import numpy as np
import pytest

pa = pytest.importorskip('pyarrow'); pq = pytest.importorskip('pyarrow.parquet'); tifffile = pytest.importorskip('tifffile')
spec = importlib.util.spec_from_file_location('to_tifxyz', os.path.join(os.path.dirname(__file__), '..', 'packs', 'to_tifxyz.py')); tt = importlib.util.module_from_spec(spec); spec.loader.exec_module(tt)
spec = importlib.util.spec_from_file_location('check', os.path.join(os.path.dirname(__file__), '..', 'packs', 'check.py')); check = importlib.util.module_from_spec(spec); spec.loader.exec_module(check)


def test_pack_to_folders(tmp_path, capsys):
    def flat(z): r, c = np.mgrid[:6, :8]; X = np.stack([100 + 10. * c, np.full(c.shape, 50.), z + 10. * r], -1).astype(np.float32); X[0, 0] = np.nan; return X
    G = [flat(1000), flat(1060), flat(3000)]; ok = [g[np.isfinite(g).all(-1)] for g in G]
    g = [np.where(np.isfinite(g), g, -1) for g in G]; lo, hi = [o.min(0) for o in ok], [o.max(0) for o in ok]
    t = pa.table(dict(name=['a', 'b', 'c'], long_piece=[7, 7, 8], area_cm2=[.2, .3, .4], scale=[[.1, .1]] * 3, rows=[6] * 3, columns=[8] * 3, **{k + '_min': [float(v[i]) for v in lo] for i, k in enumerate('xyz')},
                      **{k + '_max': [float(v[i]) for v in hi] for i, k in enumerate('xyz')}, **{k: pa.array([v[..., i].ravel().tolist() for v in g], pa.list_(pa.float32())) for i, k in enumerate('xyz')}))
    head = dict(format='cleanpieces pack 1', scroll='P', scan='-', surface='-', voxel_um='8.0', source='made up', licence='-'); pq.write_table(t.replace_schema_metadata(head), tmp_path / 'P.parquet', row_group_size=1)
    out = tmp_path / 'out'; assert tt.main([str(tmp_path / 'P.parquet'), '--out', str(out), '--z', '1000:1100']) == 0
    assert sorted(os.listdir(out / 'patches')) == ['a.tifxyz', 'b.tifxyz']
    for n, g in zip('ab', G):
        X = np.stack([tifffile.imread(out / 'patches' / f'{n}.tifxyz' / f'{k}.tif') for k in 'xyz'], -1); assert np.array_equal(X, np.where(np.isfinite(g).all(-1, keepdims=True), g, -1))
        assert np.allclose(json.load(open(out / 'patches' / f'{n}.tifxyz' / 'meta.json'))['scale'], .1)
    C = json.load(open(out / 'same_windings.json'))['collections']; assert len(C) == 1 and len(C['1']['points']) == 2
    with pytest.raises(SystemExit): tt.main([str(tmp_path / 'P.parquet'), '--out', str(tmp_path / 'none'), '--box', '1000:1100,900:950,0:9000'])
    all_ = tmp_path / 'all'; assert tt.main([str(tmp_path / 'P.parquet'), '--out', str(all_), '--all']) == 0
    for d in (all_, out): (d / 'summary.json').write_text(json.dumps(dict(box_zyx=[[0, 9000]] * 3)))
    found, on, b, a = check.held(str(tmp_path / 'P.parquet'), str(all_)); assert found == on == 100 and a > 0 and b > 0
    found, on, b, a = check.held(str(tmp_path / 'P.parquet'), str(out)); assert on == 100 and 60 < found < 73        # two of three patches were written
    y = tifffile.imread(all_ / 'patches' / 'c.tifxyz' / 'y.tif'); y[y > 0] += 5; tifffile.imwrite(all_ / 'patches' / 'c.tifxyz' / 'y.tif', y)
    found, on, *_ = check.held(str(tmp_path / 'P.parquet'), str(all_)); assert 60 < found < 73 and 60 < on < 73        # one of three lies 5 voxels beside its sheet
    assert check.count(str(tmp_path / 'P.parquet'))[:3] == ('P', 2, 3) and abs(check.count(str(tmp_path / 'P.parquet'))[3] - .9) < 1e-6
    assert check.main([str(tmp_path)]) == 1 and 'docs/rolls.json has None' in capsys.readouterr().out        # a scroll that is not in the table is said to be missing
    (out / 'summary.json').write_text(json.dumps(dict(box_zyx=[[1000, 1100], [0, 9000], [0, 9000]])))
    with pytest.raises(SystemExit, match='cut of a box'): check.held(str(tmp_path / 'P.parquet'), str(out))


def test_points_near_an_edge_left_out(tmp_path):
    def flat(x, y, h, w): r, c = np.mgrid[:h, :w]; return np.stack([x + 10. * c, np.full(c.shape, y), 1000 + 10. * r], -1).astype(np.float32)
    G = dict(a=flat(100, 50., 20, 12), b=flat(220, 50., 20, 12), c=flat(100, 500., 20, 12)); long_ = [7, 7, 8]          # b goes on where a ends; c lies alone
    t = pa.table(dict(name=list(G), long_piece=long_, area_cm2=[2.09] * 3, scale=[[.1, .1]] * 3, rows=[20] * 3, columns=[12] * 3, **{f'{k}_{e}': [float(getattr(g[..., i], e)()) for g in G.values()] for i, k in enumerate('xyz') for e in ('min', 'max')},
                      **{k: pa.array([g[..., i].ravel().tolist() for g in G.values()], pa.list_(pa.float32())) for i, k in enumerate('xyz')}))
    head = dict(format='cleanpieces pack 1', scroll='P', scan='-', surface='-', voxel_um='8.0', source='made up', licence='-'); f = tmp_path / 'P.parquet'; pq.write_table(t.replace_schema_metadata(head), f, row_group_size=1)
    size = lambda k, **o: {p['name']: (p['g'].shape[:2], round(p['area_cm2'] / .01, 3), bool((p['g'] > 0).all())) for p in tt.packs.read_from_edge(str(f), k, **o)}
    assert size(1) == dict(a=((20, 11), 172., False), b=((20, 11), 172., False), c=((18, 10), 153., True))          # .01 cm2 a square; the seam between a and b is no edge, nor are the points of its two ends
    assert size(3) == dict(a=((16, 9), 104., False), b=((16, 9), 104., False), c=((14, 6), 65., True)) and size(1, box=((0, 1 << 30), (0, 1 << 30), (0, 150))) == {k: v for k, v in size(1).items() if k != 'b'}          # b is not asked for, and still a has no edge there
    assert list(size(6)) == ['a', 'b'] and list(size(3, least=.9)) == ['a', 'b'] and size(10) == {}
    out = tmp_path / 'out'; assert tt.main([str(f), '--out', str(out), '--all', '--from-edge', '1']) == 0; X = tifffile.imread(out / 'patches' / 'c.tifxyz' / 'x.tif'); assert X.shape == (18, 10) and X.min() == 110 and X.max() == 200
    M = json.load(open(out / 'patches' / 'c.tifxyz' / 'meta.json')); assert M['from_edge'] == 1 and abs(M['area_cm2'] - 1.53) < 1e-6 and len(json.load(open(out / 'same_windings.json'))['collections']) == 1
