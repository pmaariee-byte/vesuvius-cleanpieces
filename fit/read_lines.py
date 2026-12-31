"""Read a fitted window of PHerc. 0332 on the organisers' own hand-traced lines.

    python fit/read_lines.py WINDINGS.zip --z 3500        # the zip of an unrolled window, or out/windings.zip of a fit; needs pip install scipy tifffile requests

The 51 lines are fetched from the organisers' server (their terms: https://dl.ash2txt.org/LICENSE.txt) and are not kept. Each follows one sheet over about three turns.
A point's winding, less the turns its line has run through, should be the same all along the line. Printed: the share of points within half a winding, and within a quarter, of the
line's middle value. Points more than three windings off are counted and not scored, as in the organisers' measure. The surface is first cut where it is torn (a grid square with a side over
three grid steps is taken out); a point is read where the windings on both of its sides lie within 40 voxels. Coordinates: the scan at a quarter of its size, z y x."""
import argparse, io, json, re, time, zipfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np

SOURCE = "https://dl.ash2txt.org/datasets/spiral_datasets/PHerc0332/20251211183505/"
FOLDER = "slice_lines/PHerc0332_vcslices.volpkg.json/"


def lines():
    """the lines, every 8th point, without those the organisers drop themselves (under one turn, or steeper than 60 voxels a turn), and the centre line"""
    import requests
    S = requests.Session()
    def get(path):
        for i in range(6):
            try: r = S.get(SOURCE + path, timeout=120); r.raise_for_status(); return r
            except requests.RequestException: time.sleep(2 + 2 * i)
        raise SystemExit("could not fetch " + SOURCE + path)
    names = sorted(set(re.findall(r'href="(?:[^"]*/)?([^"/]+\.json)"', get(FOLDER).text))); u = sorted((p["z"], p["y"], p["x"]) for p in get("umbilicus/umbilicus.json").json()["control_points"]); u = np.array(u, float); out = []
    with ThreadPoolExecutor(3) as pool: files = list(pool.map(lambda n: get(FOLDER + n).json(), names))
    for j in files:
        L = np.array([p["position"] if isinstance(p, dict) else p for p in j["line_points"]], float)[::8, ::-1] / 4; d = L[:, 1:] - centre(u, L[:, 0]); t = np.unwrap(np.arctan2(d[:, 0], d[:, 1])) / 2 / np.pi
        if np.ptp(t) >= 1 and abs(np.polyfit(t, np.hypot(*d.T), 1)[0]) <= 60: out.append(L)
    return out, u


def centre(u, z): return np.stack([np.interp(z, u[:, 0], u[:, i]) for i in (1, 2)], -1)


def cut(g, longest=60):
    """the grid with all corners of every torn square taken out"""
    ok = (g >= 0).all(-1); c = ok[1:, 1:] & ok[1:, :-1] & ok[:-1, 1:] & ok[:-1, :-1]; a = np.linalg.norm(g[1:] - g[:-1], axis=-1); b = np.linalg.norm(g[:, 1:] - g[:, :-1], axis=-1)
    t = c & (np.maximum(np.maximum(a[:, 1:], a[:, :-1]), np.maximum(b[1:], b[:-1])) > longest)
    for i in (0, 1):
        for k in (0, 1): ok[i:i + t.shape[0], k:k + t.shape[1]] &= ~t
    return ok, ok[1:, 1:] & ok[1:, :-1] & ok[:-1, 1:] & ok[:-1, :-1]


def surfaces(path, near, u):
    """every winding as points, normals (outwards) and share of a turn, filled at 2.5 voxels; only squares near a line, to save memory"""
    from scipy.spatial import cKDTree
    import tifffile
    Z = zipfile.ZipFile(path); tree = cKDTree(near); S = {}
    for n in Z.namelist():
        m = re.search(r"w(\d+)/x\.tif$", n)
        if not m: continue
        g = np.stack([tifffile.imread(io.BytesIO(Z.read(n[:-5] + k + ".tif"))) for k in "zyx"], -1).astype(np.float64); gap = 1 / json.loads(Z.read(n[:-5] + "meta.json"))["scale"][0]; i, j = np.nonzero(cut(g, 3 * gap)[1]); fill = max(round(gap / 2.5), 1); step = (np.arange(fill) + .5) / fill          # gap: voxels between two points, 20 from a fit, 10 from last_step.py
        if len(i): keep = np.isfinite(tree.query((g[i, j] + g[i + 1, j + 1]) / 2, distance_upper_bound=110)[0]); i, j = i[keep], j[keep]
        if not len(i): continue
        a, b, q, r = g[i, j], g[i, j + 1], g[i + 1, j], g[i + 1, j + 1]; N = np.cross(b - a, q - a); N /= np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]; mid = (a + r) / 2; N *= np.sign((N[:, 1:] * (mid[:, 1:] - centre(u, mid[:, 0]))).sum(1))[:, None]
        P = np.concatenate([a * (1 - s) * (1 - v) + b * (1 - s) * v + q * s * (1 - v) + r * s * v for s in step for v in step]); f = np.concatenate([(j + v) / (g.shape[1] - 1) for s in step for v in step]); S[int(m[1])] = cKDTree(P.astype(np.float32)), P, np.tile(N, (fill ** 2, 1)), f
    return S


