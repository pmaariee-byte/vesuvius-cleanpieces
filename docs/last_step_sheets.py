"""python docs/last_step_sheets.py             draws docs/last_step_sheets.png from docs/last_step_sheets.npz (numpy and pillow are enough): the 111 public test sheets of PHerc. 1218, slices 14,500 to 15,500, before and after the last step
python docs/last_step_sheets.py FOLDER      makes the .npz new first: fetches the finished fit, its pieces and the test sheets into FOLDER, takes the step and reads every square of every sheet
                                            (Linux, macOS or Windows, no graphics card; packages as for fit/last_step.py --score)
python docs/last_step_sheets.py best        draws docs/best_fit_sheets.png from docs/best_fit_sheets.npz and writes its figures to docs/best_fit_sheets.json: the 719 public test sheets of PHerc. 0800, slices 11,000 to 12,000, before and after the last step with its finer pass
python docs/last_step_sheets.py best FOLDER STATE PIECES    makes that .npz new from the fit's end state (state.npz) and the pieces of its window
A test sheet is a grid of squares with sides of 2 voxels. The measure (the organisers', as in fit/last_step.py) says for every square whether it lies on the winding of its sheet and counts all squares alike. So a sheet drawn
square by square is flat and true to scale, and the blue share of a row, light and dark together, is the printed figure. Every sheet is drawn, the largest first, at the same place in all rows. Nothing is chosen."""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); DATA = os.path.join(HERE, "last_step_sheets.npz"); PICTURE = os.path.join(HERE, "last_step_sheets.png"); FIT = "PHerc1218_z14500_strips"
ROWS = (("before", "on the winding: the finished fit, with public fibre strips, without the pieces"), ("after", "after the last step"), ("turned", "control, every piece turned to a wrong place"))
COLOURS = np.array([(251, 200, 130), (196, 70, 20), (12, 52, 130), (122, 176, 236)], np.uint8)          # off the winding before and now; on it before, now off; off it before, now on; on it both times. Blue is on, dark is changed
BEST = dict(path=os.path.join(HERE, "best_fit_sheets.npz"), to=os.path.join(HERE, "best_fit_sheets.png"), rows=(("before", "on the winding: the finished fit, made with the pieces and public fibre strips"), ("after", "after the last step with the finer pass")), every=5)          # the second picture: two rows, one pixel for 5 x 5 squares
INK, PAPER = (25, 25, 25), (255, 255, 255)
WIDE, EDGE, GAP, HEAD, FOOT, EVERY, SQUARE = 1800, 24, 5, 62, 74, 3, 2          # pixels; shown at half the size. EVERY: one pixel stands for 3 x 3 squares, its colour is that of the middle one. SQUARE: side in voxels


