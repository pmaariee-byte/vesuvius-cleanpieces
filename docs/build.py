"""python docs/build.py: writes docs/index.html and the parts between the marks in README.md and docs/DETAILS.md from results.json, rolls.json, prize.json, unfinished.json, prize_again.json, machines.json, others.json, lines.json, fibres.json, inputs.json, inputs_made.json, recuts.json, strips.json, last_step.json, fr20.json, winding_model.json, whole_sheets.json, pressed.json, hand_checked.json, sizes.json, pair.json, piece_windings.json, last_step_scroll1.json and scrolls/gallery.json and packs/frames.json, and the picture gain.svg. A new result is one more line in one of them.
A line of prize.json (the table is left out while there is none; the ranges may be left out):
{"scroll": "PHerc0000", "height": "z 0 to 1,500", "without": 1.0, "without_range": [0.5, 1.5], "with": 2.0, "with_range": [1.5, 2.5]}"""
import html, json, math, os, re, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import chart
SENTENCE = 'Error rates were measured against public test strips that I did not make.'
RESULT_HEAD = ['scroll', 'test', 'what is counted (%)', 'fit without pieces', 'fit with pieces', 'with minus without (5 to 95 %)']
PRIZE_HEAD = ['scroll', 'slices', 'direction', 'steps', 'computed on', 'without the pieces', 'with the pieces', 'gain (95 % range)', 'test sheets (cm2)']
AGAIN_HEAD = ['scroll', 'slices', 'direction', 'first start: without', 'first start: with', 'second start: without', 'second start: with', 'gain at the second start (95 % range)']
OTHER_HEAD = ['scroll', 'slices', 'direction', 'steps', 'without the pieces (95 % range)', 'with the pieces (95 % range)', 'gain (95 % range)', 'test sheets (cm2)']
ONES = 'One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve Thirteen Fourteen Fifteen Sixteen Seventeen Eighteen Nineteen'.split()
NUM = {**dict(enumerate(ONES, 1)), **{t * 10 + o: T + ('-' + ONES[o - 1].lower() if o else '') for t, T in enumerate('Twenty Thirty Forty Fifty Sixty'.split(), 2) for o in range(10)}}
MORE = 'docs/DETAILS.md'          # where the README sends its reader
COMPARED = ("**What is compared.** The organisers' spiral fit, run twice with the same settings, without and with the pieces, one random start each (a second start of {again} is in {second}). Bare means: the fit without the pieces has "
            "the scroll's centre line, the scan's normals and sheet density and {shell}, and no patches, fibres or winding model. The other fit gets the pieces besides. The settings are in fit/fit_scroll.py, for processors in fit/fit_cpu.py. Gains are computed before rounding.")
FIGURE_TITLE = 'How to read the figure'
FIGURE = ("**The figure** is the share (%) of hidden sheet area that lands on one winding (within 0.45 of a winding and 6 voxels), on public test sheets that I did not make and that neither a fit nor the last step ever reads (their address and version: packs/test_sheets.json). "
          "It shows whether a sheet stays on one winding. It does not show whether that winding has the right number. It is read through the fit's own map, as the organisers' own program does it, and is not a share of an exported surface.")
RANGES = "The ranges draw blocks of the scroll again. {blocks} On 0191, with 4.7 cm2 of test sheets, the two blocks are far apart: in one the share rises from 0.5 to 11.4, in the other from 43.8 to 60.0."
MISSING = "**Twelve of the thirteen scrolls of the prize list.** PHerc. 0268 is missing: the set of test sheets that this table is read on has none there that lies wholly in the lower two thirds of the scroll, the part I test in, at heights that its centre line covers."
DIRECTION = ("**The turning direction.** The fit has to be told which way the scroll turns (CW or ACW): shown is the direction that the organisers' catalogue gives. For 0125 and 1203 it gives none; the rows of both are fitted as CW, which was settled without these figures. The figures of both directions stand in docs/directions.json. "
             "{directions}")


def directions_text():
    """How far the fits in the two turning directions lie apart, counted from directions.json (one line a window); the direction that the prize table shows must have the figures of that table"""
    D = read('directions.json'); P = {(r['scroll'], r['slices']): r for r in read('prize.json')}
    for r in D: s = P[r['scroll'], r['slices']]; assert all(abs(r[s['turns']][k] - s[k]) < .006 for k in ('without', 'with')), r
    L = [r for r in D if len({r[s].get('computed_on', 'graphics card') for s in ('CW', 'ACW')}) > 1]; two = f" On {and_(list(dict.fromkeys(r['scroll'][7:] for r in L)))} one direction ran on a graphics card and the other on processors." if L else ''
    return f"Both directions were tried in {NUM[len(D)].lower()} windows; with the pieces they differ by at most {max(abs(r['CW']['with'] - r['ACW']['with']) for r in D):.1f} points (docs/directions.json).{two}"


def gallery_title(): return f"All {len(read('rolls.json'))} scrolls"


GALLERY_CREDIT = 'Scans: Vesuvius Challenge - CT Scans of Herculaneum Papyri (Angelotti et al.), CC BY-NC 4.0; pictures: the same licence.'
GREY = 'Grey ground without a line has no piece: its sheets could not be told apart safely, or the surface prediction shows none there, or what was left was too small to keep, or it belongs to the outer rim.'
SIX_ALT = 'One slice each through PHerc. 0175A, 0139, 0306B, 0800, 1447 and 0332: the scan in grey, the pieces as coloured lines'


def six_text(at): return f"One slice through six of the {len(read('rolls.json'))} scrolls. Every coloured line is a piece on one sheet; neighbours as a rule have different colours. " + (f"Grey ground without a line has no piece: [why, and all {len(read('rolls.json'))}]({MORE}#{gallery_title().lower().replace(' ', '-')})." if at == 'readme' else f"{GREY} All {len(read('rolls.json'))} stand further down.")


def gallery(page=False):
    """Every scroll with its slice (scrolls/gallery.json, made by scrolls/make.py), in the order of the table of whole scrolls"""
    G, R = {g['scroll']: g for g in read('scrolls/gallery.json')}, [r for g in groups() for r in g]; assert set(G) == {r['scroll'] for r in R}; C = []
    for r in R:
        n = r['scroll']; g = G[n]; assert abs(g['cm2'] - r['cm2']) < .1, n; lines = [f"{r['cm2']:,.0f} cm2", 'no figure from test sheets' if r['sheets_1_2mm'] is None else f"off at 1-2 mm: {100 * r['sheets_1_2mm']:.1f} %" + ' *' * (r['sheets_set'] == 'larger'), f"slice {g['slice']:,}"]; name = n.replace('PHerc', 'PHerc. ').replace('Paris', 'Paris ')
        C.append(f'<a href="scrolls/{n}.jpg"><img src="scrolls/small/{n}.jpg" loading="lazy" alt="{name}, slice {g["slice"]:,}: the scan in grey, the pieces as coloured lines"></a><p><b>{name}</b><br>' + '<br>'.join(lines) + '</p>' if page else f'[![{name}, slice {g["slice"]:,}](scrolls/small/{n}.jpg)](scrolls/{n}.jpg)<br>**{name}**<br>' + '<br>'.join(lines))
    text = [f"One slice of every scroll, at half the height of its pieces, not chosen by eye. The scan is grey, every coloured line is a piece on one sheet. {GREY} A picture opens in full size.", "Under each: the area of all its pieces, the share of point pairs 1-2 mm apart that have slipped off their sheet (* read on the larger set of public test sheets, in places chosen as clear), and the slice, counted in the volume the pack lies in. The light band in PHerc. MANB is the holder of the scroll, not papyrus.", GALLERY_CREDIT + ' The program is docs/scrolls/make.py.']
    if page: return f'<h2>{gallery_title()}</h2>\n' + '\n'.join(f'<p>{html.escape(t)}</p>' for t in text) + '\n<div class="grid">\n' + '\n'.join(f'<div>{c}</div>' for c in C) + '\n</div>'
    C += [''] * (-len(C) % 4); return '\n\n'.join(text[:2]) + '\n\n' + markdown([' '] * 4, [C[i:i + 4] for i in range(0, len(C), 4)]) + '\n\n' + text[2]


WHOLE_HEAD = ['scroll', 'slices', 'test sheets', 'at least half, without', 'with', 'at least 90 %, without', 'with', 'larger share with the pieces', 'smaller']


def places(L=None):
    """the windows without those that share slices with an earlier one (`overlaps` in prize.json): sums, means and medians count a place once"""
    twice = {(r['scroll'], r['slices']) for r in read('prize.json') if 'overlaps' in r}; return [r for r in (read('prize.json') if L is None else L) if (r['scroll'], r['slices']) not in twice]


def overlap_text(short=False):
    """which windows of the prize table lie partly at the same place, and what that means for the figures over all windows"""
    L = [r for r in read('prize.json') if 'overlaps' in r]; assert len(L) == 1; r, = L; q = next(s for s in read('prize.json') if (s['scroll'], s['slices']) == (r['scroll'], r['overlaps']))
    if short: return f"Two of the {low(len(read('prize.json')))} windows, on {r['scroll'][7:]}, overlap; sums, means and medians over the windows count only the one run first."
    return f"Two of the {low(len(read('prize.json')))} windows overlap: on {r['scroll'][7:]} the slices {r['slices']} hold the slices {q['slices']}. They are two fits, not two places, so sums of sheets, means and medians over the windows count only the one that was run first, {q['slices']}."


def height_text():
    """the window of twice the height"""
    r, = [r for r in read('prize.json') if 'overlaps' in r]; a, b = (int(v.replace(',', '')) for v in r['slices'].split('-')); assert b - a == 2000
    return f"It also rises in one fit over twice the usual height: on {r['scroll'][7:]}, {b - a:,} slices at once, {r['without']:.1f} -> {r['with']:.1f}."


def whole_sums(): W = [r for r in places(read('whole_sheets.json')) if r['sheets']]; return len(W), sum(r['sheets'] for r in W), *(sum(r[k][i] for r in W) for k in ('half', 'ninety') for i in (0, 1)), sum(r['more'] for r in W), sum(r['less'] for r in W)


def whole_turned(): Q = [r for r in places(read('whole_sheets.json')) if r['sheets']]; return sum(r['only_with'] for r in Q), sum(r['only_without'] for r in Q)          # sheets at half or more in one arm only


def whole_text(at):
    """Whole test sheets that a fit keeps on one winding (whole_sheets.json); at: 'line' for the README, 'details' for the paragraph over the table"""
    n, s, a, b, c, d, up, down = whole_sums(); P = read('prize.json'); W = read('whole_sheets.json'); assert [(r['scroll'], r['slices']) for r in W] == [(r['scroll'], r['slices']) for r in P]
    big = max(W, key=lambda r: r['sheets'] or 0); up1, down1 = whole_turned(); assert up1 - down1 == b - a
    if at == 'sheets': return f"Of {s:,} whole test sheets in the {n} windows that don't overlap, {a:,} keep at least half of their area on one winding without the pieces and {b:,} with them: {up1:,} only with, {down1} only without ({big['only_with']} and {big['only_without']} of these on {big['scroll'][7:]})."
    if at == 'line': return (f"The share rises in {rise({k: v.lower() for k, v in NUM.items()})}{by()}; in {low(sum(r['with'] >= 2 * r['without'] for r in P))} of the {low(len(P))} it at least doubles. {height_text()}",
                             f"**Whole test sheets.** {whole_text('sheets')} {big['sheets']} of the sheets lie in the one window on {big['scroll'][7:]}. Without {big['scroll'][7:]}: {a - big['half'][0]} -> {b - big['half'][1]:,} of {s - big['sheets']:,} at half or more, and {c - big['ninety'][0]} -> {d - big['ninety'][1]} at 90 % (every window: {{where}}).")
    other = [r for r, p in zip(W, P) if r['sheets'] and r['computed_on'] != p['computed_on']]
    return (f"How many test sheets have at least half, and how many at least 90 %, of their area on one winding, in every window. {overlap_text()} Together {a} -> {b:,} and {c} -> {d} of {s:,}; {big['sheets']} of these sheets lie in the one window on {big['scroll'][7:]}, which also has 30,000 steps; without it {a - big['half'][0]} -> {b - big['half'][1]:,} and {c - big['ninety'][0]} -> {d - big['ninety'][1]} of {s - big['sheets']:,}. With the pieces {up:,} sheets have a larger share than without, {down} a smaller one. {up1:,} sheets have at least half of their area on one winding only with the pieces, {down1} only without them ({big['only_with']} and {big['only_without']} of these on {big['scroll'][7:]}). "
            + (f"The sheets are counted from the fits of the table; in {low(len(other))} windows ({', '.join(r['scroll'][7:] + ' ' + r['slices'] for r in other)}) the counts of the graphics card were not kept, and those of the same two fits on processors stand here." if other else 'The sheets are counted from the fits of the table.'))


PRESSED_HEAD, PRESSED = ["where a window's test sheets lie", 'voxels a sheet, by the map', 'without the pieces', 'with the pieces', 'gain (95 % range)', 'windows that gain'], dict(closest='closest third', middle='middle third', loosest='loosest third', closest_tenth='closest tenth')


def pressed():
    """The gain by how close the sheets lie (pressed.json); its windows are those of whole_sheets.json that lie at different places, from the same fits"""
    D = read('pressed.json'); W = D['windows']; key = lambda r: (r['scroll'], r['slices'], r['turns'], r['computed_on'], r['sheets']); assert [key(r) for r in W] == [key(r) for r in places(read('whole_sheets.json'))], 'pressed.json is not from the fits of whole_sheets.json: run gain.py and pressed_json.py again'
    for n, p in D['parts'].items(): assert all(abs(sum(r[n][i] for r in W) / len(W) - p[k]) < .06 for i, k in enumerate(('without', 'with'))), n
    return D['parts'], W, D['closest_minus_loosest']


def pressed_rows(): P, W, _ = pressed(); return [[PRESSED[n], f"{p['voxels_a_sheet']:.1f}", f"{p['without']:.1f}", f"{p['with']:.1f}", f"{p['gain']:+.1f} ({p['gain_range'][0]:.1f} to {p['gain_range'][1]:.1f})", f"{sum(r[n][1] > r[n][0] for r in W)} of {len(W)}"] for n, p in P.items()]


def pressed_text(full=False):
    P, W, _ = pressed(); c = P['closest']; assert all(r[n][1] > r[n][0] for r in W for n in PRESSED); words = low(len(W))
    if not full: return f"**Also where the sheets lie closest together** (the closest third of each window's test sheets) the share rises in all {words} places (the overlapping window counted once), from {c['without']:.1f} to {c['with']:.1f} % on average."
    other = [r for r, p in zip(W, places()) if r['computed_on'] != p['computed_on']]
    return (f"**Where the sheets lie close together.** The test sheets of each window, sorted by the organisers' own density map around them (its mean within 100 voxels of the middle of the sheet) and cut into thirds of equal number; the share of their area on one winding, mean over {words} windows at different places. Every window gains in every third. In the closest third {low(sum(r['closest'][1] >= 2 * r['closest'][0] for r in W))} of the {words} at least double. "
            "Closest means the densest part of a window's public test sheets by that map, not places shown to be pressed together, and test sheets may be missing in the worst places. The ranges draw windows, and in them test sheets, again. "
            + (f"As in the table above, {low(len(other))} windows are read on the same two fits on processors. " if other else '') + 'Every window: docs/pressed.json.')


def whole_rows(): return [[r['scroll'], r['slices']] + (['-'] * 7 if not r['sheets'] else [str(v) for v in (r['sheets'], *r['half'], *r['ninety'], r['more'], r['less'])]) for r in read('whole_sheets.json')]


def again_windows(): return list(dict.fromkeys((r['scroll'], r['slices']) for r in read('prize_again.json')))


def again_other_way():
    """The windows whose second start is there only in the turning direction that the prize table does not show"""
    P = {(r['scroll'], r['slices']): r['turns'] for r in read('prize.json')}; A = read('prize_again.json')
    return [w[0][7:] for w in again_windows() if P[w] not in {r['turns'].split(',')[0] for r in A if (r['scroll'], r['slices']) == w}]


def again_text():
    """What stands under the table of second starts (prize_again.json; again_on: the machine of the second start where it was another than that of the first)"""
    A = read('prize_again.json'); W = again_windows(); both = [w for w in W if sum((r['scroll'], r['slices']) == w for r in A) > 1]; other = [r for r in A if 'again_on' in r]; name = lambda w: w[0][7:]; m = lambda k: {'processors': 'processors', 'graphics card': 'a graphics card'}[k]
    how = {(r['first_on'], r['again_on']): [q for q in other if (q['first_on'], q['again_on']) == (r['first_on'], r['again_on'])] for r in other}
    return (f"{NUM[len(W)]} windows were run a second time, with another random start and nothing else changed{' but the kind of machine' if other else ''}; {NUM[len(both)].lower()} of them, on {and_([name(w) for w in both])}, in both turning directions. " + (f"The pair{'s' if len(again_other_way()) > 1 else ''} of {and_(again_other_way())} {'were' if len(again_other_way()) > 1 else 'was'} fitted at both starts in the other turning direction than the one in the table of prize scrolls; the figure shows whether a sheet stays on one winding, not which way a scroll turns. " if again_other_way() else '') + ''.join(f"Of {and_([name((r['scroll'],)) + ' (' + r['slices'] + ')' for r in R])} the first start ran on {m(a)}, the second on {m(b)}. " for (a, b), R in how.items())
            + 'On PHerc. 0800 the fit with the pieces was run a second time too, 30,000 steps: 70.6 at both starts.')


def edge(name):
    """The windows of a table whose two fits ran without the outer shell: a row of it lay on the last slice of the fit's table, 160 slices beyond the window, which switched it off (last slice of the window mod 16 = 8). Rows of the repaired program carry "shell": true"""
    return [r for r in read(name) if int(r['slices'].split('-')[1].replace(',', '')) % 16 == 8 and not r.get('shell')]


def shell_part(where):
    """The outer shell in the sentence on what the baseline has; where: the place that names the windows without it"""
    n = len(edge('prize.json')); return 'the outer shell' + (f" ({low(n)} window{'s were' if n > 1 else ' was'} fitted without it, both fits alike: {where})" if n else '')


def shell_text():
    def names(R): G = {}; [G.setdefault(r['scroll'][7:], []).append(r['slices']) for r in R]; return and_([f'{s} (slices {and_(w)})' for s, w in G.items()])
    P, O = edge('prize.json'), edge('others.json')
    return f"**The outer shell.** In these windows neither of the two fits had it: {names(P)}{', and outside the prize list ' + names(O) if O else ''}. One row of the shell fell on the last slice of the fit's table there and switched it off, without and with the pieces alike. The programs in fit/ are repaired; with --edge-row they give these figures again." if P or O else ''


def rounded_text():
    """Fits that ran in two parts, the second one from a state stored in fewer digits (prize.json, "rounded": the step at which that was)"""
    R = [(r, k, s) for r in read('prize.json') for k, s in r.get('rounded', {}).items()]
    if not R: return ''
    arms, steps = {k for _, k, _ in R}, {s for *_, s in R}; assert len(arms) == len(steps) == 1; G = {}; [G.setdefault(r['scroll'], []).append(r['slices']) for r, *_ in R]; one = len(R) == 1
    return f"**Continued from a rounded state.** {'One fit' if one else NUM[len(R)] + ' fits'} {arms.pop()} the pieces ran in two parts, {'that' if one else 'those'} of {and_([f'{s} (slices {and_(w)})' for s, w in G.items()])}: at step {steps.pop():,} {'it was' if one else 'each was'} continued from a rounded state, in which every fitted number is kept to 1/32,000 of the largest one in its array and the optimiser's running mean starts again from nothing."


def prize_text(at):
    """The paragraphs of the prize table: what is compared for the README and the page; how it is to be read for DETAILS.md, on the page under the heading of the figure"""
    assert {'PHerc' + r['scroll'][7:] for r in read('prize.json')} == PRIZE_SCROLLS - {'PHerc0268'}
    compared = COMPARED.replace('{shell}', shell_part(MORE if at == 'readme' else 'further down')).replace('{second}', MORE if at == 'readme' else 'the next table').replace('{again}', 'all windows but that on 0800' if len(again_windows()) + 1 == len(read('prize.json')) else f'{NUM[len(again_windows())].lower()} windows')
    return {'readme': [f'{compared} {every_closed()} is in the table. Direction is the way the scroll turns; where it comes from: {MORE}.'], 'page': [compared], 'details': ['**The ranges.** ' + RANGES.replace('{blocks}', blocks_text()) + ' Gains are computed before rounding.', started_text(), MISSING, DIRECTION.replace('{directions}', directions_text()), *filter(None, [shell_text(), rounded_text()]), machines_text()]}[at]


def figure_text(at):
    """How the figure is to be read: in short for the README, in full for the page"""
    half = NUM[len(read('unfinished.json')['windows'])]
    if at == 'page': return [f'{FIGURE} A strip that looks smooth when unrolled can still pass from one sheet to the next.'] + prize_text('details')
    return [FIGURE, f'**The ranges** (95 %) draw blocks of the scroll again. {blocks_text(False)}', f'**The windows.** {overlap_text(True)} PHerc. 0268 is missing, because none of its test sheets lies wholly in the part I test in. {half} more windows, where one of the two fits was over when the tables were closed: {MORE}.']


def and_(L): return ' and '.join([', '.join(L[:-1]), L[-1]] if len(L) > 1 else L)


def blocks_text(rough=True):
    """The windows whose test sheets lie in two or three blocks only, the smallest test first; a scroll with more than one window is named with its slices"""
    P = read('prize.json'); small = min(r['cm2'] for r in P); L = sorted((r for r in P if (r.get('blocks') or 9) < 4), key=lambda r: r['cm2'] > small); name = lambda r: r['scroll'][7:] + (' (slices ' + r['slices'] + ')' if sum(q['scroll'] == r['scroll'] for q in P) > 1 else ''); assert L[0]['cm2'] == small
    return f"The test sheets of {and_([name(r) + ' (the smallest test in the table)' * (not i) for i, r in enumerate(L)])} lie in two or three blocks each{', so their ranges are rough' if rough else ''}."


def unfinished_text(prize):
    """The windows of which only one of the two fits was over when the tables were closed (unfinished.json), each with the figure that is there; nothing while there is none"""
    if not os.path.exists(os.path.join(HERE, 'unfinished.json')): return ''
    U = read('unfinished.json'); star = '' if prize else ' *'; L = [f"{r['scroll'][7:]}, slices {r['slices']} ({'with' if r['with'] is not None else 'without'} the pieces {r['with'] if r['with'] is not None else r['without']:.1f}{star})" for r in U['windows'] if ('PHerc' + r['scroll'][7:] in PRIZE_SCROLLS) == prize]
    return f"In {low(len(L))} more {'windows' if len(L) > 1 else 'window'} one of the two fits was over then: {'; '.join(L)}. " if L else ''


def every_closed(): return f"Every window whose two fits were over when the tables were closed ({read('unfinished.json')['closed']})"


def started_text():
    """Which windows of the prize scrolls are in the table, and those of which one of the two fits was over (unfinished.json)"""
    return f"**What is in the table.** {every_closed()}, {low(len(read('prize.json')))} in all. {overlap_text(True)} {unfinished_text(True)}".strip()


def machines_text():
    """How far the same fit on a graphics card and on processors lies apart, counted from machines.json (one line a fit)"""
    M = read('machines.json'); d = [r['processors'] - r['graphics_card'] for r in M]; W = {}; on = [r['computed_on'] for r in read('prize.json')]; both = sum(' / ' in o for o in on); assert set(on) <= {'graphics card', 'processors', 'graphics card / processors', 'processors / graphics card'}
    for r in M: W.setdefault((r['scroll'], r['slices']), {})[r['pieces']] = r
    W = [w for w in W.values() if len(w) == 2]; g = {k: [w['with'][k] - w['without'][k] for w in W] for k in ('graphics_card', 'processors')}; mean = sum(d) / len(d); span = lambda v: f'{int(min(v) + .5)} to {int(max(v) + .5)}'
    return (f"**Two kinds of machine.** The column \"computed on\" says where the two fits of a window ran: {NUM[on.count('graphics card')].lower()} windows on graphics cards{', ' if both else ' and '}{NUM[on.count('processors')].lower()} on ordinary processors{' and ' + NUM[both].lower() + ' on one of each, the fit without the pieces on the one named first' if both else ''}. {NUM.get(len(d), len(d))} fits were run on both kinds, with the same settings and the same start: "
            f"on processors their figures lie between {-min(d):.1f} points lower and {max(d):.1f} points higher than on the card, {abs(mean):.1f} {'higher' if mean > 0 else 'lower'} in the mean.{' A window computed on one of each carries that difference in its gain.' if both else ''} {NUM.get(len(W), len(W))} windows are whole on both: there the pieces add {span(g['graphics_card'])} points on cards and {span(g['processors'])} on processors. Every pair stands in docs/machines.json.")


CHART_TITLE = "Hidden sheet area that the organisers' spiral fit lays on one winding, in %"
CHART_NOTE = 'Same fit, same settings; only the pieces differ. 10,000 steps, PHerc. 0800 30,000. Public test sheets that I did not make.'
ROLL_HEAD = ['scroll', 'joined pieces', 'patches', 'cm2 without the outer rim', 'sheets: off at 1-2 mm (95 % range)', 'sheets: off at 3-4 mm (95 % range)', 'sheets read', 'strips: off at 1 mm', 'strips: off at 5 mm', 'strips: off at 10 mm', 'volume the pack lies in (> new volume it can be carried to)']

RECUT_HEAD = ['scroll', 'versions of numba, numpy, scipy', 'patches: now / pack', 'cm2: now / pack', 'share of the pack found again', 'share of the recut on the pack', 'time', 'machine']


BOLD, CODE = re.compile(r'\*\*(.+?)\*\*'), re.compile('`(.+?)`')


def read(name):
    with open(os.path.join(HERE, name), encoding='utf-8') as f: return json.load(f)


def result_rows():
    n = lambda v: '-' if v is None else v if isinstance(v, str) else f'{v:.1f}'
    return [[r['scroll'], r['test'], r['measure'], n(r['without']), n(r['with']), r.get('gain', '-')] for r in read('results.json')]


WINDINGS_TITLE = 'Windings, unrolled'
WINDINGS_TEXT = ("One winding a scroll, from a window whose two fits have finished and whose fitted surface I have and passes the cut below; where more than one window of a scroll does, from the one with the most test area. Always the middle one by number, not chosen by eye, from the fit with the pieces, in three rows, with the scan's own texture. "
                 "The cut: every grid square with a side longer than three times the grid's step is taken out, because the fitted surface was torn there. White places are these, and the uneven ends of the window. Windows of which it would take more than a quarter give their figures and no surface. The surfaces of PHerc. 0125, slices 4,500-5,500, and PHerc. 0139 are given without a picture: I left these out after my own check against the data terms. The address of the surfaces stands beside that of the pieces. "
                 "The share in each caption is that of the fit in the picture, measured before the cut. It is measured on the test sheets and cannot be read off a picture.")
WINDINGS = [(f'winding_{n}.jpg', f'PHerc. {n}, winding {w}', f"PHerc. {n}, slices {z}: winding {w} of 10 to {last}, {size} mm. The cut takes {cut} % of this window's surface. Share: {share} %{more}.") for n, z, w, last, size, cut, share, more in (      # one entry a picture
    ('1447', '5,000-7,000', 62, 115, '65 x 18', 9, 69.1, ', one fit, 2,000 slices'),
    ('0211', '4,500-5,500', 82, 154, '73 x 10', 8, 61.7, ''),
    ('0257', '10,500-11,500', 76, 142, '77 x 10', 10, 43.3, ''),
    ('0332', '3,500-4,500', 34, 58, '48 x 10', 0.3, 90.3, ' *, on 3.7 cm2 of test sheets; this scroll is not on the prize list, and the * is explained under its table above, with a second reading of this fit that is lower, 57.0 %'),
    ('0358', '3,500-4,500', 105, 200, '86 x 10', 5, 48.7, ''),
    ('0800', '11,000-12,500', 85, 160, '95 x 14', 9, 70.6, ''),
    ('0813', '6,000-7,000', 97, 185, '79 x 10', 19, 26.5, '; this is the fit run on processors, the table above has the one from the card, 24.0 %'),
    ('0826', '11,500-12,500', 60, 110, '59 x 10', 23, '35.0', '; this is the fit run on processors, the table above has the one from the card, 31.8 %'),
    ('1203', '12,000-13,000', 67, 124, '76 x 10', 1, 53.5, ''),
    ('1218', '14,500-15,500', 70, 131, '54 x 9', 13, 56.6, '; this is the fit run on processors, the table above has the one from the card, 57.8 %'),
    ('1545', '8,500-9,500', 78, 146, '65 x 10', 11, 52.9, '; this is the fit run on processors, the table above has the one from the card, 53.9 %'),
    ('MANB', '7,000-8,000', 35, 60, '56 x 9', 13, 58.5, ' *; this scroll is not on the prize list, and the * is explained under its table above'))]


def windings(at):
    """(heading, text, pictures): the README has the picture of the window with the most test area, DETAILS.md the others, the page all"""
    A = {f"{r['scroll']}, slices {r['slices']}:": r['cm2'] for f in ('prize.json', 'others.json') for r in read(f)}; first = max(WINDINGS, key=lambda w: A[w[2].split(':')[0] + ':']); rest = [w for w in WINDINGS if w != first]; name = first[2].split(',')[0]
    if at == 'readme': return 'One winding, unrolled', f"The middle winding by number, not chosen by eye, from the fit with the pieces, in three rows. White: torn there and cut out, or the window ends. The share is that of the fit before the cut. {NUM[len(rest)]} more, one a scroll: {MORE}.", [first]
    if at == 'page': return WINDINGS_TITLE, WINDINGS_TEXT, WINDINGS
    return WINDINGS_TITLE, f"{WINDINGS_TEXT} The picture of {name} stands above.", [(f, a, c.replace('the table above', 'the table of prize scrolls')) for f, a, c in rest]


