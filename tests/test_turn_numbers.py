"""A made-up roll whose turns are known: patches of it, the whole of it unrolled in both forms, and one place where the unrolling lies on the wrong sheet. No network."""
import csv, hashlib, importlib.util, json, os

import numpy as np
import pytest

pa = pytest.importorskip('pyarrow'); pq = pytest.importorskip('pyarrow.parquet'); pytest.importorskip('tifffile')
spec = importlib.util.spec_from_file_location('turn_numbers', os.path.join(os.path.dirname(__file__), '..', 'packs', 'turn_numbers.py')); tn = importlib.util.module_from_spec(spec); spec.loader.exec_module(tn)
from cleanpieces import pieces

GAP, FIRST, LAST = 20., 5, 14          # voxels from turn to turn; the turns there are
SCAN = 'https://-/P/volumes/111-9.4um.zarr/0'


def centre(z): return 400 + .02 * z, 420 - .01 * z
def place(u, z, side):
    """z y x of the sheet after u turns"""
    y, x = centre(z); return np.stack([z, y + u * GAP * np.sin(2 * np.pi * u), x + side * u * GAP * np.cos(2 * np.pi * u)], -1)
def swapped(u, z): return (np.mod(u, 1) > .3) & (np.mod(u, 1) < .5) & (np.floor(u) >= 9) & (np.floor(u) < 11) & (z > 300) & (z < 420)          # here the unrolling has turn 9 where 10 is and 10 where 9 is


def a_pack(path, side, scan=SCAN):
    """patches of 16 rows and 14 columns all over the roll, a point every 10 voxels, up to 1 voxel off the sheet -> their numbers + parts, point by point"""
    rng = np.random.default_rng(1); G, U = [], []
    for n in range(FIRST, LAST + 1):
        for part in np.arange(0, 1, .125):
            for z0 in (110, 290, 480):
                r, c = np.mgrid[:16, :14]; u = n + part + c * 10 / (2 * np.pi * (n + part) * GAP); z = z0 + 10. * r
                if u.max() < LAST + .95: X = place(u, z, side)[..., ::-1] + rng.uniform(-1, 1, (16, 14, 1)) * [np.cos(1.), np.sin(1.), 0]; X[0, 0] = -1; G.append(X.astype(np.float32)); U.append((u, z))
    ok = [g[g[..., 2] > 0] for g in G]; names = [f'p{i}' for i in range(len(G))]
    t = pa.table(dict(name=names, long_piece=list(range(len(G))), area_cm2=[1.95] * len(G), scale=[[.1, .1]] * len(G), rows=[16] * len(G), columns=[14] * len(G), **{k + e: [float(getattr(o, f)(0)[i]) for o in ok] for i, k in enumerate('xyz') for e, f in (('_min', 'min'), ('_max', 'max'))},
                      **{k: pa.array([g[..., i].ravel().tolist() for g in G], pa.list_(pa.float32())) for i, k in enumerate('xyz')}))
    pq.write_table(t.replace_schema_metadata(dict(format='cleanpieces pack 1', scroll='P', scan=scan, surface='-', voxel_um='9.4', source='made up', licence='-')), path, row_group_size=50); return dict(zip(names, U))


def as_windings(folder, side):
    for n in range(FIRST, LAST + 1):
        u, z = np.meshgrid(n + (np.arange(int(2 * np.pi * n)) + .5) / int(2 * np.pi * n), np.arange(100, 660, 20.)); os.makedirs(folder / f'w{n:03d}')
        for f, b in pieces.tifxyz(place(np.where(swapped(u, z), np.where(u < 10, u + 1, u - 1), u), z, side)[..., ::-1], {}).items(): (folder / f'w{n:03d}' / f).write_bytes(b)


