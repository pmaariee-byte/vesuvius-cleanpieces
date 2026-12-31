"""The organisers' spiral fit on one window of a scroll, twice: without and with the pieces. One command on a fresh Linux machine or notebook session (as root;
one or two graphics cards of 16 GB; about 12 GB of disk):   python fit_scroll.py PHerc1203 PHerc1203.parquet
It builds the fitter (villa, fixed commit), fetches the scan's normals and density for the window from the open bucket, finds the outer shell,
starts both fits and scores them on public test sheets that neither fit reads. Figures: OUT/out/scores.json ("looks": share of the sheets' area on one turn).
No graphics card: add --cpu --arm pieces (or --arm none). That runs fit_cpu.py, one fit at a time, several hours on four cores; its own options: python fit_cpu.py --help"""
import base64, re, glob, io, json, lzma, os, shutil, signal, subprocess, sys, threading, time, zipfile
if "--cpu" in sys.argv:          # no graphics card: one arm at a time, several hours on four cores
    os.execv(sys.executable, [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "fit_cpu.py")] + [v for v in sys.argv[1:] if v != "--cpu"])
import argparse
from concurrent.futures import ThreadPoolExecutor
SCROLLS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "scrolls.json")))
ARGS = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ARGS.add_argument("scroll", choices=sorted(SCROLLS)); ARGS.add_argument("pack", help="the scroll's pack of pieces, PHerc....parquet"); ARGS.add_argument("--z", type=int, help="first slice of the window (default: the first one I ran)"); ARGS.add_argument("--height", type=int, default=1000, help="slices in the window")
ARGS.add_argument("--steps", type=int, default=10000); ARGS.add_argument("--sense", choices=["CW", "ACW"], help="turning sense; default: what the organisers' catalogue gives; for 1203, where it gives none, CW"); ARGS.add_argument("--out", default="fit_out"); ARGS.add_argument("--hours", type=float, default=7.8, help="stop after this time"); ARGS.add_argument("--try", dest="trial", action="store_true", help="six steps on the processor, to see that everything runs"); ARGS.add_argument("--edge-row", action="store_true", help="leave a row of the outer shell on the last slice of the fit's table, which switches the shell off: only to get the printed figures of the windows named in docs/DETAILS.md under The outer shell")
ARGS = ARGS.parse_args(); ROW = SCROLLS[ARGS.scroll]; PACK = os.path.abspath(ARGS.pack); assert os.path.exists(PACK), PACK
W = os.path.abspath(ARGS.out); E = "/tmp/env"; J = "/tmp/job"; R_ = "/tmp/disk/res"; T0 = time.time(); HARD = ARGS.hours * 3600; DEADLINE = T0 + HARD - 900
ROLL = ARGS.scroll; TRIAL = ARGS.trial; Z0_, TH = ROW["windows"][0] if ARGS.z is None else ARGS.z, ARGS.height; S = None; D = None; VOX = ROW["vox"] / 1000; SHA = "ecd2c46e6d4c97efb8f18b3b1e0af4cb5f66e3ce"
for d in (W + "/logs", W + "/out", J, R_, "/tmp/out", "/tmp/triton"): os.makedirs(d, exist_ok=True)
def note(*a):
    m = f"[{time.time()-T0:6.0f}s] " + " ".join(str(x) for x in a); print(m, flush=True); open(W + "/out/run.log", "a").write(m + "\n")
def bash(c, t=1200, env=None): return subprocess.run(["bash", "-c", c], capture_output=True, text=True, timeout=t, env=env, cwd="/tmp")
HERE = os.path.dirname(os.path.abspath(__file__)); FILES = {n: open(f"{HERE}/parts/{n}", encoding="utf-8").read() for n in ("drv.py", "patch_stub.py", "_native.py")}
for n, s in FILES.items(): open(f"{J}/{n}", "w").write(s)
# ---------- the fitter: only vc_spiral is compiled, the object store is a stand-in ----------
ENVB = dict(os.environ, UV_PYTHON_INSTALL_DIR=E + "/py", UV_CACHE_DIR="/tmp/uvcache", DEBIAN_FRONTEND="noninteractive", PATH=E + "/venv/bin:" + os.environ["PATH"], CMAKE_BUILD_PARALLEL_LEVEL="4", GIT_TERMINAL_PROMPT="0")
for k in ("PYTHONPATH", "PYTHONHOME"): ENVB.pop(k, None)
def sh(name, cmd, t=900):
    a = time.time(); r = bash(cmd, t, ENVB); note("env", name, "ok" if r.returncode == 0 else "FAIL", round(time.time() - a), "s", "" if r.returncode == 0 else (r.stdout + r.stderr)[-1500:]); return r.returncode == 0
