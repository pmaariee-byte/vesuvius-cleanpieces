"""The outer rim on one block of PHerc0125 at the edge of the roll: the wrapping must not come out as a piece.
About a minute, needs the network; skipped when the open bucket can't be reached."""
import json
import pytest

from cleanpieces import run

BOX = [(10336, 10784), (4512, 4960), (2720, 3168)]


def test_wrapping_is_not_a_piece(tmp_path):
    say = lambda *a: None
    try: without = run.run('PHerc0125', BOX, str(tmp_path), pictures=False, say=say, keep_rim=True); S = run.run('PHerc0125', BOX, str(tmp_path), pictures=False, say=say)
    except OSError as e: pytest.skip(f'the open bucket can not be reached: {e}')
    if not S['outer_rim']['checked']: pytest.skip(S['outer_rim']['why'])
    print(json.dumps(dict(without=without['patches'], patches=S['patches'], outer_rim=S['outer_rim'])))
    assert S['outer_rim']['pieces'] >= 1 and 0 < S['patches'] < without['patches']
    assert S['cm2'] + S['outer_rim']['cm2'] == pytest.approx(without['cm2'], abs=.001)
