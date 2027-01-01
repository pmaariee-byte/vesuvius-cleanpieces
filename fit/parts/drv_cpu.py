"""One arm of the comparison: the team's fit_spiral.py, unchanged, with three things put in from outside:
tracks straight from the team's packed file (no object store), the fixed opening stage (ARM=map; ARM=plain has none, ARM=same has tables that change nothing), and what is written down on the way."""
import collections, contextlib, glob, json, math, os, sys, textwrap, time
SF = os.environ["SF"]; os.chdir(SF); sys.path[:0] = [SF, os.environ["JOB"]]
import numpy as np, torch, shutil as shutil_
torch.set_num_threads(int(os.environ.get("NT", "2")))
CPU = os.environ.get("FIT_CPU") == "1"
if CPU:
    class _N:
        def __init__(s, *a, **k): pass
        def __enter__(s): return s
        def __exit__(s, *a): return False
        def record(s, *a, **k): pass
        def synchronize(s): pass
        def wait_event(s, *a): pass
        def elapsed_time(s, *a): return 0.0
        def query(s): return True
        def wait(s): pass
    c = torch.cuda
    for n in ("synchronize", "empty_cache", "set_rng_state", "set_rng_state_all", "set_device", "reset_peak_memory_stats", "ipc_collect"): setattr(c, n, lambda *a, **k: None)
    for n in ("memory_allocated", "memory_reserved", "max_memory_allocated", "max_memory_reserved", "device_count", "current_device"): setattr(c, n, lambda *a, **k: 0)
    c.get_rng_state_all = lambda: []; c.mem_get_info = lambda *a, **k: (16 << 30, 16 << 30); c.get_device_name = lambda *a, **k: "cpu"
    c.Event = _N; c.Stream = _N; c.current_stream = _N; c.stream = lambda s=None: contextlib.nullcontext()
import fit_spiral as F, transforms as T, object_store_inputs as O, tracks as K
ARM, DATA, OUT = os.environ["ARM"], os.environ["DATA"], os.environ["OUT"]; TAG = os.environ["TAG"]; DEAD = float(os.environ.get("DEADLINE", "1e12")); STOP = int(os.environ["STOP"]); FULL = [int(x) for x in os.environ.get("FULL", "").split(",") if x]; DUMPS = [int(x) for x in os.environ.get("DUMPS", "").split(",") if x]; T0 = time.time()
CUDA = torch.cuda.is_available()
def say(**k): k["t"] = round(time.time() - T0, 1); open(f"{OUT}/{TAG}.jsonl", "a").write(json.dumps(k) + "\n"); (k.get("kind") == "dump") and shutil_.copy(f"{OUT}/{TAG}.jsonl", os.environ["BUCKET_OUT"]); print("DRV", json.dumps(k), flush=True)
def sync():
    if CUDA: torch.cuda.synchronize()
