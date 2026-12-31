"""Reading: zarr version 2 arrays from the web or from disk, the list of scrolls in the open bucket, and centre lines."""
import itertools, json, os, threading, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def scrolls():
    with open(os.path.join(HERE, 'scrolls.json'), encoding='utf-8') as f: return json.load(f)


class Store:
    """files under an address: a web address or a folder"""
    def __init__(s, root): s.root, s.web, s.L = root.rstrip('/\\'), root.startswith(('http://', 'https://')), threading.local()

    def get(s, key, part=None):
        """the bytes of one file, or None if it isn't there; part: (start, end) of the bytes wanted"""
        if not s.web:
            try:
                with open(os.path.join(s.root, *key.split('/')), 'rb') as f:
                    if part is None: return f.read()
                    f.seek(part[0]); return f.read(part[1] - part[0] + 1)
            except (FileNotFoundError, NotADirectoryError): return None
        import requests
        if not hasattr(s.L, 's'): s.L.s = requests.Session()
        for t in range(8):
            try:
                r = s.L.s.get(f'{s.root}/{key}', headers={'Range': 'bytes=%d-%d' % part} if part else {}, timeout=60)
                if r.status_code in (403, 404): return None
                if r.ok: return r.content
            except requests.RequestException: s.L.s = requests.Session()
            time.sleep(1 + 2 * t)
        raise OSError(f'no answer from {s.root}/{key}')


class Zarr:
    """one array of a zarr version 2 store; only the chunks a box touches are fetched"""
    def __init__(s, address, threads=8):
        s.store, s.threads = Store(address), threads; m = s.store.get('.zarray')
        if m is None: raise ValueError(f'no zarr version 2 array at {address}')
        m = json.loads(m); s.address, s.shape, s.c, s.sep, s.fill, s.raw = s.store.root, m['shape'], m['chunks'], m.get('dimension_separator', '.'), m.get('fill_value') or 0, m['compressor'] is None; s.dtype = np.dtype(m['dtype'])
        if m.get('order', 'C') != 'C' or m.get('filters') or len(s.shape) != 3: raise ValueError('only 3-D zarr arrays in C order without filters are read')
        if not s.raw: import numcodecs; s.codec = numcodecs.get_codec(m['compressor'])

    def box(s, lo, hi, mask=False):
        """[lo, hi) in z y x; what lies outside the array or isn't stored is the fill value. mask: only whether a voxel is above 0"""
        lo, hi = np.array(lo), np.array(hi); O = np.full(tuple(hi - lo), s.fill > 0 if mask else s.fill, bool if mask else s.dtype); a, b = np.maximum(lo, 0), np.minimum(hi, s.shape)
        def one(i):
            i = np.array(i); f, g = np.maximum(a, i * s.c), np.minimum(b, (i + 1) * s.c); r = f - i * s.c; e = g - i * s.c
            if s.raw and e[0] - r[0] == 1:                                              # one slice of an uncompressed chunk is one stretch of bytes
                n = s.c[1] * s.c[2] * s.dtype.itemsize; d = s.store.get(s.sep.join(map(str, i)), (int(r[0]) * n, int(r[0] + 1) * n - 1))
                if d is None: return
                q = np.frombuffer(d, s.dtype).reshape(1, s.c[1], s.c[2]); r[0], e[0] = 0, 1
            else:
                d = s.store.get(s.sep.join(map(str, i)))
                if d is None: return
                q = np.frombuffer(d if s.raw else s.codec.decode(d), s.dtype).reshape(s.c)
            q = q[tuple(slice(x, y) for x, y in zip(r, e))]; O[tuple(slice(x, y) for x, y in zip(f - lo, g - lo))] = q > 0 if mask else q
        if (b > a).all():
            with ThreadPoolExecutor(s.threads) as ex: list(ex.map(one, itertools.product(*[range(p // c, (q - 1) // c + 1) for p, q, c in zip(a, b, s.c)])))
        return O


def open_array(address):
    """the array at an address, or level 0 of an OME-Zarr at that address -> (array, voxel size in micrometres or None)"""
    address = address.rstrip('/\\'); root, level = address, None
    if Store(address).get('.zarray') is None: level = '0'
    else:
        head, tail = os.path.split(address)
        if tail.isdigit(): root, level = head, tail
    um = None; a = Store(root).get('.zattrs')
    if a is not None and level is not None:
        try:
            ms = json.loads(a)['multiscales'][0]; d = next(d for d in ms['datasets'] if d['path'] == level); t = next(t for t in d['coordinateTransformations'] if t['type'] == 'scale')
            unit = ms['axes'][-1].get('unit') if isinstance(ms['axes'][-1], dict) else None
            if unit in ('micrometer', 'um'): um = float(t['scale'][-1])
        except (KeyError, IndexError, StopIteration, ValueError, TypeError): pass
    return Zarr(f'{root}/{level}' if level is not None else root), um


def scan_level(scan):
    """address of a scan -> (address without level, the level that has the prediction's voxels: 0, or the one the address ends with)"""
    head, tail = os.path.split(scan.rstrip('/\\')); return (head, int(tail)) if tail.isdigit() else (scan.rstrip('/\\'), 0)


def centre_line(address):
    """rows of (z, y, x) of the roll's centre line, z rising; from a JSON file with 'control_points', each with z, y, x"""
    if address.startswith(('http://', 'https://')):
        head, tail = address.rsplit('/', 1); d = Store(head).get(tail)
    else:
        with open(address, 'rb') as f: d = f.read()
    if d is None: raise ValueError(f'no centre line at {address}')
    p = np.array([[c['z'], c['y'], c['x']] for c in json.loads(d)['control_points']], float); z = np.unique(p[:, 0]); return np.stack([z] + [np.array([p[p[:, 0] == v, k].mean() for v in z]) for k in (1, 2)], 1)
