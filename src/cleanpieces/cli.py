"""The one command."""
import argparse, sys
from . import __version__


def box_of(text):
    try:
        B = [tuple(int(v) for v in part.split(':')) for part in text.split(',')]
        assert len(B) == 3 and all(len(b) == 2 and b[0] < b[1] for b in B); return B
    except (ValueError, AssertionError): raise argparse.ArgumentTypeError('a box is z0:z1,y0:y1,x0:x1 in voxels of the scan, in the order z, y, x')


def main(argv=None):
    p = argparse.ArgumentParser(prog='cleanpieces', description='Clean single-sheet pieces from a published papyrus surface prediction, as tifxyz patches, with a table and a picture.')
    p.add_argument('source', nargs='?', help='a scroll name such as PHerc0125 (see --list), or the address or folder of an OME-Zarr surface prediction')
    p.add_argument('--box', type=box_of, help='z0:z1,y0:y1,x0:x1 in voxels; for PHerc0125 a default box of one block is built in')
    p.add_argument('--whole', action='store_true', help='the whole scroll instead of a box (thousands of blocks)')
    p.add_argument('--jobs', type=int, default=1, metavar='N', help='cut N blocks at the same time, each in a process of its own (about 1 GB of memory each)')
    p.add_argument('--out', help='folder for the results (default: out/<name>_<box>)')
    p.add_argument('--um', type=float, help='voxel size in micrometres, for an address that does not say it')
    p.add_argument('--scan', help='address of the masked scan (OME-Zarr), for the outer rim, empty places and the picture; known for the listed scrolls. If the scan is finer than the prediction, end the address with the level that has the same voxels as the prediction, as in .../scan.zarr/2')
    p.add_argument('--centre', help='centre line of the roll (JSON with control_points), so that normals face the inside; known for some listed scrolls')
    p.add_argument('--no-picture', action='store_true')
    p.add_argument('--keep-rim', action='store_true', help='keep the pieces on the outer rim of the roll (wrapping, edge of the masked scan)')
    p.add_argument('--list', action='store_true', help='show the known scrolls and end')
    p.add_argument('--version', action='version', version=__version__)
    a = p.parse_args(argv)
    if a.list:
        from .source import scrolls
        for name, k in scrolls().items(): print(f'{name:10s} {k["um"]} um, z y x {k["shape"]}' + ('' if k['centre_line'] else ', no centre line') + ('' if k['scan'] else ', no scan listed'))
        return
    if not a.source: p.error('give a scroll name or an address (--list shows the names)')
    if a.whole and a.box: p.error('--whole or --box, not both')
    if a.jobs < 1: p.error('--jobs: 1 or more')
    from .run import run
    try: run(a.source, 'whole' if a.whole else a.box, a.out, a.um, a.scan, a.centre, not a.no_picture, say=lambda *x: print(*x, flush=True), keep_rim=a.keep_rim, jobs=a.jobs)
    except (ValueError, OSError) as e: sys.exit(f'error: {e}\n(finished blocks are kept: the same command goes on where it stopped)')