def shared_sampler():          # villa's sample_field with the points dealt out to the threads: each point is read on its own, so every number stays the same
    import flow_fields as FF; one = FF.sample_field
    def shared(p, f):
        n = p.numel() // 3; k = torch.get_num_threads()
        if k < 2 or n < 2048 or f.device.type != "cpu" or (torch.is_grad_enabled() and (f.requires_grad or p.requires_grad)): return one(p, f)
        o = p.shape; z = (p * 2. - 1.).reshape(-1, 3).flip(-1); m = -(-n // k)
        if m * k != n: z = torch.cat([z, z[-1:].expand(m * k - n, 3)])
        q = torch.nn.functional.grid_sample(f[None].expand(k, *f.shape), z.view(k, m, 1, 1, 3), mode="bilinear", padding_mode="border", align_corners=True)
        return q.view(k, 3, m).permute(0, 2, 1).reshape(-1, 3)[:n].view(*o[:-1], 3)
    if os.environ.get("SHARED") == "0" or torch.cuda.is_available(): return "off"
    g = torch.Generator().manual_seed(0); f = torch.randn(3, 20, 40, 40, generator=g); p = torch.rand(9001, 3, generator=g) * 1.1 - .05
    with torch.no_grad(): same = torch.equal(one(p, f), shared(p, f))
    if same: FF.sample_field = shared
    return "on, same to the last bit" if same else "off, not the same here"
try:
    m_ = dict(l.split(":", 1) for l in open("/proc/cpuinfo").read().split("\n\n")[0].replace("\t", "").splitlines() if ":" in l); m_ = dict(model=m_.get("model name", "").strip(), threads_per_core=round(int(m_["siblings"]) / int(m_["cpu cores"]), 2))
except Exception as e: m_ = dict(model=repr(e)[:80])
say(kind="machine", processors=os.cpu_count(), threads=torch.get_num_threads(), shared_sampler=shared_sampler(), **m_)
# ---- tracks without a store
@contextlib.contextmanager
def no_store(*a, **k): yield None
O.open_store = no_store; O.FitInputs.report = lambda s, *a, **k: ["tracks only, from the packed file"]
def the_shell():
    from tifxyz import Patch
    f = np.load(os.environ["SHELL_NPZ"]); g = np.array(f["zyx"], np.float32); say(kind="shell", rows=g.shape[0], columns=g.shape[1], info=str(f["info"]))
    return Patch(torch.from_numpy(g), torch.tensor([1 / 16, 1 / 23.]), None, None, "outer-shell", None)
def inputs(self):
    if self.lasagna_source is not None: self._ensure_sparse_volume_stores(use_normals=True, use_spacing=True, progress=F.progress_or_null(self.progress))
    a = {n: np.load(f"{DATA}/tracks_{n}.npy", mmap_mode="r") for n in ("points", "offsets", "ids", "families", "arclengths", "tortuosities")}
    c = K.PackedTrackCollection(a["points"], a["offsets"], a["ids"], a["families"], a["arclengths"], a["tortuosities"]); say(kind="tracks", n=len(c), points=len(a["points"]))
    pp = pieces(self); return O.FitInputs(outer_shell=the_shell(), snapshot=None, patches=pp, point_collections=tie_pcls(pp), fibers={}, fiber_links=[], counts=collections.Counter(), tracks=O.TrackInputs(c, {"partners": []}, {}))
F.FitContext._load_object_store_inputs = inputs
def tie_pcls(patches):
    """TIES: [[patch name, ...]] one list a long piece -> one relative point collection each, one point a patch (on its own surface, a quad the fit may draw), all winding 0 (one sheet),
    in the order nearest after nearest (the fit pairs neighbours of that order)"""
    f_ = os.environ.get("TIES"); out = {}; pid = 0
    if not f_: return out
    for cid, names in enumerate(json.load(open(f_)), 1):
        pts = []
        for n in names:
            p = patches.get(n)
            if p is None: continue
            ij = np.argwhere(p._sampling_valid_quad_mask_np)
            if not len(ij): continue
            v = p.zyxs.detach().cpu().numpy()[ij[:, 0], ij[:, 1]]; k = int(((v - v.mean(0)) ** 2).sum(1).argmin()); pts.append((n, ij[k], v[k]))
        if len(pts) < 2: continue
        chain = [pts.pop(min(range(len(pts)), key=lambda k: float(pts[k][2].sum())))]
        while pts: chain.append(pts.pop(int(np.argmin([((x[2] - chain[-1][2]) ** 2).sum() for x in pts]))))
        P_ = {}
        for n, ij, v in chain:
            z = [float(a_) for a_ in v]; P_[pid] = dict(id=pid, collectionId=cid, p=z[::-1], zyx=z, winding_annotation=0.0, creation_time=0, on_patch=dict(id=n, ij=[float(ij[0]), float(ij[1])])); pid += 1
        out[cid] = dict(id=cid, name="tie%d" % cid, points=P_, color=[0., 0., 0.], source_file=None, sampling_group="relative_windings", metadata=dict(winding_is_absolute=False, input_role="object_store", resident_collection_id=cid))
    say(kind="ties", kept=len(out), points=pid)
    return out
# ---- clean single-sheet pieces as the fit's own "verified patches"
def pieces(self):
    """reads the files named in PIECES (keys zyx, start, shape, scale, id, conf; made by S5/pieces/pieces.py) into the fit's own Patch objects, by the same steps as the team's materialize_patches"""
    fs = [f for f in os.environ.get("PIECES", "").split(os.pathsep) if f]
    if not fs: return {}
    from tifxyz import Patch
    import spiral_helpers as H
    t = time.time(); out = {}; c = collections.Counter(); m = float(self.config["patch_loss_z_margin"]); er = int(self.config["patch_erode_patches"]); least = float(os.environ.get("PIECE_CONF", "0")); size = []; far = float(os.environ.get("PIECE_PAPYRUS", ".9")); B = np.load(f"{DATA}/papyrus_bits.npy", mmap_mode="r") if os.path.exists(f"{DATA}/papyrus_bits.npy") else None; b0 = int(np.load(f"{DATA}/papyrus_at.npy")[0]) if B is not None else 0; lost = 0.
    for k, f in enumerate(fs):
        d = np.load(f); z, s, h, sc, ids, conf = [d[x] for x in ("zyx", "start", "shape", "scale", "id", "conf")]
        for i in range(len(h)):
            c["read"] += 1
            if conf[i] < least: c["conf"] += 1; continue
            g = np.array(z[s[i]:s[i + 1]].reshape(int(h[i][0]), int(h[i][1]), 3), np.float32); bad = ~np.isfinite(g).all(-1) | (g < 0).any(-1); g[bad] = -1; ok = ~bad
            if min(g.shape[:2]) < 2 or not (ok[:-1, :-1] & ok[1:, :-1] & ok[:-1, 1:] & ok[1:, 1:]).any(): c["no_square"] += 1; continue
            if B is not None:                                                    # the sheet prediction is solid white where the scan was masked away: a piece must lie where the density store has papyrus
                w = g[ok]; w = w[(w[:, 0] >= self.z_begin) & (w[:, 0] < self.z_end)]; q = np.rint((w - 1.5) / 4).astype(np.int64)
                if len(q) and (((B[q[:, 0] - b0, q[:, 1], q[:, 2] >> 3] >> (7 - (q[:, 2] & 7))) & 1).mean() < far): c["no_papyrus"] += 1; lost += float(np.linalg.norm(np.cross(g[1:, :-1] - g[:-1, :-1], g[:-1, 1:] - g[:-1, :-1]), axis=-1)[ok[:-1, :-1] & ok[1:, :-1] & ok[:-1, 1:] & ok[1:, 1:]].sum()) * 9.362e-4 ** 2; continue
            n = str(ids[i]) if len(fs) == 1 else f"{k}_{ids[i]}"; n = n if n not in out else f"{n}_{i}"; p = Patch(torch.from_numpy(g), torch.tensor(np.array(sc[i], np.float32)), None, None, n, None); p.name = n
            if not H.patch_intersects_z_roi(p, self.z_begin, self.z_end): c["outside"] += 1; continue
            why = H.prepare_patch_for_fit(p, self.z_begin, self.z_end, er)
            if why is not None: c[why.replace(" ", "_")] += 1; continue
            q = H.patch_sampling_quad_mask(p, self.z_begin, self.z_end, m); p._sampling_valid_quad_mask_np = q; e = np.linalg.norm(np.cross(g[1:, :-1] - g[:-1, :-1], g[:-1, 1:] - g[:-1, :-1]), axis=-1)[q]; size.append(float(e.sum()) * 9.362e-4 ** 2); c["squares"] += int(q.sum()); out[n] = p
    if not out: raise RuntimeError("no piece could be used: " + str(dict(c)))
    say(kind="pieces", erode=er, files=[os.path.basename(f) for f in fs], kept=len(out), cm2=round(sum(size), 1), mask=B is not None, cm2_no_papyrus=round(lost, 1), cm2_quantiles=np.quantile(size, [.1, .5, .9]).round(3).tolist(), took=round(time.time() - t, 1), **c); return out
def atlas(masks, _own=getattr(F, "_make_patch_sampling_atlas", None)):
    try: return _own(masks)
    except Exception as e: say(kind="stub", why=repr(e)[:300]); from patch_stub import PatchSamplingAtlas; return PatchSamplingAtlas(masks)
F._make_patch_sampling_atlas = atlas
if os.environ.get("PIECES") and float(json.loads(os.environ.get("FIT_SPIRAL_CONFIG_OVERRIDES", "{}")).get("track_exclusion_radius", 16)) == 0: F.cKDTree = lambda *x, **k: None      # the search tree over millions of piece points is only read when tracks near pieces are thrown away
# ---- winding counts along rays (arm RAYS): the team's own loader and loss; the slab here has no file with an outer shell, so no pair is thrown away for lying outside of one
if os.environ.get("RAYS"):
    F.winding_inference_enabled = lambda config: config["dense_spacing_mode"] == "winding_model" and bool(config["input_use_winding_inference"])      # the team's switch also asks for an outer shell
    class NoShell:
        def lookup(self, p): q = p[..., 0]; return torch.full_like(q, 1e9), torch.zeros_like(q), torch.ones_like(q), torch.ones_like(q, dtype=torch.bool)
    _rays = F.get_winding_inference_losses; F.get_winding_inference_losses = lambda tr, dr, store, shell, *a, **k: _rays(tr, dr, store, NoShell() if shell is None else shell, *a, **k)
# ---- the stage
STAGE = []
if ARM != "plain":
    import open_stage as S
    m = np.load(f"{DATA}/tables.npz"); t = {k: m[k] for k in m.files}; t.update(n=int(t["n"]), g=float(t["g"]), z0=float(t["z0"]), dz=float(t["dz"])); lz, lyx = m["line_z"], m["line_yx"]
    if ARM == "same": ax = np.arange(-t["n"], t["n"] + 1) * t["g"]; Y, X = np.meshgrid(ax, ax, indexing="ij"); t["fw"] = np.broadcast_to(np.stack([Y, X], -1), t["fw"].shape).astype(np.float32); t["bw"] = t["fw"].copy()
    _init = T.SpiralAndTransform.__init__
    def init(self, *a, **k):
        _init(self, *a, **k); old = self.umbilicus_transform; z = old._z[:, 0]
        own = lyx if ARM == "map" else np.stack([np.interp(4 * lz + 1.5, z.cpu().numpy(), old._yx[:, i].cpu().numpy()) for i in (0, 1)], 1) / 4 - .375        # the control arm keeps the fit's own smoothed centre line
        new = S.Opened(t, lz, own, old._yx.device); c = new.centre((z + .5) / 4 - .5) * 4 + 1.5
        say(kind="stage", arm=ARM, centre_against_the_fits_own_vx=round(float((c - old._yx).norm(dim=1).max()), 2)); self.umbilicus_transform = new; STAGE.append(new)
    T.SpiralAndTransform.__init__ = init
# ---- numbers and results on the way
def surfaces(self, it, step=8.):
    """every fitted turn as a grid of scan positions (rows: height, columns: along the sheet, about `step` voxels apart), in whole 1/6 voxels (height from z_off)"""
    tf = self.slice_to_spiral_transform.inv; dr = float(self.dr_per_winding); z = torch.arange(self.z_begin, self.z_end, step, device=self.device).float(); R = float(self.config["model_flow_bounds_radius"]); K_ = int(self.shell_outer_winding_idx); out = {}; o = []
    body = torch.from_numpy(np.load(f"{DATA}/body.npy")).to(self.device); bz0, bs = [int(v) for v in np.load(f"{DATA}/body_at.npy")]            # body mask every bs voxels, first height bz0
    zm = float((self.z_begin + self.z_end) / 2); z_off = float(self.z_begin - 400)
    with torch.no_grad():
        for k in (range(1, K_ + 1) if not os.environ.get("ONLY") else eval(os.environ["ONLY"])):
            n = int(min(2 * math.pi * (k + 1) * dr, 40000) // 4) + 8; th = torch.linspace(0, 2 * math.pi, n + 1, device=self.device); r = (k + th / 2 / math.pi) * dr
            if float(r[-1]) > R - 8: break
            line = tf(torch.stack([torch.full_like(th, zm), torch.sin(th) * r, torch.cos(th) * r], 1)); s = torch.cat([torch.zeros(1, device=self.device), (line[1:] - line[:-1]).norm(dim=1).cumsum(0)]); m = max(8, int(float(s[-1]) / step)); want = torch.linspace(0, float(s[-1]), m + 1, device=self.device)[:-1]
            j = torch.searchsorted(s, want, right=True).clamp(1, n) - 1; a = (want - s[j]) / (s[j + 1] - s[j]).clamp(min=1e-6); th = th[j] + a * (th[j + 1] - th[j]); r = (k + th / 2 / math.pi) * dr
            q = torch.stack([z[:, None].expand(-1, m), (torch.sin(th) * r)[None].expand(len(z), -1), (torch.cos(th) * r)[None].expand(len(z), -1)], -1).reshape(-1, 3)
            p = torch.cat([tf(c) for c in q.split(1 << 19)]).reshape(len(z), m, 3); b = ((p - torch.tensor([bz0, 0, 0], device=p.device)) / bs).floor().long(); ok = ((b >= 0) & (b < torch.tensor(body.shape, device=p.device))).all(-1); b = torch.where(ok[..., None], b, 0); inside = ok & (body[b[..., 0], b[..., 1], b[..., 2]] > 0)
            if inside.float().mean() < .002: continue
            keep = inside.any(0); p = ((p - torch.tensor([z_off, 0, 0], device=p.device)) * 6).round().clamp(0, 65535).to(torch.int32); o.append((k, m, p[:, keep].cpu().numpy().astype(np.uint16), torch.nonzero(keep)[:, 0].cpu().numpy().astype(np.int32), inside[:, keep].cpu().numpy()))
    np.savez(f"{OUT}/surf_{TAG}_{it}.npz", turns=np.array([x[0] for x in o]), columns=np.array([x[1] for x in o]), dr=dr, z_off=z_off, z=z.cpu().numpy(), **{f"p{x[0]}": x[2] for x in o}, **{f"c{x[0]}": x[3] for x in o}, **{f"i{x[0]}": np.packbits(x[4]) for x in o})
    return dict(turns=len(o), turns_from=o[0][0] if o else None, turns_to=o[-1][0] if o else None, points=int(sum(x[4].sum() for x in o)))
def fields(self, it):
    """where the fit puts scan points: on five level slices, every 4 voxels, spiral place in turns (y, x) x 64, for pictures and counts"""
    b = np.load(f"{DATA}/box.npy"); y, x = [torch.arange(int(a), int(c), float(os.environ.get("COARSE", "4")), device=self.device) for a, c in ((b[0], b[1]), (b[2], b[3]))]; h = np.load(f"{DATA}/heights.npy"); o = []
    with torch.no_grad():
        for zz in h: g = torch.stack(torch.meshgrid(torch.tensor([float(zz)], device=self.device), y, x, indexing="ij"), -1).reshape(-1, 3); s = torch.cat([self.slice_to_spiral_transform(c) for c in g.split(1 << 20)]); o.append((s[:, 1:] / self.dr_per_winding * 64).round().clamp(-32768, 32767).short().reshape(len(y), len(x), 2).cpu().numpy())
    np.savez_compressed(f"{OUT}/field_{TAG}_{it}.npz", s=np.stack(o), heights=h, box=b, dr=float(self.dr_per_winding))
def on_disk(path, name):
    """an array of an .npz file that was saved without packing, read from the disk where it lies"""
    import zipfile
    i = zipfile.ZipFile(path).getinfo(name + ".npy")
    if i.compress_type: return np.load(path)[name]
    with open(path, "rb") as fh:
        fh.seek(i.header_offset); b = fh.read(30); fh.seek(i.header_offset + 30 + int.from_bytes(b[26:28], "little") + int.from_bytes(b[28:30], "little")); v = np.lib.format.read_magic(fh)
        shape, order, kind = (np.lib.format.read_array_header_1_0 if v == (1, 0) else np.lib.format.read_array_header_2_0)(fh); return np.memmap(path, kind, "r", fh.tell(), shape, "F" if order else "C")
def score(self, it):
    """villa's own patch measure on the public test sheets; read here and nowhere else, after the steps before it. Forty sheets at a time, from the disk: a window of PHerc0800 holds 719 dense ones, too many for 16 GB at once; the measure is taken sheet by sheet, so the figures are the same"""
    from tifxyz import Patch; from satisfaction_metrics import get_patch_satisfied_areas; import gc
    f = np.load(os.environ["ATLAS"]); z, s, h, ids = on_disk(os.environ["ATLAS"], "zyx"), f["start"], f["shape"], f["id"]; ps, mid, sat, tot, n = [], [], [], [], 0
    def take():
        nonlocal ps, n
        if ps: r = get_patch_satisfied_areas(self.slice_to_spiral_transform, self.dr_per_winding, ps, self.z_begin, self.z_end); sat.append(r[1].numpy().copy()); tot.append(r[2].numpy().copy()); del r; ps = []; n = 0; gc.collect()
    for i in range(len(h)):
        g = np.array(z[s[i]:s[i + 1]].reshape(int(h[i][0]), int(h[i][1]), 3), np.float32); ok = (g >= 0).all(-1); q = ok[:-1, :-1] & ok[1:, :-1] & ok[:-1, 1:] & ok[1:, 1:]
        if not q.any(): continue
        qz = (g[:-1, :-1, 0] + g[1:, :-1, 0] + g[:-1, 1:, 0] + g[1:, 1:, 0])[q] / 4
        if not ((qz >= self.z_begin) & (qz < self.z_end)).any(): continue
        p = Patch(torch.from_numpy(g), torch.tensor([.5, .5]), None, None, str(ids[i]), None); ps.append(p); mid.append(g[ok].mean(0)); n += g.size
        if len(ps) >= 40 or n > 6e7: take()
    take()
    if not sat: return dict(share=None, patches=0, cm2=0)
    sat, tot = np.concatenate(sat), np.concatenate(tot)
    np.savez(f"{OUT}/atlas_{TAG}_{it}.npz", sat=sat, tot=tot, mid=np.array(mid))
    return dict(share=round(100 * float(sat.sum() / tot.sum()), 2), patches=len(mid), cm2=round(float(tot.sum()) * 9.362e-4 ** 2, 1))
def dump(self, it):
    t = time.time(); s_ = self.spiral_and_transform.state_dict(); say(kind="moved", step=it, largest_change_since_start={k: float((s_[k].cpu() - v).abs().max()) for k, v in A.get("began", {}).items()}, finite=all(bool(torch.isfinite(v).all()) for v in s_.values() if v.is_floating_point())); self._bind_transform_to_current_parameters(); r = {}
    if os.environ.get('SURF') and (it in FULL or it >= STOP):                                                             # the whole surface at a few looks only; checkpoint and held-back pieces at every look
        try: r = surfaces(self, it)
        except Exception as e: import traceback; traceback.print_exc(); r["failed"] = repr(e)[:300]
    if not os.environ.get("NOSTATE") and (it >= STOP or time.time() > DEAD): torch.save(dict(state={k: v.cpu() for k, v in self.spiral_and_transform.state_dict().items()}, config=dict(self.config.items()), arm=ARM, step=it, umbilicus=self.umbilicus_zyx.cpu(), lo=self.flow_min_corner_spiral_zyx.cpu(), hi=self.flow_max_corner_spiral_zyx.cpu(), sense=self.spiral_outward_sense), f"{OUT}/state_{TAG}.pt")
    for f in sorted(glob.glob(f"{DATA}/judge_*.npy")):                                   # held-back pieces: only written down, never read by a loss
        if "judge_on_" in f and it < STOP and time.time() <= DEAD: continue                                       # the other arms' surfaces: only at the end
        with torch.no_grad(): s = torch.cat([self.slice_to_spiral_transform(c) for c in torch.from_numpy(np.load(f)).to(self.device).float().split(1 << 19)]); np.save(f"{OUT}/at_{TAG}_{it}_{os.path.basename(f)[6:-4]}.npy", (s / torch.tensor([1., float(self.dr_per_winding), float(self.dr_per_winding)], device=s.device)).cpu().numpy())
    if os.path.exists(f"{DATA}/judge_strips.npy"):
        with torch.no_grad():
            tf = self.slice_to_spiral_transform.inv; dr_ = float(self.dr_per_winding); P = torch.from_numpy(np.load(f"{DATA}/judge_strips.npy")).to(self.device).float(); ok = []
            for c in P.split(1 << 18):
                s = self.slice_to_spiral_transform(c); th = torch.atan2(s[:, 1], s[:, 2]) % (2 * math.pi); k0 = torch.floor(s[:, 1:].norm(dim=1) / dr_ - th / (2 * math.pi)); good = (k0 >= 1) & (k0 + 1 <= int(self.shell_outer_winding_idx))
                for k in (k0, k0 + 1):
                    r_ = (k + th / (2 * math.pi)) * dr_; back = tf(torch.stack([s[:, 0], torch.sin(th) * r_, torch.cos(th) * r_], 1)); good &= (back - c).norm(dim=1) <= 24
                ok.append(good.cpu())
            np.save(f"{OUT}/at_{TAG}_{it}_cover.npy", torch.cat(ok).numpy())
    if self.prepared_main_tracks is not None:
        try:
            pr = self.prepared_main_tracks; o = pr["offsets_cpu"]; g = torch.Generator(); g.manual_seed(1); n = len(o) - 1; al = torch.as_tensor(np.asarray(pr["arclengths_cpu"])); lng = torch.nonzero(al > al.float().quantile(.667) if n < 1 << 24 else al > np.quantile(al.numpy(), .667)).squeeze(-1); pick = lng[torch.randperm(len(lng), generator=g)[:20000]]; sp = []; tid = []
            pts = torch.cat([pr["flat_zyx_cpu"][o[i]:o[i + 1]] for i in pick.tolist()]).to(self.device).float(); ln = (o[pick + 1] - o[pick]).to(self.device)
            with torch.no_grad(): s = torch.cat([self.slice_to_spiral_transform(c) for c in pts.split(1 << 20)]).double()
            th = torch.atan2(s[:, 1], s[:, 2]); w = s[:, 1:].norm(dim=1) / float(self.dr_per_winding); idx = torch.repeat_interleave(torch.arange(len(ln), device=self.device), ln); d = torch.diff(th); d = (d + math.pi) % (2 * math.pi) - math.pi; d[idx[1:] != idx[:-1]] = 0; c = torch.cat([torch.zeros(1, device=self.device, dtype=torch.double), d.cumsum(0)]) / 2 / math.pi; st = torch.cat([torch.zeros(1, device=self.device, dtype=torch.long), ln.cumsum(0)[:-1]]); u = w - (c - c[st][idx]); u0 = u.cpu().numpy(); ii = idx.cpu().numpy(); lo = st.cpu().numpy(); med = np.array([np.median(u0[a:a + b]) for a, b in zip(lo, ln.cpu().numpy())]); e = np.abs(u0 - med[ii]); r["long_tracks_within_quarter"] = round(float((e < .25).mean()), 4); r["long_tracks_within_half"] = round(float((e < .5).mean()), 4)
        except Exception as e: r["tracks_failed"] = repr(e)[:200]
    w_ = time.time()
    while os.environ.get("ATLAS") and it >= STOP and not os.path.exists(os.environ["ATLAS"]) and time.time() - w_ < 7200: time.sleep(10)          # the test sheets are still on their way
    if os.environ.get("ATLAS") and os.path.exists(os.environ["ATLAS"]): r["atlas"] = score(self, it)
    for f_ in glob.glob(f"{OUT}/atlas_{TAG}_{it}.npz"): shutil_.copy(f_, os.environ["BUCKET_OUT"])
    try: r["mem_gb"] = round(int(open("/sys/fs/cgroup/memory.current").read()) / 2 ** 30, 2)
    except Exception as e: r["mem_gb"] = repr(e)[:60]
    say(kind="dump", step=it, dr=round(float(self.dr_per_winding), 3), took=round(time.time() - t, 1), **r)
_step = F.FitContext.step; A = {"sum": {}, "n": 0, "mark": None, "times": []}
def step(self, it):
    if A["mark"] is None:
        A["began"] = {k: v.detach().cpu().clone() for k, v in self.spiral_and_transform.state_dict().items() if v.is_floating_point()}
        A["mark"] = time.time(); say(kind="ready", start=it, horizon=self.num_training_steps, dr=round(float(self.spiral_and_transform.get_dr_per_winding()), 3), outer=self.shell_outer_winding_idx, normals=bool(self.dense_normals_enabled), density=bool(self.grad_mag_spacing_enabled), rays=[self.winding_inference.num_z_eligible_rays, self.winding_inference.num_inward_rays, self.config["sample_count_winding_model_relative_pairs"], self.config["sample_count_winding_model_density_pairs"]] if getattr(self, "winding_inference", None) is not None else None, counts={k: self.config[k] for k in self.config.keys() if k.startswith("sample_count_") and k.split("sample_count_")[1] in ("tracks_per_step", "dense_normal_points", "regularisation_points", "track_points_per_step")}, factor=self.config["dense_grad_mag_factor"])
        if os.environ.get("DUMP0"): dump(self, 0)
    if it in DUMPS: dump(self, it)
    if os.environ.get("LRSCHED"):          # learning rate: [start of decay, factor, times, share held low, steps]
        at, to, times, hold, n = json.loads(os.environ["LRSCHED"]); u = min(it / n, 1.0); u = (u * times) % 1.0 if times > 1 and it < n else u; f = 1.0 if u < at else to ** min(1.0, (u - at) / max(1e-6, 1 - hold - at))
        for g_ in self.optimiser.param_groups: g_["lr"] = g_["initial_lr"] * f
    ck = os.environ.get("CKPT")
    if ck and it > 0 and it % int(os.environ["CKPT_EVERY"]) == 0 and it != getattr(self, "start_iteration", 0): c_ = time.time(); self.save_checkpoint(ck, it); say(kind="saved", step=it, took=round(time.time() - c_, 1), mb=round(os.path.getsize(ck) / 1e6)); (it % int(os.environ["CARRY_EVERY"]) == 0) and __import__("subprocess").Popen(["nice", "-n", "15", sys.executable, os.environ["JOB"] + "/carry.py", "pack", ck, os.environ["CARRY"]])
    t = time.perf_counter(); r = _step(self, it); w = it < 5 or it % 10 == 0
    if w:
        l = {n: float(v) for n, v in r[1].items()}
        for n, v in l.items(): A["sum"][n] = A["sum"].get(n, 0) + v
        A["n"] += 1
    A["times"].append(time.perf_counter() - t)
    if it < 3 or it + 1 in (10, 20, 50, 100, 250) or (it + 1) % 250 == 0:
        sync(); say(kind="loss", step=it + 1, s_per_step=round(float(np.mean(A["times"][-200:])), 4), total=round(sum(A["sum"].values()) / max(1, A["n"]), 3), losses={n: round(v / max(1, A["n"]), 4) for n, v in A["sum"].items()}, dr=round(float(self.spiral_and_transform.get_dr_per_winding()), 3), gpu=round(torch.cuda.max_memory_allocated() / 1e9, 2) if CUDA else None); A["sum"] = {}; A["n"] = 0
    if it + 1 >= STOP or time.time() > DEAD: FULL.append(it + 1); dump(self, it + 1); say(kind="end", step=it + 1, reached=it + 1 >= STOP); sys.stdout.flush(); os._exit(0)
    return r
F.FitContext.step = step
src = open("fit_spiral.py").read(); block = textwrap.dedent(src[src.index("if __name__ == '__main__':"):].split("\n", 1)[1]); sys.argv = ["fit_spiral.py"] + sys.argv[1:]; exec(compile(block, "fit_spiral_main", "exec"), F.__dict__)
