"""Reads a fit the way a graphics card read it. With villa's setting model_flow_field_direct_lr (on by default) its fit on a card takes the coarse of its two flow lattices directly at every point; without a card villa
first resamples that lattice onto the fine one, which between the nodes is a slightly different surface. patch() gives a processor the direct way (flow_triton.py, _rk4d_fwd_kernel). For reading only: no gradients."""


def made_on_a_card(state, config):
    """state: what lies in the file. A checkpoint of fit_spiral.py holds a random state for each card; our own state.npz says made_on"""
    return bool(config.get("model_flow_field_direct_lr")) and (config.get("made_on") == "card" or ("torch_cuda_rng_states" in state and len(state["torch_cuda_rng_states"]) > 0))


def patch():
    import torch, flow_fields as F, flow_triton as K
    def get_integrator(s):
        low, high = s.flows[0].detach(), s.flows[1].detach(); g = K._field_geoms(low, high); a, b = torch.tensor(g[0:6:2]), torch.tensor(g[1:6:2]); m = torch.tensor([float(n - 1) for n in low.shape[2:]])
        def integrate(y, h, n_steps, reverse=False):
            for k in F._slab_order(s.num_stages, reverse):
                lo, hi = low[k], high[k]; y = F._rk4_sampler_loop(y, lambda p: F.sample_field(torch.minimum((p * a + b).clamp(min=0.), m) / m, lo) + F.sample_field(p, hi), h, n_steps)
            return y
        return integrate
    F.CartesianFlowField.get_integrator = get_integrator
