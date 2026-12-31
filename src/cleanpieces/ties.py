"""Which patches lie on one winding, said in the spiral fit's own form (same_windings.json): one point collection for every joined piece
with two patches or more, one point a patch, on a grid point near its middle, each point followed by its nearest (the fit takes neighbouring pairs)."""
import json
import numpy as np

from .pieces import squares


def own_point(X):
    """x, y, z of one grid point of the patch X (rows, columns, 3): a corner of a filled square, near the middle of the filled squares"""
    ij = np.argwhere(squares(X[..., 2] > 0))
    if not len(ij): return None
    i, j = ij[np.argmin(((ij - ij.mean(0)) ** 2).sum(1))]; return X[i, j].astype(float)


def same_windings(patches):
    """-> the file's content as a dict"""
    G = {}
    for p in patches:
        at = own_point(p['g'])
        if at is not None: G.setdefault(p['long_piece'], []).append(at)
    C = {}; step = 10 ** max(3, len(str(max(map(len, G.values()), default=1))))       # so that no two points get one number
    for cid, at in enumerate((v for _, v in sorted(G.items()) if len(v) >= 2), 1):
        left = list(np.array(at)); chain = [left.pop(int(np.argmin([q.sum() for q in left])))]
        while left: chain.append(left.pop(int(np.argmin([((q - chain[-1]) ** 2).sum() for q in left]))))
        C[str(cid)] = dict(name=f'cleanpieces_{cid}', points={str(cid * step + k): dict(p=[float(v) for v in q]) for k, q in enumerate(chain)})
    return dict(vc_pointcollections_json_version='1', collections=C)


def write(path, patches):
    D = same_windings(patches)
    with open(path, 'w', encoding='utf-8') as f: json.dump(D, f)
    return len(D['collections'])
