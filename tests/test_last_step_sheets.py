"""the picture of the last step on the test sheets: what is drawn is what is printed"""
import json, os, sys
import numpy as np
from PIL import Image
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs"); sys.path.insert(0, D); import last_step_sheets as P


def blue(path, rows=len(P.ROWS)):
    """-> for each row the share of its coloured pixels that is blue, and how many are coloured"""
    A = np.asarray(Image.open(path).convert("RGB")); h = (len(A) - P.FOOT) // rows; n = np.array([[(A[r * h:(r + 1) * h] == c).all(-1).sum() for c in P.COLOURS] for r in range(rows)]); return 100 * n[:, 2:].sum(1) / n.sum(1), n.sum(1)


def test_the_blue_share_of_a_row_is_its_figure(tmp_path):
    S, _ = P.sheets(); say = P.shares(S); printed = json.load(open(os.path.join(D, "example.json"), encoding="utf-8")); assert len(S) == 111 and {k: round(v, 2) for k, v in say.items()} == {k: printed[k] for k in say}
    P.draw(to=str(tmp_path / "new.png")); squares = sum(int(t.sum()) for t, _ in S)
    for path in (tmp_path / "new.png", P.PICTURE):
        b, n = blue(path); assert np.abs(b - [say[k] for k, _ in P.ROWS]).max() < .1 and len(set(n)) == 1 and abs(n[0] * P.EVERY ** 2 / squares - 1) < .005          # every sheet is there, in every row


def test_no_sheet_lies_on_another():
    T = [(t[1::P.EVERY, 1::P.EVERY], on) for t, on in P.sheets()[0]]; at = P.places(T, P.WIDE - 2 * P.EDGE); A = np.zeros((1200, P.WIDE - 2 * P.EDGE), int)
    for (t, _), (x, y) in zip(T, at): A[y:y + t.shape[0], x:x + t.shape[1]] += t
    assert A.max() == 1 and A.sum() == sum(int(t.sum()) for t, _ in T)


def test_the_second_picture_shows_every_sheet_and_its_figures(tmp_path):
    B = P.BEST; S, side = P.sheets(B["path"], B["rows"]); say = P.shares(S); R = json.load(open(os.path.join(D, "best_fit_sheets.json"), encoding="utf-8")); squares = sum(int(t.sum()) for t, _ in S)
    assert len(S) == R["sheets"] == 719 and round(squares * side ** 2, 1) == R["cm2"] and {k: round(v, 2) for k, v in say.items()} == {k: R[k] for k in say} == dict(before=76.99, after=85.48) and P.counted(S) == {k: R[k] for k in ("came_onto_it", "left_it", "sheets_at_least_95")}
    P.draw(**{**B, "to": str(tmp_path / "new.png")})
    for path in (tmp_path / "new.png", B["to"]):
        b, n = blue(path, 2); assert np.abs(b - [say[k] for k, _ in B["rows"]]).max() < .2 and len(set(n)) == 1 and abs(n[0] * B["every"] ** 2 / squares - 1) < .01