WINDINGS_CREDIT = 'The bar is 5 mm. Scans: Vesuvius Challenge - CT Scans of Herculaneum Papyri (Angelotti et al.), CC BY-NC 4.0; unrolled by me with the fit named above.'
PRIZE_TITLE = f"What the pieces add in a bare fit, on {NUM[len({r['scroll'] for r in read('prize.json')})].lower()} prize scrolls"


def prize_rows():
    return [[r['scroll'], r['slices'], r['turns'], f"{r['steps']:,}", r['computed_on'], f"{r['without']:.1f}", f"{r['with']:.1f}", f"+{r['gain']:.1f} ({r['gain_range'][0]:.1f} to {r['gain_range'][1]:.1f})", f"{r['sheets']:,} ({r['cm2']:.1f})"] for r in read('prize.json')]


def again_rows():
    return [[r['scroll'], r['slices'], r['turns'], *(f'{v:.1f}' for v in r['first'] + r['again']), f"+{r['gain']:.1f} ({r['gain_range'][0]:.1f} to {r['gain_range'][1]:.1f})"] for r in read('prize_again.json')]


SHORT_OTHER_HEAD = ['scroll', 'judged by', 'windows', 'without the pieces', 'with them', 'gain (95 % range)']


def others_short():
    """The README's small table of the scrolls outside the prize list, with the organisers' own lines and fibres; every window stands in DETAILS.md"""
    O = read('others.json'); G = {}; assert all(r['gain'] > 0 for r in O); LN = read('lines.json'); F, = read('fibres.json'); FH, FU, FA = (F[k]['half'] for k in ('all', 'up', 'along'))
    for r in O: G.setdefault(r['scroll'], []).append(r)
    lev = lambda L, k, s='': f'{L[0][k]:{s}.1f}' if len(L) == 1 else f'{min(r[k] for r in L):{s}.0f} to {max(r[k] for r in L):{s}.0f}'; span = lambda d: f"{d['gain']:+.1f} ({d['gain_range'][0]:.1f} to {d['gain_range'][1]:.1f})"; area = lambda L: f", {L[0]['cm2']:.1f} cm2" if max(r['cm2'] for r in L) < 10 else ''
    rows = [[n, ('the test sheets of the table above' if L[0]['test_sheets'] == 'older' else 'a later set of public test sheets') + area(L), str(len(L)), lev(L, 'without'), lev(L, 'with'), span(L[0]) if len(L) == 1 else lev(L, 'gain', '+')] for n, L in G.items()]
    rows += [[L['scroll'], f"the organisers' own hand-traced lines ({L['lines']})", '1', f"{L['half']['without']:.1f}", f"{L['half']['with']:.1f}", span(L['half'])] for L in LN] + [[F['scroll'], f"the organisers' own hand-traced fibres ({F['pieces']} pieces)", '1', f"{FH['without']:.1f}", f"{FH['with']:.1f}", span(FH)]]; rows.sort(key=lambda r: r[0]); new = [n[7:] for n, L in G.items() if L[0]['test_sheets'] == 'larger']; lines = ', '.join(f"{max(L['lines_by_sheet'])} and {min(L['lines_by_sheet'])} lines" + (f" in slices {L['slices']}" if len(LN) > 1 else '') for L in LN)
    return (f"**Outside the prize list** the share (%) rises too, in every window there whose two fits have finished:\n\n{markdown(SHORT_OTHER_HEAD, rows)}\n\nThe later set was read in places chosen as clear, so {and_(new)} do not compare with the table of prize scrolls. On lines and fibres the figure is the share of points within half a winding of the middle value; no fit of mine was given either. "
            f"The lines on 0332 run through about three turns each and are cuts of two traced sheets ({lines}). On 0139 most of the gain is on fibres that run up the scroll ({FU['gain']:+.1f}); along the turns it is {span(FA)}. Every window: {MORE}.")


def second_lines(L):
    """One more window read on the organisers' hand-traced lines, in the words of the first"""
    H, Q, S, T = L['half'], L['quarter'], L['half_by_sheet'], L['quarter_by_sheet']; a, b = L['lines_by_sheet']; rng = lambda d: f"{d['gain_range'][0]:.1f} to {d['gain_range'][1]:.1f}"; cut, read_, off = L['torn_squares_taken_out_percent'], L['read_percent'], L['over_3_windings_not_scored']; assert a + b == L['lines'] and L['scroll'] == read('lines.json')[0]['scroll'] and all(abs(d['with'] - d['without'] - d['gain']) < .11 for d in (H, Q, *S, *T))
    by = lambda k: f"{S[k]['without']:.1f} -> {S[k]['with']:.1f} % ({S[k]['gain']:+.1f}) within half a winding and {T[k]['without']:.1f} -> {T[k]['with']:.1f} % ({T[k]['gain']:+.1f}) within a quarter"
    return (f"A second window of {L['scroll'][7:]}, slices {L['slices']}, read in the same way: {L['lines']} lines ({a} of one traced sheet, {b} of the other), {L['points']:,} points. Without -> with the pieces: {H['without']:.1f} -> {H['with']:.1f} % within half a winding, {H['gain']:+.1f} (95 % range {rng(H)}), and {Q['without']:.1f} -> {Q['with']:.1f} % within a quarter, {Q['gain']:+.1f} ({rng(Q)}). The gains of the single stretches of {L['stretch_slices']} slices within half a winding are {', '.join(f'{x:+.1f}' for x in H['gain_by_stretch'])}. "
            f"The {a} lines of the one sheet: {by(0)}; the {b} of the other: {by(1)}. The cut takes {cut['without']:.1f} and {cut['with']:.1f} % of the surfaces; {read_['without']:.1f} and {read_['with']:.1f} % of the points could be read; {off['without']:,} and {off['with']:,} points are more than three windings off and left out.")


def lines_text(at):
    """The window on 0332 read on the organisers' own hand-traced lines, from lines.json: 'readme' in short, else in full"""
    A = read('lines.json'); L, more = A[0], A[1:]; H, Q, S, T = L['half'], L['quarter'], L['half_by_sheet'], L['quarter_by_sheet']; few, many = L['lines_by_sheet']; O = next(r for r in read('others.json') if (r['scroll'], r['slices'], r['turns'], r['computed_on']) == (L['scroll'], L['slices'], L['turns'], L['computed_on'])); assert few + many == L['lines'] and H['gain'] > 0 and all(abs(d['with'] - d['without'] - d['gain']) < .11 for d in (H, Q, *S, *T)) and H['with'] < O['with']
    which = f"{L['lines']} lines, {many} of them cuts of one traced sheet and {low(few)} of another"; rng = lambda d: f"{d['gain_range'][0]:.1f} to {d['gain_range'][1]:.1f}"; why = "The lines run through about three turns each, so they also catch slips from turn to turn that small sheets do not show"
    if at == 'readme': return f"On {L['scroll'][7:]} I also read both fits on the organisers' own hand-traced lines ({which}), which no fit of mine was given: the share of their points within half a winding of the line's middle value rises from {H['without']:.1f} to {H['with']:.1f} %, +{H['gain']:.1f} points ({rng(H)}), in the same window. The lines run through about three turns each, and the figures are lower than those on the test sheets." + ''.join(f" In a second window, slices {M['slices']}, on {M['lines']} lines: {M['half']['without']:.1f} -> {M['half']['with']:.1f} %, {M['half']['gain']:+.1f} points ({rng(M['half'])})." for M in more)
    st = L['stretch_slices']; read_, off, cut = L['read_percent'], L['over_3_windings_not_scored'], L['torn_squares_taken_out_percent']; by = lambda k: f"{S[k]['without']:.1f} to {S[k]['with']:.1f} % ({S[k]['gain']:+.1f}) within half a winding and from {T[k]['without']:.1f} to {T[k]['with']:.1f} % ({T[k]['gain']:+.1f}) within a quarter"
    return (f"**{L['scroll']} on the organisers' own hand-traced lines.** The same two fits, slices {L['slices']}, read a second way: on the lines that the organisers cut from sheets they had traced by hand ({which}; {L['points']:,} points, every 8th). They measure how well a fit follows its sheet: every point's winding, less the turns the line has run through, should be the same all along the line. The figure is the share of points within half a winding, or a quarter, of the line's middle value. No fit of mine was given these lines, and the pieces were cut without them. "
            f"Without -> with the pieces: {H['without']:.1f} -> {H['with']:.1f} % within half a winding, +{H['gain']:.1f} (95 % range {rng(H)}), and {Q['without']:.1f} -> {Q['with']:.1f} % within a quarter, +{Q['gain']:.1f} ({rng(Q)}). The range draws the {low(len(H['gain_by_stretch']))} stretches of {st} slices again; their single gains within half a winding are {', '.join(f'{x:.1f}' for x in H['gain_by_stretch'])}. "
            f"This is nearly one traced sheet: its {many} lines go from {by(1)}, the {low(few)} lines of the other, at the lower end of the window, from {by(0)}. {why}, and the share is lower than the {O['with']:.1f} % * on test sheets in the same window. "
            f"Read on the fitted surfaces after the cut described below, which takes {cut['without']:.1f} % of the one without the pieces and {cut['with']:.1f} % of the one with them; {read_['without']:.1f} and {read_['with']:.1f} % of the points could be read. Points more than three windings off are left out, as in the organisers' measure: {off['without']:,} without the pieces and {off['with']:,} with them, which favours the fit without. The lines are on the organisers' server under their terms ({L['source']}); here are only the scores (docs/lines.json). `python fit/read_lines.py WINDINGS.zip --z 3500` fetches them from there and reads any fit of this window again, in a minute.") + ''.join('\n\n' + second_lines(M) for M in more)


def fibres_text(at):
    """The window on 0139 read along the organisers' own hand-traced fibres, from fibres.json: 'readme' in one sentence, else in full"""
    F, = read('fibres.json'); assert all(abs(F[k][m]['with'] - F[k][m]['without'] - F[k][m]['gain']) < .11 and F[k][m]['gain_range'][0] > 0 for k in ('all', 'along', 'up') for m in ('half', 'quarter')) and F['pieces'] == F['pieces_along'] + F['pieces_up'] and any((r['scroll'], r['slices'], r['turns'], r['computed_on']) == (F['scroll'], F['slices'], F['turns'], F['computed_on']) for r in read('others.json'))
    A, L, U = (F[k] for k in ('all', 'along', 'up')); rng = lambda d: f"{d['gain_range'][0]:.1f} to {d['gain_range'][1]:.1f}"; one = lambda d: f"{d['without']:.1f} -> {d['with']:.1f} %, +{d['gain']:.1f} ({rng(d)})"
    if at == 'readme': return f"On {F['scroll'][7:]}, along the organisers' hand-traced fibres ({F['pieces']} pieces), it is {one(A['half'])}, most of it on fibres that run up the scroll (+{U['half']['gain']:.1f}); along the turns +{L['half']['gain']:.1f} ({rng(L['half'])})."
    T, c, d, o = F['turned_by_90_degrees'], F['torn_squares_taken_out_percent'], F['read_percent'], F['over_3_windings_not_scored']; line = lambda k: f"{one(k['half'])} within half a winding, {one(k['quarter'])} within a quarter"
    return (f"**{F['scroll']} along the organisers' own hand-traced fibres.** The two fits of the row above, slices {F['slices']}, read in the same way along the fibres that the organisers' team traced by hand: {F['pieces']} pieces of 5 mm and more, from {F['fibres']} fibres, {F['metres']:.1f} m together, a point every {F['um_between_points']} um ({F['points']:,}). {F['pieces_up']} of them run up the scroll, {F['pieces_along']} along the turns. No fit of mine was given these fibres. Without -> with the pieces, with the 95 % range of the gain (cubes of 5 mm drawn again, {F['cubes']} of them): "
            f"all fibres {line(A)}; up the scroll {line(U)}; along the turns {line(L)}. {d['without']:.1f} and {d['with']:.1f} % of the points could be read. Points more than three windings off are left out: {o['without']:,} without the pieces and {o['with']:,} with them, which favours the fit without. The cut takes {c['without']:.1f} and {c['with']:.1f} % of the two surfaces. "
            f"As a control I turned the fibres along the turns by 90 degrees about the centre line and read them on the fit with the pieces: {T['turned']:.1f} % instead of {T['true']:.1f} % (mean over the pieces), {T['true'] - T['turned']:.1f} points lower. The frame of the coordinates, checked by the distance of the fibres to the pieces, is right. "
            f"The fibres are in the organisers' open store ({F['source']}); here are only the scores (docs/fibres.json).")


def others(at):
    """Windows of scrolls that are not on the prize list: heading, rows and text, or nothing while others.json is empty"""
    O = read('others.json'); n = len({r['scroll'] for r in O}); out = len(groups()[1])
    small = ''.join(f"The test area of the window on {r['scroll'][7:]} is small: {r['sheets']} sheets, {r['cm2']:.1f} cm2 together, so its figures are rough. " for r in O if r['cm2'] < 10)
    return O and (f"{NUM.get(n, 'One')} {'scroll' if n == 1 else 'scrolls'} outside the prize list", OTHER_HEAD,
                  [[r['scroll'], r['slices'], r['turns'], f"{r['steps']:,}", *(f"{r[k]:.1f}{' *' if r['test_sheets'] == 'larger' else ''} ({r[k + '_range'][0]:.1f} to {r[k + '_range'][1]:.1f})" for k in ('without', 'with')), f"+{r['gain']:.1f} ({r['gain_range'][0]:.1f} to {r['gain_range'][1]:.1f})", f"{r['sheets']:,} ({r['cm2']:.1f})"] for r in O],
                  f"The same fit with the same settings, on ordinary processors, on {NUM.get(n, 'One').lower()} of the {out} scrolls that are not on the prize list. Every window there whose two fits have finished is in this table or, read along hand-traced lines, in the text below it. {small}{unfinished_text(False)}Figures with a * are read on "
                  f"{'a' if at == 'readme' else 'the'} later, larger set of public test sheets{'' if at == 'readme' else ', which the rows marked * in the table of whole scrolls use too'}. Its maker chose places where several fibres are clearly visible, so these figures hold for such places, and they do not compare with the table {'above' if at == 'page' else 'of prize scrolls'}. Slices are counted in the scan at a quarter of its size."
                  + (" 0139 has enough sheets of the older set, the one that the prize scrolls are read on, and is read on it. Its normals belong to another scan (2.4 um) than its pieces and test sheets (9.36 um): the fit runs in the frame of the 2.4 um scan at a quarter of its size, and pieces and test sheets are both carried there with the organisers' published registration." if any(r['test_sheets'] == 'older' for r in O) else '') + ('' if at == 'readme' else (' ' if at == 'page' else '\n\n') + lines_text(at) + (' ' if at == 'page' else '\n\n') + fibres_text(at)))


MODEL_TITLE = "One window with the organisers' winding model"
MODEL_HEAD = ['what the fit gets', 'share (%)', 'minus the model alone (95 % range)']


def model_text():
    """The window fitted with the counts of the organisers' winding surface model (winding_model.json), beside the two fits of the same window without it (machines.json, prize.json)"""
    J = read('winding_model.json'); W, P, M = J['model_alone'], J['model_and_pieces'], J['model_and_mirrored_pieces']; key = lambda r: (r['scroll'], r['slices']) == (J['scroll'], J['slices']); c = {r['pieces']: r['processors'] for r in read('machines.json') if key(r)}; t = next(r for r in read('prize.json') if key(r))
    assert J['computed_on'] == 'processors' and t['computed_on'] == 'graphics card' and t['turns'] == J['turns'] and t['sheets'] == J['sheets'] and J['pieces_gain_range_sheets'][0] > 0 > J['mirrored_gain'] and P['share'] < c['with']
    a, b = J['pieces_gain_range_sheets']; ma, mb = J['mirrored_gain_range_sheets']; ba, bb = J['pieces_gain_range_blocks']
    rows = [['winding model', f"{W['share']:.1f}", ''], ['winding model and the pieces', f"{P['share']:.1f}", f"{J['pieces_gain']:+.1f} ({a} to {b})"], ['winding model and the pieces mirrored (control)', f"{M['share']:.1f}", f"{J['mirrored_gain']:+.1f} ({ma} to {mb})"], ['for comparison, no winding model: without the pieces', f"{c['without']:.1f}", ''], ['for comparison, no winding model: with the pieces', f"{c['with']:.1f}", '']]
    assert c['without'] < W['share'] < c['with']; return rows, [f"In this window the model raises the fit without pieces from {c['without']:.1f} to {W['share']:.1f} %; with the model the pieces add {J['pieces_gain']:.1f} points, and the fit with pieces and without the model is the higher one ({c['with']:.1f}). {J['scroll']}, slices {J['slices']}, {J['turns']}, {J['steps']:,} steps, one random start, the settings and the {J['sheets']} test sheets ({J['cm2']:.1f} cm2) of the table of prize scrolls. All five fits ran on ordinary processors. The table of prize scrolls has this window from a graphics card, {t['without']:.1f} and {t['with']:.1f}. So in the same window the model alone gives {W['share']:.1f}, the pieces alone {c['with']:.1f}, model and pieces together {P['share']:.1f}. The model went in with villa's own settings, but with {J['pairs_a_step'][0]:,} pairs a step of each of its two kinds in place of villa's {J['pairs_a_step'][1]:,}. This is one window.",
                  f"The winding surface model v3 is the organisers' ({J['model']}). I ran it with their code and read the sheets along rays by their rule; my own part is the choice of the rays. {J['cubes_read_pct']} % of the cubes of the window were read, spread at random: {J['rays']:,} rays, {J['crossings']:,} sheet crossings. The fit takes these counts in place of the density map. The control has the same pieces, mirrored left to right through the centre line. "
                  f"The range here draws whole test sheets again; drawn in blocks of the scroll, as in the table of prize scrolls, it is {ba} to {bb}. At least half of their area on one winding have {W['at_least_half']} of the {J['sheets']} test sheets with the model alone, {P['at_least_half']} with the pieces besides and {M['at_least_half']} with the mirrored ones. Every figure: docs/winding_model.json."]


PRIZE_SCROLLS = {'PHerc' + n for n in '0125 0191 0211 0257 0268 0358 0800 0813 0826 1203 1218 1447 1545'.split()}          # the 13 scrolls of the organisers' list for the unrolling prizes


def groups():
    """The scrolls of the prize list, and all others"""
    R = read('rolls.json'); a, b = [[r for r in R if (r['scroll'] in PRIZE_SCROLLS) == k] for k in (True, False)]; assert len(a) == len(PRIZE_SCROLLS)
    return a, b


def frames():
    with open(os.path.join(HERE, '..', 'packs', 'frames.json'), encoding='utf-8') as f: return json.load(f)


FRAMES_TITLE = 'Old and new volumes'


NEW_HEAD = ['scroll', 'patches drawn', 'read in both volumes', 'alike at the carried places', 'alike at the old numbers', 'lowest at a carried place', 'best fit lies away, um', 'within two voxels', 'nothing there in the new volume', 'points left out of the new pack']


def new_packs():
    """the packs that lie ready in the new volumes: scroll -> its entry in packs/packs.json"""
    with open(os.path.join(HERE, '..', 'packs', 'packs.json'), encoding='utf-8') as f: return {r['scroll']: r for r in json.load(f)['packs_in_new_volumes']['files']}


def new_rows(): S = new_packs(); return [[r['scroll'], str(r['drawn']), str(r['patches']), f"{r['alike_carried']:.2f}", f"{r['alike_old_numbers']:.2f}", f"{r['least_alike_carried']:.2f}", f"{r['shift_um_median']:.0f}", f"{r['within_2_voxels']:.4g} %", str(r['empty_in_the_new_volume']), f"{S[r['scroll']]['points_left_out']:,}" if r['scroll'] in S else 'not in the set'] for r in read('new_volumes.json')]


def new_span(k): v = [r[k] for r in read('new_volumes.json')]; return f'{min(v):.2f} to {max(v):.2f}'


def new_text():
    """What packs/check_new_volumes.py read in both volumes (new_volumes.json)"""
    N = read('new_volumes.json'); assert {r['scroll'] for r in N} == {r['scroll'] for r in frames()['packs'] if r['new_volume']}; n, few = [r['patches'] for r in N], [f"{r['scroll'][5:]} {r['within_2_voxels']:.1f} %" for r in N if r['within_2_voxels'] < 99.95]
    none, small, S = sum(r['empty_in_the_new_volume'] for r in N), sum(r['too_few_points'] for r in N), new_packs(); out = [r for r in N if r['scroll'] not in S]; assert not any(r['empty_in_the_old_volume'] for r in N) and all((r['within_2_voxels'] >= 95) == (r['scroll'] in S) for r in N) and sum(r['drawn'] for r in N) == sum(n) + none + small
    gone = ' '.join(f"The pack of {r['scroll'][5:]} has {r['within_2_voxels']:.1f} % and is not in it." for r in out)
    return (f"**Do carried pieces lie on the same papyrus?** `packs/check_new_volumes.py` asks the scan itself. It drew {sum(r['drawn'] for r in N):,} patches by lot from the whole files, {min(r['drawn'] for r in N)} to {max(r['drawn'] for r in N)} a scroll (over 0.03 cm2, none that reaches into the highest third), and could compare {sum(n):,} of them. At {none} the new volume shows nothing, because it is cut out along another mask{f', and {small} had too few points' if small else ''}; these are in no other figure. At each it reads the brightness along the normal in the old volume and in the new one, and correlates the two lines within 150 um of the sheet. "
            f"The middle value of a scroll is {new_span('alike_carried')} at the carried places and {new_span('alike_old_numbers')} at the old numbers taken as they are (for 0009B in the same millimetres). The place where the new line fits best lies within two voxels of the carried one on all patches of {low(len(N) - len(few))} scrolls; on the others: {and_(few)}. "
            f"**Packs in the new volumes.** In the set are the packs of which at least 95 % of these patches lie within two voxels: {NUM[len(S)].lower()}. {gone} "
            f"A point that would fall outside of the new volume is left out of the new pack; these are {sum(r['points_left_out'] for r in S.values()):,} of {sum(r['points'] for r in S.values()) / 1e6:.0f} million. The maps are not mine (MIT licence; the address is in packs/frames.json). This says that a piece keeps its place, not that it was right in the old volume.")


def frames_text(short=False):
    """Which volume a pack lies in, and how it gets into a new one: counted from packs/frames.json; short: three sentences"""
    F = frames(); P = F['packs']; M = [r for r in P if r['new_volume']]; away = [r['median_without_map'] for r in M if not r['level']]; e = [r['error_median'] for r in M]; own = [r['scroll'][5:] for r in M if r['level']]; assert {r['grade'] for r in M} == {'A'}
    if short: return (f"**In the new volumes** of 23 December 2026, which the organisers have for {len(M)} of these {len(P)} scrolls: `python packs/carry.py pieces/PHerc1218.parquet --out carried` writes a pack in the frame of the new volume. How, and how I checked it: [docs/DETAILS.md](docs/DETAILS.md#old-and-new-volumes). "
                      f"All fits and error rates here are measured in the old volumes.")
    return (f"**Which volume.** A pack lies in one volume of the organisers. The last column of the table of whole scrolls names it, and so does the file's own head. {NUM[sum(r['level'] == 2 for r in P)]} packs were cut on a finer scan, of 2.4 um, and count every 4th voxel of it. "
            f"On 23 December 2026 the organisers published new reconstructions of {len(M)} of these {len(P)} scrolls. There the same numbers are {min(away):.0f} to {max(away):.0f} voxels beside the right place (the middle value of each scroll; for {' and '.join(own)}, cut on the finer scan, the voxel size differs too). "
            "`python packs/carry.py pieces/PHerc0009B.parquet --out carried` writes a pack in the frame of the new volume. "
            f"It uses publicly available maps, which I did not make (MIT licence, its text is packs/maps.LICENSE; address and commit are in packs/frames.json). There is one from exactly the volume of each of these {len(M)} packs. By their own check, on places left out of the fit, their middle error is {min(e):.2f} to {max(e):.2f} voxel. "
            "All fits and error rates here are measured in the old volumes.")


def roll_rows():
    """The table of all scrolls in two groups, each with its sum; the rates of a sum are averaged by area over the scrolls that have one"""
    pc = lambda r, k: f'{100 * r[k] + 1e-9:.1f} %' if r[k] is not None else '-'
    wide = {r['scroll']: r for r in reach()[0]}; far = lambda r, k: f"; {wide[r['scroll']]['off_' + k]:.1f} % when looked for up to {read('reach.json')['voxels']} voxels away" if r['scroll'] in wide else ''
    sh = lambda r, k: r.get('note_' + k) or pc(r, 'sheets_' + k) + ('' if not r.get('range_' + k) else ' ({:.1f} to {:.1f})'.format(*(v + 1e-9 for v in r['range_' + k]))) + far(r, k)
    read_on = lambda r: '-' if not r['sheets_set'] else 'older set' if r['sheets_set'] == 'older' else f"{r['sheets_read']:,} *"
    V = {r['scroll']: r for r in frames()['packs']}; volume = lambda r: r['volume'] + (', every 4th voxel' if r['level'] else '') + (f" > {r['new_volume']}" if r['new_volume'] else '')
    row = lambda r: [r['scroll'], f"{r['joined_pieces']:,}", f"{r['patches']:,}", f"{round(r['cm2']):,}", sh(r, '1_2mm'), sh(r, '3_4mm'), read_on(r), pc(r, 'off_1mm'), pc(r, 'off_5mm'), pc(r, 'off_10mm'), volume(V[r['scroll']])]
    def total(name, R):
        n, _, a, m, b = average(R)
        return [f'**{len(R)} {name}**'] + [f'{sum(r[k] for r in R):,}' for k in ('joined_pieces', 'patches')] + [f'{round(sum(r["cm2"] for r in R)):,}', f'{a:.1f} % ({n} scrolls)', f'{b:.1f} % ({m} scrolls)'] + [''] * 5
    P, O = groups()
    return [row(r) for r in P] + [total('scrolls of the prize list, together', P)] + [row(r) for r in O] + [total('other scrolls, together', O), total('scrolls', P + O)]


def average(R=None):
    """The error on the test sheets averaged by area, over the scrolls that have a figure: (scrolls, their cm2, off at 1-2 mm, scrolls at 3-4 mm, off at 3-4 mm)"""
    R = R or read('rolls.json'); A, B = [[r for r in R if r['sheets_' + k] is not None] for k in ('1_2mm', '3_4mm')]; mean = lambda S, k: 100 * sum(r['cm2'] * r['sheets_' + k] for r in S) / sum(r['cm2'] for r in S)
    return len(A), round(sum(r['cm2'] for r in A)), mean(A, '1_2mm'), len(B), mean(B, '3_4mm')


def average_text(short=False):
    n, cm2, a, m, b = average(); R = read('rolls.json'); old = sum(r['sheets_set'] == 'older' for r in R)
    if short: return f'Averaged by area, {a:.1f} % of the point pairs 1-2 mm apart are off (on {n} scrolls), and {b:.1f} % of those 3-4 mm apart (on {m}). Every scroll with its figures: {MORE}.'
    return (f'Averaged by area over the {n} scrolls that public test sheets reach ({cm2:,} of {round(sum(r["cm2"] for r in R)):,} cm2), {a:.1f} % of the point pairs 1-2 mm apart are off, and {b:.1f} % of those 3-4 mm apart '
            f'({m} scrolls).' + (f' The average mixes two sets of test sheets: {old} rows, marked "older set", come from the first one, the {n - old} rows marked * from a later, larger one. {sum(r["sheets_set"] == "older" for r in groups()[0])} of the {old} older rows stand in the group of the prize list, so the two sums don\'t say which group of scrolls is easier.'))


def reach():
    """reach.json -> the scrolls whose rate changes by more than 0.2 points when a piece that has left its sheet is looked for farther out; the most that this adds on any other; the two averages by area"""
    D, R = read('reach.json')['scrolls'], {r['scroll']: r for r in read('rolls.json')}; K = ('1_2mm', '3_4mm'); up = [r for r in D if max(r['of_it_beyond_' + k] for k in K) > .2]; rest = max(r['of_it_beyond_' + k] for r in D if r not in up for k in K)
    mean = lambda k: (lambda S: sum(R[r['scroll']]['cm2'] * r['off_' + k] for r in S) / sum(R[r['scroll']]['cm2'] for r in S))([r for r in D if R[r['scroll']]['sheets_' + k] is not None]); assert {r['scroll'] for r in D} == {n for n, r in R.items() if r['sheets_set']}
    return up, rest, [mean(k) for k in K]


def reach_text():
    D, R = read('reach.json'), {r['scroll']: r for r in read('rolls.json')}; (r,), rest, (a, b) = reach(); n = r['scroll']; old = lambda k: f"{100 * R[n]['sheets_' + k]:.1f}"
    return (f"Looked for up to {D['voxels']} voxels from the sheet instead of {D['instead_of']} (`--reach {D['voxels']}`), the two averages are {a:.1f} % and {b:.1f} %. On PHerc. {n[5:]} the rates then rise from {old('1_2mm')} to {r['off_1_2mm']:.1f} % and from {old('3_4mm')} to {r['off_3_4mm']:.1f} %; "
            f"on every other scroll the slips farther out add at most {math.ceil(100 * rest) / 100:.2f} points.")


def patches_text(short=False):
    H = read('hand_checked.json'); r = lambda k: '{} to {}'.format(*H[k])
    if short: return f"Against {H['patches']} of the organisers' own hand-checked patches on Scroll 1, in {H['places']} places drawn by lot, {H['off_1_2mm']} % ({r('range_1_2mm')}) and {H['off_3_4mm']} % ({r('range_3_4mm')}) are off; what these patches are: {MORE}."
    return (f"On Scroll 1 I also read the pieces against {H['patches']} of the organisers' own hand-checked patches, all in {H['places']} places drawn by lot before I read them: {H['off_1_2mm']} % (90 % range {r('range_1_2mm')}) of the point pairs 1-2 mm apart are off, "
        f"and {H['off_3_4mm']} % ({r('range_3_4mm')}) of those 3-4 mm apart; at 3-4 mm {H['patches_with_a_wrong_pair_3_4mm']} patches hold a wrong answer. These patches were made after the surface map I cut from; most were grown by a program and then checked by a person.")


