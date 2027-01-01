"""The last step (fit/last_step.py) on a made-up scroll whose true sheets are known. The organisers' code is stood in for by the few functions the step calls, so nothing is fetched. Needs torch and pyarrow."""
import importlib.util, io, json, os, sys, zipfile

import numpy as np
import pytest

torch = pytest.importorskip('torch'); pa = pytest.importorskip('pyarrow'); pq = pytest.importorskip('pyarrow.parquet'); tifffile = pytest.importorskip('tifffile')
spec = importlib.util.spec_from_file_location('last_step', os.path.join(os.path.dirname(__file__), '..', 'fit', 'last_step.py')); step = importlib.util.module_from_spec(spec); spec.loader.exec_module(step)

TAU, DR, Z0, Z1, LAST = 2 * np.pi, 20., 1000, 1300, 24
VILLA = {'transforms': '''
import torch
class Map:
    def __init__(s, U, x, sign=1): s.U, s.x, s.sign = U, x, sign
    def __call__(s, p): z = p[..., 0]; f = (z - s.U[0, 0]) / (s.U[-1, 0] - s.U[0, 0]); c = s.U[0, 1:] + f[..., None] * (s.U[-1, 1:] - s.U[0, 1:]) + torch.stack([0 * s.x, s.x]); return torch.cat([p[..., :1], p[..., 1:] - s.sign * c], -1)
    inv = property(lambda s: Map(s.U, s.x, -s.sign))
class SpiralAndTransform(torch.nn.Module):
    def __init__(s, steps, solver, lo, hi, U, c, spiral_outward_sense): super().__init__(); assert spiral_outward_sense == "CW" and int(hi[0] - lo[0]) == 400; s.U = U; s.dr = torch.nn.Parameter(torch.zeros([])); s.bend = torch.nn.Parameter(torch.zeros(2, 4))
    def get_dr_per_winding(s): return s.dr
    def get_slice_to_spiral_transform(s): return Map(s.U, s.bend.sum())
''', 'sample_spiral': '''
import numpy as np, torch
def get_spiral_yxs(n, dr, gap, group_by_winding, device): T = [w * 2 * np.pi + torch.arange(0, 2 * np.pi, gap / (w + .5) / float(dr), dtype=torch.float64) for w in range(n)]; return [torch.stack([torch.sin(t), torch.cos(t)], -1) * (float(dr) * t / (2 * np.pi))[:, None] for t in T]
''', 'tifxyz': '''
import json, os, numpy as np, tifffile
class Patch:
    def __init__(s, zyxs, *a): s.zyxs = zyxs
def save_tifxyz(X, path, name, gap, um, source): os.makedirs(f"{path}/{name}"); [tifffile.imwrite(f"{path}/{name}/{k}.tif", X[..., i]) for i, k in enumerate("zyx")]; json.dump(dict(scale=[1 / gap] * 2, source=source), open(f"{path}/{name}/meta.json", "w"))
''', 'satisfaction_metrics': '''
import numpy as np, torch
def get_patch_satisfied_areas(T, dr, patches, z0, z1):
    """share of a patch's points within 6 voxels of its nearest whole winding; the winding of every square"""
    good, all_, squares, turn = [], [], [], []
    for p in patches:
        q = T(p.zyxs[p.zyxs[..., 0] >= 0]).numpy(); t = np.arctan2(q[:, 1], q[:, 2]); t = t[0] + (t - t[0] + np.pi) % (2 * np.pi) - np.pi; s = np.hypot(q[:, 1], q[:, 2]) / float(dr) - t / (2 * np.pi); good.append((np.abs(s - np.rint(np.median(s))) * float(dr) < 6).sum()); all_.append(len(s))
        ok = p.zyxs[..., 0] >= 0; v = (ok[:-1, :-1] & ok[1:, :-1] & ok[:-1, 1:] & ok[1:, 1:]).numpy(); c = (p.zyxs[:-1, :-1] + p.zyxs[1:, :-1] + p.zyxs[:-1, 1:] + p.zyxs[1:, 1:]) / 4; q = T(c.reshape(-1, 3)).numpy(); u = np.arctan2(q[:, 1], q[:, 2]); u = t[0] + (u - t[0] + np.pi) % (2 * np.pi) - np.pi; k = np.rint(np.median(s)); squares.append(torch.from_numpy(v)); turn.append(torch.from_numpy(np.where(v, (k + np.floor(u / (2 * np.pi))).reshape(v.shape), -1).astype(np.int64)))
    good, all_ = torch.tensor(good), torch.tensor(all_); return good >= .95 * all_, good, all_, squares, None, turn
''', 'umbilicus': '''
import json, numpy as np
def json_umbilicus_z_to_yx(f): P = json.load(open(f))["control_points"]; return lambda z: np.stack([np.interp(z, [p["z"] for p in P], [p[k] for p in P]) for k in "yx"], -1)
'''}
CONFIG = dict(z_begin=Z0, z_end=Z1, model_flow_bounds_z_margin=50, model_flow_bounds_radius=600, model_num_flow_integration_steps=1, model_flow_integration_solver='-', shell_outer_winding_idx=LAST, model_gap_expander_num_windings=LAST + 1)
CENTRE = np.array([[Z0, 700, 800], [Z1, 730, 780]], np.float32); BEND = np.array([[.5, 1, -2, 3], [0, 4, .5, -1]], np.float32)          # BEND adds up to 6 voxels along x


