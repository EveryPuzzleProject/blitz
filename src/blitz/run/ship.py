"""Ship one puzzle from its folder (design/rethink.md sections 1 and 2; formats/puzzle-folder.md, "Shipping").

A puzzle in state `settled` with decision `ship` is shipped: its transcription is copied to `xd/<xdid>.xd` (with the
headers the folder knows and the readers do not write: Date, Source, Solution-Source; each named in puzzle.json's
`shipped.headers` with where it came from, so the puzzle page shows it), a row is appended to provenance.jsonl pointing
to the folder, and the existing edition step (src/blitz/edition.py) makes that one puzzle's edition and its line of
shipped.tsv. A ship touches only that puzzle: no other puzzle's xd, edition, edition record or manifest row changes.

- **Run once.** A shipped puzzle whose transcription is the one it shipped is not shipped again (nothing is written).
- **Re-ship.** A shipped puzzle that a call or a bug report sent back (decide made a new transcription and passed it
  again) is shipped again under the same xdid and batch: its xd/ file, provenance row and edition are remade, and the
  manifest shows the change (the edition's sha256 and `updated_at`).
- **Its edition stands until then.** A shipped puzzle that waits or is held after a call is not shipped: its xd/ file,
  edition and manifest row stay as they were, and puzzle.json keeps `shipped` (the results page counts it as waiting).
- **The xdid.** A puzzle keeps the id it shipped with. A first ship takes the id the publication pinned for this
  puzzle (pipeline/ids.tsv's aliases by pid; else the same grid in the issue's other scan, count.json's `twins`, by
  its place in ids.tsv or fixes/xdids.tsv); else its date's next free letter, pinned in fixes/xdids.tsv.
- **Its batch.** A puzzle already in provenance.jsonl keeps the batch it shipped in (so a re-made edition of a
  published batch stays published); a first ship takes the batch it is shipped with, whose edition the owner
  publishes on the batch page.
"""
from __future__ import annotations

import difflib
import json
import re
import subprocess
from pathlib import Path

from . import folder as F

VERSION = "ship/1"
IA = "https://archive.org/details/{scan}/page/n{leaf}/mode/2up"
PROOF = "https://blitz.xwordapp.com/review/puzzle/?p="


def _world_form():
    from ..world import field_form
    return field_form


# a publication's own shipped form, named by its rules/run.json `xd_form`: (transcription, puzzle.json, repo) -> (xd text,
# the headers it added with where each came from). A publication without xd_form ships the readers' form (xd_text)
FORMS = {"world": _world_form}


class Refused(RuntimeError):
    """The folder is not ready to ship (or the repo holds something that would be overwritten)."""


# ---- what ships ------------------------------------------------------------------------------------------------------

def ready(puzzle: Path) -> tuple[bool, str]:
    """(True, '') when the folder may ship: state settled, decision ship, and decide made from the files on disk (its
    inputs and the transcription's hash as recorded). Else (False, why)."""
    p = F.load(puzzle, "puzzle.json") or {}
    dec = p.get("decision") or {}
    if p.get("state") not in ("settled", "shipped") or dec.get("decision") != "ship":   # shipped: ships again when its form changed
        return False, f"state {p.get('state')}, decision {dec.get('decision')}: only a settled puzzle decide passes ships"
    t = Path(puzzle) / "transcription.xd"
    if not t.exists() or F.text_sha(t) != dec.get("transcription"):
        return False, "transcription.xd is not the one decide wrote: run decide again"
    changed = F.changed_inputs(puzzle, dec.get("inputs") or {})
    if changed:
        return False, "decide's inputs changed since it ran (" + "; ".join(changed) + "): run decide again"
    return True, ""


def _ia(page: dict | None) -> str:
    if not page:
        return ""
    src = str(page.get("source") or "")
    if src and not src.startswith("ia:") and src != f"ia:{page.get('scan')}":
        return ""
    return IA.format(scan=page["scan"], leaf=page["leaf"])


