"""check_claims.py on copies of this folder: as it is, with one number of the README changed, with one number of a json file changed. No network."""
import os, re, shutil, subprocess, sys

import pytest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def ask(root): r = subprocess.run([sys.executable, os.path.join(root, 'check_claims.py'), '--quick'], capture_output=True, text=True, encoding='utf-8', errors='replace'); return r.returncode, re.sub(' +', ' ', r.stdout + r.stderr)


@pytest.fixture
def copy(tmp_path): d = str(tmp_path / 'copy'); shutil.copytree(ROOT, d, ignore=shutil.ignore_patterns('.git', '*.jpg', 'build', 'out', '*.parquet', '__pycache__', '*.egg-info')); return d


def change(path, pattern, new):
    with open(path, encoding='utf-8') as f: t = f.read()
    s, n = re.subn(pattern, new, t, count=1); assert n == 1 and s != t
    with open(path, 'w', encoding='utf-8', newline='\n') as f: f.write(s)


def test_as_it_is(copy): code, said = ask(copy); assert code == 0 and '\nNOT OK ' not in said and '\nOK README.md' in said, said


def test_a_wrong_number_in_the_readme(copy): change(copy + '/README.md', r'(?<=\| )\d+(?= of \d+ windows on)', '3'); code, said = ask(copy); assert code == 1 and '\nNOT OK README.md' in said, said


def test_a_wrong_number_in_a_json_file(copy): change(copy + '/docs/prize.json', r'(PHerc\. 1447"[^}]*?"with": )\d+\.\d+', r'\g<1>99.5'); code, said = ask(copy); assert code == 1 and '\nNOT OK the json files' in said and '\nNOT OK README.md' in said, said
