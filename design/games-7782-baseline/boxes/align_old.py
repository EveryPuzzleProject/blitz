"""Run ../align.py UNCHANGED on the h2h2 set (old scans): only the input plumbing and the
clue-label parsing are replaced here.

OCR used (all recorded by the pipeline, nothing re-run):
  Judge: xword-ocr/.cache/ia/<item>/leafNNNN.ocr.json (RapidOCR lines), the leaf picked by
         pixel identity with the input image (05's map.tsv lists its two leaves the other way).
  World: newyorkworld/hand-read/ocr/<page>.tsv (the nyw-s1 run's ocr stage, dumped per page),
         page files pixel-identical to input/NN/p1_full.png.
Labels: Judge "A1."/"D1." -> printed number "1"; World "2-3." -> printed "2-3" (normalised
to "23", as the page prints it). World clues get the internal label "W2-3" so that
align's context step treats the single printed list as one sequence; output strips it.
"""
import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import align as A  # noqa: E402  (the unchanged method)

H2 = Path(r"~\AppData\Local\Temp\claude\a74ffadd4c979236\145498fb-e36e-4424-8a5e-e499c1eb2b63\scratchpad\h2h2")
P = Path(r"~\Projects")
JUDGE = {  # nn -> [(page, cache item, leaf)]  (checked pixel-identical)
    "03": [("p1", "sim_judge_1927-03-19_92", 31)],
    "05": [("p1", "sim_judge_1925-07-04_89", 33), ("p2", "sim_judge_1925-07-04_89", 34)],
    "06": [("p1", "sim_judge_1932-08_103", 31)],
    "08": [("p1", "sim_judge_1926-09-25_91", 31)],
    "11": [("p1", "sim_judge_1937-08_113", 30)],
    "12": [("p1", "sim_judge_1937-06_112", 30)],
}
WORLD = {"01": "Milwaukee_Sentinel_1914_08_16_82", "02": "Milwaukee_Sentinel_1914_02_01_66_fun",
         "04": "Milwaukee_Sentinel_1914_06_14_87", "07": "Milwaukee_Sentinel_1914_05_03_95",
         "09": "Milwaukee_Sentinel_1914_07_12_79", "10": "Milwaukee_Sentinel_1914_04_12_88"}


def parse_xd(path):
    clues, seen = [], set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip() == "Notes:":
            break
        m = re.match(r"^([AD])(\d+)\. (.*?)(?: ~ (\S*))?\s*$", line)
        if m:
            d, n, text, ans = m.groups()
            label, num = f"{d}{n}", n
        else:
            m = re.match(r"^([A-Za-z0-9]+-[A-Za-z0-9]+)\. (.*?)(?: ~ (\S*))?\s*$", line)
            if not m:
                continue
            num, text, ans = m.groups()
            label = f"W{num}"
        if label in seen:
            label += "#2"
        seen.add(label)
        clues.append({"label": label, "num": num, "set": "main", "text": text, "answer": ans or ""})
    return clues


def puzzle_pages(nn):
    if nn in JUDGE:
        return JUDGE[nn]
    return [("p1", WORLD[nn], 0)]


def load_ocr(item, leaf):
    if item.startswith("sim_judge"):
        p = P / "xword-ocr" / ".cache" / "ia" / item / f"leaf{leaf:04d}.ocr.json"
        return json.loads(p.read_text(encoding="utf-8")), "legacy ocr.json (recorded)"
    rows = csv.DictReader((P / "newyorkworld" / "hand-read" / "ocr" / f"{item}.tsv").open(encoding="utf-8"),
                          delimiter="\t", quoting=csv.QUOTE_NONE)
    return [{"text": r["text"], "x0": float(r["x0"]), "y0": float(r["y0"]), "x1": float(r["x1"]),
             "y1": float(r["y1"]), "score": float(r["score"])} for r in rows], "newyorkworld hand-read/ocr tsv"


A.parse_xd, A.puzzle_pages, A.load_ocr, A.H = parse_xd, puzzle_pages, load_ocr, H2

if __name__ == "__main__":
    args = sys.argv[1:]
    out = HERE
    if "--v1" in args:
        args.remove("--v1")
        A.SPLIT = A.CONTEXT = False
        out = HERE / "v1"
        out.mkdir(exist_ok=True)
    for nn in args or [f"{i:02d}" for i in range(1, 13)]:
        res = A.run(nn)
        res["source"] = "judge" if nn in JUDGE else "world"
        for c in res["clues"]:
            if c["label"].startswith("W"):
                c["label"] = c["label"][1:]
        (out / f"{nn}.boxes.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
        cnt = {k: sum(1 for c in res["clues"] if c["status"] == k) for k in ("high", "doubtful", "none")}
        print(nn, res["source"], len(res["clues"]), cnt, res["seconds_align"], flush=True)