def sizes_text(short=False):
    Z = read('sizes.json')
    if short: return f"**The pieces are small.** Most patches are {across()} across. A joined piece is made of one patch or of several that belong to one sheet; the middle one has {Z['middle_joined'][0]} to {Z['middle_joined'][1]} cm2, depending on the scroll, the largest {Z['largest']} cm2 ({Z['largest_on']}). More sizes: {MORE}."
    return (f"**How large the pieces are.** A joined piece has at least {Z['least_joined']} cm2 and a single patch at least {Z['least_patch']}. The middle joined piece has {Z['middle_joined'][0]} to {Z['middle_joined'][1]} cm2, depending on the scroll. On {Z['half_and_quarter_on']}, half of the area lies on joined pieces of {Z['half_of_the_area_from']} cm2 and more, "
        f"and a quarter on pieces over {Z['quarter_of_the_area_from']} cm2. The largest piece has {Z['largest']} cm2 ({Z['largest_on']}).")


def across():
    """How far most patches reach. 0.01 cm2, the least size, is 1 x 1 mm and 0.09 cm2 is 3 x 3 mm; with this least size and this mean more than half of all patches must be smaller than 0.09 cm2"""
    least, R = read('sizes.json')['least_patch'], read('rolls.json'); mean = sum(r['cm2'] for r in R) / sum(r['patches'] for r in R); assert least == .01 and (mean - least) / (.09 - least) < .5
    return '1 to 3 mm'


def columns_text():
    """What two columns of the packs can and can not tell, counted over every patch (columns.json)"""
    C = read('columns.json'); n = sum(r['patches'] for r in C); assert n == sum(r['patches'] for r in read('rolls.json')) and len(C) == len(read('rolls.json')) and all(r['share_held'] == [1, 1] for r in C); none = sum(r['side_sure'] == [0, 0] for r in C)
    return (f"**What two of these columns say.** `share_held` is 1 for every one of the {n:,} patches of the {len(C)} packs, so it does not grade them. "
            f"`side_sure` says how clearly the side that faces the inside of the roll is known, and nothing about the sheet; it is 0 for every patch of the {none} packs without a public centre line and varies in the other {len(C) - none}.")


def conditions_text(short=False):
    """The two conditions of the error rates, counted from edges.json and rolls.json"""
    E, R = read('edges.json')[0], read('rolls.json'); pc = lambda k: f"{100 * E['pairs_on_one_piece_' + k]:.0f} %"
    if short: return f"Only pairs of test points that lie on one piece count: {pc('1_2mm')} of those 1-2 mm apart, {pc('3_4mm')} at 3-4 mm. Where the pieces are silent nothing is counted, so a missing join is not an error here. {sum(r['sheets_set'] == 'larger' for r in R)} of the {average()[0]} scrolls were read in places chosen as clear. Slips farther out than {read('reach.json')['instead_of']} voxels: {MORE}."
    return (f"Two conditions go with these rates. Only pairs of test points that lie on one piece count: {pc('1_2mm')} of the pairs 1-2 mm apart and {pc('3_4mm')} of those 3-4 mm apart. Where the pieces are silent nothing is counted, neither as right nor as wrong, so a missing join is not an error here. "
            f"And {sum(r['sheets_set'] == 'larger' for r in R)} of the {average()[0]} scrolls were read on the larger set, in places chosen as clear.")


def place_text(short=False):
    """How far the pieces lie from public test sheets across the papyrus, counted from place.json: the sentence beside the error rates, or the paragraph of DETAILS.md"""
    W = read('place.json')['windows']
    n = len(W); P, S = sum(r['pieces'] for r in W), sum(r['test_sheets'] for r in W); m = [r['median'] for r in W]; few = min(W, key=lambda r: r['pieces']); far = max(W, key=lambda r: abs(r['median'])); one, two = ([r[k] for r in W] for k in ('within_1_voxel', 'within_2_voxels')); q = lambda i: [r['quarters'][i] for r in W]
    share = lambda k: sum(r['pieces'] * r[k] for r in W) / P; span = lambda v: f'{min(v):+.2f} to {max(v):+.2f}'
    if short: return f"Where a piece lies on the right sheet, it lies close to it: against public test sheets that I did not make, {share('within_1_voxel'):.0f} % of {P:,} pieces in {n} windows on {n} scrolls lie within one voxel and {share('within_2_voxels'):.0f} % within two (a piece on the wrong sheet does not show in this figure; for that stand the error rates)."
    return (f"**How closely the pieces lie on the sheet.** In one window on each of {n} scrolls I measured how far, across the papyrus, my pieces lie from public test sheets that I did not make: {P:,} pieces beside {S:,} test sheets, one figure a piece, the median of its places. Where a scroll has several windows below its highest third, I took the one with the largest area of test sheets, whatever came out. PHerc. {few['scroll'][7:]} has only {few['pieces']} pieces on {few['test_sheets']} test sheets, so its figures are rough. "
            f"The median over the pieces of a window is {span(m)} voxels (+ = further from the scroll's centre than the test sheet; the largest is PHerc. {far['scroll'][7:]}), the lower quarter points lie at {span(q(0))} and the upper ones at {span(q(1))}. Within one voxel lie {share('within_1_voxel'):.0f} % of the pieces ({min(one):.0f} to {max(one):.0f} % by window), "
            f"within two voxels {share('within_2_voxels'):.0f} % ({min(two):.0f} to {max(two):.0f} %). The limit of this figure: only distances up to half a winding count (half of the spacing that the fit of the window starts from), at most 7 voxels ({min(r['limit_voxels'] for r in W):g} to {max(r['limit_voxels'] for r in W):g} by window), because beyond that it can't be said which sheet is meant. So a piece on the wrong sheet does not show here; for that stand the error rates above. "
            f"How the test sheets were traced is not known to me, so a shift that they share with the pieces would not show either. Every window is in `docs/place.json`; `python packs/place.py pieces/PHerc1218.parquet` measures one again.")


def low(k): return NUM[k].lower() if k else 'none'


def written(blocks, page=False):
    """Blocks (h2, h3, p, ul, pre, table, img) as Markdown, or as HTML for the page"""
    if page: how = dict(img=lambda f, a: f'<p><img src="{f}" alt="{html.escape(a)}"></p>', h2=lambda t: f'<h2>{rich(t)}</h2>', h3=lambda t: f'<h3>{rich(t)}</h3>', p=lambda t: f'<p>{rich(t)}</p>', ul=lambda L: '<ul>\n' + '\n'.join(f'<li>{rich(t)}</li>' for t in L) + '\n</ul>', pre=lambda t: f'<pre>{html.escape(t)}</pre>', table=table)
    else: how = dict(img=lambda f, a: f'![{a}]({f})', h2=lambda t: '## ' + t, h3=lambda t: '### ' + t, p=str, ul=lambda L: '\n'.join('- ' + t for t in L), pre=lambda t: '\n'.join('    ' + l for l in t.splitlines()), table=markdown)
    return ('\n' if page else '\n\n').join(how[b[0]](*b[1:]) for b in blocks)


EDGE_TITLE = 'Cleaner pieces: points away from an edge'
EDGE_HEAD = ['`--from-edge`', 'area left, cm2', 'sheets: off at 1-2 mm', 'sheets: off at 3-4 mm']


def edge_rows():
    E = read('edges.json'); return [[f"{r['steps']}{', the packs as they are' if not r['steps'] else ''}", f"{r['cm2']:,} ({100 * r['cm2'] / E[0]['cm2']:.0f} %)", f"{100 * r['off_1_2mm']:.1f} %", f"{100 * r['off_3_4mm']:.1f} %"] for r in E]


def edge_text(at):
    """What leaving out points near an edge gives and what is left, for the packs of all scrolls, counted from edges.json"""
    E = read('edges.json'); n, _, a, m, b = average(); assert E[0]['cm2'] == round(sum(r['cm2'] for r in read('rolls.json'))) and abs(100 * E[0]['off_1_2mm'] - a) < .05 and abs(100 * E[0]['off_3_4mm'] - b) < .05 and (E[0]['scrolls_1_2mm'], E[0]['scrolls_3_4mm']) == (n, m)
    pc = lambda r, k: f"{100 * r['pairs_on_one_piece_' + k]:.0f} %"; T = E[3]; first, tried = f"The area is counted on all {len(read('rolls.json'))} packs, the error on the {n} that public test sheets reach", "Every fit and every other figure here is of the packs as they are."
    short = f"{first}: at 3 steps {T['cm2'] / E[0]['cm2'] * 100:.0f} % of the area is left, and {100 * T['off_1_2mm']:.1f} % of the pairs 1-2 mm apart are off instead of {100 * E[0]['off_1_2mm']:.1f} %, {100 * T['off_3_4mm']:.1f} % instead of {100 * E[0]['off_3_4mm']:.1f} % at 3-4 mm. {tried} What that costs, and all steps from 0 to {E[-1]['steps']}: {MORE}."
    return ("Mistakes are more frequent near the edges of a piece. `python packs/to_tifxyz.py ... --from-edge 3` leaves out every point nearer than 3 grid steps to an edge; a step is about 0.1 mm, and where two patches of one joined piece meet is no edge.",
            short if at == 'readme' else f"{first}, averaged in the same way as the table of whole scrolls, by the area that is left. At 3 steps the share is lower on {T['lower_than_at_0_1_2mm']} of {n} scrolls at 1-2 mm and on {T['lower_than_at_0_3_4mm']} of {m} at 3-4 mm. "
            f"**What is left at 3 steps:** {100 * T['cm2'] / E[0]['cm2']:.0f} % of the area; of the pairs of test points 1-2 mm apart, {pc(T, '1_2mm')} lie on one piece (with the packs as they are {pc(E[0], '1_2mm')}), of those 3-4 mm apart {pc(T, '3_4mm')} ({pc(E[0], '3_4mm')}). "
            f"{tried}")


def strips_where():
    """What in the published files was made with the strips: the finished fits for the last step (fit/finished.json) and the surfaces after it"""
    with open(os.path.join(HERE, '..', 'fit', 'finished.json'), encoding='utf-8') as f: n = len(json.load(f)['fits'])
    M = moved_surfaces(); fits = f"{low(n).capitalize()} finished fit{'s' * (n > 1)} that {'were' if n > 1 else 'was'} given strips"; ends = f"for `fit/last_step.py`; {'the' if n > 1 else 'its'} card there names their maker and licence."
    return 'They are not in this repository, and nothing made from them is in the packs' + (f'. The unrolled surfaces of the windows were made without them; those of the {low(len(M))} sections after the last step come from fits that were given them. {fits} lie{"" if n > 1 else "s"} beside the surfaces, {ends}' if M else f' or in the unrolled surfaces. {fits} lie{"" if n > 1 else "s"} beside the surfaces, {ends}')


def moved_surfaces():
    """The sections whose surface after the last step is given (unrolled.json, moved), the longer fits among them: each with the figures of its fit in the tables, and with the finer pass those of finer.json"""
    M = read('unrolled.json').get('moved', []); W = [(w['scroll'], w['slices'], w['both_fit']) for w in all_windows() + longer() if w.get('both_fit')]; F = read('finer.json') or {}; F = [(e['scroll'], e['slices'], e['before'], e['before'] + e['finer_gain']) for e in F.get('end_states', []) + F.get('other_fits', []) if e['fit'] == 'strips and pieces']; near = lambda a, b: abs(a - b) < .06
    for m in M:
        k = m['scroll'], m['slices']; assert any(w[:2] == k and near(w[2]['before'], m['after_the_fit']) and near(w[2]['after'], m['after_the_last_step']) for w in W), (k, 'its fit stands in no table')
        if m.get('surface') == 'finer': assert m.get('chosen_on_this_window') or any(e[:2] == k and near(e[2], m['after_the_fit']) and near(e[3], m['after_the_finer_pass']) for e in F), (k, 'its finer pass stands in no table')
    return M


def surface_fit(m):
    """The entry of the other tables for the fit that a published surface comes from"""
    near = lambda a, b: abs(a - b) < .06; return next(w for w in all_windows() + longer() if w.get('both_fit') and (w['scroll'], w['slices']) == (m['scroll'], m['slices']) and near(w['both_fit']['before'], m['after_the_fit']) and near(w['both_fit']['after'], m['after_the_last_step']))


def surface_steps(m): w = surface_fit(m); return w.get('steps_said') or f"{w['together_steps']:,}"


def surfaces_table():
    """Every section whose surface is given: the steps of its fit, its share before and after, and whether it is a fit of the README's small table"""
    M = sorted(moved_surfaces(), key=lambda m: (m['scroll'], int(m['slices'].split('-')[0].replace(',', '')))); Z = {(r['scroll'], r['slices']): r['before'] for r in best_fits() if given_as(r)}; fine = any(m.get('surface') == 'finer' for m in M); f = lambda v: f'{v + 1e-6:.1f}'
    if not M: return []
    row = lambda m: [m['scroll'], m['slices'], surface_steps(m), f"{surface_fit(m)['together']:.1f}", f"{surface_fit(m)['both_fit']['after']:.1f}"] + ([(f(m['after_the_finer_pass']) + (' *' if m.get('chosen_on_this_window') else '') + (DAGGER if m.get('passes') == 1 else '')) if m.get('surface') == 'finer' else ''] if fine else []) + ['yes' if abs(Z.get((m['scroll'], m['slices']), -9) - m['after_the_fit']) < .006 else '']
    said = "Shares in % of the hidden sheet area on one winding, as in the tables above." + (' Where the column for the finer pass has a figure, the surface is the one after it; everywhere else the one after the last step.' if fine else '') + (' *: this fit, or another one of the same window, is among the eight on which the finer pass was worked out.' if any(m.get('chosen_on_this_window') for m in M) else '') + (f'{DAGGER}: the second pass was left out here, and the first shift used whole.' if any(m.get('passes') == 1 for m in M) else '')
    return [('p', f"**The {low(len(M))} sections with strips and pieces, and the fit that each surface comes from:**"), ('table', ['scroll', 'slices', 'steps of the fit', 'after the fit', 'after the last step'] + (['with the finer pass'] if fine else []) + ["in the README's table of best fits"], [row(m) for m in M]), ('p', said)]


def windings_said():
    """What the number of windings in a folder is not"""
    return "The number of windings follows from a fit's starting spacing and is no count of sheets." if moved_surfaces() else ''


SET_VERSION = 9          # the version of the set with the unrolled surfaces that unrolled.json describes


def files_text(at):
    """Where the pieces and the unrolled surfaces lie; the two addresses stand in packs/packs.json and unrolled.json. DETAILS.md names the windows that have surfaces"""
    with open(os.path.join(HERE, '..', 'packs', 'packs.json'), encoding='utf-8') as f: D = json.load(f)
    U = read('unrolled.json'); W = {}; shown = {(r['scroll'], r['slices']) for k in ('prize.json', 'others.json') for r in read(k)}; assert all((w['scroll'], w['slices']) in shown for w in U['windows'])
    for w in sorted(U['windows'], key=lambda w: int(w['slices'].split('-')[0].replace(',', ''))): W.setdefault(w['scroll'][7:], []).append(w['slices'])
    several = lambda v: ' and '.join([', '.join(v[:-1]), v[-1]] if len(v) > 1 else v)
    which = f"They are {'; '.join(n + ' ' + several(v) for n, v in sorted(W.items()))}. The other windows of the tables give their figures and no surface."; what = f"The unrolled surfaces of {len(U['windows'])} windows, from the fits with the pieces, one folder a window, every winding a tifxyz folder in it"; M = moved_surfaces(); G = {}
    for m in M: G.setdefault(m['scroll'][7:], []).append(m['slices'])
    if M: what += f"; and of {len(M)} sections fitted with strips and pieces, as they are after the last step" + (f", {low(n)} of them with its option --finer" if (n := sum(m.get('surface') == 'finer' for m in M)) else ''); which = which.replace(' The other windows', f" After the last step: {'; '.join(n + ' ' + several(v) for n, v in sorted(G.items()))}. The other windows")
    V, N = D['vc3d_project'], D['packs_in_new_volumes']
    project = f"PHerc. {V['scroll'][5:]} as a ready project for VC3D, {V['patches']:,} patches in the viewer's own format, {sum(r['megabytes'] for r in V['files']):.0f} MB"
    new = f"{NUM[len(N['files'])]} of the packs once more, carried into the volumes of 23 December 2026, {sum(r['megabytes'] for r in N['files']) / 1000:.1f} GB together"; names = "Each file's name ends with the number of the volume it belongs to; volumes.json there gives its address. Do not mix them with the packs above."
    if at == 'readme': return [f"All {len(D['files'])} packs, one parquet file a scroll, {sum(r['megabytes'] for r in D['files']) / 1000:.1f} GB together: {D['page']}", f"{what}: {U['page']}/versions/{SET_VERSION}. Which these are: [{MORE}]({MORE}#download-the-pieces).",
                               f"PHerc. {V['scroll'][5:]} as a ready project for VC3D: {V['page']} ([how to open it]({MORE}#load-it-in-vc3d)). {NUM[len(N['files'])]} of the packs in the volumes of 23 December 2026: {N['page']} ([what they are]({MORE}#download-the-pieces))."]
    if at == 'details': return [f"The addresses stand in the README. {what}. {which} {windings_said()}".rstrip(), f"{project}. How to open it and what I checked: [Load it in VC3D](#load-it-in-vc3d).", f"{new}. {names} How I checked them: [Old and new volumes](#old-and-new-volumes)."]
    return [f"All {len(D['files'])} packs of the table under \"Whole scrolls\", one parquet file a scroll, {sum(r['megabytes'] for r in D['files']) / 1000:.1f} GB together: {D['page']}",
            f"{what}: {U['page']}/versions/{SET_VERSION}. {which}", f"{project}: {V['page']}. How to open it and what I checked: {MORE}.", f"{new}: {N['page']}. {names} How I checked them: {MORE}."]


def recut_rows():
    return [[r['scroll'], r['versions'], f"{r['patches']:,} / {r['pack_patches']:,}", f"{r['cm2']:,.1f} / {r['pack_cm2']:,.1f}", f"{r['found']:.1f} %", f"{r['on_pack']:.1f} %", r['run'], r['machine']] for r in read('recuts.json')]


def rise(words=None):
    """'all seventeen windows', or how many of them if a gain is not above zero"""
    gain = [r['gain'] for r in read('prize.json')]; up = sum(g > 0 for g in gain); w = words.__getitem__ if words else str
    return f'all {w(up)} windows' if up == len(gain) else f'{w(up)} of {w(len(gain))} windows'


def by():
    """', by 13 to 46 points'; windows that do not rise are named"""
    P = read('prize.json'); gain = [r['gain'] for r in P if r['gain'] > 0]; no = [f"{r['scroll'][7:]}, slices {r['slices']}, it changes by {r['gain']:+.1f}" for r in P if r['gain'] <= 0]
    return f', by {int(min(gain) + .5)} to {int(max(gain) + .5)} points' + (f" (on {'; on '.join(no)})" if no else '')


def claim():
    """The first sentence of the README, the page and the form"""
    R = read('rolls.json'); return f"{sum(r['patches'] for r in R) / 1e6:.1f} million clean patches from {len(R)} Herculaneum scans, and one command that moves a finished spiral fit onto them in minutes."


def opening(tick='`'):
    """What this is, in one paragraph; tick: the mark round a file name, none in the form"""
    R, (P, _), (n, _, a, *_) = read('rolls.json'), groups(), average(); cm2 = lambda L: f"{round(sum(r['cm2'] for r in L)):,}"; b, h = average(P)[2], read('hand_checked.json')['off_1_2mm'] + 1e-6; lo, hi = round(min(a, b, h)), math.ceil(max(a, b, h)); assert lo < hi
    return (f"Where sheets of papyrus touch, an unrolling can slip from one sheet onto the next. cleanpieces cuts the sheets apart into small patches, most of them 1 to 3 mm across; {cm2(P)} cm2 of them lie on the {len(P)} prize scrolls. "
            f"Of 100 pairs of points 1-2 mm apart on one patch or joined piece, {low(lo)} to {low(hi)} are not on the same sheet: {a:.1f} on average over {n} scans and {b:.1f} on the prize scrolls by public test sheets, {h:.1f} on Scroll 1 by the organisers' own hand-checked patches. "
            f"{tick}fit/last_step.py{tick} takes a spiral fit that is already finished and shifts its windings smoothly, so that each piece comes closer to a single winding: no training, no graphics card.")


def all_windows():
    """Every window with fibre strips: strips.json, nine.json and sections.json; not the longer fits of the same windows (longer())"""
    D = sections(); return strip_windows() + ([w for w in D['windows'] if w['wave'] != 5] if D else [])


def longer():
    """The longer fits of windows that stand in the tables already (sections.json, wave 5), each with the fit it stands beside"""
    D = sections(); return sorted((w for w in D['windows'] if w['wave'] == 5), key=lambda w: (place(w), w['slices'], w.get('strips') is None)) if D else []


def listed_longer():
    """Those of them that the table lists: the fits begun anew with another distance between the sheets are a trial of their own, they count everywhere and their figures stand in sections.json"""
    return [w for w in longer() if not anew(w)]


def anew(w): return 'started anew' in (w.get('steps_said') or '')


LONGER_HEAD = ['scroll', 'slices', 'fit with', 'steps', 'share', 'after the last step', 'longer fit: steps', 'share', 'after the last step']


def longer_rows():
    """A row for each of them: the fit it stands beside, then its own figures"""
    f = lambda v: '-' if v is None else f'{v:.1f}'; R = []
    for w in listed_longer(): k, fit, had = ('together', 'both_fit', 'strips and pieces') if w.get('together') is not None else ('strips', 'strips_fit', 'strips'); o, t = w['beside'], w.get(fit); R.append([w['scroll'], w['slices'], had, f"{o['steps']:,}", f(o['share']), f(o['after']), (w.get('steps_said') or f"{w[k + '_steps']:,}") + (', on a graphics card' if 'card' in w['computed_on'] else ''), f(w[k]), f(t and t['after'])])
    return R


def longer_text(at='README'):
    """The same in one paragraph; more than three of them: a table in DETAILS.md, and for the README how far they lie from the first fits"""
    def one(w):
        k, fit, had = ('together', 'both_fit', 'strips and pieces') if w.get('together') is not None else ('strips', 'strips_fit', 'strips'); o, t = w['beside'], w.get(fit); said = w.get('steps_said') or f"{w[k + '_steps']:,}"
        return f"{w['scroll']}, {w['slices']}, {had}: {o['steps']:,} steps {o['share']:.1f}" + (f", after the last step {o['after']:.1f}" if o['after'] is not None else '') + f"; {said} steps {w[k]:.1f}" + (f", after the last step {t['after']:.1f}" if t else '')
    def twin(w):          # a longer fit with the strips alone that has as many steps as the window's fit with the pieces
        t = next((x for x in all_windows() if (x['scroll'], x['slices']) == (w['scroll'], w['slices']) and x.get('both_fit')), None); k = w.get('steps_said') or w.get('strips') is None or not w.get('strips_fit') or t is None or w['strips_steps'] != t['together_steps'] or t['strips_steps'] == t['together_steps']
        return '' if k else f" {w['scroll']}, {w['slices']}, was begun twice with the strips alone; the start with {t['strips_steps']:,} steps was over first and stands in the tables above. The other one has the {w['strips_steps']:,} steps of the fit with strips and pieces: {w['strips']:.1f} % against {t['together']:.1f} % with the pieces, after the last step {w['strips_fit']['after']:.1f} against {t['both_fit']['after']:.1f} %."
    L = listed_longer(); other = len(longer()) - len(L); share_ = lambda w: w['together'] if w.get('together') is not None else w['strips']; fit_ = lambda w: w.get('both_fit') if w.get('together') is not None else w.get('strips_fit'); far = lambda a, b: [share_(w) - w['beside']['share'] for w in L] if (a, b) == (4, 7) else [fit_(w)['after'] - w['beside']['after'] for w in L if fit_(w) and w['beside'].get('after') is not None]
    R_ = [w for w in longer() if anew(w)]; apart = lambda k: [(share_(w) if k == 'share' else fit_(w)['after']) - w['beside'][k] for w in R_]; assert len(R_) == other; rounds = sum(r['line'] in {n for w in R_ for n in w['lines'] if n} for r in (sections() or {}).get('parts_of_the_height') or [])
    turned_in = ', and some, as their rows say, with the upright strips moved 4 voxels inwards, the shift that villa offers for upright fibres, which lie on the back of the sheet' if any('inwards' in (w.get('steps_said') or '') for w in L) else ''
    said = lambda r: r.get('steps_said') or ''; ways = [w for w, there in (('from the start', any('then' not in said(r) and 'from step' not in said(r) and r['computed_on'] != 'graphics card' for r in L)), ('further from the finished fit ("then ... more")', any('then' in said(r) for r in L)), ('further from the middle of the first fit', any('from step' in said(r) for r in L)), ('on a graphics card', any(r['computed_on'] == 'graphics card' for r in L))) if there]; ways = ways[0] if len(ways) == 1 else ', '.join(ways[:-1]) + ' or ' + ways[-1]
    if len(L) > 3: return f"**Longer fits.** {low(len(L)).capitalize()} fits of windows in these tables with more steps: {ways}{turned_in}; each was fixed before its own figure was known. The tables above keep the first fit of each window. " + (f"Against the first fit the share changes by {span1(far(4, 7), '+')} points, and by {span1(far(5, 8), '+')} where both are read after the last step" + (': each of them stands in the table below.' + (f" {low(other).capitalize()} more were begun anew with another distance between the sheets at the start, {low(rounds)} rounds in parts of the height that went on from three of them included: {span1(apart('share'), '+')} points against the first fit, {span1(apart('after'), '+')} after the last step (docs/sections.json)." if other else '') + ''.join(map(twin, L)) if at == 'details' else '; each of them: [docs/DETAILS.md](docs/DETAILS.md#more-sections-with-strips-and-pieces).'))
    return f"**Longer fits.** {low(len(L)).capitalize()} fit{'s' * (len(L) > 1)} of windows in these tables with more steps, some from the start, some further from the finished fit (\"then ... more\"); each was fixed before its own figure was known. {'. '.join(map(one, L))}. The tables keep the first fit of each window." if L else ''


def moved_alone():
    """Every window that was fitted with the strips and without the pieces, and then moved by the last step, by scroll"""
    return sorted((w for w in all_windows() if w.get('strips_fit')), key=place)


def strips_alone():
    """The last step on each of these fits"""
    return [w['strips_fit'] for w in moved_alone()]


def alone_sections():
    """Those of them that stand in sections.json"""
    D = sections(); return [w for w in D['windows'] if w.get('strips_fit') and w['wave'] != 5] if D else []


SCROLL1_BOTH, SCROLL1_STRIPS, MOST_ROWS = 'the hand-checked patches and the traces', 'the hand-checked patches and public fibre strips', 16
STRIPS_FROM = "these patches with the organisers' own public fibre strips (spiral_datasets/PHercParis4/fiber_strips/101526 on their data server; 8,901 strips, 93 near-copies of hidden fibres left out), "


def scroll1_both():
    """The fits of Scroll 1 in the first table: those with the organisers' hand-checked patches and fibre traces, in the order of their slices; what is not read is not there"""
    return sorted((r for r in read('last_step_scroll1.json')['fits'] if r['fit_got'] == SCROLL1_BOTH), key=lambda r: int(r['slices'].split('-')[0].replace(',', '')))


def top_windows():
    """The windows with strips in the first table: all of them, or, where it would get more than MOST_ROWS rows, one a scroll, the one with the largest area of test sheets"""
    W = moved_alone(); area = {(r['scroll'], r['slices']): r['cm2'] for r in read('prize.json')}; cm2 = lambda w: w.get('cm2') or area[w['scroll'], w['slices']]
    if len(W) + len(scroll1_both()) + 1 <= MOST_ROWS: return W
    return [max((w for w in W if w['scroll'] == s), key=cm2) for s in dict.fromkeys(w['scroll'] for w in W)]


def top_groups():
    """The finished fits of the first table in three groups: what they had, what is read, and for each (name, before, after the last step, the same with the pieces turned, a new fit with the pieces after the step or None); two random starts: two figures"""
    note = lambda w: f" ({w['strips_steps']:,} steps; the new fit {w['together_steps']:,})" if w.get('both_fit') and w['strips_steps'] != w['together_steps'] else ''; F = read('fr20.json')['starts']; h = 'held_back_patches_on_one_winding'
    return [('With public fibre strips', 'hidden test sheets, share of their area on one winding (%)', [(f"{w['scroll']}, {w['slices']}{note(w)}", [s['before']], [s['after']], [s['before'] + s['turned_pieces_gain']], w['both_fit']['after'] if w.get('both_fit') else None) for w in top_windows() for s in [w['strips_fit']]]),
            ("Scroll 1, with the organisers' hand-checked patches and fibre traces", "people's marks, mean of three kinds (%)", [(r['slices'], *([r[k]['mean']] for k in ('fit', 'last_step', 'turned')), None) for r in scroll1_both()]),
            ("PHerc. 0332, the organisers' own finished fit FR20", 'their held-back patches on one winding (%), moved without the pieces that touch them or the hand-traced lines', [('random start ' + ' / '.join(str(f['random_start']) for f in F), *([f[a][h] for f in F] for a in ('as_published', 'pieces_that_touch_nothing', 'those_turned')), None)])]


TOP_HEAD = ['finished fit', 'before', 'after the last step', 'the same step, pieces turned to a wrong place', 'fitted anew with the pieces, then the last step']


def top_rows():
    """The same as rows; a row of one cell is the heading of the rows below it; bold: every figure after the last step"""
    f = lambda v: ' / '.join(f'{x:.1f}' for x in v)
    return [r for had, what, L in top_groups() for r in [[f'**{had}:** {what}']] + [[name, f(a), f'**{f(b)}**', f(t), '' if new is None else f'**{new:.1f}**'] for name, a, b, t, new in L]]


