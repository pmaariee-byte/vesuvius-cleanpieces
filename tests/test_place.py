"""packs/place.py on made-up sheets whose distance is known. No network."""
import importlib.util, os
import numpy as np

spec = importlib.util.spec_from_file_location('place', os.path.join(os.path.dirname(__file__), '..', 'packs', 'place.py')); place = importlib.util.module_from_spec(spec); spec.loader.exec_module(place)


def flat(y, step, at=0): z, x = np.meshgrid(np.arange(500, 700, step) + at, np.arange(1000, 1200, step) + at, indexing='ij'); return np.stack([x, np.full(z.shape, y), z], -1).astype(np.float32)          # x y z; the centre lies at y 1,000, x 1,100


def test_distance_and_sign():
    P = [flat(1100.5, 10), flat(899., 10)[::-1], flat(1208.5, 10)]; Q = np.concatenate([flat(y, 8, 1)[..., ::-1].reshape(-1, 3) for y in (1100, 900, 1200)]); e, i, _ = place.distances(P, Q, (1000, 1100), 7.); assert np.allclose(place.one_each(e, i), [.5, 1.])          # half a voxel and one voxel further out; the third, 8.5 off, does not count
