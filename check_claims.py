"""Goes through the table of claims in the README and says for every line whether it holds.

    pip install ".[test]"
    python check_claims.py                  a few minutes on an ordinary laptop; needs the net
    python check_claims.py --quick          only the numbers: no tests, no net
    python check_claims.py --packs pieces   also counts the packs in this folder, and reads their error rates again where the test sheets are a small download

Every line begins with one of three words:
    OK                 checked here, and it holds
    NOT OK             checked here, and it does not hold (the program then ends with 1)
    NOT CHECKED HERE   why not, and the command that checks it

The numbers of README.md, docs/DETAILS.md and the page are counted again from the json files in docs and packs, with docs/build.py in a copy of this folder. That shows that the texts
say what the files say. Whether a file holds what was measured only the command of its line can show."""
import argparse, contextlib, importlib.util, io, json, os, re, shutil, subprocess, sys, tempfile, time
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.abspath(__file__))
WRITTEN = ('README.md', 'docs/DETAILS.md', 'docs/index.html', 'docs/gain.svg')
CARD, HOURS = 'the fits need a graphics card', 'a fit takes hours'
WHY = {'docs/prize.json': CARD, 'docs/whole_sheets.json': CARD, 'docs/pressed.json': CARD, 'docs/prize_again.json': HOURS, 'docs/machines.json': HOURS, 'docs/rolls.json': 'all packs are a large download (a folder of them: --packs)',
       'docs/strips.json': 'a fit with strips takes hours', 'docs/nine.json': 'a fit with strips takes hours', 'docs/last_step.json': 'it takes about twelve minutes and needs torch and git', 'docs/inputs.json': 'the marks that people made are not in this repository',
       'docs/new_volumes.json': 'it needs a pack and a reader for the new volumes that wants Python 3.12',
       'docs/recuts.json': 'a whole scroll takes more than an hour', 'docs/inputs_made.json': 'one window takes about 45 minutes'}
NUMBER = re.compile(r'\d[\d,.]*')


def text(path):
    with open(path, encoding='utf-8') as f: return f.read()


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def run(*args, **more): return subprocess.run([sys.executable, *args], capture_output=True, text=True, encoding='utf-8', errors='replace', env=dict(os.environ, PYTHONIOENCODING='utf-8'), **more)


class Report:
    def __init__(self): self.said = []

    def say(self, word, what, why=''): self.said.append(word); print(f'{word:16}  {what}' + (f'\n{"":18}{why}' if why else ''), flush=True)


def recount(root, R):
    """builds README, DETAILS, page and chart again in a copy and compares them -> the rows of the table of claims, counted again, or None"""
    with tempfile.TemporaryDirectory() as d:
        for f in ('docs', 'packs', 'tests', 'fit', '.github'): shutil.copytree(os.path.join(root, f), os.path.join(d, f), ignore=shutil.ignore_patterns('*.jpg', '*.npz', '*.parquet', '__pycache__'))
        shutil.copy(os.path.join(root, 'README.md'), d); r = run(os.path.join(d, 'docs', 'build.py'))
        if r.returncode: R.say('NOT OK', 'docs/build.py can not count the numbers again', (r.stderr.strip().splitlines() or ['it ended without a word'])[-1][:300]); return None
        for f in WRITTEN:
            a, b = text(os.path.join(root, f)).split('\n'), text(os.path.join(d, f)).split('\n'); off = [(i + 1, x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y]; n = len(off) + abs(len(a) - len(b)); why = []
            for i, x, y in off[:3]: k = next((j for j, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y))); s = max(k - 30, 0); why.append(f'line {i} says "{x[s:k + 30]}", the files give "{y[s:k + 30]}"')
            R.say('NOT OK' if n else 'OK', f'{f}: ' + (f'{n} lines are not what the json files give' if n else 'the parts counted from the json files come out the same again'), '; '.join(why))
        return load('build_again', os.path.join(d, 'docs', 'build.py')).claims()