def gains_text(where):
    """What the step changes in every fit of the first table, and with the pieces turned"""
    L = [r for *_, L in top_groups() for r in L]; d = lambda k: [y - x for r in L for x, y in zip(r[1], r[k])]; return f"{span1(d(2), '+')} points in every {where}, {span1(d(3), '+')} with the pieces turned."


def equal_steps():
    """The windows whose two fits, with the strips alone and with strips and pieces, had the same number of steps -> how many, how many end higher when the first is moved than the second unmoved, by how much on average"""
    E = [(w['strips_fit']['after'], w['both_fit']['before']) for w in moved_alone() if w.get('both_fit') and w['strips_steps'] == w['together_steps']]; return len(E), sum(a > b for a, b in E), sum(a - b for a, b in E) / len(E)


def new_and_step():
    """Over the same windows: how much more the new fit with the pieces has after the step than the finished fit has after it"""
    E = [w for w in moved_alone() if w.get('both_fit') and w['strips_steps'] == w['together_steps']]; v = sum(w['both_fit']['after'] - w['strips_fit']['after'] for w in E) / len(E); assert v > 0; return v


def at_a_glance():
    """Five lines under the title, every number counted from the json files"""
    A = moved_alone(); G = [w['strips_fit']['gain'] for w in A]; P = read('prize.json'); n, up, mean = equal_steps(); then = new_and_step(); R = read('rolls.json'); assert all(r['gain'] > 0 for r in P); U = read('unrolled.json'); M = moved_surfaces(); assert min(G) > 0 and up == n
    end = lambda r: r['finer'] if r['finer'] else r['after']; L = sorted(best_fits(), key=lambda r: -end(r))[:3]; V = sorted(f'{end(r):.1f}' for r in L); twice = [r for r in L if r['scroll'] == 'PHerc. 0800']; other, = [r for r in L if r not in twice]; assert len(twice) == 2; f = lambda r: f"{r['sheets']:,}"
    return [('p', '**At a glance**'),
            ('ul', [f"**Better in all {len(A)} windows with public fibre strips**, on {len({w['scroll'] for w in A})} scrolls: the last step adds {min(G):.1f} to {max(G):.1f} points of hidden sheet area on one winding, in 6 to 8 minutes on ordinary processors.",
                    f"**Best fits: {V[0]} to {V[-1]} %** of the hidden sheet area on one winding, after the last step or its finer pass, in three windows: {twice[0]['scroll']} twice ({f(twice[0])} and {f(twice[1])} test sheets) and {other['scroll']} ({f(other)}); each the best of several fits of its window, picked by these sheets.",
                    f"**Minutes beat hours:** with equal steps a finished fit, moved, stands above a new fit with the same pieces in {up} of {n} windows, by {mean:.1f} points on average; both together, the new fit and then the step, give {then:.1f} more.",
                    f"**A bare fit at least doubles with the pieces** in {sum(r['with'] >= 2 * r['without'] for r in P)} of {len(P)} windows on {len({r['scroll'] for r in P})} prize scrolls; the share rises in all {len(P)}, by {min(r['gain'] for r in P):.1f} to {max(r['gain'] for r in P):.1f} points.",
                    f"**Ready today:** {round(sum(r['cm2'] for r in R)):,} cm2 of pieces on {len(R)} scans, {len(U['windows'])} windows and {len(M)} sections unrolled, one command for a new window, a change proposed to villa, and a notebook in the browser."])]


def moved_here():
    """How many finished fits the last step was read on, each with the pieces turned to a wrong place as well: with strips, with strips and pieces, the longer fits of the table, the four others of last_step.json, Scroll 1 and the organisers' own fit of PHerc. 0332; and on how many the finer pass"""
    W = [w[k] for w in all_windows() + listed_longer() for k in ('strips_fit', 'both_fit') if w.get(k)] + read('last_step.json')['other_fits']; F = finer(); E = F['end_states'] + F['other_fits'] if F else []; S = read('last_step_scroll1.json')['fits']; own = top_groups()[2][2][0]; assert all(r.get('turned_pieces_gain') is not None for r in W + E) and all('turned' in r for r in S) and len(own[1]) == len(own[3]) == 2
    return len(W) + len(S) + len(own[1]), len(E)


def done_here(readme):
    """What was done for this entry, a line for each kind of work, every number counted from the json files; for the form: done_here(False)"""
    R = read('rolls.json'); P = read('prize.json'); U = read('unrolled.json'); M = moved_surfaces(); N = read('piece_windings.json')['windows']; C = [r['found'] for r in read('recuts.json')]; A = average(); n, k = fits_here(); moved, fine = moved_here(); in_parts = sum('quarter of the height' in (w.get('steps_said') or '') for w in listed_longer()); tests, torch = tests_here(); turns = sum(w['windings'] for w in U['windows'] + M); both = sum(w.get('together') is not None for w in all_windows()); assert in_parts > 9 and len(groups()[0]) == 13 and both == len(all_windows()) and turns > 6000
    with open(os.path.join(HERE, '..', '.github', 'workflows', 'check.yml'), encoding='utf-8') as f: versions = json.loads(re.search(r'python-version: (\[.*\])', f.read())[1])
    L = [(f"Cut: {len(R)} scans, all thirteen prize scrolls among them, into {sum(r['patches'] for r in R):,} patches with {round(sum(r['cm2'] for r in R)):,} cm2; every pack has its SHA-256 sum and can be fetched without an account.", 'every scroll', 'Whole scrolls, and error rates'),
         (f"Fitted: {n} finished spiral fits on {k} scrolls, {len({r['scroll'] for r in P})} of them prize scrolls; among them {len(P)} windows without and with the pieces, {both} with public fibre strips and pieces, {len(listed_longer())} longer fits, {in_parts} of them carried on in parts of the height, {low(len(again_windows()))} windows begun again from another random start, and Scroll 1 with the organisers' own patches and fibre traces.", 'every window with strips', SECTIONS_TITLE),
         (f"Moved: the last step on {moved} finished fits, the organisers' own of PHerc. 0332 among them, and its finer pass on {fine}; each beside its control, the same with the pieces turned to a wrong place.", 'the finer pass, fit by fit', FINER_TITLE),
         (f"Unrolled: {len(U['windows'])} windows and {len(M)} sections, {turns:,} windings together, every one a tifxyz folder, the form that VC3D and villa's tools read.", 'which they are', FILES_MORE),
         (f"Numbered: {sum(r['with_a_number'] for r in N):,} pieces with the number of their winding, in {low(len(N))} windows.", 'every window', NUMBERS_TITLE),
         (f"Measured: how often two points of one piece are not on the same sheet, 1-2 mm apart on {A[0]} of the {len(R)} scans and 3-4 mm apart on {A[3]}, by public test sheets; on Scroll 1 by the organisers' hand-checked patches as well.", 'every scan', 'Whole scrolls, and error rates'),
         (f"Carried over: {len(new_packs())} packs into the volumes of 23 December 2026.", 'every pack', FRAMES_TITLE),
         (f"Repeated: {low(len(C))} whole scrolls cut again with the published code; {min(C):.1f} to {max(C):.1f} % of the points come out again.", 'every scroll', 'The same again from this code'),
         (f"Built: one command each to fetch the pieces, to cut more from any scan with a surface prediction, to carry them into a newer volume, to move a finished fit and to unroll a new window; a ready project for VC3D; a notebook in the browser; a change proposed to villa; {tests} tests, and a check that builds every result table of {'this' if readme else 'the'} page again from the result files; at every change both run by themselves on {low(len(versions))} versions of Python, the {torch} tests that need torch on my own machine.", '', '')]
    return [('p', '**What was done for this entry**'), ('ul', [re.sub(r'^([^:]+:)', r'**\1**', t, count=1)[:-1] + (f' ({more(w, h)}).' if readme and w else '.') for t, w, h in L])]


def fits_here():
    """How many finished fits with a figure of their own stand in the README and DETAILS.md, and on how many scrolls: the same settings run again on another kind of machine and the same fit read again after a step are not counted once more"""
    P, A = read('prize.json'), read('prize_again.json'); way = {(r['scroll'], r['slices']): r['turns'] for r in P}; S = {r['scroll'] for r in P + read('others.json')} | {'Scroll 1'}
    n = 2 * len(P) + sum(2 if r['turns'].split(',')[0] == way[r['scroll'], r['slices']] else 4 for r in A) + 2 * len(read('others.json')) + 2 * len(read('lines.json')[1:]) + len(read('unfinished.json')['windows'])
    return n + sum((w.get(k) is not None) for w in all_windows() for k in ('strips', 'together')) + len(listed_longer()) + len(read('last_step_scroll1.json')['fits']), len(S)


def also_measured():
    """What else was measured, one entry a result: its key, the words for the README and the form, the words of the link and the heading in DETAILS.md; every number counted from the json files"""
    s = whole_sums(); mid, W, _ = pressed(); up = sum(r['closest'][1] > r['closest'][0] for r in W); c = cross_sums(); A = read('prize_again.json'); I = read('inputs.json'); O = read('others.json'); L = [l['half']['gain'] for l in read('lines.json')] + [read('fibres.json')[0]['all']['half']['gain']]; N = read('piece_windings.json')['windows']; w = [r['wrong_pct'] for r in N if r['wrong_pct'] is not None]; ch = [r['by_chance_pct'] for r in N if r['wrong_pct'] is not None]; V = read('new_volumes.json'); C = [r['found'] for r in read('recuts.json')]; E = read('edges.json')
    far = again_other_way(); clear = {r['scroll'] for r in O if r['test_sheets'] == 'larger'}; T = E[3]; of = lambda n: [r for r in O if r['scroll'] == n]; a, = of('PHerc. 0139'); b, = of('PHerc. 0332'); m = of('PHerc. MANB'); g = [r['gain'] for r in A]; assert min(g) > 0 and min(L) > 0 and up == len(W) and min(r['gain'] for r in O) > 0 and clear == {'PHerc. 0332', 'PHerc. MANB'} and T['steps'] == 3 and all(r['pieces'] > r['traces'] for r in I)
    return [('sheets', f"Whole test sheets: {s[2]:,} -> {s[3]:,} of {s[1]:,} have at least half of their area on one winding, {s[4]} -> {s[5]} at least 90 %.", 'every window', PRIZE_MORE),
            ('closest', f"Where the papyrus lies closest together, in that third of the test sheets: the share rises from {mid['closest']['without']:.1f} to {mid['closest']['with']:.1f} % on average, in {up} of {len(W)} windows.", 'how it is counted', PRIZE_MORE),
            ('cross', f"In cross-section, one place on each of {low(c[0])} scrolls: {c[2]} -> {c[3]} of {c[1]} test sheets follow one winding for at least half of their line.", 'every place', 'In cross-section'),
            ('again', f"From another random start all {low(len(again_windows()))} windows that were fitted again gain again, {low(len(far))} of them in the other turning direction: {min(g):.1f} to {max(g):.1f} points.", 'every pair', PRIZE_MORE),
            ('traces', f"On Scroll 1, by people's marks, the pieces give the fit more than the organisers' automatic fibre traces: {and_(['{:.1f} against {:.1f}'.format(r['pieces'], r['traces']) for r in I])} % of the points right, mean of three kinds.", 'every kind', KINDS_MORE),
            ('lines', f"Bare fit without -> with the pieces, along the organisers' own hand-traced lines and fibres on PHerc. 0139 and 0332, which no fit was given: {min(L):+.1f} to {max(L):+.1f} points.", 'how they are read', OUTSIDE_MORE),
            ('outside', f"Outside the prize list: PHerc. 0139 {a['without']:.1f} -> {a['with']:.1f}, 0332 {b['without']:.1f} -> {b['with']:.1f} ({b['sheets']} test sheets), MANB up in {low(sum(r['gain'] > 0 for r in m))} of {low(len(m))} windows, by {min(r['gain'] for r in m):.0f} to {max(r['gain'] for r in m):.0f} points; the last two read in places chosen as clear.", 'every window', OUTSIDE_MORE),
            ('numbers', f"A number for each piece: in the first fit of {low(len(N))} windows {sum(r['with_a_number'] for r in N):,} of {sum(r['pieces'] for r in N):,} pieces get their winding's number in that window's unrolling; by public test sheets, in {len(w)} of them, {min(w)} to {max(w)} % of the pairs are wrong, by chance {min(ch):.0f} to {max(ch):.0f} %.", 'every window', NUMBERS_TITLE),
            ('volumes', f"The volumes of 23 December 2026: {len(new_packs())} packs are carried over and ready; read across the sheet, old and new scan correlate by {new_span('alike_carried')} at the carried places ({len(V)} scrolls).", 'every pack', FRAMES_TITLE),
            ('recut', f"The code cuts {low(len(C))} whole scrolls again: {min(C):.1f} to {max(C):.1f} % of the points.", 'every scroll', 'The same again from this code'),
            ('cleaner', f"Cleaner on demand: {100 * T['off_1_2mm']:.1f} % of the pairs 1-2 mm apart off their sheet instead of {100 * E[0]['off_1_2mm']:.1f} %, with {T['cm2'] / E[0]['cm2'] * 100:.0f} % of the area.", 'every step', EDGE_MORE)]


def also_block(readme):
    n, k = fits_here(); L = also_measured(); bold = lambda t: re.sub(r'^(Bare fit without -> with the pieces, along [^,]+|[^:,]+)([:,])', r'**\1**\2', t, count=1)
    return [('p', f"**What else has been measured.** {n} finished fits on {k} scrolls, {len(listed_longer())} of them longer fits of the same windows, stand here and in docs/DETAILS.md, each with its figure. Arrows and gains are those of the bare fit, without and with the pieces."), ('ul', [f'{bold(t)[:-1]} ({more(w, h)}).' if readme else bold(t) for _, t, w, h in L])]


def moved_or_new(at='section'):
    """The finished fit after the last step beside a new fit that had the same pieces from the start (that one without the step), over all windows that have both; at: top (a bullet), form, or section (with the pairs)"""
    W = [(w, w['strips_fit']['after'], w['both_fit']['before']) for w in moved_alone() if w.get('both_fit')]
    E = [x for x in W if x[0]['strips_steps'] == x[0]['together_steps']]; n = len(E); up = [x for x in E if x[1] > x[2]]; mean = sum(a - b for _, a, b in E) / n; then = sum(w['both_fit']['after'] - a for w, a, _ in E) / n; holds = mean > 0 and 2 * len(up) > n
    where = f"in all {low(n)}" if len(up) == n else f"in {low(len(up))} of these {low(n)}"; same = f"In {low(n)} windows both fits had the same number of steps"; more = f"a new fit moved by the step as well {'gives' if then > 0 else 'changes that by'} {abs(then) if then > 0 else then:.1f} more" if then > 0 else ''
    if at == 'form': return f"With equal steps ({low(n)} windows) the moved fit stands above a new fit with the same pieces {'in all' if len(up) == n else 'in ' + low(len(up))}, by {mean:.1f} points on average."
    if at == 'top': return f"**{'No new fit is needed' if holds else 'Beside a new fit'}.** In {low(n)} of the {low(len(moved_alone()))} windows both fits had the same number of steps: {where} the finished fit, moved in minutes, comes out above a new fit that had the same pieces from the start, by {mean:.1f} points on average over all of them{'; ' + more if more else ''}."
    pairs = '; '.join(f"{w['scroll'][7:]} {w['slices']} {a:.1f} against {b:.1f}" for w, a, b in E)
    return f"**The moved fit beside a new one.** {same}, one with the strips alone, one with the pieces as well: {where} the first one, moved in minutes, comes out above the second before its last step ({pairs}), by {mean:.1f} points on average over all of them{'; ' + more if more else ''}.{' So nobody has to fit again to use the pieces.' if holds else ''}{f' In the other {low(len(W) - n)} the two have different numbers of steps, named in the table.' if len(W) > n else ''}"


def on_windings(full=False):
    """The last step read on the windings alone: as they are written out (`on_written_surfaces`), and as a checkpoint of the organisers' fit holds them (last_step_villa.json)"""
    D = read('last_step_villa.json'); V = {(r['scroll'], r['slices']): r for r in D['fits'] if r['fit_with'] == 'strips'}; W = [(w['strips_fit'].get('on_written_surfaces'), V.get((w['scroll'], w['slices']))) for w in moved_alone()]; L = [x for x in W if all(x)]; whole = len(L) == len(W); assert L and all(a['gain'] > 0 and b['gain'] > 0 for a, b in L)
    if full: return f"A checkpoint of the organisers' fit holds the shift only at the windings; between two windings it goes straight from one to the other, while `fit/last_step.py` applies it at every point. The windings are the same, but read through such a checkpoint the {low(len(D['fits']))} fits gain {D['mean_gain']:.1f} points on average instead of {D['mean_gain_by_last_step_py']:.1f}; each fit: `docs/last_step_villa.json`."
    return f"Read on the windings alone, as they are written out for VC3D or into the organisers' checkpoint, the same step gains {span1([a['gain'] for a, _ in L])} and {span1([b['gain'] for _, b in L])} points in {'the ' if whole else ''}{low(len(L))} windows on strips{'' if whole else ' that were read in both ways'}."


def shown_text(readme):
    """Where the first table does not show every window with strips: which one it shows, where the others are, and the gains over all of them"""
    W, here = moved_alone(), top_windows(); S = strips_alone(); n = len(W) - len(here)
    if not n: return ''
    return f"The table has one window a scroll, chosen by the area of its test sheets and not by its result ({f'[how]({MORE}{anchor(LAST_TITLE)})' if readme else 'how: further down'}); {low(n)} more stand {'in docs/DETAILS.md' if readme else 'further down'}. Over all {low(len(W))}: {span1([s['gain'] for s in S], '+')}, turned {span1([s['turned_pieces_gain'] for s in S], '+')}."


SETTING_FROM = "The step's setting was chosen on Scroll 1, slices 9,900-10,900, on another fit and with a look at that window's marks; every other row was new to it."


def steps_in(w):
    """All steps of a longer fit, from its words: '10,000, then 2,500 more, then twice each quarter of the height by itself for 625 more'"""
    t = (w.get('steps_said') or f"{w.get('together_steps') or w.get('strips_steps'):,}").split(', from step')[0]; times = 3 if 'three times each quarter' in t else 2 if 'twice each quarter' in t else 1; number = lambda x: int(x.replace(',', '')); return number(re.match(r'[0-9,]*[0-9]', t)[0]) + sum(number(a) * (times if a == '625' else 1) for a in re.findall(r'(?:then|and|another|for) ([0-9,]*[0-9])(?= more| and each)', t))


def steps_text():
    """Random starts and steps of the fits with strips and on Scroll 1"""
    v = lambda L: (lambda K: f'{K[0]:,} to {K[-1]:,}' if K[1:] else f'{K[0]:,}')(sorted({x for x in L if x})); return f"One random start each, two for FR20; {v([w.get(k) for w in all_windows() for k in ('strips_steps', 'together_steps')])} steps with strips, longer fits up to {max(map(steps_in, longer())):,}; {v([r['steps'] for r in scroll1_both()])} on Scroll 1."


def adds(v):
    """"adds 1.0 to 2.0 points", or, where one falls, "changes it by -1.0 to +2.0 points\""""
    return f'adds {span1(v)} points' if min(v) > 0 else f"changes it by {span1(v, '+')} points"


def one_shift_line():
    """The other control: how much one shift of the whole window, chosen with the test sheets themselves, would give"""
    D = one_shift()
    if not D: return ''
    n = low(len(D['windows'])); more_ = sum(w['step_gain'] > w['gain'] for w in D['windows']); r = lambda k: '{:.1f} to {:.1f}'.format(*D[k + '_range']); assert D['step_beyond_it_range'][0] > 0
    return f"**It is more than a shift.** {n.capitalize()} finished fits on strips alone were also moved by one single shift, the same for the whole window: the best of {D['tried']}, chosen with the test sheets themselves, gives {D['gain']:+.1f} points on average. The step never uses the test sheets and gives {D['step_gain']:+.1f}, that is {D['step_beyond_it']:+.1f} beyond that shift (95 % range {r('step_beyond_it')}); in {low(more_)} of the {n} windows it gives more than that shift."


def counted():
    """Scroll 1, the marks where a person counted the windings from one sheet to the next, for each fit of the first table: before and after the last step, its gain and range, the gain with the pieces turned"""
    return [dict(slices=r['slices'], window=r['slices'], before=r['fit']['marks'], after=r['last_step']['marks'], gain=r['last_step']['gain_by_kind']['marks'], turned=r['turned']['marks'] - r['fit']['marks']) for r in scroll1_both()]


def counted_text():
    f = lambda c, first: f"{c['after']:.1f}{' %' if first else ''}, before {c['before']:.1f} ({c['slices']}; gain {c['gain'][0]:.1f}, {c['gain'][1]:.1f} to {c['gain'][2]:.1f})"; return f"**Against marks that say which winding** (on Scroll 1 a person counted the windings from one sheet to the next), the share of their points within 0.06 mm of the winding that their number says: {'; '.join(f(c, not i) for i, c in enumerate(counted()))}."


def nearest_text():
    """How many points of the counted marks lay nearest to their winding already before the step, and how near they are after it"""
    L = [(r, *r['last_step']['nearest_to_their_winding']['marks']) for r in scroll1_both() if 'nearest_to_their_winding' in r['last_step']]
    if not L: return ''
    B = sorted(b for _, b, _ in L); share = f'{B[0]:.0f} to {B[-1]:.0f}' if B[1:] else f'{B[0]:.0f}'; each = ', '.join(f"{b:.1f} -> {c:.1f} % at {r['slices']}" for r, b, c in L); near = and_([f"{r['last_step']['marks']:.0f} % instead of {r['fit']['marks']:.0f} %" for r, *_ in L])
    more = ''.join(f" In the fit with {r['fit_got']} at {r['slices']} it is {n[0]:.1f} % before and {n[1]:.1f} % after; within 0.06 mm {r['last_step']['marks']:.0f} % instead of {r['fit']['marks']:.0f} %." for r in read('last_step_scroll1.json')['fits'] if r['fit_got'] == SCROLL1_STRIPS and (n := r['last_step'].get('nearest_to_their_winding', {}).get('marks')))
    return f"In the {low(len(L))} fits with the hand-checked patches and the traces {share} % of the points of these marks lay nearest to the winding that their number says already before the step ({each}). What the step changes is how near: within 0.06 mm of that winding are now {near}.{more} It does not correct a wrong count of windings."


def held_text():
    """The finished fits of these pages in which more than 0.5 % of the cells would fold or nearly do"""
    same = lambda a: 'held_open' in a and all(round(a['held_open'][k], 1) == round(a[k], 1) for k in ('mean', 'arcs', 'marks', 'fibres')); S = [(f"Scroll 1, {r['slices']}", r['last_step']) for r in read('last_step_scroll1.json')['fits']]; W = [(f"{w['scroll']}, {w['slices']}" + (f", the longer fit ({w.get('steps_said') or format(w.get('together_steps') or w['strips_steps'], ',')} steps)" if w.get('wave') == 5 else ''), w[k]) for w in all_windows() + longer() for k in ('strips_fit', 'both_fit') if w.get(k)]
    L = [f"{name}, {a['folded_pct']:.2f} %{'; its figures stay the same' if same(a) else ''}" for name, a in S + W if a['folded_pct'] > .5]; return f" ({'one' if len(L) == 1 else low(len(L))} of the fits here: {'; '.join(L)})" if L else ''


def other_fits_text():
    """Where the step gains most: beside hand-checked patches on Scroll 1, and in the fits that had neither these nor strips nor traces (other_fits in last_step.json, Scroll 1 with the pieces)"""
    H = [r['last_step']['gain'][0] for r in read('last_step_scroll1.json')['fits'] if 'hand-checked' in r['fit_got']]; O = [r['last_step']['gain'][0] for r in read('last_step_scroll1.json')['fits'] if 'hand-checked' not in r['fit_got'] and 'traces' not in r['fit_got']] + [r['gain'] for r in read('last_step.json')['other_fits']]
    return f"The step gains most in fits that have fibre strips or traces, as the organisers' own have. Beside hand-checked patches on Scroll 1 it gave {span1(H)} points, in the other fits here {span1(O)}; the closer a fit already lies to its sheets, the less is left to gain."


def anchor(title): return '#' + re.sub(r'[^\w\- ]', '', title.lower()).replace(' ', '-')


def bare_text(where):
    """The bare fits in the first screen"""
    P = read('prize.json'); n, up = len(P), sum(r['gain'] > 0 for r in P); N = nine(); S = read('strips.json'); add = N['pieces_beside_strips']['all'] if N else dict(gain=S['pooled_together_minus_strips'], range=S['pooled_range']); assert up == n and add['range'][0] > 0
    return (f"**In a fit that has neither strips nor patches** the pieces do more: in all {n} windows that were fitted without and with them, on {len({r['scroll'] for r in P})} prize scrolls, the share rises, by {statistics.median(r['gain'] for r in places()):.0f} points in the median ({where}). "
            f"In a fit that already has strips they add {add['gain']:.1f} points, and the last step comes on top.")


def unroll_scrolls():
    """The scrolls that fit/unroll.py can do: those whose inputs it knows; one of them has no public strips and is done with the pieces alone"""
    with open(os.path.join(HERE, '..', 'fit', 'scrolls_cpu.json'), encoding='utf-8') as f: known = set(json.load(f))
    made = {r['scroll'] for r in read('inputs_made.json')}; assert known <= made and known & set(read('strips.json')['without_strips']) == {'PHerc1447'}; return sorted(known)


UNROLL_TIME = '7 to 28 hours'


def sheets_picture():
    """The words of docs/last_step_sheets.png (the last step on every test sheet of the example's window): its alt text and the caption; the figures from example.json, the sheets and their area from last_step.json"""
    E = read('example.json'); W = next(w for w in top_windows() if (w['scroll'], w['slices']) == ('PHerc. 1218', '14,500-15,500')); area = next(r['cm2'] for r in read('prize.json') if (r['scroll'], r['slices']) == (W['scroll'], W['slices'])); a, b, c = (f"{E[k]:.1f} %" for k in ('before', 'after', 'turned'))
    return (f"All {W['sheets']} public test sheets of PHerc. 1218, slices {W['slices']}, laid flat, three times: {a} of their area on the winding before the last step, {b} after it, {c} with the pieces turned to a wrong place",
            f"All {W['sheets']} test sheets of {W['scroll']}, {W['slices']} ({area:.1f} cm2), flat and true to scale: before the last step, after it, and with the pieces turned to a wrong place. Blue lies on the winding of its sheet, dark blue newly so; dark red has left it.")


SHARE = "**Share:** how much of the area of public test sheets lies on one winding; on Scroll 1 people's marks stand in their place. I made neither, and neither a fit nor the step ever reads them."


def top(at):
    """What stands first in the README and on the page, counted from the json files: the claim, what this is, every finished fit before and after the last step, the command to try it, the bare fits, the cross-section and what can be taken from here"""
    R, O = read('rolls.json'), groups()[1]; readme = at == 'readme'; c = one_command(); L = lambda t, a, page: f'[{t}]({a})' if readme else page; assert last_pooled()['range'][0] > 0
    M = moved_surfaces(); after = f' and, after the last step, of {len(M)} sections with strips and pieces' if M else ''
    return [('p', f'**{claim()}**'), *at_a_glance(), *done_here(readme), ('p', opening()), ('p', SHARE), ('table', TOP_HEAD, top_rows()),
            ('p', ' '.join(x for x in ('**' + gains_text('row of this table') + '** ' + SETTING_FROM, shown_text(readme)) if x)),
            ('img', ('docs/' if readme else '') + 'last_step_sheets.png', sheets_picture()[0]), ('p', sheets_picture()[1]),
            *(longer_first() if readme else []), *([('p', finer_text(True))] if readme and finer_text(True) else []), *also_block(readme),
            *([('p', browser_text())] if browser_text() else []),
            ('ul', [x for x in (moved_or_new('top'), one_shift_line(), '' if readme else counted_text(), f"**Which fits.** {other_fits_text()} {steps_text()} More readings: {L('Scroll 1', 'docs/DETAILS.md' + anchor(SCROLL1_TITLE), 'Scroll 1')} and {L('PHerc. 0332', 'docs/DETAILS.md' + anchor(FR20_TITLE), 'PHerc. 0332')}, there also along hand-traced lines, which stay where they were with the pieces that touch none of them{'' if readme else '; both in docs/DETAILS.md'}.") if x]),
            ('p', '**Try it in 12 minutes**, on four ordinary processors, with git and 6 GB of free memory' + (' ([what to install first](#2-move-a-fit-that-you-already-have-onto-the-pieces)):' if readme else ':')), ('pre', '\n'.join(([] if readme else LAST_INSTALL) + [c['command']])),
            ('p', f"It fetches a finished fit with fibre strips and the pieces of its window, moves the fit and reads the test sheets before and after. It must print `test sheets {c['prints']}`, and {c['turned']} for the pieces turned to a wrong place."),
            ('p', bare_text(L('every window', '#what-the-pieces-add-in-a-bare-fit-on-twelve-prize-scrolls', 'every window: further down'))),
            *([] if readme else [('img', 'cross_1447.jpg', CROSS_ALT), ('p', cross_text(False))]), ('p', 'What you can take from here:'),
            ('ul', [f"**Pieces:** `python packs/get.py PHerc1218` fetches the patches of a scroll, no account needed; one more command writes them as tifxyz folders, for VC3D and for the spiral fit. {round(sum(r['cm2'] for r in O)):,} of the {round(sum(r['cm2'] for r in R)):,} cm2 lie on {len(O)} scans outside the prize list.",
                    f"**The step for a fit of yours:** {L('one command', '#2-move-a-fit-that-you-already-have-onto-the-pieces', 'one command, further down')}, also for a checkpoint of the organisers' `fit_spiral.py`.",
                    f"**A new window in one command:** `python fit/unroll.py PHerc1218 --z 9500` fetches the pieces and the public fibre strips, runs the organisers' spiral fit on four ordinary processors and moves the result onto the pieces: every winding as a tifxyz folder, after {UNROLL_TIME}. No graphics card, no account.",
                    f"**Unrolled surfaces** of {len(read('unrolled.json')['windows'])} windows{after}, every winding a tifxyz folder, and PHerc. 1218 as a ready project for VC3D. {windings_said()}".rstrip(),
                    '**The figures:** `python check_claims.py --quick` builds every result table of this page again from the json files, in a second and with nothing installed.'])]