def bump(th, z, rho): return .36 * np.sin(2 * th + rho / 9) + .06 * np.cos((z - Z0) / 60)          # where the true sheets lie, in turns off the fit's own windings


def on_sheet(k, th0, z, along, off=0.):
    """points of the true sheet k in the scan, `along` voxels from the angle th0"""
    th = th0 + along / ((k + th0 / TAU) * DR); rho = k + th / TAU; r = (rho + bump(th % TAU, z, rho) + off) * DR; f = (z - Z0) / (Z1 - Z0); c = CENTRE[0, 1:] + f[..., None] * (CENTRE[1, 1:] - CENTRE[0, 1:]); return np.stack([z, np.sin(th) * r + c[..., 0], np.cos(th) * r + c[..., 1] + BEND.sum()], -1)


def grids(rng, n, shape, gap, wrong=0.):
    G = []; i, j = np.mgrid[:shape[0], :shape[1]] * float(gap)
    for m in range(n): g = np.rint(on_sheet(rng.integers(8, LAST), rng.uniform(0, TAU), rng.uniform(Z0 - 20, Z1 - shape[0] * gap * .6) + i, j, .45 if rng.random() < wrong else 0.) * 8).astype(np.float32) / 8; g[0, 0] = -1; G.append((f'g{m}', g, .5))
    return G


@pytest.fixture
def scroll(tmp_path, monkeypatch):
    v = tmp_path / 'villa' / 'spiral-fitting'; v.mkdir(parents=True)
    for n, s in VILLA.items(): (v / (n + '.py')).write_text(s)
    for n in (*VILLA, 'visualization', 'export', 'small'): monkeypatch.delitem(sys.modules, n, raising=False)
    monkeypatch.setattr(sys, 'path', list(sys.path)); P = grids(np.random.default_rng(1), 420, (9, 10), 10, .1); b = np.diff(np.rint(BEND / .5).astype(np.int16), axis=-1, prepend=np.int16(0)).astype(np.int16)
    np.savez(tmp_path / 'state.npz', step=.5, config=json.dumps(CONFIG), umbilicus=CENTRE, lo=np.array([Z0 - 50, -600, -600]), hi=np.array([Z1 + 50, 600, 600]), sense='CW', steps_done=1, dr=np.float32(DR), **{'low|bend': (b & 255).astype(np.uint8), 'high|bend': (b >> 8).astype(np.int8)})
    t = {k: [g[..., i].ravel() for _, g, _ in P] for i, k in enumerate('zyx')}; lim = {k + e: [float(f(x[x >= 0])) for x in t[k]] for k in 'xyz' for e, f in (('_min', np.min), ('_max', np.max))}
    T = pa.table(dict(name=[n for n, _, _ in P], long_piece=[n for n, _, _ in P], area_cm2=[a for _, _, a in P], scale=[[.1, .1]] * len(P), rows=[9] * len(P), columns=[10] * len(P), **lim, **{k: pa.array(x, pa.list_(pa.float32())) for k, x in t.items()}))
    pq.write_table(T.replace_schema_metadata(dict(format='cleanpieces pack 1', scroll='PHerc1218', voxel_um='8.64')), tmp_path / 'P.parquet', row_group_size=150)
    yield tmp_path, P
    for n in (*VILLA, 'visualization', 'export', 'small'): sys.modules.pop(n, None)


