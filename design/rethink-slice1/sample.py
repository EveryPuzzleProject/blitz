"""The draw of slice 1's six GAMES 1980-82 puzzles (design/rethink-slice1.md), seed 1206.

    python design/rethink-slice1/sample.py [<games repo>] [<harvest folder>]

Source: the games repo's origin/main pipeline/ship/games-1980-82.json (125 puzzles), the baseline's
map.tsv (origin/claude/games-baseline, its 12 puzzles are left out), and the harvest's proof packets
(their ocr.json `stages.pages` say which leaves the puzzle was read from: the puzzle must be located).

4 shipped. Pool: shipped, not in the baseline, a printed key (no `no-key` in lacks), a packet with
its pages recorded. Strata by grid size from the shipped xd: S = 15x15, M = any other up to 22 on a
side, L = 25x25. random.Random(1206): one S, one M, one L (rng.choice over the sorted pids), then one
more from what is left of the pool, any size.

2 held. Pool: held, not in the baseline, a crossword whose pages and key the 2026-11-30 holds check
found right (blitz memory games-8082-holds-check: kinds 6 and 7, 1982-11 L040 and 1981-11 L020). Left
out: the five not-crosswords (kind 2) and the six cryptic warm-up 5x5s (kind 1: their linked key is
another puzzle's, so they are not located, and cryptics are deferred). The pool is two, so both are
taken, as the baseline took all four of its held pool.
"""
from __future__ import annotations

import json
import random
import subprocess
import sys
from pathlib import Path

GAMES = Path(sys.argv[1] if len(sys.argv) > 1 else Path.home() / "Projects" / "games")
HARVEST = Path(sys.argv[2] if len(sys.argv) > 2 else Path.home() / "Projects" / "xword-ocr" / "harvests" / "games-8082")
HELD_POOL_PIDS = ("games1981-11-01-L020", "games1982-11-01-L040")


def git_show(repo: Path, spec: str) -> str:
    return subprocess.check_output(["git", "-C", str(repo), "show", spec], text=True, encoding="utf-8")


def baseline_pids() -> set[str]:
    here = Path(__file__).resolve().parents[2]
    tsv = git_show(here, "origin/claude/games-baseline:design/games-7782-baseline/map.tsv")
    return {ln.split("\t")[1] for ln in tsv.splitlines()[1:] if ln.strip()}


def size(xd: str) -> tuple[int, int]:
    blocks = xd.replace("\r\n", "\n").split("\n\n\n")
    rows = [r for r in blocks[1].split("\n") if r.strip()]
    return len(rows[0]), len(rows)


def located(pid: str) -> bool:
    f = HARVEST / "proof" / "run1-handsoff" / pid / "ocr.json"
    return f.exists() and bool(json.loads(f.read_text(encoding="utf-8")).get("stages", {}).get("pages"))


def main() -> None:
    ship = json.loads(git_show(GAMES, "origin/main:pipeline/ship/games-1980-82.json"))
    base = baseline_pids()
    strata: dict[str, list[str]] = {"S": [], "M": [], "L": []}
    for p in ship["puzzles"]:
        if p["status"] != "shipped" or p["pid"] in base or "no-key" in (p.get("lacks") or []) or not located(p["pid"]):
            continue
        w, h = size(git_show(GAMES, f"origin/main:xd/{p['xdid']}.xd"))
        cls = "S" if (w, h) == (15, 15) else "L" if (w, h) == (25, 25) else "M" if max(w, h) <= 22 else None
        if cls:
            strata[cls].append(p["pid"])
    rng = random.Random(1206)
    pick = []
    for cls in ("S", "M", "L"):
        pool = sorted(strata[cls])
        pick.append((rng.choice(pool), "shipped", cls, len(pool)))
    rest = sorted(x for v in strata.values() for x in v if x not in {p[0] for p in pick})
    pick.append((rng.choice(rest), "shipped", "any", len(rest)))
    held = [p["pid"] for p in ship["puzzles"] if p["status"] == "held" and p["pid"] not in base]
    for pid in HELD_POOL_PIDS:
        assert pid in held, pid
        pick.append((pid, "held", "-", len(HELD_POOL_PIDS)))
    print("pid\tstatus\tstratum\tpool")
    for row in pick:
        print("\t".join(map(str, row)))


if __name__ == "__main__":
    main()
