"""Build the blind page-check for slice 1: every difference between a new transcription and the shipped
edition, every value where the extra (Sonnet) reading differs from the agreed Opus pair, and a seeded
sample of the 25x25's Easier clues (which the shipped edition lacks). Each item gets a crop of its traced
box and two versions, A and B, in an order drawn by the seed; which version is which is kept in key.tsv,
apart from the agent's folder.

    python design/rethink-slice1/pagecheck.py <games worktree> <task folder> <key file>
"""
from __future__ import annotations

import random
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from blitz.run import folder as F  # noqa: E402
from blitz.run.adjudicate import _crop  # noqa: E402

CACHE = Path.home() / "Projects" / "xword-ocr" / ".cache" / "ia"
SHIPPED = {"games1980-11-01-L045": "games1980-11-01c", "games1982-05-01-L044": "games1982-05-01c",
           "games1981-01-01-L048": "games1981-01-01f", "games1981-01-01-L030": "games1981-01-01"}
HEADERS_TO_CHECK = ("Title", "Difficulty", "Author", "Byline", "Feature")


def edition(repo: Path, xdid: str) -> dict:
    return F.parse_xd(subprocess.check_output(["git", "-C", str(repo), "show", f"origin/main:edition/{xdid}.xd"],
                                              encoding="utf-8"))


def main(repo: Path, task: Path, keyf: Path) -> None:
    rng = random.Random(1206)
    task.mkdir(parents=True, exist_ok=True)
    (task / "crops").mkdir(exist_ok=True)
    rows, key = [], []

    def add(pid, vid, ours, theirs, source, boxes):
        n = f"c{len(rows) + 1:03d}"
        crop = ""
        if boxes:
            pg = boxes[0]
            _crop(CACHE, pg["scan"], pg["leaf"], [b["box"] for b in boxes]).save(task / "crops" / f"{n}.png")
            crop = f"crops/{n}.png"
        flip = rng.random() < 0.5
        a, b = (theirs, ours) if flip else (ours, theirs)
        rows.append([n, vid, crop, a if a is not None else "(nothing)", b if b is not None else "(nothing)"])
        key.append([n, pid, vid, "B" if flip else "A", source])

    for pid in sorted(F_dirs := [d.name for d in (repo / "puzzles").iterdir() if d.is_dir()]):
        d = repo / "puzzles" / pid
        tr = F.load(d, "trace.json")
        tx = F.parse_xd((d / "transcription.xd").read_text(encoding="utf-8"))
        boxes = lambda vid: (tr["values"].get(vid) or {}).get("boxes") or []
        title_boxes = boxes("header:Title")
        if pid in SHIPPED:
            ed = edition(repo, SHIPPED[pid])
            for h in HEADERS_TO_CHECK:
                if tx["headers"].get(h) != ed["headers"].get(h):
                    add(pid, f"header:{h}", tx["headers"].get(h), ed["headers"].get(h), "shipped",
                        boxes(f"header:{h}") or title_boxes)
            for k in tx["order"]:
                if k in ed["clues"] and ed["clues"][k]["text"] != tx["clues"][k]["text"]:
                    add(pid, f"clue:{k}", tx["clues"][k]["text"], ed["clues"][k]["text"], "shipped", boxes(f"clue:{k}"))
            missing = [k for k in tx["order"] if k not in ed["clues"]]
            for k in sorted(rng.sample(missing, min(10, len(missing)))):
                add(pid, f"clue:{k}", tx["clues"][k]["text"], None, "shipped lacks it (sample)", boxes(f"clue:{k}"))
            if ["".join(r) for r in tx["grid"]] != ["".join(r) for r in ed["grid"]]:
                print(pid, "grid differs from the shipped edition")
        cmp_ = F.load(d, "compare.json")
        x3 = F.parse_xd((d / "readings" / "3.xd").read_text(encoding="utf-8"))
        for it in (cmp_.get("extra", {}).get("3", {}).get("on the pair's agreed values", {}).get("first") or []):
            vid = it["id"]
            add(pid, vid, it["pair"], it["extra"], "sonnet", boxes(vid))
    lines = ["id\tvalue\tcrop\tA\tB"] + ["\t".join(r) for r in rows]
    (task / "task.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    keyf.write_text("id\tpuzzle\tvalue\tours_is\tsource\n" + "\n".join("\t".join(r) for r in key) + "\n", encoding="utf-8")
    shutil.copyfile(Path(__file__).with_name("PAGECHECK.md"), task / "PAGECHECK.md")
    print(f"{len(rows)} items")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
