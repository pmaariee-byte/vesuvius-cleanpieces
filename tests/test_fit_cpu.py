"""The spiral fit without a graphics card: its files are whole and its command can be asked for help. The fit itself needs a fresh Linux machine and hours (see docs/DETAILS.md)."""
import ast, json, pathlib, subprocess, sys

FIT = pathlib.Path(__file__).parent.parent / 'fit'


def test_every_scroll_has_its_centre_line():
    rows = json.loads((FIT / 'scrolls_cpu.json').read_text(encoding='utf-8')); assert len(rows) == 12
    for name, row in rows.items():
        assert row['windows'] and row['sense'] in ('CW', 'ACW'), name
        if not row['line'].startswith('https://'):
            u = json.loads((FIT / row['line']).read_text(encoding='utf-8')); assert len(u.get('control_points', u) if isinstance(u, dict) else u) > 10, name
    assert 'MIT License' in (FIT / 'lines' / 'LICENSE').read_text(encoding='utf-8')


def test_programs_are_whole_and_answer():
    for f in ('fit_cpu.py', 'fit_scroll.py', 'parts/drv_cpu.py', 'parts/carry.py', 'parts/export.py', 'parts/small.py'): ast.parse((FIT / f).read_text(encoding='utf-8'))
    r = subprocess.run([sys.executable, str(FIT / 'fit_cpu.py'), '--help'], capture_output=True, text=True); assert r.returncode == 0 and '--arm' in r.stdout and '--try' in r.stdout