NUMBERS_HEAD = ['scroll', 'slices', 'fit with', 'pieces', 'with a number', "share of the pieces' area", 'wrong pairs (95 % range)', 'by chance']


def numbers_short():
    """What pieces.csv holds, in the README's list of what the last step writes (piece_windings.json)"""
    r, *M = [w for w in read('piece_windings.json')['windows'] if w['wrong_pct'] is not None]; rest = '' if not M else f" and {M[0]['wrong_pct']} % in slices {M[0]['slices']}" if len(M) == 1 and M[0]['scroll'] == r['scroll'] else f" and {min(m['wrong_pct'] for m in M)} to {max(m['wrong_pct'] for m in M)} % in the first fit of {low(len(M))} other windows"
    return (f"`pieces.csv`, the winding that each piece follows on the moved surface, counted within this fit: {r['with_a_number']:,} of {r['pieces']:,} pieces get one on {r['scroll']}, slices {r['slices']}. Of the pairs of points that lie on one public test sheet but on two pieces, {r['wrong_pct']} % there{rest} got numbers that do not fit together ([docs/DETAILS.md](docs/DETAILS.md#a-number-for-each-piece))")


def numbers_read(W):
    """In how many of the windows with strips and pieces the numbers were read"""
    have = {(r['scroll'], r['slices']) for r in W}; B = [w for w in all_windows() if w.get('together') is not None]; miss = [f"{w['scroll']}, {w['slices']}" for w in B if (w['scroll'], w['slices']) not in have]; assert have <= {(w['scroll'], w['slices']) for w in B}
    return f"Read in {'all ' if not miss else ''}{low(len(W))} {'' if not miss else f'of the {low(len(B))} '}windows with strips and pieces on this page."


def later_numbers():
    """The later fits of the same windows (piece_windings.json, later_fits): the two that were carried on in parts of the height on PHerc. 0813, 4,500-5,500, by themselves"""
    L = read('piece_windings.json').get('later_fits') or []; one = [r for r in L if (r['scroll'], r['slices']) == ('PHerc. 0813', '4,500-5,500')]; rest = [r for r in L if r not in one]; w = [r['wrong_pct'] for r in rest]
    if not L: return ''
    assert len(one) == 2 and min(r['wrong_pct'] for r in one) > max(w) and all(r['wrong_pct'] <= r['range'][1] < r['by_chance_pct'] for r in L), one; n = len({(r['scroll'], r['slices']) for r in rest})
    return f"The table has the first fit of each window. On {low(len(rest))} later fits of {low(n)} of these windows {min(w)} to {max(w)} % of the pairs are wrong; on the two of PHerc. 0813, 4,500-5,500, that were carried on in parts of the height, {and_([str(r['wrong_pct']) + ' % (' + str(r['range'][0]) + ' to ' + str(r['range'][1]) + ')' for r in one])}, by chance {and_([str(r['by_chance_pct']) for r in one])} %. "


def numbers_text():
    """The same in full for DETAILS.md and the page"""
    W = read('piece_windings.json')['windows']; assert all(0 < r['with_a_number'] < r['pieces'] and (r['wrong_pct'] is None or r['range'][0] <= r['wrong_pct'] <= r['range'][1] < r['by_chance_pct']) for r in W); a, b = min(r['area_pct'] for r in W), max(r['area_pct'] for r in W)
    rows = [[r['scroll'], r['slices'], r['fit'], f"{r['pieces']:,}", f"{r['with_a_number']:,}", f"{r['area_pct']} %", *(['-', '-'] if r['wrong_pct'] is None else [f"{r['wrong_pct']} % ({r['range'][0]} to {r['range'][1]})", f"{r['by_chance_pct']} %"])] for r in W]; few = [r['scroll'][7:] + ' ' + r['slices'] for r in W if r['wrong_pct'] is None]
    pairs = '; '.join(f"{r['scroll'][7:]} {r['slices']}: {r['pairs'] / 1e6:.1f} million pairs on {r['sheets']} test sheets" for r in W if r['wrong_pct'] is not None) + (f'. Without a rate, because fewer than ten test sheets carry two numbered pieces there: {and_(few)}' if few else '')
    return [('h3', 'A number for each piece'), ('p', f"After the last step, each piece that the surface follows gets the number of the winding it lies on in this window's unrolling, {'about half' if 40 <= a and b <= 60 else f'{a} to {b} %'} of the pieces' area (`pieces.csv`, one line a piece). A piece gets a number when at least 95 % of it lies on its winding, by the organisers' own measure. {numbers_read(W)} "
             "The check uses the public test sheets, which neither the fit nor the step reads: two points that lie on one sheet but on two different pieces must have numbers that fit together."),
            ('table', NUMBERS_HEAD, rows), ('p', f"Wrong pairs: the numbers do not fit together. By chance: the same with the numbers of other pieces nearby, dealt out by lot. {pairs}; every figure is in docs/piece_windings.json. {later_numbers()}"
             "A test sheet is a single sheet, so this checks the numbers along a sheet, not the count from one sheet to the next. The numbers count the windings of this window's fit; they are no turn numbers of the scroll.")]


def nine():
    """One window each on more scrolls, fitted with strips and with strips and pieces, then moved by the last step (nine.json); None as long as the file is not there"""
    return read('nine.json') if os.path.exists(os.path.join(HERE, 'nine.json')) else None


def strip_windows():
    """Every window fitted with fibre strips, in one form: those of strips.json with their last step (last_step.json), then those of nine.json; an arm that is not over is None"""
    S, L, N = read('strips.json'), read('last_step.json')['windows'], nine(); assert [(r['scroll'], r['slices']) for r in S['windows']] == [(r['scroll'], r['slices']) for r in L]
    W = [dict(r, strips_steps=S['steps'], together_steps=S['steps'], strips_fit=l['strips_fit'], both_fit=l['both_fit']) for r, l in zip(S['windows'], L)]
    return W if not N else sorted(W + [r for r in N['windows'] if r.get('strips') is not None or r.get('together') is not None], key=place)


def place(r): return r['scroll'], int(r['slices'].split('-')[0].replace(',', ''))


def scrolls_of(W): return low(len({w['scroll'] for w in W}))


def span1(v, sign=''): return f'{min(v):{sign}.1f} to {max(v):{sign}.1f}'


def last_pooled():
    """The gain of the last step over all fits with strips only, by area"""
    D, N = read('last_step.json'), nine(); return N['last_step_on_strips_fits']['all'] if N else dict(gain=D['pooled_gain_strips_fit'], range=D['pooled_gain_strips_fit_range'])


def adds_text(details=False):
    """What the last step adds to the fits with strips only, a mean over the windows (one_shift in last_step.json), and to those with strips and pieces; by area in DETAILS.md"""
    S, T, D, P = strips_alone(), [w['both_fit'] for w in strip_windows() if w.get('both_fit')], read('last_step.json')['one_shift'], last_pooled(); n = low(len(S)); area = '{:.1f} points ({:.1f} to {:.1f})'; k = sum(bool(w.get('strips_fit')) for w in strip_windows())
    if D and len(D['windows']) == len(S): first, more = f"{D['step_gain']:.1f} points on average over the {n} windows to the fits that had strips but no pieces (95 % range {D['step_gain_range'][0]:.1f} to {D['step_gain_range'][1]:.1f}{'; the further sections are among them' if alone_sections() else ''})", f" Weighted by the area of the test sheets{', over the windows of this table,' if alone_sections() else ''} the same gain is {area.format(P['gain'], *P['range'])}." if details else ''
    else: first, more = f"{P['gain']:.1f} points on average, by area in cm2, to {'the ' + low(k) if k == P.get('windows', k) else low(P['windows']) + ' of the ' + low(k)} fits that had strips but no pieces (95 % range {P['range'][0]:.1f} to {P['range'][1]:.1f})", ''
    return f"**What the last step adds.** {first}, and {span1([r['gain'] for r in T])} to the {low(len(T))} that had both.{more}"


def finer():
    """A finer second pass after the last step (finer.json); None until every fit that was listed for it is read and it meets the limits that were written for it"""
    if not os.path.exists(os.path.join(HERE, 'finer.json')): return None
    D = read('finer.json'); return D if D['final'] and D['passes'] else None


FINER_TITLE = 'The last step with a finer second pass'
FINER_HEAD = ['scroll', 'slices', 'fit with', 'before', 'the last step', 'with the finer pass', 'gain (95 % range)', 'with the pieces turned to a wrong place']


def finer_share(e):
    """The share after the finer pass as its own program read it; where that figure isn't kept, before and gain together"""
    return e.get('after_the_finer_pass') or round(e['before'] + e['finer_gain'], 2)


def finer_of(line):
    """The reading after the finer pass (%) of the fit with that line, None where there is none or the verdict does not stand"""
    D = finer(); return next((finer_share(e) for e in D['end_states'] + D['other_fits'] if e['line'] == line), None) if D else None


def finer_text(short=False):
    """What the second pass does and gives: one sentence for the first screen, in full for DETAILS.md"""
    D = finer()
    if not D: return '' if short else []
    E = D['end_states']; n = len(E); alone = sum(e['fit'] == 'strips' for e in E); lo, hi = D['all_sheets_range']; less = [e['beyond_the_last_step'] for e in E]; turned = [e['turned_pieces_gain'] for e in E]; made = D['made_on_figures']
    assert lo > 0 and D['mean_beyond'] >= 1 and D['turned_mean'] <= 1 and not D['turned_over_a_quarter'] and D['largest_fold_pct'] <= .5 and not D['missing']
    if short: return (f"**With `--finer` a second pass follows:** on {n} finished fits of {scrolls_of(E)} scrolls, none of the {low(made['fits'])} it was worked out on, it gave {D['mean_beyond']:.1f} points more than the last step on average; with the pieces turned to a wrong place the share changed by {D['turned_mean']:+.1f} ({more('how it was chosen, and the fits it was read on', FINER_TITLE)}).")
    key = lambda e: (e['scroll'], int(e['slices'].split('-')[0].replace(',', '')), e['fit'] != 'strips'); W = [e['written_windings'] for e in E if 'written_windings' in e]; mean = lambda k: sum(w[k] for w in W) / len(W)
    known = [(w['scroll'], w['slices'], fit, w[k], w[g]['after']) for w in all_windows() + longer() for k, g, fit in (('strips', 'strips_fit', 'strips'), ('together', 'both_fit', 'strips and pieces')) if w.get(g) and w.get(k) is not None]; same = lambda e: next(((b, a) for s, z, fit, b, a in known if (s, z, fit) == (e['scroll'], e['slices'], e['fit']) and abs(b - e['before']) < .006), (e['before'], e['before'] + e['last_step_gain']))          # rounded as in the other tables
    rows = [[e['scroll'], e['slices'], 'strips only' if e['fit'] == 'strips' else e['fit'], f"{same(e)[0]:.1f}", f"{same(e)[1]:.1f}", f"{finer_share(e):.1f}", '{:+.1f} ({:.1f} to {:.1f})'.format(e['finer_gain'], *e['finer_gain_range']), f"{e['turned_pieces_gain']:+.1f}"] for e in sorted(E, key=key)]
    down = [e for e in E if e['beyond_the_last_step'] < 0]; O = D['other_fits']; v = [e['beyond_the_last_step'] for e in O]; off = sum(x < 0 for x in v); files = f" Read on the written windings alone, a point every 10 voxels, the last step gives {mean('last_step_gain'):+.1f} and the finer pass {mean('finer_gain'):+.1f}." if len(W) == n else ''
    fell = f"In {low(len(down))} of them it gives less than the last step: {and_([e['scroll'] + ', ' + e['slices'] + ', ' + ('strips only' if e['fit'] == 'strips' else e['fit']) + ' (%.1f -> %.1f)' % (e['before'] + e['last_step_gain'], e['before'] + e['finer_gain']) for e in down])}. " if down else ''
    once = sum(not e.get('second_pass_kept', True) for e in E); fell += f"In {low(once)} of the {n} the second pass was left out, because fewer of the held-out pieces lay on one winding after it; there the gain comes from using the first shift whole. " if once else ''
    fold = 'No cell folds.' if not D['largest_fold_pct'] else f"Folded cells: {D['largest_fold_pct']:.2f} % at the most."
    return [('h3', FINER_TITLE),
            ('p', "`--finer` adds a second pass to `fit/last_step.py`: every piece takes the winding nearest to it after the first pass, and the shift is solved again on half the steps of angle and height, starting from the first one and used whole, where the last step uses three quarters of it. Where a cell would fold, the nearest shift that keeps it open is taken. A pass after which fewer of a held-out fifth of the pieces lie on one winding is left out. Without the option the step stays as it is above, and the figures on these pages are made without it unless the finer pass is named."),
            ('p', f"It is the best of four variants that I tried on the middle 200 slices of four finished fits with strips only, of PHerc. 1218 and PHerc. 0826, with the test sheets read there; then a guard against folds was added. On the whole windows of these four and of four fits with strips and pieces on the same two scrolls it gave {made['beyond']:.1f} points more than the last step; with the pieces turned to a wrong place the share of these {low(made['fits'])} rose by {made['highest_turned']:.1f} points at the most. I then tried it, unchanged, on {n} other finished fits, {low(alone)} with strips only and {low(n - alone)} with strips and pieces. All {n} are in the table."),
            ('table', FINER_HEAD, rows),
            ('p', f"Over the {n} the finer pass gives {D['mean_beyond']:.1f} points more than the last step on average ({min(less):+.1f} to {max(less):+.1f}), and {D['all_sheets_beyond']:.1f} by area in cm2 (95 % range {lo:.1f} to {hi:.1f}). {fell}Against the fit before any step the finer pass gains {sum(e['finer_gain'] for e in E) / n:.1f} points on average. With the pieces turned to a wrong place the change is {D['turned_mean']:+.1f} on average, {max(turned):+.1f} at the most. {fold}{files}"),
            ('p', f"On {len(O)} more finished fits outside that list, {'all with strips, ' if all('strips' in e['fit'] for e in O) else ''}several of them longer or repeated fits of the same windows, it gave {min(v):+.1f} to {max(v):+.1f} points against the last step, {sum(v) / len(v):+.1f} on average{f'; in {low(off)} of them it was lower' if off else ''}{f'; in {low(w_)} the second pass was left out' if (w_ := sum(not e.get('second_pass_kept', True) for e in O)) else ''}. One random start each. Every figure: docs/finer.json.")]


FR20_TITLE = "The last step on the organisers' own fit of PHerc. 0332"
FR20_HEAD = ['random start', '', 'lines within a quarter of a winding (%), through the map', 'within half a winding (%), through the map', 'within a quarter (%), on the written windings', 'within half (%), on the written windings', 'steps of over half a winding from one point to the next', 'held-back patches on one winding (%)', 'training fibres off their winding (%)']


def fr20_text():
    """The last step on a finished fit that is not mine (fr20.json), in full for DETAILS.md; the first screen has its main figures (fr20_figures)"""
    D = read('fr20.json'); n, k = D['pieces']['all'], D['pieces']['touch_nothing']; F = D['starts']; q, h = 'within_a_quarter_of_a_winding', 'held_back_patches_on_one_winding'; assert not D['passed']
    arms = (('as_published', 'the fit as published'), ('pieces_that_touch_nothing', f'moved with the {k:,} pieces that touch no line and no held-back patch'), ('those_turned', 'moved with these, turned to a wrong place'), ('all_pieces', f'moved with all {n:,} pieces'), ('all_turned', 'moved with all of them, turned to a wrong place'))
    row = lambda f, a, t: [str(f['random_start']), t, f"{f[a][q]:.2f}", f"{f[a]['within_half_a_winding']:.2f}", *([f"{f[a]['on_the_written_windings'][k_]:.2f}" for k_ in (q, 'within_half_a_winding')] if 'on_the_written_windings' in f[a] else ['not read'] * 2), str(f[a]['jumps_of_over_half_a_winding']), f"{f[a][h]:.2f}", f"{f[a]['training_fibres_off_their_winding']:.1f}"]; both = lambda a, key: and_([f"{f[a][key] - f['as_published'][key]:+.2f}" for f in F]); to = lambda key, form: and_([f"{format(f['as_published'][key], form)} -> {format(f['all_pieces'][key], form)}" for f in F])
    assert all(f['all_pieces'][q] > f['as_published'][q] and f['pieces_that_touch_nothing'][h] > f['as_published'][h] > f['those_turned'][h] for f in F)
    w = 'on_the_written_windings'; files = and_([f"{f['as_published'][w][q]:.1f} -> {f['all_pieces'][w][q]:.1f}" for f in F]); read_there = [f['as_published'][w]['points_that_could_be_read_pct'] for f in F]
    return [('h3', FR20_TITLE),
            ('p', f"The same step with the same setting on a fit that is not mine: their FR20, slices 690 to 8,395, from {low(len(F))} random starts. It was trained on their tracks, patches and fibres and never saw my pieces. I read it before and after in their own ways: on {F[0]['lines']} lines that they cut from sheets traced by hand (a point's winding, less the turns the line has run through, should be the same all along the line; the figure is the share of points close to the line's middle value), on {D['held_back_patches']} patches that they kept out of the fit, and on the {D['training_fibres']} fibres that the fit was trained on. The lines are neighbouring slices of {low(D['traced_sheets'])} traced sheets, so they speak for {low(D['traced_sheets'])} places in the scroll, not for the whole of it. Before anything was moved, all their published figures came back."),
            ('table', FR20_HEAD, [row(f, a, t) for f in F for a, t in arms]),
            ('p', f"Where pieces lie on the sheets of the lines, the step brings the lines closer to one winding: {both('all_pieces', q)} points within a quarter of a winding. Within half a winding little changes, about {F[0]['as_published']['within_half_a_winding']:.0f} % before and after. With the {k:,} pieces that touch neither a line nor a held-back patch, the reading that I had chosen beforehand as the main one, the lines within a quarter of a winding, stays where it was ({both('pieces_that_touch_nothing', q)}), and more of the held-back patches come onto one winding ({both('pieces_that_touch_nothing', h)}; with these pieces turned {both('those_turned', h)}). "
                  f"With all pieces more of the training fibres are off their winding ({to('training_fibres_off_their_winding', '.1f')} %), and along the lines there are more steps of over half a winding ({to('jumps_of_over_half_a_winding', 'd')}, of {round(F[0]['points'], -3):,} points)."),
            ('p', f"On the written windings alone (tifxyz files, a point every 10 voxels) the same share goes {files}: part of the gain is a change between two windings, which the map takes in and the files do not hold. {and_([f'{x:.1f}' for x in read_there])} % of the points of the lines could be read there."),
            ('p', "The command for one start, from their public files and my pack, stands in fit/README.md. None of their files is in this repository. Every figure: docs/fr20.json.")]


WRITTEN_HEAD = ['scroll', 'slices', 'fit with', "through the fit's own map (%)", 'gain (95 % range)', 'on the written windings alone (%)', 'gain (95 % range)']


def written_text(full=False):
    """The last step read once more on the windings that it writes (`on_written_surfaces` in last_step.json and nine.json): a sentence for the README, for DETAILS.md and the page the table of both readings"""
    F = [(w, k, w[k]) for k in ('strips_fit', 'both_fit') for w in strip_windows() if w.get(k) and 'on_written_surfaces' in w[k]]
    if not F: return [] if full else ''
    G = [f['on_written_surfaces'] for *_, f in F]; n = low(len(F)); assert all(g['gain'] > 0 for g in G)
    if not full:
        whole = len(F) == sum(bool(w.get(k)) for k in ('strips_fit', 'both_fit') for w in strip_windows()); less = [round(f['gain'] - f['on_written_surfaces']['gain'], 2) + 1e-6 for *_, f in F]
        return f" The gain stays in the files: {span1([g['gain'] for g in G], '+')} on the written windings alone, in {'all' if whole else 'the'} {n} fits{'' if whole else ' where this was read'}" + (f", {span1(less)} less than read through the fit's own map" if min(less) >= .05 else '') + '.'
    mean = lambda L: sum(r['gain'] for r in L) / len(L); C = [g['turned_pieces_gain'] for g in G if 'turned_pieces_gain' in g]; two = lambda r: [f"{r['before']:.1f} -> {r['after']:.1f}", '{:+.1f} ({:.1f} to {:.1f})'.format(r['gain'], *r['gain_range'])]
    return finer_text() + [('h3', 'The last step on the written windings'), ('p', f"The figures of the last step are read through the fit's own map, as the organisers' program does it. This table also gives them on the written windings alone (tifxyz files, a point every {G[0]['every_voxels']} voxels). Through the map every point of a test sheet gets its place from the fit itself; on the written windings it is taken straight between the two nearest ones, and what the shift does between two windings is not in the files. "
             f"Over the {n} fits the mean gain is {mean([f for *_, f in F]):.2f} points through the map and {mean(G):.2f} on the written windings. With the pieces turned by half a turn around the centre line before the step, the change on the written windings is {span1(C, '+')} (read in {low(len(C))} of the {n})."),
            ('table', WRITTEN_HEAD, [[w['scroll'], w['slices'], 'strips' if k == 'strips_fit' else 'strips and pieces'] + two(f) + two(f['on_written_surfaces']) for w, k, f in F])]


def more_0800(at):
    """The other sections of PHerc. 0800, after the last step, the window of 1,500 slices among them since it is over"""
    D = sections(); L = sorted(r['both_fit']['after'] for r in D['windows'] if r['scroll'] == 'PHerc. 0800' and r['wave'] != 5 and r.get('both_fit')) if D else []; large = D and any(r['scroll'] == 'PHerc. 0800' and r['slices'] == '11,000-12,500' and r['wave'] != 5 and r.get('both_fit') for r in D['windows'])
    return f" ({low(len(L))} more of its sections{', the larger window among them,' if large else ''} stand {'further down' if at == 'details' else 'in docs/DETAILS.md'}: {and_([f'{x:.1f}' for x in L])} % after the step)" if L else ''


def nine_text(at='readme'):
    """The windows of nine.json: what was asked before their fits were over, and what came out"""
    N = nine()
    if not N: return ''
    s, n = N['last_step_on_strips_fits']['these'], low(N['asked']); lost = [f"{w['scroll'][7:]} {w['slices']} ({'both fits' if a and b else 'strips alone' if a else 'strips and pieces'})" for w in N['windows'] for a, b in [(w.get('strips') is None, w.get('together') is None)] if a or b]; assert bool(lost) == bool(N['missing'])
    few = [w for w in N['windows'] if w.get('blocks', 3) < 3]; G = [w['strips_fit']['gain'] for w in N['windows'] if w.get('strips_fit')]; assert s['four_or_more'] == sum(g >= 4 for g in G) and s['windows'] <= len(G)
    whole = len(G) == N['asked'] and s['windows'] == len(G); passed = whole and s['four_or_more'] >= 7 and s['range'][0] > 0; asked = f'; I had asked for 4 points or more in at least seven of the {n}, and for a range over all of them above zero' if not (whole and (passed or at != 'details')) else ''
    met = f"in {low(s['four_or_more'])} of the {n}" if passed else f"to {low(s['four_or_more'])} of the {low(len(G))} fits with strips only{' that are over' if len(G) < N['asked'] else ''}"; judged = '' if passed else f" So the range is above zero, and the count is {low(s['four_or_more'])}, not seven." if whole and at == 'details' and s['range'][0] > 0 else ''
    apart = s.get('not_in_the_sum_yet') or []; assert len(apart) == len(G) - s['windows'], (apart, len(G), s['windows']); later = f"; {and_(apart)} {'is' if len(apart) == 1 else 'are'} not in this sum yet, because {'its' if len(apart) == 1 else 'their'} reading sheet by sheet is still to come" if apart else ''
    return (f"**{n.capitalize()} of these scrolls have one window each,** of 1,000 slices, chosen beforehand: of the scroll's windows in the table of prize scrolls and of the pairs then running, the one with the largest area of test sheets. PHerc. 0800 has only a window of 1,500 slices in that table, which would not have ended in time then; for it I took 9,500-10,500, the largest of the pairs then running{more_0800(at)}. The step and its reading were fixed before the fits were over{asked}. "
            f"The last step adds 4 points or more {met}, and {s['gain']:+.1f} over {'them' if s['windows'] == len(G) else low(s['windows']) + ' of them'} together, by area in cm2 ({s['range'][0]:.1f} to {s['range'][1]:.1f}{later}).{judged}" + (f" Not over{', and not part of what I had asked for' if passed else ''}: {and_(lost)}." if lost else '')
            + (f" In {and_([w['scroll'][7:] + ' ' + w['slices'] for w in few])} the test sheets ({and_([str(w['sheets']) for w in few])}) lie in only two of the blocks that are drawn again, so {'that range is' if len(few) == 1 else 'those ranges are'} rough." if few else ''))


def nine_form():
    """One line of the form: what was asked of the nine windows beforehand and what came out; '' unless all of them are over and it was met"""
    N = nine(); s = N and N['last_step_on_strips_fits']['these']; G = [w['strips_fit']['gain'] for w in N['windows'] if w.get('strips_fit')] if N else []
    if not N or not (len(G) == N['asked'] == s['windows'] and s['four_or_more'] == sum(g >= 4 for g in G) >= 7 and s['range'][0] > 0): return ''
    return f"\n- {low(N['asked']).capitalize()} windows on {low(len({w['scroll'] for w in N['windows']}))} scrolls, fixed beforehand: the step adds 4 points or more in {low(s['four_or_more'])}; {s['gain']:+.1f} over all ({s['range'][0]:.1f} to {s['range'][1]:.1f})."


def whence_text():
    """The controls of the last step: the strips in the place of the pieces, and the pieces turned to a wrong place"""
    D = read('last_step.json'); S, T = ([w[k] for w in strip_windows() if w.get(k)] for k in ('strips_fit', 'both_fit')); F = [r['moved_onto_all_strips_gain'] for r in S if 'moved_onto_all_strips_gain' in r]; a, b = D['pieces_minus_all_strips_range']; assert len(F) == len(D['windows'])
    tried = f' (tried on {low(len(F))} windows)' if len(F) < len(S) else ''
    return (f"**Where the gain comes from.** In the same step the fibre strips, put in the place of the pieces, add {span1(F)} points{tried}, {D['pieces_minus_all_strips']:.1f} less than the pieces on average ({a:.1f} to {b:.1f} less). "
            f"The pieces turned to a wrong place around the scroll change the {low(len(S))} fits with strips only by {span1([r['turned_pieces_gain'] for r in S], '+')} points and the {low(len(T))} fits with strips and pieces by {span1([r['turned_pieces_gain'] for r in T], '+')}.{one_shift_text()}")


def one_shift():
    """The control with one single shift for the whole window, read for the fits with the strips alone (one_shift in last_step.json); None as long as nothing is read"""
    D, here = read('last_step.json')['one_shift'], {(w['scroll'], w['slices']) for w in moved_alone()}; assert not D or all((w['scroll'], w['slices']) in here for w in D['windows']); return D or None


def one_shift_text():
    """The same behind the other controls of the last step, with the windows one by one"""
    D = one_shift()
    if not D: return ''
    W = D['windows']; n = low(len(W)); more = [w for w in W if w['step_beyond_it'] > 0]; less = [w for w in W if w['step_beyond_it'] <= 0]; names = lambda L: and_([f"{w['scroll']}, {w['slices']}" for w in L])
    return (f" {n.capitalize()} finished fits on strips alone were also moved by one single shift, the best of {D['tried']} and chosen with the test sheets themselves: {'in all of them' if not less else 'in ' + low(len(more)) + ' of them'} the step gives {span1([w['step_beyond_it'] for w in more])} points more than that shift"
            + (f"; in {low(len(less))}, {names(less)}, that shift gives more ({and_(['{:+.1f} against {:+.1f}'.format(w['gain'], w['step_gain']) for w in less])})" if less else '') + '.')


SHIFT_HEAD = ['scroll', 'slices', 'fit with strips only', 'best single shift', 'with it', 'its gain (95 % range)', 'gain of the last step', 'the last step beyond that shift (95 % range)']


def one_shift_table():
    """All windows of that control, for DETAILS.md"""
    D = one_shift()
    if not D: return []
    W = sorted(D['windows'], key=lambda w: (place(w), int(w['slices'].split('-')[0].replace(',', '')))); n = low(len(W)); g = lambda v, r: '{:+.1f} ({:.1f} to {:.1f})'.format(v, *r); one = lambda w, k: g(w[k], w[k + '_range']) if w.get('blocks', 3) > 2 else f'{w[k]:+.1f}'; bare = [f"{w['scroll'][7:]} {w['slices']}" for w in W if w.get('blocks', 3) < 3]; K = [(sum(t(w['best_shift_turns']) for w in W), s) for t, s in ((lambda v: v > 0, 'outwards'), (lambda v: v < 0, 'inwards'), (lambda v: v == 0, 'nowhere'))]; K = [(m, s) for m, s in K if m]
    where = f'All {n} best shifts go {K[0][1]}' if not K[1:] else f'Of the {n} best shifts ' + and_([f"{low(m)} go{'es' if m == 1 else ''} {s}" for m, s in K])
    N = nine(); both = {(w['scroll'], w['slices']) for w in N['windows']} if N else set(); there = sum((w['scroll'], w['slices']) in both for w in W); mixed = f" {low(there).capitalize()} of them belong to the {low(N['asked'])} windows that were chosen one on each scroll; the two sets are not the same." if there else ''
    return [('p', f"**One single shift for the whole window.** How much of this could one shift of all windings bring, the same everywhere in the window? {n.capitalize()} finished fits with strips alone, those of the table below, were read again after each of {D['tried']} such shifts, from half a turn inwards to half a turn outwards, on the same test sheets.{mixed} The best shift is chosen with the test sheets themselves, so this is the most that one shift can bring, and no way to move a fit."),
            ('table', SHIFT_HEAD, [[w['scroll'], w['slices'], f"{w['before']:.1f}", f"{w['best_shift_turns']:+.2f} of a turn", f"{w['with_it']:.1f}", one(w, 'gain'), f"{w['step_gain']:+.1f}", one(w, 'step_beyond_it')] for w in W]),
            ('p', f"{where} (+: every point of the scan counts that much further out). Over these {n} fits the best single shift gives {g(D['gain'], D['gain_range'])} points, the last step {g(D['step_gain'], D['step_gain_range'])}, and beyond that shift {g(D['step_beyond_it'], D['step_beyond_it_range'])}; these are means over the windows, not by area.{f' Without a range: {and_(bare)}, where the test sheets lie in only two of the blocks that are drawn again.' if bare else ''} The shares after each of the {D['tried']} shifts: docs/last_step.json.")]