def as_strip(folder, side, moved=lambda p: p, slips=()):
    """the whole roll as one grid, a point every 8 voxels, in the files of the public unrolling; its places and marks"""
    u = [FIRST]
    while u[-1] < LAST + .99: u.append(u[-1] + 8 / (2 * np.pi * u[-1] * GAP))
    u, z = np.meshgrid(u, np.arange(100, 660, 8.)); X = moved(place(np.where(swapped(u, z), np.where(u < 10, u + 1, u - 1), u), z, side)); h, w = u.shape; g = np.full((h, w), 3, np.uint8); g[:, 300:320] = 0; g[20:30, 700:760] = 1; g[24:44, 900:1100] = 2; sure = np.zeros((h, w), np.uint8); sure[24:44, 1000:1200] = 1; held = np.where(z < 400, 100, 50).astype(np.uint8)
    q = np.where(g[..., None] > 0, np.rint((X + .5) / 2 * 32), 0).astype('<i4'); B = 512; parts = []; press = lambda b: pa.compress(b, codec='zstd', asbytes=True); less = lambda q, k: np.diff(q, axis=k, prepend=np.zeros_like(q[:1] if k == 0 else q[:, :1]))
    for i in range(0, w, B): parts.append(press(less(less(q[:, i:i + B], 1), 0).astype('<i4').view(np.uint8).reshape(-1, 4).T.tobytes()))
    L = dict(g=press(g.tobytes()), ct=press(b'x' * 100), sure=press(sure.tobytes()), held=press(held.tobytes()), jump=press(np.zeros((h, w), np.uint8).tobytes()), rim=press(b'not read')); os.makedirs(folder / 'map')
    whole = json.dumps(dict(h=h, w=w, block=B, scale=32., xyz=[len(b) for b in parts], maps={k: len(b) for k, b in L.items()})).encode() + b'\n' + b''.join(parts) + b''.join(L.values()); half = len(whole) // 2; rows = ['path\tbytes\tsha256']
    for i, b in enumerate((whole[:half], whole[half:])): (folder / 'map' / f'unroll.map.0{i}').write_bytes(b); rows.append(f'map/unroll.map.0{i}\t{len(b)}\t{hashlib.sha256(b).hexdigest()}')
    (folder / 'files.tsv').write_text('\n'.join(rows) + '\n'); (folder / 'flat-slips.tsv').write_text('\n'.join(['axis\tplane\twhat\tz0\tz1\ty0\ty1\tx0\tx1'] + ['z\t0\tpatch\t' + '\t'.join(map(str, s)) for s in slips]) + '\n')
    (folder / 'strip.json').write_text(json.dumps(dict(scan=SCAN if moved(np.zeros((1, 3)))[0, 0] == 0 else SCAN.replace('111', '222'), flat_slips='flat-slips.tsv'))); (folder / 'centre-line-z-y-x.txt').write_text(''.join('%f %f %f\n' % tuple(moved(np.array([[z, *centre(z)]]))[0]) for z in (0., 400., 800.)))
    return u, z, g, sure


def table(f):
    with open(f, encoding='utf-8') as h: return list(csv.DictReader(h))


def right(out, U, holes=0):
    """every patch has its number; the swapped place is found, and nothing else"""
    T = table(out / 'turns.csv'); assert len(U) - holes <= len(T) <= len(U) - (holes > 0); wrong = set()
    for r in T:
        u, z = U[r['name']]; off = int(r['turn']) + float(r['part']) - np.delete(u, 0).mean(); inside = swapped(u, z).mean(); assert abs(off - np.rint(off)) < .02 and float(r['votes_agree']) >= .6 and .1 <= float(r['points_agree']) <= float(r['votes_agree'])
        if off > .5 or off < -.5: wrong.add(r['name']); assert abs(off) < 1.5 and inside > .4          # most of the patch lies where the unrolling is wrong: a number is as good as the unrolling
        else: assert inside < .6
    assert 0 < len(wrong) < 6 and np.mean([float(r['points_agree']) > .9 for r in T]) > .85
    S = table(out / 'places.csv'); assert S and all({r['turn_there'], r['turn_of_patch']} == {'9', '10'} and 280 < float(r['z']) < 440 for r in S) and float(S[0]['mm2']) > float(S[-1]['mm2'])
    J = json.load(open(out / 'summary.json')); assert J['patches'] == len(U) and J['patches_with_a_number'] == len(T) and abs(J['cm2_agree'] + J['cm2_on_another_turn'] + J['cm2_beside_the_unrolling'] - J['cm2_with_a_number']) < .2 and J['cm2_agree'] > .9 * J['cm2_with_a_number'] > 0 and J['cm2_on_another_turn'] > 0
    return T, J


def the_mask(file, u, z, g, sure):
    """one byte for every 4th row and column: the marks where no patch says otherwise, 3 on unmarked ground under a patch that agrees, 4 where the unrolling was put on the wrong turn (not everywhere there: a patch that lies in that place with most of its points takes the wrong number itself)"""
    from PIL import Image
    M = np.array(Image.open(file)); assert M.shape == g.shape and M.dtype == np.uint8 and M.max() == 4; bad = swapped(u, z); far = ~swapped(u - .08, z) & ~swapped(u + .08, z) & ~swapped(u, z - 40) & ~swapped(u, z + 40); likely = (g == 2) & (sure == 0)
    assert (M[g == 0] == 0).all() and (M[(g == 3) & far] == 1).all() and (M[(g == 2) & (sure > 0) & far] == 2).all() and set(np.unique(M[likely & far])) <= {0, 3} and (M[likely & far] == 3).mean() > .4 and (M[bad] == 4).mean() > .3 and not (M[far] == 4).any()


