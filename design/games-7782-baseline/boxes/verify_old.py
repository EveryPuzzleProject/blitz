"""Old-scan checks: failure classes, eye-check samples (seed 7), second witness, loose boxes."""
import difflib
import json
import random
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import align_old as O  # noqa: E402

A = O.A
H2 = O.H2
CROPS = HERE / "crops"
CROPS.mkdir(exist_ok=True)
NNS = [f"{i:02d}" for i in range(1, 13)]

rows, pages = [], {}
for nn in NNS:
    d = json.loads((HERE / f"{nn}.boxes.json").read_text(encoding="utf-8"))
    pages[nn] = [A.Page(nm, A.load_ocr(it, lf)[0]) for nm, it, lf in A.puzzle_pages(nn)]
    for k, c in enumerate(d["clues"]):
        rows.append({"nn": nn, "src": d["source"], "idx": k, **c})


# -- 1. failure classes for clues not found
def label_norm(r):
    return A.norm(r["label"].lstrip("AD") if r["src"] == "judge" else r["label"])


def classify(r):
    t = A.norm(r["text"])
    best = (0, None)
    for p in pages[r["nn"]]:
        for b in p.b:
            sm = difflib.SequenceMatcher(None, t, b["n"], autojunk=False)
            cov = sum(m.size for m in sm.get_matching_blocks() if m.size >= 3) / max(1, len(t))
            if cov > best[0]:
                best = (cov, b)
    cov, b = best
    if b is None or cov < 0.35:
        return "ocr missed / garbled", None
    extra = len(b["n"]) - cov * len(t)
    if cov >= 0.85:
        lab = label_norm(r)
        if extra > len(lab) + 4:
            return "merged with neighbouring text", b["text"]
        return "text read, not joined to its number (number misread / separate)", b["text"]
    return "line read only in part", b["text"]


fail = {}
for r in rows:
    if r["status"] == "none":
        k, t = classify(r)
        r["fail"], r["fail_box"] = k, t
        fail.setdefault((r["src"], k), []).append(f"{r['nn']} {r['label']}: {t}")

# -- 5. loose boxes from aligned neighbours (same page, same column, printed order)
by_nn = {}
for r in rows:
    by_nn.setdefault(r["nn"], []).append(r)


def loose(r):
    seq = by_nn[r["nn"]]
    i = r["idx"]
    prev = next((seq[j] for j in range(i - 1, -1, -1) if seq[j]["status"] == "high"), None)
    nxt = next((seq[j] for j in range(i + 1, len(seq)) if seq[j]["status"] == "high"), None)
    if not prev or not nxt:
        return None
    a, b = prev["boxes"][-1], nxt["boxes"][0]
    if a["page"] != b["page"]:
        return None
    ax0, ay0, ax1, ay1 = a["box"]
    bx0, by0, bx1, by1 = b["box"]
    lh = min(ay1 - ay0, by1 - by0)
    gap_clues = nxt["idx"] - prev["idx"] - 1
    same_col = abs(ax0 - bx0) < 3 * lh and by0 > ay1 - 0.3 * lh
    if not same_col or by0 - ay1 > (gap_clues * 4 + 1) * lh:
        return None
    return {"page": a["page"], "box": [round(min(ax0, bx0)), round(ay1), round(max(ax1, bx1)), round(by0)],
            "between": [prev["label"], nxt["label"]]}


for r in rows:
    if r["status"] != "high":
        r["loose"] = loose(r)

# -- samples (seed 7)
rng = random.Random(7)
hw = [r for r in rows if r["status"] == "high" and r["src"] == "world"]
hj = [r for r in rows if r["status"] == "high" and r["src"] == "judge"]
SA = rng.sample(hw, 15) + rng.sample(hj, 15)
dw = [r for r in rows if r["status"] == "doubtful" and r["src"] == "world"]
dj = [r for r in rows if r["status"] == "doubtful" and r["src"] == "judge"]
SB = dw + rng.sample(dj, 30 - len(dw)) if len(dw) + len(dj) > 30 else dw + dj


def strip_lab(r, s):
    lab = label_norm(r)
    return s[len(lab):] if s.startswith(lab) else re.sub(r"^\d+", "", s)


