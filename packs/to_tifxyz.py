"""A downloaded pack -> tifxyz folders, one for every patch, as VC3D and the spiral fit read them.

    python packs/to_tifxyz.py pieces/PHerc1218.parquet --out FOLDER --z 14500:14600
    python packs/to_tifxyz.py pieces/PHerc1218.parquet --out FOLDER --box z0:z1,y0:y1,x0:x1 --min-cm2 1

Taken are whole patches that reach into the box (voxels of the scan), so they can stand out of it. Also written is same_windings.json: which patches
are one sheet. --from-edge K leaves out every point nearer than K grid steps (of about 0.1 mm) to an edge of its joined piece: less area, fewer mistakes (table in docs/DETAILS.md). A whole scroll has thousands of patches, each a folder of four small files: name a box, or --all. Needs pyarrow besides this package."""
import argparse, os, sys, uuid

try:
    import numpy as np
    from cleanpieces import packs, pieces, ties
    if __name__ == '__main__': import pyarrow
except ImportError as e:
    if __name__ != '__main__': raise
    sys.exit(f'{e}. First, in the folder of the README: pip install . pyarrow')


def main(argv=None):
    A = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A.add_argument('pack'); A.add_argument('--out', required=True, help='the folder to make; must not exist yet')
    A.add_argument('--z', help='first:last slice'); A.add_argument('--box', help='z0:z1,y0:y1,x0:x1'); A.add_argument('--all', action='store_true'); A.add_argument('--min-cm2', type=float, default=0, help='only patches of this area and more')
    A.add_argument('--from-edge', type=int, default=0, metavar='K', help='only points at least K grid steps from an edge of their joined piece'); a = A.parse_args(argv)
    if (a.z is not None) + (a.box is not None) + a.all != 1: A.error('give one of --z, --box and --all')
    if os.path.exists(a.out): A.error(f'{a.out} is there already')
    box = [tuple(map(int, s.split(':'))) for s in (a.box or a.z or '').split(',') if s]; box += packs.WHOLE[len(box):] if not a.box else []
    if len(box) != 3 or any(len(s) != 2 or s[0] >= s[1] for s in box): A.error('the box is z0:z1,y0:y1,x0:x1')
    H = packs.head(a.pack); done = []; area = 0.
    for p in packs.read_from_edge(a.pack, a.from_edge, box, a.min_cm2) if a.from_edge > 0 else packs.read(a.pack, box, a.min_cm2):
        X = p.pop('g'); q = X[X[..., 2] > 0]
        if not np.all([(q[:, 2 - i] >= lo) & (q[:, 2 - i] < hi) for i, (lo, hi) in enumerate(box)], 0).any(): continue        # only its bounds reach in, no point
        d = os.path.join(a.out, 'patches', p['name'] + '.tifxyz'); os.makedirs(d); area += p['area_cm2']
        c = ties.own_point(X); done.append(dict(long_piece=p['long_piece'], g=np.full((2, 2, 3), -1.) if c is None else np.tile(c, (2, 2, 1))))      # of each patch only the point that ties it is kept in memory
        meta = dict(type='seg', format='tifxyz', uuid=str(uuid.uuid5(uuid.NAMESPACE_OID, p['name'] + (f' from edge {a.from_edge}' if a.from_edge > 0 else ''))), name=p['name'], scale=p['scale'], bbox=[q.min(0).tolist(), q.max(0).tolist()], voxel_um=float(H['voxel_um']), area_cm2=p['area_cm2'], long_piece=p['long_piece'],
                    scan=H['scan'], source=H['source'], licence=H['licence'], **({'from_edge': a.from_edge} if a.from_edge > 0 else {}))
        for f, b in pieces.tifxyz(X, meta).items():
            with open(os.path.join(d, f), 'wb') as h: h.write(b)
    if not done: raise SystemExit('the pack has no patch there')
    n = ties.write(os.path.join(a.out, 'same_windings.json'), done); print(f'{len(done):,} patches, {area:,.1f} cm2, {n:,} joined pieces with two patches or more -> {a.out}'); return 0


if __name__ == '__main__': sys.exit(main())