def test_the_surface_moves_onto_the_true_sheets(scroll, monkeypatch):
    d, P = scroll; sheets = d / 'sheets'; sheets.mkdir(); two = pa.list_(pa.list_(pa.float32())); A = grids(np.random.default_rng(2), 20, (30, 40), 2)
    pq.write_table(pa.table(dict(id=[i for i, _, _ in A], scan=['-/20250521120456-/-'] * 20, scroll=['PHerc1218'] * 19 + ['another'], box_min_xyz=[[0., 0., 0.]] * 20, box_max_xyz=[[0., 0., 9999.]] * 20, **{k: pa.array([g[..., i].tolist() for _, g, _ in A], two) for i, k in enumerate('zyx')})), sheets / 'a.parquet')
    run = lambda state, out, *more: step.main([str(d / state), '--pieces', str(d / 'P.parquet'), '--out', str(d / out), '--villa', str(d / 'villa'), *more]); assert run('state.npz', 'out', '--score', str(sheets)) == 0
    R = json.loads((d / 'out' / 'last_step.json').read_text()); assert R['pieces_followed_before'] < 75 and R['pieces_followed_after'] > 85 and R['sheets_before'] < 80 and R['sheets_after'] > 95 and R['test_sheets'] == 19
    assert R['folded_pct'] == 0 and 1 < R['move_vx_median'] < R['move_vx_largest'] < 10 and R['windings'] == LAST - 9 and R['setting'] == step.SETTING and R['solves_stopped_early'] == 0
    import csv; C = list(csv.DictReader(open(d / 'out' / 'pieces.csv'))); assert len(C) == R['pieces_with_a_winding'] > 200 and all(float(c['followed_pct']) >= 95 and int(c['first']) <= int(c['winding']) <= int(c['last']) <= int(c['first']) + 1 for c in C)          # the number of each piece is that of the true sheet it was made on
    m = np.array([[float(c[k]) for k in 'zyx'] for c in C]); f = (m[:, 0] - Z0) / (Z1 - Z0); y, x = (m[:, 1:] - CENTRE[0, 1:] - f[:, None] * (CENTRE[1, 1:] - CENTRE[0, 1:]) - [0, BEND.sum()]).T; th = np.arctan2(y, x) % TAU; rho = np.hypot(y, x) / DR; k = np.rint(rho - th / TAU - bump(th, m[:, 0], rho)); assert (k == [int(c['winding']) for c in C]).mean() > .98 and len({c['winding'] for c in C}) > 12
    off, was = [], []
    with zipfile.ZipFile(d / 'out' / 'windings.zip') as z:
        assert len(z.namelist()) == 4 * R['windings']; M = json.loads(z.read('PHerc1218_z1000_moved/w015/meta.json')); assert M['scale'] == [1 / R['written_every_voxels']] * 2 == [.1, .1] and M['source'].endswith('a point every 10 voxels')
        g = np.stack([tifffile.imread(io.BytesIO(z.read(f'PHerc1218_z1000_moved/w015/{k}.tif'))) for k in 'zyx'], -1).astype(float); g[g[..., 0] < 0] = np.nan; gap = [np.linalg.norm(np.diff(g, axis=k), axis=-1) for k in (0, 1)]; assert all(9 < np.nanmedian(v) < 11 for v in gap)
        for w in range(10, LAST):
            q = np.stack([tifffile.imread(io.BytesIO(z.read(f'PHerc1218_z1000_moved/w{w:03d}/{k}.tif'))) for k in 'zyx'], -1).astype(float); q = q[q[..., 0] >= 0]; f = (q[:, 0] - Z0) / (Z1 - Z0); y, x = (q[:, 1:] - CENTRE[0, 1:] - f[:, None] * (CENTRE[1, 1:] - CENTRE[0, 1:]) - [0, BEND.sum()]).T
            th = np.arctan2(y, x) % TAU; rho = np.hypot(y, x) / DR; k = w + th / TAU; o = rho - k; o = o - np.rint(o); off.append(np.abs(o - bump(th, q[:, 0], k))); was.append(np.abs(bump(th, q[:, 0], k)))
    assert np.median(np.concatenate(off)) < .4 * np.median(np.concatenate(was))
    # a checkpoint with the organisers' keys gives the same shift
    torch.save(dict(spiral_and_transform=dict(dr=torch.tensor(DR), bend=torch.from_numpy(BEND)), cfg=CONFIG, z_begin=Z0, z_end=Z1, spiral_outward_sense='CW'), d / 'fit.ckpt'); (d / 'u.json').write_text(json.dumps(dict(control_points=[dict(zip('zyx', p)) for p in CENTRE.tolist()])))
    with pytest.raises(SystemExit, match='--umbilicus'): run('fit.ckpt', 'other')
    with pytest.raises(SystemExit, match='of PHerc. 0332'): run('fit.ckpt', 'other', '--umbilicus', str(d / 'u.json'), '--lines')
    # the same pieces under the name of the scroll whose lines are public, and made-up lines, each two and a half turns along a true sheet; one ends four sheets further out, one ends on the next sheet
    import read_lines; M = pq.read_table(d / 'P.parquet'); pq.write_table(M.replace_schema_metadata({**M.schema.metadata, b'scroll': b'PHerc0332'}), d / 'P.parquet'); th = np.linspace(0, 2.5 * TAU, 900); i = np.arange(900); L = [on_sheet(k, 0., np.linspace(20 * k - 130, 20 * k - 70, 900) + Z0, th * k * DR, 4. * (i > 800) * (k == 9) + (i > 850) * (k == 10)).astype(np.float64) for k in range(9, 19)]; monkeypatch.setattr(read_lines, 'lines', lambda: (L, None))
    run('fit.ckpt', 'other', '--umbilicus', str(d / 'u.json'), '--lines'); R = json.loads((d / 'other' / 'last_step.json').read_text()); b, e = R['lines_before'], R['lines_after']; assert b['quarter'] < 65 and e['quarter'] > 85 and 99 < e['half'] < 100 and b['lines'] == e['lines'] == 10 and b['points'] == 9000 and b['over_3'] == e['over_3'] == 99 and b['jumps'] == e['jumps'] == 1 and R['pieces_read'] == R['pieces']; a, b = (np.load(d / o / 'shift.npz')['field'] for o in ('out', 'other')); assert np.abs(a - b).max() < 1e-3
    # the lines read on the written surface: a point every 10 voxels, and the same surface with every second point left out, give nearly the map's figure
    near = np.concatenate(L); u = np.c_[CENTRE[:, 0], CENTRE[:, 1], CENTRE[:, 2] + BEND.sum()].astype(float); half = d / 'half.zip'
    with zipfile.ZipFile(d / 'other' / 'windings.zip') as z, zipfile.ZipFile(half, 'w') as h:
        for n in z.namelist():
            if n.endswith('.json'): h.writestr(n, json.dumps(dict(scale=[.05, .05])))
            else: m = io.BytesIO(); tifffile.imwrite(m, tifffile.imread(io.BytesIO(z.read(n)))[::2, ::2]); h.writestr(n, m.getvalue())
    for f in (d / 'other' / 'windings.zip', half): S = read_lines.surfaces(f, near, u); r = np.concatenate([read_lines.residual(p, S) for p in L]); g = np.abs(r) <= 3; assert np.isfinite(r).mean() > .7 and abs(100 * (np.abs(r[g]) < .25).mean() - e['quarter']) < 6, (np.isfinite(r).mean(), 100 * (np.abs(r[g]) < .25).mean(), e)
    with pytest.raises(SystemExit, match='already'): run('state.npz', 'out')


