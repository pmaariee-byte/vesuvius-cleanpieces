"""The finer second pass of last_step.py --finer. No test sheet is read here.
First the shift is solved as the last step solves it. Then every piece takes the whole winding that is nearest to it after that shift, and the shift is solved once more from there, on a grid with half the steps of angle and height.
The result is applied whole (the last step takes three quarters of its shift); where a cell would fold, the nearest shift that keeps it open is taken (last_step.hold).
Each pass has to earn its place: both are solved beforehand with four fifths of the pieces, and a pass after which fewer of the held-out fifth's points lie on their winding is left out."""
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import cg
TAU = 2 * np.pi; FINE = (1, 2); LEAST = .26; HELD_OUT = .2          # the steps of angle and height of each pass are the last step's over this; every cell keeps at least so much of its height; share of the pieces held out
TURNS, VOXELS = .45, 6.          # a point lies on its winding if it is no further off than this: the organisers' own two limits


def level(th, rho, pid, n):
    """the radius in turns less the angle: one number all along a sheet"""
    ref = np.arctan2(np.bincount(pid, np.sin(th), n), np.bincount(pid, np.cos(th), n)) % TAU; return rho - (ref[pid] + (th - ref[pid] + np.pi) % TAU - np.pi) / TAU


def passes(L, Q, z0, z1, many, use=None, seen=None):
    """`many` passes over the points Q (angle, height, radius in turns, piece of each) -> the grid, the shift to apply, solves that stopped early, share of the cells that would fold without hold, percent of the pieces that took another winding in the second pass.
    L: the last step's Grid, middle, hold and SETTING; use: the pieces that pull; seen: is given grid and shift after each pass"""
    Grid, middle, hold, S = L; th, z, rho, pid = Q; n = int(pid.max()) + 1; s = level(th, rho, pid, n); ends = [float(np.quantile(rho, q)) for q in (.0005, .9995)]; use = np.ones(n, bool) if use is None else use; early = 0; G = turn = other = None
    for fine in FINE[:many]:
        keep = dict(S); S.update(angles=S["angles"] * fine, dz=S["dz"] / fine, lr=S["lr"] / fine ** 2, mu=S["mu"] / fine ** 2)          # so that the same shift costs the same on both grids
        try: new = Grid(z0, z1, *ends); R = new.stiffness()
        finally: S.update(keep)
        if G is None: x = np.zeros(int(np.prod(new.shape)))
        else: x = G.at(x.reshape(G.shape), *(v.ravel() for v in np.meshgrid(np.arange(new.shape[0]) * TAU / new.shape[0], new.z0 + new.dz * np.arange(new.shape[1]), new.lo + new.drho * np.arange(new.shape[2]), indexing="ij")))
        G = new; i, w = G.corners(th, z, rho); B = sp.csr_matrix((w.ravel(), i.ravel(), np.arange(0, i.size + 1, 8)), (len(i), int(np.prod(G.shape)))); was = turn; turn = np.rint(middle(s + B @ x, pid, n)); target = turn[pid] - s
        if was is not None: other = round(100 * float(np.mean(turn != was)), 2)

        def fit(x, pull):
            nonlocal early; robust = 1.
            for _ in range(6): W = pull * robust; A = (B.T @ sp.diags(W) @ B + R).tocsr(); x, stopped = cg(A, B.T @ (W * target), x0=x, rtol=1e-5, maxiter=800, M=sp.diags(1. / A.diagonal())); early += stopped > 0; robust = 1. / (1. + (np.abs(B @ x - target) / S["c"]) ** 2)
            return x
        x = fit(x, use[pid].astype(float)); off = middle(np.abs(target - B @ x), pid, n); off[~use] = np.nan; x = fit(x, (use & ~(off > np.nanquantile(off, 1 - S["worst"])))[pid].astype(float)); F = x.reshape(G.shape); folded = float((1 + np.diff(F, axis=2) / G.drho < .25).mean()); F = hold(F, G.drho, LEAST)
        if seen: seen(G, F)
    return G, F, int(early), folded, other


class Followed:
    """percent of the pieces' area whose points lie on the one winding of their piece, after a shift"""
    def __init__(s, middle, Q, area, T, dr):
        import torch; s.middle, s.Q, s.area = middle, Q, np.asarray(area, float); th, z, rho, _ = Q; steps = (.1, .2, .3, .45, .7, 1.); s.far = []
        at = lambda r: torch.cat([T.inv(y) for y in torch.from_numpy(np.stack([z, np.sin(th) * r * dr, np.cos(th) * r * dr], 1)).float().split(1 << 16)]).numpy().astype(np.float64); base = at(rho)
        for side in (1, -1):          # how many turns outwards and inwards each point may be moved until it is VOXELS away in the scan
            d0, t0, most = np.zeros(len(th)), 0., np.full(len(th), np.nan)
            for t in steps: d = np.linalg.norm(at(np.maximum(rho + side * t, 0.)) - base, axis=1); hit = np.isnan(most) & (d > VOXELS); most[hit] = t0 + (t - t0) * (VOXELS - d0[hit]) / np.maximum(d[hit] - d0[hit], 1e-9); d0, t0 = d, t
            s.far.append(np.where(np.isnan(most), 2., most))

    def __call__(s, take, G=None, F=None):
        th, z, rho, pid = s.Q; n = len(s.area); lev = level(th, rho, pid, n); move = (lambda r: G.at(F, th, z, r)) if G else (lambda r: 0. * r); v = lev + move(rho); turn = np.rint(s.middle(v, pid, n))[pid]; to = turn - lev + rho; back = to
        for _ in range(4): back = to - move(back)
        on = (np.abs(v - turn) <= TURNS) & (back - rho <= s.far[0]) & (back - rho >= -s.far[1]); a = s.area * take; return 100 * float((np.bincount(pid, on, n) / np.bincount(pid, minlength=n) * a).sum() / a.sum())


def solve(L, Q, area, z0, z1, T, dr, said):
    """what last_step.solve gives, in up to two passes -> grid, shift to apply, solves that stopped early, share of the cells that would fold. said: a dict that keeps how many passes were earned; a later call (the turned pieces) takes as many"""
    if "passes" not in said:
        held = np.random.default_rng(5).random(len(area)) < HELD_OUT; share = Followed(L[1], Q, area, T, dr); H = [share(held)]; passes(L, Q, z0, z1, len(FINE), ~held, lambda G, F: H.append(share(held, G, F))); many = next((k for k in range(1, len(H)) if H[k] < H[k - 1]), len(H)) - 1
        if not many: raise SystemExit(f"after the first pass fewer of the held-out pieces' points lie on their winding ({H[0]:.2f} -> {H[1]:.2f} %): nothing is written")
        *out, other = passes(L, Q, z0, z1, many); said.update(passes=many, held_out_followed_pct=[round(h, 2) for h in H], other_winding_pct=other); return out
    return passes(L, Q, z0, z1, said["passes"])[:4]