def agree(root, R):
    """numbers that stand in two files, or follow from others"""
    J = lambda n: json.loads(text(os.path.join(root, 'docs', n + '.json'))); P, O, A, M, S, W, U = (J(n) for n in ('prize', 'others', 'prize_again', 'machines', 'strips', 'whole_sheets', 'unrolled')); bad = []; row = lambda r: f"{r['scroll']} {r['slices']}"
    def same(a, b, what, by=.0151):
        if abs(a - b) > by: bad.append(f'{what}: {a:g} and {b:g}')
    of = {(r['scroll'], r['slices']): r for r in P + O}
    for r in P + O:
        same(r['with'] - r['without'], r['gain'], row(r) + ', with minus without and the gain', .0601)
        for k in ('without', 'with', 'gain'):
            if not r[k + '_range'][0] <= r[k] <= r[k + '_range'][1]: bad.append(f'{row(r)}: {k} lies outside its range')
    for r in A: same(r['again'][1] - r['again'][0], r['gain'], row(r) + ', second start, with minus without and the gain', .11)
    card = {(r['scroll'], r['slices']): r[s] for r in J('directions') for s in ('CW', 'ACW') if r[s].get('computed_on') == 'graphics card'}          # windows that the table shows from processors, in their other direction
    for r in M: k = r['scroll'], r['slices']; same(r['graphics_card'], (of[k] if of[k]['computed_on'] != 'processors' else card.get(k, {})).get(r['pieces'], -1), row(r) + ', the card in machines.json and in ' + ('prize.json' if of[k]['computed_on'] != 'processors' else 'directions.json'))
    N = [r for n in ('nine', 'sections') if os.path.exists(os.path.join(root, 'docs', n + '.json')) for r in J(n)['windows']]
    for r in S['windows'] + [r for r in N if r.get('together_minus_strips') is not None]: same(r['together'] - r['strips'], r['together_minus_strips'], row(r) + ', both minus strips')
    for r in J('last_step')['windows'] + N:
        for k in ('strips_fit', 'both_fit'):
            for q, where in ((r.get(k), ''), ((r.get(k) or {}).get('on_written_surfaces'), ' on the written windings')):
                if q:
                    same(q['after'] - q['before'], q['gain'], f'{row(r)}, the last step on the {k.split("_")[0]} fit{where}', .011)
                    if not where and r in N: same(q['before'], r['strips' if k == 'strips_fit' else 'together'], f'{row(r)}, the {k.split("_")[0]} fit and what the last step read before it', .31)
                    if not q['gain_range'][0] <= q['gain'] <= q['gain_range'][1]: bad.append(f'{row(r)}: the gain of the last step{where} lies outside its range')
    D = J('last_step_villa'); known = {(r['scroll'], r['slices']): r for r in J('last_step')['windows']}
    for r in D['fits']:
        q, n = known[r['scroll'], r['slices']]['strips_fit' if r['fit_with'] == 'strips' else 'both_fit'], f"last_step_villa.json, {row(r)}, {r['fit_with']}"; same(r['before'], q['before'], n + ', before'); same(r['after_by_last_step_py'], q['after'], n + ', by last_step.py'); same(r['after'] - r['before'], r['gain'], n + ', gain')
        if not r['gain_range'][0] <= r['gain'] <= r['gain_range'][1]: bad.append(n + ': the gain lies outside its range')
    for k, f in (('mean_gain', lambda r: r['gain']), ('mean_gain_by_last_step_py', lambda r: r['after_by_last_step_py'] - r['before'])): same(D[k], sum(map(f, D['fits'])) / len(D['fits']), 'last_step_villa.json, ' + k)
    for r in J('cross_all')['scrolls']:
        if (r['scroll'], r['slices']) not in of or not r['followed_without'] < r['followed_with'] <= r['test_sheets']: bad.append(f'{row(r)}: the counts of cross_all.json')
    for r in J('piece_windings')['windows']:
        if not (r['with_a_number'] <= r['pieces'] and (r['wrong_pct'] is None or r['range'][0] <= r['wrong_pct'] <= r['range'][1] < r['by_chance_pct'])): bad.append(f'{row(r)}: the numbers of the pieces in piece_windings.json')
    for r in O:
        if r['test_sheets'] not in ('older', 'larger') or (r['test_sheets'] == 'older') != r['scroll'].endswith('0139'): bad.append(f'{row(r)}: the set of test sheets in others.json')
    D = J('pressed')
    for n, p in D['parts'].items():
        for i, k in enumerate(('without', 'with')): same(p[k], sum(r[n][i] for r in D['windows']) / len(D['windows']), f'pressed.json, {n}, {k}', .06)
        if not all(r[n][1] > r[n][0] for r in D['windows']): bad.append(f'pressed.json: not every window gains, {n}')
    for r in J('inputs'):
        for k in ('model', 'traces', 'pieces'): same(r[k], sum(r['arcs_marks_fibres'][k]) / 3, f"inputs.json, {r['window']}, {k} and the mean of its three kinds", .06)
        g, a, b = r['pieces_minus_traces']; same(r['pieces'] - r['traces'], g, f"inputs.json, {r['window']}, pieces minus traces", .11)
        if not a <= g <= b: bad.append(f"inputs.json, {r['window']}: pieces minus traces lies outside its range")
    D = J('last_step')['one_shift']; fits = {(w['scroll'], w['slices']): w for w in J('last_step')['windows'] + [r for r in N if r.get('wave') != 5]}          # wave 5: longer fits of windows that have their own row
    for w in D['windows'] if D else []:
        n, s = f"last_step.json, one_shift, {w['scroll']}, {w['slices']}", fits[w['scroll'], w['slices']]['strips_fit']; same(w['before'], s['before'], n + ', before', .06); same(w['step_gain'], s['gain'], n + ', the gain of the step', .06); same(w['with_it'] - w['before'], w['gain'], n + ', gain', .002); same(w['before'] + w['step_gain'] - w['with_it'], w['step_beyond_it'], n + ', the step beyond the shift', .003); same(max(w['shares'].values()), w['with_it'], n + ', the best share', .006)
    if os.path.exists(os.path.join(root, 'docs', 'finer.json')):
        every = {}          # a window can have several fits with the same pieces and strips: one of them must be the one that finer.json names
        for w in J('last_step')['windows'] + N:
            for k in ('strips_fit', 'both_fit'):
                if w.get(k): every.setdefault((w['scroll'], w['slices'], k), []).append((w[k]['before'], w[k]['gain']))
        for e in J('finer')['end_states']:
            n, F = f"finer.json, {e['scroll']}, {e['slices']}, {e['fit']}", every.get((e['scroll'], e['slices'], 'strips_fit' if e['fit'] == 'strips' else 'both_fit'))
            if F and not any(abs(e['before'] - x) <= .06 and abs(e['last_step_gain'] - y) <= .06 for x, y in F): bad.append(f"{n}: {e['before']} and {e['last_step_gain']:+} stand in no other table")
            same(e['finer_gain'] - e['last_step_gain'], e['beyond_the_last_step'], n + ', beyond the last step')
    known = {(r['window'].split()[1], k): r[k] for r in J('inputs') for k in ('traces', 'checked', 'pieces')}
    for r in J('last_step_scroll1')['fits']:
        w = f"last_step_scroll1.json, {r['fit_got']}, {r['slices']}"; k = r['slices'].split('-')[0], {'the automatic fibre traces': 'traces', 'the hand-checked patches': 'checked', 'the pieces': 'pieces'}.get(r['fit_got'])
        for n in ('fit', 'last_step', 'turned'):
            same(r[n]['mean'], sum(r[n][x] for x in ('arcs', 'marks', 'fibres')) / 3, f'{w}, {n} and the mean of its three kinds', .011)
            if n != 'fit':
                same(r[n]['mean'] - r['fit']['mean'], r[n]['gain'][0], f'{w}, {n} minus the fit')
                if not r[n]['gain'][1] <= r[n]['gain'][0] <= r[n]['gain'][2]: bad.append(f'{w}: the gain lies outside its range')
                for x, (g, lo, hi) in r[n]['gain_by_kind'].items():
                    same(r[n][x] - r['fit'][x], g, f'{w}, {n}, {x} minus the fit', .011)
                    if not lo <= g <= hi: bad.append(f'{w}: the gain of the {x} lies outside its range')
        same(r['last_step']['mean'] - r['turned']['mean'], r['step_minus_turned'][0], f'{w}, the last step minus the turned pieces')
        if known.get(k): same(known[k], r['fit']['mean'], f'{w}, the fit in inputs.json', .06)
    H = J('inputs')[0]['beside_hand_work']; same(H['with_pieces'] - H['without_pieces'], sum(H['arcs_marks_fibres']['with_pieces']) / 3 - sum(H['arcs_marks_fibres']['without_pieces']) / 3, 'inputs.json, the pieces beside hand work', .11)
    T = J('inputs')[0]; O = T['smaller_hand_checked_set']
    for k, v in O['arcs_marks_fibres'].items(): same(O[k], sum(v) / 3, f'inputs.json, the smaller hand-checked set, {k}', .06)
    for r in W:
        if r['sheets'] and (r['sheets'] != of[r['scroll'], r['slices']]['sheets'] or any(r['ninety'][i] > r['half'][i] for i in (0, 1)) or r['only_with'] - r['only_without'] != r['half'][1] - r['half'][0] or r['only_with'] > r['half'][1] or r['only_without'] > r['half'][0]): bad.append(f'{row(r)}: the test sheets of whole_sheets.json')
    D = J('reach')['scrolls']; Q = {r['scroll']: r for r in J('rolls')}
    for r in D:
        for k in ('1_2mm', '3_4mm'):
            if Q[r['scroll']]['sheets_' + k] is not None: same(r['off_' + k] - r['of_it_beyond_' + k], 100 * Q[r['scroll']]['sheets_' + k], f"{r['scroll']}, reach.json without the slips farther out, and rolls.json, {k}", .3)          # two draws of pairs
    for r in Q.values():
        for k in ('1_2mm', '3_4mm'):
            if r.get('range_' + k) and r['sheets_' + k] is not None and not r['range_' + k][0] <= round(100 * r['sheets_' + k], 2) <= r['range_' + k][1]: bad.append(f"{r['scroll']}: the rate {k} lies outside its range")
    bad += [f'{row(r)} has surfaces but no line in a table' for r in U['windows'] if (r['scroll'], r['slices']) not in of]
    R.say('NOT OK' if bad else 'OK', 'the json files do not agree with one another' if bad else 'the json files agree with one another where a number stands in two or follows from others (bare fits, strips, last step, Scroll 1, packs)', '; '.join(bad[:4]))


