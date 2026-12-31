"""What fit/last_step.py takes besides a state and a pack: a finished fit by its name, fetched and checked, and a folder of tifxyz patches in place of the pack. On the made-up scroll of test_last_step.py; a server on this machine stands in for the data set."""
import functools, hashlib, http.server, json, os, shutil, sys, threading

import numpy as np
import pytest

import test_last_step as made_up
from test_last_step import CENTRE, Z0, Z1, grids, on_sheet, pa, pq, scroll, step, tifffile  # noqa: F401

import finished  # noqa: E402  (last_step has put fit/parts on the path)
import tifxyz_folder  # noqa: E402

KNOWN = {'PHerc1218': dict(vox=8.64, volume='20250521120456'), 'PHerc0800': dict(vox=8.64, volume='20250521135224')}


def patch(folder, name, g, cm2=.5, step_vx=10., volume='20250521120456', mask=None, **more):
    d = folder / (name + '.tifxyz'); d.mkdir(parents=True)
    for i, k in enumerate('zyx'): tifffile.imwrite(d / (k + '.tif'), g[..., i])
    if mask is not None: tifffile.imwrite(d / 'mask.tif', mask)
    (d / 'meta.json').write_text(json.dumps(dict(type='seg', format='tifxyz', scale=[1 / step_vx] * 2, source=f'scan {volume}', voxel_um=8.64, **({'area_cm2': cm2} if cm2 else {}), **more)))


def moved(d, *a): assert step.main([str(x) for x in a]) == 0; return json.loads((d / 'last_step.json').read_text()), np.load(d / 'shift.npz')['field']


def test_a_folder_of_patches_gives_the_shift_of_the_pack(scroll):
    d, P = scroll; args = ['--villa', d / 'villa']; A, a = moved(d / 'a', d / 'state.npz', '--pieces', d / 'P.parquet', '--out', d / 'a', *args)
    for n, g, cm2 in P: patch(d / 'patches', n, g, cm2)
    B, b = moved(d / 'b', d / 'state.npz', '--pieces', d / 'patches', '--out', d / 'b', *args); assert np.allclose(a, b, atol=1e-6)          # the folder is read in the order of its names, so the last digits of the solve may differ
    for k in ('scroll', 'pieces', 'pieces_followed_before', 'pieces_followed_after', 'windings'): assert A[k] == B[k], k
    names = lambda f: sorted(f.read_text().splitlines()); assert names(d / 'a' / 'pieces.csv') == names(d / 'b' / 'pieces.csv') and len(names(d / 'a' / 'pieces.csv')) > 100
    with pytest.raises(SystemExit, match='--pieces is missing'): step.main([str(d / 'state.npz'), '--out', str(d / 'c'), '--villa', str(d / 'villa')])


def test_what_is_read_of_a_folder(tmp_path):
    i, j = np.mgrid[:9, :10] * 10.; sheet = lambda i, j, k=12: on_sheet(k, 1., Z0 + 20 + i, j).astype(np.float32); g = sheet(i, j)
    patch(tmp_path, 'plain', g); patch(tmp_path / 'deeper', 'masked', g, mask=np.where(j < 50, 255, 0).astype(np.uint8)); patch(tmp_path, 'tiny', g, .004); patch(tmp_path, 'elsewhere', g + np.float32([5000, 0, 0])); (tmp_path / 'broken.tifxyz').mkdir(); (tmp_path / 'broken.tifxyz' / 'meta.json').write_text('{}')
    i, j = np.mgrid[:12, :111] * 20.; patch(tmp_path, 'long', sheet(i, j), None, 20.); P, h = tifxyz_folder.read(str(tmp_path), Z0, Z1, KNOWN); R = {n: (q, cm2, s) for n, q, cm2, s in P}
    assert h == dict(scroll='PHerc1218', voxel_um=8.64) and set(R) == {'plain', 'masked', *(f'long rows 0-11 columns {a}-{b}' for a, b in ((0, 22), (22, 44), (44, 66), (66, 88), (88, 110)))}
    assert np.array_equal(R['plain'][0], g) and R['plain'][1:] == (.5, [.1, .1]) and (R['masked'][0][..., 0] >= 0).sum() == 45 and (R['masked'][0][:, 5:] == -1).all()
    q, cm2, s = R['long rows 0-11 columns 22-44']; assert q.shape == (12, 23, 3) and s == [.05, .05] and np.isclose(cm2, 11 * 22 * 400 * .00864 ** 2 / 100) and np.array_equal(q[:, 0], R['long rows 0-11 columns 0-22'][0][:, -1])
    patch(tmp_path, 'other', g, volume='20250521135224'); assert tifxyz_folder.read(str(tmp_path), Z0, Z1, KNOWN)[1]['scroll'] == 'scroll' and tifxyz_folder.read(str(tmp_path), Z0, Z1, KNOWN, 'PHerc0800')[1]['scroll'] == 'PHerc0800'          # patches of two scans: the name must be given


