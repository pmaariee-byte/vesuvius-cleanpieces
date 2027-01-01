"""A last step on a finished spiral fit: moves its surface onto the pieces, without training. Processor only.
    python fit/last_step.py out/state.npz --pieces PHerc1218.parquet --out moved
    python fit/last_step.py checkpoint_fitted.ckpt --umbilicus umbilicus.json --pieces patches --scroll PHerc1218 --out moved
    python fit/last_step.py PHerc1218_z14500_strips --score --control --out moved
STATE     state.npz as our fit writes it (fit/fit_scroll.py --cpu), or a checkpoint of the organisers' fit_spiral.py with --umbilicus umbilicus.json (control points in voxels of the fitted scan),
          or the name of a finished fit in fit/finished.json: its end state and the pieces of its window are fetched into OUT/fetched
--pieces  the scroll's pack (.parquet), the pieces of the window (.pz) or a folder of tifxyz patches (your own, or from packs/to_tifxyz.py), of the same scan as the fit. A patch longer than 1,000 voxels is taken in parts of about 500
--villa   the folder spiral-fitting of the organisers' code; without it the one of fit_scroll.py --cpu is taken, or it is fetched with git into OUT/fetched
--lines   for a fit of PHerc. 0332: also reads the organisers' hand-traced lines before and after, by their own measure (fetched from their server, https://dl.ash2txt.org/LICENSE.txt, and not kept)
--finer   a second pass: every piece takes the winding nearest to it on the moved surface, and the shift is solved again on half the steps of angle and height (parts/finer.py)
How: every piece should lie on ONE winding. A smooth shift of the winding field, on a grid over angle, height and radius, is solved once by least squares so that each piece comes closer to
the whole winding it is nearest to; the fifth of the pieces that fits worst is then left out and the shift solved again. Three quarters of that shift are applied.
Written: windings.zip (tifxyz, as the fit writes it, but with a point every 10 voxels instead of 20: four times as large, and the surface between the points keeps closer to the fit), shift.npz (the shift, in turns) and last_step.json. Where more than 0.5 % of the grid's cells would fold or nearly do, they are held open at a quarter of their height; above 5 % nothing is written.
On the outermost windings a few single points can jump far: what moves more than 50 voxels is written as no point; more than 0.5 % of such points stop the program.
Also written: pieces.csv, for each piece that the moved fit follows (at least 95 % of its squares, by the organisers' own measure) the winding it lies on in this window's unrolling, the number of its
folder in windings.zip: at its middle, and the first and the last where it crosses the start of a winding. It is no turn number of the scroll: windings are counted within this fit.
Needs numpy scipy torch numba einops pillow tqdm, and pyarrow for a .parquet; --score also huggingface_hub."""
import argparse, csv, json, os, shutil, sys, time, types
from importlib.util import find_spec
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import cg
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, "parts"), HERE]; sys.path.append(os.path.join(HERE, "..", "src")); TAU = 2 * np.pi
import finished
# fixed before any test sheet was read. points: taken from each piece; angles, dz (voxels), drho (turns): the grid; lr: stiffness along the radius (1 along angle and height); mu: pull to no shift;
# c (turns): from here on a point off its winding counts less (Cauchy); worst: share of pieces left out in the second solve; part: how much of the shift is applied
SETTING = dict(points=40, angles=64, dz=133.13512, drho=0.5, lr=0.22126, mu=0.01, c=0.12245, worst=0.2, part=0.75); MOST_FOLDED, TOO_FOLDED = 0.005, 0.05; FAR, MOST_LEFT_OUT = 50., 0.005; EVERY = 10          # above MOST_FOLDED cells that would fold are held open, above TOO_FOLDED nothing is written; a point that moves more than FAR voxels is not written; EVERY: voxels between two written points
VILLA = "/tmp/env/villa/spiral-fitting"          # where fit_scroll.py --cpu puts the organisers' code
SHEETS = "datasets/Qualzz20/ATLAS-15k/data"
TALL, LOT = 3000, 1000          # in a fit of more slices than TALL the share of pieces followed is read on LOT pieces drawn by lot: the organisers' measure takes about .2 seconds a piece there


