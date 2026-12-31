"""The fit-input command without the net: the pack's window, the tifxyz folders, the settings, and the questions it asks before it loads anything."""
import importlib.util, json, os

import numpy as np
import pytest

for m in ('pyarrow', 'requests', 'numcodecs', 'tifffile'): pytest.importorskip(m)
import pyarrow as pa, pyarrow.parquet as pq, tifffile
HERE = os.path.dirname(__file__); spec = importlib.util.spec_from_file_location('make_inputs', os.path.join(HERE, '..', 'fit', 'make_inputs.py')); mi = importlib.util.module_from_spec(spec); spec.loader.exec_module(mi)


def test_window_of_a_pack(tmp_path):
    r, c = np.mgrid[:6, :8]; G = [np.stack([100 + 10. * c, np.full(c.shape, 50.), z + 10. * r], -1).astype(np.float32) for z in (1000, 1060, 3000)]
    t = pa.table(dict(name=['a', 'b', 'c'], long_piece=[7, 7, 8], area_cm2=[.2, .3, .4], scale=[[.1, .1]] * 3, rows=[6] * 3, columns=[8] * 3, **{k + '_min': [float(g[..., i].min()) for g in G] for i, k in enumerate('xyz')},
                      **{k + '_max': [float(g[..., i].max()) for g in G] for i, k in enumerate('xyz')}, **{k: pa.array([g[..., i].ravel().tolist() for g in G], pa.list_(pa.float32())) for i, k in enumerate('xyz')}))
    f = str(tmp_path / 'P.parquet'); pq.write_table(t.replace_schema_metadata(dict(format='cleanpieces pack 1', scroll='P', scan='-', surface='-', voxel_um='8.0', source='made up', licence='-')), f)
    P = mi.window_patches(f, dict(um=8.), 'P', 1000, 1080); assert [p['name'] for p in P] == ['a', 'b'] and [p['g'].shape[0] for p in P] == [6, 2]      # b is cut at slice 1,080
    assert all(1000 <= p['g'][..., 2].min() and p['g'][..., 2].max() < 1080 for p in P); mi.write_tifxyz(str(tmp_path / 'b.tifxyz'), P[1]['g'], 'b', 8., long_piece=7)
    assert np.array_equal(tifffile.imread(tmp_path / 'b.tifxyz' / 'z.tif'), G[1][:2, :, 2]) and json.load(open(tmp_path / 'b.tifxyz' / 'meta.json'))['long_piece'] == 7
    with pytest.raises(SystemExit): mi.window_patches(f, dict(um=8.), 'Q', 1000, 1080)


def test_settings_and_questions(tmp_path):
    s = mi.settings(14500, 15500, 10000, 12., 1500., 131); assert s['loss_start_patch_dt'] == 6000 and s['patch_erode_patches'] == 0 and s['input_use_verified_patches'] and s['shell_outer_winding_idx'] == 131
    S = json.load(open(os.path.join(HERE, '..', 'fit', 'inputs.json'), encoding='utf-8')); assert len(S) == 13 and all({'volume', 'um', 'shape', 'sense', 'normals', 'centre_line', 'scan'} <= set(v) for v in S.values())
    for a in (['PHerc0125.parquet', '--z', '4500:5500'], ['PHerc1218.parquet', '--z', '4500:99999'], ['PHerc9999.parquet', '--z', '1:2']):      # no turning sense known; outside the scroll; no such scroll
        with pytest.raises(SystemExit): mi.main(a + ['--out', str(tmp_path / 'x')])
    assert not (tmp_path / 'x').exists()