def test_cells_that_would_fold_are_held_open(scroll, monkeypatch):
    rng = np.random.default_rng(3); f = rng.normal(0, .12, (3, 2, 60)).cumsum(-1); f[:2, :, 30:] -= .6; f[2] = np.linspace(0, -3, 60); thin = lambda x: 1 + np.diff(x, axis=2) / .5; h = step.hold(f, .5)          # the third row falls gently: nothing to hold there
    assert (thin(f)[:2] < .25).any(axis=(1, 2)).all() and thin(h).min() > .25 - 1e-9 and (h[2] == f[2]).all() and np.abs(step.hold(h, .5) - h).max() < 1e-9
    for _ in range(50): o = step.hold(f + rng.normal(0, .3, f.shape), .5); t = rng.uniform(0, 1); m = (1 - t) * h + t * o; assert thin(m).min() > .25 - 1e-9 and ((m - f) ** 2).sum() >= ((h - f) ** 2).sum() - 1e-9          # no other allowed shift lies nearer
    d, _ = scroll; run = lambda out: step.main([str(d / 'state.npz'), '--pieces', str(d / 'P.parquet'), '--out', str(d / out), '--villa', str(d / 'villa')]); solve = step.solve; step_ = json.loads
    def steep(*a): G, field, early = solve(*a); field = field.copy(); field[5, 2, 9:] -= .5; return G, field, early          # one row in which a cell folds
    monkeypatch.setattr(step, 'solve', steep); monkeypatch.setattr(step, 'MOST_FOLDED', 1e-6); run('held'); R = step_((d / 'held' / 'last_step.json').read_text()); x = np.load(d / 'held' / 'shift.npz'); assert R['held_open'] and 0 < R['folded_pct'] < .5 and (1 + np.diff(x['field'], axis=2) / x['drho']).min() > .25 - 1e-6 and R['pieces_followed_after'] > 85
    monkeypatch.setattr(step, 'TOO_FOLDED', 1e-6)
    with pytest.raises(SystemExit, match='do not agree'): run('stopped')
    assert not (d / 'stopped' / 'windings.zip').exists()


