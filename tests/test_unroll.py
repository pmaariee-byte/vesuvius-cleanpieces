"""The one command (fit/unroll.py) and the public fibre strips it fetches (fit/parts/strips.py): made-up strips in the layout of the public set, and the order of the steps with every program stood in for. Nothing is fetched and nothing is fitted."""
import importlib.util, io, json, os, pathlib, subprocess, sys, zipfile

import numpy as np
import pytest

tifffile = pytest.importorskip('tifffile'); pytest.importorskip('numba')
FIT = pathlib.Path(__file__).resolve().parent.parent / 'fit'; sys.path.insert(0, str(FIT / 'parts'))
import strips  # noqa: E402

spec = importlib.util.spec_from_file_location('unroll', FIT / 'unroll.py'); unroll = importlib.util.module_from_spec(spec); spec.loader.exec_module(unroll)


def strip(z0, columns, x=500., rows_along=False):
    """a strip as in the public set: 25 points across the fibre 5 voxels apart, a point every 4 voxels along it -> z, y, x"""
    r, c = np.mgrid[:25, :columns]; g = np.stack([z0 + 4. * c, 700 + 5. * r, x + .01 * c], -1).astype(np.float32); g[3, 4] = -1; return g.transpose(1, 0, 2) if rows_along else g


def test_strips_are_fetched_thinned_and_cut(tmp_path):
    A = {101: strip(900, 600), 102: strip(1240, 40, 800., True), 103: strip(1000, 60), 201: strip(3000, 60), 202: strip(1000, 60, 900.)}          # 101 runs through the whole window, 102 reaches in, 103 is flagged, 201 lies elsewhere
    d = tmp_path / 'P'; (d / 'strips').mkdir(parents=True); (d / 'P_strip_flags.tsv').write_text('id\tin_clean_set\ta\tb\tzero_cell_frac\n101\t1\t-\t-\t0.0\n102\t1\t-\t-\t0.09\n103\t1\t-\t-\t0.1\n201\t1\t-\t-\t0\n202\t0\t-\t-\t0\n')
    for b in (0, 1):
        with zipfile.ZipFile(d / 'strips' / f'{b:02d}.zip', 'w') as z:
            for n, g in A.items():
                if n // 100 - 1 != b: continue
                q = g[g[..., 0] >= 0]; z.writestr(f'P_strip_{n}/meta.json', json.dumps(dict(bbox=[q.min(0)[::-1].tolist(), q.max(0)[::-1].tolist()]))); z.writestr(f'P_strip_{n}/trace.json', json.dumps(dict(fiber_along='rows' if g.shape[1] == 25 else 'columns')))
                for i, k in enumerate('zyx'): m = io.BytesIO(); tifffile.imwrite(m, g[..., i]); z.writestr(f'P_strip_{n}/{k}.tif', m.getvalue())
    said = []; f = str(tmp_path / 'P_z1000.sz'); strips.cut('P', 1000, 300, 8., f, address=tmp_path.as_uri() + '/', workers=1, zips=2, say=lambda *a, **k: said.append(a[0])); P, h = strips.read(f)
    assert '2 are flagged' in said[0] and (h['scroll'], h['z'], h['height'], h['voxel_um'], h['n']) == ('P', 1000, 300, 8., len(P)) and 'praveenperera, CC BY-NC 4.0' in h['licence']
    assert len(P) == 2 and all(g.shape[0] == 7 for _, g, _ in P)          # 101 in one stretch, for its first 53 steps of 20 voxels hold the whole window; the end of 102
    g = P[0][1]; ok = g[..., 0] >= 0; assert g[ok][:, 0].min() == 1000 and g[ok][:, 0].max() == 1280 and np.allclose(np.diff(g[2, 5:20, 0]), 20) and np.allclose(np.diff(g[:, 6, 1]), 20) and np.isclose(P[0][2], 6 * 14 * 400 * .008 ** 2 / 100)
    long = str(tmp_path / 'long.sz'); strips.cut('P', 900, 2400, 8., long, order=[1, 0], address=tmp_path.as_uri() + '/', workers=1, zips=2, say=lambda *a, **k: None); Q = [g for _, g, _ in strips.read(long)[0]]
    assert [q.shape[1] for q in Q] == [12, 54, 54, 14, 8] and np.array_equal(Q[1][:, -1], Q[2][:, 0]) and Q[0][0, 0, 0] == 3000 and [strips.read(long)[1][k] for k in ('zips', 'grids')] == [[1, 0], [1, 4]]          # 101 in three stretches that share their end points; the second zip first, as asked
    with pytest.raises(SystemExit, match='no fibre strip'): strips.cut('P', 5000, 300, 8., f, address=tmp_path.as_uri() + '/', workers=1, zips=2, say=lambda *a, **k: None)


