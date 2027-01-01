# cleanpieces

[![check](https://github.com/pmaariee-byte/vesuvius-cleanpieces/actions/workflows/check.yml/badge.svg)](https://github.com/pmaariee-byte/vesuvius-cleanpieces/actions/workflows/check.yml)

<!-- top -->
**2.1 million clean patches from 35 Herculaneum scans, and one command that moves a finished spiral fit onto them in minutes.**

Where sheets of papyrus touch, an unrolling can slip from one sheet onto the next. cleanpieces cuts the sheets apart: 96,852 cm2 of small patches, most of them 1 to 3 mm across, 40,721 cm2 of it on the 13 prize scrolls. Of 100 pairs of points 1-2 mm apart on one patch or joined piece, two to three are not on the same sheet: 2.0 on average over 33 scans and 2.5 on the prize scrolls by public test sheets, 2.2 on Scroll 1 by the organisers' own hand-checked patches. `fit/last_step.py` takes a spiral fit that is already finished and shifts its windings smoothly, so that each piece comes closer to a single winding: no training, no graphics card, 6 to 8 minutes for 1,000 slices.

| finished fit | before | after the last step | the same step, pieces turned to a wrong place | fitted anew with the pieces, then the last step |
| --- | --- | --- | --- | --- |
| **With public fibre strips:** hidden test sheets, share of their area on one winding (%) |  |  |  |  |
| PHerc. 0125, 4,500-5,500 | 63.8 | **71.2** | 61.7 | **75.7** |
| PHerc. 0191, 6,500-7,500 | 63.3 | **68.5** | 63.4 | **66.1** |
| PHerc. 0211, 4,500-5,500 (10,000 steps; the new fit 6,000) | 68.5 | **78.1** | 68.5 | **82.8** |
| PHerc. 0257, 10,500-11,500 | 50.7 | **51.7** | 50.4 | **51.6** |
| PHerc. 0358, 3,500-4,500 | 65.2 | **71.2** | 65.0 | **76.2** |
| PHerc. 0800, 9,500-10,500 (6,000 steps; the new fit 10,000) | 64.5 | **75.9** | 63.6 | **81.5** |
| PHerc. 0813, 6,000-7,000 (5,000 steps; the new fit 10,000) | 43.4 | **45.0** | 43.8 | **54.1** |
| PHerc. 0826, 11,500-12,500 | 55.7 | **64.1** | 56.7 | **66.8** |
| PHerc. 1203, 12,000-13,000 | 68.7 | **77.4** | 67.7 | **77.6** |
| PHerc. 1218, 14,500-15,500 | 67.7 | **74.7** | 68.3 | **74.7** |
| PHerc. 1545, 8,500-9,500 (10,000 steps; the new fit 6,000) | 65.9 | **73.3** | 65.2 | **74.9** |
| **Scroll 1, with the organisers' hand-checked patches and fibre traces:** people's marks, mean of three kinds (%) |  |  |  |  |
| 8,000-9,000 | 73.7 | **76.9** | 70.4 |  |
| 9,900-10,900 | 59.0 | **66.1** | 57.5 |  |
| 13,400-14,400 | 70.1 | **73.8** | 68.6 |  |
| **PHerc. 0332, the organisers' own finished fit FR20:** their held-back patches on one winding (%), moved without the pieces that touch them or the hand-traced lines |  |  |  |  |
| random start 1 / 2 | 74.9 / 75.4 | **78.3 / 78.6** | 73.9 / 74.4 |  |

![All 111 public test sheets of PHerc. 1218, slices 14,500-15,500, laid flat, three times: 67.7 % of their area on the winding before the last step, 74.7 % after it, 68.3 % with the pieces turned to a wrong place](docs/last_step_sheets.png)

All 111 public test sheets of PHerc. 1218, slices 14,500-15,500 (11.6 cm2), laid flat and true to scale, the largest first, at the same place in all three rows: before the last step, after it, and with the pieces turned to a wrong place. Blue lies on the winding of its sheet, dark blue newly so; dark red has left it. Each figure is the blue share of all 111 sheets. Drawn by `python docs/last_step_sheets.py`.

**+1.0 to +11.4 points in every row of this table, -3.3 to +1.0 with the pieces turned.** The test sheets and the marks are public, I did not make them, and neither a fit nor the step ever reads them. The step's setting was chosen on Scroll 1, slices 9,900-10,900, on another fit and with a look at that window's marks; every other row was new to it. The table has one window a scroll, chosen by the area of its test sheets and not by its result ([how](#with-public-fibre-strips-and-the-last-step)); six more stand [below](#with-public-fibre-strips-and-the-last-step) and in [docs/DETAILS.md](docs/DETAILS.md#more-sections-with-strips-and-pieces). Over all seventeen the step gives +1.0 to +11.4 points, with the pieces turned -2.1 to +1.0.

**Run it in the browser:** https://www.kaggle.com/code/arathypm26/cleanpieces-last-step, about 14 minutes, no graphics card: 67.7 to 74.7 % on PHerc. 1218, slices 14,500 to 15,500, and the control with the pieces turned to a wrong place (68.3 %). It is a notebook on Kaggle: to read it, nothing is needed; to run it, a free account with a verified phone number.

- **No new fit is needed.** In ten windows both fits had the same number of steps: in all ten the finished fit, moved in minutes, comes out above a new fit that had the same pieces from the start, by 4.1 points on average over all of them; a new fit moved by the step as well gives 2.0 more.
- **It is more than a shift.** Nine finished fits on strips alone were also moved by one single shift, the same for the whole window: the best of 21, chosen with the test sheets themselves, gives +2.9 points on average. The step never uses the test sheets and gives +7.1, that is +4.1 beyond that shift (95 % range 3.1 to 5.7).
- **Against marks that say which winding** (on Scroll 1 a person counted the windings from one sheet to the next), the share of their points within 0.06 mm of the winding that their number says: 82.5 %, before 75.3 (8,000-9,000; gain 7.2, 3.3 to 11.2); 78.3, before 66.9 (9,900-10,900; gain 11.4, 6.1 to 16.8); 92.4, before 90.3 (13,400-14,400; gain 2.1, -1.5 to 7.5).
- **Which fits.** The step gains most in fits that have fibre strips or traces, as the organisers' own have. Beside hand-checked patches on Scroll 1 it gave 1.1 to 7.1 points, in the other fits here 0.4 to 3.0; the closer a fit already lies to its sheets, the less is left to gain, sometimes nothing. One random start each, two for FR20; 5,000 to 10,000 steps with strips, 29,000 to 30,000 on Scroll 1. More readings, also those where a limit set beforehand was not met: [Scroll 1](docs/DETAILS.md#the-last-step-on-scroll-1) and [PHerc. 0332](docs/DETAILS.md#the-last-step-on-the-organisers-own-fit-of-pherc-0332).

**Try it in 12 minutes**, on four ordinary processors, with git and 6 GB of free memory:

    pip install torch --extra-index-url https://download.pytorch.org/whl/cpu
    pip install numpy scipy numba einops pillow tqdm pyarrow huggingface_hub
    python fit/last_step.py PHerc1218_z14500_strips --score --control --out moved

It fetches a finished fit with fibre strips and the pieces of its window, moves the fit and reads the test sheets before and after. It must print `test sheets 67.72 -> 74.68`, and 67.72 -> 68.28 for the pieces turned to a wrong place.

**In a fit that has neither strips nor patches** the pieces do more: in all 25 windows that were fitted without and with them, on 12 prize scrolls, the share rises, by 29 points in the median ([every window](#what-the-pieces-add-in-a-bare-fit-on-twelve-prize-scrolls)). In a fit that already has strips they add 3.1 points, and the last step comes on top.

![PHerc. 1447, one slice: the windings of the organisers' fit without the pieces (left) and with them (right) over the scan, test sheets in red](docs/cross_1447.jpg)

PHerc. 1447, slice 6,000, 8 x 8 mm: the organisers' spiral fit without the pieces (left) and with them (right). Thin lines are its windings, red the public test sheets, which it never saw: of the 36 here, 10 follow one winding for at least half of their length without the pieces, all 36 with them. The place is the one on this slice where most test sheets cross, fixed before anything was drawn; the window has the largest gain of the 25 (19.3 -> 69.1 %). The same on twelve scrolls, one place each: 153 -> 310 of 373 test sheets, more on every scroll ([table and pictures](docs/DETAILS.md#in-cross-section)).

What you can take from here:

- **Pieces:** `python packs/get.py PHerc1218` fetches the patches of a scroll, no account needed; one more command writes them as tifxyz folders, for VC3D and for the spiral fit. 56,131 of the 96,852 cm2 lie on 22 scans outside the prize list.
- **The step for a fit of yours:** [one command](#2-move-a-fit-that-you-already-have-onto-the-pieces), also for a checkpoint of the organisers' `fit_spiral.py`.
- **A new window in one command:** `python fit/unroll.py PHerc1218 --z 9500` fetches the pieces and the public fibre strips, runs the organisers' spiral fit on four ordinary processors and moves the result onto the pieces: every winding as a tifxyz folder, after 7 to 28 hours. No graphics card, no account.
- **Unrolled surfaces** of 34 windows and, after the last step, of 19 sections with strips and pieces, every winding a tifxyz folder, and PHerc. 1218 as a ready project for VC3D.
- **The figures:** `python check_claims.py --quick` builds every result table of this page again from the json files, in a second and with nothing installed.
<!-- /top -->

**Every figure of this page with its conditions: [docs/DETAILS.md](docs/DETAILS.md).** The figures as a page: `docs/index.html` (open it in a browser). On this page: [use it today](#use-it-today), [with fibre strips, and the last step](#with-public-fibre-strips-and-the-last-step), [the bare fit](#what-the-pieces-add-in-a-bare-fit-on-twelve-prize-scrolls), [how the pieces are made](#how-the-pieces-are-made-and-how-clean-they-are), [how to read the figure](#how-to-read-the-figure), [Scroll 1 and other scrolls](#scroll-1-and-scrolls-outside-the-prize-list), [check it in ten minutes](#how-to-check-this-in-ten-minutes).

## Use it today

Python 3.10 or newer, in the folder of this README. No account is needed. The whole way in one command, from public files to an unrolled window: part 3.

### 1. Get a scroll's pieces

    python packs/get.py --list                  # what there is, and how large
    python packs/get.py PHerc1218               # one scroll, 230 MB, into the folder pieces (--all for everything)
    pip install . pyarrow
    python packs/to_tifxyz.py pieces/PHerc1218.parquet --out some_patches --z 14500:14600

You get the scroll's pack, one row a patch, checked against its SHA-256 sum (a download that broke off goes on where it was). The last command writes the patches that reach into these slices as tifxyz folders, the form that VC3D and the spiral fit read, and `same_windings.json`, which says which patches are one sheet. `--box` takes a box, `--min-cm2` large ones only, `--all` the whole scroll.

### 2. Move a fit that you already have onto the pieces

<!-- tryit -->
    pip install torch --extra-index-url https://download.pytorch.org/whl/cpu
    pip install numpy scipy numba einops pillow tqdm pyarrow huggingface_hub
    python fit/last_step.py PHerc1218_z14500_strips --score --control --out moved
    python fit/last_step.py CHECKPOINT --umbilicus umbilicus.json --pieces pieces/PHerc1218.parquet --out moved_mine

**The third line needs no fit of your own.** It fetches a finished fit with fibre strips and the pieces of its window (27 MB), moves the fit onto them and reads the public test sheets before and after. It must print `test sheets 67.72 -> 74.68`, and 67.72 -> 68.28 for the same pieces turned by half a turn around the centre line. The last line is for a fit that you have:

- **In:** a checkpoint of the organisers' `fit_spiral.py` with its umbilicus (control points in voxels of the fitted scan), or the `state.npz` of `fit/fit_scroll.py --cpu`, then without `--umbilicus`; and the pieces of the same scan. The organisers' code is fetched with git, at the commit that all fits here were made with; `--villa FOLDER` takes yours.
- **Out:** `windings.zip`, every winding as a tifxyz folder with a point every 10 voxels; `pieces.csv`, the winding that each piece follows on the moved surface, counted within this fit: 1,986 of 3,989 pieces get one on PHerc. 1218, slices 9,500-10,500. Of the pairs of points that lie on one public test sheet but on two pieces, 0.67 % there and 0.29 to 3.84 % in twenty-four other windows got numbers that do not fit together ([docs/DETAILS.md](docs/DETAILS.md#a-number-for-each-piece)); `shift.npz` and `last_step.json`.
- **Time:** 6 to 8 minutes for the step, 12 with the download, the scoring and the control, for 1,000 slices on four processors with 6 GB of free memory. Nothing is trained. Where more than 0.5 % of the cells would fold or nearly do, they are held open at a quarter of their height (one of the fits here: Scroll 1, 13,400-14,400, 0.63 %; its figures stay the same); above 5 % nothing is written.
- **As a change to villa:** [fit/villa](fit/villa) holds the step as one patch file for villa's `spiral-fitting`, for its main of 31 December 2026: a program, `refine_spiral_checkpoint.py`, with a test and a section for the README there. It reads a finished checkpoint and a folder of tifxyz patches and writes an ordinary checkpoint, so villa's other programs can go on with it. It is proposed to villa as [pull request 3247](https://github.com/ScrollPrize/villa/pull/3247). A checkpoint holds the shift only at the windings: with it the fit above goes from 67.7 to 73.4 %, with `fit/last_step.py`, which shifts every point, to 74.7 %.
<!-- /tryit -->

### 3. Run a new fit with the pieces

    python fit/unroll.py PHerc1218 --z 9500

- **In:** the scroll's name and the first slice. The command fetches the pieces, the publicly available fibre strips (AFV v2 strips by praveenperera, CC BY-NC 4.0) and what the fit reads. It wants a fresh Linux machine as root with four processors, 16 GB of memory and 15 GB of disk; no graphics card.
- **Which scrolls:** 12 of the 13 of the prize list, all but PHerc. 0268, whose fit needs more than 16 GB of memory; PHerc. 1447 only with `--only pieces`, because there are no public strips of it. One window needs 16 GB of memory, 7 to 28 hours on four processors and, on PHerc. 1218, 24 GB over the network: 18 of them are the scroll's whole set of strips (13 to 36 GB on the others). `unroll.json` writes down what came in.
- **Out:** 1,000 slices unrolled by the organisers' fit with strips and pieces, then moved onto the pieces by the last step: every winding as a tifxyz folder (`windings.zip`), the end state of the fit, and in `unroll.json` the share of the public test sheets before and after.
- **Time:** 7 to 15 hours for 10,000 steps on fast processors, up to 28 on slow ones. The state is saved every 500 steps, and the same command goes on from it after a stop. `--try` makes six steps in about 25 minutes, to see that everything runs. More: [docs/DETAILS.md](docs/DETAILS.md#pieces-fibre-strips-and-the-last-step-in-one-command).

To see what the pieces alone do, once without and once with them:

    python fit/fit_scroll.py PHerc1218 pieces/PHerc1218.parquet

- **In:** the scroll's name and its pack; the rest is fetched. `--z` chooses the first slice. It wants a fresh Linux machine or notebook session (as root, about 12 GB of disk).
- **Out:** the organisers' spiral fit of 1,000 slices, once without and once with the pieces, and the score of both in `fit_out/out/scores.json`.
- **Time:** 35 minutes on two T4 cards. Without a graphics card: `--cpu --arm pieces`, 7 to 27 hours on four processors, which also writes every winding as a tifxyz folder and the `state.npz` for the last step. `--try` makes a few steps, to see that everything runs.

### Where the files are, and other ways in

<!-- files -->
All 35 packs, one parquet file a scroll, 11.1 GB together: https://www.kaggle.com/datasets/arathypm26/cleanpieces-packs

The unrolled surfaces of 34 windows, from the fits with the pieces, one folder a window, every winding a tifxyz folder in it; and of 19 sections fitted with strips and pieces, as they are after the last step: https://www.kaggle.com/datasets/arathypm26/cleanpieces-unrolled. Which these are: [docs/DETAILS.md](docs/DETAILS.md#download-the-pieces).

PHerc. 1218 as a ready project for VC3D: https://www.kaggle.com/datasets/arathypm26/cleanpieces-vc3d ([how to open it](docs/DETAILS.md#load-it-in-vc3d)). Seventeen of the packs in the volumes of 23 December 2026: https://www.kaggle.com/datasets/arathypm26/cleanpieces-packs-new ([what they are](docs/DETAILS.md#download-the-pieces)).
<!-- /files -->

**In the spiral fit** (villa's `spiral-fitting`). Put the patch folders into `verified_patches/` of the organisers' dataset folder and `same_windings.json` beside it, and set `patch_erode_patches` to 0. Why, and the whole line of settings: docs/DETAILS.md. For any window of a prize scroll, `python fit/make_inputs.py pieces/PHerc1218.parquet --z 14500:15500 --out DATASET` makes a folder with everything the fit reads.

**In VC3D.** PHerc. 1218 is there as a ready project (address above); for the others: [docs/DETAILS.md](docs/DETAILS.md#load-it-in-vc3d).

<!-- frames -->
**In the new volumes** of 23 December 2026, which the organisers have for 18 of these 35 scrolls: `python packs/carry.py pieces/PHerc1218.parquet --out carried` writes a pack in the frame of the new volume. How, and how I checked it: [docs/DETAILS.md](docs/DETAILS.md#old-and-new-volumes). All fits and error rates here are measured in the old volumes.
<!-- /frames -->

<!-- strips -->
## With public fibre strips, and the last step

Automatic fibre strips of these scrolls are public: AFV v2 strips by praveenperera (CC BY-NC 4.0, https://huggingface.co/datasets/praveenperera/afv-v2-strips). I gave the organisers' fit the strips, and the strips together with the pieces, on thirteen windows of eleven scrolls: 10,000 steps, 6,000 and 5,000 where the table says so (two numbers: with the strips alone / with strips and pieces), one random start, the same settings, on ordinary processors. The strip set covers 20 of the 35 scans; on the other 15 there are 46,599 cm2 of pieces.

The last step, `fit/last_step.py`, takes the end state of a fit and the pieces, and solves for one smooth shift of the windings that brings each piece closer to a single winding. Nothing is trained, and it never reads the test sheets. The table has the share (%) of hidden sheet area on one winding; behind the last step stand its gain and the 95 % range of the gain.

| scroll | slices | steps | fit with strips | then the last step | fit with strips and pieces | then the last step |
| --- | --- | --- | --- | --- | --- | --- |
| PHerc. 0125 | 4,500-5,500 | 10,000 | 63.8 | 71.2 (+7.4, 5.1 to 9.3) | 70.0 | 75.7 (+5.7, 4.5 to 7.0) |
| PHerc. 0191 | 6,500-7,500 | 10,000 | 63.3 | 68.5 (+5.2, 2.8 to 8.2) | 61.6 | 66.1 (+4.5, 2.7 to 6.7) |
| PHerc. 0211 | 4,500-5,500 | 10,000 / 6,000 | 68.5 | 78.1 (+9.5, 6.7 to 22.9) | 74.3 | 82.8 (+8.6, -3.3 to 9.4) |
| PHerc. 0257 | 10,500-11,500 | 10,000 | 50.7 | 51.7 (+1.0, -1.4 to 1.9) | 49.9 | 51.6 (+1.8, 1.0 to 2.1) |
| PHerc. 0358 | 3,500-4,500 | 6,000 | 65.2 | 71.2 (+6.0, 5.4 to 7.8) | 69.4 | 76.2 (+6.8, 5.9 to 9.9) |
| PHerc. 0800 | 9,500-10,500 | 6,000 / 10,000 | 64.5 | 75.9 (+11.4, 9.6 to 12.8) | 73.7 | 81.5 (+7.8, 6.4 to 8.6) |
| PHerc. 0813 | 6,000-7,000 | 5,000 / 10,000 | 43.4 | 45.0 (+1.6, 0.6 to 3.8) | 50.5 | 54.1 (+3.7, 1.0 to 5.3) |
| PHerc. 0826 | 10,500-11,500 | 10,000 | 61.1 | 68.5 (+7.4, 5.9 to 9.9) | 61.5 | 69.1 (+7.6, 6.0 to 9.7) |
| PHerc. 0826 | 11,500-12,500 | 10,000 | 55.7 | 64.1 (+8.4, 5.8 to 10.2) | 59.6 | 66.8 (+7.1, 5.1 to 8.2) |
| PHerc. 1203 | 12,000-13,000 | 10,000 | 68.7 | 77.4 (+8.8, 5.0 to 12.3) | 70.5 | 77.6 (+7.1, 5.0 to 9.1) |
| PHerc. 1218 | 9,500-10,500 | 10,000 | 65.4 | 73.1 (+7.7, 4.1 to 10.6) | 72.3 | 80.5 (+8.2, 5.1 to 9.4) |
| PHerc. 1218 | 14,500-15,500 | 10,000 | 67.7 | 74.7 (+7.0, 5.5 to 8.3) | 69.2 | 74.7 (+5.6, 3.4 to 7.7) |
| PHerc. 1545 | 8,500-9,500 | 10,000 / 6,000 | 65.9 | 73.3 (+7.4, 5.2 to 11.9) | 67.4 | 74.9 (+7.5, 5.6 to 8.8) |

**What the last step adds.** 8.1 points on average, by area in cm2, to the thirteen fits that had strips but no pieces (95 % range 7.0 to 9.2), and 1.8 to 8.6 to the thirteen that had both.

**The moved fit beside a new one.** In ten windows both fits had the same number of steps, one with the strips alone, one with the pieces as well: in all ten the first one, moved in minutes, comes out above the second before its last step (0125 4,500-5,500 71.2 against 70.0; 0191 6,500-7,500 68.5 against 61.6; 0257 10,500-11,500 51.7 against 49.9; 0358 3,500-4,500 71.2 against 69.4; 0826 10,500-11,500 68.5 against 61.5; 0826 11,500-12,500 64.1 against 59.6; 1203 12,000-13,000 77.4 against 70.5; 1218 9,500-10,500 73.1 against 72.3; 1218 14,500-15,500 74.7 against 69.2; 1545 8,000-9,000 68.6 against 64.5), by 4.1 points on average over all of them; a new fit moved by the step as well gives 2.0 more. So nobody has to fit again to use the pieces. In the other seven the two have different numbers of steps, named in the table. Read on the windings alone, as they are written out for VC3D or into the organisers' checkpoint, the same step gains 5.1 to 7.7 and 5.7 to 8.1 points in four windows on strips that were read in both ways.

**Nine of these scrolls have one window each,** of 1,000 slices, chosen beforehand: of the scroll's windows in the table of prize scrolls and of the pairs then running, the one with the largest area of test sheets. PHerc. 0800 has only a window of 1,500 slices in that table, which would not have ended in time; for it I took 9,500-10,500, the next by area (three more of its sections stand in docs/DETAILS.md: 73.8, 74.9 and 80.6 % after the step). The step and its reading were fixed before the fits were over. The last step adds 4 points or more in seven of the nine, as I had asked for beforehand, and +8.3 over them together, by area in cm2 (6.7 to 9.6). The range over all of them is above zero, as I had asked for too. In 0358 3,500-4,500, 0257 10,500-11,500 and 0191 6,500-7,500 the test sheets (59, 11 and 29) lie in only two of the blocks that are drawn again, so those ranges say little.

**Where the gain comes from.** In the same step the fibre strips, put in the place of the pieces, add 0.6 to 2.1 points (tried on four windows), 6.5 less than the pieces on average (5.4 to 7.5 less). The pieces turned to a wrong place around the scroll change the thirteen fits with strips only by -2.1 to +1.0 points and the thirteen fits with strips and pieces by -3.4 to +0.4. Nine finished fits on strips alone were also moved by one single shift, the best of 21 and chosen with the test sheets themselves: in seven of them the step gives 4.0 to 8.4 points more than that shift; in two, PHerc. 1218, 9,500-10,500 and PHerc. 0257, 10,500-11,500, that shift gives more (+8.2 against +7.7 and +4.1 against +1.0).

**What the pieces add in the fit itself.** In seven of the nine windows whose two fits had the same number of steps the share is higher with strips and pieces than with strips only (by -1.7 to +6.9 points; one random start each; the other four are in the table with both numbers of steps). Over all nine together, by area in cm2, the pieces add +3.1 points (95 % range 1.6 to 4.6).

**Nineteen more sections** of eight scrolls were fitted with strips and pieces together (4,000 to 10,000 steps): 38 to 70 % of the hidden sheet area on one winding after the fit, 40 to 81 % after the last step, which adds 2.2 to 10.6 points. Four of these sections were fitted with the strips alone too: there the last step adds 1.1 to 8.6 points, +5.4 over them together, by area in cm2. How they were chosen, and every one of them: [docs/DETAILS.md](docs/DETAILS.md#more-sections-with-strips-and-pieces).

**Longer fits.** Twenty fits of windows in these tables with more steps: from the start, further from the finished fit ("then ... more") or on a graphics card, and some, as their rows say, with the upright strips moved 4 voxels inwards, the shift that villa offers for upright fibres, which lie on the back of the sheet; each was fixed before its own figure was known. The tables above keep the first fit of each window. Against the first fit the share changes by +1.1 to +10.2 points, and by -0.1 to +8.0 where both are read after the last step; each of them: [docs/DETAILS.md](docs/DETAILS.md#more-sections-with-strips-and-pieces).

**PHerc. 0358:** in slices 3,500-4,500 a fit with the strips alone, 10,000 steps, then 2,500 more on a graphics card, then each quarter of the height by itself for 625 more and put together on processors, all with the upright strips moved 4 voxels inwards (the shift that villa offers for upright fibres), has 75.4 % of the hidden sheet area on one winding, and 79.2 % after the last step moved it onto the pieces (+3.8, 0.8 to 4.6; 59 test sheets in two blocks, 9.7 cm2).

**PHerc. 0800:** in slices 9,500-10,500 a fit with strips and pieces, 10,000 steps, then 2,500 more, has 75.0 % of the hidden sheet area on one winding, and 82.2 % after the last step moved it onto the pieces (+7.2, 5.8 to 7.8; 532 test sheets, 56.8 cm2, the largest test of these three).

**PHerc. 1203:** in slices 12,000-13,000 a fit with strips and pieces, 10,000 steps, then 2,500 more, then 2,500 more with the upright strips moved 4 voxels inwards (the shift that villa offers for upright fibres), has 78.3 % of the hidden sheet area on one winding, and 82.2 % after the last step moved it onto the pieces (+3.9, 3.0 to 6.0; 126 test sheets).
<!-- /strips -->

<!-- prize -->
## What the pieces add in a bare fit, on twelve prize scrolls

**What is compared.** The organisers' spiral fit, run twice with the same settings, without and with the pieces, one random start each (a second start of thirteen windows is in docs/DETAILS.md). Bare means: the fit without the pieces has the scroll's centre line, the scan's normals and sheet density and the outer shell (six windows were fitted without it, both fits alike: docs/DETAILS.md), and no patches, fibres or winding model. The other fit gets the pieces besides. The settings are in fit/fit_scroll.py, for processors in fit/fit_cpu.py. Gains are computed before rounding. Every window whose two fits have finished is in the table. Direction is the way the scroll turns; where it comes from: docs/DETAILS.md.

![With and without the pieces: the share of hidden sheet area on one winding, for every window](docs/gain.svg)

| scroll | slices | direction | steps | computed on | without the pieces | with the pieces | gain (95 % range) | test sheets (cm2) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PHerc. 0125 | 4,500-5,500 | CW | 10,000 | processors | 19.5 | 48.9 | +29.5 (19.8 to 41.3) | 101 (15.7) |
| PHerc. 0125 | 9,000-10,000 | CW | 10,000 | processors | 19.6 | 35.7 | +16.1 (8.6 to 25.9) | 104 (15.0) |
| PHerc. 0191 | 6,500-7,500 | CW | 10,000 | processors | 20.2 | 33.5 | +13.3 (10.9 to 16.2) | 29 (4.7) |
| PHerc. 0211 | 4,500-5,500 | ACW | 10,000 | processors | 15.8 | 61.7 | +45.9 (29.1 to 48.1) | 33 (5.5) |
| PHerc. 0211 | 8,500-9,500 | ACW | 10,000 | processors | 9.0 | 57.1 | +48.1 (31.2 to 49.6) | 23 (3.8) |
| PHerc. 0257 | 10,500-11,500 | CW | 10,000 | processors | 13.9 | 43.3 | +29.4 (25.5 to 30.9) | 11 (1.8) |
| PHerc. 0358 | 3,500-4,500 | ACW | 10,000 | processors | 11.1 | 48.7 | +37.5 (34.8 to 38.3) | 59 (9.7) |
| PHerc. 0800 | 11,000-12,500 | CW | 30,000 | graphics card | 34.6 | 70.6 | +35.9 (27.5 to 45.6) | 862 (106.9) |
| PHerc. 0813 | 4,500-5,500 | CW | 10,000 | processors | 11.9 | 46.2 | +34.2 (20.4 to 46.0) | 59 (8.7) |
| PHerc. 0813 | 6,000-7,000 | CW | 10,000 | graphics card | 7.2 | 24.0 | +16.8 (13.4 to 23.3) | 121 (17.7) |
| PHerc. 0813 | 10,500-11,500 | CW | 10,000 | graphics card | 16.6 | 45.1 | +28.4 (19.0 to 34.9) | 120 (15.4) |
| PHerc. 0826 | 3,000-4,000 | ACW | 10,000 | processors | 18.1 | 52.0 | +33.9 (26.1 to 40.8) | 107 (14.3) |
| PHerc. 0826 | 10,500-11,500 | ACW | 10,000 | graphics card | 14.1 | 35.2 | +21.1 (5.4 to 25.4) | 108 (14.6) |
| PHerc. 0826 | 11,500-12,500 | ACW | 10,000 | graphics card | 14.8 | 31.8 | +17.0 (9.4 to 27.9) | 133 (18.2) |
| PHerc. 1203 | 4,500-5,500 | CW | 10,000 | processors | 25.3 | 51.3 | +26.0 (16.3 to 35.8) | 93 (13.5) |
| PHerc. 1203 | 12,000-13,000 | CW | 10,000 | processors | 13.6 | 53.5 | +39.9 (32.0 to 44.0) | 126 (18.6) |
| PHerc. 1218 | 6,000-7,000 | CW | 10,000 | processors | 7.4 | 28.2 | +20.8 (9.7 to 27.3) | 85 (9.0) |
| PHerc. 1218 | 9,500-10,500 | CW | 10,000 | graphics card | 32.2 | 61.6 | +29.4 (24.4 to 32.8) | 89 (10.0) |
| PHerc. 1218 | 14,500-15,500 | CW | 10,000 | graphics card | 28.5 | 57.8 | +29.2 (25.1 to 32.0) | 111 (11.6) |
| PHerc. 1447 | 5,000-7,000 | ACW | 10,000 | processors | 19.3 | 69.1 | +49.8 (45.3 to 58.3) | 481 (63.0) |
| PHerc. 1447 | 5,500-6,500 | ACW | 10,000 | graphics card | 24.7 | 65.9 | +41.2 (36.2 to 51.1) | 347 (36.4) |
| PHerc. 1447 | 9,500-10,500 | ACW | 10,000 | processors | 29.1 | 67.5 | +38.4 (33.4 to 51.0) | 160 (18.1) |
| PHerc. 1545 | 8,500-9,500 | ACW | 10,000 | graphics card | 22.6 | 53.9 | +31.2 (21.7 to 37.9) | 115 (14.1) |
| PHerc. 1545 | 10,000-11,000 | ACW | 10,000 | graphics card | 12.4 | 27.7 | +15.3 (9.5 to 20.5) | 104 (13.4) |
| PHerc. 1545 | 12,000-13,000 | ACW | 10,000 | processors | 13.7 | 30.0 | +16.3 (10.5 to 29.3) | 105 (11.1) |

The share rises in all twenty-five windows, by 13 to 50 points; in twenty-two of the twenty-five it at least doubles. It also rises in one fit over twice the usual height: on 1447, 2,000 slices at once, 19.3 -> 69.1.

**Whole test sheets.** Of 3,205 whole test sheets in the 24 windows that don't overlap, 314 keep at least half of their area on one winding without the pieces and 1,806 with them: 1,542 only with, 50 only without (509 and 33 of these on 0800). 862 of the sheets lie in the one window on 0800. Without 0800: 116 -> 1,132 of 2,343 at half or more, and 2 -> 255 at 90 % (every window: docs/DETAILS.md).

**Also where the sheets lie closest together** (the closest third of each window's test sheets) the share rises in all twenty-four places (the overlapping window counted once), from 19.7 to 43.8 % on average.

### One winding, unrolled

The middle winding by number, not chosen by eye, from the fit with the pieces, in three rows. White: torn there and cut out, or the window ends. The share is that of the fit before the cut. Eleven more, one a scroll: docs/DETAILS.md.

![PHerc. 0800, winding 85](docs/winding_0800.jpg)

PHerc. 0800, slices 11,000-12,500: winding 85 of 10 to 160, 95 x 14 mm. The cut takes 9 % of this window's surface. Share: 70.6 %.

The bar is 5 mm. Scans: Vesuvius Challenge - CT Scans of Herculaneum Papyri (Angelotti et al.), CC BY-NC 4.0; unrolled by me with the fit named above.
<!-- /prize -->

## How the pieces are made, and how clean they are

`cleanpieces` cuts the organisers' published surface prediction apart once plainly and eight more times with shaken input. A piece is tied together only by joins that hold in all eight shaken cuts.

<!-- six -->
![One slice each through PHerc. 0175A, 0139, 0306B, 0800, 1447 and 0332: the scan in grey, the pieces as coloured lines](docs/six_scrolls.jpg)

One slice through six of the 35 scrolls. Every coloured line is a piece on one sheet; neighbours as a rule have different colours. Grey ground without a line has no piece: [why, and all 35](docs/DETAILS.md#all-35-scrolls).

**The pieces are small.** Most patches are 1 to 3 mm across. A joined piece is made of one patch or of several that belong to one sheet; the middle one has 0.05 to 0.09 cm2, depending on the scroll, the largest 63 cm2 (PHerc. MAN B). More sizes: docs/DETAILS.md.
<!-- /six -->

"Off" is a mistake: two points of one true sheet lie on one of the pieces, and the piece has left the sheet between them. The true sheets are public traced sheets that I did not make and never gave to the cutter. A point counts as on the sheet within 6 voxels and as off it from 9 voxels on (looked for up to 47 voxels from the sheet).

<!-- average -->
Averaged by area, 2.0 % of the point pairs 1-2 mm apart are off (on 33 scrolls), and 2.7 % of those 3-4 mm apart (on 32). Every scroll with its figures: docs/DETAILS.md.
<!-- /average -->

<!-- conditions -->
Only pairs of test points that lie on one piece count: 65 % of those 1-2 mm apart, 52 % at 3-4 mm. Where the pieces are silent nothing is counted, so a missing join is not an error here. 25 of the 33 scrolls were read in places chosen as clear. Slips farther out than 47 voxels: docs/DETAILS.md.

Where a piece lies on the right sheet, it lies close to it: against public test sheets that I did not make, 65 % of 7,303 pieces in 13 windows on 13 scrolls lie within one voxel and 85 % within two (a piece on the wrong sheet does not show in this figure; for that stand the error rates).
<!-- /conditions -->

<!-- patches -->
Against 341 of the organisers' own hand-checked patches on Scroll 1, in 12 places drawn by lot, 2.15 % (1.58 to 2.79) and 3.02 % (1.09 to 5.54) are off; what these patches are: docs/DETAILS.md.
<!-- /patches -->

<!-- edges -->
### Cleaner pieces: points away from an edge

Mistakes are more frequent near the edges of a piece. `python packs/to_tifxyz.py ... --from-edge 3` leaves out every point nearer than 3 grid steps to an edge; a step is about 0.1 mm, and where two patches of one joined piece meet is no edge.

The area is counted on all 35 packs, the error on the 33 that public test sheets reach: at 3 steps 53 % of the area is left, and 1.1 % of the pairs 1-2 mm apart are off instead of 2.0 %, 1.5 % instead of 2.7 % at 3-4 mm. Every fit and every other figure here is of the packs as they are. What that costs, and all steps from 0 to 5: docs/DETAILS.md.
<!-- /edges -->

### Cut more yourself

    cleanpieces PHerc0125 --box 10336:11232,3616:4064,4512:4960      # any other place: z0:z1,y0:y1,x0:x1 in voxels of the scan
    cleanpieces PHerc0826 --whole --jobs 16                          # a whole scroll; each job takes about 1 GB of memory
    cleanpieces https://.../some-surface-prediction.ome.zarr --box z0:z1,y0:y1,x0:x1 --um 9.362      # any other surface prediction

The data is streamed from the open bucket. A run that was stopped goes on where it was. What comes out, every option, time and memory: docs/DETAILS.md.

<!-- figure -->
## How to read the figure

**The figure** is the share (%) of hidden sheet area that lands on one winding (within 0.45 of a winding and 6 voxels), on public test sheets that I did not make and that neither a fit nor the last step ever reads (their address and version: packs/test_sheets.json). It shows whether a sheet stays on one winding. It does not show whether that winding has the right number. It is read through the fit's own map, as the organisers' own program does it, and is not a share of an exported surface.

**The ranges** (95 %) draw blocks of the scroll again. The test sheets of 0257 (the smallest test in the table), 0191, 0211 (slices 4,500-5,500) and 0358 lie in two or three blocks each, so their ranges are rough.

**The windows.** Two of the twenty-five windows, on 1447, overlap; sums, means and medians over the windows count only the one run first. PHerc. 0268 is missing, because none of its test sheets lies wholly in the part I test in. Which other windows were started, and what became of them: docs/DETAILS.md.
<!-- /figure -->

## Scroll 1, and scrolls outside the prize list

On Scroll 1 (PHerc. Paris 4) the fit has the organisers' winding model in every run: same settings, 30,000 steps, one random start each. The figures, here and at the top, are a mean score: the hidden human points that the fit gets right, in %, averaged over three kinds (same-winding arcs, relative-winding marks and hand-traced fibres).

<!-- inputs -->
| what the fit got | z 9,900 to 10,900 | z 8,000 to 9,000 |
| --- | --- | --- |
| the organisers' winding model | 28.2 | 40.6 |
| the model and the organisers' automatic fibre traces | 44.6 | 48.9 |
| the model and the pieces | **53.7** | **56.7** |

The traces went in as strips of sheet 1.2 mm wide along each fibre; near-copies of the hidden fibres were left out. In the place of the traces the pieces give 9 and 8 points more in the mean of the three. With the pieces each of the three kinds rises against the winding model alone, in both windows. The window at 8,000, and how it is read, was written down before its fits ran. Every kind by itself, for all fits, and the ranges: [docs/DETAILS.md](docs/DETAILS.md#scroll-1-by-the-three-kinds-of-hidden-points).

### The last step on Scroll 1

| what the fit got | slices | the fit | then the last step | gain (95 % range) | gain with the same pieces turned by half a turn |
| --- | --- | --- | --- | --- | --- |
| the automatic fibre traces | 8,000-9,000 | 48.9 | 65.3 | +16.4 (12.9 to 19.5) | +6.6 (4.2 to 8.9) |
| the automatic fibre traces | 9,900-10,900 | 44.6 | 53.2 | +8.6 (5.7 to 11.7) | +2.0 (-0.5 to 4.8) |
| the hand-checked patches | 9,900-10,900 | 58.6 | 59.7 | +1.1 (0.03 to 2.3) | -0.5 (-1.8 to 0.9) |
| the hand-checked patches and the traces | 9,900-10,900 | 59.0 | 66.1 | +7.1 (4.8 to 9.4) | -1.5 (-4.0 to 1.0) |
| the hand-checked patches and the traces | 8,000-9,000 | 73.7 | 76.9 | +3.2 (1.7 to 4.7) | -3.3 (-6.4 to -0.3) |
| the hand-checked patches and the traces | 13,400-14,400 | 70.1 | 73.8 | +3.7 (1.0 to 7.8) | -1.5 (-3.8 to 0.9) |
| the hand-checked patches and public fibre strips | 8,000-9,000 | 72.2 | 73.5 | +1.2 (0.02 to 2.4) | -2.6 (-5.0 to -0.4) |
| the pieces | 8,000-9,000 | 56.7 | 59.7 | +3.0 (1.5 to 4.8) | -2.9 (-5.7 to -0.5) |

All these fits were finished before the step ran, and the step never saw the marks. In the two fits with the traces alone the turned pieces gain as well, more than the +1.0 that I had allowed beforehand; there only the difference counts: 9.8 (7.1 to 12.2) at 8,000 and 6.6 (3.5 to 9.6) at 9,900. The fit with the traces at 8,000 lies a little to one side of the marks: one constant shift of 0.20 of a turn, chosen with the marks, already gives 63.0 there; the step reaches 65.3 without them. The step and its setting were worked out at 9,900, on another fit and with a look at the marks there; the other windows were new to it. In full: [docs/DETAILS.md](docs/DETAILS.md#the-last-step-on-scroll-1).
<!-- /inputs -->

<!-- outside -->
**Outside the prize list** the share (%) rises too, in every window there whose two fits have finished:

| scroll | judged by | windows | without the pieces | with them | gain (95 % range) |
| --- | --- | --- | --- | --- | --- |
| PHerc. 0139 | the test sheets of the table above | 1 | 28.2 | 68.6 | +40.4 (29.1 to 47.8) |
| PHerc. 0139 | the organisers' own hand-traced fibres (126 pieces) | 1 | 30.1 | 47.3 | +17.2 (12.8 to 21.5) |
| PHerc. 0332 | a later set of public test sheets, 3.7 cm2 | 1 | 46.0 | 90.3 | +44.3 (37.2 to 56.7) |
| PHerc. 0332 | the organisers' own hand-traced lines (14) | 1 | 35.0 | 57.0 | +22.1 (16.5 to 29.2) |
| PHerc. 0332 | the organisers' own hand-traced lines (32) | 1 | 28.5 | 44.8 | +16.4 (12.9 to 21.2) |
| PHerc. MANB | a later set of public test sheets | 9 | 24 to 37 | 48 to 64 | +22 to +33 |

The later set was read in places chosen as clear, so 0332 and MANB do not compare with the table of prize scrolls. On lines and fibres the figure is the share of points within half a winding of the middle value; no fit of mine was given either. The lines on 0332 run through about three turns each and are cuts of two traced sheets (12 and 2 lines in slices 3,500-4,500, 19 and 13 lines in slices 2,500-3,500). On 0139 most of the gain is on fibres that run up the scroll (+29.5); along the turns it is +5.0 (0.5 to 9.8). Every window: docs/DETAILS.md.
<!-- /outside -->

## How to check this in ten minutes

On an ordinary laptop with Python 3.10 or newer, in the folder of this README; no graphics card and no account. The times are those of my laptop, from an empty environment.

1. `python check_claims.py --quick` (a second, nothing to install) builds the result tables of this README, of docs/DETAILS.md and of the page again from the json files, with the sentences that are counted from them (the bare fits, the strips, the last step, Scroll 1, the packs), and compares them line by line. The last line must say 0 NOT OK.
2. `pip install ".[test]"` (a minute and a half).
3. `cleanpieces PHerc0125` (a minute and a half) streams one block from the open bucket and cuts it. It must end with 25 patches, about 2.35 cm2. `cross_section.png` in the new folder under `out` shows the organisers' prediction on the left and the pieces on the right.
4. `python check_claims.py` (about three minutes) runs all tests, cuts a stored block again, carries points into a new volume and back, and goes through the table of claims below. Every line says OK, or NOT CHECKED HERE with the reason and the command; again 0 NOT OK.
5. `python packs/get.py PHercMAN5`, then `python packs/check.py pieces` (29 MB, then seconds): a whole scroll's pieces. The first must say "sum right", the second 6,320 patches, 294.5 cm2, "as in docs/rolls.json". `python packs/errors.py pieces/PHercMAN5.parquet` (15 MB, half a minute) then reads its error rates again: "2 of 2 rates as in docs/rolls.json".
<!-- check6 -->
6. With 12 minutes more on four processors, git and 6 GB of free memory, still without a graphics card: the last step itself.

       pip install torch --extra-index-url https://download.pytorch.org/whl/cpu
       pip install numpy scipy numba einops pillow tqdm pyarrow huggingface_hub
       python fit/last_step.py PHerc1218_z14500_strips --score --control --out moved

   It fetches a finished fit that had fibre strips and none of my pieces, and the pieces of its window (27 MB), then the organisers' code and the public test sheets. It must print `test sheets 67.72 -> 74.68`; for the control, every piece turned by half a turn around the centre line, 67.72 -> 68.28.
<!-- /check6 -->
7. With a graphics card, and 35 minutes on two T4 cards more: the gain of the bare fit itself.

       python packs/get.py PHerc1218
       python fit/fit_scroll.py PHerc1218 pieces/PHerc1218.parquet

   This runs the organisers' spiral fit twice on 1,000 slices, without and with the pieces, and scores both on public test sheets that neither fit reads. It wants a fresh Linux machine or notebook session (as root, about 12 GB of disk). `fit_out/out/scores.json` must come close to the row 1218, 14,500-15,500 of the table of the bare fit above. `--try` makes six steps without a graphics card, to see that everything runs.

<!-- claims -->
### What is claimed, and how to check it

| what is claimed | number | file that holds it | command that checks it |
| --- | --- | --- | --- |
| With the pieces the organisers' spiral fit lays more hidden sheet area on one winding | 25 of 25 windows on 12 prize scrolls: +13.3 to +49.8 points; two of the windows overlap | docs/prize.json | `python fit/fit_scroll.py PHerc1218 pieces/PHerc1218.parquet` (runs one of the 25 windows again, without and with, 35 minutes on two T4 cards; --z gives another) |
| So do whole test sheets | 314 -> 1,806 of 3,205 have at least half of their area on one winding, 5 -> 487 at least 90 %; 1,542 reach half only with the pieces, 50 only without | docs/whole_sheets.json | `python fit/fit_scroll.py PHerc1218 pieces/PHerc1218.parquet`; counts per sheet: atlas_*_10000.npz in its output |
| Also where the sheets lie closest together (the closest third of each window's test sheets) | 24 of 24 windows gain (the overlapping one counted once); on average 19.7 -> 43.8 | docs/pressed.json | `python fit/fit_scroll.py PHerc1218 pieces/PHerc1218.parquet`; the middle and the share of every test sheet are in the same two files, the density is the map the fit reads |
| The last step moves a finished spiral fit onto the pieces, in minutes | PHerc. 1218, slices 14,500-15,500: 67.7 -> 74.7 % of the hidden sheet area on one winding; +0.6 with the pieces turned to a wrong place | docs/last_step.json | `pip install torch --extra-index-url https://download.pytorch.org/whl/cpu`, `pip install numpy scipy numba einops pillow tqdm pyarrow huggingface_hub`, `python fit/last_step.py PHerc1218_z14500_strips --score --control --out moved` (12 minutes on four processors; needs git and no graphics card; prints 67.72 -> 74.68, and for the turned pieces 67.72 -> 68.28) |
| With public fibre strips in the fit the pieces still add to it | +3.1 points over nine windows together, by area in cm2 (95 % range 1.6 to 4.6) | docs/strips.json | `python fit/unroll.py PHerc1218 --z 9500` makes such a fit from public files and moves it onto the pieces, with `--only strips` the one without them (hours each; --z and the name give another window); `python check_claims.py --quick` counts the tables again from this file |
| The last step adds to finished fits with fibre strips on more scrolls too | 9 of 9 windows on 9 scrolls: +1.0 to +11.4 points, +8.3 over them together, by area in cm2 (95 % range 6.7 to 9.6) | docs/nine.json | `python fit/unroll.py PHerc1218 --z 9500` makes such a fit from public files and moves it onto the pieces, with `--only strips` the one without them (hours each; --z and the name give another window); `python check_claims.py --quick` counts the tables again from this file |
| On Scroll 1 the pieces give the fit more than the organisers' automatic fibre traces, judged by hidden marks that people made | 53.7 against 44.6 and 56.7 against 48.9 % of the points right, mean of three kinds | docs/inputs.json | `python check_claims.py --quick` counts the tables of Scroll 1 again from this file |
| The bare fit gains again from another random start | in all 11 windows that were fitted again in the same direction: +15.4 to +49.9 points | docs/prize_again.json | `python fit/fit_scroll.py PHerc1218 pieces/PHerc1218.parquet --z 9500 --cpu --seed 2 --arm pieces --out again`, then with `--arm none --out again_none` (hours each) |
| On graphics cards and on ordinary processors the figures lie close together | 19 fits, processors minus card: -4.6 to +3.9 points, +0.2 in the mean | docs/machines.json | `python fit/fit_scroll.py PHerc1218 pieces/PHerc1218.parquet --cpu --arm pieces --out cpu` (7 to 27 hours on four cores) |
| Pieces are ready for whole scrolls | 35 scans, 96,852 cm2 in 2,118,272 patches | docs/rolls.json | `python packs/get.py --all`, then `python packs/check.py pieces` (11.1 GB) |
| Pieces mostly keep to one sheet, read on public test sheets that I did not make | 2.0 % of the point pairs 1-2 mm apart on one piece have slipped off the sheet (33 scrolls), 2.7 % of those 3-4 mm apart (32 scrolls), averaged by area | docs/rolls.json | `python packs/errors.py pieces/PHercMAN5.parquet` (15 MB of test sheets, half a minute); all packs: `python packs/errors.py pieces` (9.6 GB of test sheets, 36 minutes on four processors) |
| This code cuts the published pieces again | 15 whole scrolls, 26,633 cm2: 98.4 to 99.7 % of their points | docs/recuts.json | with Python 3.12: `pip install . -r versions-of-the-packs.txt`, `cleanpieces PHerc0009B --whole --jobs 4` (84 minutes on four processors), `python packs/check.py pieces/PHerc0009B.parquet --cut out/PHerc0009B_whole` |
| The packs can be carried into the new volumes of 23 December 2026, with publicly available maps | 18 of 35 scrolls have a map; 17 passed my check and lie ready; 0211 has 94.9 % of its patches within two voxels, and I had asked for 95 % | packs/frames.json | `python packs/carry.py pieces/PHerc1218.parquet --try` (5,000 points there and back, seconds) |
| Carried pieces lie on the same papyrus there: the scan read across the sheet in both volumes | correlation 0.96 to 0.99 at the carried places, -0.03 to 0.28 at the old numbers, 18 scrolls | docs/new_volumes.json | `pip install "vc-delta3d[zarr]" s3fs aiohttp`, `python packs/check_new_volumes.py pieces/PHerc1218.parquet --carried carried/PHerc1218.parquet --patches 200` with the pack from carry.py or from the set (about five minutes; docs/new_volumes.json names the --lot) |
| What the fit reads can be made for every scroll of the prize list | 13 of 13; taken into villa's store without a problem: 8 of 8 tried | docs/inputs_made.json | `python fit/make_inputs.py pieces/PHerc1218.parquet --z 14500:15500 --out DATASET` (45 minutes on four processors) |
| One block, cut on a Linux server and on a Windows laptop, comes out nearly the same | clean area 0.2 % apart, area of the grids 3.0 % | tests/test_reference_block.py | `python -m pytest -s tests/test_reference_block.py` (about a minute) |
| The package, the downloads and the fit scripts do what they say on made-up sheets and two real blocks | 68 tests, all pass (14 of them need torch) | tests/ | `python -m pytest tests` (about three minutes) |

`python check_claims.py` goes through this table in a few minutes on an ordinary laptop and says for every line OK, NOT OK or NOT CHECKED HERE, with the reason. Where the file is a json file, docs/build.py counts the number from it. The packs come first: `python packs/get.py PHerc1218 PHerc0009B` puts these two into the folder `pieces`. The marks of Scroll 1 are not in this repository: in that line the program only holds the printed figures against the json file.
<!-- /claims -->

## Good to know

- Turn numbers: `python packs/turn_numbers.py pieces/PHerc0826.parquet --public` gives each patch the turn it has in a publicly available unrolling of the whole scroll, in that unrolling's own count. I did not make that unrolling; its address and data terms are in the head of the program.
- The pieces are made by a program and were not checked by hand. There is a surface where the prediction has one. This does not read text.
- How much of the prediction is kept depends on the place: least in very dense blocks and where a flat grid can not follow a piece.
- Not bit for bit the same everywhere: the versions of numba, numpy and scipy and the processor change a little (docs/DETAILS.md).

## Tests

    pip install ".[test]"                   # brings pytest and pyarrow
    pytest tests                            # all of them, about three minutes
    pytest tests/test_made_up_sheets.py     # no network
    python check_claims.py                  # the table of claims, line by line

## Licence and credit

- Code: MIT licence (see LICENSE).
- Data, which means the pieces, the unrolled windows and the pictures: CC BY-NC 4.0, like the scans they are made from.
- If you use the pieces, the unrolled windows, the figures or the code, please credit: Arathy P M, cleanpieces (2026), https://github.com/pmaariee-byte/vesuvius-cleanpieces. CC BY-NC 4.0 requires the name for the data, the MIT licence that its copyright line stays with the code. The same stands in CITATION.cff.
- `packs/carry.py` uses publicly available maps between old and new volumes, which are not mine: MIT licence, its text is `packs/maps.LICENSE`.

## Where the data come from

- Vesuvius Challenge - CT Scans of Herculaneum Papyri (Angelotti et al.), CC BY-NC 4.0. The scans, the surface predictions and the organisers'
  centre lines are read from the open bucket. What you make from them with this program, and `tests/data/reference_block.npz`, fall under
  CC BY-NC 4.0 too: no commercial use, and the source must be named.
- The centre lines of PHerc. 0191, 0257, 0268, 1218, 1447 and 1545 are Alexey Drobkov's:
  [herculaneum-umbilici](https://github.com/AlexeyDrobkovStrikesBack/herculaneum-umbilici), MIT licence.
  Five of them (all but 0268) lie in `fit/lines` with that licence, so that the fit without a graphics card reads the very same file.
- Where a scroll has no public centre line I estimated one from the pieces themselves.