def test_points_that_jump_far_are_left_out(scroll, monkeypatch):
    d, P = scroll; f = d / 'villa' / 'spiral-fitting' / 'transforms.py'; f.write_text(f.read_text() + """
class Torn(Map):
    def __call__(s, p): t = torch.atan2(p[..., 1], p[..., 2]) % 6.283185; u = torch.hypot(p[..., 1], p[..., 2]) / 20 - t / 6.283185; q = super().__call__(p); q[..., 2] += 300. * ((u > 24.05) & (t > 2.5) & (t < 2.7)); return q
Map.inv = property(lambda s: Torn(s.U, s.x, -s.sign))
"""); run = lambda out: step.main([str(d / 'state.npz'), '--pieces', str(d / 'P.parquet'), '--out', str(d / out), '--villa', str(d / 'villa')]); assert run('out') == 0          # a tear just outside the last winding: only the moved surface reaches it
    R = json.loads((d / 'out' / 'last_step.json').read_text()); assert 0 < R['points_left_out_pct'] < .5 and R['move_vx_largest'] < 10 and R['windings'] == LAST - 9
    with zipfile.ZipFile(d / 'out' / 'windings.zip') as z: x, y, h = (tifffile.imread(io.BytesIO(z.read(f'PHerc1218_z1000_moved/w{LAST:03d}/{k}.tif'))) for k in 'xyz')
    gone = h[1:-1] < 0; assert 0 < gone.sum() == (x[1:-1] == -1).sum() == (y[1:-1] == -1).sum() and np.isclose(100 * (h < 0).sum() / (R['points'] + (h < 0).sum()), R['points_left_out_pct'], atol=.05) and x.max() < 1400
    monkeypatch.setattr(step, 'FAR', 1.)
    with pytest.raises(SystemExit, match='would move more than 1 voxels'): run('other')
    assert not list((d / 'other').iterdir())


