"""The whole way on made-up sheets written as a small zarr: no network. About a minute (longer when numba has to compile)."""
import csv, json, os, uuid
import numpy as np
import pytest
import tifffile

from cleanpieces import cli, pieces, rim, run, source

UM, N, HEIGHTS = 9.362, 256, (40, 90, 140, 190)


def write_zarr(path, a, chunk=64):
    os.makedirs(path)
    with open(os.path.join(path, '.zarray'), 'w') as f:
        json.dump(dict(zarr_format=2, shape=list(a.shape), chunks=[chunk] * 3, dtype='|u1', compressor=None, fill_value=0, filters=None, order='C'), f)
    for i in np.ndindex(*[(s - 1) // chunk + 1 for s in a.shape]):
        c = a[tuple(slice(k * chunk, (k + 1) * chunk) for k in i)]
        with open(os.path.join(path, '.'.join(map(str, i))), 'wb') as f: f.write(c.tobytes())


@pytest.fixture(scope='module')
def result(tmp_path_factory):
    d = tmp_path_factory.mktemp('sheets'); z, y, x = np.mgrid[:N, :N, :N]
    m = np.zeros((N, N, N), np.uint8)
    for h in HEIGHTS: m[np.abs(z - h - y / 12) < 2.6] = 255
    write_zarr(str(d / 'surface.zarr' / '0'), m); said = []
    go = lambda: run.run(str(d / 'surface.zarr'), [(0, N)] * 3, str(d / 'out'), um=UM, pictures=True, say=lambda *a: said.append(' '.join(map(str, a))))
    return d / 'out', go(), go, said


def test_four_sheets_come_back_as_four_patches(result):
    out, S, _, _ = result
    assert S['patches'] == 4 and S['joined_pieces'] == 4
    sheet = N * N * (1 + 1 / 144) ** .5 * (UM * 1e-4) ** 2                              # cm2 of one sheet
    assert .9 * 4 * sheet < S['cm2'] <= 1.01 * 4 * sheet
    assert os.path.getsize(out / 'cross_section.png') > 1000
    with open(out / 'pieces.csv') as f: rows = list(csv.DictReader(f))
    assert len(rows) == 4 and all(float(r['share_held']) > .9 and float(r['area_cm2']) > 0 for r in rows)


def test_the_patches_are_tifxyz_and_lie_on_the_sheets(result):
    out = result[0]
    for name in os.listdir(out / 'patches'):
        d = out / 'patches' / name; meta = json.loads((d / 'meta.json').read_text())
        x, y, z = (tifffile.imread(d / f'{k}.tif') for k in 'xyz')
        assert x.dtype == np.float32 and x.shape == y.shape == z.shape and meta['format'] == 'tifxyz' and meta['type'] == 'seg'
        v = z >= 0; assert v.any() and ((x == -1) == ~v).all() and ((y == -1) == ~v).all()
        off = np.abs(z[v] - y[v] / 12 - np.array(HEIGHTS)[:, None]).min(0); assert off.max() < 2
        step = np.linalg.norm(np.diff(np.stack([x, y, z], -1), axis=0), axis=2)[v[1:] & v[:-1]]; assert abs(np.median(step) - 10) < 1
        assert np.allclose(meta['bbox'], [[x[v].min(), y[v].min(), z[v].min()], [x[v].max(), y[v].max(), z[v].max()]])


def test_meta_has_a_canonical_uuid_and_the_measured_scale(result):
    out = result[0]; seen = set()
    for name in os.listdir(out / 'patches'):
        d = out / 'patches' / name; meta = json.loads((d / 'meta.json').read_text())
        assert str(uuid.UUID(meta['uuid'])) == meta['uuid'] and meta['uuid'] == str(uuid.uuid5(uuid.NAMESPACE_OID, meta['name'])) and name == meta['name'] + '.tifxyz'
        seen.add(meta['uuid']); P = np.stack([tifffile.imread(d / f'{k}.tif') for k in 'xyz'], -1).astype(float); v = P[..., 0] != -1
        for k, axis in enumerate((1, 0)):                                                   # scale is [columns, rows]
            a = [slice(None)] * 2; b = [slice(None)] * 2; a[axis], b[axis] = slice(1, None), slice(None, -1)
            step = np.median(np.linalg.norm(P[tuple(a)] - P[tuple(b)], axis=-1)[v[tuple(a)] & v[tuple(b)]])
            assert meta['scale'][k] == pytest.approx(1 / step, rel=1e-9)
    assert len(seen) == 4


def test_rim_rule_on_made_up_surroundings():
    n = 40; near = np.zeros((4, n, n), bool); E = np.zeros((2, n // 2, n // 2), bool); E[:, :, 14:] = True   # the scan is empty from x = 448 on
    W = (near, np.zeros_like(E), E, 0); N = np.tile([1., 0., 0.], (2, 1)); P = np.array([[400., 100., 30.], [100., 100., 30.]])
    assert rim.on_rim(P, N, W).tolist() == [True, False]                                    # near the empty part with no sheet beyond: rim
    near[:, 6, 28:36] = True                                                                # a sheet follows outwards: no rim
    assert rim.on_rim(P, N, W).tolist() == [False, False]


def test_a_second_run_takes_the_finished_block_from_disk(result):
    out, S, go, said = result; said.clear(); again = go()
    assert any('cut before' in s for s in said) and not any('read ' in s for s in said)
    assert again['patches'] == S['patches'] and again['cm2'] == S['cm2']


def test_blocks_of_a_box():
    shape = (20840, 8387, 8387)
    assert run.blocks([(10336, 10784), (3616, 4064), (4512, 4960)], shape) == [(10304, 3584, 4480)]
    assert run.blocks([(0, 100), (400, 500), (8300, 8387)], shape) == [(0, 0, 8064), (0, 448, 8064)]
    assert cli.box_of('1:2,3:4,5:6') == [(1, 2), (3, 4), (5, 6)]


def test_a_box_cuts_patches_off():
    z, y = np.meshgrid(np.arange(0., 50, 10), np.arange(0., 50, 10), indexing='ij'); P = np.stack([z, y, np.full_like(z, 5)], -1)
    assert pieces.in_box(P, np.array([(0, 50), (0, 50), (0, 10)])).all()
    assert pieces.in_box(P, np.array([(0, 20), (0, 50), (0, 10)])).sum() == 8


def test_sheets_that_cross_two_blocks_are_joined(tmp_path):
    wide = 640; z, y, x = np.mgrid[:128, :N, :wide]                                       # two blocks side by side along x
    m = np.zeros(z.shape, np.uint8)
    for h in (30, 80): m[np.abs(z - h - y / 12) < 2.6] = 255
    write_zarr(str(tmp_path / 'surface.zarr' / '0'), m)
    S = run.run(str(tmp_path / 'surface.zarr'), [(0, 128), (0, N), (0, wide)], str(tmp_path / 'out'), um=UM, pictures=False, say=lambda *a: None)
    sheet = wide * N * (1 + 1 / 144) ** .5 * (UM * 1e-4) ** 2
    assert S['blocks'] == 2 and S['joined_pieces'] == 2                                  # each sheet stays one piece across the two blocks
    with open(tmp_path / 'out' / 'pieces.csv') as f: rows = list(csv.DictReader(f))
    assert {(r['long_piece'], r['block_x']) for r in rows} == {(p, b) for p in ('0', '1') for b in ('0', '448')}
    assert .7 * 2 * sheet < S['cm2'] <= 1.01 * 2 * sheet                                 # the overlap is counted once; a flat grid may leave gaps
    two = run.run(str(tmp_path / 'surface.zarr'), 'whole', str(tmp_path / 'two'), um=UM, pictures=False, say=lambda *a: None, jobs=2)          # both at the same time, the whole array: the same files
    assert two['cm2'] == S['cm2'] and (tmp_path / 'two' / 'pieces.csv').read_bytes() == (tmp_path / 'out' / 'pieces.csv').read_bytes()
    C = json.loads((tmp_path / 'out' / 'same_windings.json').read_text())['collections']
    assert len(C) == 2 and S['same_winding_collections'] == 2                              # one a joined piece, a point for each of its patches, all on one sheet
    for c in C.values():
        P = np.array([q['p'] for q in c['points'].values()]); off = np.abs(P[:, 2] - P[:, 1] / 12 - np.array([30, 80])[:, None])
        assert len(P) >= 2 and off.max(1).min() < 2 and P[:, 0].min() < 448 < P[:, 0].max()


def test_a_stretched_patch_goes_and_what_only_it_held_together_comes_apart():
    from cleanpieces import stretch
    def flat(x0, columns, step):                                                            # a level sheet, its points `step` voxels apart along the rows
        g = np.zeros((12, columns, 3), np.float32); g[..., 0] = x0 + step * np.arange(columns); g[..., 1] = 100 + 10 * np.arange(12)[:, None]; g[..., 2] = 500; return g
    row = lambda g, long_, a: dict(g=g, long_piece=long_, long_cm2=1., area_cm2=a)
    P = [row(flat(100, 10, 10), 3, .5), row(flat(195, 10, 14), 3, .2), row(flat(326, 10, 10), 3, .26), row(flat(421, 10, 10), 3, .04), row(flat(900, 10, 10), 8, .3)]
    Q, note = stretch.take_out([dict(p) for p in P], lambda *a: None)
    assert note['patches'] == 1 and note['cm2'] == .2 and note['new_parts'] == 1 and len(Q) == 4
    assert [q['long_piece'] for q in Q] == [3, 9, 9, 8] and np.allclose([q['long_cm2'] for q in Q], [.5, .3, .3, 1.])
    Q, note = stretch.take_out([dict(p) for p in P[:1] + P[2:]], lambda *a: None); assert note['patches'] == 0 and len(Q) == 4


def test_a_finer_scan_is_read_like_a_scan_of_the_same_size(tmp_path):
    """the scan's address may end with the level that has the prediction's voxels: the rim and the empty places come out the same"""
    import json

    def put(address, A):                                                                    # a small zarr, one chunk, not compressed
        address.mkdir(parents=True); (address / '0.0.0').write_bytes(A.astype('u1').tobytes())
        (address / '.zarray').write_text(json.dumps(dict(zarr_format=2, shape=A.shape, chunks=A.shape, dtype='|u1', compressor=None, fill_value=0, filters=None, order='C')))
    n = 512; coarse = np.zeros((n // 32,) * 3, bool); coarse[:, 4:12, 3:11] = True          # papyrus in the middle, nothing around it
    sheet = np.zeros((n // 16,) * 3, bool); sheet[:, 10:22, 9:19] = True
    put(tmp_path / 'm7' / '4', sheet); put(tmp_path / 'same' / '5', coarse); put(tmp_path / 'fine' / '5', coarse.repeat(4, 0).repeat(4, 1).repeat(4, 2))
    box = np.array([[250, 420], [0, n], [0, n]]); same, fine = str(tmp_path / 'same'), str(tmp_path / 'fine') + '/2'
    assert source.scan_level(same) == (same, 0) and source.scan_level(fine)[1] == 2
    a, b = (rim.around(str(tmp_path / 'm7') + '/0', s, box) for s in (same, fine))
    assert a[3] == b[3] and all((x == y).all() for x, y in zip(a[:3], b[:3])) and a[2].any() and not a[2].all()
    p = np.random.default_rng(0).uniform((0, 0, 250), (n - 1, n - 1, 419), (400, 3)); e, f = (run.seen_by(s, box, print) for s in (same, fine))
    assert [e(q[None]) for q in p] == [f(q[None]) for q in p] == [not coarse[tuple((q[::-1] // 32).astype(int))] for q in p]
