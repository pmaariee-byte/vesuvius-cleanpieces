# cleanpieces

[![check](https://github.com/pmaariee-byte/vesuvius-cleanpieces/actions/workflows/check.yml/badge.svg)](https://github.com/pmaariee-byte/vesuvius-cleanpieces/actions/workflows/check.yml)

<!-- top -->
**2.1 million clean patches from 35 Herculaneum scans, and one command that moves a finished spiral fit onto them in minutes.**

**At a glance**

- **Better in all 21 windows with public fibre strips**, on 11 scrolls: the last step adds 1.0 to 11.4 points of hidden sheet area on one winding, in 6 to 8 minutes on ordinary processors.
- **Best fits: 84.9 to 85.9 %** of the hidden sheet area on one winding, after the last step or its finer pass, in three windows: PHerc. 0800 twice (719 and 532 test sheets) and PHerc. 0211 (33); each the best of several fits of its window, picked by these sheets.
- **Minutes beat hours:** with equal steps a finished fit, moved, stands above a new fit with the same pieces in 10 of 10 windows, by 4.1 points on average; both together, the new fit and then the step, give 2.0 more.
- **A bare fit at least doubles with the pieces** in 22 of 25 windows on 12 prize scrolls; the share rises in all 25, by 13.3 to 49.8 points.
- **Ready today:** 96,852 cm2 of pieces on 35 scans, 34 windows and 29 sections unrolled, one command for a new window, a change proposed to villa, and a notebook in the browser.

**What was done for this entry**

- **Cut:** 35 scans, all thirteen prize scrolls among them, into 2,118,272 patches with 96,852 cm2; every pack has its SHA-256 sum and can be fetched without an account ([every scroll](docs/DETAILS.md#whole-scrolls-and-error-rates)).
- **Fitted:** 216 finished spiral fits on 16 scrolls, 12 of them prize scrolls; among them 25 windows without and with the pieces, 33 with public fibre strips and pieces, 42 longer fits, 27 of them carried on in parts of the height, thirteen windows begun again from another random start, and Scroll 1 with the organisers' own patches and fibre traces ([every window with strips](docs/DETAILS.md#more-sections-with-strips-and-pieces)).
- **Moved:** the last step on 110 finished fits, the organisers' own of PHerc. 0332 among them, and its finer pass on 71; each beside its control, the same with the pieces turned to a wrong place ([the finer pass, fit by fit](docs/DETAILS.md#the-last-step-with-a-finer-second-pass)).
- **Unrolled:** 34 windows and 29 sections, 7,965 windings together, every one a tifxyz folder, the form that VC3D and villa's tools read ([which they are](docs/DETAILS.md#download-the-pieces)).
- **Numbered:** 74,371 pieces with the number of their winding, in thirty-three windows ([every window](docs/DETAILS.md#a-number-for-each-piece)).
- **Measured:** how often two points of one piece are not on the same sheet, 1-2 mm apart on 33 of the 35 scans and 3-4 mm apart on 32, by public test sheets; on Scroll 1 by the organisers' hand-checked patches as well ([every scan](docs/DETAILS.md#whole-scrolls-and-error-rates)).
- **Carried over:** 17 packs into the volumes of 23 December 2026 ([every pack](docs/DETAILS.md#old-and-new-volumes)).
- **Repeated:** fifteen whole scrolls cut again with the published code; 98.4 to 99.7 % of the points come out again ([every scroll](docs/DETAILS.md#the-same-again-from-this-code)).
- **Built:** one command each to fetch the pieces, to cut more from any scan with a surface prediction, to carry them into a newer volume, to move a finished fit and to unroll a new window; a ready project for VC3D; a notebook in the browser; a change proposed to villa; 72 tests, and a check that builds every result table of this page again from the result files; at every change both run by themselves on two versions of Python, the 17 tests that need torch on my own machine.

Where sheets of papyrus touch, an unrolling can slip from one sheet onto the next. cleanpieces cuts the sheets apart into small patches, most of them 1 to 3 mm across; 40,721 cm2 of them lie on the 13 prize scrolls. Of 100 pairs of points 1-2 mm apart on one patch or joined piece, two to three are not on the same sheet: 2.0 on average over 33 scans and 2.5 on the prize scrolls by public test sheets, 2.2 on Scroll 1 by the organisers' own hand-checked patches. `fit/last_step.py` takes a spiral fit that is already finished and shifts its windings smoothly, so that each piece comes closer to a single winding: no training, no graphics card.

**Share:** how much of the area of public test sheets lies on one winding; on Scroll 1 people's marks stand in their place. I made neither, and neither a fit nor the step ever reads them.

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

**+1.0 to +11.4 points in every row of this table, -3.3 to +1.0 with the pieces turned.** The step's setting was chosen on Scroll 1, slices 9,900-10,900, on another fit and with a look at that window's marks; every other row was new to it. The table has one window a scroll, chosen by the area of its test sheets and not by its result ([how](docs/DETAILS.md#the-last-step-a-finished-spiral-fit-moved-onto-the-pieces-in-minutes)); ten more stand in docs/DETAILS.md. Over all twenty-one: +1.0 to +11.4, turned -3.0 to +1.0.

![All 111 public test sheets of PHerc. 1218, slices 14,500-15,500, laid flat, three times: 67.7 % of their area on the winding before the last step, 74.7 % after it, 68.3 % with the pieces turned to a wrong place](docs/last_step_sheets.png)

All 111 test sheets of PHerc. 1218, 14,500-15,500 (11.6 cm2), flat and true to scale: before the last step, after it, and with the pieces turned to a wrong place. Blue lies on the winding of its sheet, dark blue newly so; dark red has left it.

**The best fit with strips and pieces in ten windows** (share in %):

| PHerc. | slices | test sheets | before | after the last step | with the finer pass |
| --- | --- | --- | --- | --- | --- |
| 0800 | 11,000-12,000 | 719 | 78.4 | **84.5** | 85.9 |
| 0800 | 9,500-10,500 | 532 | 79.0 | **83.9** | 84.9 |
| 0211 | 4,500-5,500 | 33 | 74.3 | **82.8** | 85.9 |
| 1218 | 9,500-10,500 | 89 | 78.3 | **82.4** | 83.4 * |
| 1203 | 12,000-13,000 | 126 | 78.3 | **82.2** | 83.1 † |
| 0358 | 3,500-4,500 | 59 | 77.6 | **81.2** | 82.2 |
| 1545 | 8,500-9,500 | 115 | 71.2 | **76.3** | 78.4 |
| 0125 | 4,500-5,500 | 101 | 70.0 | **75.7** | 77.3 |
| 0826 | 3,000-4,000 | 107 | 65.6 | **71.0** | 72.8 |
| 0813 | 4,500-5,500 | 59 | 59.5 | **63.5** | 64.2 † |

One window a scroll, the one that ends highest, and two of 0800; PHerc. 0191 and 0257 have no longer fit and stand in the table above. Each is the best of up to sixteen fits of its window, picked by these same test sheets after the finer pass, or after the last step where the finer pass was not read. **The surfaces of all ten can be downloaded**, each after the last of its steps that this table shows ([all twenty-nine](docs/DETAILS.md#download-the-pieces)). *: it was worked out on another fit of this window, among others. †: here `--finer` left its second pass out; the gain over the last step comes from using the first shift whole. [The steps of each fit](docs/DETAILS.md#more-sections-with-strips-and-pieces).

![All 719 public test sheets of PHerc. 0800, slices 11,000-12,000, laid flat, twice: 78.4 % of their area on the winding before the last step, 85.9 % after it](docs/best_fit_sheets.png)

All 719 test sheets of PHerc. 0800, 11,000-12,000 (83.0 cm2), flat and true to scale, before the last step and after it with the finer pass: 9.8 % of their area came onto the winding of its sheet, 2.3 % left it, and 278 sheets instead of 176 lie on it with at least 95 % of their area. This is the fit of the table above, the best of several fits of its window, picked by these sheets; its surface can be downloaded. Blue lies on the winding, dark blue newly so; orange lies off it, dark red has left it.

**With `--finer` a second pass follows:** on 27 finished fits of eleven scrolls, none of the eight it was worked out on, it gave 1.8 points more than the last step on average; with the pieces turned to a wrong place the share changed by -2.0 ([how it was chosen, and the fits it was read on](docs/DETAILS.md#the-last-step-with-a-finer-second-pass)).

**What else has been measured.** 216 finished fits on 16 scrolls, 42 of them longer fits of the same windows, stand here and in docs/DETAILS.md, each with its figure. Arrows and gains are those of the bare fit, without and with the pieces.

- **Whole test sheets**: 314 -> 1,806 of 3,205 have at least half of their area on one winding, 5 -> 487 at least 90 % ([every window](docs/DETAILS.md#the-table-of-prize-scrolls-how-to-read-it)).
- **Where the papyrus lies closest together**, in that third of the test sheets: the share rises from 19.7 to 43.8 % on average, in 24 of 24 windows ([how it is counted](docs/DETAILS.md#the-table-of-prize-scrolls-how-to-read-it)).
- **In cross-section**, one place on each of twelve scrolls: 153 -> 310 of 373 test sheets follow one winding for at least half of their line ([every place](docs/DETAILS.md#in-cross-section)).
- **From another random start all thirteen windows that were fitted again gain again**, two of them in the other turning direction: 15.4 to 49.9 points ([every pair](docs/DETAILS.md#the-table-of-prize-scrolls-how-to-read-it)).
- **On Scroll 1**, by people's marks, the pieces give the fit more than the organisers' automatic fibre traces: 53.7 against 44.6 and 56.7 against 48.9 % of the points right, mean of three kinds ([every kind](docs/DETAILS.md#scroll-1-by-the-three-kinds-of-hidden-points)).
- **Bare fit without -> with the pieces, along the organisers' own hand-traced lines and fibres on PHerc. 0139 and 0332**, which no fit was given: +16.4 to +22.1 points ([how they are read](docs/DETAILS.md#three-scrolls-outside-the-prize-list)).
- **Outside the prize list**: PHerc. 0139 28.2 -> 68.6, 0332 46.0 -> 90.3 (51 test sheets), MANB up in nine of nine windows, by 22 to 33 points; the last two read in places chosen as clear ([every window](docs/DETAILS.md#three-scrolls-outside-the-prize-list)).
- **A number for each piece**: in the first fit of thirty-three windows 74,371 of 201,888 pieces get their winding's number in that window's unrolling; by public test sheets, in 31 of them, 0.01 to 3.84 % of the pairs are wrong, by chance 73 to 90 % ([every window](docs/DETAILS.md#a-number-for-each-piece)).
- **The volumes of 23 December 2026**: 17 packs are carried over and ready; read across the sheet, old and new scan correlate by 0.96 to 0.99 at the carried places (18 scrolls) ([every pack](docs/DETAILS.md#old-and-new-volumes)).
- **The code cuts fifteen whole scrolls again**: 98.4 to 99.7 % of the points ([every scroll](docs/DETAILS.md#the-same-again-from-this-code)).
- **Cleaner on demand**: 1.1 % of the pairs 1-2 mm apart off their sheet instead of 2.0 %, with 53 % of the area ([every step](docs/DETAILS.md#fewer-mistakes-for-less-area-points-away-from-an-edge)).

**Run it in the browser:** https://www.kaggle.com/code/arathypm26/cleanpieces-last-step, about 14 minutes, no graphics card: 67.7 to 74.7 % on PHerc. 1218, slices 14,500 to 15,500, and the control with the pieces turned to a wrong place (68.3 %). It is a notebook on Kaggle: to read it, nothing is needed; to run it, a free account with a verified phone number.

- **No new fit is needed.** In ten of the twenty-one windows both fits had the same number of steps: in all ten the finished fit, moved in minutes, comes out above a new fit that had the same pieces from the start, by 4.1 points on average over all of them; a new fit moved by the step as well gives 2.0 more.
- **It is more than a shift.** Nine finished fits on strips alone were also moved by one single shift, the same for the whole window: the best of 21, chosen with the test sheets themselves, gives +2.9 points on average. The step never uses the test sheets and gives +7.1, that is +4.1 beyond that shift (95 % range 3.1 to 5.7); in seven of the nine windows it gives more than that shift.
- **Which fits.** The step gains most in fits that have fibre strips or traces, as the organisers' own have. Beside hand-checked patches on Scroll 1 it gave 1.1 to 7.1 points, in the other fits here 0.4 to 3.0; the closer a fit already lies to its sheets, the less is left to gain. One random start each, two for FR20; 4,000 to 10,000 steps with strips, longer fits up to 15,625; 29,000 to 30,000 on Scroll 1. More readings: [Scroll 1](docs/DETAILS.md#the-last-step-on-scroll-1) and [PHerc. 0332](docs/DETAILS.md#the-last-step-on-the-organisers-own-fit-of-pherc-0332), there also along hand-traced lines, which stay where they were with the pieces that touch none of them.

**Try it in 12 minutes**, on four ordinary processors, with git and 6 GB of free memory ([what to install first](#2-move-a-fit-that-you-already-have-onto-the-pieces)):

    python fit/last_step.py PHerc1218_z14500_strips --score --control --out moved

It fetches a finished fit with fibre strips and the pieces of its window, moves the fit and reads the test sheets before and after. It must print `test sheets 67.72 -> 74.68`, and 67.72 -> 68.28 for the pieces turned to a wrong place.

**In a fit that has neither strips nor patches** the pieces do more: in all 25 windows that were fitted without and with them, on 12 prize scrolls, the share rises, by 29 points in the median ([every window](#what-the-pieces-add-in-a-bare-fit-on-twelve-prize-scrolls)). In a fit that already has strips they add 3.1 points, and the last step comes on top.

What you can take from here:

- **Pieces:** `python packs/get.py PHerc1218` fetches the patches of a scroll, no account needed; one more command writes them as tifxyz folders, for VC3D and for the spiral fit. 56,131 of the 96,852 cm2 lie on 22 scans outside the prize list.
- **The step for a fit of yours:** [one command](#2-move-a-fit-that-you-already-have-onto-the-pieces), also for a checkpoint of the organisers' `fit_spiral.py`.
- **A new window in one command:** `python fit/unroll.py PHerc1218 --z 9500` fetches the pieces and the public fibre strips, runs the organisers' spiral fit on four ordinary processors and moves the result onto the pieces: every winding as a tifxyz folder, after 7 to 28 hours. No graphics card, no account.
- **Unrolled surfaces** of 34 windows and, after the last step, of 29 sections with strips and pieces, every winding a tifxyz folder, and PHerc. 1218 as a ready project for VC3D. The number of windings follows from a fit's starting spacing and is no count of sheets.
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

**With the finer pass:** `python fit/last_step.py PHerc1218_z14500_strips --score --control --finer --out moved_finer` must print 67.72 -> 76.22, and 67.72 -> 69.04 for the turned pieces. It takes about half as long again (18 minutes instead of 13 on the same machine, with the scoring and the control). The program that made the readings of its table, with both passes, both controls and every test sheet, used at most 6.9 GB of memory. Without the option nothing changes.

- **In:** a checkpoint of the organisers' `fit_spiral.py` with its umbilicus (control points in voxels of the fitted scan), or the `state.npz` of `fit/fit_scroll.py --cpu`, then without `--umbilicus`; and the pieces of the same scan. The organisers' code is fetched with git, at the commit that all fits here were made with; `--villa FOLDER` takes yours.
- **Out:** `windings.zip`, every winding as a tifxyz folder with a point every 10 voxels; `pieces.csv`, the winding that each piece follows on the moved surface, counted within this fit: 1,986 of 3,989 pieces get one on PHerc. 1218, slices 9,500-10,500. Of the pairs of points that lie on one public test sheet but on two pieces, 0.67 % there and 0.01 to 3.84 % in the first fit of thirty other windows got numbers that do not fit together ([docs/DETAILS.md](docs/DETAILS.md#a-number-for-each-piece)); `shift.npz` and `last_step.json`.
- **Time:** 6 to 8 minutes for the step, 12 with the download, the scoring and the control, for 1,000 slices on four processors with 6 GB of free memory. Nothing is trained. Where more than 0.5 % of the cells would fold or nearly do, they are held open at a quarter of their height (one of the fits here: Scroll 1, 13,400-14,400, 0.63 %; its figures stay the same); above 5 % nothing is written.
- **As a change to villa:** [fit/villa](fit/villa), proposed to villa as [pull request 3247](https://github.com/ScrollPrize/villa/pull/3247): it writes an ordinary checkpoint, with which the fit above goes from 67.7 to 73.4 % ([details](docs/DETAILS.md#the-last-step-a-finished-spiral-fit-moved-onto-the-pieces-in-minutes)).
<!-- /tryit -->

### 3. Run a new fit with the pieces

    python fit/unroll.py PHerc1218 --z 9500

- **In:** the scroll's name and the first slice. The command fetches the pieces, the publicly available fibre strips (AFV v2 strips by praveenperera, CC BY-NC 4.0) and what the fit reads. It wants a fresh Linux machine as root with four processors, 16 GB of memory and 15 GB of disk; no graphics card.
- **Which scrolls:** 12 of the 13 of the prize list, all but PHerc. 0268, whose fit needs more than 16 GB of memory; PHerc. 1447 only with `--only pieces`, because there are no public strips of it. One window needs 16 GB of memory, 7 to 28 hours on four processors and, on PHerc. 1218, 24 GB over the network: 18 of them are the scroll's whole set of strips (13 to 36 GB on the others). `unroll.json` writes down what came in.
- **Out:** 1,000 slices unrolled by the organisers' fit with strips and pieces, then moved onto the pieces by the last step: every winding as a tifxyz folder (`windings.zip`), the end state of the fit, and in `unroll.json` the share of the public test sheets before and after.
- **Time:** 7 to 15 hours for 10,000 steps on fast processors, up to 28 on slow ones. The state is saved every 500 steps, and the same command goes on from it after a stop. `--try` makes six steps in about 25 minutes, to see that everything runs. More: [docs/DETAILS.md](docs/DETAILS.md#pieces-fibre-strips-and-the-last-step-in-one-command).

What the pieces alone do, once without and once with them: `python fit/fit_scroll.py PHerc1218 pieces/PHerc1218.parquet`, 35 minutes on two T4 cards, or hours without a graphics card ([what goes in and comes out](docs/DETAILS.md#see-the-gain-yourself-one-command)).

### Where the files are, and other ways in

<!-- files -->
All 35 packs, one parquet file a scroll, 11.1 GB together: https://www.kaggle.com/datasets/arathypm26/cleanpieces-packs

The unrolled surfaces of 34 windows, from the fits with the pieces, one folder a window, every winding a tifxyz folder in it; and of 29 sections fitted with strips and pieces, as they are after the last step, eighteen of them with its option --finer: https://www.kaggle.com/datasets/arathypm26/cleanpieces-unrolled/versions/8. Which these are: [docs/DETAILS.md](docs/DETAILS.md#download-the-pieces).

PHerc. 1218 as a ready project for VC3D: https://www.kaggle.com/datasets/arathypm26/cleanpieces-vc3d ([how to open it](docs/DETAILS.md#load-it-in-vc3d)). Seventeen of the packs in the volumes of 23 December 2026: https://www.kaggle.com/datasets/arathypm26/cleanpieces-packs-new ([what they are](docs/DETAILS.md#download-the-pieces)).
<!-- /files -->

**Load them** [into the spiral fit](docs/DETAILS.md#load-it-in-the-spiral-fit), [into VC3D](docs/DETAILS.md#load-it-in-vc3d), or [carry them into the new volumes](docs/DETAILS.md#old-and-new-volumes) of 23 December 2026 with `packs/carry.py`. All fits and error rates here are measured in the old volumes.

<!-- strips -->
## With public fibre strips, and the last step

Automatic fibre strips of these scrolls are public: AFV v2 strips by praveenperera (CC BY-NC 4.0, https://huggingface.co/datasets/praveenperera/afv-v2-strips). I gave the organisers' fit the strips, and the strips together with the pieces, on thirteen windows of eleven scrolls: 10,000 steps, 6,000 and 5,000 where [the table](docs/DETAILS.md#the-pieces-together-with-public-fibre-strips) says so (two numbers: with the strips alone / with strips and pieces), one random start, the same settings, on ordinary processors.

The last step, `fit/last_step.py`, takes the end state of a fit and the pieces, and solves for one smooth shift of the windings that brings each piece closer to a single winding. Nothing is trained, and it never reads the test sheets.

**What the last step adds.** 8.1 points on average, by area in cm2, to the thirteen fits that had strips but no pieces (95 % range 7.0 to 9.2), and 1.8 to 8.6 to the thirteen that had both.

**What the pieces add in the fit itself.** +3.1 points over nine windows together, by area in cm2 (95 % range 1.6 to 4.6). Nine of these thirteen windows had the same number of steps in both fits; in seven of the nine the share is higher with strips and pieces than with strips only (by -1.7 to +6.9 points; one random start each; the other four are in the table with both numbers of steps).

In docs/DETAILS.md: [every window before and after the step, with its ranges](docs/DETAILS.md#the-pieces-together-with-public-fibre-strips); [how the windows were chosen, and where the gain comes from](docs/DETAILS.md#the-last-step-a-finished-spiral-fit-moved-onto-the-pieces-in-minutes); [twenty more sections and forty-two longer fits](docs/DETAILS.md#more-sections-with-strips-and-pieces); [which winding each piece gets](docs/DETAILS.md#a-number-for-each-piece).
<!-- /strips -->

<!-- prize -->
## What the pieces add in a bare fit, on twelve prize scrolls

**What is compared.** The organisers' spiral fit, run twice with the same settings, without and with the pieces, one random start each (a second start of thirteen windows is in docs/DETAILS.md). Bare means: the fit without the pieces has the scroll's centre line, the scan's normals and sheet density and the outer shell (six windows were fitted without it, both fits alike: docs/DETAILS.md), and no patches, fibres or winding model. The other fit gets the pieces besides. The settings are in fit/fit_scroll.py, for processors in fit/fit_cpu.py. Gains are computed before rounding.

![With and without the pieces: the share of hidden sheet area on one winding, for every window](docs/gain.svg)

The share rises in all twenty-five windows, by 13 to 50 points; in twenty-two of the twenty-five it at least doubles. It also rises in one fit over twice the usual height: on 1447, 2,000 slices at once, 19.3 -> 69.1. Whole test sheets, and the places where the sheets lie closest together: [the table of claims](#what-is-claimed-and-how-to-check-it). [The table of all windows, with ranges and test sheets](docs/DETAILS.md#the-table-of-prize-scrolls-how-to-read-it).

![PHerc. 1447, one slice: the windings of the organisers' fit without the pieces (left) and with them (right) over the scan, test sheets in red](docs/cross_1447.jpg)

PHerc. 1447, slice 6,000, 8 x 8 mm: the organisers' spiral fit without the pieces (left) and with them (right). Thin lines are its windings, red the public test sheets, which it never saw: of the 36 here, 10 follow one winding for at least half of their length without the pieces, all 36 with them. The place is the one on this slice where most test sheets cross, fixed before anything was drawn; the window has the largest gain of the 25 (19.3 -> 69.1 %). The same on twelve scrolls, one place each: 153 -> 310 of 373 test sheets, more on every scroll ([table and pictures](docs/DETAILS.md#in-cross-section)).

Unrolled windings, one a scroll: [docs/DETAILS.md](docs/DETAILS.md#windings-unrolled).
<!-- /prize -->

## How the pieces are made, and how clean they are

`cleanpieces` cuts the organisers' published surface prediction apart once plainly and eight more times with shaken input. A piece is tied together only by joins that hold in all eight shaken cuts.

<!-- six -->
![One slice each through PHerc. 0175A, 0139, 0306B, 0800, 1447 and 0332: the scan in grey, the pieces as coloured lines](docs/six_scrolls.jpg)

One slice through six of the 35 scrolls. Every coloured line is a piece on one sheet; neighbours as a rule have different colours. Grey ground without a line has no piece: [why, and all 35](docs/DETAILS.md#all-35-scrolls).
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
**Cleaner pieces for less area:** `python packs/to_tifxyz.py ... --from-edge 3` leaves out the points near an edge of a piece, where mistakes are more frequent. 1.1 % of the pairs 1-2 mm apart are then off instead of 2.0 %, and 53 % of the area is left ([how, and every step](docs/DETAILS.md#fewer-mistakes-for-less-area-points-away-from-an-edge)). Every fit and every other figure here is of the packs as they are.
<!-- /edges -->

### Cut more yourself

`cleanpieces PHerc0125 --box 10336:11232,3616:4064,4512:4960` cuts any place (z0:z1,y0:y1,x0:x1 in voxels of the scan), `--whole` a whole scroll, and a web address in the place of the name any other surface prediction. Every option, time and memory: [docs/DETAILS.md](docs/DETAILS.md#the-one-command).

<!-- figure -->
## How to read the figure

**The figure** is the share (%) of hidden sheet area that lands on one winding (within 0.45 of a winding and 6 voxels), on public test sheets that I did not make and that neither a fit nor the last step ever reads (their address and version: packs/test_sheets.json). It shows whether a sheet stays on one winding. It does not show whether that winding has the right number. It is read through the fit's own map, as the organisers' own program does it, and is not a share of an exported surface.

**The ranges** (95 %) draw blocks of the scroll again. The test sheets of 0257 (the smallest test in the table), 0191, 0211 (slices 4,500-5,500) and 0358 lie in two or three blocks each.

**The windows.** Two of the twenty-five windows, on 1447, overlap; sums, means and medians over the windows count only the one run first. PHerc. 0268 is missing, because none of its test sheets lies wholly in the part I test in. Four more windows, where one of the two fits was over when the tables were closed: docs/DETAILS.md.
<!-- /figure -->

## Scroll 1, and scrolls outside the prize list

On Scroll 1 (PHerc. Paris 4) the fit has the organisers' winding model in every run: same settings, 30,000 steps, one random start each. The figures, here and at the top, are a mean score: the hidden human points that the fit gets right, in %, averaged over three kinds (same-winding arcs, relative-winding marks and hand-traced fibres).

<!-- inputs -->
| what the fit got | z 9,900 to 10,900 | z 8,000 to 9,000 |
| --- | --- | --- |
| the organisers' winding model | 28.2 | 40.6 |
| the model and the organisers' automatic fibre traces | 44.6 | 48.9 |
| the model and the pieces | **53.7** | **56.7** |

In the place of the traces the pieces give 9 and 8 points more in the mean of the three. [Every kind by itself, for all fits, and the ranges](docs/DETAILS.md#scroll-1-by-the-three-kinds-of-hidden-points).

**The last step** gives the eight finished fits of this scroll that it was tried on +1.1 to +16.4 points. In the two fits with the traces alone a part of the gain comes with turned pieces too; what the pieces themselves bring there is 9.8 (7.1 to 12.2) and 6.6 (3.5 to 9.6) points. [The fits and the controls](docs/DETAILS.md#the-last-step-on-scroll-1).
<!-- /inputs -->

<!-- outside -->
**Outside the prize list** the share (%) rises too, in every window there whose two fits have finished: 28.2 -> 68.6 on PHerc. 0139, 46.0 -> 90.3 on PHerc. 0332 (3.7 cm2 of test sheets) and 24 to 37 -> 48 to 64 on PHerc. MANB (nine windows). On the organisers' own hand-traced lines and fibres, which no fit of mine was given, it rises by 16.4 to 22.1 points. The test sheets of 0332 and MANB were read in places chosen as clear, so these do not compare with the prize scrolls. [Every window](docs/DETAILS.md#three-scrolls-outside-the-prize-list).
<!-- /outside -->

## How to check this in ten minutes

On an ordinary laptop with Python 3.10 or newer, in the folder of this README; no graphics card and no account. The times are those of my laptop, from an empty environment.

1. `python check_claims.py --quick` (a second, nothing to install) builds the result tables of this README, of docs/DETAILS.md and of the page again from the json files, with the sentences that are counted from them (the bare fits, the strips, the last step, Scroll 1, the packs), and compares them line by line. The last line must say 0 NOT OK.
2. `pip install ".[test]"` (a minute and a half).
3. `cleanpieces PHerc0125` (a minute and a half) streams one block from the open bucket and cuts it. It must end with 25 patches, about 2.35 cm2. `cross_section.png` in the new folder under `out` shows the organisers' prediction on the left and the pieces on the right.
4. `python check_claims.py` (about three minutes) runs all tests, cuts a stored block again, carries points into a new volume and back, and goes through the table of claims below. Every line says OK, or NOT CHECKED HERE with the reason and the command; again 0 NOT OK.
5. `python packs/get.py PHercMAN5`, then `python packs/check.py pieces` (29 MB, then seconds): a whole scroll's pieces. The first must say "sum right", the second 6,320 patches, 294.5 cm2, "as in docs/rolls.json". `python packs/errors.py pieces/PHercMAN5.parquet` (15 MB, half a minute) then reads its error rates again: "2 of 2 rates as in docs/rolls.json".
6. With 12 minutes more on four processors, still without a graphics card: [the last step itself](#2-move-a-fit-that-you-already-have-onto-the-pieces). With a graphics card: [the gain of the bare fit](docs/DETAILS.md#see-the-gain-yourself-one-command).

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
| The bare fit gains again from another random start | in all 13 windows that were fitted again: +15.4 to +49.9 points; two of them in the other turning direction than in the table | docs/prize_again.json | `python fit/fit_scroll.py PHerc1218 pieces/PHerc1218.parquet --z 9500 --cpu --seed 2 --arm pieces --out again`, then with `--arm none --out again_none` (hours each) |
| On graphics cards and on ordinary processors the figures lie close together | 19 fits, processors minus card: -4.6 to +3.9 points, +0.2 in the mean | docs/machines.json | `python fit/fit_scroll.py PHerc1218 pieces/PHerc1218.parquet --cpu --arm pieces --out cpu` (7 to 27 hours on four cores) |
| Pieces are ready for whole scrolls | 35 scans, 96,852 cm2 in 2,118,272 patches | docs/rolls.json | `python packs/get.py --all`, then `python packs/check.py pieces` (11.1 GB) |
| Pieces mostly keep to one sheet, read on public test sheets that I did not make | 2.0 % of the point pairs 1-2 mm apart on one piece have slipped off the sheet (33 scrolls), 2.7 % of those 3-4 mm apart (32 scrolls), averaged by area | docs/rolls.json | `python packs/errors.py pieces/PHercMAN5.parquet` (15 MB of test sheets, half a minute); all packs: `python packs/errors.py pieces` (9.6 GB of test sheets, 36 minutes on four processors) |
| This code cuts the published pieces again | 15 whole scrolls, 26,633 cm2: 98.4 to 99.7 % of their points | docs/recuts.json | with Python 3.12: `pip install . -r versions-of-the-packs.txt`, `cleanpieces PHerc0009B --whole --jobs 4` (84 minutes on four processors), `python packs/check.py pieces/PHerc0009B.parquet --cut out/PHerc0009B_whole` |
| The packs can be carried into the new volumes of 23 December 2026, with publicly available maps | 18 of 35 scrolls have a map; 17 passed my check and lie ready | packs/frames.json | `python packs/carry.py pieces/PHerc1218.parquet --try` (5,000 points there and back, seconds) |
| Carried pieces lie on the same papyrus there: the scan read across the sheet in both volumes | correlation 0.96 to 0.99 at the carried places, -0.03 to 0.28 at the old numbers, 18 scrolls | docs/new_volumes.json | `pip install "vc-delta3d[zarr]" s3fs aiohttp`, `python packs/check_new_volumes.py pieces/PHerc1218.parquet --carried carried/PHerc1218.parquet --patches 200` with the pack from carry.py or from the set (about five minutes; docs/new_volumes.json names the --lot) |
| What the fit reads can be made for every scroll of the prize list | 13 of 13; taken into villa's store without a problem: 8 of 8 tried | docs/inputs_made.json | `python fit/make_inputs.py pieces/PHerc1218.parquet --z 14500:15500 --out DATASET` (45 minutes on four processors) |
| One block, cut on a Linux server and on a Windows laptop, comes out nearly the same | clean area 0.2 % apart, area of the grids 3.0 % | tests/test_reference_block.py | `python -m pytest -s tests/test_reference_block.py` (about a minute) |
| The package, the downloads and the fit scripts do what they say on made-up sheets and two real blocks | 72 tests, all pass (17 of them need torch) | tests/ | `python -m pytest tests` (about three minutes) |

`python check_claims.py` goes through this table in a few minutes on an ordinary laptop and says for every line OK, NOT OK or NOT CHECKED HERE, with the reason. Where the file is a json file, docs/build.py counts the number from it. The packs come first: `python packs/get.py PHerc1218 PHerc0009B` puts these two into the folder `pieces`. The marks of Scroll 1 are not in this repository: in that line the program only holds the printed figures against the json file.
<!-- /claims -->

## Good to know

- The pieces are made by a program, without any handwork. There is a surface where the prediction has one.
- How much of the prediction is kept depends on the place: least in very dense blocks and where a flat grid can not follow a piece.
- Not bit for bit the same everywhere: the versions of numba, numpy and scipy and the processor change a little (docs/DETAILS.md).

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
