"""The download command against a small server on this computer: a broken download goes on, a wrong file is noticed."""
import functools, hashlib, http.server, importlib.util, os, threading, zipfile

import pytest

spec = importlib.util.spec_from_file_location('get', os.path.join(os.path.dirname(__file__), '..', 'packs', 'get.py')); get = importlib.util.module_from_spec(spec); spec.loader.exec_module(get)


@pytest.fixture
def served(tmp_path):
    src = tmp_path / 'there'; src.mkdir(); (src / 'A.parquet').write_bytes(os.urandom(300_000))
    s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(src))); threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f'http://127.0.0.1:{s.server_port}/', dict(file='A.parquet', megabytes=.3, sha256=hashlib.sha256((src / 'A.parquet').read_bytes()).hexdigest()), tmp_path
    s.shutdown()


def test_download_and_again(served):
    address, row, to = served
    assert get.one(address, row, str(to)) and get.digest(to / 'A.parquet') == row['sha256']
    assert get.one('http://127.0.0.1:9/', row, str(to))           # there already: no server is asked


def test_goes_on_after_a_break(served):
    address, row, to = served; (to / 'A.parquet.part').write_bytes((to / 'there' / 'A.parquet').read_bytes()[:100_000])
    assert get.one(address, row, str(to))


def test_wrong_file_is_noticed(served):
    address, row, to = served; row = dict(row, sha256='0' * 64)
    assert not get.one(address, row, str(to), tries=1) and not (to / 'A.parquet').exists()


def test_file_inside_a_zip(served):
    address, row, to = served; f = to / 'there' / 'A.parquet'; raw = f.read_bytes()
    with zipfile.ZipFile(f, 'w', zipfile.ZIP_DEFLATED) as z: z.writestr('A.parquet', raw)
    assert get.one(address, row, str(to), tries=1) and (to / 'A.parquet').read_bytes() == raw
