"""One command from public files to an unrolled window: the organisers' spiral fit with the pieces and public fibre strips, the last step behind it, and the score on public test sheets. No graphics card, no account.
    python fit/unroll.py PHerc1218 --z 9500 --try          six steps of the fit, to see that everything runs: about 25 minutes, no result
    python fit/unroll.py PHerc1218 --z 9500                10,000 steps: 7 to 15 hours on four fast processors, up to 28 on slow ones
    python fit/unroll.py PHerc1218 --fit state.npz         no fit: the last step on a finished one, about 10 minutes (the same as fit/last_step.py)
It needs a Linux machine as root (or a container), 4 processors, 16 GB of memory, 15 GB of disk. It installs what it needs with pip and apt-get and builds the organisers' program in /tmp/env: take a machine you can throw away.
What it does: 1. fetches the scroll's pack of pieces (packs/get.py); 2. fetches the publicly available fibre strips of the scroll (AFV v2 strips by praveenperera, CC BY-NC 4.0; it reads 13 to 36 GB and keeps about 10 MB of them);
3. runs the organisers' spiral fit on the slices; 4. moves its end state onto the pieces (fit/last_step.py); 5. reads the public test sheets before and after. The fit never sees the test sheets.
--only strips, --only none: the fit without the pieces, to compare with. The pieces are not fetched and there is no last step. --only pieces: without the fibre strips.
If it is stopped, the same command goes on: the fit saves its state every 500 steps.
Written to OUT: windings.zip (every winding as a tifxyz folder, a point every 10 voxels, in voxels of the scan), unroll.json (every figure, version and setting), fit/out/state.npz (the end state of the fit)."""
import argparse, glob, hashlib, json, os, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); VENV = "/tmp/env/venv/bin/python"; T0 = time.time()
SCROLLS = json.load(open(os.path.join(HERE, "scrolls_cpu.json")))
MADE = ("/tmp/disk/data", "/tmp/disk/res", "/tmp/out", "/tmp/atlas.npz", "/tmp/shell.npz")          # where fit_cpu.py works: what another window left there must go first
NO_STRIPS = ("PHerc1447",)          # the public strips cover the other scrolls of fit/scrolls_cpu.json
MARK = "/tmp/env/unroll_is"          # says for which fit MADE is
NEEDS = 16          # GB of memory for a fit; such a machine shows about 15.6
LINUX = sys.platform.startswith("linux")
LESS = 'Nothing has been fetched. Moving a finished fit onto the pieces needs much less, 6 GB of free memory and no root: see "Try it in 12 minutes" in the README.'
TOO_LARGE = {"PHerc0268": "17.7 GB"}          # memory that the fit alone took in a try of six steps, slices 5,500 to 6,500


def say(*a): print(f"[{(time.time() - T0) / 60:6.1f} min]", *a, flush=True)
def run(*a, **k): return subprocess.run([str(x) for x in a], **k).returncode
def pip(python, *what): return run(python, "-m", "pip", "install", "-q", *what)
def read(path):
    try:
        with open(path, encoding="utf-8") as f: return json.load(f)
    except (OSError, ValueError): return {}
def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""): h.update(b)
    return h.hexdigest()


def the_pack(a):
    """the scroll's pack of pieces: the file given, or fetched and checked"""
    if a.pack:
        if not os.path.exists(a.pack): raise SystemExit(a.pack + " is not there")
        return os.path.abspath(a.pack)
    if run(sys.executable, os.path.join(ROOT, "packs", "get.py"), a.scroll, "--to", "pieces"): raise SystemExit("the pack of pieces could not be fetched: give the file with --pack")
    return os.path.abspath(f"pieces/{a.scroll}.parquet")


def the_strips(a, w):
    """the public fibre strips of the window in one small file, made once"""
    if a.strips: return os.path.abspath(a.strips)
    path = f"{a.out}/{w}.sz"
    if not os.path.exists(path):
        pip(sys.executable, "numpy", "numba", "requests", "tifffile", "imagecodecs"); order = read(os.path.join(HERE, "strips_order.json")).get(w) if a.height == 1000 else None
        code = "import sys; sys.path.insert(0, sys.argv[1]); import strips, json; strips.cut(sys.argv[2], *json.loads(sys.argv[3]))"          # in a program of its own, so that its memory is free for the fit
        if run(sys.executable, "-c", code, os.path.join(HERE, "parts"), a.scroll, json.dumps([a.z, a.height, SCROLLS[a.scroll]["vox"], path, order])): raise SystemExit("the fibre strips could not be fetched")
    return path


