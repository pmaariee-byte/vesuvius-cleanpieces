# fit

The organisers' spiral fit with the pieces: `fit_scroll.py`, `make_inputs.py`; how to run them stands in docs/DETAILS.md.

## unroll.py: pieces, fibre strips, fit and last step in one command

    python fit/unroll.py PHerc1218 --z 9500

On a fresh Linux machine as root with four processors and 16 GB of memory; no graphics card. 10,000 steps take 7 to 15 hours, on slow processors up to 28. The hours were measured before the fit got a faster sampler: on one fit a step took a quarter less time with it, on a machine with four processors, with the same numbers. `--try` makes six steps, to see that everything runs. More: docs/DETAILS.md, "Pieces, fibre strips and the last step in one command".

## last_step.py: move a finished fit onto the pieces, without training

    python fit/last_step.py fit_out/out/state.npz --pieces pieces/PHerc1218.parquet --out moved --villa villa/spiral-fitting

One smooth shift brings each piece closer to a single winding. It writes the moved windings (tifxyz) and `last_step.json`: pieces followed before and after, folded cells, size of the moves. Where more than 0.5 % of the cells would fold or nearly do, they are held open at a quarter of their height; above 5 % it stops.
A checkpoint of the organisers' `fit_spiral.py` also works, with `--umbilicus umbilicus.json`; one that a graphics card made is read the way the card read it. `--score` reads the public test sheets before and after.
**Time:** 6 to 8 minutes for the step, 12 with the download, the scoring and the control, for 1,000 slices on 4 processors; no graphics card.

**A finer second pass:** `--finer` lets every piece take the winding nearest to it after the first pass and solves again on half the steps of angle and height; a pass that does not help a held-out fifth of the pieces is left out. How it was chosen and what it gave: [docs/DETAILS.md](../docs/DETAILS.md#the-last-step-with-a-finer-second-pass).
**In villa:** the same step as one patch file for villa's own `spiral-fitting`, with a real example: [villa](villa).
**Measured:** on twenty-one finished fits with public fibre strips and no pieces, on eleven scrolls, +1.0 to +11.4 points of hidden sheet area on one winding (docs/DETAILS.md, "The last step"). A fit that had the pieces alone follows them closely already: +0.4 and +1.3; with the organisers' winding model +0.4 and +0.5.

**On the organisers' own fit of PHerc. 0332 (FR20)**, with their hand-traced lines read before and after (`--lines`). Fetch their two files yourself, their terms hold (https://dl.ash2txt.org/LICENSE.txt); the first is 2.27 GB:

    pip install requests          # for --lines
    curl -O https://dl.ash2txt.org/datasets/spiral_datasets/PHerc0332/20251211183505/fr20/results/s1/checkpoint_fitted.ckpt
    curl -O https://dl.ash2txt.org/datasets/spiral_datasets/PHerc0332/20251211183505/umbilicus/umbilicus.json
    python packs/get.py PHerc0332
    python fit/last_step.py checkpoint_fitted.ckpt --umbilicus umbilicus.json --pieces pieces/PHerc0332.parquet --out moved --lines

On a machine with four processors (Kaggle) the last command took 20 minutes and 6.0 GB of memory; the two figures come after about three of them, the rest is the writing of the surfaces of the whole scroll. What came out: docs/DETAILS.md, "The last step on the organisers' own fit of PHerc. 0332".
