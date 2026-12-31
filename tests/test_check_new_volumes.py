"""One made-up sheet in two made-up volumes, the second one moved by 12 voxels: only the carried places are alike, and a wrong carry shows as a shift. No network."""
import importlib.util, json, os

import numpy as np
import pytest

pa = pytest.importorskip('pyarrow'); pq = pytest.importorskip('pyarrow.parquet')
spec = importlib.util.spec_from_file_location('check_new_volumes', os.path.join(os.path.dirname(__file__), '..', 'packs', 'check_new_volumes.py')); check = importlib.util.module_from_spec(spec); spec.loader.exec_module(check)

UM, MOVED = 8., 12


def a_scan(at):
    """sheets across y, at uneven distances around y = at"""
    y = np.arange(140.)[None, :, None]; return np.broadcast_to(sum(b * np.exp(-((y - at - d) / 2.5) ** 2) for d, b in ((-23, 60), (-9, 90), (0, 120), (7, 40), (18, 100))), (60, 140, 60))


def test_a_spot():
    old, new = a_scan(60), a_scan(60 + MOVED); r, c = np.mgrid[20:40:3., 20:40:3.]; p = np.stack([r.ravel(), np.full(r.size, 60.), c.ravel()], -1); n = np.tile([0., 1, 0], (len(p), 1)); go = lambda by: check.compare(old, new, p, n, p + [0, by, 0], n, UM, UM)
    here, before, away = go(MOVED); assert here > .999 and before < .5 and away == 0
    here, _, away = go(MOVED - 3); assert here < .9 and away == 3 * UM          # three voxels short
    assert check.compare(old * 0, new, p, n, p, n, UM, UM) == 'old' and check.compare(old, new * 0, p, n, p, n, UM, UM) == 'new'
    assert check.compare(old, new, p, n, p + [0, 500, 0], n, UM, UM) == 'new' and check.nothing(old, p, n, UM) == 0 and check.nothing(old * 0, p, n, UM) == 1


def test_a_pack(tmp_path, monkeypatch):
    r, c = np.mgrid[20:40:3., 20:40:3.]; m = r.size; G = dict(x=c, y=np.full(r.shape, 60.), z=r, nx=0 * r, ny=0 * r + 1, nz=0 * r); f32 = pa.list_(pa.float32()); head = dict(format='cleanpieces pack 1', scroll='P', scan='https://-/P/volumes/111-8um.zarr/0')
    table = lambda names, top, by=0: pa.table(dict(name=names, rows=[r.shape[0]] * 3, columns=[r.shape[1]] * 3, area_cm2=[.1] * 3, top_third=top, **{k: pa.array([(v + by * (k == 'y')).ravel().tolist()] * 3, f32) for k, v in G.items()}))
    row = dict(scroll='P', volume='111', level=0, voxel_um=UM, new_volume='222', new_scan='https://-/P/volumes/222-8um.zarr/0', new_voxel_um=UM, map='m.json', sha256='-', grade='A'); monkeypatch.setattr(check.C, 'frames', lambda: dict(project='-', licence='-', maps_from='-', packs=[row]))
    old, new = str(tmp_path / 'P.parquet'), str(tmp_path / 'new.parquet'); pq.write_table(table(['a', 'b', 'c'], [False, False, True]).replace_schema_metadata(head), old); pq.write_table(table(['a', 'b', 'c'], [False] * 3, MOVED).replace_schema_metadata(dict(head, scan=row['new_scan'])), new)
    got = check.check(old, new, old=a_scan(60), new=a_scan(60 + MOVED)); assert got['patches'] == got['drawn'] == 2 and got['too_few_points'] == 0 and got['lot'] == 5 and got['alike_carried'] > .999 and got['alike_old_numbers'] < .5 and got['shift_um_median'] == 0 and got['within_2_voxels'] == 100 and got['empty_in_the_new_volume'] == got['empty_in_the_old_volume'] == 0 and got['below_half'] == [] and json.dumps(got)          # not the one of the highest third
    bad = check.check(old, new, old=a_scan(60), new=a_scan(60 + MOVED + 8))['below_half']; assert len(bad) == 2 and {b['name'] for b in bad} == {'a', 'b'} and bad[0]['nothing_new'] == 0 and json.dumps(bad)          # patches that do not fit are named
    pq.write_table(table(['a', 'x', 'y'], [False] * 3, MOVED).replace_schema_metadata(dict(head, scan=row['new_scan'])), new)
    with pytest.raises(SystemExit, match='not the same patch'): check.check(old, new, old=a_scan(60), new=a_scan(60 + MOVED))
    with pytest.raises(SystemExit, match='is not'): check.check(old, old, old=a_scan(60), new=a_scan(60))