def read(folder, address=None, villa=None, atlas=None, fit=None, data=DATA, rows=ROWS, fine=False):
    """every square of the test sheets before the step, after it and after the control -> DATA. fit: the end state and the pieces of another fit, as two files; fine: with the finer pass (--finer)"""
    sys.path.insert(0, os.path.join(HERE, "..", "fit")); import last_step as L; os.makedirs(folder, exist_ok=True); state, own = fit or L.finished.fetch(FIT, folder, address)
    os.environ.update(FIT_SPIRAL_DEVICE="cpu", FIT_SPIRAL_TRITON="0", CUDA_VISIBLE_DEVICES="", VC_DISABLE_NATIVE_SPIRAL_SAMPLING="1"); import torch; L.villa(villa or L.finished.code(folder))
    c = json.loads(str(np.load(state)["config"])); z0, z1 = int(c["z_begin"]), int(c["z_end"]); P, scroll, um = L.read_pieces(own, z0, z1); S = [g for _, g in L.sheets(scroll, z0, z1, atlas or L.SHEETS)]; import pyarrow; pyarrow.default_memory_pool().release_unused(); M, _, line = L.load(state, None); there = []; seen = {}; said = {}
    with torch.inference_mode():
        T = M.get_slice_to_spiral_transform(); drt = M.get_dr_per_winding(); dr = float(drt); X = [g[g[..., 0] >= 0] for _, g, *_ in P]; X = [v[np.unique(np.linspace(0, len(v) - 1, L.SETTING["points"]).astype(int))] for v in X]
        def moved(X):          # as in fit/last_step.py
            q = torch.cat([T(x) for x in torch.from_numpy(np.concatenate(X)).float().split(1 << 16)]).numpy().astype(np.float64); Q = np.arctan2(q[:, 1], q[:, 2]) % L.TAU, q[:, 0], np.hypot(q[:, 1], q[:, 2]) / dr, np.repeat(np.arange(len(X)), [len(v) for v in X])
            if fine: import finer; return L.Moved(T, *finer.solve((L.Grid, L.middle, L.hold, L.SETTING), Q, [p[2] for p in P], z0, z1, T, dr, said)[:2], dr)
            G, field, _ = L.solve(*Q, z0, z1); return L.Moved(T, G, L.hold(field, G.drho) if float((1 + np.diff(field, axis=2) / G.drho < .25).mean()) > L.MOST_FOLDED else field, dr)
        for name, of in (("before", lambda: T), ("after", lambda: moved(X)), ("turned", lambda: moved(L.half_a_turn(X, line)))):
            if name not in dict(rows): continue
            N = of(); seen[name] = []
            for i, g in enumerate(S): seen[name].append(L.judge(N, drt, [(i, g)], .5, z0, z1)[3][0].numpy())
            print(name, flush=True)
    for g in S:          # the squares that count: all four corners there, and inside the slices of the fit
        ok = g[..., 0] >= 0; q = np.stack([g[:-1, :-1, 0], g[1:, :-1, 0], g[:-1, 1:, 0], g[1:, 1:, 0]]); there.append(ok[:-1, :-1] & ok[1:, :-1] & ok[:-1, 1:] & ok[1:, 1:] & (q.max(0) >= z0) & (q.min(0) < z1))
    keep = [i for i, t in enumerate(there) if t.any()]; pack = lambda A: np.packbits(np.concatenate([A[i].ravel() for i in keep])); np.savez_compressed(data, shapes=np.array([there[i].shape for i in keep], np.int32), voxel_um=um, there=pack(there), **{k: pack(v) for k, v in seen.items()})


def sheets(path=DATA, rows=ROWS):
    """-> [(there, {row: on its winding})], the largest sheet first, and the side of a square in cm"""
    d = np.load(path); n = [int(h) * int(w) for h, w in d["shapes"]]; cut = np.cumsum(n)[:-1]; get = lambda k: [a.reshape(s) for a, s in zip(np.split(np.unpackbits(d[k])[:sum(n)].astype(bool), cut), d["shapes"])]
    A = {k: get(k) for k in ("there", *(k for k, _ in rows))}; order = sorted(range(len(n)), key=lambda i: -int(A["there"][i].sum())); return [(A["there"][i], {k: A[k][i] for k, _ in rows}) for i in order], SQUARE * float(d["voxel_um"]) / 1e4


def shares(S): a = sum(int(t.sum()) for t, _ in S); return {k: 100 * sum(int(on[k].sum()) for _, on in S) / a for k in S[0][1]}


def places(S, wide):
    """the top left corner of every sheet: each one as high up as its outline goes, then as far left as it goes"""
    sky = np.zeros(wide, int); out = []
    for t, _ in S:
        c = t.any(0); up = np.where(c, t.argmax(0), 1 << 20); down = np.where(c, t.shape[0] - t[::-1].argmax(0), 0); w = len(c); assert w <= wide, "a sheet is wider than the picture"
        y = np.lib.stride_tricks.sliding_window_view(sky, w); y = np.where(c, y - up, -(1 << 20)).max(1); x = int(y.argmin()); y = max(int(y[x]), 0); out.append((x, y)); r = np.zeros(wide, int); r[x:x + w] = np.where(c, y + down + GAP, 0)
        for s in range(-GAP, GAP + 1): sky = np.maximum(sky, np.roll(r, s) if 0 <= x + s and x + w + s <= wide else 0)
    return out