# ---------- the shift ----------
class Grid:
    def __init__(s, z0, z1, lo, hi):
        p = SETTING; s.z0, s.dz, s.lo, s.drho = z0 - p["dz"], p["dz"], lo - 3 * p["drho"], p["drho"]; s.shape = (p["angles"], int(np.ceil((z1 - z0) / s.dz)) + 3, int(np.ceil((hi - lo) / s.drho)) + 7)

    def corners(s, th, z, rho):
        """the 8 nodes round each point and their weights; the angle goes round, height and radius end at the rim"""
        nt, nz, nr = s.shape; a = (th % TAU) / TAU * nt; b = np.clip((z - s.z0) / s.dz, 0, nz - 1 - 1e-6); c = np.clip((rho - s.lo) / s.drho, 0, nr - 1 - 1e-6)
        i, j, k = (np.floor(v).astype(np.int64) for v in (a, b, c)); a, b, c = a - i, b - j, c - k; at, w = np.empty((len(a), 8), np.int64), np.empty((len(a), 8))
        for m in range(8): u, v, q = m >> 2 & 1, m >> 1 & 1, m & 1; at[:, m] = ((i + u) % nt * nz + j + v) * nr + k + q; w[:, m] = (a if u else 1 - a) * (b if v else 1 - b) * (c if q else 1 - c)
        return at, w

    def at(s, field, th, z, rho): i, w = s.corners(th, z, rho); return (field.ravel()[i] * w).sum(1)

    def stiffness(s):
        """what a shift costs: the squares of its differences between neighbours along angle, height and radius, and a little of the shift itself"""
        def along(axis):
            n = s.shape[axis]; D = sp.diags([-np.ones(n), np.ones(n - 1)], [0, 1], (n, n), format="lil")
            if axis: D = D[:n - 1]
            else: D[n - 1, 0] = 1
            I = [sp.identity(k, format="csr") for k in s.shape]; I[axis] = D.tocsr(); D = sp.kron(sp.kron(I[0], I[1]), I[2], "csr"); return D.T @ D
        return (along(0) + along(1) + SETTING["lr"] * along(2) + SETTING["mu"] * sp.identity(int(np.prod(s.shape)))).tocsr()