def by_hand(root, R):
    """the numbers of the README's own sentences, outside the parts that build.py writes"""
    t = re.sub(r'<!-- (\w+) -->.*?<!-- /\1 -->', '', text(os.path.join(root, 'README.md')), flags=re.S); bad, looked = [], 'Python version, least sizes'; want = re.search(r'requires-python = ">=([\d.]+)"', text(os.path.join(root, 'pyproject.toml')))[1]
    if f'Python {want} or newer' not in t: bad.append(f'pyproject.toml wants Python {want}')
    e = os.path.join(root, 'packs', 'errors.py')
    if os.path.exists(e):
        v = re.search(r'^ON, BESIDE, REACH\b.*?= (\d+)\.?, (\d+)\.?, (\d+)', text(e), re.M); m = re.search(r'within (\d+) voxels and as off it from (\d+) voxels on \(looked for up to (\d+) voxels', t); looked += ', distances at the test sheets'
        if not v or not m or v.groups() != m.groups(): bad.append('the distances at the test sheets are not those of packs/errors.py')
    Z = json.loads(text(os.path.join(root, 'docs', 'sizes.json'))); c = re.search(r'^LONG_LEAST, PATCH_LEAST = ([\d.]+), ([\d.]+)', text(os.path.join(root, 'src', 'cleanpieces', 'run.py')), re.M)
    if (float(c[1]), float(c[2])) != (Z['least_joined'], Z['least_patch']): bad.append('the least sizes of docs/sizes.json are not those of the program')
    R.say('NOT OK' if bad else 'OK', "the README's own sentences: " + looked, '; '.join(bad)); R.say('NOT CHECKED HERE', "the README's own sentences: every other number, such as minutes, memory and disk space", 'they stand in no json file; times are those of my machines')


