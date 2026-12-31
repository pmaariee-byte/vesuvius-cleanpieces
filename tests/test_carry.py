"""A made-up map between two volumes, worked out by hand beside it, and a made-up pack carried through it. No network."""
import importlib.util, json, os

import numpy as np
import pytest

pa = pytest.importorskip('pyarrow'); pq = pytest.importorskip('pyarrow.parquet')
spec = importlib.util.spec_from_file_location('carry', os.path.join(os.path.dirname(__file__), '..', 'packs', 'carry.py')); carry = importlib.util.module_from_spec(spec); spec.loader.exec_module(carry)

M = np.array([[.3, .001, 0, 5], [-.001, .3, 0, -3], [0, .002, .301, 40]])          # x y z
AXIS, WIDE, PITCH, JUMP, STEP = (400., 500.), 900., 1000., .25, 2000.          # the axis is y x
CENTRE, SIZE, AT, PULL = np.array([2000., 450., 450.]), 3000., np.array([[1000., 300., 300.], [3000., 600., 700.]]), np.array([[.5, 1., -2.], [-.5, -1., 2.]])


def a_map():
    """bend by two points; rings: 2 voxels up at the outer edge; screw: from 1 too low to 1 too high along a turn; step: above it 3 up, 1 to larger x and 2 to larger y"""
    ring, screw = np.linspace(0, 2, 12).tolist() + [0] * 22, np.linspace(-1, 1, 24).tolist() + [0] * 62
    terms = [dict(kind='rings', axis_yx=AXIS, radius=WIDE), dict(kind='helix', axis_yx=AXIS, radius=WIDE, pitch=PITCH, jump=JUMP, low=-1e9, high=1e9), dict(kind='step', height=STEP)]
    return dict(form='framemaps-fine/1', from_volume_id='111', to_volume_id='222', matrix_xyz=M.tolist(), bend_zyx=dict(centre=CENTRE.tolist(), scale=SIZE, stiffness=1., points=AT.tolist(), weights=PULL.tolist(), height=[0] * 4 + ring + screw + [3.],
                plane_x=[0] * 4 + [0] * 34 + [0] * 48 + [1.], plane_y=[0] * 4 + [0] * 34 + [0] * 48 + [2.], terms=terms))


def by_hand(z, y, x):
    r = np.hypot(y - AXIS[0], x - AXIS[1]) / WIDE; turn = np.arctan2(y - AXIS[0], x - AXIS[1]) / (2 * np.pi); u = lambda p: np.linalg.norm((np.array([z, y, x]) - p) / SIZE); bend = -(u(AT[0]) * PULL[0] + u(AT[1]) * PULL[1]); up = z > STEP
    return np.array([.301 * z + .002 * y + 40 + 2 * min(r, 1) + 2 * ((turn - z / PITCH - JUMP) % 1) - 1 + 3 * up, .3 * y - .001 * x - 3 + 2 * up, .3 * x + .001 * y + 5 + up]) + bend


def test_the_map_by_hand():
    F = carry.Fine(a_map()); P = np.random.default_rng(0).uniform([500, 100, 100], [3500, 900, 900], (300, 3)); assert np.allclose(F.there(P), [by_hand(*p) for p in P], atol=1e-9)
    away = np.abs((np.arctan2(P[:, 1] - AXIS[0], P[:, 2] - AXIS[1]) / (2 * np.pi) - P[:, 0] / PITCH - JUMP + .5) % 1 - .5) * PITCH > 25          # not beside the jump of the screw or the step: there two places can lead to one
    away &= np.abs(P[:, 0] - STEP) > 25; assert away.sum() > 200 and np.abs(F.back(F.there(P)) - P)[away].max() < 1e-5
    with pytest.raises(SystemExit): carry.Fine(dict(a_map(), form='another'))