def residual(p, S):
    """winding of each point less the turns run through, from the line's middle value; nan where it can not be read"""
    ks = sorted(S); s = np.full((len(ks), len(p)), np.nan); f = s.copy()
    for w, k in enumerate(ks):
        T, P, N, F = S[k]; d, i = T.query(p, distance_upper_bound=41); x = np.flatnonzero(np.isfinite(d)); i = i[x]; v = p[x] - P[i]; h = (v * N[i]).sum(1); good = (np.sqrt(np.maximum((v ** 2).sum(1) - h ** 2, 0)) <= 6) & (abs(h) <= 40); s[w, x[good]] = h[good]; f[w, x[good]] = F[i[good]]
    t, a, best = np.full(len(p), np.nan), np.full(len(p), np.nan), np.full(len(p), np.inf)
    for w in range(len(ks) - 1):
        if ks[w + 1] != ks[w] + 1: continue
        with np.errstate(invalid="ignore"): x = (s[w] >= 0) & (s[w + 1] < 0) & (s[w] - s[w + 1] < best); q = s[w] / (s[w] - s[w + 1])
        t[x] = ks[w] + q[x]; a[x] = np.where(q < .5, f[w], f[w + 1])[x]; best[x] = (s[w] - s[w + 1])[x]
    g = np.isfinite(t); W = t.copy(); W[g] = t[g] + a[g] - np.unwrap(a[g] * 2 * np.pi) / 2 / np.pi
    return W - np.median(W[g]) if g.sum() > 1 else np.full(len(p), np.nan)


def on_map(T, dr, L, z0, z1):
    """the organisers' own way: the lines sent through the fit's map T (scan to spiral, dr voxels a winding), no surface needed. Percent of the points within a quarter and within half a winding of their
    line's middle value; over_3 = points over three windings off, counted and not scored; jumps = steps of more than half a winding from one point to the next"""
    import torch; R = []
    for p in L:
        p = p[(p[:, 0] >= z0 + 2) & (p[:, 0] < z1 - 2)]
        if len(p) < 200: continue
        q = T(torch.from_numpy(p).float()).numpy().astype(np.float64); W = np.hypot(q[:, 1], q[:, 2]) / dr - np.unwrap(np.arctan2(q[:, 1], q[:, 2])) / 2 / np.pi; r = abs(W - np.median(W)); ok = r <= 3; R.append((len(p), ok.sum(), (r < .25).sum(), (r < .5).sum(), (abs(np.diff(W[ok])) > .5).sum()))
    if not R: raise SystemExit("no line has 200 points in these slices")
    n, m, a, b, j = map(int, np.sum(R, 0)); return dict(lines=len(R), points=n, over_3=n - m, quarter=round(100 * a / m, 2), half=round(100 * b / m, 2), jumps=j)


def main():
    A = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A.add_argument("windings"); A.add_argument("--z", type=int, required=True, help="first slice of the window"); A.add_argument("--height", type=int, default=1000); o = A.parse_args()
    L, u = lines(); L = [p[(p[:, 0] >= o.z + 2) & (p[:, 0] < o.z + o.height - 2)] for p in L]; L = [p for p in L if len(p) >= 200]
    if not L: raise SystemExit("no line has 200 points in these slices")
    S = surfaces(o.windings, np.concatenate(L), u); r = np.concatenate([residual(p, S) for p in L]); g = np.isfinite(r); near = abs(r[g]) <= 3
    print(f"{len(L)} lines, {len(r):,} points, {100 * g.mean():.1f} % read, {int((~near).sum()):,} over three windings off and not scored; within half a winding {100 * (abs(r[g][near]) < .5).mean():.1f} %, within a quarter {100 * (abs(r[g][near]) < .25).mean():.1f} %")


if __name__ == "__main__": main()