def run_tests(root):
    """all tests -> {file::name: (outcome, what it printed)}, seconds; or None and what went wrong"""
    t0, O = time.time(), {}
    with tempfile.TemporaryDirectory() as d:
        x = os.path.join(d, 'tests.xml'); r = run('-m', 'pytest', '-q', '-p', 'no:cacheprovider', '-o', 'junit_logging=system-out', f'--junitxml={x}', 'tests', cwd=root)
        if not os.path.exists(x): return None, (r.stderr.strip() or r.stdout.strip())[-300:]
        for c in ET.parse(x).getroot().iter('testcase'): K = {e.tag for e in c}; O[f"{c.get('classname')}::{c.get('name')}"] = ('failed' if K & {'failure', 'error'} else 'skipped' if 'skipped' in K else 'passed', ''.join(e.text or '' for e in c if e.tag == 'system-out'))
    return O, time.time() - t0


def carried(root):
    """5,000 points of the pieces in tests/data/reference_block.npz into the new volume and back -> (word, reason)"""
    import numpy as np
    C = load('carry', os.path.join(root, 'packs', 'carry.py')); F = C.frames(); r = next(r for r in F['packs'] if r['scroll'] == 'PHerc0125')
    with np.load(os.path.join(root, 'tests', 'data', 'reference_block.npz')) as z: q, lo = z['points'], z['lo']
    q = q[(q > 0).any(1)]; p = C.full(lo + (q[np.unique(np.linspace(0, len(q) - 1, 5000).astype(int))].astype(float) - 64) / 8, r['level'])
    with tempfile.TemporaryDirectory() as d:
        try:
            with contextlib.redirect_stdout(io.StringIO()): fine = C.map_of(r, F, d)
        except OSError as e: return 'NOT CHECKED HERE', f'the map can not be fetched ({str(e)[:80]})'
    off = np.abs(fine.back(fine.there(p)) - p).max(); return 'OK' if off < .01 else 'NOT OK', f'{len(p):,} points of PHerc. 0125 there and back, largest difference {off:.6f} voxels; the number of scrolls is counted from the file, the other maps were not tried here'


