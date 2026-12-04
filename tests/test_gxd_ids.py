"""blitz gxd-ids: gxd-exports.tsv's gxd_id from gxd's receipts, which re-letter EPP's puzzles at import."""
import pytest

from blitz.ship import EXPORT_COLS, gxd_ids

SRC = "https://github.com/EveryPuzzleProject/games"
HEAD = "CaptureTime\tReceivedTime\tExternalSource\tInternalSource\tSourceFilename\txdid\n"


def receipt(name, gid, received="2026-12-03", source=SRC):
    return f"2026-12-03\t{received}\t{source}\tx.zip\tgames/{name}.xd\t{gid}\n"


def exports(tmp_path, *rows):
    lines = ["\t".join(EXPORT_COLS)]
    for xdid, gid, mr in rows:
        lines.append("\t".join({"gxd_id": gid, "xdid": xdid, "gxd_mr": mr}.get(c, "") for c in EXPORT_COLS))
    (tmp_path / "gxd-exports.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")


def read(tmp_path):
    rows = (tmp_path / "gxd-exports.tsv").read_text(encoding="utf-8").splitlines()
    return [dict(zip(EXPORT_COLS, r.split("\t"))) for r in rows[1:]]


def test_ids_come_from_the_receipts_not_epps_letters(tmp_path):
    exports(tmp_path, ("games1977-09-01e", "games1977-09-01e", ""), ("games1977-09-01f", "games1977-09-01f", ""),
            ("games1977-09-01g", "games1977-09-01g", ""))
    rc = tmp_path / "receipts.tsv"
    rc.write_text(HEAD + receipt("games1977-09-01e", "games1977-09-01") + receipt("games1977-09-01f", "games1977-09-01b")
                  + receipt("games1977-09-01f", "games1977-09-01b", "2026-12-04")  # imported again: same id
                  + receipt("games1977-09-01g", "games1977-09-01c", source="https://example.org/other"), encoding="utf-8")
    r = gxd_ids(tmp_path, rc, "games", mr="rabidrat/gxd!512", write=True)
    assert r["missing"] == ["games1977-09-01g"]  # another source's receipt doesn't count
    got = {x["xdid"]: x for x in read(tmp_path)}
    assert got["games1977-09-01e"]["gxd_id"] == "games1977-09-01"
    assert got["games1977-09-01f"]["gxd_id"] == "games1977-09-01b"
    assert got["games1977-09-01f"]["exported"] == "2026-12-03" and got["games1977-09-01f"]["gxd_mr"] == "rabidrat/gxd!512"
    assert got["games1977-09-01g"]["gxd_id"] == ""  # not in gxd: no guessed id


def test_dry_run_writes_nothing_and_confirmed_rows_stay(tmp_path):
    exports(tmp_path, ("judge1924-11-01", "judge-001", "rabidrat/gxd!198"))
    before = (tmp_path / "gxd-exports.tsv").read_text(encoding="utf-8")
    rc = tmp_path / "receipts.tsv"
    rc.write_text(HEAD, encoding="utf-8")
    r = gxd_ids(tmp_path, rc, "judge")
    assert r == {"changed": [], "missing": [], "rows": 1}
    gxd_ids(tmp_path, rc, "judge", write=True)
    assert (tmp_path / "gxd-exports.tsv").read_text(encoding="utf-8") == before


def test_two_ids_for_one_file_is_an_error(tmp_path):
    exports(tmp_path, ("games1977-09-01e", "games1977-09-01e", ""))
    rc = tmp_path / "receipts.tsv"
    rc.write_text(HEAD + receipt("games1977-09-01e", "games1977-09-01") + receipt("games1977-09-01e", "games1977-09-01b"),
                  encoding="utf-8")
    with pytest.raises(ValueError):
        gxd_ids(tmp_path, rc, "games")
