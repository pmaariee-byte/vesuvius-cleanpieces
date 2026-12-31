"""One scroll's pack of pieces -> a folder with everything the organisers' spiral fit reads, for one window of slices.

    python fit/make_inputs.py PHerc1218.parquet --z 14500:15500 --out DATASET

No graphics card is needed. The folder then holds
    verified_patches/      the pieces' patches in the window, as tifxyz folders
    same_windings.json     which of them lie on one winding
    outer_shell.tifxyz/    the outside of the roll, from the masked scan
    umbilicus.json         the centre line
    lasagna/               the organisers' normals and density in the window
    spiral-inputs.json     villa's input manifest
    settings.json          the settings of fit_scroll.py, but for the learning rate, which falls there over the second half of the steps and stays the same here
    fit.sh                 first puts the patches and the shell into villa's object store, then starts the fit
It is made for villa commit ecd2c46e (December 2026)."""
import argparse, json, os, sys, time, uuid
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import requests
from numcodecs import Blosc
from scipy import ndimage as nd

from cleanpieces import packs, pieces, ties
from cleanpieces.run import measured_scale

HERE = os.path.dirname(os.path.abspath(__file__))
F = 16                                              # the shell is read off the masked scan at level 4, 16 voxels a point
LAS = 4                                             # normals and density have a point every 4 voxels
MARGIN = 192                                        # slices of shell below and above the window


def get(url, missing_ok=False):
    for i in range(8):
        try:
            r = requests.get(url, timeout=120)
            if r.status_code == 200: return r.content
            if missing_ok and r.status_code in (403, 404): return None
        except requests.RequestException: pass
        time.sleep(1 + i)
    raise SystemExit(f'could not read {url}')


def write_json(path, what):
    with open(path, 'w', encoding='utf-8', newline='\n') as f: json.dump(what, f, indent=1)


def write_tifxyz(folder, X, name, um, **more):
    """X: (rows, columns, 3) x y z in voxels, -1 = no point"""
    p = X[X[..., 2] > 0]; os.makedirs(folder, exist_ok=True)
    meta = dict(type='seg', format='tifxyz', uuid=str(uuid.uuid5(uuid.NAMESPACE_OID, name)), name=name, scale=measured_scale(X), bbox=[p.min(0).tolist(), p.max(0).tolist()], voxel_um=um, **more)
    for f, b in pieces.tifxyz(X.astype(np.float32), meta).items():
        with open(os.path.join(folder, f), 'wb') as h: h.write(b)


def centre_line(url):
    d = json.loads(get(url)); return np.array(sorted((p['z'], p['y'], p['x']) for p in d.get('control_points', d)), float)


def at(line, z): return [np.interp(z, line[:, 0], line[:, i]) for i in (1, 2)]


def window_patches(pack, row, scroll, z0, z1):
    """the pack's patches with their points in the window; a patch needs 0.005 cm2 and four points there"""
    H = packs.head(pack); out = []
    if H['scroll'] != scroll or abs(float(H['voxel_um']) - row['um']) > .01: raise SystemExit('the pack is not of this scan')
    for p in packs.read(pack, ((z0, z1), *packs.WHOLE[1:]), .005):
        X = p['g']; X[~((X >= 0).all(-1) & (X[..., 2] >= z0) & (X[..., 2] < z1))] = -1; V = X[..., 2] > 0; r, c = np.flatnonzero(V.any(1)), np.flatnonzero(V.any(0))
        if V.sum() < 4: continue
        X = X[r[0]:r[-1] + 1, c[0]:c[-1] + 1]
        if min(X.shape[:2]) >= 2: out.append(dict(name=p['name'], long_piece=p['long_piece'], g=X))
    return out


