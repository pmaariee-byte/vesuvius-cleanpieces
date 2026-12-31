"""Publicly available fibre strips of one window: AFV v2 strips by praveenperera, CC BY-NC 4.0, https://huggingface.co/datasets/praveenperera/afv-v2-strips. They are not part of this repository; cut() fetches them.
    python fit/parts/strips.py PHerc1218 --z 9500 --out PHerc1218_z9500.sz
cut() reads all strips of the scroll (100 zips, 13 to 36 GB, nothing of them stays on the disk) at the version of 26 November 2026 and keeps what the fits here were given: without the strips that their maker flags,
one point every 20 voxels, in stretches of at most 53 such steps (9 to 10 mm), only the points in the window. write() puts them into one small file (points in whole tenths of a voxel), read() gives them back: [(name, points [across, along, 3] in z, y, x, -1 = none, cm2)]."""
import argparse, io, json, lzma, os, sys, time, zipfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); from small import LZ, back, forth
LICENCE = "AFV v2 strips, praveenperera, CC BY-NC 4.0, https://huggingface.co/datasets/praveenperera/afv-v2-strips; thinned and cut"
COMMIT = "f0b31fcc61e629fc40d4f44b81bafd27f34cb770"; ADDRESS = "https://huggingface.co/datasets/praveenperera/afv-v2-strips/resolve/" + COMMIT + "/"
ACROSS, ALONG, LONG, LEAST = np.arange(0, 25, 4), 5, 54, 4          # a strip has 25 points across the fibre, 5 voxels apart, and a point every 4 voxels along it; LONG: points in a stretch; LEAST: whole squares a stretch must have in the window


# ---------- the small file ----------
def area(g, vox):
    ok = (g >= 0).all(-1); return float((ok[1:, 1:] & ok[:-1, 1:] & ok[1:, :-1] & ok[:-1, :-1]).sum()) * 400 * (vox / 1000) ** 2 / 100
def write(X, H, W, note, path):
    ok = X[:, 0] >= 0; assert (X[~ok] == -1).all(); V = np.zeros(X.shape, np.int32); V[ok] = np.rint(X[ok].astype(np.float64) * 10).astype(np.int32); assert (V[ok].astype(np.float32) / np.float32(10) == X[ok]).all(), "not whole tenths"
    R = forth(V, ok, H, W)[ok]; Z = np.where(R >= 0, 2 * R, -2 * R - 1).astype(np.uint32); far = Z >= 255; B = []
    for c in range(3): B += [np.where(far[:, c], 255, Z[:, c]).astype(np.uint8).tobytes(), Z[far[:, c], c].tobytes()]
    B += [np.packbits(ok).tobytes(), H.astype(np.uint16).tobytes(), W.astype(np.uint16).tobytes()]
    C = [lzma.compress(b, **LZ) for b in B]; head = json.dumps(dict(note, licence=LICENCE, n=len(H), sizes=[len(c) for c in C])).encode(); open(path, "wb").write(len(head).to_bytes(4, "little") + head + b"".join(C)); return [len(c) for c in C]