matched = [r for r in rows if r["status"] in ("high", "doubtful")]
agree = {}
for r in matched:
    r["agree"] = strip_lab(r, r["ocr_norm"]) == A.norm(r["text"])
    agree.setdefault(r["src"], [0, 0])
    agree[r["src"]][0] += r["agree"]
    agree[r["src"]][1] += 1
disw = [r for r in matched if not r["agree"] and r["src"] == "world"]
disj = [r for r in matched if not r["agree"] and r["src"] == "judge"]
SC = rng.sample(disw, min(15, len(disw))) + rng.sample(disj, min(10, len(disj)))
looses = [r for r in rows if r["status"] == "none" and r.get("loose")]
SD = rng.sample(looses, min(12, len(looses)))

# -- crops and sheets
try:
    FONT = ImageFont.truetype("arial.ttf", 22)
except OSError:
    FONT = ImageFont.load_default()
_img = {}


def page_img(nn, page):
    if (nn, page) not in _img:
        f = next((H2 / "input" / nn).glob(f"{page}_full.*"))
        _img[(nn, page)] = Image.open(f).convert("RGB")
    return _img[(nn, page)]


def crop(nn, boxes, pad=10):
    ims = []
    for b in boxes:
        x0, y0, x1, y1 = b["box"]
        ims.append(page_img(nn, b["page"]).crop((max(0, x0 - pad), max(0, y0 - pad), x1 + pad, y1 + pad)))
    if not ims:
        return None
    w = max(i.width for i in ims)
    out = Image.new("RGB", (w, sum(i.height for i in ims) + 10 * (len(ims) - 1)), "white")
    y = 0
    for i in ims:
        out.paste(i, (0, y))
        y += i.height + 10
    return out


def sheet(name, sample, boxes_of=lambda r: r["boxes"], extra=lambda r: ""):
    tiles = []
    for k, r in enumerate(sample):
        c = crop(r["nn"], boxes_of(r))
        if c is not None:
            c.save(CROPS / f"{name}{k:02d}_{r['nn']}_{r['label']}.png")
            scale = min(1.0, 1300 / c.width, 300 / c.height)
            if c.height * 2.2 < 60:
                scale = max(scale, 2.0)
            c = c.resize((max(1, int(c.width * min(scale, 2.5))), max(1, int(c.height * min(scale, 2.5)))))
        cap = [f"#{k} [{r['nn']} {r['src']} {r['label']}] score {r['score']} {r['status']}",
               f"xd : {r['text']}"[:130], f"ocr: {r['ocr']}"[:130]]
        if extra(r):
            cap.append(extra(r)[:130])
        tiles.append((cap, c))
    for s in range(0, len(tiles), 8):
        chunk = tiles[s:s + 8]
        h = sum(30 * len(cap) + (c.height if c else 30) + 30 for cap, c in chunk)
        im = Image.new("RGB", (1400, h), "white")
        dr = ImageDraw.Draw(im)
        y = 5
        for cap, c in chunk:
            for line in cap:
                dr.text((10, y), line.encode("ascii", "replace").decode(), fill="blue", font=FONT)
                y += 30
            if c:
                im.paste(c, (10, y))
                dr.rectangle((9, y - 1, 10 + c.width, y + c.height), outline="red")
                y += c.height
            y += 30
        im.save(HERE / f"sheet_{name}_{s // 8}.jpg", quality=88)


sheet("A", SA)
sheet("B", SB)
sheet("C", SC)
sheet("D", SD, boxes_of=lambda r: [r["loose"]], extra=lambda r: f"loose box between {r['loose']['between']}")

# -- summaries
out = {"fail": {f"{s}|{k}": v for (s, k), v in fail.items()},
       "agree": agree,
       "disagree_counts": {"world": len(disw), "judge": len(disj)},
       "samples": {n: [(r["nn"], r["label"]) for r in S] for n, S in (("A", SA), ("B", SB), ("C", SC), ("D", SD))}}
cover = {}
for r in rows:
    c = cover.setdefault(r["src"], {"clues": 0, "high": 0, "doubtful": 0, "none": 0, "loose_for_nonhigh": 0})
    c["clues"] += 1
    c[r["status"]] += 1
    if r["status"] != "high" and r.get("loose"):
        c["loose_for_nonhigh"] += 1
out["cover"] = cover
(HERE / "summary.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
for (s, k), v in sorted(fail.items()):
    print(s, k, len(v))
print(json.dumps(agree), json.dumps(out["disagree_counts"]), json.dumps(cover))