def added_headers(p: dict) -> list[dict]:
    """The headers ship adds to the transcription: what the folder records and the readers do not write. Each with
    the value and where it came from (shown on the puzzle page)."""
    out = []
    if p.get("issue"):
        out.append({"header": "Date", "value": p["issue"], "from": "puzzle.json issue (the harvest's issue date)"})
    grid = next((g for g in p.get("pages") or [] if g["role"] == "grid"), None)
    sol = next((g for g in p.get("pages") or [] if g["role"] == "solution"), None)
    if _ia(grid):
        out.append({"header": "Source", "value": _ia(grid), "from": f"puzzle.json pages: the grid page ({grid['scan']} leaf {grid['leaf']})"})
    if _ia(sol):
        out.append({"header": "Solution-Source", "value": _ia(sol), "from": f"puzzle.json pages: the solution page ({sol['scan']} leaf {sol['leaf']})"})
    return out


# decide's notes on how values were settled (run/decide.py): provenance, kept in the folder, provenance.jsonl
# (`decision`) and on the puzzle page, never in the shipped xd, whose notes carry only printed text and the edition's
# misprint corrections (memory: what goes in gxd Notes). A person's misprint call reaches the edition as a correction.
PROVENANCE_NOTES = ("Solved, not read:", "Settled by a model, from sight:", "Called by a person:", "Typed by hand:",
                    "Left unreadable by a person:", "Misprint, as printed:", "Publication rule:")


def without_provenance(text: str) -> str:
    """The xd with decide's provenance lines taken out of its notes block (and the block, when nothing else is in it)."""
    blocks = text.rstrip("\n").split("\n\n\n")
    if len(blocks) < 4:   # header, grid, clues, notes
        return text
    kept = [ln for ln in blocks[-1].split("\n") if not ln.startswith(PROVENANCE_NOTES)]
    blocks = blocks[:-1] + (["\n".join(kept)] if any(ln.strip() for ln in kept) else [])
    return "\n\n\n".join(blocks) + "\n"


def xd_text(transcription: str, headers: list[dict]) -> str:
    """The transcription with the added headers after its own (a header it has already is left as it is), without
    decide's provenance notes (PROVENANCE_NOTES)."""
    text = without_provenance(transcription.replace("\r\n", "\n"))
    head, sep, rest = text.partition("\n\n\n")
    have = {ln.split(":", 1)[0].strip() for ln in head.split("\n") if ":" in ln}
    extra = [f"{h['header']}: {h['value']}" for h in headers if h["header"] not in have]
    return (head + ("\n" + "\n".join(extra) if extra else "") + sep + rest) if sep else text


# ---- the xdid --------------------------------------------------------------------------------------------------------

def _tsv(path: Path) -> list[dict]:
    from ..ship import _tsv as read
    return read(path)


def _twin_places(repo: Path, p: dict) -> list[tuple[str, str, str]]:
    """(scan, leaf, size) of the same grid in the issue's other scans (count.json `twins`, by the pages.json grid ids)."""
    idir = Path(repo) / "issues" / str(p.get("issue", ""))
    ct, pg = F.load(idir, "count.json"), F.load(idir, "pages.json")
    if not ct or not pg:
        return []
    z = next((z for z in ct.get("puzzles", []) if z.get("pid") == p.get("id")), None)
    grids = {g["id"]: (pp["scan"], pp["leaf"], f"{g['rows']}x{g['cols']}") for pp in pg.get("pages", []) for g in pp.get("grids", [])}
    return [(s, str(leaf), size) for t in (z or {}).get("twins") or [] if t in grids for s, leaf, size in [grids[t]]]


