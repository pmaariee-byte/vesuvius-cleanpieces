"""python export.py STATE.pt OUT UM NAME SOURCE : after a fit. OUT/windings.zip = every winding from the 10th on as a tifxyz folder (x y z in scan voxels, a point every 20 voxels, or as many as EVERY in the environment says), as villa's own export writes it;
OUT/state.npz = the fit's state in fewer bits, held against the full one on points by lot; OUT/export.json = what was written and checked"""
import json, os, sys, time, zipfile, shutil
FIRST = 10
def last_winding(c): return int(c.get("shell_outer_winding_idx") or c["model_gap_expander_num_windings"] - 1)
def windings(inv, dr, c, every=20):
    """winding by winding, from the 10th on: its number, its points in the spiral's own space, and where inv puts them in the scan (z y x, a point every 20 voxels, -1 = outside the window). last_step.py writes its surfaces from here too, with a point every 10"""
    import numpy as np, torch; from sample_spiral import get_spiral_yxs
    z0, z1, mz = int(c["z_begin"]), int(c["z_end"]), int(c["model_flow_bounds_z_margin"]); Y = get_spiral_yxs(last_winding(c) + 1, dr, every, group_by_winding=True, device="cpu"); Z = torch.arange(z0 - mz, z1 + mz, every, dtype=torch.float32)
    for w in range(FIRST, last_winding(c) + 1):
        y = Y[w].float(); s = torch.cat([Z[:, None, None].expand(-1, len(y), 1), y[None].expand(len(Z), -1, 2)], -1); X = torch.cat([inv(q) for q in s.reshape(-1, 3).split(1 << 16)]).reshape_as(s); X[(X[..., 0] < z0) | (X[..., 0] >= z1)] = -1; X = X.numpy().astype(np.float32); rows = (X[..., 0] >= 0).any(1); yield w, s[torch.from_numpy(rows)], X[rows]
def zipped(folder, path, name):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for a, _, F in sorted(os.walk(folder)):
            for f in sorted(F): z.write(os.path.join(a, f), name + "/" + os.path.relpath(os.path.join(a, f), folder).replace(os.sep, "/"))
def main():
    sys.path[:0] = [os.environ["SF"]]; os.chdir(os.environ["SF"])
    import numpy as np, torch, tifffile
    torch.set_num_threads(int(os.environ.get("NT", "4")))
    from transforms import SpiralAndTransform
    from tifxyz import save_tifxyz
    STATE, OUT, UM, NAME, SOURCE = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4], sys.argv[5]; T0 = time.time(); d = torch.load(STATE, map_location="cpu", weights_only=False); c = d["config"]
    def model(state):
        m = SpiralAndTransform(int(c["model_num_flow_integration_steps"]), str(c["model_flow_integration_solver"]), d["lo"], d["hi"], d["umbilicus"], c, spiral_outward_sense=str(d["sense"])); m.load_state_dict(state); m.eval(); return m
    m = model(d["state"]); T = m.get_slice_to_spiral_transform(); inv = T.inv; dr = m.get_dr_per_winding(); z0, z1 = int(c["z_begin"]), int(c["z_end"]); last = last_winding(c); rng = np.random.default_rng(20); L = []; A = 0.; every = int(os.environ.get("EVERY", "20")); tmp = OUT + "/windings"; shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp); empty = []
    with torch.inference_mode():
        for w, _, X in windings(inv, dr, c, every):
            if not len(X): empty.append(w); continue
            save_tifxyz(X, tmp, f"w{w:03d}", every, UM, SOURCE); v = X[..., 0] >= 0; q = v[1:, 1:] & v[1:, :-1] & v[:-1, 1:] & v[:-1, :-1]; e = np.cross(X[1:, :-1] - X[:-1, :-1], X[:-1, 1:] - X[:-1, :-1]); A += float((np.linalg.norm(e, axis=-1) * q).sum()) * UM ** 2 / 1e8
            i = np.argwhere(v); i = i[rng.integers(len(i), size=20)]; L += [(w, X[tuple(k)]) for k in i]
        P = torch.as_tensor(np.array([x for _, x in L])); W = np.array([w for w, _ in L]); q = torch.cat([T(p) for p in P.split(1 << 16)]).numpy(); th = np.arctan2(q[:, 1], q[:, 2]) % (2 * np.pi); off = np.abs(np.hypot(q[:, 1], q[:, 2]) / float(dr) - th / (2 * np.pi) - W) * float(dr); off = np.minimum(off, np.abs(off - float(dr)))
        f = np.stack([tifffile.imread(f"{tmp}/w{W[-1]:03d}/{k}.tif") for k in "zyx"], -1); same = bool((np.abs(f - L[-1][1]).sum(-1) < 1e-3).any())
        # the state in fewer bits: whole steps of a size q, the coarsest at which no point by lot moves by more than a tenth of a voxel
        big = [k for k, v in d["state"].items() if v.numel() > 1e6]; O = {k: v.numpy() for k, v in d["state"].items() if k not in big}; done = None
        for step in (3e-5, 1e-5, 3e-6, 1e-6, 3e-7):
            S = {k: (torch.round(v / step) * step if k in big else v) for k, v in d["state"].items()}
            if any(float(d["state"][k].abs().max()) / step > 32000 for k in big): break
            t = model(S).get_slice_to_spiral_transform(); g = torch.cat([t(p) for p in P.split(1 << 16)]).numpy(); done = (step, float(np.linalg.norm(g - q, axis=1).max()))
            if done[1] < .1: break
        if done and done[1] < .1:
            for k in big: a = np.rint(d["state"][k].numpy() / done[0]).astype(np.int16); b = np.diff(a, axis=-1, prepend=np.int16(0)).astype(np.int16); O["low|" + k] = (b & 255).astype(np.uint8); O["high|" + k] = (b >> 8).astype(np.int8)
        else: O.update({k: d["state"][k].numpy() for k in big})
        np.savez_compressed(OUT + "/state.npz", step=done[0] if done else 0, config=json.dumps(dict(c), default=str), umbilicus=d["umbilicus"].numpy(), lo=d["lo"].numpy(), hi=d["hi"].numpy(), sense=str(d["sense"]), steps_done=int(d["step"]), **O)      # back: a = cumsum(low + 256 * high, last axis) * step
    zipped(tmp, OUT + "/windings.zip", NAME)
    shutil.rmtree(tmp); r = dict(windings=[FIRST, last], empty=empty, written_every_voxels=every, cm2=round(A, 1), points_sent_back=len(L), off_its_winding_vx_max=round(float(off.max()), 3), off_vx_95=round(float(np.percentile(off, 95)), 3), file_read_back=same, windings_mb=round(os.path.getsize(OUT + "/windings.zip") / 1e6, 1), state_mb=round(os.path.getsize(OUT + "/state.npz") / 1e6, 1), state_step=done and done[0], state_moves_a_point_by_at_most_vx=done and round(done[1], 3), seconds=round(time.time() - T0)); json.dump(r, open(OUT + "/export.json", "w")); print(json.dumps(r))
if __name__ == "__main__": main()
