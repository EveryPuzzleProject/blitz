"""The proof page names the publication rule that carried a verdict across a rules-only change to the xd.

The wording is a pure block of proof.html (between `// <carried-rules>` and `// </carried-rules>`), run here under
node on packets as xword-ocr writes them (review.json's xd_fp, xd_fp_same, xd_fp_rules). The page reads the record;
it never compares the versions itself.

Run with: uv run python -m pytest tests/test_proof_carried.py   (skipped without node)"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

PAGE = (Path(__file__).resolve().parents[1] / "src" / "blitz" / "proof.html").read_text(encoding="utf-8")
BLOCK = re.search(r"// <carried-rules>.*?\n(.*?)// </carried-rules>", PAGE, re.S)[1]
RULE = {"header": "Feature", "value": "Crossword",
        "rule": "a publication rule, not read from this page (fixes.toml [publication] feature, 1977-12-01 to 1981-05-15)"}


def says(xd, rev):
    if not shutil.which("node"):
        pytest.skip("node isn't installed")
    js = BLOCK + f"\nconsole.log(JSON.stringify(carriedBy({json.dumps(xd)}, {json.dumps(rev)})));\n"
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_a_verdict_carried_by_a_rule_names_the_rule():
    rev = {"xd_fp": "e9aa99c435de", "xd_fp_same": ["5e53e87e992d", "db041ec5d1b1"], "xd_fp_rules": [RULE]}
    s = says("db041ec5d1b1", rev)
    assert "xd db041ec5d1b1" in s and "Feature: Crossword" in s and "fixes.toml [publication] feature" in s
    assert "not recorded" not in s


def test_a_carry_with_no_rules_recorded_says_so():
    s = says("db041ec5d1b1", {"xd_fp": "e9aa99c435de", "xd_fp_same": ["db041ec5d1b1"]})
    assert "Which publication rule carried it: not recorded" in s


def test_nothing_to_say_on_this_version_or_a_stale_one():
    rev = {"xd_fp": "e9aa99c435de", "xd_fp_same": ["db041ec5d1b1"], "xd_fp_rules": [RULE]}
    assert says("e9aa99c435de", rev) == ""   # made on this version
    assert says("000000000000", rev) == ""   # not carried: the round says it is stale itself
    assert says("", rev) == "" and says("db041ec5d1b1", None) == ""


def test_the_page_draws_it_beside_each_reviewers_verdict():
    assert "carriedBy(r.xd, rev)" in PAGE and "xd: ai.xd_fp || ''" in PAGE
