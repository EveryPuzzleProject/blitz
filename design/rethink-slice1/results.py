"""The slice-1 results table, from the six puzzle folders only (nothing recomputed).

    python design/rethink-slice1/results.py <games worktree>/puzzles
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def load(d: Path, name: str):
    f = d / name
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def main(root: Path) -> None:
    print("| puzzle | was | grid | values | agreed | differ, settled how | checks | clues tight / loose / page | squares | state | Opus readers: tokens, min | adjudicator: tokens, min | Sonnet: tokens, min, differs on agreed |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    tot = {"opus_tok": 0, "opus_s": 0.0, "son_tok": 0, "son_s": 0.0, "adj_tok": 0, "values": 0, "agreed": 0, "son_diff": 0,
           "son_values": 0, "tight": 0, "loose": 0, "page": 0}
    was = {"games1981-11-01-L020": "held", "games1982-11-01-L040": "held"}
    for d in sorted(x for x in root.iterdir() if (x / "puzzle.json").exists()):
        p, c, ch, tr = load(d, "puzzle.json"), load(d, "compare.json"), load(d, "checks.json"), load(d, "trace.json")
        rd = {n: load(d, f"readings/{n}.json") for n in (1, 2, 3)}
        g = p["grid_size"]
        diffs = []
        for x in c["differ"]:
            s = x.get("settled") or {}
            diffs.append(f"{x['id'].split(':', 1)[1]}: " + ("model, sight" if s.get("by") == "adjudicator" else f"waits ({s.get('waits') or x.get('route', {}).get('why')})"))
        cl = tr["counts"]["clues"]
        sq = ", ".join(f"{k} {v}" for k, v in tr["counts"]["squares"].items())
        dec = p.get("decision") or {}
        state = p["state"] + (f" ({dec.get('grade')})" if dec.get("grade") else "")
        why = "; ".join(dec.get("held", []) + dec.get("waits", []))
        opus_tok = sum(rd[n]["tokens"] or 0 for n in (1, 2))
        opus_s = sum(rd[n]["seconds"] or 0 for n in (1, 2))
        adj = c.get("adjudication") or {}
        e = c.get("extra", {}).get("3", {}).get("on the pair's agreed values", {})
        print(f"| {p['id']} | {was.get(p['id'], 'shipped')} | {g['cols']}x{g['rows']} | {c['counts']['values']} | "
              f"{c['counts']['agreement']:.2%} | {'; '.join(diffs) or 'none'} | {ch['passed']} pass, {ch['failed']} fail | "
              f"{cl['tight']} / {cl['loose']} / {cl['page']} | {sq} | {state}{': ' + why if why else ''} | "
              f"{opus_tok:,}, {opus_s / 60:.1f} | {(adj.get('tokens') or 0):,}, {(adj.get('seconds') or 0) / 60:.1f} | "
              f"{rd[3]['tokens']:,}, {rd[3]['seconds'] / 60:.1f}, {e.get('differs', 0)} of {e.get('values', 0)} |")
        tot["opus_tok"] += opus_tok
        tot["opus_s"] += opus_s
        tot["son_tok"] += rd[3]["tokens"]
        tot["son_s"] += rd[3]["seconds"]
        tot["adj_tok"] += adj.get("tokens") or 0
        tot["values"] += c["counts"]["values"]
        tot["agreed"] += c["counts"]["agreed"]
        tot["son_diff"] += e.get("differs", 0)
        tot["son_values"] += e.get("values", 0)
        for k in ("tight", "loose", "page"):
            tot[k] += cl[k]
    n = tot["tight"] + tot["loose"] + tot["page"]
    print()
    print(f"Totals: {tot['agreed']:,} of {tot['values']:,} values agreed ({tot['agreed'] / tot['values']:.2%}); clues tight "
          f"{tot['tight'] / n:.1%}, loose {tot['loose'] / n:.1%}, page only {tot['page'] / n:.1%} of {n}; Opus readers "
          f"{tot['opus_tok']:,} tokens, {tot['opus_s'] / 60:.1f} agent-minutes; adjudicator {tot['adj_tok']:,} tokens; Sonnet "
          f"{tot['son_tok']:,} tokens, {tot['son_s'] / 60:.1f} agent-minutes, differs from the agreed pair on {tot['son_diff']} of "
          f"{tot['son_values']:,} values.")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
