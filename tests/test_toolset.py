"""The xword-ocr pin (toolset.py): the run and harvest take only the pinned release; old commands take 0.x."""
import pytest

from blitz import toolset
from blitz.work import Stop


def checkout(tmp, version):
    tmp.mkdir(parents=True, exist_ok=True)
    (tmp / "pyproject.toml").write_text(f'[project]\nname = "xword-ocr"\nversion = "{version}"\n', encoding="utf-8")
    return tmp


def test_the_pin_takes_the_pinned_release_only(tmp_path, monkeypatch):
    monkeypatch.delenv("BLITZ_XWORD_OCR_UNPINNED", raising=False)
    monkeypatch.setattr(toolset, "stamp_of", lambda c: {"stamp": f"xword-ocr=={toolset.XWORD_OCR}", "release": True})
    assert toolset.pinned(checkout(tmp_path / "a", toolset.XWORD_OCR)) == tmp_path / "a"
    with pytest.raises(Stop, match="old pipeline"):
        toolset.pinned(checkout(tmp_path / "b", "0.1.0"))
    with pytest.raises(Stop, match="No xword-ocr checkout"):
        toolset.pinned(tmp_path / "none")
    with pytest.raises(Stop, match="pinned to 1.1.1"):
        toolset.pinned(checkout(tmp_path / "d", "1.1.0"))   # the release before the pin is refused
    monkeypatch.setenv("BLITZ_XWORD_OCR_UNPINNED", "1")
    assert toolset.pinned(checkout(tmp_path / "c", "1.2.0")) == tmp_path / "c"


def test_old_commands_take_a_0x_checkout(tmp_path):
    assert toolset.old(checkout(tmp_path / "a", "0.1.0")) == tmp_path / "a"
    with pytest.raises(Stop, match="branch 0.x"):
        toolset.old(checkout(tmp_path / "b", toolset.XWORD_OCR))
    assert toolset.command(tmp_path, "trace", "x")[:4] == ["uv", "run", "--project", str(tmp_path)]


def test_the_right_version_that_is_not_the_release_warns(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("BLITZ_XWORD_OCR_UNPINNED", raising=False)
    monkeypatch.setattr(toolset, "stamp_of", lambda c: {"stamp": f"xword-ocr=={toolset.XWORD_OCR}+gabc1234", "release": False})
    assert toolset.pinned(checkout(tmp_path / "a", toolset.XWORD_OCR)) == tmp_path / "a"
    assert "+gabc1234" in capsys.readouterr().err


def test_the_pin_is_1_1_1():
    assert toolset.XWORD_OCR == "1.1.1"   # tag v1.1.1: a loose clue match outside its tight neighbours' span gives way to the span (xword-ocr #118)


def test_grid_env_sets_the_publications_shaded_blocks_and_clears_a_stray_one(tmp_path, monkeypatch):
    world = {"grid": {"shaded_blocks": True, "why": "FUN printed its blocks as shading"}}
    monkeypatch.setenv("XWORD_SHADED_BLOCKS", "1")   # left in an operator's shell: not the publication's rule
    assert "XWORD_SHADED_BLOCKS" not in toolset.grid_env({})
    assert "XWORD_SHADED_BLOCKS" not in toolset.grid_env({"grid": {"shaded_blocks": False}}, {"A": "1"})
    assert toolset.grid_env(world, {"A": "1"}) == {"A": "1", "XWORD_SHADED_BLOCKS": "1"}
    assert toolset.grid_settings(world) == {"shaded_blocks": True} and toolset.grid_settings({}) == {}
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "harvest.json").write_text('{"grid": {"shaded_blocks": true}}', encoding="utf-8")
    assert toolset.shaded_blocks(toolset.repo_rules(tmp_path)) and toolset.repo_rules(tmp_path / "none") == {}
    for rec in (tmp_path / "pipeline", tmp_path / "pipeline" / "scan", tmp_path / "pipeline" / "ia"):
        assert toolset.records_repo(rec) == tmp_path