def slips(root, P, R, most=100):
    """the error rates of these packs, read again with packs/errors.py as long as their test sheets are not more than so many MB together"""
    J = lambda *p: json.loads(text(os.path.join(root, *p))); S, T = J('packs', 'test_sheets.json'), {r['scroll']: r['sheets_set'] for r in J('docs', 'rolls.json')}; name = lambda p: os.path.basename(p)[:-8]; mb = lambda p: S[T[name(p)]]['scrolls'][name(p)]['megabytes']
    P = sorted((p for p in P if T.get(name(p))), key=mb); now = [p for i, p in enumerate(P) if sum(map(mb, P[:i + 1])) <= most]; rest = P[len(now):]; what = 'error rates as in docs/rolls.json: '
    if now: r = run(os.path.join(root, 'packs', 'errors.py'), *now); R.say('NOT OK' if r.returncode else 'OK', what + ', '.join(map(name, now)), (r.stdout.strip() or r.stderr.strip()).splitlines()[-1][-300:])
    if rest: R.say('NOT CHECKED HERE', what + ', '.join(map(name, rest)), f'their test sheets are {sum(map(mb, rest)):,} MB to download; to check it: `python packs/errors.py ' + (rest[0].replace(os.sep, '/') if len(rest) == 1 else 'FOLDER') + '`')