ENVOK = threading.Event(); envres = []
def build():
    try:
        APT = "cmake ninja-build pkg-config git libboost-dev libconcurrentqueue-dev nlohmann-json3-dev zlib1g-dev libblosc-dev libblosc2-dev liblz4-dev libzstd-dev"
        def apt(): sh("apt", f"apt-get update -qq; apt-get install -y -qq --no-install-recommends {APT} >/tmp/a.txt 2>&1 || for p in {APT}; do apt-get install -y -qq --no-install-recommends $p >/dev/null 2>&1 || echo MISSING $p; done", 600)
        a = threading.Thread(target=apt); a.start()
        sh("villa", f"git init -q {E}/villa && cd {E}/villa && git remote add origin https://github.com/ScrollPrize/villa && git sparse-checkout set spiral-fitting vc_object_store vc_reader && (for i in 1 2 3; do git fetch -q --depth 1 --filter=blob:none origin {SHA} && break; sleep 5; done) && git checkout -q FETCH_HEAD")
        open(E + "/villa/vc_object_store/python/vc_object_store/_native.py", "w").write(FILES["_native.py"])
        sh("uv", f"pip install -q uv 2>&1 | tail -1; uv python install 3.14 && uv venv -q --clear --python 3.14 {E}/venv")
        P = f"uv pip install -q --python {E}/venv/bin/python "
        sh("torch", P + "--index-url https://download.pytorch.org/whl/cu128 --extra-index-url https://pypi.org/simple 'torch>=2.11,<2.13'")
        deps = "'numpy>=2.5.0' 'scipy>=1.18.0' 'numba>=0.67.0' 'click>=8.4.2' 'einops>=0.8.2' 'tqdm>=4.68.3' 'threadpoolctl>=3.6.0' 'networkx>=3.6.1' 'rustworkx>=0.18.0' 'numcodecs>=0.16.0' 'zarr>=3.2.1' 'tensorstore>=0.1.80' 'tifffile>=2026.6.1' 'pillow>=12.2.0' 'imageio>=2.37.3' 'matplotlib>=3.11.0' 'posix-ipc>=1.3.2' 'trimesh>=4.12.2' requests 'kornia>=0.8.3' 'pyro-ppl>=1.9.1' 'torchdiffeq>=0.2.5' 'connected-components-3d>=4.0.0' 'crackle-codec>=0.42.0' 'libigl>=2.6.3' 'opencv-python-headless>=4.13.0.92' 'pynrrd>=1.1.3' 's3fs>=2026.6.0' 'wandb>=0.28.0' 'vc-delta3d>=0.2.0,<0.3' 'kimimaro>=5.8.1' 'scikit-build-core>=0.10' 'nanobind>=2.10.2' ninja 'cmake>=3.28'"
        sh("deps", P + deps); a.join()
        sh("vc_spiral", f"cd {E}/villa/spiral-fitting && {P}--no-deps --no-build-isolation . 2>&1 | tail -40", 900)
        sh("copy_so", f"cp -v {E}/venv/lib/python3.14/site-packages/vc_spiral/*.so {E}/villa/spiral-fitting/vc_spiral/")
        ENV = dict(os.environ, PATH=E + "/venv/bin:" + os.environ["PATH"], PYTHONPATH=E + "/villa/vc_object_store/python", SF=E + "/villa/spiral-fitting", JOB=J, OUT=R_, FIT_SPIRAL_OUT_DIR="/tmp/out", WANDB_MODE="disabled", MPLBACKEND="Agg", OMP_NUM_THREADS="2", NT="2", TRITON_CACHE_DIR="/tmp/triton", DEADLINE=str(DEADLINE))
        ENV.pop("PYTHONHOME", None)
        r = subprocess.run([E + "/venv/bin/python", "-c", "import torch, triton, vc_spiral.spiral_sampling, vc_spiral.track_crossings, losses, fit_spiral; print('works', torch.__version__, torch.cuda.device_count())"], env=ENV, capture_output=True, text=True, cwd=ENV["SF"])
        note("import check:", r.stdout[-200:].strip(), r.stderr[-1500:] if r.returncode else ""); envres.append(ENV if r.returncode == 0 and "works" in r.stdout else None)
    except Exception:
        import traceback; note(traceback.format_exc()[-1500:]); envres.append(None)
    ENVOK.set()