def test_help_names_what_a_reader_must_know():
    r = subprocess.run([sys.executable, str(FIT / 'unroll.py'), '--help'], capture_output=True, text=True, encoding='utf-8'); assert r.returncode == 0
    for word in ('--only', '--try', '--fit', '--steps', 'praveenperera, CC BY-NC 4.0', '10,000 steps', '16 GB', 'as root'): assert word in r.stdout, word


none = []          # filled: slices that no test sheet reaches


@pytest.fixture
def plan(tmp_path, monkeypatch):
    """unroll.py with its programs stood in for: every call is written down, and leaves the files that the real program leaves"""
    calls = []

    def run(*a, **k):
        a = [str(x) for x in a]; calls.append(a); n = os.path.basename(a[1]) if len(a) > 1 else ''
        if '-c' in a and 'strips.cut' in a[2]: open(json.loads(a[5])[3], 'wb').write(b'strips')
        if n == 'fit_cpu.py':
            o = a[a.index('--out') + 1] + '/out'; arm = a[a.index('--arm') + 1]; s = int(a[a.index('--steps') + 1]); os.makedirs(o, exist_ok=True); first = not os.path.exists(o + '/begun'); open(o + '/begun', 'w').close()
            if stop[1:] or first and stop: json.dump(dict(steps=s, why_ended=stop[0]), open(o + '/scores.json', 'w')); return 1
            json.dump(dict(steps=s, slab=dict(pieces=7 * (arm in ('both', 'pieces')), strips=9 * (arm in ('both', 'strips')), strips_from='AFV'), looks={} if none else {str(s): {arm: dict(share=60.5, patches=3)}}, surfaces=dict(windings=[10, 12], empty=[11])), open(o + '/scores.json', 'w')); open(o + '/state.npz', 'wb').close(); open(o + '/windings.zip', 'wb').write(b'20')
        if n == 'last_step.py': o = a[a.index('--out') + 1]; json.dump(dict(**(dict(test_sheets=0) if none else dict(test_sheets=3, sheets_before=60.5, sheets_after=70.5)), windings=3, written_every_voxels=10), open(o + '/last_step.json', 'w')); open(o + '/windings.zip', 'wb').write(b'10')
        return 0
    stop = []; monkeypatch.setattr(unroll, 'LINUX', True); monkeypatch.setattr(unroll, 'memory', lambda: 15.6); monkeypatch.setattr(unroll, 'processors', lambda: 4); monkeypatch.setattr(unroll, 'run', run); monkeypatch.setattr(unroll, 'MARK', str(tmp_path / 'env' / 'is')); monkeypatch.setattr(unroll, 'MADE', (str(tmp_path / 'res'), str(tmp_path / 'atlas.npz'))); monkeypatch.setattr(unroll, 'VENV', str(tmp_path / 'none')); monkeypatch.setattr(unroll.time, 'sleep', lambda s: None); (tmp_path / 'P.parquet').write_bytes(b'pack')
    names = lambda: [os.path.basename(c[1]) if c[1].endswith('.py') else 'cut' if 'strips.cut' in c[2] else '-' for c in calls if len(c) > 2]
    return lambda *a: unroll.main(['PHerc1218', '--z', '9500', '--out', str(tmp_path / 'out'), *a]), calls, names, stop, tmp_path