def test_own_windings_clockwise(tmp_path): own_windings(tmp_path, 'CW')
def test_own_windings_the_other_way_round(tmp_path): own_windings(tmp_path, 'ACW')
def own_windings(tmp_path, sense):
    side = {'CW': 1, 'ACW': -1}[sense]; U = a_pack(tmp_path / 'P.parquet', side); as_windings(tmp_path / 'mine', side); (tmp_path / 'c.json').write_text(json.dumps(dict(control_points=[dict(zip('zyx', (z, *centre(z)))) for z in (0., 400., 800.)])))
    a = [str(tmp_path / 'P.parquet'), '--windings', str(tmp_path / 'mine'), '--centre', str(tmp_path / 'c.json'), '--sense', sense]; assert tn.main(a) == 0; T, J = right(tmp_path / 'P_turns', U); assert all(r['held'] == '' for r in T) and J['cm2_agree_by_grade'] is None
    with pytest.raises(SystemExit): tn.main(a)          # its folder is there already
    with pytest.raises(SystemExit): tn.main(a[:3] + ['--out', str(tmp_path / 'x')])          # nobody said where the centre is
    with pytest.raises(SystemExit): tn.main(a + ['--mask', str(tmp_path / 'm.png'), '--out', str(tmp_path / 'x')])          # own windings have no such grid
    assert tn.main(a + ['--z', '480:500', '--out', str(tmp_path / 'few')]) == 0 and 0 < len(table(tmp_path / 'few' / 'turns.csv')) < len(U)


def test_a_strip_like_the_public_one_clockwise(tmp_path, monkeypatch, capsys): a_strip(tmp_path, monkeypatch, capsys, 'CW')
def test_a_strip_like_the_public_one_the_other_way_round(tmp_path, monkeypatch, capsys): a_strip(tmp_path, monkeypatch, capsys, 'ACW')
def a_strip(tmp_path, monkeypatch, capsys, sense):
    side = {'CW': 1, 'ACW': -1}[sense]; U = a_pack(tmp_path / 'P.parquet', side); grid = as_strip(tmp_path / 'strip', side); assert tn.main([str(tmp_path / 'P.parquet'), '--public', str(tmp_path / 'strip'), '--mask', str(tmp_path / 'mask.png')]) == 0
    the_mask(tmp_path / 'mask.png', *(v[::4, ::4] for v in grid))
    T, J = right(tmp_path / 'P_turns', U, holes=4); g = J['cm2_agree_by_grade']; assert abs(sum(g.values()) - J['cm2_agree']) < .3 and g['trusted'] > 50 * g['bridged'] > 0 and .5 < g['sure'] / g['most likely'] < 2; low = {r['name']: int(U[r['name']][1].min()) for r in T}
    assert all({110: r['held'] == '1.00', 290: '0.50' < r['held'] <= '1.00', 480: r['held'] == '0.00'}[low[r['name']]] for r in T)          # the strip says 100 of 100 below slice 400, 50 above it
    # told the wrong direction, it takes the one that the unrolling has
    other = {'CW': 'ACW', 'ACW': 'CW'}[sense]; (tmp_path / 'c.json').write_text(json.dumps(dict(control_points=[dict(zip('zyx', (z, *centre(z)))) for z in (0., 800.)]))); capsys.readouterr()
    assert tn.main([str(tmp_path / 'P.parquet'), '--public', str(tmp_path / 'strip'), '--centre', str(tmp_path / 'c.json'), '--sense', other, '--out', str(tmp_path / 'x')]) == 0 and f'turns {sense}, not {other}' in capsys.readouterr().out
    assert J['sense'] == json.load(open(tmp_path / 'x' / 'summary.json'))['sense'] == sense and [(r['name'], r['turn']) for r in table(tmp_path / 'x' / 'turns.csv')] == [(r['name'], r['turn']) for r in T]
    # the same strip in a newer volume, 40 slices up and a little aside, with a map between the two; and a box in which its author says the count slips
    shift = np.array([40., -3., 5.]); as_strip(tmp_path / 'new', side, lambda p: p + shift, slips=[(330, 440, 0, 9000, 0, 9000)]); M = np.c_[np.eye(3), shift[::-1]].tolist()
    (tmp_path / 'P_111-222_fine_map.json').write_text(json.dumps(dict(form='framemaps-fine/1', from_volume_id='111', to_volume_id='222', matrix_xyz=M, bend_zyx=dict(centre=[0, 0, 0], scale=1, points=[[0, 0, 0]], weights=[[0, 0, 0]], height=[0] * 4, plane_x=[0] * 4, plane_y=[0] * 4, terms=[]))))
    monkeypatch.setattr(tn.carry, 'frames', lambda: dict(project='-', licence='-', maps_from='-', packs=[dict(scroll='P', volume='111', level=0, new_volume='222', map='-', sha256='-')])); assert tn.main([str(tmp_path / 'P.parquet'), '--public', str(tmp_path / 'new'), '--out', str(tmp_path / 'carried')]) == 0
    want = {r['name']: r['turn'] for r in T}; N = table(tmp_path / 'carried' / 'turns.csv'); assert 0 < len(N) < len(T) and all(want[r['name']] == r['turn'] for r in N)