def middle(v, ids, n):
    """the middle value of each group (the lower of two); nan for an empty group"""
    o = np.lexsort((v, ids)); cnt = np.bincount(ids, minlength=n); start = np.r_[0, np.cumsum(cnt)[:-1]]; out = np.full(n, np.nan); k = cnt > 0; out[k] = v[o][start[k] + (cnt[k] - 1) // 2]; return out


def solve(th, z, rho, pid, z0, z1):
    """points of the pieces in the spiral's own space (angle, height, radius in turns; pid = the piece of each) -> the grid, the shift in turns at its nodes, solves that stopped early"""
    n = int(pid.max()) + 1; ref = np.arctan2(np.bincount(pid, np.sin(th), n), np.bincount(pid, np.cos(th), n)) % TAU
    s = rho - (ref[pid] + (th - ref[pid] + np.pi) % TAU - np.pi) / TAU; target = np.rint(middle(s, pid, n))[pid] - s          # what each point lacks to the whole winding nearest to its piece
    G = Grid(z0, z1, *(float(np.quantile(rho, q)) for q in (.0005, .9995))); i, w = G.corners(th, z, rho); B = sp.csr_matrix((w.ravel(), i.ravel(), np.arange(0, i.size + 1, 8)), (len(i), int(np.prod(G.shape)))); R = G.stiffness(); early = 0

    def fit(x, use):
        nonlocal early; robust = 1.
        for _ in range(6):          # once with equal weights, then five times with a point's weight from how far off it stayed
            W = use * robust; A = (B.T @ sp.diags(W) @ B + R).tocsr(); x, stopped = cg(A, B.T @ (W * target), x0=x, rtol=1e-5, maxiter=800, M=sp.diags(1. / A.diagonal())); early += stopped > 0; robust = 1. / (1. + (np.abs(B @ x - target) / SETTING["c"]) ** 2)
        return x
    x = fit(np.zeros(B.shape[1]), np.ones(len(target))); off = middle(np.abs(target - B @ x), pid, n); x = fit(x, (~(off > np.nanquantile(off, 1 - SETTING["worst"])))[pid].astype(float))
    return G, SETTING["part"] * x.reshape(G.shape), early


def hold(field, drho, least=.25):
    """the shift nearest to this one along every row of windings (least squares) in which no cell is thinner than `least` of its height: no winding crosses the next"""
    slope = (1 - least) * drho; rise = slope * np.arange(field.shape[2]); out = field.copy()
    for a, z in zip(*np.nonzero((np.diff(field, axis=2) < -slope).any(axis=2))):
        mean, size = [], []          # nodes that fall are pooled with the ones before them until the row rises
        for v in field[a, z] + rise:
            mean.append(v); size.append(1)
            while len(mean) > 1 and mean[-2] > mean[-1]: m, n = mean.pop(), size.pop(); mean[-1] = (mean[-1] * size[-1] + m * n) / (size[-1] + n); size[-1] += n
        out[a, z] = np.repeat(mean, size) - rise
    return out


class Moved:
    """the fit's map from the scan to the spiral with the shift behind it; .inv is the way back"""
    def __init__(s, T, G, field, dr): s.T, s.G, s.field, s.dr = T, G, field, dr

    def move(s, q, back):
        import torch
        p = q.detach().numpy().astype(np.float64).reshape(-1, 3); th = np.arctan2(p[:, 1], p[:, 2]) % TAU; r = np.hypot(p[:, 1], p[:, 2]) / s.dr; new = r + (-1 if back else 1) * s.G.at(s.field, th, p[:, 0], r)
        if back:
            for _ in range(3): new = r - s.G.at(s.field, th, p[:, 0], new)
        return torch.as_tensor(np.stack([p[:, 0], np.sin(th) * new * s.dr, np.cos(th) * new * s.dr], -1), dtype=q.dtype).reshape(q.shape)

    def __call__(s, x): return s.move(s.T(x), False)

    @property
    def inv(s): return lambda y: s.T.inv(s.move(y, True))


# ---------- what is read ----------
def villa(folder):
    """the organisers' code on the path; packages it asks for but does not need here are stood in for"""
    import torch
    folder = next((f for f in (os.path.join(folder, "spiral-fitting"), folder) if os.path.exists(os.path.join(f, "transforms.py"))), None)
    if not folder: raise SystemExit("the organisers' code is not here: git clone https://github.com/ScrollPrize/villa, git checkout ecd2c46e6d4c97efb8f18b3b1e0af4cb5f66e3ce in it, and give its folder spiral-fitting as --villa")
    if not hasattr(torch.jit, "script"): torch.jit.script = lambda f, *a, **k: f
    if "pyro" not in sys.modules and not find_spec("pyro"): p = types.ModuleType("pyro"); p.distributions = torch.distributions; sys.modules.update({"pyro": p, "pyro.distributions": torch.distributions})          # only torch's own classes are used through it
    if "kornia" not in sys.modules and not find_spec("kornia"): sys.modules["kornia"] = types.ModuleType("kornia")
    sys.modules["visualization"] = v = types.ModuleType("visualization"); v.save_overlay = None; sys.path.insert(0, os.path.abspath(folder))          # pictures


def load(path, line):
    """-> the fitted model, its settings and its centre line (z, y, x)"""
    import torch, card_read; from transforms import SpiralAndTransform
    if path.endswith(".npz"):
        d = np.load(path); c = json.loads(str(d["config"])); S = {}; lo, hi, U = (torch.from_numpy(d[k]) for k in ("lo", "hi", "umbilicus")); sense = str(d["sense"])
        for k in d.files:
            if k.startswith("low|"): v = d[k].astype(np.int16) | (d["high|" + k[4:]].astype(np.int16) << 8); S[k[4:]] = torch.from_numpy(np.cumsum(v, axis=-1, dtype=np.int16).astype(np.float32) * np.float32(d["step"]))
            elif k not in ("step", "config", "umbilicus", "lo", "hi", "sense", "steps_done") and not k.startswith("high|"): S[k] = torch.from_numpy(d[k])
    else:
        if not line: raise SystemExit("a checkpoint does not hold the centre line: give the fit's umbilicus.json as --umbilicus")
        from umbilicus import json_umbilicus_z_to_yx
        d = torch.load(path, map_location="cpu", weights_only=False, mmap=True); c = dict(d["cfg"]); S = d["spiral_and_transform"]; sense = d["spiral_outward_sense"]; a, b, r, m = int(d["z_begin"]), int(d["z_end"]), c["model_flow_bounds_radius"], c["model_flow_bounds_z_margin"]
        lo, hi = torch.tensor([a - m, -r, -r]), torch.tensor([b + m, r, r]); z = np.arange(c["z_begin"], c["z_end"]); U = torch.from_numpy(np.concatenate([z[:, None], json_umbilicus_z_to_yx(line)(z)], -1).astype(np.float32))
    if card_read.made_on_a_card(d, c): card_read.patch(); print("this fit was made on a graphics card: its coarse flow lattice is read directly at every point, as the card read it", flush=True)
    M = SpiralAndTransform(int(c["model_num_flow_integration_steps"]), str(c["model_flow_integration_solver"]), lo, hi, U, c, spiral_outward_sense=sense); M.load_state_dict(S); M.eval(); return M, c, U.numpy().astype(np.float64)


def read_pieces(path, z0, z1, scroll=None):
    """the pieces of the window as the fit reads them: [(name, points z y x with -1 = none, cm2)], and the scroll and voxel size"""
    if os.path.isdir(path): import tifxyz_folder; P, h = tifxyz_folder.read(path, z0, z1, json.load(open(os.path.join(HERE, "scrolls_cpu.json"))), scroll)          # each with the scale of its grid behind it
    elif path.endswith(".pz"):
        import small
        P, h = small.read(path)
        if (h["z"], h["z"] + h["height"]) != (z0, z1): raise SystemExit(f"the pieces are of slices {h['z']} to {h['z'] + h['height']}, the fit is of {z0} to {z1}")
    else:
        from cleanpieces import packs
        h = packs.head(path); P = []
        for p in packs.read(path, ((z0, z1), *packs.WHOLE[1:]), .005):
            g = p["g"][..., ::-1].copy(); g[~(np.isfinite(g).all(-1) & (g >= 0).all(-1) & (g[..., 0] >= z0) & (g[..., 0] < z1))] = -1
            if min(g.shape[:2]) >= 2 and (g[..., 0] >= 0).sum() >= 4: P.append((p["name"], g, float(p["area_cm2"])))
    if len(P) < 200: raise SystemExit(f"only {len(P)} pieces lie in slices {z0} to {z1}: too few to move a surface by")
    return P, h["scroll"], float(h["voxel_um"])


def sheets(scroll, z0, z1, folder):
    """the public test sheets (ATLAS-15k) that reach into the window: [(id, points z y x)]. Only --score reads them, after the shift is solved"""
    import glob, pyarrow.parquet as pq
    known = json.load(open(os.path.join(HERE, "scrolls_cpu.json"))); out = []
    if scroll not in known: raise SystemExit("the test sheets can be read only for " + ", ".join(known) + "; for a folder of patches name the scroll with --scroll")
    if folder == SHEETS: from huggingface_hub import HfFileSystem; fs = HfFileSystem(); files = [fs.open(f, "rb", block_size=1 << 22) for f in sorted(fs.glob(SHEETS + "/*.parquet"))]
    else: files = sorted(glob.glob(folder + "/*.parquet"))
    for F in map(pq.ParquetFile, files):
        for g in range(F.num_row_groups):
            t = F.read_row_group(g, columns=["scroll", "box_min_xyz", "box_max_xyz"]).to_pydict(); keep = [i for i, (s, lo, hi) in enumerate(zip(*t.values())) if s == scroll and hi[2] >= z0 and lo[2] < z1]
            if not keep: continue
            t = F.read_row_group(g, columns=["id", "scan", "x", "y", "z"]).take(keep)
            for j in range(len(keep)):
                assert known[scroll]["volume"] in t["scan"][j].as_py(), "the test sheets are of another scan"
                q = np.stack([np.array(t[k][j].values.flatten(), np.float32).reshape(len(t[k][j]), -1) for k in "zyx"], -1); q[~(q >= 0).all(-1)] = -1; h = squares(q)
                if ((h >= z0) & (h < z1)).any(): out.append((t["id"][j].as_py(), q))
    return out


def half_a_turn(X, line):
    """the control: every piece turned half a turn round the centre line, so to a place where it does not belong"""
    line = line[np.argsort(line[:, 0])]; c = lambda v, i: np.interp(v[:, 0], line[:, 0], line[:, i]); return [np.stack([v[:, 0], 2 * c(v, 1) - v[:, 1], 2 * c(v, 2) - v[:, 2]], 1) for v in X]


def squares(g):
    """the height of the middle of every square of the grid with all four corners"""
    ok = g[..., 0] >= 0; return (g[:-1, :-1, 0] + g[1:, :-1, 0] + g[:-1, 1:, 0] + g[1:, 1:, 0])[ok[:-1, :-1] & ok[1:, :-1] & ok[:-1, 1:] & ok[1:, 1:]] / 4


def judge(T, drt, G, scale, z0, z1):
    """the organisers' own measure of these grids"""
    import torch; from satisfaction_metrics import get_patch_satisfied_areas; from tifxyz import Patch
    return get_patch_satisfied_areas(T, drt, [Patch(torch.from_numpy(g), torch.tensor(r[1] if len(r) > 1 else [scale, scale]), None, None, str(i), None) for i, g, *r in G if len(squares(g))], z0, z1)


def share(T, drt, G, scale, z0, z1, many=400, points=2e7):
    """percent of the area of these grids that lies on one winding. Read in portions: the 862 dense test sheets of slices 11,000-12,500 of PHerc. 0800 do not fit into 16 GB at once"""
    on = all_ = 0.; part = []; n = 0
    for k, g in enumerate(G):
        part.append(g); n += g[1].size // 3
        if len(part) >= many or n > points or k == len(G) - 1:
            if any(len(squares(q[1])) for q in part): r = judge(T, drt, part, scale, z0, z1); on += float(r[1].sum()); all_ += float(r[2].sum())
            part = []; n = 0
    return round(100 * on / all_, 2)


def percent(r): return round(100 * float(r[1].sum() / r[2].sum()), 2)


def numbers(G, r):
    """for each piece that is followed (r: their measure of the pieces G): name, winding at its middle, first and last winding, percent of its area followed, cm2, its middle x y z"""
    out = []
    for (name, g, cm2, *_), full, on, all_, good, w in zip([p for p in G if len(squares(p[1]))], *r[:4], r[5]):
        w = np.asarray(w); k = np.argwhere(np.asarray(good) & (w >= 0))
        if not full or not len(k): continue
        i, j = k[((k - k.mean(0)) ** 2).sum(1).argmin()]; m = g[i:i + 2, j:j + 2].reshape(-1, 3).mean(0); v = w[tuple(k.T)]; out.append((name, int(w[i, j]), int(v.min()), int(v.max()), round(100 * float(on / all_), 1), round(cm2, 4), *(round(float(m[q]), 1) for q in (2, 1, 0))))
    return out


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("state", metavar="STATE"); a.add_argument("--pieces"); a.add_argument("--out", required=True); a.add_argument("--villa"); a.add_argument("--scroll", help="only for a folder of patches: which scroll they are of, if their meta.json files do not say it"); a.add_argument("--from", dest="address", help="another address, or a folder, to take a finished fit from")
    a.add_argument("--umbilicus", help="only for a checkpoint of fit_spiral.py"); a.add_argument("--score", nargs="?", const=SHEETS, metavar="FOLDER", help="also read the public test sheets before and after (fetched, or the parquet files in FOLDER)"); a.add_argument("--control", action="store_true", help="with --score: also the same step with every piece turned half a turn round the centre line, so in a wrong place; it should add next to nothing"); a.add_argument("--lines", action="store_true", help="PHerc. 0332 only: also read the organisers' hand-traced lines before and after"); a.add_argument("--finer", action="store_true", help="a second pass on half the steps of angle and height; a pass is kept only if a held-out fifth of the pieces then follows the surface better"); a.add_argument("--try", dest="trial", action="store_true", help=argparse.SUPPRESS); a = a.parse_args(argv); t0 = time.time()
    if os.path.exists(a.out + "/windings.zip"): raise SystemExit(a.out + " holds a windings.zip already: give another folder as --out")
    if not os.path.exists(a.state): a.state, own = finished.fetch(a.state, a.out + "/fetched", a.address); a.pieces = a.pieces or own
    if not a.pieces: raise SystemExit("--pieces is missing: the pack, the .pz file or the folder of patches to move the surface onto")
    os.environ.update(FIT_SPIRAL_DEVICE="cpu", FIT_SPIRAL_TRITON="0", CUDA_VISIBLE_DEVICES="", VC_DISABLE_NATIVE_SPIRAL_SAMPLING="1"); import torch; villa(a.villa or (VILLA if os.path.exists(VILLA) else finished.code(a.out + "/fetched"))); import export, finer; from tifxyz import save_tifxyz
    say = lambda *x: print(f"[{time.time() - t0:5.0f}s]", *x, flush=True); M, c, line = load(a.state, a.umbilicus); z0, z1 = int(c["z_begin"]), int(c["z_end"]); P, scroll, um = read_pieces(a.pieces, z0, z1, a.scroll); say(scroll, "slices", z0, "to", z1, "pieces", len(P)); lot = P if z1 - z0 <= TALL else [P[i] for i in np.sort(np.random.default_rng(0).permutation(len(P))[:LOT])]
    if a.lines and scroll != "PHerc0332": raise SystemExit("--lines: the organisers' hand-traced lines are of PHerc. 0332")
    with torch.inference_mode():
        T = M.get_slice_to_spiral_transform(); drt = M.get_dr_per_winding(); dr = float(drt); X = [g[g[..., 0] >= 0] for _, g, *_ in P]; X = [v[np.unique(np.linspace(0, len(v) - 1, SETTING["points"]).astype(int))] for v in X]
        said = {}
        def shift(X):
            q = torch.cat([T(x) for x in torch.from_numpy(np.concatenate(X)).float().split(1 << 16)]).numpy().astype(np.float64); Q = np.arctan2(q[:, 1], q[:, 2]) % TAU, q[:, 0], np.hypot(q[:, 1], q[:, 2]) / dr, np.repeat(np.arange(len(X)), [len(v) for v in X])
            if a.finer: return finer.solve((Grid, middle, hold, SETTING), Q, [p[2] for p in P], z0, z1, T, dr, said)
            G, field, early = solve(*Q, z0, z1); folded = float((1 + np.diff(field, axis=2) / G.drho < .25).mean()); return G, hold(field, G.drho) if folded > MOST_FOLDED else field, early, folded
        G, field, early, folded = shift(X); held = folded > (0 if a.finer else MOST_FOLDED); a.finer and say("finer:", said); say("shift solved; cells folded or nearly so:", f"{100 * folded:.3f} %" + (", held open at a quarter of their height" if held else ""))
        if folded > TOO_FOLDED and not a.trial: raise SystemExit(f"{100 * folded:.2f} % of the cells would fold, more than {100 * TOO_FOLDED:g} %: the pieces and this fit do not agree, nothing is written")
        N = Moved(T, G, field, dr); R = dict(scroll=scroll, slices=[z0, z1], pieces=len(P), folded_pct=round(100 * folded, 3), **(dict(held_open=True) if held else {}), solves_stopped_early=early, **(dict(finer=said) if a.finer else {}))
        if a.lines: import read_lines; L = read_lines.lines()[0]; b, e = (read_lines.on_map(m, dr, L, z0, z1) for m in (T, N)); R.update(lines_before=b, lines_after=e); say(f"{b['lines']} hand-traced lines: within a quarter of a winding {b['quarter']:.2f} -> {e['quarter']:.2f} %, within half {b['half']:.2f} -> {e['half']:.2f} %, jumps {b['jumps']} -> {e['jumps']}")
        R.update(pieces_read=len(lot), pieces_followed_before=share(T, drt, lot, .1, z0, z1)); J = judge(N, drt, lot, .1, z0, z1); K = numbers(lot, J); R.update(pieces_followed_after=percent(J), pieces_with_a_winding=len(K)); say("pieces followed", R["pieces_followed_before"], "->", R["pieces_followed_after"])
        S = sheets(scroll, z0, z1, a.score) if a.score else []
        if a.score: R.update(test_sheets=len(S))
        if a.score and not S: say("no public test sheet reaches these slices, so there is no share to print; the surface is written all the same")
        if S: R.update(sheets_before=share(T, drt, S, .5, z0, z1), sheets_after=share(N, drt, S, .5, z0, z1)); say("test sheets", R["sheets_before"], "->", R["sheets_after"])
        if S and a.control: Q = shift(half_a_turn(X, line)); R.update(sheets_after_control=share(Moved(T, *Q[:2], dr), drt, S, .5, z0, z1)); say("control, every piece turned half a turn round the centre line: test sheets", R["sheets_before"], "->", R["sheets_after_control"])
        tmp = a.out + "/windings"; shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp); D = []; n = left = 0
        for w, s, X in export.windings(N.inv, drt, c, EVERY):          # points are left out of the written files only: the shares above come from the map itself and do not change
            ok = X[..., 0] >= 0; d = np.full(ok.shape, 0., np.float32); d[ok] = np.linalg.norm(torch.cat([T.inv(q) for q in s[torch.from_numpy(ok)].split(1 << 16)] or [s[:0, 0]]).numpy() - X[ok], axis=1); far = ok & ~(d <= FAR); X[far] = -1; left += int(far.sum()); D.append(d[ok & ~far])
            if (ok & ~far).any(): save_tifxyz(X, tmp, f"w{w:03d}", EVERY, um, f"{scroll}, slices {z0} to {z1}, spiral fit, moved onto the pieces, a point every {EVERY} voxels"); n += 1
    D = np.concatenate(D); out = left / max(len(D) + left, 1); say(f"points left out because they would move more than {FAR:g} voxels: {100 * out:.4f} %")
    if out > MOST_LEFT_OUT and not a.trial: shutil.rmtree(tmp); raise SystemExit(f"{100 * out:.2f} % of the points would move more than {FAR:g} voxels, more than {100 * MOST_LEFT_OUT} %: no surface is written")
    export.zipped(tmp, a.out + "/windings.zip", f"{scroll}_z{z0}_moved"); shutil.rmtree(tmp); np.savez_compressed(a.out + "/shift.npz", field=field, z0=G.z0, dz=G.dz, lo=G.lo, drho=G.drho, dr=dr)
    with open(a.out + "/pieces.csv", "w", newline="") as f: csv.writer(f, lineterminator="\n").writerows([("piece", "winding", "first", "last", "followed_pct", "area_cm2", "x", "y", "z"), *K])
    R.update(windings=n, written_every_voxels=EVERY, move_vx_median=round(float(np.median(D)), 2), move_vx_largest=round(float(D.max()), 2), points=len(D), points_left_out_pct=round(100 * out, 4), setting=dict(SETTING, part=1.) if a.finer else SETTING, seconds=round(time.time() - t0)); json.dump(R, open(a.out + "/last_step.json", "w"), indent=1); say(json.dumps(R)); return 0


if __name__ == "__main__": sys.exit(main())