def sections():
    """sections.json: more sections fitted with strips and pieces together, then the last step; None as long as the file is not there"""
    return read('sections.json') if os.path.exists(os.path.join(HERE, 'sections.json')) else None


SCROLL1_TITLE = 'The last step on Scroll 1'
LAST_TITLE = 'The last step: a finished spiral fit moved onto the pieces in minutes'
def turned_end(r):
    """Where the same step leaves a fit with the pieces turned to a wrong place, and the change"""
    return f"{r['before'] + r['turned_pieces_gain']:.1f} ({r['turned_pieces_gain']:+.1f})"


LAST_HEAD = ['scroll', 'slices', 'fit with strips only', 'then the last step with the pieces', 'gain (95 % range)', 'the same step with the strips instead', 'with the pieces turned to a wrong place', 'fit with strips and pieces', 'then the last step', 'with the pieces turned to a wrong place']


def last_text(at):
    """fit/last_step.py on the end states of the fits with fibre strips (last_step.json and nine.json), in full for DETAILS.md and the page"""
    D = read('last_step.json'); N = nine(); W = [w for w in strip_windows() if w.get('strips_fit') or w.get('both_fit')]; S, T = ([w[k] for w in W if w.get(k)] for k in ('strips_fit', 'both_fit')); O = D['other_fits']; F = [r for r in S if 'moved_onto_all_strips_gain' in r]; assert all(r['gain'] > 0 and r['gain_range'][0] > 0 for w in D['windows'] for r in (w['strips_fit'], w['both_fit']))
    first = lambda s: ['-'] * 5 if not s else [f"{s['before']:.1f}", f"{s['after']:.1f}", '{:+.1f} ({:.1f} to {:.1f})'.format(s['gain'], *s['gain_range']), f"{s['moved_onto_all_strips_gain']:+.1f}" if 'moved_onto_all_strips_gain' in s else '-', turned_end(s)]; second = lambda t: ['-'] * 3 if not t else [f"{t['before']:.1f}", moved(t), turned_end(t)]
    one = len({steps_of(w) for w in W}) == 1; rows = [[w['scroll'], w['slices']] + ([] if one else [steps_of(w)]) + first(w.get('strips_fit')) + second(w.get('both_fit')) for w in W]
    what = f"`fit/last_step.py` takes the end state of a spiral fit and the pieces, and solves for one smooth shift of the windings that brings each piece closer to a single winding. Nothing is trained; 1,000 slices take 6 to 8 minutes on four processors. The figure is the same as above, on the same test sheets, which the step never reads.{browser_text('details')}"
    wide = [r['without_the_6_voxel_limit'] for r in S if 'without_the_6_voxel_limit' in r]; read_on = f' (read on {low(len(F))} windows)' if len(F) < len(S) else ''
    more = (f"Sheets come onto one winding, the surface does not only move closer to them: without the limit of 6 voxels the share rises as well{read_on}, {', '.join(f'{x:.1f} -> {y:.1f}' for x, y in wide)}. At most {max(r['folded_pct'] for r in S + T):.2f} % of the cells fold. The setting was {D['setting']}. "
            f"Fits of other kinds move less: {'; '.join('{} {} with {} {:+.1f}'.format(o['scroll'], o['slices'], o['fit'], o['gain']) for o in O)}. Every figure: docs/last_step.json{' and docs/nine.json' if N else ''}.")
    return [('p', what), ('table', LAST_HEAD[:2] + ([] if one else ['steps']) + LAST_HEAD[2:], rows), ('p', adds_text(True))] + [('p', x) for x in (nine_text(at), whence_text()) if x] + (one_shift_table() if at == 'details' else []) + [('p', more), ('p', moves_text())] + written_text(True) + [('p', on_windings(True) + ' The same step as a change to villa\'s own code, proposed there as ' + (f'[pull request 3247]({VILLA_PR})' if at == 'details' else f'pull request 3247 ({VILLA_PR})') + ', with a real example from public files: ' + ('[fit/villa](../fit/villa).' if at == 'details' else 'fit/villa.'))] + numbers_text()


def moves_text():
    """How far the last step moves the windings (last_step_moves.json)"""
    D = read('last_step_moves.json'); A = D['all']; w, v = A['windings_median_95_largest'], A['voxels_median_95_largest']; up = lambda x, n: f'{math.ceil(x * 10 ** n) / 10 ** n:.{n}f}'; assert w[2] == max(r['windings_median_95_largest'][2] for r in D['fits']) and A['over_half_a_winding_pct'] == 0 and A['not_written_pct'] < .01
    return (f"**How far it moves them.** The last step moves the windings only a little. In the {low(len(D['fits']))} fits with strips only, half of the {A['points'] / 1e6:.1f} million points read on their windings move by less than {up(w[0], 2)} of a winding ({up(v[0], 1)} voxels) and 95 % by less than {up(w[1], 2)} of a winding ({up(v[1], 0)} voxels). The largest move written is {w[2]:.2f} of a winding. "
            f"Points that would move by more than 50 voxels are not written: less than 0.01 % of them. Every figure: docs/last_step_moves.json.")


def moved(t): return '{:.1f} ({:+.1f}, {:.1f} to {:.1f})'.format(t['after'], t['gain'], *t['gain_range'])


STRIPS_TITLE = 'The pieces together with public fibre strips'
STRIPS_HEAD = ['scroll', 'slices', 'strips', 'strips and pieces', 'what the pieces add (95 % range)']


def steps_of(r):
    """The steps of the two fits of a window: one number, or, where they differ, strips alone / strips and pieces"""
    return ' / '.join(f'{v:,}' for v in dict.fromkeys(r.get(k) for k in ('strips_steps', 'together_steps')) if v)


def strips_rows(ranges=False):
    f = lambda r, k: '-' if r.get(k) is None else f'{r[k]:.1f}' + (' ({:.1f} to {:.1f})'.format(*r[k + '_range']) if ranges else ''); W = strip_windows(); s = steps_of; one = len({s(r) for r in W}) == 1
    return STRIPS_HEAD[:2] + ([] if one else ['steps']) + STRIPS_HEAD[2:], [[r['scroll'], r['slices']] + ([] if one else [s(r)]) + [f(r, 'strips'), f(r, 'together'), '-' if r.get('together_minus_strips') is None else 'not the same steps' if r['strips_steps'] != r['together_steps'] else '{:+.1f} ({:.1f} to {:.1f})'.format(r['together_minus_strips'], *r['together_minus_strips_range'])] for r in W]


def pieces_beside_strips(readme=False):
    """What the pieces add in the fit itself, beside the strips"""
    S, N = read('strips.json'), nine(); A = [r for r in strip_windows() if r.get('together_minus_strips') is not None]; B = [r for r in A if r['strips_steps'] == r['together_steps']]; k = len(A) - len(B); P = N['pieces_beside_strips']['all'] if N else dict(gain=S['pooled_together_minus_strips'], range=S['pooled_range']); a, b = P['range']; D = [r['together_minus_strips'] for r in B]; up = sum(d > 0 for d in D); n = low(len(B))
    span = f'by {min(D):.1f} to {max(D):.1f} points' if up == len(B) else f'by {min(D):+.1f} to {max(D):+.1f} points'; which = f' whose two fits had the same number of steps' if k else ''; rest = '' if not k else f"; the other {'one' if k == 1 else low(k)} {'is' if k == 1 else 'are'} in the table with both numbers of steps"
    where = f'In all {n} windows{which}' if up == len(B) else f'In {low(up)} of the {n} windows{which}'
    if readme and k and up < len(B): return f"**What the pieces add in the fit itself.** {P['gain']:+.1f} points over {n} windows together, by area in cm2 (95 % range {a:.1f} to {b:.1f}). {n.capitalize()} of these {low(len(A))} windows had the same number of steps in both fits; in {low(up)} of the {n} the share is higher with strips and pieces than with strips only ({span}; one random start each{rest})."
    return f"**What the pieces add in the fit itself.** {where} the share is higher with strips and pieces than with strips {'' if up == len(B) else 'only '}({span}; one random start each{rest}). Over all {n} together, by area in cm2, the pieces add {P['gain']:+.1f} points (95 % range {a:.1f} to {b:.1f})."


def strips_given():
    """Whose strips these are, and what was fitted with them"""
    S, N, W = read('strips.json'), nine(), strip_windows(); maker, licence, url = 'praveenperera', 'CC BY-NC 4.0', S['strips'].split(', ')[-1]; assert S['strips'] == f'AFV v2 strips, {maker}, {licence}, {url}' and (not N or N['strips'] == S['strips'])
    K = sorted({v for r in W for v in (r.get('strips_steps'), r.get('together_steps')) if v}, reverse=True); two = ' (two numbers: with the strips alone / with strips and pieces)' if any(r.get('strips_steps') and r.get('together_steps') and r['strips_steps'] != r['together_steps'] for r in W) else ''
    steps = f'{K[0]:,} steps' + (f", {and_([f'{k:,}' for k in K[1:]])} where the table says so{two}" if K[1:] else '')
    return (f"Automatic fibre strips of these scrolls are public: AFV v2 strips by {maker} ({licence}, {url}). I gave the organisers' fit the strips, and the strips together with the pieces, on {low(len(W))} windows of {scrolls_of(W)} scrolls: {steps}, one random start, the same settings, on ordinary processors.")


def cover_text():
    S, R = read('strips.json')['without_strips'], {r['scroll']: r['cm2'] for r in read('rolls.json')}; assert set(S) <= set(R)
    return f"The strip set covers {len(R) - len(S)} of the {len(R)} scans; on the other {len(S)} there are {round(sum(R[n] for n in S)):,} cm2 of pieces."


STRIPS_SHORT_TITLE, STRIPS_SHORT_HEAD = 'With public fibre strips, and the last step', ['fit with strips', 'then the last step', 'fit with strips and pieces', 'then the last step']


def strips_short():
    """The README's part on fibre strips and the last step: both in one table"""
    W = strip_windows(); head, rows = strips_rows(); k = 2 + (head[2] == 'steps'); two = lambda w, s, fit: [f'{w[s]:.1f}' if w.get(s) is not None else '-', moved(w[fit]) if w.get(fit) else '-']
    return [('p', f"{strips_given()} {cover_text()}"),
            ('p', 'The last step, `fit/last_step.py`, takes the end state of a fit and the pieces, and solves for one smooth shift of the windings that brings each piece closer to a single winding. Nothing is trained, and it never reads the test sheets. The table has the share (%) of hidden sheet area on one winding; behind the last step stand its gain and the 95 % range of the gain.'),
            ('table', head[:k] + STRIPS_SHORT_HEAD, [r[:k] + two(w, 'strips', 'strips_fit') + two(w, 'together', 'both_fit') for r, w in zip(rows, W)]),
            ('p', adds_text()), ('p', f'{moved_or_new()} {on_windings()}')] + [('p', x) for x in (nine_text(), whence_text(), pieces_beside_strips()) if x] + sections_short()


def strips_text(at):
    """The windows with fibre strips (strips.json, nine.json), in full for DETAILS.md and the page: what was done and what the pieces add"""
    S = read('strips.json'); N = nine(); W = strip_windows(); M = S['without_strips']; R = {r['scroll']: r['cm2'] for r in read('rolls.json')}; head, rows = strips_rows(True)
    more = [f"The strip set, in its version of 26 November 2026, covers {len(R) - len(M)} of the {len(R)} scans. On the other {len(M)} ({', '.join(n[5:].replace('Paris', 'Paris ') for n in M)}) there are {round(sum(R[n] for n in M)):,} cm2 of pieces.", "Changed in the strips by me: those that their maker flags were left out, the others thinned to one point every 20 voxels and cut at 10 mm and at the window. " + strips_where(),
            f"Pieces and strips are given side by side, as patches with the same weights. The test sheets are the same as in the table of prize scrolls. Every figure of these windows: docs/strips.json{' and docs/nine.json' if N else ''}."]
    given = 'Given to the fit, and the public test sheets it was read on: ' + '; '.join(f"{r['scroll'][7:]} {r['slices']}: {r['pieces_given']:,} of my patches ({r['pieces_cm2']:.0f} cm2) and {r['strips_given']:,} strips ({r['strips_cm2']:,.0f} cm2), {r['sheets']} test sheets" for r in W if 'pieces_given' in r) + '.'
    return [('p', strips_given() + ' The figure is the share (%) of hidden sheet area on one winding.'), ('table', head, rows), ('p', pieces_beside_strips()), ('p', ' '.join(more)), ('p', given), ('h3', LAST_TITLE)] + last_text(at) + sections_text(at)


SECTIONS_TITLE = 'More sections with strips and pieces'
SECTIONS_HEAD = ['scroll', 'slices', 'steps', 'test sheets', 'pieces alone, no strips', 'fit with strips', 'then the last step; with the pieces turned to a wrong place', 'fit with strips and pieces', 'then the last step; with the pieces turned to a wrong place']


def sections_text(at):
    """More sections fitted with strips and pieces together, some with the strips alone too, and then moved by the last step (sections.json, in the form of nine.json); nothing as long as the file is not there"""
    D = sections()
    if not D: return []
    W = sorted((w for w in D['windows'] if w['wave'] != 5), key=lambda w: (place(w), w['slices'])); n = low(len(W)); ends = lambda r: [int(v.replace(',', '')) for v in r['slices'].split('-')]; high = lambda r: ends(r)[1] - ends(r)[0]; name = lambda r: f"{r['scroll'][7:]} {r['slices']}"
    steps = lambda r: r.get('steps_said') or ' / '.join(f'{v:,}' for v in dict.fromkeys(r.get(k) for k in ('strips_steps', 'together_steps')) if v); K = sorted({r[k] for r in W for k in ('strips_steps', 'together_steps') if r.get(k)}); part = [r for r in W if r.get('strips') is not None]; both = [r for r in W if r.get('together') is not None]
    table = {(r['scroll'], r['slices']): r for r in read('prize.json')}; A = [a if a and a['turns'] == r['turns'] else None for r in W for a in [table.get((r['scroll'], r['slices']))]]; f = lambda r, k: '-' if r.get(k) is None else f'{r[k]:.1f}' + ' ({:.1f} to {:.1f})'.format(*r[k + '_range']); step = lambda t: f"{moved(t)}; {turned_end(t)}" if t else '-'
    rows = [[r['scroll'], r['slices'], steps(r), str(r['sheets']), '-' if not a else f"{a['with']:.1f}" + ('' if a['steps'] == (r.get('together_steps') or r.get('strips_steps')) else f" ({a['steps']:,} steps)"), f(r, 'strips'), step(r.get('strips_fit')), f(r, 'together'), step(r.get('both_fit'))] for r, a in zip(W, A)]; keep = [k for k in range(9) if k not in ([4] if not any(A) else []) + ([5, 6] if not part else [])]
    # how they were chosen, by the wave that is noted for each
    N = {int(k): v for k, v in D['asked'].items()}; two = "how far the organisers' public surface normals lie off a plain spiral round the centre line there, and how much papyrus my pieces hold"
    chosen = f"{'The sections were' if set(N) == {1} else low(N[1]).capitalize() + ' of the sections were'} chosen before any of them was fitted, by two numbers: {two}."
    here = lambda k: [r for r in W if r['wave'] == k]; known = sum((r['scroll'], r['slices']) in table for r in here(2))
    if here(2): chosen += f" Of those in the table, {low(len(here(2)))} were chosen later, with fewer steps: {low(known)} that {'stands' if known == 1 else 'stand'} in the table of prize scrolls with the pieces alone, and {low(len(here(2)) - known)} more by the same two numbers."
    if here(3): chosen += f" {low(len(here(3))).capitalize()} more {'was' if len(here(3)) == 1 else 'were'} then taken by these numbers; these may share up to 500 slices with another section."
    if N.get(4): R = [r for r in W if r['wave'] == 4]; best = lambda r: max((q for q in table.values() if q['scroll'] == r['scroll']), key=lambda q: q['with'])['slices'] == r['slices']; assert all(map(best, R)); which = ': ' + and_([name(r) for r in R]) if R else ''; chosen += f" One more was taken because of its figure with the pieces alone, the best of its scroll in the table of prize scrolls{which}."
    big = [f"{name(r)}, " + ('the large window of the table of prize scrolls' if r['wave'] == 0 else 'whose slices were fixed before its fit, not by these two numbers') for r in W if high(r) > 1000] + [f"{x}, the large window of the table of prize scrolls" for x in D['missing'] if x.split(' ')[1:] == ['11,000-12,500'] and N.get(0)]
    if big: chosen += f" {low(len(big)).capitalize()} {'is' if len(big) == 1 else 'are'} larger, 1,500 slices: {and_(big)}."
    how = (f"On {low(len(both))} more sections of {scrolls_of(W)} scrolls the fit got the strips and the pieces together, and its end state was then moved onto the pieces by the last step." + (f" On {low(len(part))} of them it was also run with the strips alone." if part else '')
           + f" {f'{K[0]:,} to {K[-1]:,} steps, in the table' if K[1:] else f'{K[0]:,} steps'}{' (two numbers: with the strips alone / with strips and pieces)' if any(' / ' in steps(r) for r in W) else ''}, one random start each, on ordinary processors. {chosen}"
           + (' The column with the pieces alone is from the table of prize scrolls, without strips and without the last step; where that fit had another number of steps than the one in the same row, its number stands beside the figure, and then the two figures do not show what the strips add.' if any(A) else ''))
    shared = lambda r, q: q['scroll'] == r['scroll'] and q['slices'] != r['slices'] and min(ends(r)[1], ends(q)[1]) > max(ends(r)[0], ends(q)[0]); others = {(q['scroll'], q['slices']): q for q in read('prize.json') + strip_windows()}; mine = {(r['scroll'], r['slices']) for r in W}
    over = [f"{name(r)} with {and_(L)}" for r in W for L in [[q['slices'] for k, q in sorted(others.items()) if k not in mine and shared(r, q)] + [q['slices'] for q in W if shared(r, q) and place(q) >= place(r) and (place(q) > place(r) or q['slices'] > r['slices'])]] if L]
    given = [r for r in W if r.get('pieces_given')]; more = (f"Some of these sections share slices with each other or with a window in another table: {'; '.join(over)}. " if over else '') + 'Given to the fit: ' + '; '.join(f"{name(r)}: {r['pieces_given']:,} of my patches ({r['pieces_cm2']:.0f} cm2) and {r['strips_given']:,} strips ({r['strips_cm2']:,.0f} cm2)" for r in given) + '. Every figure: docs/sections.json.'
    Q = [r[k]['turned_pieces_gain'] for r in W for k in ('strips_fit', 'both_fit') if r.get(k)]; turned = f"With the pieces turned to a wrong place the same step changes these fits by {span1(Q, '+')} points, {sum(Q) / len(Q):+.1f} on average." if Q else ''
    return [('h3', SECTIONS_TITLE), ('p', how), ('table', [SECTIONS_HEAD[k] for k in keep], [[r[k] for k in keep] for r in rows]), *[('p', x) for x in [turned, longer_text('details')] if x], *([('table', LONGER_HEAD, longer_rows())] if len(listed_longer()) > 3 else []), *parts_text(), *twice_text(), *spacing_text(), ('p', more)]


SPACING_HEAD = ['scroll', 'slices', 'steps', 'as it is: share', 'after the last step', 'with 0.195: share', 'after the last step', 'difference']


def spacing_text():
    """One setting of the program tried on windows of the table of longer fits (sections.json, spacing_factor), whatever came out; nothing before the first pair is over"""
    D = (sections() or {}).get('spacing_factor'); W = D['windows'] if D else []
    if not W: return []
    n = len(W); up = sum(r['difference_after'] > 0 for r in W); verdict = '' if D['better'] is None else (' So the lower value is the better setting here, by the rule set beforehand.' if D['better'] else ' So the setting stays as it is, by the rule set beforehand.')
    return [('p', f"**One setting tried.** The program's term for the distance between windings counts the windings of a density map; its factor ({D['setting']}) is {D['as_it_is']}. In {low(n)} window{'s' * (n > 1)} the {D['in_the']} were also run with {D['tried']}, a value that follows from the size of the map and was not tuned; everything else was the same. After the last step the lower value changes the share by {span1([r['difference_after'] for r in W], '+')} points" + (f", {D['mean_difference']:+.1f} on average, more in {low(up) if up else 'none'} of the {low(n)}" if n > 1 else '') + '.' + verdict + (f" Not over yet: {'; '.join(D['not_over'])}." if D['not_over'] else '')),
            ('table', SPACING_HEAD, [[r['scroll'], r['slices'], r['steps_said'], *(f'{r[k]:.1f}' for k in ('as_it_is', 'as_it_is_after', 'with_0195', 'with_0195_after')), f"{r['difference_after']:+.1f}"] for r in W])]


PARTS_HEAD = ['scroll', 'slices', 'fit', 'starts from', 'learning rate', 'the four parts alone', 'put together', 'folded', 'after the last step', 'pieces turned', 'test sheets']


def parts_text():
    """The fits that went on in four parts of the height and were put together again (sections.json, parts_of_the_height)"""
    every = (sections() or {}).get('parts_of_the_height') or []; aside = {n for w in longer() if anew(w) for n in w['lines'] if n}; L = [r for r in every if r['line'] not in aside or r.get('pieces_join_here')]
    if not L: return []
    def start(r): card = r['before_as_processors_read_it']; return f"{r['before']:.2f}" + '\u2020' * r['start_chosen_as_the_highest'] + '\u2021' * r['upright_strips_first_moved_here'] + '\u00a7' * r.get('pieces_join_here', False) + (f' ({card:.2f} on processors)' if card else '')
    def after(r): return f"{r['after_the_last_step']:.1f} ({r['gain']:+.1f}, {r['gain_range'][0]:.1f} to {r['gain_range'][1]:.1f})" if r['after_the_last_step'] else '-'
    rate = lambda r: 'from {} to {}'.format(*(f'{x:.2f}' for x in r['learning_rate'])); sheets = lambda r: f"{r['sheets']} in {low(r['blocks'])} blocks"; folds = lambda r: '-' if r['folded_pct'] is None else f"{r['folded_pct']:.2f} %"; turned = lambda r: f"{r['turned_pieces_gain']:+.1f}" if r['after_the_last_step'] else '-'
    rows = [[r['scroll'], r['slices'], r['fit'], start(r), rate(r), ', '.join(f'{x:.2f}' for x in r['each_part_alone']), f"{r['together']:.2f}", folds(r), after(r), turned(r), sheets(r)] for r in L]
    marks = [(any(r['start_chosen_as_the_highest'] for r in L), '\u2020 This start was taken because it read highest of its window at that time, before or after the last step, a choice made with the test sheets.'), (any(r['upright_strips_first_moved_here'] for r in L), '\u2021 This start had not had the upright strips moved, so two things change at once, and the gain is not that of the parts alone.'), (any(r.get('pieces_join_here') for r in L), '\u00a7 This start was fitted with the strips alone; the pieces join it in this round. The one of PHerc. 1545 had been begun anew with another distance between the sheets, 18.3 voxels instead of 11.0 (docs/sections.json).')]
    card = next((r for r in L if r['before_as_processors_read_it']), None); said = []
    if card and card['after_the_last_step']: said = [f"The start of {card['scroll']} reads {card['before']:.1f} % the way the graphics card reads it that made it, and {card['before_as_processors_read_it'] + 1e-6:.1f} % the way the processors of the parts read it; the four parts alone are at or around that, put together they have {card['together']:.1f} %, and {card['after_the_last_step']:.1f} % after the last step ({card['gain_range'][0]:.1f} to {card['gain_range'][1]:.1f}), on {card['sheets']} test sheets in {low(card['blocks'])} blocks."]
    return [('p', f"**In parts of the height.** A finished fit can go on in four parts of its height, each on a machine of its own while the rest of the window stands still: {L[0]['steps_each']} steps each, with the upright strips moved 4 voxels inwards; then the parts are put together, blended over 24 slices on both sides of a border, whatever each of them reads alone. Shares in % of the hidden sheet area; each part is read alone over the whole window, with the rest as it was; the learning rate is the share of the full one at the start and at the end of a round.{f' {low(len(every) - len(L)).capitalize()} more rounds, from fits begun anew with another distance between the sheets at the start, are in docs/sections.json.' if len(every) > len(L) else ''}"),
            ('table', PARTS_HEAD, rows), ('p', ' '.join([t for on, t in marks if on] + said)), *joined_text()]


def joined_text():
    """The two rounds in which the pieces came into a fit made with the strips alone (sections.json, pieces_join_a_strips_fit)"""
    L = (sections() or {}).get('pieces_join_a_strips_fit') or []
    if len(L) != 2: return []
    (a, b), d = L, lambda r, k: r['joined'][k] - r['start'][k]; span = lambda r, k: f"{r[k][0]:.1f} to {r[k][1]:.1f}"
    assert a['range_before'][0] > 0 > a['range_after'][0] and b['range_before'][0] < 0 and b['range_after'][0] < 0 and abs(d(a, 1)) < .05, 'the sentence is about these readings'
    return [('p', f"**On two windows the last step alone gets about as far as further fitting with the pieces.** On {a['scroll']}, {a['slices']}, a strips fit moved by the last step reads {a['start'][1]:.2f} %; the same fit, first carried on with the pieces for 625 steps in each quarter of the height and then moved, reads {a['joined'][1]:.2f} % (difference {span(a, 'range_after')}). On {b['scroll']}, {b['slices']}, it is {b['start'][1]:.2f} and {b['joined'][1]:.2f} % ({span(b, 'range_after')}). Before the last step the further fitting gives {d(a, 0):+.1f} ({span(a, 'range_before')}) and {d(b, 0):+.1f} ({span(b, 'range_before')}).")]


def twice_text():
    """The fit that was made twice side by side on a graphics card, once with the upright strips moved (sections.json, same_fit_twice)"""
    r = (sections() or {}).get('same_fit_twice')
    return [('p', f"**The same fit twice.** {r['scroll']}, {r['slices']}, was fitted twice side by side on one graphics card, strips alone, {r['steps']:,} steps, with nothing different but the upright strips: {r['as_published']:.1f} % with the strips as published, {r['upright_strips_moved']:.1f} % with the upright ones moved ({r['difference']:+.1f}, {r['range'][0]:.1f} to {r['range'][1]:.1f}; {r['sheets']} test sheets in {low(r['blocks'])} blocks).")] if r else []


BEST_LONGER = {'PHerc. 0358': 75, 'PHerc. 0800': 81, 'PHerc. 1203': 79}          # a sentence of its own in the README for the longer fit of these scrolls, if it reads at least that after the last step and more than every other fit of the scroll on the page


def best_fit(scroll):
    """The longer fit of that scroll -> its row and its arm; None as long as the condition does not hold"""
    A = [(r[k]['after'], r, k, r.get('wave') == 5) for r in all_windows() + longer() for k in ('strips_fit', 'both_fit') if r['scroll'] == scroll and r.get(k)]
    if not A: return None
    after, r, k, long = max(A, key=lambda x: x[0]); return (r, k) if long and after >= BEST_LONGER[scroll] else None


def best_longer(scroll):
    """That sentence; '' as long as the condition does not hold"""
    if not best_fit(scroll): return ''
    r, k = best_fit(scroll); t = r[k]; after = t['after']; share = r['strips' if k == 'strips_fit' else 'together']; S = [x[0]['sheets'] for x in map(best_fit, BEST_LONGER) if x]
    steps = r['strips_steps' if k == 'strips_fit' else 'together_steps']; inwards = 'the upright strips moved 4 voxels inwards'; said = r.get('steps_said') or f'{steps:,}'; head, comma, tail = said.partition(', all with'); card = ' on a graphics card' if 'card' in r['computed_on'] else ''
    how = (re.sub(r'^([0-9,]+) with', r'\1 steps with', head) if re.match(r'[0-9,]+ with', head) else head.replace(', then', ' steps, then', 1) if ', then' in head else head.replace(',', ' steps,', 1) if ', from step' in head else head + ' steps') + card + comma + tail; how = how.replace(inwards, inwards + ' (the shift that villa offers for upright fibres)', 1)
    few = f" in {low(r['blocks'])} blocks, {r['cm2']:.1f} cm2" if r['sheets'] < 100 else f", {r['cm2']:.1f} cm2, the largest test of these {low(len(S))}" if S[2:] and r['sheets'] == max(S) else ''
    return f"**{scroll}:** in slices {r['slices']} a fit with {'the strips alone' if k == 'strips_fit' else 'strips and pieces'}, {how}, has {share:.1f} % of the hidden sheet area on one winding, and {after:.1f} % after the last step moved it onto the pieces ({t['gain']:+.1f}, {t['gain_range'][0]:.1f} to {t['gain_range'][1]:.1f}; {r['sheets']} test sheets{few})."


def sections_line():
    """The sections of sections.json in one or two sentences, for the README and the form; '' as long as the file is not there"""
    D = sections()
    if not D: return ''
    W = [r for r in D['windows'] if r.get('together') is not None and r['wave'] != 5]; A = [r['both_fit'] for r in W if r.get('both_fit')]; P = [r['strips_fit'] for r in alone_sections()]; K = sorted({r['together_steps'] for r in W}); whole = lambda v: (f'{min(v):.0f} to ' if round(min(v)) < round(max(v)) else '') + f'{max(v):.0f} %'
    return (f"{low(len(W)).capitalize()} more sections of {scrolls_of(W)} scrolls were fitted with strips and pieces together ({f'{K[0]:,} to {K[-1]:,}' if K[1:] else f'{K[0]:,}'} steps): {whole([r['together'] for r in W])} of the hidden sheet area on one winding after the fit"
            + (f", {whole([r['after'] for r in A])} after the last step, which {adds([r['gain'] for r in A])}." if A else '.')
            + (f" {low(len(P)).capitalize()} of these sections were fitted with the strips alone too: there the last step {adds([r['gain'] for r in P])}, {D['last_step_on_strips_fits']['gain']:+.1f} over them together, by area in cm2." if P else ''))


