"""One picture: a slice across the box, the published prediction on the left, the clean pieces on the right."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from .pieces import squares

PAL = np.array([[255, 66, 56], [52, 214, 94], [40, 140, 255], [255, 220, 30], [200, 100, 255], [90, 225, 255], [255, 155, 20], [255, 120, 190], [40, 235, 185], [190, 235, 70], [150, 175, 255], [255, 185, 165]], float)


def cut_lines(X, F, z):
    """where the plane z crosses the filled squares F of a patch -> segments (n, 2, 2), x y"""
    i, j = np.nonzero(F); Q = np.stack([X[i, j], X[i + 1, j], X[i, j + 1], X[i + 1, j + 1]], 1).astype(float); T = np.concatenate([Q[:, :3], Q[:, 1:]])      # the four corners of every filled square: two triangles that share the middle two
    if not len(T): return np.zeros((0, 2, 2))
    s = T[..., 2] >= z + 1e-4; T, s = T[(s.any(1) & ~s.all(1))], s[(s.any(1) & ~s.all(1))]; lone = np.where(s.sum(1) == 1, s.argmax(1), (~s).argmax(1)); i = np.arange(len(T)); p, q, r = T[i, lone], T[i, (lone + 1) % 3], T[i, (lone + 2) % 3]
    f = lambda u, v: u[:, :2] + ((z + 1e-4 - u[:, 2]) / (v[:, 2] - u[:, 2]))[:, None] * (v[:, :2] - u[:, :2]); return np.stack([f(p, q), f(p, r)], 1)
def colours(P):
    """P: piece -> some of its points in the picture. Taken from the longest down, each gets the colour that is furthest from its neighbours'"""
    names = sorted(P, key=lambda k: -len(P[k])); used = np.zeros(len(PAL)); C, at, cell = {}, {}, {}; N = [set() for _ in names]
    for i, k in enumerate(names): [cell.setdefault(tuple(c), set()).add(i) for c in np.unique((np.asarray(P[k]) // 20).astype(int), axis=0).tolist()]
    for (u, v), m in cell.items():                                                         # neighbours: within two or three cells of 20 voxels
        o = set().union(*[cell.get((u + e, v + g), ()) for e in range(-2, 3) for g in range(-2, 3)]); [N[i].update(o) for i in m]
    D = np.linalg.norm(PAL[:, None] - PAL[None], axis=2); at = {}
    for i, k in enumerate(names): near = [at[j] for j in N[i] if j in at and j != i]; v = (np.minimum(D[:, near].min(1), 130.) if near else np.full(len(PAL), 130.)) - 6 * used / max(used.max(), 1); at[i] = int(np.argmax(v)); used[at[i]] += 1; C[k] = tuple(int(x) for x in PAL[at[i]])
    return C
def draw_lines(ground, L, C, lo, s, width=3.4):
    """L: piece -> segments; a dark rim under each line keeps neighbours apart"""
    im = Image.fromarray(ground); d = ImageDraw.Draw(im)
    for rim in (1.5, 0.):
        r = (width / 2 + rim / 2) * s
        for k, S in L.items():
            col = (8, 8, 10) if rim else C[k]
            for (a, b) in ((S - lo + .5) * s).tolist(): d.line([tuple(a), tuple(b)], fill=col, width=int(round(2 * r))); d.ellipse([a[0] - r, a[1] - r, a[0] + r, a[1] + r], fill=col); d.ellipse([b[0] - r, b[1] - r, b[0] + r, b[1] + r], fill=col)
    return np.asarray(im)


def picture(path, z, box, scan, mask, patches, title):
    """scan: the scan's slice z over the box (or None), mask: the prediction's slice (bool); patches: [(long piece, grid x y z)]"""
    lo = np.array([box[2, 0], box[1, 0]]); h, w = mask.shape; s = max(1, round(1000 / max(h, w)))
    if scan is None: g = np.where(mask, 70., 14.)
    else:
        v = scan[scan > 0]; a, b = np.percentile(v, [1, 99.7]) if len(v) else (0, 255); g = np.clip((scan.astype(float) - a) / max(b - a, 1), 0, 1) ** .9 * 175 + 12; g[scan == 0] = 10
    base = np.repeat(np.asarray(Image.fromarray(g.astype(np.uint8)).resize((w * s, h * s), Image.BICUBIC))[..., None], 3, 2)
    big = np.asarray(Image.fromarray(mask).resize((w * s, h * s), Image.NEAREST)); left = base.copy(); left[big] = (left[big] * .35 + np.array([255, 190, 60]) * .65).astype(np.uint8)
    L = {}
    for piece, X in patches:
        V = X[..., 2] > 0; S = cut_lines(X, squares(V), z)
        if len(S): L.setdefault(piece, []).append(S)
    L = {i: np.concatenate(v) for i, v in L.items()}; C = colours({i: v.mean(1)[::2] for i, v in L.items()}); right = draw_lines(base, L, C, lo, s, 2.6)
    gap, top = 16, 34; im = Image.new('RGB', (2 * w * s + gap, h * s + top), (14, 15, 18)); d = ImageDraw.Draw(im); font = ImageFont.load_default(size=18)
    for x, A, text in ((0, left, 'published surface prediction'), (w * s + gap, right, f'clean pieces, one colour a joined piece ({len(L)} here)')):
        im.paste(Image.fromarray(A), (x, top)); d.text((x + 4, 7), text, (240, 240, 238), font)
    d.text((im.width - 4, 7), title, (165, 168, 175), font, anchor='ra'); im.save(path)