def test_the_whole_way(plan, monkeypatch, capsys):
    go, calls, names, stop, d = plan; n = iter(range(100)); monkeypatch.setattr(unroll, 'received', lambda: next(n) * 10 ** 9); stop.append('exit code 1'); (d / 'res').mkdir(); (d / 'atlas.npz').write_bytes(b'another window')
    assert go('--pack', str(d / 'P.parquet')) == 0; n = [x for x in names() if x != '-']; assert n == ['cut', 'fit_cpu.py', 'fit_cpu.py', 'last_step.py']          # stopped once, started again by itself
    f = next(c for c in calls if 'fit_cpu.py' in c[1]); v = lambda k: f[f.index(k) + 1]; assert (v('--arm'), v('--z'), v('--steps'), v('--sense'), v('--seed'), v('--height')) == ('both', '9500', '10000', 'CW', '1', '1000') and '--try' not in f and not (d / 'res').exists() and not (d / 'atlas.npz').exists()
    R = json.loads((d / 'out' / 'unroll.json').read_text()); assert (R['test_sheets_after_the_fit'], R['test_sheets_after_the_last_step'], R['given'], R['points_every_voxels'], R['strips_from'], R['steps']) == (60.5, 70.5, 'pieces and strips', 10, 'AFV', 10000) and len(R['pack']['sha256']) == 64
    assert R['fetched_gb'] == dict(pack=1, strips=1, fit=1, last_step=1, all=9) and 'over the network, in GB: pack 1.0, strips 1.0, fit 1.0, last step 1.0, all 9.0' in capsys.readouterr().out          # what came in, part by part
    with pytest.raises(SystemExit, match='finished already'): go()


def test_too_little_memory_is_said_at_once(plan, monkeypatch, capsys):
    go, calls, names, stop, d = plan; monkeypatch.setattr(unroll, 'memory', lambda: 7.76)
    with pytest.raises(SystemExit) as e: go('--only', 'strips')
    assert e.value.code == 2 and not calls and 'this machine has 7.8 GB of memory, 16 GB are needed' in capsys.readouterr().out          # before anything is fetched
    monkeypatch.setenv('ANY_MEMORY', '1'); stop.append('strips ended before step 10000 (the machine ran out of memory, signal 15)')
    with pytest.raises(SystemExit) as e: go('--only', 'strips')
    out = capsys.readouterr().out; assert e.value.code == 2 and [x for x in names() if x != '-'].count('fit_cpu.py') == 1 and 'the machine ran out of memory: it has 7.8 GB' in out and 'saved state' not in out          # not started a second time


def test_another_system_is_told_at_once(plan, monkeypatch, capsys):
    go, calls, names, stop, d = plan; monkeypatch.setattr(unroll, 'LINUX', False)
    with pytest.raises(SystemExit) as e: go()
    assert e.value.code == 2 and not calls and 'this is not a Linux machine' in capsys.readouterr().out


def test_names_and_files_are_looked_at_first(plan, capsys):
    go, calls, names, stop, d = plan; assert [unroll.scroll_name(s) for s in ('PHerc1218', 'PHerc. 1218', '1218', 'pherc1218')] == ['PHerc1218'] * 4 and not set(unroll.TOO_LARGE) & set(unroll.SCROLLS)
    for a, says in ((['PHerc. 0268'], 'needs 17.7 GB of memory'), (['PHerc1218', '--fit', str(d / 'no.npz')], 'no.npz is not there'), (['1447'], 'add --only pieces')):
        with pytest.raises(SystemExit) as e: unroll.main([*a, '--out', str(d / 'out')])
        assert e.value.code == 2 and not calls and says in capsys.readouterr().err