def test_slices_without_a_test_sheet_are_written_all_the_same(scroll, capsys):
    d, P = scroll; none = d / 'none'; none.mkdir(); two = pa.list_(pa.list_(pa.float32())); pq.write_table(pa.table(dict(id=[1], scan=['-'], scroll=['another'], box_min_xyz=[[0., 0., 0.]], box_max_xyz=[[0., 0., 9999.]], **{k: pa.array([[[1.]]], two) for k in 'zyx'})), none / 'a.parquet')
    assert step.main([str(d / 'state.npz'), '--pieces', str(d / 'P.parquet'), '--out', str(d / 'out'), '--villa', str(d / 'villa'), '--score', str(none), '--control']) == 0; R = json.loads((d / 'out' / 'last_step.json').read_text())
    assert R['test_sheets'] == 0 and 'sheets_before' not in R and R['pieces_followed_after'] > 85 and (d / 'out' / 'windings.zip').exists() and 'no public test sheet reaches these slices' in capsys.readouterr().out


def test_it_stops_before_it_writes(scroll, monkeypatch):
    d, P = scroll; monkeypatch.setitem(step.SETTING, 'part', 9.)
    with pytest.raises(SystemExit, match='would fold'): step.main([str(d / 'state.npz'), '--pieces', str(d / 'P.parquet'), '--out', str(d / 'out'), '--villa', str(d / 'villa')])
    assert not (d / 'out').exists()
    with pytest.raises(SystemExit, match='git clone'): step.main([str(d / 'state.npz'), '--pieces', '-', '--out', str(d / 'out'), '--villa', str(d)])


def test_both_kinds_of_pieces_are_read_alike(scroll):
    d, P = scroll; pytest.importorskip('numba'); import small
    A, name, um = step.read_pieces(str(d / 'P.parquet'), Z0, Z1); assert (name, um) == ('PHerc1218', 8.64) and 300 < len(A) <= len(P) and all(((g[..., 0] == -1) | (g[..., 0] >= Z0) & (g[..., 0] < Z1)).all() for _, g, _ in A)
    small.write(A, dict(scroll='PHerc1218', z=Z0, height=Z1 - Z0, voxel_um=8.64), str(d / 'P.pz')); B, *same = step.read_pieces(str(d / 'P.pz'), Z0, Z1); assert same == [name, um] and len(A) == len(B) and all(a[0] == b[0] and np.array_equal(a[1], b[1]) for a, b in zip(A, B))
    with pytest.raises(SystemExit, match='slices'): step.read_pieces(str(d / 'P.pz'), Z0, Z1 + 1)


def points():
    r = np.random.default_rng(7); n = 300; k, th, z = r.integers(8, 30, n), r.uniform(0, TAU, n), r.uniform(0, 280, n); i = np.repeat(np.arange(n), 20); t = th[i] + r.uniform(0, .4, len(i)); h = z[i] + r.uniform(0, 60, len(i)); rho = k[i] + t / TAU; return t % TAU, h, rho - bump(t, h, rho) + (r.random(n) < .1)[i] * .4, i


def test_the_solver_gives_the_numbers_it_was_measured_with():
    """REFERENCE: the same points through the program with which the figures of this step were measured"""
    G, field, early = step.solve(*points(), 0, 340); assert field.shape == SHAPE and early == 0 and np.allclose(field.ravel()[::4001][:8], REFERENCE, atol=2e-5)


SHAPE, REFERENCE = (64, 6, 53), [0.06327, -0.222457, 0.011394, 0.015974, 0.015441, 0.090175]


def test_the_finer_pass_is_an_option(scroll):
    d, P = scroll; run = lambda out, *more: (step.main([str(d / 'state.npz'), '--pieces', str(d / 'P.parquet'), '--out', str(d / out), '--villa', str(d / 'villa'), *more]), json.loads((d / out / 'last_step.json').read_text()))[1]; A, B = run('one'), run('two', '--finer'); H = B['finer']['held_out_followed_pct']
    assert 'finer' not in A and A['setting'] == step.SETTING and B['setting'] == dict(step.SETTING, part=1.) and H[0] < H[1] and B['finer']['passes'] == 1 + (H[2] >= H[1]) and B['folded_pct'] == 0 and B['pieces_followed_before'] == A['pieces_followed_before'] < 75 and B['pieces_followed_after'] > 85
    F = [np.load(d / k / 'shift.npz') for k in ('one', 'two')]; assert F[1]['field'].shape[0] == B['finer']['passes'] * F[0]['field'].shape[0] and np.isclose(float(F[1]['dz']) * B['finer']['passes'], float(F[0]['dz'])) and B['move_vx_median'] > A['move_vx_median']