eth = threading.Thread(target=build, daemon=True); eth.start()
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "numcodecs"], check=True)
os.makedirs("/tmp/cut", exist_ok=True)
CARRY = None
import numpy as np, requests, pyarrow.parquet as pq
from numcodecs import Blosc
from scipy import ndimage as nd
from scipy.spatial import cKDTree
# ---------- the centre line; the test sheets, which only the scorer sees ----------
u = requests.get(ROW["line"], timeout=60).json(); u = u.get("control_points", u)
U = np.array(sorted((p["z"], p["y"], p["x"]) for p in u), float)
axis = lambda z: np.stack([np.interp(z, U[:, 0], U[:, i]) for i in (1, 2)], -1)
def smooth_line(z0): m = (U[:, 0] >= z0 - 150) & (U[:, 0] <= z0 + TH + 150); return round(float(np.linalg.norm(np.diff(U[m, 1:], axis=0), axis=1).max(initial=0)) * VOX, 2)
ATL = {}
def atlas_get():
    """the ATLAS-15k patches that reach into the window -> one file that only the scorer is told of"""
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "huggingface_hub"], check=True)
        from huggingface_hub import HfFileSystem; fs = HfFileSystem(); files = fs.glob("datasets/Qualzz20/ATLAS-15k/data/*.parquet"); assert files, "no atlas files"
        def one(path):
            out = []
            for i in range(6):
                try:
                    PF = pq.ParquetFile(fs.open(path, "rb", block_size=1 << 22))
                    for g in range(PF.num_row_groups):
                        t = PF.read_row_group(g, columns=["scroll", "box_min_xyz", "box_max_xyz"]); keep = [j for j, (sc, lo, hi) in enumerate(zip(t["scroll"].to_pylist(), t["box_min_xyz"].to_pylist(), t["box_max_xyz"].to_pylist())) if sc == ROLL and hi[2] >= Z0_ and lo[2] < Z0_ + TH]
                        if not keep: continue
                        t = PF.read_row_group(g, columns=["id", "scan", "x", "y", "z"]).take(keep)
                        for j in range(t.num_rows):
                            assert ROW["volume"] in t["scan"][j].as_py(), "another scan"
                            a = np.stack([np.array(t[k][j].values.flatten(), np.float32).reshape(len(t[k][j]), -1) for k in "zyx"], -1); a[~(a >= 0).all(-1)] = -1; out.append((t["id"][j].as_py(), a))
                    return out
                except Exception as e:
                    note("atlas retry", path.rsplit("/", 1)[1], repr(e)[:200]); time.sleep(20 * (i + 1))
            raise RuntimeError("atlas " + path)
        with ThreadPoolExecutor(8) as ex: got = [p for x in ex.map(one, sorted(files)) for p in x]
        n = np.array([a.shape[0] * a.shape[1] for _, a in got]); np.savez("/tmp/atlas.npz", zyx=np.concatenate([a.reshape(-1, 3) for _, a in got]), start=np.r_[0, np.cumsum(n)], shape=np.array([a.shape[:2] for _, a in got], np.int32), id=np.array([i for i, _ in got]))
        g = got[0][1]; ok = (g[1:] >= 0).all(-1) & (g[:-1] >= 0).all(-1)
        ATL.update(patches=len(got), node_step_vx=round(float(np.median(np.linalg.norm(g[1:] - g[:-1], axis=-1)[ok])), 2)); note("atlas patches in the window", json.dumps(ATL))
    except Exception:
        import traceback; note(traceback.format_exc()[-1500:])
sth = threading.Thread(target=atlas_get, daemon=True); sth.start()
# ---------- normals and density ----------
S3 = "https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/"; TL = threading.local(); dec = Blosc().decode
def get(u, rng=None, miss=False):
    if not hasattr(TL, "s"): TL.s = requests.Session()
    for i in range(8):
        try:
            r = TL.s.get(u, headers={"Range": f"bytes={rng[0]}-{rng[0]+rng[1]-1}"} if rng else {}, timeout=120)
            if r.status_code in (200, 206) and (not rng or len(r.content) == rng[1]): return r.content
            if miss and r.status_code in (403, 404): return None
        except Exception: pass
        time.sleep(1 + i)
    raise RuntimeError(u)