def test_few_processors_are_only_a_warning(plan, monkeypatch, capsys):
    go, calls, names, stop, d = plan; monkeypatch.setattr(unroll, 'processors', lambda: 2); assert go('--only', 'strips') == 0; assert 'this machine has 2 processors' in (o := capsys.readouterr().out) and 'about 2 times as long, 14 to 56 hours' in o


def test_the_memory_of_a_container_counts(monkeypatch):
    files = {'/proc/meminfo': 'MemTotal:       32867364 kB\nMemFree: 1 kB\n', '/sys/fs/cgroup/memory.max': str(8 << 30)}

    def opened(f, *a, **k):
        if f in files: return io.StringIO(files[f])
        raise OSError(f)
    monkeypatch.setattr(unroll, 'open', opened, raising=False); assert unroll.memory() == 8
    files['/sys/fs/cgroup/memory.max'] = 'max\n'; assert round(unroll.memory(), 1) == 31.3
    files.clear(); assert unroll.memory() == 0


def test_a_fit_that_does_not_get_on_is_not_started_for_ever(plan, capsys):
    go, calls, names, stop, d = plan; stop[:] = ['Traceback (most recent call last):\nValueError: no', 'always']
    with pytest.raises(SystemExit) as e: go('--only', 'strips')
    out = capsys.readouterr().out; assert e.value.code == 2 and names().count('fit_cpu.py') == 2 and 'the fit stopped before its end: ValueError: no' in out and 'nothing had been saved yet' in out


def test_slices_without_a_test_sheet_come_to_their_end(plan, monkeypatch, capsys):
    go, calls, names, stop, d = plan; none.append(1)
    try: assert go('--pack', str(d / 'P.parquet')) == 0
    finally: none.clear()
    R = json.loads((d / 'out' / 'unroll.json').read_text()); assert R['test_sheets'] == 0 and R['test_sheets_after_the_last_step'] is None and R['windings'] == 3 and 'no public test sheet reaches these slices' in capsys.readouterr().out


def test_without_the_pieces_nothing_of_them_is_read(plan):
    go, calls, names, stop, d = plan; assert go('--only', 'strips', '--try') == 0; n = [x for x in names() if x != '-']; assert n == ['cut', 'fit_cpu.py']; f = calls[-1]; assert f[3] == 'none' and f[f.index('--steps') + 1] == '6' and '--try' in f
    R = json.loads((d / 'out' / 'unroll.json').read_text()); assert R['trial'] and 'pack' not in R and 'last_step' not in R and R['windings'] == 2 and (d / 'out' / 'windings.zip').read_bytes() == b'20'


def test_a_finished_fit_only_gets_the_last_step(plan):
    go, calls, names, stop, d = plan; f = str(d / 'state.npz'); open(f, 'wb').close(); assert go('--fit', f, '--pack', str(d / 'P.parquet')) == 0; assert [x for x in names() if x not in ('-', 'cut')] == ['last_step.py']; c = calls[-1]; assert c[2] == f and c[c.index('--pieces') + 1] == str(d / 'P.parquet') and '--score' in c
    with pytest.raises(SystemExit): go('--fit', f, '--only', 'none')


def test_a_scroll_without_public_strips_says_what_to_do():
    r = subprocess.run([sys.executable, str(FIT / 'unroll.py'), 'PHerc1447', '--z', '5500'], capture_output=True, text=True, encoding='utf-8'); assert r.returncode == 2 and 'no public fibre strips of PHerc1447: add --only pieces' in r.stderr


def test_the_stored_order_of_the_strips_is_whole():
    d = json.loads((FIT / 'strips_order.json').read_text(encoding='utf-8')); w = [k for k in d if k != 'what']; assert w and all(sorted(d[k]) == list(range(100)) for k in w)
