"""The flow field read with the points dealt out to the processor's threads (fit/parts/drv_cpu.py, shared_sampler): the same numbers as villa's own function, to the last bit. No network."""
import os, sys, types

import pytest

torch = pytest.importorskip('torch')
FIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'fit')


def test_shared_sampler_gives_the_same_numbers():
    """reading the flow field with the points dealt out to the threads: every number as villa's own function gives it"""
    src = open(os.path.join(FIT, "parts", "drv_cpu.py"), encoding="utf-8").read(); src = src[src.index("def shared_sampler()"):src.index("\ntry:", src.index("def shared_sampler()"))]
    def sample_field(p, f):
        q = torch.nn.functional.grid_sample(f[None], (p * 2. - 1.).view(1, -1, 1, 1, 3).flip(-1), mode="bilinear", padding_mode="border", align_corners=True); return q.squeeze(0).squeeze(-2).squeeze(-1).T.view(*p.shape[:-1], 3)
    m = types.ModuleType("flow_fields"); m.sample_field = sample_field; old = sys.modules.get("flow_fields"); sys.modules["flow_fields"] = m; n = torch.get_num_threads()
    try:
        torch.set_num_threads(3); g = dict(torch=torch, os=os); exec(src, g)
        if torch.cuda.is_available(): pytest.skip("only used without a graphics card")
        assert g["shared_sampler"]().startswith("on") and m.sample_field is not sample_field; f = torch.randn(3, 9, 30, 30)
        with torch.no_grad():
            for k in (1, 2047, 2048, 2049, 7001): p = torch.rand(k, 3) * 1.4 - .2; assert torch.equal(m.sample_field(p, f), sample_field(p, f))
            p = torch.rand(8, 700, 3); assert torch.equal(m.sample_field(p, f), sample_field(p, f))
    finally:
        torch.set_num_threads(n); sys.modules.pop("flow_fields"); old is None or sys.modules.__setitem__("flow_fields", old)
