"""blitz gxd-ids: gxd-exports.tsv's gxd_id from gxd's receipts, which re-letter EPP's puzzles at import."""
import json

import pytest

from blitz.ship import EXPORT_COLS, gxd_ids, write_exports

SRC = "https://github.com/EveryPuzzleProject/games"
HEAD = "CaptureTime\tReceivedTime\tExternalSource\tInternalSource\tSourceFilename\txdid\n"


def receipt(name, gid, received="2026-12-03", source=SRC, path=None):
    return f"2026-12-03\t{received}\t{source}\tx.zip\t{path or f'games/{name}.xd'}\t{gid}\n"


def exports(tmp_path, *rows):
    lines = ["\t".join(EXPORT_COLS)]
    for xdid, gid, mr in rows:
        lines.append("\t".join({"gxd_id": gid, "xdid": xdid, "gxd_mr": mr}.get(c, "") for c in EXPORT_COLS))
    (tmp_path / "gxd-exports.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")


def read(tmp_path):
    rows = (tmp_path / "gxd-exports.tsv").read_text(encoding="utf-8").splitlines()
    return {r.split("\t")[1]: dict(zip(EXPORT_COLS, r.split("\t"))) for r in rows[1:]}


def test_ids_come_from_the_receipts_not_epps_letters(tmp_path):
    exports(tmp_path, ("games1977-09-01e", "games1977-09-01e", ""), ("games1977-09-01f", "games1977-09-01f", ""),
            ("games1977-09-01g", "games1977-09-01g", ""))
    rc = (HEAD + receipt("games1977-09-01e", "games1977-09-01") + receipt("games1977-09-01f", "games1977-09-01b")
          + receipt("games1977-09-01f", "games1977-09-01b", "2026-12-04")  # imported again: same id
          + receipt("games1977-09-01g", "games1977-09-01c", source="https://example.org/other"))
    r = gxd_ids(tmp_path, "games", rc, {"games1977-09-01", "games1977-09-01b", "games1977-09-01c"}, mr="rabidrat/gxd!512",
                write=True)
    assert r["missing"] == ["games1977-09-01g"]  # another source's receipt doesn't count
    got = read(tmp_path)
    assert got["games1977-09-01e"]["gxd_id"] == "games1977-09-01"
    assert got["games1977-09-01f"]["gxd_id"] == "games1977-09-01b"
    assert got["games1977-09-01f"]["exported"] == "2026-12-03" and got["games1977-09-01f"]["gxd_mr"] == "rabidrat/gxd!512"
    assert got["games1977-09-01g"]["gxd_id"] == ""  # not in gxd: no guessed id


def test_a_publication_gxd_took_by_ship_export_is_refused(tmp_path):
    """Judge/Collegian-style receipts name scan pages, not EPP files: their ids are blitz's own and must not be emptied."""
    exports(tmp_path, ("collegian1978-01-20", "collegian1978-01-20", ""))
    before = (tmp_path / "gxd-exports.tsv").read_text(encoding="utf-8")
    rc = HEAD + receipt("", "collegian1978-01-20", source="https://github.com/EveryPuzzleProject/collegian",
                        path="details/x/page/n3.jpg")
    with pytest.raises(ValueError, match="isn't imported from EPP's editions"):
        gxd_ids(tmp_path, "collegian", rc, {"collegian1978-01-20"}, write=True)
    assert (tmp_path / "gxd-exports.tsv").read_text(encoding="utf-8") == before


def test_a_stale_receipt_id_is_passed_over_for_the_one_gxd_has(tmp_path):
    exports(tmp_path, ("games1977-09-01e", "games1977-09-01e", ""))
    rc = HEAD + receipt("games1977-09-01e", "games1977-09-01") + receipt("games1977-09-01e", "games1977-09-01d", "2026-12-09")
    r = gxd_ids(tmp_path, "games", rc, {"games1977-09-01d"})  # gxd moved it to d since
    assert r["changed"] == [("games1977-09-01e", "games1977-09-01e", "games1977-09-01d")]


def test_a_receipt_id_gxd_no_longer_has_is_an_error(tmp_path):
    exports(tmp_path, ("games1977-09-01e", "games1977-09-01e", ""))
    rc = HEAD + receipt("games1977-09-01e", "games1977-09-01")
    with pytest.raises(ValueError, match="gxd has none of them"):
        gxd_ids(tmp_path, "games", rc, set())


def test_two_live_ids_for_one_file_is_an_error(tmp_path):
    exports(tmp_path, ("games1977-09-01e", "games1977-09-01e", ""))
    rc = HEAD + receipt("games1977-09-01e", "games1977-09-01") + receipt("games1977-09-01e", "games1977-09-01b")
    with pytest.raises(ValueError):
        gxd_ids(tmp_path, "games", rc, {"games1977-09-01", "games1977-09-01b"})


def test_a_gxd_url_written_another_way_still_matches(tmp_path):
    exports(tmp_path, ("games1977-09-01e", "games1977-09-01e", ""))
    rc = HEAD + receipt("games1977-09-01e", "games1977-09-01", source="http://github.com/EveryPuzzleProject/games.git")
    assert gxd_ids(tmp_path, "games", rc, {"games1977-09-01"})["changed"]


def test_write_exports_keeps_an_empty_gxd_id_and_starts_a_new_row_at_its_xdid(tmp_path):
    (tmp_path / "xd").mkdir()
    for x in ("games1977-09-01g", "games1977-11-01"):
        (tmp_path / "xd" / f"{x}.xd").write_text(f"Title: T\nDate: {x[5:]}\n\n\nA\n\n\nA1. a ~ A\n", encoding="utf-8")
    (tmp_path / "provenance.jsonl").write_text("".join(json.dumps({"xdid": x, "pid": x}) + "\n"
                                                       for x in ("games1977-09-01g", "games1977-11-01")), encoding="utf-8")
    exports(tmp_path, ("games1977-09-01g", "", ""))  # gxd-ids found gxd hasn't it
    write_exports(tmp_path, "games")
    got = read(tmp_path)
    assert got["games1977-09-01g"]["gxd_id"] == ""
    assert got["games1977-11-01"]["gxd_id"] == "games1977-11-01"