def stop(*a): print(*a, flush=True); raise SystemExit(2)          # 2: what another start would not change


def memory():
    """GB of memory that a program may use here, 0 if the machine does not say; a container can have less than its machine"""
    m = []
    for f in ("/proc/meminfo", "/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
        try: t = open(f).read(); m.append(int(t.split("MemTotal:")[1].split()[0]) / 2 ** 20 if "MemTotal:" in t else int(t) / 2 ** 30)
        except (OSError, ValueError, IndexError): pass          # no such file, or no limit
    return min(m, default=0.)


def processors(): return len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 1


def received():
    """bytes that have come in over the network since this machine started, 0 if it does not say"""
    try: return sum(int(l.split(":")[1].split()[0]) for l in open("/proc/net/dev") if ":" in l and l.split(":")[0].strip() != "lo")
    except (OSError, ValueError, IndexError): return 0


def scroll_name(s):
    """PHerc1218, also written "PHerc. 1218" or 1218"""
    n = "PHerc" + s.lower().replace("pherc", "").strip(". ").upper()
    if n in TOO_LARGE: raise argparse.ArgumentTypeError(f"the fit of {n} alone needs {TOO_LARGE[n]} of memory, more than the {NEEDS} GB that this command is made for; its pieces are there all the same (packs/get.py {n})")
    return n


def is_this_machine_enough():
    """said before anything is fetched: a fit with too little memory is ended by the machine after some minutes, without a word"""
    m, n = memory(), processors()
    if not LINUX: stop(f"this is not a Linux machine. The fit installs its programs with apt-get and needs a Linux machine as root (a cloud machine, a notebook session or a container), with 4 processors and {NEEDS} GB of memory. {LESS}")
    if getattr(os, "geteuid", lambda: 0)(): say("NOTE: you are not root here. The fit installs packages with apt-get; if one is missing and can not be installed, it will stop")
    if 0 < m < NEEDS - 1 and not os.environ.get("ANY_MEMORY"): stop(f"this machine has {m:.1f} GB of memory, {NEEDS} GB are needed for a fit. {LESS} To try the fit all the same, put ANY_MEMORY=1 in front of the command.")
    if n < 4: say(f"NOTE: this machine has {n} processor{'s' * (n > 1)}. On four, 10,000 steps take 7 to 28 hours; here about {4 / n:.2g} times as long, {28 / n:.0f} to {112 / n:.0f} hours")


def the_fit(a, arm, pack, strips):
    """fit_cpu.py until its end state is there -> what it says about itself"""
    F = a.out + "/fit"; S = F + "/out/scores.json"; done = lambda: os.path.exists(F + "/out/state.npz") and read(S).get("steps") == a.steps and not read(S).get("why_ended")
    if done(): say("the fit is finished already"); return read(S)
    name = json.dumps([F, a.scroll, a.z, a.height, arm, a.steps, a.seed, a.sense])
    if not os.path.exists(MARK) or open(MARK).read() != name:
        for p in MADE:
            if os.path.isdir(p) and not (p == "/tmp/out" and not os.path.exists(MARK)): shutil.rmtree(p)
            elif os.path.isfile(p): os.remove(p)
        os.makedirs(os.path.dirname(MARK), exist_ok=True); open(MARK, "w").write(name)
    saved = F + "/ck/state.ckpt"; when = lambda: os.path.getmtime(saved) if os.path.exists(saved) else 0; stuck = 0
    for i in range(5):
        before = when(); t = time.time(); left = a.hours - (time.time() - T0) / 3600
        if left < (.8 if i else .3): raise SystemExit("out of time; the same command goes on from the saved state")
        e = run(sys.executable, os.path.join(HERE, "fit_cpu.py"), a.scroll, pack or "none", *(["--strips", strips] if strips else []), "--z", a.z, "--height", a.height, "--arm", arm, "--seed", a.seed, "--sense", a.sense, "--out", F, "--steps", a.steps, "--hours", f"{left:.3f}", *(["--try"] if a.trial else []), env=dict(os.environ, EVERY="20" if pack else "10"))
        if e == 0 and done(): return read(S)
        why = str(read(S).get("why_ended") or "") if os.path.exists(S) and os.path.getmtime(S) > t - 2 else ""; log = f"The full log: {F}/out/run.log"
        if "out of time" in why: raise SystemExit("out of time; the same command goes on from the saved state")
        if "ran out of memory" in why or e in (-9, -15): stop(f"the machine ran out of memory: it has {memory():.1f} GB, {NEEDS} GB are needed. " + ("On a larger machine the same command goes on from the last saved state. " if when() else "") + log)
        why = why.strip().split("\n")[-1 if why.startswith("Traceback") else 0][:300] or f"exit code {e}"; say("the fit stopped before its end:", why); stuck = 0 if when() > before else stuck + 1
        if stuck == 2: stop(f"the fit stopped twice without getting on. {log}")
        say("it goes on from its last saved state" if when() else "nothing had been saved yet: it begins again"); time.sleep(20)
    stop(f"the fit did not come to its end. {log}")


def the_last_step(a, state, pack):
    """last_step.py in the python that has torch: the fit's own, or this one"""
    P = VENV if os.path.exists(VENV) else sys.executable; more = ["pyarrow", "huggingface_hub"]
    if P == VENV: e = run("uv", "pip", "install", "-q", "--python", P, *more)
    else:
        e = 0 if run(P, "-c", "import torch", stderr=subprocess.DEVNULL) == 0 else pip(P, "torch", "--extra-index-url", "https://download.pytorch.org/whl/cpu"); e = e or pip(P, "numpy", "scipy", "numba", "einops", "pillow", "tqdm", *more)
    if e: raise SystemExit("the packages for the last step could not be installed")
    return run(P, os.path.join(HERE, "last_step.py"), state, "--pieces", pack, "--out", a.out, "--score", *(["--umbilicus", a.umbilicus] if a.umbilicus else []), *(["--try"] if a.trial else []))


def main(argv=None):
    A = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A.add_argument("scroll", type=scroll_name, choices=sorted(SCROLLS)); A.add_argument("--z", type=int, help="the first slice (default: a window of docs/DETAILS.md)"); A.add_argument("--height", type=int, default=1000, help="how many slices (default 1,000)")
    A.add_argument("--only", choices=["pieces", "strips", "none"], help="what the fit is given (default: pieces and strips)"); A.add_argument("--steps", type=int, help="steps of the fit (default 10,000)"); A.add_argument("--try", dest="trial", action="store_true", help="six steps, to see that everything runs"); A.add_argument("--out", help="folder for everything that is written (default: unrolled/SCROLL_zZ)")
    A.add_argument("--fit", metavar="STATE", help="a finished end state: the state.npz of a fit made here, or the organisers' checkpoint with --umbilicus. Only the last step is run"); A.add_argument("--umbilicus", help="the centre line of that checkpoint"); A.add_argument("--pack", help="the scroll's pack, if it is here already"); A.add_argument("--strips", metavar="FILE", help="the strips of the window, if they are here already (.sz, made by fit/parts/strips.py)")
    A.add_argument("--sense", choices=["CW", "ACW"], help="turning sense of the scroll (default: fit/scrolls_cpu.json)"); A.add_argument("--seed", type=int, default=1, help="random start (default 1)"); A.add_argument("--hours", type=float, default=1000, help="stop after this time; the same command goes on"); a = A.parse_args(argv)
    os.environ["PATH"] = os.path.dirname(sys.executable) + os.pathsep + os.environ.get("PATH", ""); os.environ.setdefault("PIP_BREAK_SYSTEM_PACKAGES", "1"); os.environ.setdefault("PIP_ROOT_USER_ACTION", "ignore"); R = SCROLLS[a.scroll]; a.z = R["windows"][0] if a.z is None else a.z; a.sense = a.sense or R["sense"]; a.steps = a.steps or (6 if a.trial else 10000); w = f"{a.scroll}_z{a.z}"
    for f in (a.fit, a.umbilicus, a.pack, a.strips):
        if f and not os.path.exists(f): A.error(f + " is not there")
    if a.fit and a.only in ("strips", "none"): A.error("--fit runs the last step, which needs the pieces")
    if a.scroll in NO_STRIPS and not (a.fit or a.strips) and a.only in (None, "strips"): A.error(f"there are no public fibre strips of {a.scroll}: add --only pieces")
    a.out = os.path.abspath(a.out or f"unrolled/{w}" + (f"_{a.only}" if a.only else "") + ("_try" if a.trial else "")); U = a.out + "/unroll.json"; arm = a.only or "both"
    if os.path.exists(U): raise SystemExit(f"{a.out} is finished already: see unroll.json there, or give another folder as --out")
    if not (a.fit or os.path.exists(a.out + "/fit/out/state.npz")): is_this_machine_enough()
    os.makedirs(a.out, exist_ok=True); D = dict(command=" ".join(["python fit/unroll.py", *(sys.argv[1:] if argv is None else argv)]), scroll=a.scroll, slices=[a.z, a.z + a.height], given={"both": "pieces and strips", "none": "neither pieces nor strips"}.get(arm, arm), steps=a.steps, seed=a.seed, turns=a.sense, trial=a.trial, seconds={}, fetched_gb={}); t = time.time(); had = first = received()
    def took(k): nonlocal t, had; D["seconds"][k] = round(time.time() - t); D["fetched_gb"][k] = round((received() - had) / 1e9, 2); t = time.time(); had = received()
    pack = strips = None
    if a.fit or arm in ("both", "pieces"): say("1. the pack of pieces"); pack = the_pack(a); D["pack"] = dict(file=os.path.basename(pack), sha256=digest(pack)); took("pack")
    if not a.fit and arm in ("both", "strips"): say("2. the public fibre strips"); strips = the_strips(a, w); D["strips_file_sha256"] = digest(strips); took("strips")
    if a.fit: state = a.fit
    else:
        say(f"3. the spiral fit, {a.steps:,} steps, turning {'clockwise' if a.sense == 'CW' else 'counter-clockwise'} ({a.sense}{', from fit/scrolls_cpu.json' if a.sense == R['sense'] else ', as asked; fit/scrolls_cpu.json says ' + R['sense']}), given: {D['given']}"); S = the_fit(a, arm, pack, strips); took("fit"); state = a.out + "/fit/out/state.npz"; D["fit"] = S; G = S.get("slab", {}); L = (S.get("looks") or {}).get(str(a.steps), {}).get(arm, {})
        D.update(pieces=G.get("pieces"), pieces_cm2=G.get("pieces_cm2"), strips=G.get("strips", 0), strips_cm2=G.get("strips_cm2", 0), test_sheets=L.get("patches", 0), test_sheets_after_the_fit=L.get("share"))
        if strips: D["strips_from"] = G.get("strips_from")
    if pack:
        say("4. the last step, and the test sheets before and after"); e = the_last_step(a, state, pack); took("last_step")
        if e: raise SystemExit("the last step stopped, see above; the end state of the fit is in " + state)
        K = read(a.out + "/last_step.json"); D["last_step"] = K; D.update(test_sheets=K["test_sheets"], test_sheets_after_the_fit=K.get("sheets_before"), test_sheets_after_the_last_step=K.get("sheets_after"), windings=K["windings"], points_every_voxels=K["written_every_voxels"])
    else:
        shutil.copy2(a.out + "/fit/out/windings.zip", a.out + "/windings.zip"); D.update(windings=len(range(D["fit"]["surfaces"]["windings"][0], D["fit"]["surfaces"]["windings"][1] + 1)) - len(D["fit"]["surfaces"]["empty"]), points_every_voxels=10)
    V = VENV if os.path.exists(VENV) else sys.executable; v = subprocess.run([V, "-c", "import sys, json, importlib.metadata as m; print(json.dumps(dict(python=sys.version.split()[0], **{k: m.version(k) for k in ('torch', 'numpy', 'scipy', 'numba')})))"], capture_output=True, text=True); D["versions"] = dict(json.loads(v.stdout) if v.returncode == 0 else {}, organisers_code="github.com/ScrollPrize/villa " + "ecd2c46e6d4c97efb8f18b3b1e0af4cb5f66e3ce")
    D["seconds"]["all"] = round(time.time() - T0); D["fetched_gb"]["all"] = round((received() - first) / 1e9, 2); json.dump(D, open(U + ".new", "w"), indent=1); os.replace(U + ".new", U)
    say(("A TRY, no result. " if a.trial else "") + f"{a.scroll}, slices {a.z:,} to {a.z + a.height:,}, given {D['given']}: " + ("no public test sheet reaches these slices, so there is no share to print" if not D["test_sheets"] else f"share of the {D['test_sheets']} public test sheets' area on one winding: {D.get('test_sheets_after_the_fit')} %" + (f" after the fit, {D['test_sheets_after_the_last_step']} % after the last step" if pack else " after the fit")))
    if strips: say("The fit was given " + str(D.get("strips_from")))
    if D["fetched_gb"]["all"]: say("this start took in over the network, in GB:", ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in D["fetched_gb"].items()))
    say(f"written: {a.out}/windings.zip ({D['windings']} windings, tifxyz, a point every {D['points_every_voxels']} voxels) and {U}"); say("If you use the pieces or this program, please credit: Arathy P M, cleanpieces (2026), https://github.com/pmaariee-byte/vesuvius-cleanpieces. Code: MIT licence. Data: CC BY-NC 4.0."); return 0


if __name__ == "__main__": sys.exit(main())