def L(): return step.Grid, step.middle, step.hold, step.SETTING


def test_the_finer_pass_gives_the_numbers_it_was_measured_with():
    """FINER: the same points through the program with which the figures of the finer pass were measured"""
    import finer; G, F, early, folded, other = finer.passes(L(), points(), 0, 340, 2); assert F.shape == (128, 9, 53) and early == folded == 0 and other == 1.33 and np.allclose(F.ravel()[::16001], FINER, atol=2e-5) and step.SETTING['angles'] == 64


def test_the_second_pass_follows_quick_waves_and_must_earn_its_place(monkeypatch):
    import finer; r = np.random.default_rng(7); n = 900; k, th, z = r.integers(8, 30, n), r.uniform(0, TAU, n), r.uniform(0, 280, n); i = np.repeat(np.arange(n), 20); t = th[i] + r.uniform(0, .4, len(i)); h = z[i] + r.uniform(0, 60, len(i)); wave = .3 * np.sin(14 * t); Q = t % TAU, h, k[i] + t / TAU - wave, i
    miss = [np.median(np.abs(G.at(F, *Q[:3]) - wave)) for G, F, *_ in (finer.passes(L(), Q, 0, 340, many) for many in (1, 2))]; assert miss[1] < .85 * miss[0] < .1
    # it is taken only if the held-out fifth of the pieces follows better after it; the turned pieces take as many passes
    see = iter([50., 60., 59.9]); monkeypatch.setattr(finer.Followed, '__init__', lambda s, *a: None); monkeypatch.setattr(finer.Followed, '__call__', lambda s, *a: next(see)); said = {}; go = lambda said: finer.solve(L(), points(), np.ones(300), 0, 340, None, 1., said)[1]
    F = go(said); assert said == dict(passes=1, held_out_followed_pct=[50., 60., 59.9], other_winding_pct=None) and F.shape == SHAPE and np.array_equal(F, go(said)); see = iter([50., 49., 70.])
    with pytest.raises(SystemExit, match='nothing is written'): go({})


FINER = [0.077409, -0.00666, -0.077333, 0.011178]


def test_a_fit_made_on_a_card_is_read_the_way_the_card_read_it(scroll, monkeypatch):
    """card_read.py steps in only where the file says that a card made the fit and the fit's own setting had the coarse lattice read directly"""
    d, _ = scroll; import card_read; did = []; monkeypatch.setattr(card_read, 'patch', lambda: did.append(1)); step.villa(str(d / 'villa')); on = dict(CONFIG, model_flow_field_direct_lr=True); json.dump({'control_points': [dict(z=float(z), y=float(y), x=float(x)) for z, y, x in CENTRE]}, open(d / 'line.json', 'w'))
    def read(cfg, cards): torch.save(dict(cfg=cfg, spiral_and_transform=dict(dr=torch.tensor(DR), bend=torch.from_numpy(BEND)), spiral_outward_sense='CW', z_begin=Z0, z_end=Z1, **({} if cards is None else dict(torch_cuda_rng_states=[torch.zeros(4, dtype=torch.uint8)] * cards))), d / 'c.ckpt'); did.clear(); step.load(str(d / 'c.ckpt'), str(d / 'line.json')); return len(did)
    assert [read(on, 1), read(on, 0), read(on, None), read(dict(on, model_flow_field_direct_lr=False), 2), read(CONFIG, 1)] == [1, 0, 0, 0, 0]
    s = dict(np.load(d / 'state.npz')); did.clear(); step.load(str(d / 'state.npz'), None); assert not did; s['config'] = np.array(json.dumps(dict(on, made_on='card'))); np.savez(d / 'card.npz', **s); step.load(str(d / 'card.npz'), None); assert did == [1]