def sections_short():
    """One paragraph of the README for the sections of sections.json; their table stands in DETAILS.md"""
    x = sections_line(); return [('p', f"{x.replace(' more sections', ' more sections**', 1).join(['**', ''])} How they were chosen, and every one of them: [docs/DETAILS.md](docs/DETAILS.md#more-sections-with-strips-and-pieces).")] + [('p', y) for y in [longer_text(), *map(best_longer, BEST_LONGER)] if y] if x else []


VILLA_PR = 'https://github.com/ScrollPrize/villa/pull/3247'          # sent on 1 January 2027, open
CLAIMS_TITLE = 'What is claimed, and how to check it'
CLAIMS_HEAD = ['what is claimed', 'number', 'file that holds it', 'command that checks it']
CLAIMS_TEXT = ('`python check_claims.py` goes through this table in a few minutes on an ordinary laptop and says for every line OK, NOT OK or NOT CHECKED HERE, with the reason. Where the file is a json file, docs/build.py counts the number from it. The packs come first: `python packs/get.py PHerc1218 PHerc0009B` puts these two into the folder `pieces`. '
               'The marks of Scroll 1 are not in this repository: in that line the program only holds the printed figures against the json file.')

ONE_WAY = '`python fit/unroll.py PHerc1218 --z 9500` makes such a fit from public files and moves it onto the pieces, with `--only strips` the one without them (hours each; --z and the name give another window); '


def example():
    """The window whose finished fit is fetched by its name (fit/finished.json) and moved with one command: the first of these two that is there -> its row in last_step.json, its name, its files"""
    with open(os.path.join(HERE, '..', 'fit', 'finished.json'), encoding='utf-8') as f: F = json.load(f)['fits']
    W = {f"{w['scroll'].replace('. ', '')}_z{w['slices'].split('-')[0].replace(',', '')}_strips": w for w in read('last_step.json')['windows']}; name = next(n for n in ('PHerc1218_z14500_strips', 'PHerc1218_z9500_strips') if n in F); return W[name], name, F[name]


def last_claim():
    """Its figures in the claims table"""
    w = example()[0]; r = w['strips_fit']; return f"{w['scroll']}, slices {w['slices']}: {r['before']:.1f} -> {r['after']:.1f} % of the hidden sheet area on one winding; {r['turned_pieces_gain']:+.1f} with the pieces turned to a wrong place"


LAST_INSTALL = ['pip install torch --extra-index-url https://download.pytorch.org/whl/cpu', 'pip install numpy scipy numba einops pillow tqdm pyarrow huggingface_hub']


def one_command():
    """The command that moves the finished fit of the example, and what it must print (last_step.json)"""
    w, name, F = example(); r = w['strips_fit']; return dict(command=f'python fit/last_step.py {name} --score --control --out moved', mb=round(sum(F[k]['megabytes'] for k in ('state', 'pieces'))), prints=f"{r['before']:.2f} -> {r['after']:.2f}", turned=f"{r['before']:.2f} -> {r['before'] + r['turned_pieces_gain']:.2f}")


def browser_text(at='top'):
    """The same example as a notebook that anybody can run in the browser: docs/example.json holds its address and what it printed; without that file nothing is said. What it printed must be what the command prints"""
    if not os.path.exists(os.path.join(HERE, 'example.json')): return ''
    e, c = read('example.json'), one_command(); assert c['prints'] == f"{e['before']:.2f} -> {e['after']:.2f}" and c['turned'] == f"{e['before']:.2f} -> {e['turned']:.2f}"; w, _, _ = example(); a, b = w['slices'].split('-')
    if at == 'form': return f" In the browser, {e['minutes']} minutes: {e['page']}"
    if at == 'details': return f" The example of the README, {w['scroll']}, slices {a} to {b}, also runs in the browser, as a notebook on Kaggle: {e['page']} (about {e['minutes']} minutes; it prints {c['prints']}, and {c['turned']} for the turned pieces)."
    return f"**Run it in the browser:** {e['page']}, about {e['minutes']} minutes, no graphics card: {e['before']:.1f} to {e['after']:.1f} % on {w['scroll']}, slices {a} to {b}, and the control with the pieces turned to a wrong place ({e['turned']:.1f} %). It is a notebook on Kaggle: to read it, nothing is needed; to run it, a free account with a verified phone number."


OWN_FIT = 'python fit/last_step.py CHECKPOINT --umbilicus umbilicus.json --pieces pieces/PHerc1218.parquet --out moved_mine'
LAST_TIME = '6 to 8 minutes for the step, 12 with the download, the scoring and the control'


def villa_text(short=False):
    """The step as a change to villa: one line for the README, in full for DETAILS.md"""
    v = next(r for r in read('last_step_villa.json')['fits'] if (r['scroll'], r['slices'], r['fit_with']) == ('PHerc. 1218', '14,500-15,500', 'strips'))
    if short: return f"**As a change to villa:** [fit/villa](fit/villa), proposed to villa as [pull request 3247]({VILLA_PR}): it writes an ordinary checkpoint, with which the fit above goes from {v['before']:.1f} to {v['after']:.1f} % ([details]({MORE}{anchor(LAST_TITLE)}))."
    return f"**As a change to villa:** [fit/villa](fit/villa) holds the step as one patch file for villa's `spiral-fitting`, for its main of 31 December 2026: a program, `refine_spiral_checkpoint.py`, with a test and a section for the README there. It reads a finished checkpoint and a folder of tifxyz patches and writes an ordinary checkpoint, so villa's other programs can go on with it. It is proposed to villa as [pull request 3247]({VILLA_PR}). A checkpoint holds the shift only at the windings: with it the fit above goes from {v['before']:.1f} to {v['after']:.1f} %, with `fit/last_step.py`, which shifts every point, to {v['after_by_last_step_py']:.1f} %."


def finer_example(c):
    """One paragraph: the same example with the finer pass"""
    x = finer()['example']; assert c['prints'].split(' -> ')[0] == f"{x['before']:.2f}"; words = c['command'].split(' --out')[0]
    return f"**With the finer pass:** `{words} --finer --out moved_finer` must print {x['before']:.2f} -> {x['after']:.2f}, and {x['before']:.2f} -> {x['turned']:.2f} for the turned pieces. It takes about half as long again (18 minutes instead of 13 on the same machine, with the scoring and the control). The program that made the readings of its table, with both passes, both controls and every test sheet, used at most 6.9 GB of memory. Without the option nothing changes."


def try_text():
    """README, "Move a fit that you already have onto the pieces": the commands and what goes in and comes out"""
    c = one_command(); v = next(r for r in read('last_step_villa.json')['fits'] if (r['scroll'], r['slices'], r['fit_with']) == ('PHerc. 1218', '14,500-15,500', 'strips')); assert c['prints'] == f"{v['before']:.2f} -> {v['after_by_last_step_py']:.2f}"
    return written([('pre', '\n'.join(LAST_INSTALL + [c['command'], OWN_FIT])),
        ('p', f"**The third line needs no fit of your own.** It fetches a finished fit with fibre strips and the pieces of its window ({c['mb']} MB), moves the fit onto them and reads the public test sheets before and after. It must print `test sheets {c['prints']}`, and {c['turned']} for the same pieces turned by half a turn around the centre line. The last line is for a fit that you have:"), *([('p', finer_example(c))] if finer() else []),
        ('ul', ["**In:** a checkpoint of the organisers' `fit_spiral.py` with its umbilicus (control points in voxels of the fitted scan), or the `state.npz` of `fit/fit_scroll.py --cpu`, then without `--umbilicus`; and the pieces of the same scan. The organisers' code is fetched with git, at the commit that all fits here were made with; `--villa FOLDER` takes yours.",
                f"**Out:** `windings.zip`, every winding as a tifxyz folder with a point every 10 voxels; {numbers_short()}; `shift.npz` and `last_step.json`.",
                f"**Time:** {LAST_TIME}, for 1,000 slices on four processors with 6 GB of free memory. Nothing is trained. Where more than 0.5 % of the cells would fold or nearly do, they are held open at a quarter of their height{held_text()}; above 5 % nothing is written.",
                villa_text(True)])])


def check_text():
    """README, "How to check this": the last step itself"""
    c = one_command(); return '\n'.join(['6. With 12 minutes more on four processors, git and 6 GB of free memory, still without a graphics card: the last step itself.', '', *['       ' + x for x in LAST_INSTALL + [c['command']]], '', f"   It fetches a finished fit that had fibre strips and none of my pieces, and the pieces of its window ({c['mb']} MB), then the organisers' code and the public test sheets. It must print `test sheets {c['prints']}`; for the control, every piece turned by half a turn around the centre line, {c['turned']}."])


def nine_claim():
    """The windows of nine.json in the table of claims; '' until they are there"""
    N = nine(); R = [w['strips_fit'] for w in N['windows'] if w.get('strips_fit')] if N else []
    if not R: return ''
    s = N['last_step_on_strips_fits']['these']; up = sum(r['gain'] > 0 for r in R); return f"{up} of {len(R)} windows on {len(R)} scrolls: {span1([r['gain'] for r in R], '+')} points, {s['gain']:+.1f} over {'them' if s['windows'] == len(R) else low(s['windows']) + ' of them'} together, by area in cm2 (95 % range {s['range'][0]:.1f} to {s['range'][1]:.1f})"


def strips_claim():
    P = read('strips.json'); N = nine(); q = N['pieces_beside_strips']['all'] if N else dict(gain=P['pooled_together_minus_strips'], range=P['pooled_range']); B = [r for r in strip_windows() if r.get('together_minus_strips') is not None]; return f"{q['gain']:+.1f} points over {low(q.get('windows', len(B)))} windows together, by area in cm2 (95 % range {q['range'][0]:.1f} to {q['range'][1]:.1f})"


def tests_here():
    """How many tests there are, and how many of them need torch"""
    tests = torch = 0
    for name in sorted(os.listdir(os.path.join(HERE, '..', 'tests'))):
        if name.endswith('.py'):
            with open(os.path.join(HERE, '..', 'tests', name), encoding='utf-8') as f: s = f.read(); k = len(re.findall(r'^def test_', s, re.M)); tests += k; torch += k * ("importorskip('torch')" in s or 'import test_last_step' in s)
    return tests, torch


def claims():
    """One row a claim: the claim, its number counted from the json files, the file, and the command that checks it"""
    P, A, M, C, R, I = (read(f + '.json') for f in ('prize', 'prize_again', 'machines', 'recuts', 'rolls', 'inputs_made')); span = lambda v: f'{min(v):+.1f} to {max(v):+.1f}'; F = 'python fit/fit_scroll.py PHerc1218 pieces/PHerc1218.parquet'
    with open(os.path.join(HERE, '..', 'packs', 'packs.json'), encoding='utf-8') as f: gb = sum(r['megabytes'] for r in json.load(f)['files']) / 1000
    tests, torch = tests_here()
    n = lambda L: len({(r['scroll'], r['slices']) for r in L}); up = lambda L: n([r for r in L if r['gain'] > 0]); d = [r['processors'] - r['graphics_card'] for r in M]; stored = sum(r['in_villas_store'] != 'not tried' for r in I); whole = [r['found'] for r in C]
    return [["With the pieces the organisers' spiral fit lays more hidden sheet area on one winding", f"{up(P)} of {n(P)} windows on {len({r['scroll'] for r in P})} prize scrolls: {span([r['gain'] for r in P])} points; two of the windows overlap", 'docs/prize.json', f'`{F}` (runs one of the {n(P)} windows again, without and with, 35 minutes on two T4 cards; --z gives another)'],
            ['So do whole test sheets', '{2:,} -> {3:,} of {1:,} have at least half of their area on one winding, {4} -> {5} at least 90 %; {8:,} reach half only with the pieces, {9} only without'.format(*whole_sums(), *whole_turned()), 'docs/whole_sheets.json', f'`{F}`; counts per sheet: atlas_*_10000.npz in its output'],
            ['Also where the sheets lie closest together (the closest third of each window\'s test sheets)', '{} of {} windows gain (the overlapping one counted once); on average {:.1f} -> {:.1f}'.format(sum(r['closest'][1] > r['closest'][0] for r in pressed()[1]), len(pressed()[1]), pressed()[0]['closest']['without'], pressed()[0]['closest']['with']), 'docs/pressed.json', f'`{F}`; the middle and the share of every test sheet are in the same two files, the density is the map the fit reads'],
            *([['The last step moves a finished spiral fit onto the pieces, in minutes', last_claim(), 'docs/last_step.json', ', '.join(f'`{x}`' for x in LAST_INSTALL + [one_command()['command']]) + f" (12 minutes on four processors; needs git and no graphics card; prints {one_command()['prints']}, and for the turned pieces {one_command()['turned']})"]] if os.path.exists(os.path.join(HERE, '..', 'fit', 'finished.json')) else []),
            ['With public fibre strips in the fit the pieces still add to it', strips_claim(), 'docs/strips.json', ONE_WAY + '`python check_claims.py --quick` counts the tables again from this file'],
            *([['The last step adds to finished fits with fibre strips on more scrolls too', nine_claim(), 'docs/nine.json', ONE_WAY + '`python check_claims.py --quick` counts the tables again from this file']] if nine_claim() else []),
            ["On Scroll 1 the pieces give the fit more than the organisers' automatic fibre traces, judged by hidden marks that people made", and_(['{:.1f} against {:.1f}'.format(r['pieces'], r['traces']) for r in read('inputs.json')]) + ' % of the points right, mean of three kinds', 'docs/inputs.json', '`python check_claims.py --quick` counts the tables of Scroll 1 again from this file'],
            ['The bare fit gains again from another random start', f"in {'all' if up(A) == n(A) else f'{up(A)} of the'} {n(A)} windows that were fitted again: {span([r['gain'] for r in A])} points; {low(len(again_other_way()))} of them in the other turning direction than in the table", 'docs/prize_again.json', f'`{F} --z 9500 --cpu --seed 2 --arm pieces --out again`, then with `--arm none --out again_none` (hours each)'],
            ['On graphics cards and on ordinary processors the figures lie close together', f'{len(d)} fits, processors minus card: {span(d)} points, {sum(d) / len(d):+.1f} in the mean', 'docs/machines.json', f'`{F} --cpu --arm pieces --out cpu` (7 to 27 hours on four cores)'],
            ['Pieces are ready for whole scrolls', f"{len(R)} scans, {round(sum(r['cm2'] for r in R)):,} cm2 in {sum(r['patches'] for r in R):,} patches", 'docs/rolls.json', f'`python packs/get.py --all`, then `python packs/check.py pieces` ({gb:.1f} GB)'],
            ['Pieces mostly keep to one sheet, read on public test sheets that I did not make', '{2:.1f} % of the point pairs 1-2 mm apart on one piece have slipped off the sheet ({0} scrolls), {4:.1f} % of those 3-4 mm apart ({3} scrolls), averaged by area'.format(*average()), 'docs/rolls.json', '`python packs/errors.py pieces/PHercMAN5.parquet` (15 MB of test sheets, half a minute); all packs: `python packs/errors.py pieces` (9.6 GB of test sheets, 36 minutes on four processors)'],
            ['This code cuts the published pieces again', f"{len(C)} whole scrolls, {round(sum(r['pack_cm2'] for r in C)):,} cm2: {min(whole):.1f} to {max(whole):.1f} % of their points", 'docs/recuts.json', 'with Python 3.12: `pip install . -r versions-of-the-packs.txt`, `cleanpieces PHerc0009B --whole --jobs 4` (84 minutes on four processors), `python packs/check.py pieces/PHerc0009B.parquet --cut out/PHerc0009B_whole`'],
            ['The packs can be carried into the new volumes of 23 December 2026, with publicly available maps', f"{sum(bool(r['new_volume']) for r in frames()['packs'])} of {len(R)} scrolls have a map; {len(new_packs())} passed my check and lie ready", 'packs/frames.json', '`python packs/carry.py pieces/PHerc1218.parquet --try` (5,000 points there and back, seconds)'],
            ['Carried pieces lie on the same papyrus there: the scan read across the sheet in both volumes', f"correlation {new_span('alike_carried')} at the carried places, {new_span('alike_old_numbers')} at the old numbers, {len(read('new_volumes.json'))} scrolls", 'docs/new_volumes.json', '`pip install "vc-delta3d[zarr]" s3fs aiohttp`, `python packs/check_new_volumes.py pieces/PHerc1218.parquet --carried carried/PHerc1218.parquet --patches 200` with the pack from carry.py or from the set (about five minutes; docs/new_volumes.json names the --lot)'],
            ['What the fit reads can be made for every scroll of the prize list', f"{len(I)} of {len(PRIZE_SCROLLS)}; taken into villa's store without a problem: {stored} of {stored} tried", 'docs/inputs_made.json', '`python fit/make_inputs.py pieces/PHerc1218.parquet --z 14500:15500 --out DATASET` (45 minutes on four processors)'],
            ['One block, cut on a Linux server and on a Windows laptop, comes out nearly the same', 'clean area 0.2 % apart, area of the grids 3.0 %', 'tests/test_reference_block.py', '`python -m pytest -s tests/test_reference_block.py` (about a minute)'],
            ['The package, the downloads and the fit scripts do what they say on made-up sheets and two real blocks', f'{tests} tests, all pass ({torch} of them need torch)', 'tests/', '`python -m pytest tests` (about three minutes)']]


def markdown(head, rows):
    return '\n'.join('| ' + ' | '.join(list(r) + [''] * (len(head) - len(r))) + ' |' for r in [head, ['---'] * len(head)] + rows)          # a row of one cell: a heading over the rows below it


def rich(text):
    """**bold** and `code` as the page writes them"""
    return CODE.sub(lambda m: '<code>' + ' '.join(f'<span>{w}</span>' for w in m[1].split(' ')) + '</code>', BOLD.sub(r'<b>\1</b>', html.escape(text)))


def table(head, rows):
    cells = lambda r, t: '<tr>' + ''.join(f'<{t}>{rich(c)}</{t}>' for c in r) + '</tr>'
    return '<table>\n' + cells(head, 'th') + '\n' + '\n'.join(cells(r, 'td') if len(r) == len(head) else f'<tr><td colspan="{len(head)}">{rich(r[0])}</td></tr>' for r in rows) + '\n</table>'


def between(text, name, body):
    out, n = re.subn(f'(<!-- {name} -->\n).*?(<!-- /{name} -->)', lambda m: m[1] + body + '\n' + m[2], text, flags=re.S)
    assert n == 1, f'the file lacks the place for {name}'
    return out


INPUT_ROWS = [('model', "the organisers' winding model"), ('traces', "winding model and the organisers' automatic fibre traces"), ('pieces', 'winding model and the pieces')]
INPUT_KINDS = ['same-winding arcs', 'relative-winding marks', 'hand-traced fibres']


def each_kind_rises(): return all(p > m for r in read('inputs.json') for p, m in zip(r['arcs_marks_fibres']['pieces'], r['arcs_marks_fibres']['model']))


MARKS = [('model', "the organisers' winding model"), ('traces', "the model and the organisers' automatic fibre traces"), ('pieces', 'the model and the pieces')]


def marks_table():
    """Scroll 1 read by the marks that people made (inputs.json): what the fit got, both windows side by side"""
    I = read('inputs.json'); assert each_kind_rises() and all(r['pieces'] > r['traces'] > r['model'] and r['pieces_minus_traces'][1] > 0 for r in I)
    return ['what the fit got'] + [r['window'] for r in I], [[name] + [f'**{r[k]:.1f}**' if k == 'pieces' else f'{r[k]:.1f}' for r in I] for k, name in MARKS]


def marks_gain():
    """What the pieces give more than the organisers' fibre traces in the same place, both windows, in whole points; the ranges stand in DETAILS.md"""
    return and_([f"{r['pieces_minus_traces'][0]:.0f}" for r in read('inputs.json')]) + ' points'


def inputs_short():
    """The README's table and words on the fits of Scroll 1 with the winding model, the traces and the pieces (inputs.json)"""
    assert each_kind_rises(); return [('table', *marks_table()), ('p', f"The traces went in as strips of sheet 1.2 mm wide along each fibre; near-copies of the hidden fibres were left out. In the place of the traces the pieces give {marks_gain()} more in the mean of the three. With the pieces each of the three kinds rises against the winding model alone, in both windows. The window at 8,000, and how it is read, was written down before its fits ran. Every kind by itself, for all fits, and the ranges: [docs/DETAILS.md](docs/DETAILS.md#scroll-1-by-the-three-kinds-of-hidden-points).")]


STEP1_HEAD = ['what the fit got', 'slices', 'the fit', 'then the last step', 'gain (95 % range)', 'gain with the same pieces turned by half a turn']


def more_scroll1(BOTH, joint, STRIPS=()):
    """The fits of Scroll 1 with the hand-checked patches and the traces after the one at 9,900, and the same with public strips. joint: the new windows together, their marks counted as one"""
    v = lambda x: f'{x:.2f}' if abs(x) < .05 else f'{x:.1f}'; span = lambda g, s='+': (f'{g[0]:+.1f}' if s else f'{g[0]:.1f}') + f' ({v(g[1])} to {v(g[2])})'; low_ = lambda r: r['slices'].split('-')[0]; N = [r for r in BOTH if low_(r) != '9,900']; assert len(BOTH) - len(N) == 1
    if not N: return ''
    return (f"Of the fits in which the turned pieces gain nothing the one with the hand-checked patches and the traces at 9,900 gained the most, so the same fit was made again at {and_([low_(r) for r in N])}, where the step was new. "
            + ''.join(f"At {low_(r)} {r['last_step']['folded_pct']:.2f} % of the cells fold or nearly do. " for r in N if r['last_step']['folded_pct'] > .5)
            + ''.join(f"Since then the program holds such cells open: at {low_(r)} the mean is {r['last_step']['held_open']['mean']:.2f}{' as before' if r['last_step']['held_open']['mean'] == round(r['last_step']['mean'], 2) else ''}, no cell thinner than a quarter of its height. " for r in N if 'held_open' in r['last_step'])
            + ''.join(f"At {low_(r)} there are only {r['marks']['arcs']} hidden arcs and {r['marks']['marks']} relative-winding marks, so the ranges there are wide. " for r in N if r['marks']['arcs'] < 20)
            + (f"Both new windows with the traces together, their marks counted as one: {joint['fit']['mean']:.1f}, after the last step {joint['last_step']['mean']:.1f}, {span(joint['last_step']['gain'])}; with the turned pieces {span(joint['turned']['gain'])}; the difference {span(joint['step_minus_turned'], '')}. " if joint and N[1:] else '')
            + ''.join(f"The fit at {low_(r)} was made once more with public fibre strips in place of the traces: the gain is {span(r['last_step']['gain'], '')} and the difference to the best constant shift {span(r['best_constant']['step_minus_it'], '')}. " for r in STRIPS))


def step1(short=False):
    """fit/last_step.py on finished fits of Scroll 1, read by the marks that people made (last_step_scroll1.json): a table and what limits it for the README, in full for DETAILS.md and the page"""
    D = read('last_step_scroll1.json'); F = D['fits']; v = lambda x: f'{x:.2f}' if abs(x) < .05 else f'{x:.1f}'; span = lambda g, s='+': (f'{g[0]:+.1f}' if s else f'{g[0]:.1f}') + f' ({v(g[1])} to {v(g[2])})'; of = lambda what: [r for r in F if r['fit_got'] == what]; T, HAND, BOTH, STRIPS, OWN = (of(x) for x in ('the automatic fibre traces', 'the hand-checked patches', SCROLL1_BOTH, SCROLL1_STRIPS, 'the pieces')); H, = HAND; new, old = T; low_ = lambda r: r['slices'].split('-')[0]
    assert len(F) == len(T + HAND + BOTH + STRIPS + OWN) and len(OWN) < 2 and all(r['last_step']['gain'][1] > 0 and r['step_minus_turned'][1] > 0 for r in T + HAND + OWN) and all(r['turned']['gain'][0] <= 1 and r['last_step']['folded_pct'] <= .5 for r in OWN) and (low_(new), low_(old)) == ('8,000', '9,900'); Z = {low_(r): r for r in sorted(F, key=lambda r: int(low_(r).replace(',', '')))}; fresh = [z for z in Z if z != low_(old)]; fresh = f"the window{'s' * (len(fresh) > 1)} at {and_(fresh)} {'were' if fresh[1:] else 'was'} new to them"
    only = f"In the two fits with the traces alone the same pieces turned by half a turn around the scroll gain as well ({new['turned']['gain'][0]:+.1f} and {old['turned']['gain'][0]:+.1f}), so there only the difference counts: {span(new['step_minus_turned'], '')} at {low_(new)} and {span(old['step_minus_turned'], '')} at {low_(old)}."
    head = [('h3', SCROLL1_TITLE), ('table', STEP1_HEAD, [[r['fit_got'], r['slices'], f"{r['fit']['mean']:.1f}", f"{r['last_step']['mean']:.1f}", span(r['last_step']['gain']), span(r['turned']['gain'])] for r in F])]
    if short: return head + [('p', f"All these fits were finished before the step ran, and the step never saw the marks. In the two fits with the traces alone the turned pieces gain as well ({new['turned']['gain'][0]:+.1f} and {old['turned']['gain'][0]:+.1f}); there only the difference counts: {span(new['step_minus_turned'], '')} at {low_(new)} and {span(old['step_minus_turned'], '')} at {low_(old)}. "
                             f"The fit with the traces at {low_(new)} lies a little to one side of the marks: one constant shift of {new['best_constant']['turns']:.2f} of a turn, chosen with the marks, already gives {new['best_constant']['mean']:.1f} there; the step reaches {new['last_step']['mean']:.1f} without them. "
                             f"The step and its setting were worked out at {low_(old)}, on another fit and with a look at the marks there; {'the other windows were' if len(Z) > 2 else f'the window at {low_(new)} was'} new to it. In full: [docs/DETAILS.md](docs/DETAILS.md#the-last-step-on-scroll-1).")]
    count = lambda r: f"{r['marks']['arcs']} same-winding arcs, {r['marks']['marks']} relative-winding marks and {r['marks']['fibres']} hand-traced fibres at {low_(r)} ({r['points']:,} points)"; kinds = lambda m: [f'{m[k]:.1f}' for k in ('mean', 'arcs', 'marks', 'fibres')]; fold = lambda m: f"{m['folded_pct']:.2f} %"; C = [r for r in F if r['best_constant']['turns']]; angle = lambda r: ', '.join(f"{r['turned_by'][a]:+.1f}" for a in ('90', '120', '180', '240', '270')); turned = '; '.join(f"the fit with {r['fit_got']} at {low_(r)} by {angle(r)}" for r in F)
    pieces = and_([f"{r['pieces']:,} at {z}" for z, r in Z.items()]); late = ''.join(f"The fit with {r['fit_got']} at {low_(r)} is read at step {r['steps']:,}, its last saved one. " for r in F if r['steps'] != 30000)
    N_ = [f"{r['fit_got']}{' alone' if r is H else ''} at {low_(r)}" for r in F if not r['best_constant']['turns']]; no_shift = f" In the fit{'s' * (len(N_) > 1)} with {and_(N_)} none of them is better than no shift at all." if N_ else ''
    return head[:1] + [('p', f"**What was read.** On this page: {low(len(F))} finished fits of Scroll 1 (PHerc. Paris 4), made with the organisers' spiral fit and their winding model, 30,000 steps, the same settings, one random start each. They differ in what else they got: the organisers' automatic fibre traces (near-copies of hidden fibres left out), the patches that their people checked by hand, {'both of these, ' + (STRIPS_FROM if STRIPS else '') + 'or my pieces' if OWN else 'or both'}. {late}{'My pieces are in one of them only; there the step gets the same pieces that the fit already had' if OWN else 'My pieces are in none of them'}. "
             f"Then `fit/last_step.py` with its published setting and all pieces of the window ({pieces}), once for each fit. As a control the same pieces are turned by half a turn around the scroll's centre line. Every fit was first read unmoved and gave its known figure again."),
            ('p', f"The hidden human points: {', '.join(count(r) for r in Z.values())}. A point is right within 0.45 of a winding and 6 voxels. The ranges draw whole marks again, 4,000 times."),
            ('table', ['what the fit got', 'slices', 'read', 'mean', 'arcs', 'marks', 'fibres', 'folded cells'], [x for r in F for x in ([r['fit_got'], r['slices'], 'the fit'] + kinds(r['fit']) + ['-'], ['', '', 'then the last step'] + kinds(r['last_step']) + [fold(r['last_step'])], ['', '', 'pieces turned'] + kinds(r['turned']) + [fold(r['turned'])])]),
            ('p', f"The gain is in the arcs and the relative-winding marks. The hand-traced fibres change by {span1([r['last_step']['fibres'] - r['fit']['fibres'] for r in F], '+')} points. {only}"),
            *[('p', x) for x in [nearest_text()] if x],
            ('table', ['what the fit got', 'slices', 'gain (95 % range)', 'pieces turned', 'the difference'], [[r['fit_got'], r['slices'], span(r['last_step']['gain']), span(r['turned']['gain']), span(r['step_minus_turned'], '')] for r in F]),
            ('p', f"**More on these fits.** {more_scroll1(BOTH, D['new_windows_together'], STRIPS)}The differences in the last column were worked out after the reading."),
            ('p', f"**Other wrong places.** The pieces turned by 90, 120, 180, 240 and 270 degrees change {turned} points."),
            ('p', f"**One shift for the whole fit.** Of 21 constant shifts between half a turn inward and half a turn outward, the best one was chosen with the marks themselves, which the last step never sees.{no_shift}"),
            ('table', ['what the fit got', 'slices', 'best constant shift', 'gives', 'the last step gives', 'the difference (95 % range)'], [[r['fit_got'], r['slices'], f"{r['best_constant']['turns']:.2f} of a turn", f"{r['best_constant']['mean']:.1f}", f"{r['last_step']['mean']:.1f}", span(r['best_constant']['step_minus_it'], '')] for r in C]),
            ('p', f"In the fit with the traces at {low_(new)} a constant shift of 0.05 of a turn already gives {new['constant_of_005']:.1f}."),
            ('p', f"**Where the step comes from.** It was worked out on this scroll at 9,900 to 10,900, on a fit from my pieces and the automatic fibre traces. Its setting is one of 1,000 tried there; it was chosen by the automatic fibres, and the hidden marks of that window were read for the best twenty before it was fixed. {fresh[:1].upper() + fresh[1:]}."),
            ('p', f"**What it covers.** One random start for each fit; {low(len(Z))} heights of one scroll; the hand-checked patches alone at 9,900 only. Every figure: docs/last_step_scroll1.json.")]


