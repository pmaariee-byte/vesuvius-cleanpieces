"""The finished packs of pieces, downloaded and checked.

    python packs/get.py --list                 what there is, and how large
    python packs/get.py PHerc1218 PHerc1447    these two, into the folder pieces
    python packs/get.py --all --to FOLDER      all of them

Only Python is needed. A file counts as there when its SHA-256 sum is the one in packs.json; a download that broke off goes on where it was."""
import argparse, hashlib, json, os, shutil, sys, time, urllib.error, urllib.request, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''): h.update(b)
    return h.hexdigest()


def fetch(url, part):
    """the rest of a file -> part"""
    have = os.path.getsize(part) if os.path.exists(part) else 0; q = urllib.request.Request(url, headers={'Range': f'bytes={have}-', 'User-Agent': 'cleanpieces'} if have else {'User-Agent': 'cleanpieces'})
    try: r = urllib.request.urlopen(q, timeout=60)
    except urllib.error.HTTPError as e:
        if e.code == 416: return                         # nothing is left of it
        raise
    want = int(r.headers.get('Content-Length') or 0); got = 0
    with r, open(part, 'ab' if have and r.status == 206 else 'wb') as f:
        for b in iter(lambda: r.read(1 << 20), b''): f.write(b); got += len(b)
    if got < want: raise OSError(f'{got:,} of {want:,} bytes came')


def unwrap(part, name):
    """some servers hand a single file over inside a zip: take it out"""
    if not zipfile.is_zipfile(part): return
    with zipfile.ZipFile(part) as z:
        if z.namelist() != [name]: return
        with z.open(name) as f, open(part + '.out', 'wb') as g: shutil.copyfileobj(f, g, 1 << 22)
    os.replace(part + '.out', part)


def one(address, row, to, tries=5):
    """True if the file is there and right"""
    path = os.path.join(to, row['file']); part = path + '.part'
    if os.path.exists(path):
        if digest(path) == row['sha256']: print(f"{row['file']}: there already, sum right"); return True
        print(f"{row['file']}: a file of this name with another sum is there; it was left as it is"); return False
    print(f"{row['file']}: {row['megabytes']:,.0f} MB", flush=True)
    for i in range(tries):
        try: fetch(address.rstrip('/') + '/' + row['file'], part)
        except (OSError, ValueError) as e: print(f'  broke off ({e}), again'); time.sleep(2 * i); continue
        unwrap(part, row['file'])
        if digest(part) == row['sha256']: os.replace(part, path); print('  sum right'); return True
        print('  wrong sum, once more from the start'); open(part, 'wb').close()
    return False


def main(argv=None):
    with open(os.path.join(HERE, 'packs.json'), encoding='utf-8') as f: D = json.load(f)
    F = {r['file'].split('.')[0]: r for r in D['files']}
    A = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A.add_argument('scroll', nargs='*'); A.add_argument('--all', action='store_true'); A.add_argument('--list', action='store_true')
    A.add_argument('--to', default='pieces', help='folder for the files (default: pieces)'); A.add_argument('--from', dest='address', default=D['address'], help='another address or mirror to take them from'); a = A.parse_args(argv)
    if a.list:
        for n, r in F.items(): print(f"{n:12s} {r['megabytes']:8,.0f} MB")
        print(f"{'all':12s} {sum(r['megabytes'] for r in F.values()):8,.0f} MB"); return 0
    no = [s for s in a.scroll if s not in F]
    if no: A.error(f"no pack of {', '.join(no)}; --list shows what there is")
    want = list(F) if a.all else a.scroll
    if not want: A.error('name a scroll, or --all, or --list')
    if not a.address: A.error('packs.json has no address yet: give one with --from')
    os.makedirs(a.to, exist_ok=True); bad = [s for s in want if not one(a.address, F[s], a.to)]
    print(f'{len(want) - len(bad)} of {len(want)} files are there and right' + (f"; not: {', '.join(bad)}" if bad else '')); return 1 if bad else 0


if __name__ == '__main__': sys.exit(main())