def lasagna(url, out, z0, z1):
    """the chunks of normals and density that touch the window, as they are -> density there, its first index"""
    base = url.rsplit('/', 1)[0] + '/'; man = json.loads(get(url)); os.makedirs(out, exist_ok=True); write_json(os.path.join(out, url.rsplit('/', 1)[1]), man)
    if isinstance(man.get('provenance'), str) and man['provenance']:
        with open(os.path.join(out, man['provenance']), 'wb') as f: f.write(get(base + man['provenance']))
    todo = []; G = first = None
    for n in ('nx', 'ny', 'grad_mag'):
        p = man['groups'][n]['zarr']; m = json.loads(get(f'{base}{p}/.zarray')); os.makedirs(os.path.join(out, p), exist_ok=True); write_json(os.path.join(out, p, '.zarray'), m)
        c, s, sep = m['chunks'], m['shape'], m.get('dimension_separator', '.'); a, b = (z0 - 8) // LAS // c[0], (z1 + 8) // LAS // c[0]
        if n == 'grad_mag': G = np.zeros(((b - a + 1) * c[0], -(-s[1] // c[1]) * c[1], -(-s[2] // c[2]) * c[2]), np.uint8); first = a * c[0]
        todo += [(n, p, sep, m, a, (z, y, x)) for z in range(max(a, 0), b + 1) for y in range(-(-s[1] // c[1])) for x in range(-(-s[2] // c[2]))]
    dec = Blosc().decode; size = []

    def one(t):
        n, p, sep, m, a, q = t; name = sep.join(map(str, q)); b = get(f'{base}{p}/{name}', missing_ok=True)
        if b is None: return
        f = os.path.join(out, p, *name.split('/')); os.makedirs(os.path.dirname(f), exist_ok=True); size.append(len(b))
        with open(f, 'wb') as h: h.write(b)
        if n == 'grad_mag':
            c = m['chunks']; k = (q[0] - a) * c[0], q[1] * c[1], q[2] * c[2]
            G[k[0]:k[0] + c[0], k[1]:k[1] + c[1], k[2]:k[2] + c[2]] = np.frombuffer(b if m['compressor'] is None else dec(b), np.uint8).reshape(c)
    with ThreadPoolExecutor(32) as ex: list(ex.map(one, todo))
    print(f'normals and density: {len(size)} chunks, {sum(size) / 1e6:.0f} MB'); return G, first


def spacing(G, first, line, zm):
    """the distance of two windings to start from, and the outer radius: the density added up along 360 rays from the centre line on the middle slice"""
    im = G[int(round((zm - 1.5) / LAS)) - first].astype(np.float32); cy, cx = [(v - 1.5) / LAS for v in at(line, zm)]
    a = np.linspace(0, 2 * np.pi, 360, endpoint=False)[:, None]; r = np.arange(0, max(im.shape), 1.)[None]
    v = nd.map_coordinates(im, [cy + r * np.sin(a), cx + r * np.cos(a)], order=0, mode='constant'); last = np.array([np.flatnonzero(x > 0).max() if (x > 0).any() else 0 for x in v])
    turns = float(((v[:, 1:] + v[:, :-1]) / 2 * LAS).sum(1).mean()) / 1000; rim = float(last.mean()) * LAS; rim90 = float(np.percentile(last, 90)) * LAS
    return round(rim / (.70 * turns * 256.8 / 230.7), 1), rim90      # the factors: turns counted on PHerc. 0125 against this sum there


def outer_shell(row, line, z0, z1):
    """the outside of the largest body in the masked scan -> grid (slices, 721 directions, 3) x y z, mean radius in the window"""
    a, b = max((z0 - MARGIN) // F, 0), min((z1 + MARGIN) // F + 1, row['shape'][0] // F); C = 128; side = -(-max(row['shape'][1:]) // F); n = -(-side // C)
    V = np.zeros((((b - 1) // C - a // C + 1) * C, n * C, n * C), np.uint8)

    def one(q):
        r = get(f"{row['scan']}/4/{q[0]}/{q[1]}/{q[2]}", missing_ok=True)
        if r is not None: k = (q[0] - a // C) * C; V[k:k + C, q[1] * C:(q[1] + 1) * C, q[2] * C:(q[2] + 1) * C] = np.frombuffer(r, np.uint8).reshape(C, C, C)
    m = json.loads(get(row['scan'] + '/4/.zarray')); assert m['chunks'] == [C] * 3 and m['compressor'] is None and m.get('dimension_separator') == '/', 'the scan is stored in another way than expected'
    with ThreadPoolExecutor(8) as ex: list(ex.map(one, [(z, y, x) for z in range(a // C, (b - 1) // C + 1) for y in range(n) for x in range(n)]))
    V = V[a - a // C * C:][:b - a, :side, :side]; th = np.linspace(0, 2 * np.pi, 720, endpoint=False); rr = np.arange(0, side * .9, .5); zs = (a + np.arange(b - a)) * F + (F - 1) / 2; R = []
    for z, im in zip(zs, V):
        cy, cx = [(v - (F - 1) / 2) / F for v in at(line, z)]
        m = nd.binary_fill_holes(nd.binary_closing(nd.binary_opening(im > 0), iterations=3)); lab, k = nd.label(m)
        if not k: raise SystemExit(f'the scan is empty at slice {z:.0f}: choose another window')
        m = lab == 1 + np.argmax(np.bincount(lab.ravel())[1:])
        v = nd.map_coordinates(m.astype(np.uint8), [cy + rr * np.sin(th)[:, None], cx + rr * np.cos(th)[:, None]], order=0, mode='constant')
        R.append(nd.median_filter(np.where(v.any(1), rr[v.shape[1] - 1 - np.argmax(v[:, ::-1], 1)], 0), 9, mode='wrap'))
    R = nd.median_filter(np.array(R), size=(5, 1), mode='nearest') * F; R = np.c_[R, R[:, 0]]; th = np.r_[th, 2 * np.pi]; cy, cx = at(line, zs)
    X = np.stack([cx[:, None] + R * np.cos(th), cy[:, None] + R * np.sin(th), np.repeat(zs[:, None], len(th), 1)], -1)
    return X, float(R[(zs >= z0) & (zs < z1)].mean())


def settings(z0, z1, steps, dr, rim90, winding):
    """those of fit_scroll.py; villa has no setting for the falling learning rate there"""
    return dict(
        z_begin=z0, z_end=z1, optimizer_num_training_steps=steps, loss_start_patch_dt=int(steps * .6), optimizer_exp_lr_schedule=False, optimizer_learning_rate=6e-05, optimizer_random_seed=1,
        dense_spacing_mode='grad_mag', model_initial_dr_per_winding=dr, model_flow_bounds_radius=max(3200, int(1.15 * rim90)),
        shell_outer_winding_idx=winding, model_gap_expander_num_windings=winding, model_gap_expander_capacity_windings=winding + 4,
        input_use_verified_patches=True, patch_erode_patches=0, loss_weight_patch_radius=4.0, loss_weight_patch_dt=2.0, sample_count_patches_per_step=2880, sample_count_patches_per_step_for_dt=1920,
        sample_count_points_per_patch=100, theta_crossing_map_update_interval=400, input_use_patch_overlaps=False,
        input_use_outer_shell=True, loss_weight_shell_outer=1.0, input_use_winding_inference=False, input_use_fibers=False, input_use_fiber_directions=False,
        input_use_tracks=False, loss_weight_track_radius=0.0, loss_weight_track_dt=0.0, track_exclusion_radius=0.0, track_max_track_crossing_per_step=0, track_crossing_precompute_max=0,
        input_use_pcl_absolute=False, input_use_pcl_relative=False, input_use_pcl_same_winding=False, input_use_pcl_drawn_control_points=False)


FIT = '''#!/usr/bin/env bash
# bash fit.sh /path/to/villa      villa at commit ecd2c46e, its spiral-fitting environment active, vc_object_ingest on the PATH (or named in INGEST)
set -e
cd "$(dirname "$0")"; VILLA=${{1:-../villa}}; INGEST=${{INGEST:-vc_object_ingest}}; A="--db dataset.vcobj --author ${{USER:-me}} --volume-uuid {volume} --scale-factor 1 --derive-uuids {space}"
if [ ! -e dataset.vcobj ]; then
  $INGEST $A --surface verified_patches --point-collections same_windings.json
  $INGEST $A --tag spiral-outer-shell --surface outer_shell.tifxyz
fi
FIT_SPIRAL_OUT_DIR="$PWD/fit" FIT_SPIRAL_CONFIG_OVERRIDES="$(cat settings.json)" python "$VILLA/spiral-fitting/fit_spiral.py" --inputs spiral-inputs.json --object-store dataset.vcobj --cache "$PWD/cache"
'''


def main(argv=None):
    A = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); S = json.load(open(os.path.join(HERE, 'inputs.json'), encoding='utf-8'))
    A.add_argument('pack', help="the scroll's pack of pieces, PHerc....parquet"); A.add_argument('--z', required=True, help='first:last slice of the window, for example 14500:15500'); A.add_argument('--out', required=True, help='the folder to make; must not exist yet')
    A.add_argument('--scroll', choices=sorted(S), help="default: the name of the pack's file"); A.add_argument('--steps', type=int, default=10000); A.add_argument('--sense', choices=['CW', 'ACW'], help="how the roll turns outwards; default: what the organisers' catalogue gives")
    a = A.parse_args(argv); scroll = a.scroll or os.path.basename(a.pack).split('.')[0]
    if scroll not in S: A.error(f'{scroll} is not one of ' + ' '.join(sorted(S)))
    row = S[scroll]; z0, z1 = map(int, a.z.split(':')); sense = a.sense or row['sense']
    if not 0 <= z0 < z1 <= row['shape'][0]: A.error(f"the scroll has slices 0 to {row['shape'][0]}")
    if not sense: A.error(f"the organisers' catalogue does not say how {scroll} turns: give --sense CW or --sense ACW")
    if os.path.exists(a.out): A.error(f'{a.out} is there already')
    P = window_patches(a.pack, row, scroll, z0, z1)
    if not P: raise SystemExit('the pack has no patch in this window')
    line = centre_line(row['centre_line']); tmp = a.out + '.part'; os.makedirs(tmp); at_ = lambda *n: os.path.join(tmp, *n)
    for p in P: write_tifxyz(at_('verified_patches', p['name'] + '.tifxyz'), p['g'], p['name'], row['um'], long_piece=p['long_piece'])
    n = ties.write(at_('same_windings.json'), P); print(f'{len(P):,} patches, {n:,} joined pieces with two patches or more')
    write_json(at_('umbilicus.json'), dict(control_points=[dict(z=z, y=y, x=x) for z, y, x in line.tolist()], source=row['centre_line']))
    if 'githubusercontent' in row['centre_line']:                      # Alexey Drobkov's lines, MIT: his licence goes with them
        with open(at_('umbilicus.LICENSE.txt'), 'wb') as f: f.write(get(row['centre_line'].rsplit('/', 1)[0] + '/LICENSE'))
    G, first = lasagna(row['normals'], at_('lasagna'), z0, z1); dr, rim90 = spacing(G, first, line, (z0 + z1) / 2); del G
    X, mean = outer_shell(row, line, z0, z1); write_tifxyz(at_('outer_shell.tifxyz'), X, f'{scroll}-outer-shell-{z0}-{z1}', row['um']); w = int(round(mean / dr))
    print(f'outer shell: mean radius {mean:.0f} voxels; first distance of two windings {dr} voxels; about {w} windings'); assert 8 < dr < 45, 'the distance of two windings can not be right'
    write_json(at_('spiral-inputs.json'), dict(schema_version=1, volume_uuid=row['volume'], scroll=dict(name=scroll, voxel_size_um=row['um'], base_shape_zyx=row['shape'], spiral_outward_sense=sense, lasagna_scale=LAS), umbilicus=dict(path='umbilicus.json', coordinate_scale=1.0), lasagna=dict(manifest='lasagna/' + row['normals'].rsplit('/', 1)[1], original_url=row['normals'])))
    write_json(at_('settings.json'), settings(z0, z1, a.steps, dr, rim90, w))
    with open(at_('fit.sh'), 'w', encoding='utf-8', newline='\n') as f: f.write(FIT.format(volume=row['volume'], space=uuid.uuid5(uuid.NAMESPACE_OID, f'cleanpieces {scroll} {z0} {z1}')))
    os.rename(tmp, a.out); print(f'ready: {a.out}\nnext, on a machine with a graphics card: bash {a.out}/fit.sh /path/to/villa')


if __name__ == '__main__': main()