def main(argv=None):
    A = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A.add_argument('--quick', action='store_true', help='only the numbers: no tests, no net'); A.add_argument('--packs', metavar='FOLDER', help='also count the packs in this folder'); a = A.parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    root, R, t0, tests, took = ROOT, Report(), time.time(), None, ''; print('THE NUMBERS\n'); rows = recount(root, R); agree(root, R); by_hand(root, R); print('\nTHE TABLE OF CLAIMS\n'); readme = text(os.path.join(root, 'README.md'))
    if rows and not a.quick: print('(the tests run, two to four minutes)\n', flush=True); tests, took = run_tests(root)
    for what, number, file, command in rows or []:
        line, how = f'{what}: {number}', f'to check it: {command}'
        if f'| {what} | {number} | {file} |' not in readme: R.say('NOT OK', line, f'the README has another number in this line than {file} gives (here: the number from the file)')
        elif file in WHY: R.say('NOT CHECKED HERE', line, f'{file} gives this number, but {WHY[file]}; {how}')
        elif a.quick: R.say('NOT CHECKED HERE', line, f'left out by --quick; {how}')
        elif file == 'packs/frames.json': word, why = carried(root); R.say(word, line, why + ('' if word == 'OK' else '; ' + how))
        elif file.startswith('tests/'):
            if tests is None: R.say('NOT OK', line, f'the tests did not run: {took}'); continue
            one = os.path.basename(file)[:-3]; T = {k: v for k, v in tests.items() if not one or one in k.split('::')[0].split('.')}; bad, idle = ([k.split('::')[1] for k, v in T.items() if v[0] == w] for w in ('failed', 'skipped')); said = ' | '.join(l for v in T.values() for l in v[1].splitlines() if NUMBER.search(l)) if one else ''
            if bad or not T: R.say('NOT OK', line, 'failed: ' + (', '.join(bad) or 'no such test'))
            elif idle: R.say('NOT CHECKED HERE', line, f'{len(T) - len(idle)} passed, {len(idle)} skipped for want of the net or a package ({", ".join(idle)}); {how}')
            else: R.say('OK', line, f'here / in the block cut before: {said}' if said else f'all passed, in {took:.0f} s')
        else: R.say('NOT CHECKED HERE', line, how)
    if a.packs:
        print('\nTHE PACKS\n'); P = sorted(os.path.join(a.packs, f) for f in os.listdir(a.packs) if f.endswith('.parquet'))
        if not P: R.say('NOT OK', f'there is no pack in {a.packs}')
        else: r = run(os.path.join(root, 'packs', 'check.py'), *P); R.say('NOT OK' if r.returncode else 'OK', 'patches, joined pieces and area as in docs/rolls.json: ' + ', '.join(os.path.basename(p)[:-8] for p in P), ' | '.join((r.stdout.strip() or r.stderr.strip()).splitlines()[-4:])[-700:]); slips(root, P, R)
    n = [R.said.count(w) for w in ('OK', 'NOT OK', 'NOT CHECKED HERE')]; print(f'\n{n[0]} OK, {n[1]} NOT OK, {n[2]} NOT CHECKED HERE, in {time.time() - t0:.0f} s'); return 1 if n[1] else 0


if __name__ == '__main__': sys.exit(main())
