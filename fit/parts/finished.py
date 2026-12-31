"""What fit/last_step.py fetches by itself: a finished fit by its name (the list is fit/finished.json), and the organisers' code at the commit that all fits here were made with."""
import importlib.util, json, os, pathlib, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); COMMIT = "ecd2c46e6d4c97efb8f18b3b1e0af4cb5f66e3ce"


def fits():
    with open(os.path.join(HERE, "..", "finished.json"), encoding="utf-8") as f: return json.load(f)


def fetch(name, to, address=None):
    """the end state and the pieces of a finished fit -> their paths in the folder `to`. A file that is there already is not fetched again; each must have the SHA-256 sum of the list"""
    D = fits()
    if name not in D["fits"]: raise SystemExit(f"{name} is not a file, and not one of the finished fits: " + ", ".join(D["fits"]))
    address = address or D["page"].replace("/datasets/", "/api/v1/datasets/download/")          # one file: ADDRESS/NAME
    if os.path.isdir(address): address = pathlib.Path(address).resolve().as_uri()
    if "://" not in address: raise SystemExit("fit/finished.json does not say where the finished fits lie: give the folder or the address with --from")
    s = importlib.util.spec_from_file_location("packs_get", os.path.join(HERE, "..", "..", "packs", "get.py")); get = importlib.util.module_from_spec(s); s.loader.exec_module(get)          # the same download as for the packs
    print(f"{name}: {D['fits'][name]['what']}", flush=True); os.makedirs(to, exist_ok=True); F = [D["fits"][name][k] for k in ("state", "pieces")]
    if not all([get.one(address, f, to) for f in F]): raise SystemExit(f"the files of {name} could not be fetched from {address}")
    return [os.path.join(to, f["file"]) for f in F]


def code(to):
    """the folder of the organisers' code, fetched with git: one folder of one commit, about 5 MB. If that fails the caller says how to get it by hand"""
    d = os.path.join(to, "villa"); git = lambda *a: subprocess.run(["git", "-C", d, *a], check=True, env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    if not os.path.exists(os.path.join(d, "spiral-fitting", "transforms.py")):
        print("the organisers' code: github.com/ScrollPrize/villa, folder spiral-fitting, commit", COMMIT[:8], flush=True); os.makedirs(d, exist_ok=True)
        try: git("init", "-q"); git("remote", "add", "origin", "https://github.com/ScrollPrize/villa"); git("sparse-checkout", "set", "spiral-fitting"); git("fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", COMMIT); git("checkout", "-q", "FETCH_HEAD")
        except (OSError, subprocess.CalledProcessError) as e: print("  not fetched:", e, flush=True)
    return d
