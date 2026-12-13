"""blitz results: what a puzzle's row and its batch's counts carry."""
import json

from blitz.run import results as RS


def _puzzle(d, **p):
    d.mkdir(parents=True)
    (d / "puzzle.json").write_text(json.dumps({"format": "puzzle-folder/1", "id": d.name, "publication": "games",
                                               "issue": "1987-08-01", "kind": "crossword", "pages": [], **p}), encoding="utf-8")


def test_a_puzzle_pair_held_for_no_key_in_its_window_counts_under_pages_solution(tmp_path):
    why = "pages (solution): no printed key in the window fits the puzzle's black squares"
    _puzzle(tmp_path / "puzzles" / "games1987-08-01-L030", state="held", located_by={"held": [why]})
    _puzzle(tmp_path / "puzzles" / "games1987-08-01-L031", state="held", decision={"held": ["shape: marks in squares"]})
    row = RS.puzzle_row(tmp_path / "puzzles" / "games1987-08-01-L030")
    assert row["held"] == ["pages (solution)"] and row["held_why"] == [why]
    b = RS.batch_result(tmp_path, "games-1987", ["games1987-08-01-L030", "games1987-08-01-L031"])
    assert b["held_by_reason"] == {"pages (solution)": 1, "shape": 1}
    assert any(w["pid"] == "games1987-08-01-L030" and w["why"] == f"held: {why}" for w in b["waits"])


def test_a_hold_for_no_key_in_the_window_asks_for_the_keys_page():
    ask = RS.ask_of("held: pages (solution): no printed key in the window fits the puzzle's black squares")
    assert ask.startswith("held: pages (solution).") and "add its page" in ask
    assert RS.ask_of("held: shape: rebus squares") != ask
