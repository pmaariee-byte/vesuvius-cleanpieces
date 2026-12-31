"""The input of a real example for villa's refine_spiral_checkpoint.py (the change in this folder): one of the finished fits in the form that the organisers' own programs read.
    python fit/villa/example.py FOLDER --villa VILLA/spiral-fitting
FOLDER receives (PHerc. 1218, slices 14,500-15,500)
  checkpoint_fitted.ckpt, umbilicus.json   the organisers' spiral fit, 10,000 steps on publicly available fibre strips (AFV v2 by praveenperera, CC BY-NC 4.0), without the pieces; 316 MB
  patches/    the pieces of these slices, each a tifxyz folder (CC BY-NC 4.0)
  held_out/   the public test sheets that reach into these slices, read from their own address. Neither the fit nor the pieces were made with them
Then, in villa:
    python spiral-fitting/refine_spiral_checkpoint.py FOLDER/checkpoint_fitted.ckpt FOLDER/patches FOLDER/refined --held-out FOLDER/held_out --voxel-size-um 8.64
Needs numpy scipy torch numba einops pillow tqdm pyarrow huggingface_hub, and pyro-ppl trimesh matplotlib for villa's own code."""
import argparse, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
import last_step, finished          # last_step.py puts fit/parts on the path
FIT = "PHerc1218_z14500_strips"


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("folder"); a.add_argument("--villa", required=True, help="the organisers' folder spiral-fitting")
    a.add_argument("--from", dest="address", help="where the finished fit lies, if not at the address in fit/finished.json: an address or a folder"); a.add_argument("--no-sheets", action="store_true", help="leave out held_out/"); a = a.parse_args(argv); to = lambda name: os.path.join(a.folder, name)
    if os.path.exists(to("checkpoint_fitted.ckpt")): raise SystemExit(a.folder + " holds an example already: give another folder")
    state, pieces = finished.fetch(FIT, to("fetched"), a.address); import torch; last_step.villa(a.villa); from tifxyz import save_tifxyz
    M, c, *_ = last_step.load(state, None); z0, z1 = int(c["z_begin"]), int(c["z_end"]); d = np.load(state)
    torch.save(dict(spiral_and_transform=M.state_dict(), cfg=c, z_begin=z0, z_end=z1, spiral_outward_sense=str(d["sense"]), z_direction_is_top_to_bottom=None), to("checkpoint_fitted.ckpt")); del M
    with open(to("umbilicus.json"), "w") as f: json.dump({"control_points": [dict(z=float(z), y=float(y), x=float(x)) for z, y, x in d["umbilicus"]]}, f)
    P, scroll, um, *_ = last_step.read_pieces(pieces, z0, z1); print(len(P), "pieces ->", to("patches"), flush=True)
    for name, g, _ in P: save_tifxyz(g, to("patches"), name, 10, um, "cleanpieces, CC BY-NC 4.0")
    if not a.no_sheets:
        S = last_step.sheets(scroll, z0, z1, last_step.SHEETS); print(len(S), "test sheets ->", to("held_out"), flush=True)
        for name, g in S: save_tifxyz(g, to("held_out"), name, 2, um, "public test sheet, address in packs/test_sheets.json")
    print("ready:", a.folder); return 0


if __name__ == "__main__": sys.exit(main())