@pytest.fixture
def server(tmp_path):
    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(s, *a): asked.append(s.path)
    asked = []; s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=str(tmp_path / 'www'))); threading.Thread(target=s.serve_forever, daemon=True).start(); yield f'http://127.0.0.1:{s.server_port}', asked; s.shutdown(); s.server_close()


def test_a_finished_fit_by_its_name(scroll, server, monkeypatch):
    d, P = scroll; address, asked = server; w = d / 'www' / 'api' / 'v1' / 'datasets' / 'download' / 'a' / 'b'; w.mkdir(parents=True); row = lambda f: dict(file=f, megabytes=.1, sha256=hashlib.sha256((w / f).read_bytes()).hexdigest())
    shutil.copy(d / 'state.npz', w / 'F.npz'); shutil.copy(d / 'P.parquet', w / 'F_pieces.parquet'); L = dict(page=address + '/datasets/a/b', fits=dict(F=dict(what='a made-up fit', state=row('F.npz'), pieces=row('F_pieces.parquet')))); monkeypatch.setattr(finished, 'fits', lambda: L)
    A, a = moved(d / 'a', d / 'state.npz', '--pieces', d / 'P.parquet', '--out', d / 'a', '--villa', d / 'villa'); B, b = moved(d / 'b', 'F', '--out', d / 'b', '--villa', d / 'villa'); assert np.array_equal(a, b) and A['pieces_followed_after'] == B['pieces_followed_after'] and len(asked) == 2 and sorted(os.listdir(d / 'b' / 'fetched')) == ['F.npz', 'F_pieces.parquet']
    n = len(asked); C, c = moved(d / 'c', 'F', '--from', w, '--out', d / 'c', '--villa', d / 'villa'); assert np.array_equal(a, c) and len(asked) == n          # from a folder: the server is not asked
    with pytest.raises(SystemExit, match='G is not a file, and not one of the finished fits: F'): step.main(['G', '--out', str(d / 'e')])
    (w / 'F.npz').write_bytes(b'something else'); monkeypatch.setattr('time.sleep', lambda s: None)
    with pytest.raises(SystemExit, match='could not be fetched'): finished.fetch('F', str(d / 'f'))
    L['page'] = 'no address'
    with pytest.raises(SystemExit, match='does not say where'): finished.fetch('F', str(d / 'g'))


@pytest.fixture
def one_hump(monkeypatch): monkeypatch.setattr(made_up, 'bump', lambda th, z, rho: .4 * np.sin(th + rho / 9))          # true sheets that stand out on one side of the scroll and in on the other


def test_the_control_with_every_piece_in_a_wrong_place(one_hump, scroll):
    d, P = scroll; (d / 'sheets').mkdir(); A = grids(np.random.default_rng(2), 20, (30, 40), 2); two = pa.list_(pa.list_(pa.float32()))
    pq.write_table(pa.table(dict(id=[i for i, _, _ in A], scan=['-/20250521120456-/-'] * 20, scroll=['PHerc1218'] * 20, box_min_xyz=[[0., 0., 0.]] * 20, box_max_xyz=[[0., 0., 9999.]] * 20, **{k: pa.array([g[..., i].tolist() for _, g, _ in A], two) for i, k in enumerate('zyx')})), d / 'sheets' / 'a.parquet')
    R, _ = moved(d / 'out', d / 'state.npz', '--pieces', d / 'P.parquet', '--out', d / 'out', '--villa', d / 'villa', '--score', d / 'sheets', '--control'); assert R['sheets_after'] > R['sheets_before'] + 50 and R['sheets_after_control'] < R['sheets_before'] + 15
    X = [np.random.default_rng(3).uniform((Z0, 400, 400), (Z1, 900, 900), (50, 3)) for _ in range(3)]; Y = step.half_a_turn(X, CENTRE[::-1]); assert all(np.allclose(a, b) and np.array_equal(a[:, 0], c[:, 0]) and not np.allclose(a, c) for a, b, c in zip(X, step.half_a_turn(Y, CENTRE), Y))


def test_the_list_of_finished_fits():
    L = finished.fits()
    for n, f in L['fits'].items():
        assert set(f) == {'what', 'state', 'pieces'} and all(set(f[k]) == {'file', 'megabytes', 'sha256'} and len(f[k]['sha256']) == 64 for k in ('state', 'pieces'))
        if 'strips' in n: assert 'praveenperera, CC BY-NC 4.0' in f['what']