def test_a_pack(tmp_path, monkeypatch):
    def flat(z): r, c = np.mgrid[:6, :8]; X = np.stack([100 + 5. * c, np.full(c.shape, 50.), z + 5. * r], -1).astype(np.float32); X[0, 0] = -1; return X
    G = [flat(300), flat(420)]; none = [g[..., 2] < 0 for g in G]; N = [np.where(m[..., None], 0, [0, 1, 0]).astype(np.float32) for m in none]; ok = [g[~m] for g, m in zip(G, none)]
    t = pa.table(dict(name=['a', 'b'], block_z=[1, 2], area_cm2=[.2, .3], gap_vx=[10., 20.], scale=[[.2, .1]] * 2, rows=[6] * 2, columns=[8] * 2, **{k + e: [float(getattr(o, f)(0)[i]) for o in ok] for i, k in enumerate('xyz') for e, f in (('_min', 'min'), ('_max', 'max'))},
                      **{k: pa.array([v[..., i].ravel().tolist() for v in g], pa.list_(pa.float32())) for g, ks in ((G, 'xyz'), (N, ('nx', 'ny', 'nz'))) for i, k in enumerate(ks)}))
    head = dict(format='cleanpieces pack 1', scroll='P', scan='https://-/P/volumes/111-2.4um.zarr/2', surface='-', voxel_um='9.6', source='made up', licence='-'); pack = tmp_path / 'P.parquet'; pq.write_table(t.replace_schema_metadata(head), pack, row_group_size=1)
    row = dict(scroll='P', volume='111', level=2, voxel_um=9.6, new_volume='222', new_scan='https://-/P/volumes/222-8.0um.zarr/0', new_voxel_um=8.0, new_shape=[2000, 2000, 2000], map='m.json', sha256='-', grade='A'); monkeypatch.setattr(carry, 'frames', lambda: dict(project='made up', licence='-', maps_from='-', packs=[row]))
    (tmp_path / 'm.json').write_text(json.dumps(a_map())); m = str(tmp_path / 'm.json'); assert carry.main([str(pack), '--out', str(tmp_path / 'new'), '--map', m]) == 0
    from cleanpieces import packs
    new = str(tmp_path / 'new' / 'P.parquet'); H = packs.head(new); assert (H['scan'], H['voxel_um'], H['surface'], H['source']) == (row['new_scan'], '8.0', '-', 'made up') and '111' in H['carried'] and 'm.json' in H['carried']
    R = pq.read_table(new).to_pylist(); O = list(packs.read(new)); s = 4 * abs(np.linalg.det(M[:, :3])) ** (1 / 3); assert [r['name'] for r in R] == ['a', 'b'] and [r['block_z'] for r in R] == [1, 2] and np.allclose([r['area_cm2'] for r in R], [.2, .3]) and pq.ParquetFile(new).num_row_groups == 2
    for r, o, g, no in zip(R, O, G, none):
        want = np.array([by_hand(*(4 * q[::-1] + 1.5))[::-1] for q in g[~no].astype(float)]); assert np.allclose(o['g'][~no], want, atol=1 / 31) and (o['g'][no] == -1).all()          # voxel q of every 4th is the middle of 4q to 4q + 3
        assert all(np.isclose(r[k + e], f(want[:, i]), atol=1 / 31) for i, k in enumerate('xyz') for e, f in (('_min', np.min), ('_max', np.max))); assert np.allclose(r['scale'], [.2 / s, .1 / s]) and np.isclose(r['gap_vx'], (10 if r['name'] == 'a' else 20) * s)
        n = np.stack([np.reshape(r[k], no.shape) for k in ('nx', 'ny', 'nz')], -1); a = o['g'][2:, 2:] - o['g'][:-2, 2:]; assert np.allclose(np.linalg.norm(n[~no], axis=1), 1, atol=2e-3) and (n[no] == 0).all() and n[1, 1, 1] > .99
        assert np.abs((a * n[1:-1, 2:]).sum(-1) / np.linalg.norm(a, axis=-1)).max() < .03          # still at right angles to the sheet
    p, q, b, _ = carry.there_and_back(str(pack), m); assert len(p) == 94 and np.abs(p - b).max() < 1e-5 and carry.main([str(pack), '--try', '--map', m]) == 0
    for bad, text in (([new, '--try', '--map', m], 'carried already'), ([str(pack), '--out', str(tmp_path / 'new'), '--map', m], 'there already')):
        with pytest.raises(SystemExit, match=text): carry.main(bad)
    row['new_shape'] = [2000, 2000, 150]; wide = pq.read_table(new); assert carry.main([str(pack), '--out', str(tmp_path / 'cut'), '--map', m]) == 0          # a new volume that ends in the middle of the pieces: what lies beyond is left out, the rest stays
    for a, b in zip(packs.read(new), packs.read(str(tmp_path / 'cut' / 'P.parquet'))): far = a['g'][..., 0] > 149; assert 0 < far.sum() < far.size and (b['g'][far] == -1).all() and np.array_equal(a['g'][~far], b['g'][~far])
    row.update(volume='110')
    with pytest.raises(SystemExit, match='knows no such pack'): carry.main([str(pack), '--try', '--map', m])


def test_where_nothing_can_be_written_beside_the_pack(tmp_path, monkeypatch):
    pack = str(tmp_path / 'P.parquet'); assert carry.place(pack, 'out') == str(tmp_path)

    def no(*a, **k): raise OSError(30, 'Read-only file system')
    monkeypatch.setattr(carry.tempfile, 'TemporaryFile', no); assert carry.place(pack, 'out') == 'out' and os.path.isdir(carry.place(pack))


def test_the_list_of_volumes():
    F = carry.frames(); P = F['packs']
    with open(os.path.join(os.path.dirname(__file__), '..', 'docs', 'rolls.json'), encoding='utf-8') as f: assert [p['scroll'] for p in P] == sorted(r['scroll'] for r in json.load(f))
    for p in P: assert p['level'] in (0, 2) and (p['new_volume'] is None or p['map'] == f'maps/{p["scroll"]}/{p["volume"]}-{p["new_volume"]}/fine_map.json' and len(p['sha256']) == 64 and p['new_volume'] in p['new_scan'] and len(p['new_shape']) == 3 and min(p['new_shape']) > 5000 and f'{p["new_voxel_um"]:.3f}um' in p['new_scan'])
