"""The proof page marks a square read from the key's crop that differs from the AI proof review's edit on that square
or from the letter that shipped (PM, 2026-12-14).

The marks are a pure block of proof.html (between `// <read-marks>` and `// </read-marks>`), run here under node on the
records as they are written: the packet's ai_review.json (xword-ocr proof-review attach) and the ship record's
as-shipped/<pid>.json (blitz ship). The page compares the recorded letters; it works nothing else out.

Run with: uv run python -m pytest tests/test_proof_read_marks.py   (skipped without node)"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

PAGE = (Path(__file__).resolve().parents[1] / "src" / "blitz" / "proof.html").read_text(encoding="utf-8")
BLOCK = re.search(r"// <read-marks>.*?\n(.*?)// </read-marks>", PAGE, re.S)[1]
AI = {"record": "proof:collegian1979-01-05-L001", "by": "Claude (AI proof reviewer, claude-opus-5-5)", "at": "2026-11-11T01:38:12Z",
      "review": {"edits": {"cell:r7c7": "P", "clue:A1": "x"}}}
SHIPPED = {"batch": "collegian-1976-81", "at": "2026-12-13T20:00:00+00:00", "edits": {
    "records": [{"key": "cell:r7c7", "before": "D", "after": "P", "by": "Claude (AI proof reviewer, claude-opus-5-5)"}],
    "packet": [{"key": "cell:r3c6", "before": "C", "after": "D", "stage": "text review"}]}}


def marks(cell, read, ai, shipped):
    if not shutil.which("node"):
        pytest.skip("node isn't installed")
    js = BLOCK + f"\nconsole.log(JSON.stringify(readMarks({json.dumps(cell)}, {json.dumps(read)}, {json.dumps(ai)}, {json.dumps(shipped)})));\n"
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_a_read_against_the_proof_reviews_edit_is_marked_with_both_sources():
    m = marks("r7c7", "D", AI, SHIPPED)
    assert [(x["what"], x["letter"]) for x in m] == [("the AI proof review's edit", "P"), ("what shipped", "P")]
    assert "proof:collegian1979-01-05-L001" in m[0]["from"] and "as-shipped" in m[1]["from"] and "collegian-1976-81" in m[1]["from"]


def test_a_read_that_agrees_is_not_marked():
    assert marks("r7c7", "P", AI, SHIPPED) == []


def test_a_packet_edit_that_shipped_is_marked_from_the_ship_record():
    m = marks("r3c6", "c", None, SHIPPED)
    assert [(x["what"], x["letter"]) for x in m] == [("what shipped", "D")] and "text review" in m[0]["from"]


def test_no_record_no_mark():
    assert marks("r1c1", "A", AI, SHIPPED) == []
    assert marks("r7c7", "D", None, None) == []
    assert marks("r7c7", "D", None, {**SHIPPED, "stale": True}) == []


def test_the_page_draws_it_on_each_read_row():
    assert "readMarks(v.cell, v.text || (v.readings || [])[0]?.text, AIREC, SHIPPED)" in PAGE and "AIREC = ai;" in PAGE