def assign_xdid(repo: Path, p: dict) -> tuple[str, str, dict | None]:
    """(xdid, how it was found, a new fixes/xdids.tsv row or None) for a puzzle shipping the first time."""
    from ..ship import _pins
    repo = Path(repo)
    pid = p["id"]
    alias, by_page = _pins(repo)
    if alias.get(pid):
        return alias[pid], "pipeline/ids.tsv (pinned for this puzzle's id)", None
    grid = next((g for g in p.get("pages") or [] if g["role"] == "grid"), None)
    size = f"{(p.get('grid_size') or {}).get('rows')}x{(p.get('grid_size') or {}).get('cols')}"
    places = ([(grid["scan"], str(grid["leaf"]), size)] if grid else []) + _twin_places(repo, p)
    ids_rows = _tsv(repo / "pipeline" / "ids.tsv")
    for scan, leaf, sz in places:
        hits = {x for (s, lf, z, _n), x in by_page.items() if (s, lf, z) == (scan, leaf, sz)}
        for r in ids_rows:
            if (r.get("identifier"), r.get("leaf"), r.get("size")) == (scan, leaf, sz):
                hits |= {a for a in (r.get("aliases") or "").split() if not re.search(r"-L\d", a)}
        if len(hits) == 1:
            return hits.pop(), f"pinned for its place: {scan} leaf {leaf}, {sz}" + (" (the issue's other scan)" if grid and scan != grid["scan"] else ""), None
    base = re.match(r"([a-z]+\d{4}-\d\d-\d\d)", pid)[1]
    used = (set(by_page.values()) | set(alias.values()) | {f.stem for f in (repo / "xd").glob("*.xd")}
            | {r["xdid"] for r in _tsv(repo / "shipped.tsv")} | {r["xdid"] for r in _provenance(repo)})
    for r in ids_rows:
        used |= {a for a in (r.get("aliases") or "").split() if not re.search(r"-L\d", a)}
    x = next(base + s for s in ["", *"bcdefghijklmnopqrstuvwxyz"] if base + s not in used)
    nth = sum(1 for (s, lf, z, _n) in by_page if (s, lf, z) == (grid["scan"], str(grid["leaf"]), size)) if grid else 0
    row = {"xdid": x, "identifier": grid["scan"] if grid else "", "leaf": str(grid["leaf"]) if grid else "", "size": size, "nth": str(nth)}
    return x, "its date's next free letter (pinned in fixes/xdids.tsv)", row


def _provenance(repo: Path) -> list[dict]:
    from ..ship import provenance
    return provenance(repo)


def _pin(repo: Path, row: dict) -> None:
    f = Path(repo) / "fixes" / "xdids.tsv"
    cols = ("xdid", "identifier", "leaf", "size", "nth")
    f.parent.mkdir(parents=True, exist_ok=True)
    if not f.exists():
        f.write_text("\t".join(cols) + "\n", encoding="utf-8", newline="\n")
    with f.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write("\t".join(row[c] for c in cols) + "\n")


# ---- what a ship records ---------------------------------------------------------------------------------------------

