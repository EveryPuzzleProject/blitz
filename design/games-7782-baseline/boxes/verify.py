"""Draw the eye-check samples (seed 7) and cut crops + contact sheets.

sample A: 40 high-confidence boxes; sample B: all doubtful (up to 30);
sample C: 15 clues where the OCR text disagrees with the transcription beyond
punctuation/spacing (for the second-witness check).
"""
import json
import random
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
H = Path(r"~\AppData\Local\Temp\claude\a74ffadd4c979236\145498fb-e36e-4424-8a5e-e499c1eb2b63\scratchpad\h2h")
CROPS = OUT / "crops"
CROPS.mkdir(exist_ok=True)

rows = []
for i in range(1, 13):
    nn = f"{i:02d}"
    d = json.loads((OUT / f"{nn}.boxes.json").read_text(encoding="utf-8"))
    for c in d["clues"]:
        rows.append({"nn": nn, **c})

rng = random.Random(7)
high = [r for r in rows if r["status"] == "high"]
doubt = [r for r in rows if r["status"] == "doubtful"]
A = rng.sample(high, 40)
B = doubt if len(doubt) <= 30 else rng.sample(doubt, 30)


def strip_num(s):
    return re.sub(r"^\d+", "", s)


def disagrees(r):
    return strip_num(r["ocr_norm"]) != strip_num(r["target_norm"])


matched = [r for r in rows if r["status"] in ("high", "doubtful")]
dis = [r for r in matched if disagrees(r)]
C = rng.sample(dis, 15)

try:
    FONT = ImageFont.truetype("arial.ttf", 22)
except OSError:
    FONT = ImageFont.load_default()

_img = {}


def page_img(nn, page):
    k = (nn, page)
    if k not in _img:
        _img[k] = Image.open(H / "input" / nn / f"{page}_full.jpg").convert("RGB")
    return _img[k]


def crop(r, pad=12):
    ims = []
    for b in r["boxes"]:
        im = page_img(r["nn"], b["page"])
        x0, y0, x1, y1 = b["box"]
        ims.append(im.crop((max(0, x0 - pad), max(0, y0 - pad), x1 + pad, y1 + pad)))
    if not ims:
        return None
    w = max(i.width for i in ims)
    h = sum(i.height for i in ims) + 10 * (len(ims) - 1)
    out = Image.new("RGB", (w, h), "white")
    y = 0
    for i in ims:
        out.paste(i, (0, y))
        y += i.height + 10
    return out


def sheet(name, sample, extra=lambda r: ""):
    W, maxw, maxh = 1500, 1000, 260
    tiles = []
    for k, r in enumerate(sample):
        c = crop(r)
        tag = f"{name}{k:02d}_{r['nn']}_{r['label'].replace('^', '-')}"
        if c is not None:
            c.save(CROPS / f"{tag}.jpg", quality=88)
            c.thumbnail((maxw, maxh))
        cap = [f"#{k} [{r['nn']} {r['label']}] score {r['score']} {r['status']}",
               f"xd : {r['text']}"[:120], f"ocr: {r['ocr']}"[:120]]
        e = extra(r)
        if e:
            cap.append(e[:120])
        tiles.append((cap, c))
    per = 8
    for s in range(0, len(tiles), per):
        chunk = tiles[s:s + per]
        h = sum(30 * len(cap) + (c.height if c else 30) + 30 for cap, c in chunk)
        im = Image.new("RGB", (W, h), "white")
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
        im.save(OUT / f"sheet_{name}_{s // per}.jpg", quality=85)


sheet("A", A)
sheet("B", B)
sheet("C", C, lambda r: f"ocr_norm {strip_num(r['ocr_norm'])} | xd_norm {strip_num(r['target_norm'])}")
json.dump({"A": [(r["nn"], r["label"]) for r in A], "B": [(r["nn"], r["label"]) for r in B],
           "C": [(r["nn"], r["label"]) for r in C],
           "counts": {"matched": len(matched), "disagree": len(dis), "high": len(high), "doubtful": len(doubt)}},
          open(OUT / "samples.json", "w"), indent=1)
print(len(matched), len(dis), len(high), len(doubt))
