"""python carry.py pack STATE.ckpt OUT.npz | python carry.py unpack OUT.npz STATE.ckpt : the saved state of a running fit in few bytes, for another machine to go on from.
Not exact: the fitted numbers are kept in whole steps of their largest value / 32,000, the optimiser's mean squares in 254 steps of their logarithm, and its running means (which only remember about ten steps) start again from nothing. A fit that went on from one says so."""
import io, json, os, sys, time
import numpy as np, torch
def walk(x, big, name=""):
    if torch.is_tensor(x):
        if x.numel() <= 1e6 or x.dtype != torch.float32: return x
        big.append((name, x)); return dict(__big__=len(big) - 1, shape=tuple(x.shape))
    if isinstance(x, dict): return {k: walk(v, big, k) for k, v in x.items()}
    if isinstance(x, (list, tuple)): return type(x)(walk(v, big, name) for v in x)
    return x
def fill(x, big):
    if isinstance(x, dict): return big[x["__big__"]] if "__big__" in x else {k: fill(v, big) for k, v in x.items()}
    if isinstance(x, (list, tuple)): return type(x)(fill(v, big) for v in x)
    return x
def pack(a, b):
    t = time.time(); d = torch.load(a, map_location="cpu", weights_only=False, mmap=True); own = {v.untyped_storage().data_ptr() for v in d["spiral_and_transform"].values()}; big = []; f = walk(d, big); s = io.BytesIO(); torch.save(f, s); O = dict(rest=np.frombuffer(s.getvalue(), np.uint8)); how = []
    for i, (name, x) in enumerate(big):
        v = x.numpy(); m = float(np.abs(v).max()) or 1.
        if name == "exp_avg": how.append(("nothing", list(v.shape))); continue
        if name == "exp_avg_sq": q = np.where(v > 0, 1 + np.rint(254 * np.clip(1 + np.log2(np.maximum(v, 1e-45) / m) / 40, 0, 1)), 0).astype(np.uint8); how.append(("log", m)); O[f"low{i}"] = q; continue
        if x.untyped_storage().data_ptr() in own: q = np.rint(v / (m / 32000)).astype(np.int16); q = np.diff(q, axis=-1, prepend=np.int16(0)).astype(np.int16); how.append(("steps", m))
        else: n = bool((v >= 0).all()); q = (np.sqrt(v / m) if n else v / m).astype(np.float16).view(np.int16); how.append(("root" if n else "half", m))
        q = q.view(np.uint16); O[f"low{i}"], O[f"high{i}"] = (q & 255).astype(np.uint8), (q >> 8).astype(np.uint8)
    np.savez_compressed(b + ".tmp.npz", how=json.dumps(how), step=int(d["completed_iterations"]), **O); os.replace(b + ".tmp.npz", b); print("carry: step", d["completed_iterations"], round(os.path.getsize(b) / 1e6, 1), "MB of", round(os.path.getsize(a) / 1e6), "in", round(time.time() - t), "s", flush=True)
def unpack(a, b):
    z = np.load(a); how = json.loads(str(z["how"])); big = []
    for i, (k, m) in enumerate(how):
        if k == "nothing": big.append(torch.zeros(m)); continue
        if k == "log": q = z[f"low{i}"].astype(np.float32); big.append(torch.from_numpy(np.where(q > 0, np.float32(m) * np.exp2(((q - 1) / 254 - 1) * 40), 0).astype(np.float32))); continue
        q = (z[f"low{i}"].astype(np.uint16) | (z[f"high{i}"].astype(np.uint16) << 8)).view(np.int16)
        if k == "steps": v = np.cumsum(q, axis=-1, dtype=np.int16).astype(np.float32) * np.float32(m / 32000)
        else: v = q.view(np.float16).astype(np.float32); v = (v * v if k == "root" else v) * np.float32(m)
        big.append(torch.from_numpy(np.ascontiguousarray(v)))
    d = fill(torch.load(io.BytesIO(z["rest"].tobytes()), map_location="cpu", weights_only=False), big); d["went_on_from_a_rounded_state_at"] = int(z["step"]); os.makedirs(os.path.dirname(b), exist_ok=True); torch.save(d, b + ".tmp"); os.replace(b + ".tmp", b); print("unpacked: step", int(z["step"]))
if __name__ == "__main__": dict(pack=pack, unpack=unpack)[sys.argv[1]](*sys.argv[2:4])
