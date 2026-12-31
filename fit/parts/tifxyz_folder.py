"""A folder of tifxyz patches (x.tif, y.tif, z.tif and meta.json each, as VC3D, the organisers' fit and packs/to_tifxyz.py write them) -> the pieces of a window, as fit/last_step.py reads them from a pack."""
import glob, json, math, os
import numpy as np
from PIL import Image
LEAST = .005          # cm2: smaller patches are left out, as from a pack
LONG, PART = 1000, 500          # voxels: a patch with a side longer than LONG is taken in parts of about PART. Each part is held against ONE winding, within half a turn of its middle, and counts as much as one of our pieces


def cuts(n, gap): long = (n - 1) * gap; return np.linspace(0, n - 1, 1 + (math.ceil(long / PART) if long > LONG else 1)).round().astype(int)


def voxel(m):
    """the voxel size in micrometres, if a meta.json tells it: by itself or by its area in both units"""
    return m.get("voxel_um") or m.get("voxel_size_um") or (math.sqrt(1e8 * m["area_cm2"] / m["area_vx2"]) if m.get("area_cm2") and m.get("area_vx2") else None)


def read(path, z0, z1, known, scroll=None):
    """-> [(name, points z y x with -1 = none, cm2, steps of the grid in one voxel along rows and columns)], and the scroll and the voxel size. known: fit/scrolls_cpu.json; scroll: its name, if the patches do not say it"""
    P, said, um = [], set(), None
    for f in sorted(glob.glob(os.path.join(glob.escape(path), "**", "meta.json"), recursive=True)):
        T = {k: os.path.join(os.path.dirname(f), k + ".tif") for k in ("z", "y", "x", "mask")}; tif = lambda k: np.array(Image.open(T[k]))
        if not all(os.path.exists(T[k]) for k in "zyx"): continue
        z = tif("z")
        if min(z.shape) < 2 or not ((z >= z0) & (z < z1)).any(): continue
        with open(f, encoding="utf-8") as h: t = h.read(); m = json.loads(t)
        g = np.stack([z, tif("y"), tif("x")], -1).astype(np.float32); ok = np.isfinite(g).all(-1) & (g >= 0).all(-1) & (g[..., 0] >= z0) & (g[..., 0] < z1); s = [float(v) for v in m["scale"]]; um = um or voxel(m); said |= {n for n, r in known.items() if r["volume"] in t}
        if os.path.exists(T["mask"]): q = tif("mask"); ok &= (q[..., 0] if q.ndim == 3 else q) != 0
        g[~ok] = -1; cell = (um or 0.) ** 2 / s[0] / s[1] / 1e8; area = lambda o: float((o[:-1, :-1] & o[1:, :-1] & o[:-1, 1:] & o[1:, 1:]).sum() * cell); all_ = m.get("area_cm2") or area(ok)
        if um and all_ < LEAST: continue
        I, J = cuts(len(g), 1 / s[0]), cuts(g.shape[1], 1 / s[1]); n = os.path.basename(os.path.dirname(f)).removesuffix(".tifxyz")
        for a, b in zip(I, I[1:]):
            for c, d in zip(J, J[1:]):
                q = g[a:b + 1, c:d + 1]
                if (q[..., 0] >= 0).sum() >= 4: P.append((n if len(I) == len(J) == 2 else f"{n} rows {a}-{b} columns {c}-{d}", q, all_ if len(I) == len(J) == 2 else area(ok[a:b + 1, c:d + 1]), s))
    scroll = scroll or (said.pop() if len(said) == 1 else None); return P, dict(scroll=scroll or "scroll", voxel_um=known[scroll]["vox"] if scroll in known else um or 0.)
