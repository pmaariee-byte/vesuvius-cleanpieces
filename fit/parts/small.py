"""the pieces of one window in few bytes, exactly: python small.py PACK_WINDOW.parquet OUT.pz Z0 HEIGHT.  Points are whole eighths of a voxel; each is written as its distance from the plane through its three
neighbours (left, up, up-left), a point that is missing takes that plane's value. read() gives back the list that fit_scroll.py's read_pieces() makes from the pack, bit for bit."""
import json, lzma, sys
import numpy as np, numba
@numba.njit(cache=False)
def forth(V, ok, H, W):
    out = np.zeros(V.shape, np.int32); at = 0
    for k in range(len(H)):
        h, w = H[k], W[k]; g = np.zeros((h, w, 3), np.int64)
        for i in range(h):
            for j in range(w):
                n = at + i * w + j
                for c in range(3):
                    p = (g[i, j - 1, c] + g[i - 1, j, c] - g[i - 1, j - 1, c]) if i and j else (2 * g[i, j - 1, c] - g[i, j - 2, c]) if j > 1 else g[i, j - 1, c] if j else (2 * g[i - 1, j, c] - g[i - 2, j, c]) if i > 1 else g[i - 1, j, c] if i else 0
                    if ok[n]: out[n, c] = V[n, c] - p; g[i, j, c] = V[n, c]
                    else: g[i, j, c] = p
        at += h * w
    return out
@numba.njit(cache=False)
def back(R, ok, H, W):
    out = np.zeros(R.shape, np.int32); at = 0
    for k in range(len(H)):
        h, w = H[k], W[k]; g = np.zeros((h, w, 3), np.int64)
        for i in range(h):
            for j in range(w):
                n = at + i * w + j
                for c in range(3):
                    p = (g[i, j - 1, c] + g[i - 1, j, c] - g[i - 1, j - 1, c]) if i and j else (2 * g[i, j - 1, c] - g[i, j - 2, c]) if j > 1 else g[i, j - 1, c] if j else (2 * g[i - 1, j, c] - g[i - 2, j, c]) if i > 1 else g[i - 1, j, c] if i else 0
                    if ok[n]: g[i, j, c] = p + R[n, c]; out[n, c] = g[i, j, c]
                    else: g[i, j, c] = p
        at += h * w
    return out
LZ = dict(format=lzma.FORMAT_RAW, filters=[dict(id=lzma.FILTER_LZMA2, preset=9 | lzma.PRESET_EXTREME, lc=0, lp=0, pb=0, dict_size=1 << 26)])
def write(P, note, path):
    H = np.array([g.shape[0] for _, g, _ in P], np.int32); W = np.array([g.shape[1] for _, g, _ in P], np.int32); X = np.concatenate([g.reshape(-1, 3) for _, g, _ in P]); ok = X[:, 0] >= 0; assert (X[~ok] == -1).all(); V = np.zeros(X.shape, np.int32); V[ok] = np.rint(X[ok].astype(np.float64) * 8).astype(np.int32); assert (V[ok].astype(np.float64) / 8 == X[ok]).all(), "not whole eighths"
    R = forth(V, ok, H, W)[ok]; Z = np.where(R >= 0, 2 * R, -2 * R - 1).astype(np.uint32); far = Z >= 255; B = []
    for c in range(3): B += [np.where(far[:, c], 255, Z[:, c]).astype(np.uint8).tobytes(), Z[far[:, c], c].tobytes()]
    B += [np.packbits(ok).tobytes(), H.astype(np.uint16).tobytes(), W.astype(np.uint16).tobytes(), "\n".join(n for n, _, _ in P).encode(), np.array([a for _, _, a in P], np.float64).tobytes()]
    C = [lzma.compress(b, **LZ) for b in B]; head = json.dumps(dict(note, n=len(P), sizes=[len(c) for c in C])).encode(); open(path, "wb").write(len(head).to_bytes(4, "little") + head + b"".join(C)); return len(head) + 4 + sum(map(len, C)), [len(c) for c in C]
def read(path):
    b = open(path, "rb").read(); n = int.from_bytes(b[:4], "little"); h = json.loads(b[4:4 + n]); at = 4 + n; B = []
    for s in h["sizes"]: B.append(lzma.decompress(b[at:at + s], **LZ)); at += s
    H, W = [np.frombuffer(x, np.uint16).astype(np.int32) for x in B[7:9]]; T = int((H.astype(np.int64) * W).sum()); ok = np.unpackbits(np.frombuffer(B[6], np.uint8))[:T].astype(bool); R = np.zeros((T, 3), np.int32)
    for c in range(3): z = np.frombuffer(B[2 * c], np.uint8).astype(np.uint32).copy(); z[z == 255] = np.frombuffer(B[2 * c + 1], np.uint32); z = z.astype(np.int64); R[ok, c] = np.where(z & 1, -(z + 1) // 2, z // 2)
    X = back(R, ok, H, W).astype(np.float32) / np.float32(8); X[~ok] = -1; at = np.r_[0, np.cumsum(H.astype(np.int64) * W)]; names = B[9].decode().split("\n"); a = np.frombuffer(B[10], np.float64)
    return [(names[i], X[at[i]:at[i + 1]].reshape(H[i], W[i], 3).copy(), float(a[i])) for i in range(h["n"])], h
