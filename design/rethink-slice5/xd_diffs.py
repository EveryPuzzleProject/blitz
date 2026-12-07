"""The xd diffs of rethink slice 5: each puzzle the folder ship replaced, its old xd (git HEAD of the games branch
before the ship, or a ref given) against the new one: headers, grid squares, clue lines, notes. Writes <out>/<xdid>.diff
(a unified diff) and prints a markdown table.

    python design/rethink-slice5/xd_diffs.py <games repo> <ref> <out folder> <xdid>...
"""
import difflib
import re
import subprocess
import sys
from pathlib import Path

CLUE = re.compile(r"^([AD]\d+)(?:\. | \^([\w-]+): )")


def parts(text):
    blocks = text.replace("\r\n", "\n").strip("\n").split("\n\n\n")
    head = dict(l.split(": ", 1) for l in blocks[0].split("\n") if ": " in l)
    grid = blocks[1].split("\n") if len(blocks) > 1 else []
    clues, notes = {}, []
    for blk in blocks[2:]:
        for l in blk.split("\n"):
            m = CLUE.match(l)
            if m:
                clues[(m[1], m[2] or "")] = l
            elif l.strip():
                notes.append(l)
    return head, grid, clues, notes


repo, ref, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)
print("| xdid | headers changed | grid squares differ | main clues differ | main clues only old / only new | other-set clue lines old / new | notes lines old / new |")
print("|---|---|---|---|---|---|---|")
for x in sys.argv[4:]:
    old = subprocess.run(["git", "-C", str(repo), "show", f"{ref}:xd/{x}.xd"], capture_output=True, text=True, encoding="utf-8").stdout
    new = (repo / "xd" / f"{x}.xd").read_text(encoding="utf-8")
    (out / f"{x}.diff").write_text("".join(difflib.unified_diff(old.splitlines(True), new.splitlines(True), f"old/xd/{x}.xd", f"new/xd/{x}.xd")), encoding="utf-8", newline="\n")
    ho, go, co, no = parts(old)
    hn, gn, cn, nn = parts(new)
    hd = [k for k in sorted(set(ho) | set(hn)) if ho.get(k) != hn.get(k)]
    gd = sum(a != b for ra, rb in zip(go, gn) for a, b in zip(ra, rb)) + abs(len("".join(go)) - len("".join(gn)))
    main_o = {k: v for k, v in co.items() if not k[1]}
    main_n = {k: v for k, v in cn.items() if not k[1]}
    cd = sum(1 for k in set(main_o) & set(main_n) if main_o[k] != main_n[k])
    sets_o = sum(1 for k in co if k[1]); sets_n = sum(1 for k in cn if k[1])
    print(f"| {x} | {', '.join(hd)} | {gd} | {cd} | {len(set(main_o) - set(main_n))} / {len(set(main_n) - set(main_o))} | {sets_o} / {sets_n} | {len(no)} / {len(nn)} |")
