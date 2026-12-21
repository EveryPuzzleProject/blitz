import sys, random, os, importlib.util
H = sys.argv[1]
spec = importlib.util.spec_from_file_location("score", os.path.join(H, "score.py"))
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
WORLD = {"01","02","04","07","09","10"}
rng = random.Random(1914)
out = []
for nn in [f"{i:02d}" for i in range(1, 13)]:
    c = S.parse(os.path.join(H, "out", nn + ".xd")); k = S.parse(os.path.join(H, "key", nn + ".xd"))
    n = 15 if nn in WORLD else 8
    agree = sorted([x for x in c["clues"] if x in k["clues"] and S.norm(k["clues"][x][0]) not in ("", "missing")
                    and c["clues"][x][0] == k["clues"][x][0]], key=S.sortkey)
    cells = []
    for r, row in enumerate(k["grid"]):
        for col, ch in enumerate(row):
            if ch.isalpha() and r < len(c["grid"]) and col < len(c["grid"][r]) and c["grid"][r][col] == ch:
                cells.append((r + 1, col + 1, ch))
    cs = rng.sample(agree, n); ls = rng.sample(cells, n)
    for x in cs:
        out.append(f"{nn}\tclue\t{S.label(x)}\t{c['clues'][x][2]}\t{c['clues'][x][0]}\t{c['clues'][x][1]}")
    for (r, col, ch) in ls:
        out.append(f"{nn}\tcell\tr{r}c{col}\t\t{ch}\t")
open(os.path.join(H, "judge", "sample.tsv"), "w", encoding="utf-8").write("nn\tkind\twhere\tcand_label\tvalue\tanswer\n" + "\n".join(out) + "\n")
print("\n".join(out))
