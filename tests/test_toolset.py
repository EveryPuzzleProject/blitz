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
    monkeypatch.setenv("BLITZ_XWORD_OCR_UNPINNED", "1")
    assert toolset.pinned(checkout(tmp_path / "c", "1.1.0")) == tmp_path / "c"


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