SC = {ROLL: dict(z=(0, 0), vox=ROW["vox"], volume=ROW["volume"], sense="ACW", shape=ROW["shape"], las=ROW["las"], tracks=None)}
def lasagna(name, D):
    """the chunks of normals and density that lie in the slab, as they are; returns the three arrays there as one block"""
    c = SC[name]; url = S3 + c["las"]; man = json.loads(get(url)); base = url.rsplit("/", 1)[0] + "/"; os.makedirs(D + "/las", exist_ok=True); open(D + "/las/" + url.rsplit("/", 1)[1], "w").write(json.dumps(man)); [open(D + "/las/" + man[k], "wb").write(get(base + man[k])) for k in ("provenance",) if isinstance(man.get(k), str) and man[k]]; vol = {}; todo = []
    for n in ("nx", "ny", "grad_mag"):
        p = man["groups"][n]["zarr"]; m = json.loads(get(base + p + "/.zarray")); os.makedirs(f"{D}/las/{p}", exist_ok=True); json.dump(m, open(f"{D}/las/{p}/.zarray", "w")); a = m["chunks"]; r0, r1 = (c["z"][0] - 8) // 4 // a[0], (c["z"][1] + 8) // 4 // a[0]; sep = m.get("dimension_separator", "."); vol[n] = np.zeros(((r1 - r0 + 1) * a[0], m["shape"][1] + a[1], m["shape"][2] + a[2]), np.uint8)
        todo += [(n, p, sep, (z, y, x), a, r0, m["compressor"] is None) for z in range(r0, r1 + 1) for y in range(-(-m["shape"][1] // a[1])) for x in range(-(-m["shape"][2] // a[2]))]
    size = [0, 0]
    def one(t):
        n, p, sep, q, a, r0, raw = t; b = get(base + p + "/" + sep.join(map(str, q)), miss=True)
        if b is None: return
        f = f"{D}/las/{p}/" + sep.join(map(str, q)); os.makedirs(os.path.dirname(f), exist_ok=True); open(f, "wb").write(b); size[0] += 1; size[1] += len(b); s = [(q[0] - r0) * a[0], q[1] * a[1], q[2] * a[2]]; vol[n][s[0]:s[0] + a[0], s[1]:s[1] + a[1], s[2]:s[2] + a[2]] = np.frombuffer(b if raw else dec(b), np.uint8).reshape(a)
    with ThreadPoolExecutor(64) as ex: list(ex.map(one, todo))
    note(name, "normals and density:", size[0], "of", len(todo), "chunks,", round(size[1] / 1e6), "MB"); return url, vol, r0 * a[0]
VOL = {}
def prep_las(name):
    c = SC[name]; D = f"/tmp/disk/data/{name}"; os.makedirs(D + "/cache", exist_ok=True); url, vol, z4 = lasagna(name, D); u = {"control_points": [{"z": float(a_), "y": float(b_), "x": float(c_)} for a_, b_, c_ in U]}; json.dump(u if "control_points" in u else {"control_points": u}, open(D + "/umbilicus.json", "w"))
    json.dump({"schema_version": 1, "volume_uuid": c["volume"], "scroll": {"name": name.split("_")[0], "voxel_size_um": c["vox"], "spiral_outward_sense": c["sense"], "lasagna_scale": 4, **({"base_shape_zyx": c["shape"]} if c["shape"] else {})}, "umbilicus": {"path": "umbilicus.json", "coordinate_scale": 1.0}, "lasagna": {"manifest": "las/" + url.rsplit("/", 1)[1], "original_url": url}}, open(D + "/spiral-inputs.json", "w"), indent=1)
    g = vol["grad_mag"]; s = [n // 4 * 4 for n in g.shape]; b = g[:s[0], :s[1], :s[2]].reshape(s[0] // 4, 4, s[1] // 4, 4, s[2] // 4, 4).max((1, 3, 5)) > 0; b = nd.binary_closing(b, nd.generate_binary_structure(3, 1), 3); b = np.stack([nd.binary_fill_holes(x) for x in b]); lab, k = nd.label(b); b = lab == 1 + np.argmax(np.bincount(lab.ravel())[1:]); np.save(D + "/body.npy", b.astype(np.uint8)); np.save(D + "/body_at.npy", np.array([z4 * 4, 16]))
    yy, xx = np.nonzero(b.any(0)); np.save(D + "/box.npy", np.array([yy.min() * 16, yy.max() * 16 + 16, xx.min() * 16, xx.max() * 16 + 16])); z0, z1 = c["z"]; np.save(D + "/heights.npy", np.linspace(z0 + 105, z1 - 105, 5).round()); note(name, "body in the slab", round(float(b.sum()) * 16 ** 3 / (z1 - z0) / 1e6, 2), "M voxels a slice; mean density in it", round(float(g[g > 0].mean()), 1))
    VOL[name] = (vol, z4)

def prep_data(sense):
    prep_las(S); vol, z4 = VOL[S]; g = vol["grad_mag"]
    np.save(D + "/papyrus_bits.npy", np.packbits(g > 0, axis=2)); np.save(D + "/papyrus_at.npy", np.array([z4]))
    rng = np.random.default_rng(0); zm_ = (Z0 + Z1) / 2; st_ = np.c_[np.full(20, zm_), axis(np.full(20, zm_)) + rng.uniform(200, 900, (20, 2))].astype(np.float32); D_ = (st_[:, None] + np.arange(16)[None, :, None] * np.array([0, 0, 1.], np.float32)).reshape(-1, 3).astype(np.float32)
    for k, v in dict(points=D_, offsets=np.arange(21, dtype=np.int64) * 16, ids=np.arange(20, dtype=np.uint64), families=np.zeros(20, np.int8), arclengths=np.full(20, 15.), tortuosities=np.ones(20)).items(): np.save(f"{D}/tracks_{k}.npy", v)          # tracks are off; the loader only wants the files
    # turns between axis and rim: the density added up along 360 straight rays on the middle slice (finish_any.py's ray(), not opened)
    u = json.load(open(D + "/umbilicus.json"))["control_points"]; u = np.array(sorted((p["z"], p["y"], p["x"]) for p in u), float); zm = (Z0 + Z1) / 2; cen = np.array([np.interp(zm, u[:, 0], u[:, 1]), np.interp(zm, u[:, 0], u[:, 2])]); cl = (cen - 1.5) / 4; im = g[int(round((zm - 1.5) / 4)) - z4].astype(np.float32)
    ph = np.linspace(0, 2 * np.pi, 360, endpoint=False); rr = np.arange(0, max(im.shape), 1.); P_ = np.stack([rr[None] * np.sin(ph)[:, None], rr[None] * np.cos(ph)[:, None]], -1); v = nd.map_coordinates(im, [P_[..., 0] + cl[0], P_[..., 1] + cl[1]], order=0, mode="constant"); mid = (v[:, 1:] + v[:, :-1]) / 2; last = np.array([np.flatnonzero(x > 0).max() if (x > 0).any() else 0 for x in v]); turns = float((mid * 4).sum(1).mean()) / 1000; rim = float(rr[last].mean()) * 4; dr = round(rim / (.70 * turns * 256.8 / 230.7), 1); n_ = int(np.ceil(max(3300, 1.15 * float(np.percentile(rr[last], 90)) * 4) / dr))      # 256.8 / 230.7: S5's count in the opened frame against straight rays on 0125
    SLAB.update(centre_mid=cen.round(1).tolist(), nominal_turns=round(turns, 1), rim_vx=round(rim), rim90_vx=round(float(np.percentile(rr[last], 90)) * 4), first_spacing_vx=dr, turns_modelled=n_, density_mean=round(float(g[g > 0].mean()), 1))
    np.save(D + "/grad.npy", g); del vol, g; VOL.clear(); note("slab:", json.dumps(SLAB))
    return dr, n_
PIECE_OVER = {"input_use_verified_patches": True, "patch_erode_patches": 0, "track_exclusion_radius": 0.0, "sample_count_patches_per_step": 2880, "sample_count_patches_per_step_for_dt": 1920, "sample_count_points_per_patch": 100, "theta_crossing_map_update_interval": 400}
N = ARGS.steps; STOP = 6 if TRIAL else N; P = {}; ENV = None; over = {}; Z0 = Z1 = 0
def start(tag, card, extra, pz=""):
    e = dict(ENV, CUDA_VISIBLE_DEVICES="" if TRIAL else str(card), ARM="plain", DATA=D, DEADLINE=str(DEADLINE - 1500), TAG=tag, STOP=str(STOP), DUMPS="4" if TRIAL else "6", ATLAS="/tmp/atlas.npz", FULL="", SHELL_NPZ="/tmp/shell.npz", BUCKET_OUT=W + "/out/fits", NOSTATE="1", LRSCHED=json.dumps([.5, .1, 1, 0.0, N]), PIECES=pz, FIT_SPIRAL_CONFIG_OVERRIDES=json.dumps({**over, **extra, "z_begin": Z0, "z_end": Z1}), FIT_SPIRAL_RUN_TAG=tag)
    P[tag] = subprocess.Popen(f"exec {E}/venv/bin/python {J}/drv.py --inputs {D}/spiral-inputs.json --object-store /tmp/none.vcobj --object-store-author t1a --cache {D}/cache > {W}/logs/{tag}.txt 2>&1", shell=True, env=e, start_new_session=True); note("start", tag, "on card", card)
def lines(tag):
    try: return [json.loads(l) for l in open(f"{R_}/{tag}.jsonl")]
    except Exception: return []
def dumped(tag, step): return any(l.get("kind") == "dump" and l.get("step") == step for l in lines(tag))
def kill(why):
    note("STOP ALL:", why)
    for q in P.values():
        if q.poll() is None: os.killpg(q.pid, signal.SIGKILL)
def save_logs():
    for tag in P:
        if os.path.exists(f"{R_}/{tag}.jsonl"): shutil.copy(f"{R_}/{tag}.jsonl", W + "/out/")
RES = dict(roll=ROLL, slabs={})
def watch(tags, step, checked):
    """waits until every arm has written its dump of `step` (or ended); returns why not, if something is wrong"""
    k = 0
    while not all(dumped(t, step) for t in tags):
        time.sleep(5); k += 1
        for t in tags:
            L = lines(t); loss = [l for l in L if l.get("kind") == "loss" and l["step"] >= (1 if TRIAL else 20)]
            if t not in checked and loss:
                checked.add(t); l = loss[0]; pc = [x for x in L if x.get("kind") == "pieces"]; first = next(x for x in L if x.get("kind") == "loss"); note("first 20 steps", t, "at step 1:", json.dumps(first["losses"]), "| at 20:", json.dumps(l["losses"]), l["s_per_step"], json.dumps(pc[0]) if pc else "")
                if not all(np.isfinite(v) for v in l["losses"].values()): return "a loss is not finite in " + t
                if t != "none" and (not pc or pc[0]["kept"] < 8 or not any("patch" in x for x in l["losses"])): return "the pieces did not reach the fit"
                if t != "none" and SLAB.get("ties") and "rel_winding" not in l["losses"]: return "the ties did not reach the fit"
            if P[t].poll() is not None and not dumped(t, step) and (not any(x.get("kind") == "end" for x in lines(t)) or all(q.poll() is not None for q in P.values())):
                return t + " ended before step %d: " % step + open(f"{W}/logs/{t}.txt", errors="replace").read()[-1500:]
        if time.time() > DEADLINE: return "out of time"
        if k % 36 == 0: note(" | ".join(f"{t}: " + json.dumps(([l for l in lines(t) if l.get("kind") == "loss"] or [{}])[-1].get("step")) for t in tags))
def villa_cpu():
    """rehearsal only: a COPY of villa with its hard-coded 'cuda' turned to 'cpu'; the card runs the untouched tree"""
    src = E + "/villa/spiral-fitting"; to = E + "/villa/spiral-fitting-cpu"; shutil.copytree(src, to, dirs_exist_ok=True); n = 0
    for f in glob.glob(to + "/*.py"):
        s = open(f).read(); o = s
        for a, b in (("torch.device('cuda')", "torch.device('cpu')"), ('torch.device("cuda")', 'torch.device("cpu")'), ("device='cuda'", "device='cpu'"), ('device="cuda"', 'device="cpu"'), ('device: torch.device | str = "cuda"', 'device: torch.device | str = "cpu"'), ("pin_memory=True", "pin_memory=False"), ("if not torch.cuda.is_available():\n        raise RuntimeError('sparse CUDA", "if False:\n        raise RuntimeError('sparse CUDA")):
            s = s.replace(a, b)
        if s != o: open(f, "w").write(s); n += 1
    note("processor copy of villa:", n, "files with cuda turned to cpu"); return to
NOTRACKS = {"input_use_tracks": False, "loss_weight_track_radius": 0.0, "loss_weight_track_dt": 0.0}
# ---------- pieces, the run ----------
SENSE = "ACW"; SLAB = {}; STR = {}
def read_pieces():
    f = [PACK]
    PQ = pq.ParquetFile(f[0]); H = {k.decode(): v.decode() for k, v in PQ.schema_arrow.metadata.items() if k != b"ARROW:schema"}; out = []; blocks = set()
    assert H.get("scroll") == ROLL and abs(float(H["voxel_um"]) - ROW["vox"]) < .01, "the pack is not of this scan"
    for rg in range(PQ.num_row_groups):
        t = PQ.read_row_group(rg, columns=["name", "block_z", "block_y", "block_x", "z_min", "z_max", "area_cm2", "rows", "columns"])
        keep = np.flatnonzero((t["z_max"].to_numpy() >= Z0) & (t["z_min"].to_numpy() < Z1) & (t["area_cm2"].to_numpy() >= .005))
        if not len(keep): continue
        X = PQ.read_row_group(rg, columns=["x", "y", "z"]).take(keep); t = t.take(keep).to_pydict()
        for j in range(len(keep)):
            g = np.stack([np.array(X[k][j].values, np.float32).reshape(t["rows"][j], t["columns"][j]) for k in "zyx"], -1)
            zz = g[..., 0]; g[~(np.isfinite(g).all(-1) & (g >= 0).all(-1) & (zz >= Z0) & (zz < Z1))] = -1
            if min(g.shape[:2]) >= 2 and (g[..., 0] >= 0).sum() >= 4: out.append((t["name"][j], g, float(t["area_cm2"][j]))); blocks.add((t["block_z"][j], t["block_y"][j], t["block_x"][j]))
    z_ = np.concatenate([g[..., 0][g[..., 0] >= 0] for _, g, _ in out]); note("pack", f[0], "pieces in the window", len(out), "blocks", len(blocks), "z", int(z_.min()), int(z_.max()))
    assert len(out) >= 200 and len(set(n for n, _, _ in out)) == len(out), ("pieces", len(out)); return out
def pieces():
    """-> pieces.npz"""
    P_ = read_pieces(); G = [g for _, g, _ in P_]; ids = [n for n, _, _ in P_]; cm2 = sum(a for _, _, a in P_)
    n = np.array([g.shape[0] * g.shape[1] for g in G]); np.savez(D + "/pieces.npz", zyx=np.concatenate([g.reshape(-1, 3) for g in G]), start=np.r_[0, np.cumsum(n)], shape=np.array([g.shape[:2] for g in G], np.int32), scale=np.full((len(G), 2), .1, np.float32), id=np.array(ids), conf=np.ones(len(G), np.float32))
    ties = []; SLAB.update(pieces=len(G), pieces_cm2=round(cm2, 1), sense=SENSE); note("pieces given", len(G), "cm2", round(cm2, 1))
    SLAB["ties"] = len(ties)

def make_shell():
    L = "https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/" + ROLL + "/" + ROW["scan"]; Z0, Z1, F = Z0_, Z0_ + TH, 16
    z0, z1 = (Z0 - 192) // F, (Z1 + 192) // F + 1; C = 128; V = np.zeros(((z1 - 1) // C - z0 // C + 1) * C * np.ones(1, int).repeat(1).tolist() + [640, 640], np.uint8) if False else np.zeros((((z1 - 1) // C - z0 // C + 1) * C, 640, 640), np.uint8)
    def one(q):
        r = requests.get(L + "%d/%d/%d" % q, timeout=120)
        if r.status_code == 200: k = q[0] - z0 // C; V[k * C:(k + 1) * C, q[1] * C:(q[1] + 1) * C, q[2] * C:(q[2] + 1) * C] = np.frombuffer(r.content, np.uint8).reshape(C, C, C)
        else: assert r.status_code in (403, 404), r.status_code
    with ThreadPoolExecutor(8) as ex: list(ex.map(one, [(z, y, x) for z in range(z0 // C, (z1 - 1) // C + 1) for y in range(5) for x in range(5)]))
    V = V[z0 - z0 // C * C:][:z1 - z0, :ROW["side"], :ROW["side"]]; print("slices", V.shape, "share not zero", round(float((V > 0).mean()), 3))
    th = np.linspace(0, 2 * np.pi, 720, endpoint=False); rr = np.arange(0, 420, .5); rows = []; zs = []; masks = []
    for k in range(len(V)):
        z = (z0 + k) * F + (F - 1) / 2; cy, cx = [(np.interp(z, U[:, 0], U[:, i]) - (F - 1) / 2) / F for i in (1, 2)]
        m = nd.binary_opening(V[k] > 0, iterations=1); m = nd.binary_closing(m, iterations=3); m = nd.binary_fill_holes(m); lab, n = nd.label(m); m = lab == 1 + np.argmax(np.bincount(lab.ravel())[1:]); masks.append(m)
        yy = cy + rr[None] * np.sin(th)[:, None]; xx = cx + rr[None] * np.cos(th)[:, None]; v = nd.map_coordinates(m.astype(np.uint8), [yy, xx], order=0, mode="constant")
        last = np.where(v.any(1), v.shape[1] - 1 - np.argmax(v[:, ::-1], axis=1), 0); R = rr[last]; R = nd.median_filter(R, 9, mode="wrap"); rows.append(R); zs.append(z)
    R = np.array(rows); R = nd.median_filter(R, size=(5, 1), mode="nearest"); zs = np.array(zs); THR = np.r_[th, 2 * np.pi]; R = np.c_[R, R[:, 0]]
    cy = np.interp(zs, U[:, 0], U[:, 1]); cx = np.interp(zs, U[:, 0], U[:, 2])
    g = np.stack([np.repeat(zs[:, None], len(THR), 1), cy[:, None] + R * F * np.sin(THR), cx[:, None] + R * F * np.cos(THR)], -1).astype(np.float32)
    if not ARGS.edge_row: g = g[(zs > Z0 - 159) & (zs < Z1 + 159)]          # the fit's shell table ends 160 slices beyond the window: a row on its very last slice would be counted again and again there and switch the whole shell off
    q = (R * F); info = dict(rows=len(zs), columns=len(THR), radius_vx_quantiles=np.quantile(q, [0, .1, .5, .9, 1]).round().tolist(), mean_radius_vx=round(float(q[(zs >= Z0) & (zs < Z1)].mean()), 1))
    np.savez_compressed("/tmp/shell.npz", zyx=g, info=json.dumps(info)); print(json.dumps(info))
# ---------- the run: shell, both arms side by side, one reading at the last step ----------
os.makedirs(W + "/out/fits", exist_ok=True)
def look(tag, k):
    z = np.load(f"{R_}/atlas_{tag}_{k}.npz"); shutil.copy(f"{R_}/atlas_{tag}_{k}.npz", W + "/out/"); return z["sat"], z["tot"], z["mid"]
def summary(got):
    BL = np.unique((got["none"][2] // 1500).astype(int), axis=0, return_inverse=True)[1].ravel(); B = BL.max() + 1; i = np.random.default_rng(0).integers(0, B, (4000, B)); out = {}; dr_ = {}
    for t, (sat, tot, mid) in got.items():
        assert len(sat) == len(BL) and np.allclose(mid, got["none"][2]), "the arms were not scored on the same sheets"
        A = np.bincount(BL, sat, B)[i].sum(1); T = np.bincount(BL, tot, B)[i].sum(1); dr_[t] = 100 * A / np.maximum(T, 1e-9)
        out[t] = dict(share=round(100 * float(sat.sum() / tot.sum()), 2), range=np.quantile(dr_[t], [.025, .975]).round(1).tolist(), cm2=round(float(tot.sum()) * VOX ** 2 / 100, 1), patches=len(tot))
    d = dr_["pieces"] - dr_["none"]; a, b = out["pieces"]["share"], out["none"]["share"]; out.update(blocks=int(B), diff=round(a - b, 2), diff_range=np.quantile(d, [.025, .975]).round(1).tolist())
    return out
def save(): json.dump(RES, open(W + "/out/scores.json", "w"), indent=1, default=lambda o: o.item())
def main():
    global ENV, Z0, Z1, S, D, over, SENSE
    RES.update(trial=TRIAL, steps=STOP)
    Z0, Z1 = Z0_, Z0_ + TH; S = f"{ROLL}_{Z0}"; D = "/tmp/disk/data/" + S; os.makedirs(D + "/cache", exist_ok=True)
    make_shell()
    SENSE = ARGS.sense or ROW["sense"]
    RES["sense"] = SENSE; SC[ROLL]["sense"] = SENSE; SC[S] = dict(SC[ROLL], z=(Z0, Z1)); SLAB.update(z0=Z0, z1=Z1, line_largest_step_mm=smooth_line(Z0), sense=SENSE); save()
    dr, n = prep_data(SENSE); assert 8 < dr < 45, ("spacing", dr)
    over.update({"dense_spacing_mode": "grad_mag", "model_initial_dr_per_winding": dr, "model_flow_bounds_radius": max(3200, int(1.15 * SLAB["rim90_vx"])),
            "optimizer_num_training_steps": N, "loss_start_patch_dt": int(N * .6), "optimizer_exp_lr_schedule": False, "optimizer_learning_rate": 6e-05, "optimizer_random_seed": 1,
            "input_use_winding_inference": False, "input_use_outer_shell": True, "loss_weight_shell_outer": 1.0, "input_use_fibers": False, "input_use_fiber_directions": False,
            "input_use_pcl_absolute": False, "input_use_pcl_relative": False, "input_use_pcl_same_winding": False, "input_use_pcl_drawn_control_points": False, "input_use_verified_patches": False, "input_use_patch_overlaps": False,
            "track_max_track_crossing_per_step": 0, "track_crossing_precompute_max": 0})
    info = json.loads(str(np.load("/tmp/shell.npz")["info"])); n_s = int(round(info["mean_radius_vx"] / dr))
    over.update(shell_outer_winding_idx=n_s, model_gap_expander_num_windings=n_s, model_gap_expander_capacity_windings=n_s + 4)
    SLAB.update(shell=info, shell_winding=n_s); note("outer shell: winding", n_s, json.dumps(info))
    pieces()
    sth.join(2400); assert os.path.exists("/tmp/atlas.npz"), "no atlas file"
    RES["slab"] = dict(SLAB); RES["atlas"] = dict(ATL); save()
    eth.join(1800); ENV = envres[0] if envres else None; assert ENV, "the fitter did not build"; ENV.pop("TIES", None); checked = set()
    with_ = dict(PIECE_OVER, loss_weight_patch_radius=4.0, loss_weight_patch_dt=2.0); arms = (("none", 0, dict(NOTRACKS), ""), ("pieces", 1, with_, D + "/pieces.npz"))
    if TRIAL: ENV["SF"] = villa_cpu()
    cards = 1 if TRIAL else len(bash("nvidia-smi -L").stdout.strip().splitlines()); note("cards", cards); assert cards, "no graphics card: use --try to test without one"; ONE = TRIAL or cards < 2
    for tag, card, extra, pz in arms:
        start(tag, 0 if ONE else card, extra, pz)
        if ONE:
            why = watch([tag], STOP, checked)
            if why: return why
    for step in ((STOP,) if ONE else (6, STOP)):
        why = watch(["none", "pieces"], step, checked)
        if why: return why
        got = {t: look(t, step) for t in ("none", "pieces")}; RES.setdefault("looks", {})[str(step)] = summary(got); note("READING" if step == STOP else "look at step %d" % step, json.dumps(RES["looks"][str(step)])); save()
    for q in P.values():
        try: q.wait(timeout=600)
        except Exception: os.killpg(q.pid, signal.SIGKILL)
try:
    why = main()
    if why: kill(why); RES["why_ended"] = why
except Exception:
    import traceback; RES["why_ended"] = traceback.format_exc()[-2500:]; note(RES["why_ended"]); kill(RES["why_ended"])
for t in P:
    if os.path.exists(f"{R_}/{t}.jsonl"): shutil.copy(f"{R_}/{t}.jsonl", W + "/out/")
    shutil.copy(f"{W}/logs/{t}.txt", f"{W}/out/{t}.log.txt")
RES["seconds"] = round(time.time() - T0); save(); note("SCORES", json.dumps(RES, default=lambda o: o.item())); note("FINISHED")
sys.exit(1 if RES.get("why_ended") else 0)
