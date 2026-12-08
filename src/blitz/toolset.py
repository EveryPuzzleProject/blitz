"""The xword-ocr blitz runs: the pinned 1.0 toolset, and the 0.x line for the old pipeline (design/rethink.md
section 5; design/rethink-slice4.md).

- **The pin.** The new run and harvest (`blitz puzzle trace`, `blitz harvest scan|pair`) run xword-ocr's tools
  from a checkout (`uv run --project <checkout> xword-ocr ...`) whose version must be XWORD_OCR, the release
  blitz is pinned to: a checkout of its tag (v1.0.1), or main while it is still that version. Another version is refused
  (set BLITZ_XWORD_OCR_UNPINNED=1 to run one anyway, e.g. while building the next release: the files it
  writes name its own version, never the pin's). Repinning is a one-line change here, after the release's
  regression numbers are in its notes. The version string is not enough: the checkout must be the release
  itself (its HEAD the tag, nothing changed: `xword-ocr version --json`, one call per process). A checkout
  of the right version that is not the release (main after it, a changed worktree) runs with a warning, and
  every file it writes says which code it was (`xword-ocr==1.0.1+g<sha>`).
- **0.x.** The old pipeline's commands (import-reviews, relink, signoff, volunteer-sync, task-packets,
  triage, watch, ...) run from a checkout of xword-ocr's branch 0.x, with the folder that holds the
  harvests (`~/Projects/xword-ocr`: harvests/, .cache/) as the working folder.

Where: XWORD_OCR (env) or ~/Projects/xword-ocr for 1.0; XWORD_OCR_0X (env) or ~/Projects/xword-ocr-0.x for 0.x.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import tomllib

from .work import Stop

XWORD_OCR = "1.0.1"   # the pinned release: tag v1.0.1 of EveryPuzzleProject/xword-ocr
PROJECTS = Path.home() / "Projects"
DATA = PROJECTS / "xword-ocr"   # the folder that holds harvests/ and .cache/ (images, artifacts)


def version_of(checkout: Path) -> str | None:
    try:
        return tomllib.loads((Path(checkout) / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    except (OSError, KeyError, tomllib.TOMLDecodeError):
        return None


def checkout(path: str | Path | None = None) -> Path:
    """The 1.0 checkout: path, else $XWORD_OCR, else ~/Projects/xword-ocr."""
    return Path(path or os.environ.get("XWORD_OCR") or DATA)


def pinned(path: str | Path | None = None) -> Path:
    """The 1.0 checkout, after checking it is the pinned release; raises Stop when it isn't."""
    c = checkout(path)
    v = version_of(c)
    if v == XWORD_OCR:
        st = stamp_of(c)
        if not st.get("release") and not os.environ.get("BLITZ_XWORD_OCR_UNPINNED"):
            print(f"warning: xword-ocr at {c} is {XWORD_OCR} but not the release itself ({st.get('stamp') or st.get('error')}): "
                  f"the files it writes name that code. For the release, check out tag v{XWORD_OCR}.", file=sys.stderr, flush=True)
        return c
    if os.environ.get("BLITZ_XWORD_OCR_UNPINNED"):
        print(f"warning: xword-ocr at {c} is {v}, not the pinned {XWORD_OCR} (BLITZ_XWORD_OCR_UNPINNED is set)", flush=True)
        return c
    if v is None:
        raise Stop(f"No xword-ocr checkout at {c}. blitz is pinned to xword-ocr {XWORD_OCR}: clone "
                   f"EveryPuzzleProject/xword-ocr and check out tag v{XWORD_OCR} there, or give its path "
                   f"(--xword-ocr, or the XWORD_OCR environment variable).")
    hint = (" It is the old pipeline's line: give the 1.0 checkout for the new run and harvest."
            if v.startswith("0.") else "")
    raise Stop(f"xword-ocr at {c} is {v}; blitz is pinned to {XWORD_OCR} (src/blitz/toolset.py).{hint} Check out tag "
               f"v{XWORD_OCR} (`git -C {c} worktree add ../xword-ocr-v{XWORD_OCR} v{XWORD_OCR}`) and pass it with "
               f"--xword-ocr or XWORD_OCR, or repin blitz after that release's regression run.")


@lru_cache(maxsize=8)
def stamp_of(checkout: Path) -> dict:
    """`xword-ocr version --json` of a checkout: {version, stamp, release}, or {error} when it can't say."""
    try:
        p = subprocess.run(command(Path(checkout), "version", "--json"), check=False, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=120)
        return json.loads(p.stdout.strip().splitlines()[-1])
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return {"error": "xword-ocr version --json did not answer"}


def old(path: str | Path | None = None) -> Path:
    """The 0.x checkout (the old pipeline): path, else $XWORD_OCR_0X, else ~/Projects/xword-ocr-0.x; raises Stop
    when it isn't one."""
    c = Path(path or os.environ.get("XWORD_OCR_0X") or PROJECTS / "xword-ocr-0.x")
    v = version_of(c)
    if v is None or not v.startswith("0."):
        raise Stop(f"No xword-ocr 0.x checkout at {c} (found version {v}). The old pipeline's commands are on xword-ocr's "
                   f"branch 0.x: `git -C {DATA} worktree add {c} 0.x`, or give its path (XWORD_OCR_0X).")
    return c


def command(project: Path, *args: str, extra: tuple[str, ...] = ()) -> list[str]:
    """The command line that runs an xword-ocr command with that checkout's code."""
    return ["uv", "run", "--project", str(project), *extra, "xword-ocr", *args]


def run_old(args: list[str], cwd: Path = DATA, project: Path | None = None) -> subprocess.CompletedProcess:
    """An old pipeline command, with 0.x's code, in the folder that holds the harvests."""
    return subprocess.run(command(old(project), *args), check=False, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace")