def input_kinds():
    """Both windows of inputs.json by the three kinds of hidden points; a mean is the mean of its three"""
    I = read('inputs.json'); rows = []; assert each_kind_rises()
    for r in I:
        for k, name in INPUT_ROWS: K = r['arcs_marks_fibres'][k]; assert abs(sum(K) / 3 - r[k]) < .06, (r['window'], k); rows.append([r['window'], name, f'{r[k]:.1f}'] + [f'{v:.1f}' for v in K])
    return ['window', 'what the fit gets', 'mean'] + INPUT_KINDS, rows, f"In the two windows the pieces have {' and '.join(str(r['cm2_pieces']) for r in I)} cm2 of papyrus, the traces {' and '.join(format(r['cm2_traces'], ',') for r in I)}. The traces went in as narrow strips of sheet, 1.2 mm wide, laid along each fibre; near-copies of the hidden fibres were left out. Pieces less traces, in the mean of the three kinds: {and_(['{:.1f} points ({}{:.1f} to {:.1f})'.format(r['pieces_minus_traces'][0], '' if i else 'before rounding; 5 to 95 %: ', *r['pieces_minus_traces'][1:]) for i, r in enumerate(I)])}. Every figure measured on Scroll 1: docs/inputs.json."


# The README says in short what DETAILS.md has in full. What stood in the README before stands in DETAILS.md word for word, in the parts that here() writes


def here(t):
    """A text of the README as it stands in DETAILS.md: its links and pictures as seen from the folder docs"""
    t = re.sub(r'\[docs/DETAILS\.md\]\(docs/DETAILS\.md(#[^)]*)\)', r'[here](\1)', t).replace('](docs/DETAILS.md#', '](#').replace('](docs/', '](').replace('](fit/', '](../fit/'); return t.replace('is in ' + MORE, 'is below').replace(MORE, 'below')


def more(words, title): return f'[{words}]({MORE}{anchor(title)})'


BEST_WINDOWS = [('PHerc. 0800', '9,500-10,500'), ('PHerc. 0800', '11,000-12,000'), ('PHerc. 1203', '12,000-13,000'), ('PHerc. 1218', '9,500-10,500'), ('PHerc. 0358', '3,500-4,500'), ('PHerc. 1545', '8,500-9,500'), ('PHerc. 0125', '4,500-5,500'), ('PHerc. 0826', '3,000-4,000'), ('PHerc. 0813', '4,500-5,500'), ('PHerc. 0211', '4,500-5,500')]


def finer_beside(scroll, slices, fit, share):
    """The finer pass on that very fit: its share after it, the window's part in working the pass out ('fit': this very fit, 'window': another fit of the window, '': none), and whether its second pass was kept; None where it was not read"""
    D = finer(); L = [(e, k == 'worked_out_on') for k in ('end_states', 'other_fits', 'worked_out_on') for e in D.get(k, [])] if D else []; near = any((e['scroll'], e['slices']) == (scroll, slices) for e, own in L if own); L = [(finer_share(e), 'fit' if own else 'window' if near else '', e['second_pass_kept']) for e, own in L if (e['scroll'], e['slices'], e['fit']) == (scroll, slices, fit) and abs(e['before'] - share) < .006]; assert len(L) < 2, L; return L[0] if L else None


def best_fits():
    """Of each window in BEST_WINDOWS the fit that ends highest, after the last step or the finer pass where that was read, and how many fits of the window there are; the scrolls by the last step, two windows of one scroll by where they end"""
    W = all_windows() + longer(); of = {}; out = []
    for w in W:
        for k, g, fit in (('strips', 'strips_fit', 'strips'), ('together', 'both_fit', 'strips and pieces')):
            if w.get(g) and w.get(k) is not None: of.setdefault((w['scroll'], w['slices']), []).append((w[g]['after'], w[k], fit, w['sheets']))
    D = sections() or {}; aside = [(r['scroll'], r['slices']) for r in (D.get('clean_pairs') or {}).get('pairs', []) + [D['same_fit_twice']] * bool(D.get('same_fit_twice'))]          # fits that no table lists: they count as well
    for s, z in BEST_WINDOWS if longer() else []:
        end = lambda v: (finer_beside(s, z, v[2], v[1]) or (v[0],))[0]; after, share, fit, sheets = v = max(of[s, z], key=end); assert fit == 'strips and pieces' and (s == 'PHerc. 0800' or all(end(v) >= max(u)[0] for (r, _), u in of.items() if r == s)), (s, z, after); x = finer_beside(s, z, fit, share)
        out.append(dict(scroll=s, slices=z, sheets=sheets, before=share, after=after, finer=x and x[0], worked_out_there=x[1] if x else '', first_shift_whole=bool(x) and not x[2], fits=len(of[s, z]) + aside.count((s, z))))
    top = {s: max(r['after'] for r in out if r['scroll'] == s) for s in {r['scroll'] for r in out}}; return sorted(out, key=lambda r: (-top[r['scroll']], -(r['finer'] or r['after'])))


DAGGER = ' \u2020'


def given_as(r):
    """Is the very surface of this row of the small table among the published ones? 'finer', 'last step' or ''"""
    near = lambda a, b: abs(a - b) < .006; return next((m.get('surface') or 'last step' for m in moved_surfaces() if (m['scroll'], m['slices']) == (r['scroll'], r['slices']) and near(m['after_the_fit'], r['before']) and near(m['after_the_last_step'], r['after'])), '')


def longer_first():
    """The README's small table: these fits before and after the last step and, where it was read, after the finer pass; where the surface itself can be fetched it is marked"""
    L = best_fits(); eight = low(finer()['made_on_figures']['fits']) if finer() else ''
    if not L: return []
    W = {r['worked_out_there'] for r in L} - {''}; assert len(W) < 2; S = [given_as(r) for r in L]; G = '' if all(S) else ' \u2193'; all_ = more('all ' + low(len(moved_surfaces())), FILES_MORE); two = {s for s in (r['scroll'] for r in L) if sum(r['scroll'] == s for r in L) > 1}; assert two == {'PHerc. 0800'} and not {w['scroll'] for w in longer()} & ({w['scroll'] for w in top_windows()} - {r['scroll'] for r in L}); rest = sorted({w['scroll'] for w in top_windows()} - {r['scroll'] for r in L})
    said = (f' **The surfaces of all {low(len(L))} can be downloaded**, each after the last of its steps that this table shows ({all_}).' if all(S) else f'{G}: this very surface can be downloaded ({all_}).' if any(S) else '') + (f' *: one of the {eight} fits on which it was worked out.' if 'fit' in W else ' *: it was worked out on another fit of this window, among others.' if W else '') + (f"{DAGGER}: here `--finer` left its second pass out; the gain over the last step comes from using the first shift whole." if any(r['first_shift_whole'] for r in L) else '')
    rows = [[r['scroll'][7:], r['slices'], f"{r['sheets']:,}", f"{r['before']:.1f}", f"**{r['after']:.1f}**{G if s == 'last step' else ''}", '' if r['finer'] is None else f"{r['finer']:.1f}{' *' if r['worked_out_there'] else ''}{DAGGER if r['first_shift_whole'] else ''}{G if s == 'finer' else ''}"] for r, s in zip(L, S)]
    return [('p', f"**The best fit with strips and pieces in {low(len(L))} windows** (share in %):"), ('table', ['PHerc.', 'slices', 'test sheets', 'before', 'after the last step', 'with the finer pass'], rows),
            ('p', f"One window a scroll, the one that ends highest, and two of 0800; {and_([('PHerc. ' if not i else '') + s[7:] for i, s in enumerate(rest)])} have no longer fit and stand in the table above. Each is the best of up to {low(max(r['fits'] for r in L))} fits of its window, picked by these same test sheets after the finer pass, or after the last step where the finer pass was not read.{said} {more('The steps of each fit', SECTIONS_TITLE)}."), *best_picture()]


FILES_MORE = 'Download the pieces'


def best_picture():
    """docs/best_fit_sheets.png, every test sheet of the largest of these tests before and after the last step; nothing as long as the picture and its figures are not there"""
    if not all(os.path.exists(os.path.join(HERE, 'best_fit_sheets.' + k)) for k in ('json', 'png')): return []
    D = read('best_fit_sheets.json')
    w, slices, n = D['scroll'], D['slices'], f"{D['sheets']:,}"; b, a = (f'{D[k] + 1e-6:.1f} %' for k in ('before', 'after')); r = next(r for r in best_fits() if (r['scroll'], r['slices']) == (w, slices)); same = abs(r['before'] - D['before']) < .006 and abs((r['finer'] if D.get('finer') else r['after']) - D['after']) < .006; assert r['sheets'] == D['sheets'] and any(abs(f['before'] - D['before']) < .006 for f in [r] + [w['both_fit'] for w in all_windows() + longer() if (w['scroll'], w['slices']) == (D['scroll'], D['slices']) and w.get('both_fit')]), (D, r); given = any((m['scroll'], m['slices']) == (w, slices) and abs(m['after_the_fit'] - D['before']) < .006 and (m.get('surface') == 'finer') == bool(D.get('finer')) for m in moved_surfaces())
    alt = f'All {n} public test sheets of {w}, slices {slices}, laid flat, twice: {b} of their area on the winding before the last step, {a} after it'; few, many = D['sheets_at_least_95']; this = ('This is the fit of the table above, the best of several fits of its window, picked by these sheets' if same else f'This is another fit of that window ({b[:-2]} to {a}), not the one in the table above, and likewise picked by these sheets') + ('; its surface can be downloaded.' if given else '.')
    return [('img', 'docs/best_fit_sheets.png', alt), ('p', f"All {n} test sheets of {w}, {slices} ({D['cm2']:.1f} cm2), flat and true to scale, before the last step and after it{' with the finer pass' if D.get('finer') else ''}: {D['came_onto_it']:.1f} % of their area came onto the winding of its sheet, {D['left_it']:.1f} % left it, and {many} sheets instead of {few} lie on it with at least 95 % of their area. {this} Blue lies on the winding, dark blue newly so; orange lies off it, dark red has left it.")]


def best_form():
    """The form's sentence on them: the scrolls that end at 80 % or more; two windows of one scroll first and together; the number of sheets there and where it is under 50"""
    L = [dict(r, end=r['after'] if r['worked_out_there'] or not r['finer'] else r['finer']) for r in best_fits() if r['after'] >= 80]; L.sort(key=lambda r: -r['end']); of = {}; D = finer()
    for r in L: of.setdefault(r['scroll'], []).append(r)
    def one(s, v):
        f = list(dict.fromkeys(f"{r['end']:.1f}" for r in v)); return f"{' and '.join(f)} % in {low(len(v))} windows of {s} ({' and '.join(str(r['sheets']) for r in v)} test sheets)" if len(v) > 1 else f"{f[0]} on {s[7:]}" + (f" ({v[0]['sheets']} test sheets)" if v[0]['sheets'] < 50 else '')
    P = [one(s, v) for s, v in sorted(of.items(), key=lambda q: -len(q[1]))]; return f"Best fits, picked by these sheets, after the last step or finer pass: {', '.join(P)}." + (f" The finer pass adds {D['mean_beyond']:.1f} points on average ({len(D['end_states'])} finished fits, none used to work it out)." if D else '')


def sentence(t, start): L = [s for s in re.split(r'(?<=[.]) (?=[A-Z])', t) if s.startswith(start)]; assert len(L) == 1, (start, len(L)); return L[0]


def strips_first():
    """The README's part on fibre strips and the last step"""
    n, k = len([w for w in sections()['windows'] if w['wave'] != 5]), len(listed_longer()); last = max((w['both_fit']['after'], w) for w in strip_windows() if w.get('both_fit'))[1]; two = len([s for s in strips_alone() if s['gain'] < 0]); assert not two
    return [('p', strips_given().replace('where the table says so', f"where {more('the table', STRIPS_TITLE)} says so")), ('p', f"The last step, `fit/last_step.py`, takes the end state of a fit and the pieces, and solves for one smooth shift of the windings that brings each piece closer to a single winding. Nothing is trained, and it never reads the test sheets."), ('p', adds_text()), ('p', pieces_beside_strips(True)),
            ('p', f"In docs/DETAILS.md: {more('every window before and after the step, with its ranges', STRIPS_TITLE)}; {more('how the windows were chosen, and where the gain comes from', LAST_TITLE)}; {more(f'{low(n)} more sections and {low(k)} longer fits', SECTIONS_TITLE)}; {more('which winding each piece gets', NUMBERS_TITLE)}.")]


def prize_first():
    """The README's part on the bare fits: what is compared, the chart, the sums and one place in cross-section"""
    return [('h2', PRIZE_TITLE), ('p', prize_text('readme')[0].split(' Every window whose two fits')[0]), ('img', 'docs/gain.svg', GAIN_ALT), ('p', f"{whole_text('line')[0]} Whole test sheets, and the places where the sheets lie closest together: [the table of claims]({anchor(CLAIMS_TITLE)}). {more('The table of all windows, with ranges and test sheets', PRIZE_MORE)}."), ('img', 'docs/cross_1447.jpg', CROSS_ALT), ('p', cross_text()), ('p', f"Unrolled windings, one a scroll: {more('docs/DETAILS.md', WINDINGS_TITLE)}.")]


def edges_first():
    E = read('edges.json'); T = E[3]; edge_text('readme'); return f"**Cleaner pieces for less area:** `python packs/to_tifxyz.py ... --from-edge 3` leaves out the points near an edge of a piece, where mistakes are more frequent. {100 * T['off_1_2mm']:.1f} % of the pairs 1-2 mm apart are then off instead of {100 * E[0]['off_1_2mm']:.1f} %, and {T['cm2'] / E[0]['cm2'] * 100:.0f} % of the area is left ({more('how, and every step', EDGE_MORE)}). Every fit and every other figure here is of the packs as they are."


def traces_alone():
    """The two fits of Scroll 1 with the automatic traces alone, where the turned pieces gain too: what is left for the pieces themselves"""
    T = sorted((r for r in read('last_step_scroll1.json')['fits'] if r['fit_got'] == 'the automatic fibre traces'), key=lambda r: int(r['slices'].split('-')[0].replace(',', ''))); assert len(T) == 2 and all(0 < r['turned']['gain'][0] < r['last_step']['gain'][0] for r in T); return f"In the two fits with the traces alone a part of the gain comes with turned pieces too; what the pieces themselves bring there is {and_(['{:.1f} ({:.1f} to {:.1f})'.format(*r['step_minus_turned']) for r in T])} points."


def scroll1_first():
    """The README's part on Scroll 1: the table of what the fit got, and the last step in two sentences"""
    F = read('last_step_scroll1.json')['fits']; assert each_kind_rises()
    return [('table', *marks_table()), ('p', f"In the place of the traces the pieces give {marks_gain()} more in the mean of the three. {more('Every kind by itself, for all fits, and the ranges', KINDS_MORE)}."),
            ('p', f"**The last step** gives the {low(len(F))} finished fits of this scroll that it was tried on {span1([r['last_step']['gain'][0] for r in F], '+')} points. {traces_alone()} {more('The fits and the controls', SCROLL1_TITLE)}.")]


def outside_first():
    """The README's part on the scrolls outside the prize list"""
    O = read('others.json'); by = {}; L = [l['half']['gain'] for l in read('lines.json')] + [read('fibres.json')[0]['all']['half']['gain']]
    for r in O: by.setdefault(r['scroll'], []).append(r)
    lev = lambda V: f'{V[0]:.1f}' if len(V) == 1 else f'{min(V):.0f} to {max(V):.0f}'; each = [f"{lev([r['without'] for r in v])} -> {lev([r['with'] for r in v])} on {n}" + (f" ({low(len(v))} windows)" if len(v) > 1 else '') + (f" ({v[0]['cm2']:.1f} cm2 of test sheets)" if len(v) == 1 and v[0]['cm2'] < 10 else '') for n, v in by.items()]; new = [n[7:] for n, v in by.items() if v[0]['test_sheets'] == 'larger']
    return f"**Outside the prize list** the share (%) rises too, in every window there whose two fits have finished: {and_(each)}. On the organisers' own hand-traced lines and fibres, which no fit of mine was given, it rises by {span1(L)} points. The test sheets of {and_(new)} were read in places chosen as clear, so these do not compare with the prize scrolls. {more('Every window', OUTSIDE_MORE)}."


PRIZE_MORE, EDGE_MORE, KINDS_MORE, OUTSIDE_MORE, NUMBERS_TITLE = 'The table of prize scrolls: how to read it', 'Fewer mistakes for less area: points away from an edge', 'Scroll 1 by the three kinds of hidden points', 'Three scrolls outside the prize list', 'A number for each piece'


def put(name, parts):
    """Writes the parts between their marks into a file; every mark of the file must be there once"""
    p = os.path.join(HERE, name)
    with open(p, encoding='utf-8') as f: text = f.read()
    for k, v in parts.items(): text = between(text, k, v)
    left = re.search(r'\{\w+[(\[.][^{}]*\}', text); assert not left, f'{name}: a figure was not filled in, {left[0]}'
    with open(p, 'w', encoding='utf-8', newline='\n') as f: f.write(text)


PAIR_ALT = 'PHerc. 1447: one place unrolled without the pieces (above) and with them (below), parts of test sheets outlined'


def pair_text(link):
    """The caption of pair_1447.jpg; its counts come from pair.json, the shares from prize.json"""
    J = read('pair.json'); r = next(r for r in read('prize.json') if (r['scroll'], r['slices']) == (J['scroll'], J['slices'])); n = lambda k: f"{sum(s['right'] for s in J[k])} of {len(J[k])}"; assert all(s['right'] == (s['share'] >= 50) for k in ('without', 'with') for s in J[k])
    return (f"{J['scroll']}, slices {J['slices']}: one place unrolled by the same fit without the pieces (above) and with them (below). Outlined are the parts of test sheets that lie on this surface. Whole line: at least half of that sheet's area is on one winding in this fit. Broken line: less. Without the pieces {n('without')} of the outlined sheets lie at least half on one winding, with them {n('with')}; many lie on top of each other, so these are few independent places and don't stand for the whole window, where the share is {r['without']:.1f} % without and {r['with']:.1f} % with the pieces. "
            f"The place is the middle winding by number of the fit with the pieces, and the winding nearest to it in the other fit; it was not chosen by its look. White: no surface, or torn there and cut out. Bar: 5 mm. Without outlines: {link('without the pieces', 'pair_1447_without.jpg')}, {link('with the pieces', 'pair_1447_with.jpg')}.")


GAIN_ALT = 'With and without the pieces: the share of hidden sheet area on one winding, for every window'
CROSS_ALT = "PHerc. 1447, one slice: the windings of the organisers' fit without the pieces (left) and with them (right) over the scan, test sheets in red"


def cross_text(readme=True):
    """The caption of cross_1447.jpg; the counts come from cross.json, the shares from prize.json"""
    J, P = read('cross.json'), read('prize.json'); r = next(r for r in P if (r['scroll'], r['slices']) == (J['scroll'], J['slices'])); A, = J['places']; f = lambda k: A[k]['sheets_followed']; n = A['test_sheets']; both = f"all {n}" if f('with') == n else f"{f('with')}"; assert r['gain'] == max(q['gain'] for q in P)
    same = cross_all() + (' ([table and pictures](docs/DETAILS.md#in-cross-section)).' if readme else f' (every place: {MORE}).')
    return (f"{J['scroll']}, slice {J['slice']:,}, {J['crop_mm']} x {J['crop_mm']} mm: the organisers' spiral fit without the pieces (left) and with them (right). Thin lines are its windings, red the public test sheets, which it never saw: of the {n} here, {f('without')} follow one winding for at least half of their length without the pieces, {both} with them. "
            f"The place is the one on this slice where most test sheets cross, fixed before anything was drawn; the window has the largest gain of the {len(P)} ({r['without']:.1f} -> {r['with']:.1f} %). {same}")


CROSS_HEAD = ['scroll', 'slices', 'slice shown', 'test sheets there', 'followed without the pieces', 'followed with the pieces', 'picture']


def cross_sums():
    """All places of cross_all.json together: scrolls, test sheets, followed without the pieces, followed with them"""
    S = read('cross_all.json')['scrolls']; assert all(s['followed_without'] < s['followed_with'] <= s['test_sheets'] for s in S); return len(S), *(sum(s[k] for s in S) for k in ('test_sheets', 'followed_without', 'followed_with'))


def cross_all(link=None):
    """One place a scroll in cross-section, from cross_all.json: the sentence for the caption (no link) or the rows and the text of the full table"""
    S = read('cross_all.json')['scrolls']; k, n, a, b = cross_sums()
    if link is None: return f"The same on {low(k)} scrolls, one place each: {a} -> {b} of {n} test sheets, more on every scroll"
    return ([[s['scroll'], s['slices'], f"{s['slice']:,}", s['test_sheets'], s['followed_without'], s['followed_with'], link('picture', s['picture'])] for s in S] + [['all', '', '', n, a, b, '']],
            f"One place a scroll, 8 x 8 mm, by a rule fixed before drawing: of the windows whose two surfaces were kept the one with the largest area of test sheets, its middle slice, and there the place where most test sheets cross. Followed means that one single winding lies within 6 voxels of at least half of the sheet's line; it does not say that the winding's number is right. It counts only where test sheets lie, not between them. All fits here ran on processors (docs/cross_all.json).")


def cross_details(): R, x = cross_all(lambda t, f: f'[{t}]({f})'); return x + '\n\n' + markdown(CROSS_HEAD, [[str(c) for c in r] for r in R])


def pictures(P, folder=''): return '\n\n'.join(f'![{a}]({folder}{f})\n\n{c}' for f, a, c in P) + '\n\n' + WINDINGS_CREDIT


def pair_part(link, folder=''): return f'### One place, without and with the pieces\n\n![{PAIR_ALT}]({folder}pair_1447.jpg)\n\n{pair_text(link)}'


def main():
    P = prize_rows()
    with open(os.path.join(HERE, 'gain.svg'), 'w', encoding='utf-8', newline='\n') as f: f.write(chart.svg(read('prize.json'), CHART_TITLE, CHART_NOTE))
    # README.md
    E = edge_text('readme'); title, words, first = windings('readme')
    put('../README.md', dict(
        top=written(top('readme')), files='\n\n'.join(files_text('readme')), strips=written([('h2', STRIPS_SHORT_TITLE)] + strips_first()),
        prize=written(prize_first()),
        six=f'![{SIX_ALT}](docs/six_scrolls.jpg)\n\n{six_text("readme")}', average=average_text(True), conditions=conditions_text(True) + '\n\n' + place_text(True), patches=patches_text(True), edges=edges_first(),
        figure=written([('h2', FIGURE_TITLE)] + [('p', x) for x in figure_text('readme')]), tryit=try_text(), inputs=written(scroll1_first()), outside=outside_first(), claims=f'### {CLAIMS_TITLE}\n\n{markdown(CLAIMS_HEAD, claims())}\n\n{CLAIMS_TEXT}'))
    # docs/DETAILS.md, with what stood in the README before
    bare = '\n\n'.join([*prize_text('readme'), markdown(PRIZE_HEAD, P), *(x.format(where='the next table') for x in whole_text('line')), pressed_text()]); one = f'### {title}\n\n{words}\n\n' + pictures(first, 'docs/'); both = written([('h3', 'Fit and last step in one table')] + strips_short()[1:3] + [('p', cover_text())] + strips_short()[4:5])
    brief = [x for x in sections_short() if x[1].startswith('**PHerc.')] + sections_short()[:1] + [x for x in sections_short() if x[1].startswith('**Longer')]; now = step1(True)
    title, words, rest = windings('details'); X = others('details'); K = input_kinds(); K_ = model_text()
    put('DETAILS.md', dict(bare=here(bare), strips2=here(both), brief=here(written(brief)), villa=here(written([('h3', "The step as a change to villa"), ('p', villa_text())])), one=here(one), kinds=here(written(inputs_short())), check6=check_text(), gallery=gallery(), prize='\n\n'.join(['**Whole test sheets.** ' + whole_text('details'), markdown(WHOLE_HEAD, whole_rows()), pressed_text(True), markdown(PRESSED_HEAD, pressed_rows())] + prize_text('details') + [markdown(AGAIN_HEAD, again_rows()), again_text()] + ([f'### {X[0]}', here(others_short()), markdown(*X[1:3]), X[3]] if X else []) + [f'### {MODEL_TITLE}', markdown(MODEL_HEAD, K_[0]), *K_[1]]), windings='\n\n'.join([words, pictures(rest), pair_part(lambda t, f: f'[{t}]({f})'), '### In cross-section', cross_details()]), results=markdown(RESULT_HEAD, result_rows()), first=f'{markdown(*K[:2])}\n\n{K[2]}', step1=here(written(step1()[:1] + now[1:] + [('p', counted_text())])) + '\n\n' + written(step1()[1:]),
                           rolls=markdown(ROLL_HEAD, roll_rows()), average=average_text(), patches=patches_text(), conditions=conditions_text() + '\n\n' + place_text() + '\n\n' + here(conditions_text(True)) + '\n\n' + reach_text() + '\n\n' + here(sizes_text(True)) + '\n\n' + sizes_text(), recuts=markdown(RECUT_HEAD, recut_rows()), files='\n\n'.join([files_text('details')[0], here(written(surfaces_table())), *files_text('details')[1:]]), frames=here(frames_text(True)) + '\n\n' + frames_text(), carried=f'{new_text()}\n\n{markdown(NEW_HEAD, new_rows())}', columns=columns_text(), edges=here(f'{E[0]}\n\n{E[1]}') + '\n\n' + markdown(EDGE_HEAD, edge_rows()) + '\n\n' + edge_text('details')[1], strips=written(strips_text('details')), fr20=written(fr20_text())))
    # docs/index.html
    X = others('page'); E = edge_text('page'); title, words, all_ = windings('page'); para = lambda L: '\n'.join(f'<p>{rich(p)}</p>' for p in L); plain = lambda t: f'<p>{html.escape(t)}</p>'; away = lambda t, f: f'<a href="{f}">{t}</a>'
    with open(os.path.join(HERE, 'page.html'), encoding='utf-8') as f: page = f.read()
    prize = [f'<h2>{PRIZE_TITLE}</h2>', para(prize_text('page')), f'<p><img src="gain.svg" alt="{html.escape(GAIN_ALT)}"></p>', table(PRIZE_HEAD, P), para([x.format(where='the next table') for x in whole_text('line')] + [pressed_text()]), '<p><b>Whole test sheets.</b> ' + html.escape(whole_text('details')) + '</p>', table(WHOLE_HEAD, whole_rows()), f'<p>{rich(pressed_text(True))}</p>', table(PRESSED_HEAD, pressed_rows()), table(AGAIN_HEAD, again_rows()), plain(again_text()),
             f'<h3>{MODEL_TITLE}</h3>', table(MODEL_HEAD, model_text()[0]), para(model_text()[1]), '<h3>One place, without and with the pieces</h3>', f'<p><img src="pair_1447.jpg" alt="{PAIR_ALT}"></p>', '<p>' + pair_text(away) + '</p>', f'<h3>{title}</h3>', plain(words)] + [f'<p><img src="{f}" alt="{html.escape(a)}"></p>\n<p>{html.escape(c)}</p>' for f, a, c in all_] + [plain(WINDINGS_CREDIT)]
    for k, v in dict(top=written(top('page'), True), move=html.escape(one_command()['command'] + '      # a finished fit that is fetched for you\n' + OWN_FIT), strips=written([('h2', STRIPS_TITLE)] + strips_text('page'), True), prize='\n'.join(prize), six=f'<p><img src="six_scrolls.jpg" alt="{SIX_ALT}"></p>\n<p>{html.escape(six_text("page"))}</p>', files=para(files_text('page')), rolls=table(ROLL_HEAD, roll_rows()), sentence=SENTENCE, average=html.escape(average_text()), conditions=rich(conditions_text() + ' ' + reach_text()), patches=f'<p>{html.escape(patches_text())}</p>',
                     edges=f'<h3>{EDGE_TITLE}</h3>\n<p>{rich(E[0])}</p>\n{table(EDGE_HEAD, edge_rows())}\n<p>{rich(E[1])}</p>', frames=f'<h3>{FRAMES_TITLE}</h3>\n{para([frames_text(), new_text()])}\n{table(NEW_HEAD, new_rows())}', figure=written([('h2', FIGURE_TITLE)] + [('p', x) for x in figure_text('page')], True), results=table(RESULT_HEAD, result_rows()), first=f'{table(*K[:2])}\n<p>{K[2]}</p>\n{written(step1(), True)}',
                     outside='\n'.join([f'<h2>{X[0]}</h2>', table(*X[1:3]), para([X[3]])]) if X else '', claims=f'<h2>{CLAIMS_TITLE}</h2>\n{table(CLAIMS_HEAD, claims())}\n<p>{rich(CLAIMS_TEXT)}</p>', gallery=gallery(True)).items():
        assert page.count('{%s}' % k) == 1, k; page = page.replace('{%s}' % k, v)
    with open(os.path.join(HERE, 'index.html'), 'w', encoding='utf-8', newline='\n') as f: f.write(page)


if __name__ == '__main__': main()