def read(path):
    b = open(path, "rb").read(); n = int.from_bytes(b[:4], "little"); h = json.loads(b[4:4 + n]); at = 4 + n; B = []
    for s in h["sizes"]: B.append(lzma.decompress(b[at:at + s], **LZ)); at += s
    H, W = [np.frombuffer(x, np.uint16).astype(np.int32) for x in B[7:9]]; T = int((H.astype(np.int64) * W).sum()); ok = np.unpackbits(np.frombuffer(B[6], np.uint8))[:T].astype(bool); R = np.zeros((T, 3), np.int32)
    for c in range(3): z = np.frombuffer(B[2 * c], np.uint8).astype(np.uint32).copy(); z[z == 255] = np.frombuffer(B[2 * c + 1], np.uint32); z = z.astype(np.int64); R[ok, c] = np.where(z & 1, -(z + 1) // 2, z // 2)
    X = back(R, ok, H, W).astype(np.float32) / np.float32(10); X[~ok] = -1; at = np.r_[0, np.cumsum(H.astype(np.int64) * W)]; out = []
    for i in range(h["n"]): g = X[at[i]:at[i + 1]].reshape(H[i], W[i], 3).copy(); out.append((f"s{i}", g, area(g, h["voxel_um"])))
    return out, h


# ---------- from the public strips ----------
def fetch(url, tries=8):
    if url.startswith("file:"): from urllib.request import urlopen; return urlopen(url).read()
    import requests
    for i in range(tries):
        try:
            r = requests.get(url, timeout=(30, 300))
            if r.status_code == 200 and ("content-length" not in r.headers or len(r.content) == int(r.headers["content-length"]) or r.headers.get("content-encoding")): return r.content
            e = r.status_code
            if e == 404: break
        except requests.RequestException as x: e = repr(x)[:120]
        time.sleep(5 * (i + 1))
    raise SystemExit(f"could not read {url}: {e}")
def flagged(address, scroll):
    """the numbers of the strips that their maker's own table flags: not in the clean set, or a tenth and more of the strip without papyrus"""
    out = set()
    for l in fetch(f"{address}{scroll}/{scroll}_strip_flags.tsv").decode().split("\n")[1:]:
        p = l.split("\t")
        if len(p) > 4 and (p[1] == "0" or not p[4] or float(p[4]) >= .1): out.add(int(p[0]))
    return out
def one(a):
    """one zip -> how many strips it holds, and the grids that are kept"""
    import tifffile
    address, scroll, b, z0, height, bad = a; Z = zipfile.ZipFile(io.BytesIO(fetch(f"{address}{scroll}/strips/{b:02d}.zip"))); N = [n[:-9] for n in Z.namelist() if n.endswith("/meta.json")]; out = []
    for d in N:
        if int(d.rstrip("/").rsplit("_", 1)[1]) in bad: continue
        lo, hi = (v[2] for v in json.loads(Z.read(d + "meta.json"))["bbox"])
        if hi < z0 or lo >= z0 + height: continue
        g = np.stack([tifffile.imread(io.BytesIO(Z.read(d + c + ".tif"))) for c in "zyx"], -1).astype(np.float32)
        if json.loads(Z.read(d + "trace.json"))["fiber_along"] == "rows": g = g.transpose(1, 0, 2)          # now rows go across the fibre, columns along it
        if g.shape[0] != 25: continue
        g = g[ACROSS][:, ::ALONG]
        for s in range(0, max(1, g.shape[1] - 1), LONG - 1):
            q = g[:, s:s + LONG].copy()
            if q.shape[1] < 3: continue
            q[~((q >= 0).all(-1) & (q[..., 0] >= z0) & (q[..., 0] < z0 + height))] = -1; v = q[..., 0] >= 0
            if (v[1:, 1:] & v[:-1, 1:] & v[1:, :-1] & v[:-1, :-1]).sum() >= LEAST: out.append(q)
    return b, len(N), out
def cut(scroll, z0, height, um, path, order=None, address=ADDRESS, workers=6, zips=100, say=print):
    """the strips of the window -> the small file at `path`. order: the order of the zips (default 0 to 99); the fit draws its strips by lot from this list, so another order is like another random start"""
    from multiprocessing import Pool
    t = time.time(); bad = flagged(address, scroll); say(f"fibre strips: {LICENCE.split(';')[0]}, commit {COMMIT[:8]}; {len(bad):,} are flagged by their maker and left out", flush=True); got = {}; n = 0
    with Pool(workers) as P:
        for k, (b, m, q) in enumerate(P.imap_unordered(one, [(address, scroll, b, z0, height, bad) for b in range(zips)]), 1):
            got[b] = q; n += m
            if k % 20 == 0: say(f"  {k} of {zips} files, {n:,} strips read, {time.time() - t:.0f} s", flush=True)
    order = list(order or range(zips)); A = [q for b in order for q in got[b]]
    if not A: raise SystemExit(f"no fibre strip of {scroll} reaches into slices {z0} to {z0 + height}")
    X = np.concatenate([q.reshape(-1, 3) for q in A]); X = np.where(X < 0, -1, np.round(X, 1)).astype(np.float32); S = np.array([q.shape[:2] for q in A], np.int32)
    write(X, S[:, 0], S[:, 1], dict(scroll=scroll, z=z0, height=height, voxel_um=um, zips=order, grids=[len(got[b]) for b in order]), path + ".new"); os.replace(path + ".new", path); say(f"  {len(A):,} grids kept, {sum(area(q, um) for q in A):,.1f} cm2, {os.path.getsize(path) / 1e6:.1f} MB, {time.time() - t:.0f} s", flush=True)


if __name__ == "__main__":
    A = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A.add_argument("scroll"); A.add_argument("--z", type=int, required=True); A.add_argument("--height", type=int, default=1000); A.add_argument("--out", required=True); a = A.parse_args()
    cut(a.scroll, a.z, a.height, json.load(open(os.path.join(HERE, "..", "scrolls_cpu.json")))[a.scroll]["vox"], a.out)
