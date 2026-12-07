"""Draw the 100 Collegian dates for slice 3 (seed 1207): ten runs of ten consecutive issues, five in each key era.

Keys ran in the puzzle's own issue to 1978-08 and in the next issue from 1978-09 (collegian_truth.py prints the
offsets by month). Runs of consecutive issues keep each puzzle's key window (its issue and the next) mostly
inside the sample, so fewer extra issues are fetched. Every issue of the archive's list is drawn from, absent
ones included (they score false finds). Writes collegian-dates.tsv: date, era, run, and the truth in brief.
"""
import random
from pathlib import Path

from collegian_truth import truth

SEED, RUNS_PER_ERA, RUN = 1207, 5, 10
ERA_SPLIT = "1978-09-01"


def draw(t: dict) -> list[tuple[str, str, int]]:
    rnd = random.Random(SEED)
    dates = sorted(t)
    out = []
    for era, sel in (("same issue", [d for d in dates if d < ERA_SPLIT]), ("next issue", [d for d in dates if d >= ERA_SPLIT])):
        taken: set[int] = set()
        n = 0
        while n < RUNS_PER_ERA:
            s = rnd.randrange(0, len(sel) - RUN)
            span = set(range(s - 1, s + RUN + 1))  # a gap of one between runs
            if span & taken:
                continue
            taken |= span
            n += 1
            out += [(d, era, len(out) // RUN + 1) for d in sel[s:s + RUN]]
    return sorted(out)


if __name__ == "__main__":
    t = truth()
    rows = draw(t)
    lines = ["date\tera\trun\tverdict\tseq\tkey"]
    for d, era, run in rows:
        r = t[d]
        k = r.get("key")
        ks = "" if r["verdict"] != "found" else ("none printed" if k is None else f"{k['issue']} p{k['seq']}" if isinstance(k, dict) else str(k))
        lines.append(f"{d}\t{era}\t{run}\t{r['verdict']}\t{r['seq'] or ''}\t{ks}")
    Path(__file__).with_name("collegian-dates.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    import collections
    print(len(rows), collections.Counter(t[d]["verdict"] for d, _, _ in rows),
          collections.Counter("none" if t[d].get("key") is None else "key" for d, _, _ in rows if t[d]["verdict"] == "found"))
    print(sorted({(run, d) for d, _, run in rows})[::10])
