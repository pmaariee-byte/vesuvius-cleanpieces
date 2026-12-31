# The last step as a change to villa

`0001-refine-spiral-checkpoint.patch` adds one program to villa's folder `spiral-fitting`: `refine_spiral_checkpoint.py`, with a test and a section in the README there. It moves a finished fit of `fit_spiral.py` onto a folder of tifxyz patches, without training and without a graphics card, and writes an ordinary checkpoint. No code that is there already changes. Made on 31 December 2026 for villa's main of that day, commit `9ee16ebed686ee367225fb700c64758f603a9459`. It is proposed to villa as [pull request 3247](https://github.com/ScrollPrize/villa/pull/3247). Licence: MIT, as villa.

`fit/last_step.py` beside it does the same step on its own and writes the moved surface. This program also writes the moved checkpoint, which villa's other programs read. A checkpoint holds one distance from each winding to the next, so between two windings the shift goes straight from one to the other; `last_step.py` applies it at every point. The windings are the same, 0.02 voxels apart at the median, but the test sheets read a little lower: 73.4 instead of 74.7 % in the example below. All eight fits, read both ways: [docs/last_step_villa.json](../../docs/last_step_villa.json). They also differ where windings would meet: this program holds a gap just above villa's least gap of 1 voxel and writes nothing if more than 0.5 % of the gaps need that; `last_step.py` holds the cells open in its own way.

It runs on the processor. `--device cuda` was tried once, on an NVIDIA L4, with a real fit of 1,500 slices, made on a card: 4 minutes, no faster than the processors of the same machine. When the processor reads the flow field as the card does, the two results lie 0.001 voxels apart at the median, 0.01 at the 99th percentile and 2 at the farthest of 197,659 points.

A processor reads the flow field of a card-made fit a little differently from the card (`model_flow_field_direct_lr` in villa). In that fit the results then lie 0.065 voxels apart at the median, 0.95 at the 99th percentile and 30.5 at the farthest point; in another fit, before the step, it was 0.1 at the median and 4 at the 99th percentile. A fit that was made on a card is therefore better refined on a card.

## Put it in

```sh
git clone --depth 1 --filter=blob:none --sparse https://github.com/ScrollPrize/villa
cd villa
git sparse-checkout set spiral-fitting
git am PATH/TO/fit/villa/0001-refine-spiral-checkpoint.patch
```

(`git apply` works too, without making a commit.) Then, for any finished fit:

```sh
python spiral-fitting/refine_spiral_checkpoint.py checkpoint_fitted.ckpt patches/ refined/
```

## A real example, from public files

`example.py` fetches one of my finished fits (PHerc. 1218, slices 14,500-15,500, made on public fibre strips without the pieces), the pieces of these slices and the public test sheets, and writes them in the form that villa's programs read. In the folder `villa` from above:

```sh
pip install uv
uv venv --python 3.14 /tmp/env && source /tmp/env/bin/activate
uv pip install --python /tmp/env/bin/python "torch>=2.11,<2.13" --index-url https://download.pytorch.org/whl/cpu
uv pip install --python /tmp/env/bin/python numpy scipy pillow tqdm einops pyro-ppl kornia trimesh pytest numba pyarrow huggingface_hub
python PATH/TO/fit/villa/example.py example --villa spiral-fitting
python spiral-fitting/refine_spiral_checkpoint.py example/checkpoint_fitted.ckpt example/patches example/refined \
    --held-out example/held_out --voxel-size-um 8.64
```

It prints, among other lines,

```
[refine] 3477 of 3482 patches in example/patches can be used
[refine] 111 of 111 patches in example/held_out can be used
[refine] before: 63.84% of the area of 3477 patches lies on one winding
[refine] before: 67.72% of the area of 111 held_out lies on one winding
[refine] after: 70.75% of the area of 3477 patches lies on one winding
[refine] after: 73.41% of the area of 111 held_out lies on one winding
```

The test sheets (`held_out`) are only measured. On 4 processor cores the step took 7 minutes and 1.8 GB of memory, fetching and writing the example 49 seconds and 3.5 GB.