def blitz_version() -> str:
    """'blitz 0.1.0+g<sha>' (with .dirty when the checkout has changes): the code that shipped."""
    here = Path(__file__).resolve().parents[3]
    try:
        sha = subprocess.run(["git", "-C", str(here), "rev-parse", "--short=7", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(here), "status", "--porcelain", "--", "src"], capture_output=True, text=True).stdout.strip()
        return f"{F.TOOL}+g{sha}" + (".dirty" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return F.TOOL


# a reader's letter correction applies with a note that no person confirmed it (the owner, 2026-12-08;
# design/rethink-slice5.md, follow-up 1): the edition step words the note by this kind
UNCONFIRMED = "proposed by a reader, unconfirmed"
# a key letter a reader set from sense over a printed shape that reads as another (decide key_letters_from_sense)
KEY_FROM_SENSE = "a key letter read from sense"


def marks(puzzle: Path) -> list[dict]:
    """The edition's corrections, in the edition step's shape (src/blitz/edition.py corrected()): people's misprint
    calls (calls.jsonl), and the readers' suspected misprints decide recorded as proposals (decision
    `misprints_proposed`; a person's call on the value stands instead). The xd keeps the value as printed."""
    from . import calls as C
    key = lambda vid: ("meta:" + vid.split(":", 1)[1].lower()) if vid.startswith("header:") else vid
    people = [{"key": key(v), "printed": str(c.get("chosen") or ""), "meant": str(c.get("correction") or ""),
               "by": (c.get("who") or {}).get("name", "a person"), "kind": "person"}
              for v, c in sorted(C.standing(puzzle).items()) if c.get("choice") == "misprint"]
    dec = (F.load(puzzle, "puzzle.json") or {}).get("decision") or {}
    readers = [{"key": key(x["value"]), "printed": x["printed"], "meant": x["meant"], "by": f"{x['by']}'s doubt: {x['why']}",
                "kind": UNCONFIRMED if x.get("unconfirmed") else "proposed by a reader"}
               for x in dec.get("misprints_proposed") or []]
    keyed = [{"key": x["value"], "printed": x["printed"], "meant": x["meant"], "by": f"{x['by']}'s doubt: {x['why']}",
              "kind": KEY_FROM_SENSE} for x in dec.get("key_letters_from_sense") or []]
    return people + readers + keyed


def provenance_row(puzzle: Path, p: dict, xdid: str, batch: str, text: str, at: str, tools: dict, headers: list[dict]) -> dict:
    from ..ship import fingerprint
    dec = p["decision"]
    chk = F.load(puzzle, "checks.json") or {}
    called = dec.get("called_by_person") or []
    pages = {r: [f"{g['scan']} leaf {g['leaf']}" for g in p["pages"] if g["role"] == r] for r in ("grid", "clues", "continuation", "solution")}
    return {"xdid": xdid, "pid": p["id"], "batch": batch, "run": "puzzle folder", "folder": f"puzzles/{p['id']}",
            "packet": "", "packet_xd": "", "xd": fingerprint(text),
            "shipped": {"at": at[:10], "made": at, "rule": dec.get("version", ""), "ai_ready": "", "grade": dec.get("grade"),
                        "by": "decide, by rule" + (f", with {len(called)} call(s) by a person" if called else ""),
                        "why": f"passes: ships as {dec.get('grade')} (design/rethink.md section 2)"},
            "said": [], "edits": {"applied": [], "from": "", "records": [], "packet": []},
            "corrections": marks(puzzle), "notes": [],
            "check": {"passed": chk.get("passed"), "failed": chk.get("failed"), "skipped": chk.get("skipped")}, "codes": [],
            "sources": {"grid": "; ".join(pages["grid"]), "clues": "; ".join(pages["clues"] + pages["continuation"]), "key": "; ".join(pages["solution"])},
            "printed": [], "transcription_sha256": F.text_sha(puzzle / "transcription.xd"),
            "decision": {k: dec.get(k) for k in ("version", "grade", "solved_not_read", "settled_by_model", "called_by_person", "typed", "misprints")},
            # a publication's run rule decide applied (rules/run.json, e.g. GAMES' section heads are not a Feature)
            **({"rules_applied": dec["rule_applied"]} if dec.get("rule_applied") else {}),
            "headers_added": headers, "tools": tools, "proof_url": PROOF + p["id"]}



def form_change(p: dict, drift: str, was: dict) -> dict:
    """Why a re-ship changed only the lines the form writes from puzzle.json (the transcription and its corrections are
    the shipped ones): the lines added and taken out, the shipped xd's fingerprint, and the reason, named from its source
    where the folder records one. A `Solution-Source` line that comes with a solution page a person pinned
    (pair.pin_past_located: the puzzle shipped with no key page, or the wrong one) says which pin and who said it.
    decide's verdict carries: it is a verdict on the transcription, which is the one that shipped."""
    lines = [ln for ln in drift.splitlines() if ln[:1] in "+-" and not ln.startswith(("+++", "---"))]
    added, gone = [ln[1:] for ln in lines if ln[0] == "+"], [ln[1:] for ln in lines if ln[0] == "-"]
    sol = next((g for g in p.get("pages") or [] if g.get("role") == "solution"), None)
    pinned = bool(sol and str(sol.get("area_from", "")).startswith("pinned"))
    keyed = any(ln.startswith("Solution-Source:") for ln in added + gone)
    why = (f"the key page came from a pin ({sol['scan']} leaf {sol['leaf']} {sol.get('area')}): {sol.get('how', '')}"
           if pinned and keyed else "the form alone changed: the lines it writes from puzzle.json")
    return {"why": why, "added": added, "removed": gone, "was": was.get("xd_fp", ""),
            "verdict": "carried: decide's verdict is on the transcription, which is the one shipped (header lines only)"}

def _shipped_form(puzzle: Path, p: dict, repo: Path) -> tuple[str, list[dict]] | None:
    """The xd text this folder ships as now (its publication's form, or the readers' form), or None when the form is unknown."""
    form = (F.run_rules(puzzle).get("xd_form") or "")
    if form:
        if form not in FORMS:
            return None
        return FORMS[form]()(without_provenance((puzzle / "transcription.xd").read_text(encoding="utf-8").replace("\r\n", "\n")), p, repo)
    headers = added_headers(p)
    return xd_text((puzzle / "transcription.xd").read_text(encoding="utf-8"), headers), headers


def _same_form(puzzle: Path, p: dict, repo: Path, was: dict) -> bool:
    """The xd the folder ships as now is the shipped file (a change to the publication's form, such as an Incomplete
    header, makes it another)."""
    now = _shipped_form(puzzle, p, repo)
    return now is not None and now[0] == (repo / was["xd"]).read_text(encoding="utf-8").replace("\r\n", "\n")


def _same_corrections(puzzle: Path, repo: Path, was: dict) -> bool:
    """Its corrections are the shipped ones (a key letter read from sense, a reader's proposal: they reach the edition)."""
    row = {r["xdid"]: r for r in _provenance(repo)}.get(was.get("xdid")) or {}
    return (row.get("corrections") or []) == marks(puzzle)


def _same_as_shipped(puzzle: Path, p: dict, repo: Path, was: dict) -> bool:
    """Run once: nothing to ship again only when the form and the corrections are the shipped ones."""
    return _same_form(puzzle, p, repo, was) and _same_corrections(puzzle, repo, was)


def ship(puzzle: Path, repo: Path, batch: str = "", pub: str = "", today: str = "", dry_run: bool = False,
         reform: bool = False) -> dict:
    """Ship (or re-ship) one settled puzzle. Returns {status: shipped | reshipped | unchanged | refused, xdid, why, ...}.

    A re-ship that only the form code's output asks for (the transcription, the shipped file and the corrections are
    the shipped ones; the publication's form now writes the xd otherwise, its wording included) is refused for a
    puzzle whose shipped.tsv row is published, unless `reform`: a published puzzle never changes with no person seeing
    the difference. With `reform` it ships again and the puzzle's log keeps the diff (review of blitz #170)."""
    from ..ship import fingerprint
    from .. import edition
    puzzle, repo = Path(puzzle), Path(repo)
    p = F.load(puzzle, "puzzle.json") or {}
    was = p.get("shipped") or {}
    t = puzzle / "transcription.xd"
    if (was and p.get("state") in ("shipped", "settled") and t.exists() and was.get("transcription") == F.text_sha(t)
            and (repo / was.get("xd", "-")).exists() and F.text_sha(repo / was["xd"]) == was.get("xd_sha256")
            and _same_as_shipped(puzzle, p, repo, was)):
        if not dry_run and p.get("state") != "shipped":  # decided again with nothing new: shipped as it was
            F.log(puzzle, "ship", f"unchanged: {was['xdid']} is this transcription, shipped {was.get('at', '')[:10]}", state="shipped")
        return {"status": "unchanged", "pid": p["id"], "xdid": was["xdid"], "why": "the transcription it shipped"}
    ok, why = ready(puzzle)
    if not ok:
        return {"status": "refused", "pid": p.get("id"), "xdid": was.get("xdid", ""), "why": why}
    drift, published = None, False   # the form's change alone, as a diff of the shipped xd, when that is all that changed
    if (was and was.get("transcription") == F.text_sha(t) and (repo / was.get("xd", "-")).exists()
            and F.text_sha(repo / was["xd"]) == was.get("xd_sha256") and _same_corrections(puzzle, repo, was)):
        now = _shipped_form(puzzle, p, repo)
        old_text = (repo / was["xd"]).read_text(encoding="utf-8").replace("\r\n", "\n")
        drift = "".join(difflib.unified_diff(old_text.splitlines(True), (now[0] if now else "").splitlines(True),
                                             f"{was['xd']} (shipped)", f"{was['xd']} (the form now)"))
        published = edition.read_manifest(repo).get(was["xdid"], {}).get("status") == "published"
        if published and not reform:
            return {"status": "refused", "pid": p["id"], "xdid": was["xdid"], "drift": drift,
                    "why": "form drift on a published puzzle: only the form code's output changed (the transcription and "
                           "corrections are the shipped ones); ship it again with --reform to change the published xd "
                           "(the diff goes to the puzzle's log)"}
    t_sha = F.text_sha(t)
    prov = {r["xdid"]: r for r in _provenance(repo)}
    if was:
        xdid, how, pin = was["xdid"], "the id it shipped with", None
    else:
        xdid, how, pin = assign_xdid(repo, p)
    old = prov.get(xdid)
    if old and old.get("pid") not in (p["id"], None) and old.get("run") == "puzzle folder":
        return {"status": "refused", "pid": p["id"], "xdid": xdid, "why": f"{xdid} shipped from another folder ({old['pid']})"}
    batch = (old or {}).get("batch") or batch or next(iter(p.get("batches") or []), "")
    if not batch:
        return {"status": "refused", "pid": p["id"], "xdid": xdid, "why": "no batch: name one (--batch) for a first ship"}
    pub = pub or p.get("publication") or re.match(r"[a-z]+", p["id"])[0]
    form = (F.run_rules(puzzle).get("xd_form") or "")
    if form:   # a publication's own shipped form (rules/run.json xd_form): its code, by name (FORMS)
        if form not in FORMS:
            return {"status": "refused", "pid": p["id"], "xdid": xdid, "why": f"rules/run.json xd_form {form!r} is not one of {sorted(FORMS)}"}
        text, headers = FORMS[form]()(without_provenance((puzzle / "transcription.xd").read_text(encoding="utf-8").replace("\r\n", "\n")), p, repo)
    else:
        headers = added_headers(p)
        text = xd_text((puzzle / "transcription.xd").read_text(encoding="utf-8"), headers)
    target = repo / "xd" / f"{xdid}.xd"
    before = target.read_text(encoding="utf-8").replace("\r\n", "\n") if target.exists() else None
    at = F.now()
    tr = F.load(puzzle, "trace.json") or {}
    tools = {"blitz": blitz_version(), "ship": VERSION, "decide": (p.get("decision") or {}).get("version"),
             "trace": tr.get("toolset") or tr.get("version"), "edition": edition.code_version()}
    status = "reshipped" if was else ("replaces the old pipeline's ship" if old else "shipped")
    res = {"status": status, "pid": p["id"], "xdid": xdid, "xdid_from": how, "batch": batch, "xd": f"xd/{xdid}.xd",
           "before": before, "text": text, "headers": headers}
    if dry_run:
        return res
    if pin:
        _pin(repo, pin)
    target.parent.mkdir(exist_ok=True)
    target.write_text(text, encoding="utf-8", newline="\n")
    row = provenance_row(puzzle, p, xdid, batch, text, at, tools, headers)
    if drift:   # shipped again with the transcription and corrections it shipped with: only the form's lines changed
        row["form_change"] = form_change(p, drift, was)
    if old and old.get("run") != "puzzle folder":
        row["replaces"] = {"run": old.get("run"), "packet": old.get("packet"), "xd": old.get("xd"), "shipped": old.get("shipped")}
    with (repo / "provenance.jsonl").open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    ed = edition.run(repo, pub, only={xdid}, today=today)
    man = edition.read_manifest(repo).get(xdid) or {}
    rec = F.load(repo, "pipeline/edition.json") or {}
    entry = (rec.get("puzzles") or {}).get(xdid) or {}
    shipped = {"version": VERSION, "at": at, "xdid": xdid, "xdid_from": how, "batch": batch, "xd": f"xd/{xdid}.xd",
               "xd_sha256": F.text_sha(target), "xd_fp": fingerprint(text), "transcription": t_sha, "headers": headers,
               "edition": {"status": entry.get("status"), "path": man.get("edition", ""), "sha256": man.get("edition_sha256", ""),
                           "held": entry.get("held") or [], "kinds": entry.get("kinds") or []},
               "manifest": {"status": man.get("status"), "why": man.get("why", ""), "updated_at": man.get("updated_at", "")},
               "tools": tools, "grade": p["decision"].get("grade")}
    p = F.load(puzzle, "puzzle.json")
    p["ships"] = (p.get("ships") or []) + ([was] if was else [])
    p["shipped"] = shipped
    p.pop("withdrawn", None)   # shipped again after a withdrawal
    F.save(puzzle, "puzzle.json", p)
    F.log(puzzle, "ship", f"{status}: {xdid} ({how}), batch {batch}; edition {entry.get('status')}, manifest {man.get('status')}"
          + (f" ({man.get('why')})" if man.get("why") else "")
          + (f"; the form alone changed{' (--reform: published)' if reform and published else ''}, the diff:\n{drift}" if drift else ""), state="shipped")
    res.update(edition=shipped["edition"], manifest=shipped["manifest"], summary={k: ed[k] for k in ("made", "remade", "unchanged", "held")})
    return res


def withdraw(puzzle: Path, repo: Path, why: str, pub: str = "", by: str = "", today: str = "", published: bool = False) -> dict:
    """Take a shipped puzzle out: its xd/ file goes, provenance.jsonl gets a standing row for it in the ship rows' form
    (the last ship row, with `withdrawn`: when, why, by whom), and the edition step marks its shipped.tsv row withdrawn.
    The folder keeps its `shipped` record (the xdid it ships with again) and gets `withdrawn`. A puzzle whose shipped.tsv
    row is published is refused unless `published` (the CLI's --withdraw-published): taking a puzzle out of a published
    edition is a person's decision, said in so many words. Returns {status, xdid, why}."""
    from .. import edition
    puzzle, repo = Path(puzzle), Path(repo)
    p = F.load(puzzle, "puzzle.json") or {}
    was = p.get("shipped") or {}
    if not was:
        return {"status": "refused", "pid": p.get("id"), "xdid": "", "why": "never shipped: nothing to withdraw"}
    xdid = was["xdid"]
    last = {r["xdid"]: r for r in _provenance(repo)}.get(xdid)
    if not last:
        return {"status": "refused", "pid": p["id"], "xdid": xdid, "why": f"provenance.jsonl has no row for {xdid}"}
    if last.get("withdrawn") and not (repo / "xd" / f"{xdid}.xd").exists():
        return {"status": "unchanged", "pid": p["id"], "xdid": xdid, "why": f"withdrawn {last['withdrawn']['at']}"}
    if edition.read_manifest(repo).get(xdid, {}).get("status") == "published" and not published:
        return {"status": "refused", "pid": p["id"], "xdid": xdid,
                "why": "published: taking it out of a published edition needs --withdraw-published (and --person, who decided)"}
    at = F.now()
    gone = {"at": at[:10], "made": at, "why": why, "by": by or "blitz puzzle withdraw",
            "xd": was.get("xd", f"xd/{xdid}.xd"), "xd_sha256": was.get("xd_sha256", "")}
    (repo / "xd" / f"{xdid}.xd").unlink(missing_ok=True)
    with (repo / "provenance.jsonl").open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps({**last, "withdrawn": gone}, ensure_ascii=False) + "\n")
    edition.run(repo, pub or p.get("publication") or re.match(r"[a-z]+", p["id"])[0], only={xdid}, today=today)
    p = F.load(puzzle, "puzzle.json")
    p["withdrawn"] = gone
    F.save(puzzle, "puzzle.json", p)
    F.log(puzzle, "ship", f"withdrawn: xd/{xdid}.xd taken out: {why}")
    return {"status": "withdrawn", "pid": p["id"], "xdid": xdid, "why": why}


# ---- calls on a shipped puzzle ---------------------------------------------------------------------------------------

def reopen(puzzle: Path, values: list[str]) -> None:
    """A call or a bug report taken in on a shipped puzzle: it waits on those values until decide and ship run again.
    Its xd, edition and manifest row stand meanwhile; puzzle.json keeps `shipped`."""
    p = F.load(puzzle, "puzzle.json") or {}
    if p.get("state") != "shipped":
        return
    F.log(puzzle, "calls", "a call on a shipped puzzle: it waits on " + ", ".join(v.split(":", 1)[-1] for v in values)
          + " until decide and ship run again; its edition stands meanwhile", state="waiting")