def draw(path=DATA, to=PICTURE, rows=ROWS, every=EVERY):
    S, side = sheets(path, rows); say = shares(S); all_ = sum(int(t.sum()) for t, _ in S); new = {k: [100 * sum(int((on[a] & ~on[b]).sum()) for _, on in S) / all_ for a, b in ((k, "before"), ("before", k))] for k, _ in rows}; T = []
    for t, on in S:
        m = every // 2
        if not t[m::every, m::every].any(): continue          # smaller than one pixel
        i, j = np.nonzero(t[m::every, m::every].any(1))[0], np.nonzero(t[m::every, m::every].any(0))[0]; box = np.s_[i[0]:i[-1] + 1, j[0]:j[-1] + 1]; T.append((t[m::every, m::every][box], {k: v[m::every, m::every][box] for k, v in on.items()}))
    P = places(T, WIDE - 2 * EDGE); high = max(y + t.shape[0] for (t, _), (_, y) in zip(T, P)); I = Image.new("RGB", (WIDE, len(rows) * (high + HEAD) + FOOT), PAPER); D = ImageDraw.Draw(I); font = lambda n: ImageFont.load_default(n)
    for r, (k, words) in enumerate(rows):
        top = r * (high + HEAD); D.text((EDGE, top + 14), f"{say[k]:.1f} %", INK, font(36)); D.text((EDGE + 150, top + 22), words + (f": {new[k][0]:.1f} % came onto it, {new[k][1]:.1f} % left it" if r else ""), INK, font(27)); A = np.full((high, WIDE - 2 * EDGE, 3), 255, np.uint8)
        for (t, on), (x, y) in zip(T, P): a = A[y:y + t.shape[0], x:x + t.shape[1]]; a[t] = COLOURS[2 * on[k][t] + on["before"][t]]
        I.paste(Image.fromarray(A), (EDGE, top + HEAD))
    y = I.height - 40; cm = round(1 / (side * every)); D.line([(EDGE, y), (EDGE + cm, y)], INK, 5); D.text((EDGE + cm + 14, y - 15), "1 cm", INK, font(25)); x = EDGE + cm + 130
    for c, words in ((3, "on the winding of its sheet"), (2, "newly on it"), (0, "off it"), (1, "newly off it")): D.rectangle([x, y - 12, x + 24, y + 12], tuple(int(v) for v in COLOURS[c])); D.text((x + 36, y - 15), words, INK, font(25)); x += 60 + int(D.textlength(words, font(25))) + 40
    I.quantize(128, dither=Image.Dither.NONE).save(to, optimize=True); print(f"{os.path.basename(to)}: {len(S)} sheets, {sum(int(t.sum()) for t, _ in S) * side ** 2:.1f} cm2, {I.width} x {I.height}, {os.path.getsize(to):,} bytes; " + ", ".join(f"{k} {v:.2f} %" for k, v in say.items())); return say


def counted(S):
    """what the caption of the second picture says besides: per cent of the area that came onto its winding and that left it, and the sheets with at least 95 % of their area on it, before and after"""
    a = sum(int(t.sum()) for t, _ in S); part = lambda x, y: round(100 * sum(int((on[x] & ~on[y]).sum()) for _, on in S) / a, 3); return dict(came_onto_it=part("after", "before"), left_it=part("before", "after"), sheets_at_least_95=[sum(on[k].sum() >= .95 * t.sum() for t, on in S).item() for k in ("before", "after")])


if __name__ == "__main__":
    if sys.argv[1:2] == ["best"]:
        if len(sys.argv) > 2: read(sys.argv[2], fit=sys.argv[3:5], data=BEST["path"], rows=BEST["rows"], fine=True)
        say = draw(**BEST); S, side = sheets(BEST["path"], BEST["rows"])
        with open(BEST["to"][:-3] + "json", "w", encoding="utf-8", newline="\n") as f: json.dump(dict(fit=9970, finer=True, scroll="PHerc. 0800", slices="11,000-12,000", sheets=len(S), cm2=round(sum(int(t.sum()) for t, _ in S) * side ** 2, 1), **{k: round(v, 2) for k, v in say.items()}, **counted(S)), f, indent=1)
    else:
        if len(sys.argv) > 1: read(sys.argv[1])
        draw()
