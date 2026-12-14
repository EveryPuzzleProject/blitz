"""`blitz drive <repo> --issues ... --batch <name>`: one command runs a year (or an issue range) through the run.

A script drives the deterministic stages (blitz design/run-driver.md); it never launches a model itself. At each model
stage (map, read, adjudicate) it writes the tasks that are ready, lists them (runs/drive/<batch>-ready.json, and a short
list on stdout), and stops. The session running it starts each listed task as an Agent subagent, at most 4 at a time,
with the prompt the list gives, and runs `blitz drive` again: the drive picks up the outputs from disk, collects them
and goes on to the next stage. (Headless `claude -p` runs are not used: they bill pay-as-you-go credits, not the
plan; the owner ruled them out, 2026-12-11.) Everything else (collect, count, pair, compare, trace, checks, decide,
ship, results) runs as code, by the same functions the run's own commands call.

It resumes from what is on disk. A stage runs only where its output is missing or its inputs changed: an issue whose
map.json was made from the current pages.json is not mapped again, a puzzle with two voting readings is not read
again, a decided puzzle is not decided again. A task whose outputs are on disk is collected, not listed again.

Each model task's usage is measured from its subagent's own transcript (`<claude config>/projects/*/*/subagents/
agent-*.jsonl`, the one whose prompt names the task folder): tokens by kind summed over every model call it made,
priced at list prices. It goes into the record the task's collect step writes (map.json, readings/<n>.json,
compare.json's adjudication). The Agent tool's own usage notice is not used: it gives the agent's last context size,
not its whole use. The driver itself uses no model: its row in batches/<name>.cost.tsv says so.

Stages, in order (`--stages` picks some; the default is all but ship):
    harvest   blitz harvest scan, pages and map-task for the issues
    map       a map task per issue that has no map.json from its current pages.json; map-collect; count
    pair      pair, when an issue was counted in this drive, has no pairing.json, or a pin bears on it since its pairing
    batch     every in-scope puzzle of the issues into batches/<batch>.tsv
    read      two blind readers per located puzzle; collect
    settle    compare, trace, checks, decide for puzzles read and not yet decided
    adjudicate  an adjudicator for waiting puzzles with differing values on tight boxes; collect; trace, checks, decide
    ship      settled puzzles of the batch, the site's calls taken in first (blitz puzzle ship)
    results   results/<pub>.json
"""
from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

from . import folder as F

MODEL = "claude-opus-5-5"
STAGES = ("harvest", "map", "pair", "batch", "read", "settle", "adjudicate", "ship", "results")
DEFAULT_STAGES = tuple(s for s in STAGES if s != "ship")
ABANDONED_AFTER = 30 * 60   # seconds: a subagent transcript that has not ended and not grown for this long was stopped
TASK_FILE = ".drive-task.json"   # in a task folder: when the drive listed it, its kind and its prompt
AT_ONCE = 4                       # subagents the session runs at a time (the owner's limit, 2026-12-11)

# The prompts the GAMES 1985 run session gave its agents (Agent tool, general-purpose, Opus 5.5), word for word, with
# the task folder filled in. The readers' and adjudicators' rules are in their task folders (READ.md, ADJUDICATE.md).
PROMPTS = {
    "map": ("You are mapping one issue of {publication} for a digitizing pipeline. Your task folder is {task}. Read task.md "
            "and MAP.md in that folder and follow them exactly; look at the page images in its pages/ folder with the Read "
            "tool. Read only files in that folder. Write map.json and done.txt there, as MAP.md says. Never transcribe "
            "clues or answers. When done, reply with one line: the number of grids mapped and how many are crosswords."),
    "read": ("Your task folder is {task}. Read READ.md and task.txt in that folder and follow them exactly. Work only from "
             "the files in that folder. When you have written the files READ.md asks for, reply with one line: done, and "
             "how many doubts you listed."),
    "adjudicate": ("Your task folder is {task}. Read ADJUDICATE.md and task.tsv in that folder and follow them exactly. Work "
                   "only from the files in that folder. When you have written answers.tsv, reply with one line: done, and "
                   "how many calls you answered."),
}
OUTPUTS = {"map": ("map.json",), "read": ("out.xd",), "adjudicate": ("answers.tsv",)}   # a finished task has written these
# everything a task writes as its answer: what an unfinished attempt left is set aside into attempts/<n>/ before the task
# is listed again, so a partial out.xd never passes for the next agent's
WRITES = {"map": ("map.json", "done.txt"), "read": ("out.xd", "doubts.tsv", "notes.md"), "adjudicate": ("answers.tsv",)}
PUBLICATION_NAMES = {"games": "GAMES magazine"}
# list prices, $ per million tokens (cache writes: 5-minute and 1-hour). A model not here is not priced: its task is
# recorded unmeasured (tokens, no dollars), with an exception, so the results page marks a floor
PRICES = {"claude-opus-5-5": {"input": 4.0, "output": 20.0, "cache_read": 0.2, "cache_write_5m": 5.0, "cache_write_1h": 8.0},
          "claude-fable-5-2": {"input": 8.0, "output": 40.0, "cache_read": 0.2, "cache_write_5m": 10.0, "cache_write_1h": 16.0},
          "claude-sonnet-5-5": {"input": 2.0, "output": 10.0, "cache_read": 0.1, "cache_write_5m": 2.5, "cache_write_1h": 4.0},
          # Haiku 5.5's prices hold for prompts up to 100K tokens; a call whose prompt is longer (input, cache reads and
          # cache writes together) is priced at its `long` rates ($0.50 / $2.50, the cache kinds alike)
          "claude-haiku-5-5": {"input": 0.1, "output": 0.5, "cache_read": 0.01, "cache_write_5m": 0.125, "cache_write_1h": 0.2,
                               "long": {"over": 100_000, "input": 0.5, "output": 2.5, "cache_read": 0.05,
                                        "cache_write_5m": 0.625, "cache_write_1h": 1.0}}}


# ---- one model task: measured from its subagent's transcript -------------------------------------------------------


@dataclass
class Result:
    """What a model task's subagent (or subagents: a task listed again after an unfinished one) used."""
    ok: bool
    usage: dict = field(default_factory=dict)   # input, output, cache_read, cache_write: summed over its model calls
    dollars: float = 0.0
    seconds: float = 0.0
    model: str = MODEL
    transcripts: list[str] = field(default_factory=list)
    models: list[str] = field(default_factory=list)     # every model its calls used
    unpriced: list[str] = field(default_factory=list)   # those not in PRICES: no dollars, so not measured
    error: str = ""

    @property
    def measured(self) -> bool:
        return bool(self.transcripts) and not self.unpriced

    @property
    def tokens(self) -> int | None:
        return sum(int(v) for v in self.usage.values()) if self.transcripts else None

    def cost(self) -> dict:
        """The record's cost fields: usage by kind and dollars from the transcripts; nothing when none was found, and no
        dollars when a model it used has no price here."""
        if not self.transcripts:
            return {}
        src = f"the subagent transcript{'s' if len(self.transcripts) > 1 else ''} ({', '.join(self.transcripts)})"
        if self.unpriced:
            return {"usage": dict(self.usage), "models": list(self.models),
                    "dollars_from": f"not priced: {', '.join(self.unpriced)} has no list price in blitz drive; usage from {src}"}
        return {"usage": dict(self.usage), "dollars": round(self.dollars, 4), "models": list(self.models),
                "dollars_from": f"{src}: every model call's usage, at list prices"}


def transcripts_root() -> Path:
    """Where Claude Code keeps session transcripts: <config dir>/projects (CLAUDE_CONFIG_DIR, else ~/.claude)."""
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"


def _first_prompt(f: Path) -> str:
    try:
        with f.open(encoding="utf-8") as h:
            for line in h:
                d = json.loads(line)
                if d.get("type") == "user":
                    c = (d.get("message") or {}).get("content")
                    return c if isinstance(c, str) else " ".join(b.get("text", "") for b in c or [] if isinstance(b, dict))
    except (OSError, json.JSONDecodeError):
        pass
    return ""


def find_transcripts(task: Path, root: Path, since: float) -> list[Path]:
    """The subagent transcripts, written since `since`, whose first prompt names this task folder."""
    names = {f"Your task folder is {task}.", f"Your task folder is {Path(task).as_posix()}."}
    out = []
    for f in Path(root).glob("*/*/subagents/agent-*.jsonl"):
        try:
            if f.stat().st_mtime < since:
                continue
        except OSError:
            continue
        if any(n in _first_prompt(f) for n in names):
            out.append(f)
    return sorted(out)


def ended(f: Path) -> bool:
    """Has this subagent finished? Claude Code marks it in the transcript's meta file (`finished`); failing that, its
    last line ends its turn (a final answer, or the hand-back tool's result). A reader writes out.xd before its
    self-check, so outputs on disk alone do not mean the task is done."""
    meta = f.with_name(f.name[:-len(".jsonl")] + ".meta.json")
    try:
        if json.loads(meta.read_text(encoding="utf-8")).get("finished"):
            return True
    except (OSError, json.JSONDecodeError):
        pass
    try:
        lines = [l for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
        last = json.loads(lines[-1]) if lines else {}
    except (OSError, json.JSONDecodeError):
        return False
    m = last.get("message") or {}
    return bool(last.get("toolEndsTurn")) or (last.get("type") == "assistant" and m.get("stop_reason") == "end_turn")


def abandoned(f: Path, now: float | None = None) -> bool:
    """A subagent that stopped without finishing (stopped, crashed, out of usage): its transcript has not ended and
    has not grown for ABANDONED_AFTER seconds. Its task is listed again; its usage counts when the task is collected."""
    try:
        idle = (now or time.time()) - f.stat().st_mtime
    except OSError:
        return False
    return idle > ABANDONED_AFTER and not ended(f)


def measure(files: list[Path]) -> Result:
    """Usage by kind, dollars and seconds from subagent transcripts: each model call once (a call's content blocks are
    written as several lines with the same message id and usage)."""
    r = Result(ok=True, usage={"input": 0, "output": 0, "cache_read": 0, "cache_write": 0})
    for f in files:
        calls, stamps = {}, []
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            if d.get("timestamp"):
                stamps.append(d["timestamp"])
            m = d.get("message") or {}
            if d.get("type") == "assistant" and m.get("usage"):
                calls[m.get("id") or len(calls)] = (m.get("model") or MODEL, m["usage"])
        for model, u in calls.values():
            if model == "<synthetic>":   # a line Claude Code wrote itself, not a model call
                continue
            r.model = model
            if model not in r.models:
                r.models.append(model)
            p = PRICES.get(model)
            cw = int(u.get("cache_creation_input_tokens") or 0)
            split = u.get("cache_creation") or {}
            hour = int(split.get("ephemeral_1h_input_tokens") or 0)
            got = {"input": int(u.get("input_tokens") or 0), "output": int(u.get("output_tokens") or 0),
                   "cache_read": int(u.get("cache_read_input_tokens") or 0), "cache_write": cw}
            for k, v in got.items():
                r.usage[k] += v
            if p is None:
                if model not in r.unpriced:
                    r.unpriced.append(model)
                continue
            if p.get("long") and got["input"] + got["cache_read"] + cw > p["long"]["over"]:
                p = p["long"]
            r.dollars += (got["input"] * p["input"] + got["output"] * p["output"] + got["cache_read"] * p["cache_read"]
                          + (cw - hour) * p["cache_write_5m"] + hour * p["cache_write_1h"]) / 1e6
        if len(stamps) > 1:
            t = sorted(datetime.fromisoformat(x.replace("Z", "+00:00")) for x in stamps)
            r.seconds += (t[-1] - t[0]).total_seconds()
        r.transcripts.append(f.name)
    r.seconds = round(r.seconds, 1)
    return r


# ---- the drive -----------------------------------------------------------------------------------------------------


@dataclass
class Options:
    repo: Path
    issues: list[str]
    batch: str
    run_root: Path
    stages: tuple[str, ...] = DEFAULT_STAGES
    xword_ocr: str | None = None
    cache: Path = Path.home() / "Projects" / "xword-ocr" / ".cache" / "ia"
    store: Path | None = None   # xword-ocr's artifact store; None: beside the cache (trace.store_for)
    device: str = "auto"
    transcripts: Path | None = None   # where the subagents' transcripts are (default: transcripts_root())
    # the readers' models: (reading 1's, reading 2's). None: MODEL for both, as before. A mixed pair (one Opus reader,
    # one cheaper) keeps two independent readings (design/reader-cost-test.md)
    reader_models: tuple[str, str] | None = None
    dry_run: bool = False

    def reader(self, n: int) -> str:
        """The model of the reader in place n (1 or 2) of the voting pair."""
        return (self.reader_models or (MODEL, MODEL))[0 if n == 1 else 1]


class Drive:
    """One drive over a publication repo. It launches no model: ready model tasks are listed (self.ready) and the drive
    stops after the stage that listed them."""

    def __init__(self, o: Options, blitz: Callable[[list[str]], int] | None = None, sleep=time.sleep):
        o.run_root = Path(o.run_root).resolve()   # task folders are named in prompts and matched in transcripts: absolute
        self.o = o
        self.repo = Path(o.repo)
        self.transcripts = Path(o.transcripts) if o.transcripts else transcripts_root()
        self.blitz = blitz or self._blitz
        self.sleep = sleep
        from ..harvest import rules as R
        self.rules = R.load(self.repo)
        self.pub = self.rules["publication"]
        self.harvest_run = Path(o.run_root) / "harvest" / self.pub   # where blitz harvest keeps its pages and map tasks
        self.read_dir = Path(o.run_root) / "read" / o.batch
        self.adj_dir = Path(o.run_root) / "adjudicate" / o.batch
        self.tasks_tsv = Path(o.run_root) / "read" / f"{o.batch}-tasks.tsv"
        self.log_path = Path(o.run_root) / "drive" / f"{o.batch}.log"
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.tasks: list[dict] = []        # every model task this drive collected: kind, id, usage, dollars, seconds
        self.ready: list[dict] = []        # model tasks listed for the session's subagents: kind, id, task, prompt
        self.running: list[dict] = []      # listed tasks whose subagent is still working: neither collected nor listed again
        self.ready_path = Path(o.run_root) / "drive" / f"{o.batch}-ready.json"
        self.exceptions: list[str] = []    # what needs a person or a session: a failed task, a refused collect, a stage error
        self.counted: set[str] = set()
        self.out: list[str] = []           # the last blitz command's output lines
        self.shipped = 0
        self.t0 = time.time()

    # -- plumbing

    def say(self, line: str) -> None:
        s = f"{time.strftime('%H:%M:%S')} {line}"
        with self.lock:
            print(s, flush=True)
            with self.log_path.open("a", encoding="utf-8") as f:
                f.write(s + "\n")

    def _blitz(self, args: list[str]) -> int:
        """A blitz command, as the run sessions ran it, in a child process (scan, pages, map-task, pair, ship, results)."""
        self.say("blitz " + " ".join(args))
        self.out = []
        if self.o.dry_run:
            return 0
        p = subprocess.Popen([sys.executable, "-m", "blitz.cli", *args], text=True, encoding="utf-8", errors="replace",
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=1)
        for line in p.stdout:   # streamed, so a long scan shows its progress in the log as it goes
            if line.strip() and "SSL_CERT" not in line:
                self.out.append(line.rstrip())
                self.say("  " + line.rstrip())
        return p.wait()

    def _model_tasks(self, kind: str, jobs: list[tuple[str, Path]], then: Callable[[str, Path, Result], None],
                     model_of: Callable[[str], str] | None = None) -> None:
        """A finished task (its outputs on disk) is measured from its subagent's transcript and collected (`then`); an
        unfinished one is listed for the session (self.ready) with the model its subagent runs on (`model_of(ident)`,
        else MODEL), what an earlier attempt left set aside first. A task whose subagent ran on another model than
        its listing named is collected (its record names the model it ran on) and said as an exception."""
        if not jobs:
            return
        names = {"publication": PUBLICATION_NAMES.get(self.pub, self.pub)}
        for ident, task in jobs:
            prompt = PROMPTS[kind].format(task=str(task), **names)
            model = model_of(ident) if model_of else MODEL
            rec = json.loads((task / TASK_FILE).read_text(encoding="utf-8")) if (task / TASK_FILE).exists() else {}
            found = find_transcripts(task, self.transcripts, float(rec.get("listed_ts") or 0)) if rec else []
            done = [f for f in found if ended(f)]
            dead = [f for f in found if f not in done and abandoned(f)]
            if len(done) + len(dead) < len(found):
                # its subagent is still at work: its outputs may change and its transcript grow, so it is neither
                # collected (a partial out.xd, an undercounted cost) nor listed again (a second subagent on one task)
                self.running.append({"kind": kind, "id": ident, "task": str(task)})
                self.say(f"{kind} {ident}: its subagent is still working")
                continue
            if dead and not done:
                # every subagent on it stopped without finishing: what it left is not an answer, so it is listed again
                self.exceptions.append(f"{kind} {ident}: its subagent stopped without finishing ({', '.join(f.name for f in dead)}, "
                                       f"idle over {ABANDONED_AFTER // 60} min): listed again; its usage counts when the task is collected")
            if (done or not found) and all((task / o).exists() for o in OUTPUTS[kind]):
                r = measure(found) if found else Result(ok=True)
                self.tasks.append({"kind": kind, "id": ident, "task": str(task), "usage": r.usage, "tokens": r.tokens or 0,
                                   "dollars": round(r.dollars, 4) if r.measured else 0.0, "seconds": r.seconds,
                                   "measured": r.measured})
                self.say(f"{kind} {ident}: done" + (f" (${r.dollars:.2f}, {r.tokens:,} tokens, {r.seconds:.0f}s)" if r.measured
                                                    else " (unmeasured)"))
                if not found:
                    self.exceptions.append(f"{kind} {ident}: no subagent transcript under {self.transcripts} names {task}: "
                                           "its cost is not recorded")
                elif r.unpriced:
                    self.exceptions.append(f"{kind} {ident}: its subagent used {', '.join(r.unpriced)}, which has no list "
                                           "price in blitz drive: its tokens are recorded, its dollars are not")
                listed = rec.get("model") or MODEL
                if found and listed not in r.models:
                    self.exceptions.append(f"{kind} {ident}: listed for {listed}, but its subagent ran on "
                                           f"{', '.join(r.models) or 'no model'}: its record names the model it ran on")
                try:
                    then(ident, task, r)
                except Exception as e:
                    self.exceptions.append(f"{kind} {ident}: collect refused: {type(e).__name__}: {e}")
                    self.say(f"{kind} {ident}: collect refused: {e}")
                continue
            self.ready.append({"kind": kind, "id": ident, "task": str(task), "prompt": prompt, "model": model})
            if self.o.dry_run:
                continue
            aside = [o for o in WRITES[kind] if (task / o).exists()]
            if aside:   # an unfinished attempt's answer: kept, out of the way
                keep = task / "attempts" / str(len(list((task / "attempts").glob("*"))) if (task / "attempts").exists() else 0)
                keep.mkdir(parents=True, exist_ok=True)
                for o in aside:
                    os.replace(task / o, keep / o)
            if not rec:   # the first listing: transcripts from then on are this task's
                rec = {"kind": kind, "listed": F.now(), "listed_ts": time.time()}
            rec.update(prompt=prompt, model=model)   # what this listing asks for (a later --reader-model may change it)
            (task / TASK_FILE).write_text(json.dumps(rec, indent=1), encoding="utf-8")
        n = sum(1 for t in self.ready if t["kind"] == kind)
        if n:
            self.say(f"{kind}: {n} task(s) ready for the session's subagents")

    def _issue_args(self) -> list[str]:
        return ["--issues", *self.o.issues]

    def open_issues(self) -> list[str]:
        """The drive's issues with no shipped puzzle. Naming an issue lets harvest pages and pair rewrite it even when it
        has shipped puzzles (blitz#162's guard), so the drive names only these to them: re-driving an issue to settle a
        waiting puzzle never rewrites a shipped issue's pages or pairing. To redo one of those, run harvest by hand."""
        from ..harvest.cli import shipped_issues
        done = shipped_issues(self.repo)
        return [i for i in self.o.issues if i not in done]

    def puzzles(self) -> dict[str, Path]:
        """The puzzle folders of the drive's issues."""
        root = self.repo / "puzzles"
        out = {}
        for f in sorted(root.glob("*/puzzle.json")) if root.exists() else []:
            p = json.loads(f.read_text(encoding="utf-8"))
            if p.get("issue") in self.o.issues:
                out[f.parent.name] = f.parent
        return out

    def state(self, d: Path) -> str:
        return (F.load(d, "puzzle.json") or {}).get("state", "")

    # -- stages

    def failed_leaves(self) -> dict[str, list[int]]:
        """{issue: [leaves]} that a page scan recorded as failed (archive.org timed out, say), from <run>/pages/<scan>.json."""
        from ..harvest import rules as R
        out: dict[str, list[int]] = {}
        for i in self.o.issues:
            for sc in R.scans(self.rules, i):
                rec = F.load(self.harvest_run / "pages", f"{sc['scan']}.json") or {}
                bad = [int(x.get("leaf")) for x in rec.get("failed") or []]
                if bad:
                    out.setdefault(i, []).extend(bad)
        return out

    def harvest(self) -> None:
        from ..harvest import rules as R
        x = ["--xword-ocr", self.o.xword_ocr] if self.o.xword_ocr else []
        issues = self.open_issues()
        if not issues:
            self.say("harvest: every issue has shipped puzzles: their scans and pages left as harvested")
            self._map_tasks()
            return

        def scans(i: str) -> list:
            try:
                return R.scans(self.rules, i)
            except FileNotFoundError:   # no sources.tsv at all
                return []
        none = [i for i in issues if not scans(i)]
        if none:   # mapped anyway, an issue with no pages costs a map agent and counts nothing
            raise StageError(f"no scans in sources.tsv for {', '.join(none)}: add them first")
        if len(issues) < len(self.o.issues):
            self.say(f"harvest: {', '.join(i for i in self.o.issues if i not in issues)} left as harvested (shipped puzzles)")
        base = [str(self.repo), "--issues", *issues, "--run", str(self.harvest_run)]
        scan = ["--cache", str(self.o.cache), *x]
        if self.blitz(["harvest", "scan", *base, *scan]):
            raise StageError(f"harvest scan failed (see {self.log_path})")
        # a leaf whose fetch failed is fetched again: scan --force on its issues (the stage cache keeps the pages done),
        # twice at most; a leaf still missing is an exception, and the drive goes on without it (bad scans don't block)
        for attempt in range(2):
            bad = {} if self.o.dry_run else self.failed_leaves()
            if not bad:
                break
            self.say(f"scan: failed leaves {bad}: scanning those issues again")
            self.sleep(30 * (attempt + 1))
            if self.blitz(["harvest", "scan", str(self.repo), "--issues", *bad, "--run", str(self.harvest_run), *scan, "--force"]):
                raise StageError(f"harvest scan --force failed (see {self.log_path})")
        for i, leaves in ({} if self.o.dry_run else self.failed_leaves()).items():
            self.exceptions.append(f"scan {i}: leaves {leaves} could not be fetched; the issue goes on without them")
        if self.blitz(["harvest", "pages", *base, *x]):
            raise StageError(f"harvest pages failed (see {self.log_path})")
        self._map_tasks()

    def _map_tasks(self) -> None:
        """Map tasks for every issue of the drive with a pages.json, shipped ones too: a task is only the run folder's
        (the repo is untouched), and it is remade when what the model would be shown changed (map.task_pages), so the
        map stage can tell a map made from another page selection."""
        issues = [i for i in self.o.issues if (self.repo / "issues" / i / "pages.json").exists()]
        if issues and self.blitz(["harvest", "map-task", str(self.repo), "--issues", *issues, "--run", str(self.harvest_run),
                                  "--cache", str(self.o.cache)]):
            raise StageError(f"harvest map-task failed (see {self.log_path})")

    def map(self) -> None:
        from ..harvest import count as C, map as M, pages as P
        jobs = []
        for i in self.o.issues:
            pj = self.repo / "issues" / i / "pages.json"
            if not pj.exists():
                self.exceptions.append(f"map {i}: no pages.json (harvest first)")
                continue
            old = F.load(self.repo / "issues" / i, "map.json")
            task = self.harvest_run / "map" / i
            meta = F.load(task, "task.json")
            # a map stands while it was made from the current pages.json and shown what a task shows now (a change to
            # which pages a task gives, harvest map.task_pages, invalidates it)
            same_shown = not meta or set((old or {}).get("shown") or {}) == set(meta.get("shown") or {})
            if old and P.pages_fresh((old.get("inputs") or {}).get("pages.json"), pj) and same_shown:
                if not (self.repo / "issues" / i / "count.json").exists():
                    self.counted.add(i)
                continue
            if old and not same_shown:
                self.say(f"map {i}: a task now shows {sorted(set(meta['shown']) - set(old.get('shown') or {}))} more, "
                         f"{sorted(set(old.get('shown') or {}) - set(meta['shown']))} fewer: mapped again")
            if not meta or not P.pages_fresh(meta.get("pages_json"), pj):
                self.exceptions.append(f"map {i}: its task folder was not made from the current pages.json (run the harvest stage)")
                continue
            jobs.append((i, task))

        def collect(issue: str, task: Path, r: Result) -> None:
            rec = M.collect(self.rules, issue, self.repo, task, self.harvest_run / "pages", r.model, r.tokens,
                            r.seconds if r.measured else None, cost=r.cost())
            self.say(f"map {issue}: {rec['counts']}")
            self.counted.add(issue)

        self._model_tasks("map", jobs, collect)
        for i in sorted(self.counted):
            if self.o.dry_run:
                continue
            c = C.write(self.rules, i, self.repo)
            self.say(f"count {i}: {c['counts']}")

    def pins_changed(self) -> set[str]:
        """The drive's open issues whose pairing was made from another rules/pins.tsv and that a pin bears on: one
        names the issue now, or its pairing holds a pin (taken out since). pair then applies it, as `blitz harvest
        pair` does (games #90: a new pin reached its folders only by hand)."""
        from ..harvest import pair as PR
        f = Path(self.rules["_repo"]) / "rules" / "pins.tsv"   # as pair records it (pins_rec)
        now = F.text_sha(f) if f.exists() else "none"
        named = {i for i, _ in PR.pins(self.rules)}
        out = set()
        for i in self.open_issues():
            pg = F.load(self.repo / "issues" / i, "pairing.json")
            if pg is None or pg.get("pins") == now or str(pg.get("pins", "")).startswith("not used"):
                continue
            if i in named or any(r.get("decision") == "pinned" for r in pg.get("puzzles", [])):
                out.add(i)
        return out

    def pair(self) -> None:
        # an issue counted again on this drive is paired again, shipped or not: count re-locates its puzzles from the map,
        # and their solution pages come only from pair (pair writes only folders not yet read, so a shipped puzzle stays
        # as it is). Left unpaired, a re-counted puzzle is read again with no key (games 1986-01, blitz#165 review).
        pins = self.pins_changed()
        need = [i for i in self.o.issues if i in self.counted
                or (i in self.open_issues() and not (self.repo / "issues" / i / "pairing.json").exists()) or i in pins]
        if not need:
            self.say("pair: every issue paired, none counted again: nothing to do")
            return
        x = ["--xword-ocr", self.o.xword_ocr] if self.o.xword_ocr else []
        if self.blitz(["harvest", "pair", str(self.repo), "--issues", *need, *x, "--cache", str(self.o.cache),
                       "--device", self.o.device, "--run", str(self.harvest_run)]):
            raise StageError("harvest pair failed")

    def batch(self) -> None:
        f = self.repo / "batches" / f"{self.o.batch}.tsv"
        have = set()
        if f.exists():
            have = {l.split("\t")[0] for l in f.read_text(encoding="utf-8").splitlines()[1:]}
        new = []
        for i in self.o.issues:
            ct = F.load(self.repo / "issues" / i, "count.json") or {}
            new += [z["pid"] for z in ct.get("puzzles") or [] if z.get("in_scope") and z["pid"] not in have]
        if new and not self.o.dry_run:
            f.parent.mkdir(exist_ok=True)
            with f.open("a", encoding="utf-8", newline="\n") as w:
                if not have:
                    w.write("pid\tadded\tby\tnote\n")
                for pid in new:
                    w.write(f"{pid}\t{time.strftime('%Y-%m-%d')}\tblitz drive\t{self.pub} {', '.join(self.o.issues)}: every "
                            f"crossword in scope (rules/harvest.json)\n")
        self.say(f"batch {self.o.batch}: {len(new)} puzzle(s) added, {len(have)} there before")

    def _task_rows(self) -> list[list[str]]:
        if not self.tasks_tsv.exists():
            return []
        return [l.split("\t") for l in self.tasks_tsv.read_text(encoding="utf-8").splitlines() if l.strip()]

    def read(self) -> None:
        from . import read as RD
        rows = self._task_rows()
        given = {(r[0], int(r[1])): r[2] for r in rows}
        replaces: dict[tuple[str, int], int] = {}
        place: dict[str, int] = {}   # ident -> 1 or 2: the place in the voting pair, so the model, a reading is for
        jobs = []
        for pid, d in self.puzzles().items():
            p = F.load(d, "puzzle.json")
            # (held for a pin's re-read, by a decide run on the old readings: still read again)
            if p.get("state") != "located" and not (p.get("state") == "held" and (p.get("located_by") or {}).get("read_again")):
                continue
            have = set(F.readings(d))
            # a reading made from other pages than the puzzle has now (located again) is read again, in its place
            redo = RD.stale(d, self.o.cache) if len(F.voting(d)) >= 2 else []
            if len(F.voting(d)) >= 2 and not redo:
                # located again (its map changed) from the very pages its readings were made from: they stand, and
                # the puzzle is decided again on them (settle), with no model run
                if not self.o.dry_run:
                    F.log(d, "read", "located again from the same pages its two readings were made from: they stand",
                          state="read")
                continue
            want = [(n, None) for n in (1, 2) if n not in have] if not redo else \
                [(max(have) + k + 1, old) for k, old in enumerate(redo)]
            for n, old in want:
                if old is not None:
                    replaces[(pid, n)] = old
                # a re-read takes the place, and so the model, of the reading it replaces
                place[f"{pid} reading {n}"] = (F.voting(d).index(old) + 1 if old in F.voting(d) else 1) if old is not None else n
                tok = given.get((pid, n))
                if tok is None:   # a blind task folder: its name says nothing of the puzzle
                    tok = secrets.token_hex(4)
                    if not self.o.dry_run:
                        RD.prepare(d, self.read_dir / tok, self.o.cache)
                        self.tasks_tsv.parent.mkdir(parents=True, exist_ok=True)
                        with self.tasks_tsv.open("a", encoding="utf-8", newline="\n") as w:
                            w.write(f"{pid}\t{n}\t{tok}\n")
                    given[(pid, n)] = tok
                jobs.append((f"{pid} reading {n}", self.read_dir / tok))
        dirs = self.puzzles()

        def collect(ident: str, task: Path, r: Result) -> None:
            pid, n = ident.split(" reading ")[0], int(ident.rsplit(" ", 1)[1])
            RD.collect(dirs[pid], task, n, r.model, r.tokens, r.seconds if r.measured else None, cost=r.cost(),
                       supersedes=replaces.get((pid, n)))

        self._model_tasks("read", jobs, collect, model_of=lambda ident: self.o.reader(place.get(ident, 1)))

    def store(self) -> Path:
        """xword-ocr's artifact store for settle's trace: --store, else the artifacts folder beside --cache
        (trace.store_for), as blitz puzzle's."""
        from . import trace
        return trace.store_for(self.o.cache, self.o.store)

    def _settle_one(self, d: Path, trace_too: bool = True) -> dict:
        from . import checks, compare, decide, trace
        records = d.resolve().parents[1] / "pipeline" / "ia"
        xo = Path(self.o.xword_ocr) if self.o.xword_ocr else None
        if trace_too:
            trace.run(d, records, self.store(), self.o.cache, xo)
        checks.run(d)
        return decide.run(d)

    def settle(self) -> None:
        from . import compare
        from . import read as RD
        todo = [(pid, d) for pid, d in self.puzzles().items() if self.state(d) == "read" and len(F.voting(d)) >= 2
                and not RD.stale(d, self.o.cache)]   # a reading still to be read again: decided once both are in
        self.say(f"settle: {len(todo)} puzzle(s) read and not yet decided")
        if self.o.dry_run:
            return
        for pid, d in todo:
            try:
                c = compare.run(d)["counts"]
                o = self._settle_one(d)
                self.say(f"settle {pid}: {c['agreed']} of {c['values']} agreed; {o['decision']}" + (f" ({o['grade']})" if o["grade"] else ""))
            except Exception as e:
                self.exceptions.append(f"settle {pid}: {type(e).__name__}: {e}")
                self.say(f"settle {pid}: FAILED: {e}")

    def adjudicate(self) -> None:
        from . import adjudicate as A
        jobs = []
        for pid, d in self.puzzles().items():
            if self.state(d) != "waiting":
                continue
            c = F.load(d, "compare.json") or {}
            if c.get("adjudication"):
                continue   # collected before
            open_ = [x for x in c.get("differ") or [] if not x.get("settled")]
            if not open_:
                continue
            task = self.adj_dir / pid
            if all(x.get("route") for x in open_):   # prepared before
                sent = sum(1 for x in open_ if (x.get("route") or {}).get("to") == "adjudicate")
            else:
                if self.o.dry_run:
                    jobs.append((pid, task))
                    continue
                sent = A.prepare(d, task, self.o.cache)["sent"]
                self.say(f"adjudicate {pid}: {sent} value(s) to the adjudicator")
            if sent:
                jobs.append((pid, task))
        dirs = self.puzzles()

        def collect(pid: str, task: Path, r: Result) -> None:
            n = A.collect(dirs[pid], task, r.model, r.tokens, r.seconds if r.measured else None, cost=r.cost())
            o = self._settle_one(dirs[pid])
            self.say(f"adjudicate {pid}: {n}; decided again: {o['decision']}")

        self._model_tasks("adjudicate", jobs, collect)

    def ship(self) -> None:
        dirs = [str(d) for d in self.puzzles().values() if self.state(d) == "settled"]
        if not dirs:
            self.say("ship: nothing settled")
            return
        if self.blitz(["puzzle", "ship", *dirs]):
            raise StageError("puzzle ship failed")
        # a puzzle ship refused (an id another folder shipped, say) is an exception for a person, not a quiet line
        for line in self.out:
            if ": not shipped: " in line:
                self.exceptions.append(f"ship {line.strip()}")
            elif ": shipped as " in line:
                self.shipped += 1

    def results(self) -> None:
        if self.blitz(["puzzle", "results", str(self.repo)]):
            raise StageError("puzzle results failed")

    # -- the whole drive

    def run(self) -> dict:
        self.say(f"drive {self.o.batch}: {self.pub} {' '.join(self.o.issues)}; stages {', '.join(self.o.stages)}"
                 + (" (dry run)" if self.o.dry_run else ""))
        done = []
        for s in STAGES:
            if s not in self.o.stages:
                continue
            try:
                getattr(self, s)()
                done.append(s)
            except StageError as e:
                self.exceptions.append(f"{s}: {e}")
                self.say(f"STOPPED at {s}: {e}")
                break
            if self.ready or self.running:   # the next stages need these tasks' outputs
                break
        self.write_ready()
        return self.summary(done)

    def write_ready(self) -> None:
        """runs/drive/<batch>-ready.json: the tasks for the session to start as subagents (none: the file is removed)."""
        if self.o.dry_run:
            return
        if not self.ready:
            self.ready_path.unlink(missing_ok=True)
            return
        self.ready_path.write_text(json.dumps({"batch": self.o.batch, "made": F.now(), "at_once": AT_ONCE,
                                               "how": "start each task as an Agent subagent (general-purpose) with its "
                                                      "prompt, on its model, at most at_once at a time; then run blitz "
                                                      "drive again",
                                               "tasks": self.ready}, indent=1), encoding="utf-8")

    def copies(self) -> list[str]:
        """A waiting puzzle that looks like a copy of one shipped from the same issue (same printed title and grid size):
        harvest counted it twice (two scans of one issue), so its calls are for a person to check, not to answer."""
        ps = {pid: F.load(d, "puzzle.json") or {} for pid, d in self.puzzles().items()}
        key = lambda p: (p.get("issue"), " ".join(str(p.get("title_printed") or "").lower().split()),
                         json.dumps(p.get("grid_size"), sort_keys=True))
        shipped = {key(p): pid for pid, p in ps.items() if p.get("state") == "shipped" and p.get("title_printed")}
        return [f"copy? {pid} waits, and its title and grid size match {shipped[key(p)]}, shipped from the same issue: "
                f"check it is a second count of that puzzle before answering its calls"
                for pid, p in ps.items() if p.get("state") == "waiting" and key(p) in shipped]

    def summary(self, done: list[str]) -> dict:
        self.exceptions += [c for c in self.copies() if c not in self.exceptions]
        states: dict[str, int] = {}
        for d in self.puzzles().values():
            states[self.state(d)] = states.get(self.state(d), 0) + 1
        by_kind: dict[str, dict] = {}
        for t in self.tasks:
            k = by_kind.setdefault(t["kind"], {"run": 0, "unmeasured": 0, "tokens": 0, "dollars": 0.0, "seconds": 0.0})
            k["run"] += 1
            k["unmeasured"] += not t["measured"]
            k["tokens"] += t["tokens"]
            k["dollars"] = round(k["dollars"] + t["dollars"], 4)
            k["seconds"] = round(k["seconds"] + t["seconds"], 1)
        wall = round(time.time() - self.t0, 1)
        out = {"batch": self.o.batch, "issues": self.o.issues, "stages": done, "states": states, "model_tasks": by_kind,
               "model_dollars": round(sum(k["dollars"] for k in by_kind.values()), 2), "driver_dollars": 0.0,
               "unmeasured": sum(k["unmeasured"] for k in by_kind.values()),
               "ready": [{k: t[k] for k in ("kind", "id", "task")} for t in self.ready],
               "running": self.running,
               **({"ready_file": str(self.ready_path)} if self.ready and not self.o.dry_run else {}),
               "wall_seconds": wall, "exceptions": self.exceptions, "made": F.now(), "tool": F.TOOL}
        if not self.o.dry_run:
            sp = Path(self.o.run_root) / "drive" / f"{self.o.batch}-{time.strftime('%Y%m%dT%H%M%S')}.json"
            sp.write_text(json.dumps(out, indent=1), encoding="utf-8")
            out["summary_file"] = str(sp)
            if any(k["run"] for k in by_kind.values()) or self.shipped:
                self.cost_row(out)
        self.say(f"drive {self.o.batch}: done in {wall / 60:.1f} min; states {states}; model tasks "
                 + "; ".join(f"{k}: {v['run']} collected (${v['dollars']:.2f})" for k, v in by_kind.items())
                 + f"; driver $0; {len(self.exceptions)} exception(s)")
        for e in self.exceptions:
            self.say("  exception: " + e)
        if self.ready:
            models = sorted({t["model"] for t in self.ready})
            self.say(f"READY: {len(self.ready)} model task(s) in {self.ready_path}. Start each as an Agent subagent "
                     f"(general-purpose) with its prompt, on its model ({', '.join(models)}), at most {AT_ONCE} at a time; "
                     "then run this drive again.")
        return out

    def cost_row(self, s: dict) -> None:
        """The driver's own row in the batch's cost file: no model, so no tokens and no dollars; its hours are the wall
        clock. The model tasks' tokens and dollars are in the records their collect steps wrote, not here."""
        from . import results as RS
        f = self.repo / "batches" / f"{self.o.batch}.cost.tsv"
        new = not f.exists()
        f.parent.mkdir(exist_ok=True)
        tasks = ", ".join(f"{v['run']} {k}" for k, v in s["model_tasks"].items() if v["run"])
        what = f"{self.pub} {' '.join(self.o.issues)}: blitz drive, stages {', '.join(s['stages'])}"
        note = (f"the driver is a script and uses no model; it collected {tasks or 'no model tasks'} the session ran as "
                f"subagents (${s['model_dollars']:.2f} from their transcripts, counted in their records, not here); wall clock {s['wall_seconds'] / 60:.1f} min; "
                f"{len(s['exceptions'])} exception(s); summary {Path(s.get('summary_file', '')).name}")
        row = [time.strftime("%Y-%m-%d"), "operating", what, "0", f"{s['wall_seconds'] / 3600:.2f}", "0", "0",
               "blitz drive (script, no model)", note]
        with f.open("a", encoding="utf-8", newline="\n") as w:
            if new:
                w.write("\t".join(RS.COST_COLUMNS) + "\n")
            w.write("\t".join(x.replace("\t", " ") for x in row) + "\n")


class StageError(RuntimeError):
    """A stage that cannot go on: the drive stops there, and what it says is the exception to look at."""


def add_parser(sub, fn) -> None:
    q = sub.add_parser("drive", help="run issues through the run's deterministic stages; at a model stage it lists the "
                                     "ready tasks for the session's subagents and stops; run it again after them "
                                     "(blitz design/run-driver.md)")
    q.add_argument("repo", help="the publication repo")
    q.add_argument("--issues", nargs="+", required=True, help="issue dates (YYYY-MM-DD); their scans must be in sources.tsv")
    q.add_argument("--batch", required=True, help="the batch: batches/<batch>.tsv, its cost file, and the run folders' name")
    q.add_argument("--stages", nargs="+", choices=STAGES, help=f"the stages to run (default: {' '.join(DEFAULT_STAGES)}; "
                                                               "ship only when named)")
    q.add_argument("--run-root", help="the run folder outside the repos (default $EPP_RUNS, else ~/Projects/blitz-work/runs)")
    q.add_argument("--xword-ocr", help="the pinned xword-ocr checkout (harvest scan and pair, trace)")
    q.add_argument("--cache", default=str(Path.home() / "Projects" / "xword-ocr" / ".cache" / "ia"), help="the page-image cache")
    q.add_argument("--store", help="xword-ocr's artifact store, for settle's trace (default: the artifacts folder beside "
                                   "--cache, where xword-ocr keeps the harvest stages' artifacts; as blitz puzzle's)")
    q.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"], help="pair: where the key fit runs")
    q.add_argument("--transcripts", help="where the subagents' transcripts are (default <CLAUDE_CONFIG_DIR or ~/.claude>/projects)")
    q.add_argument("--reader-model", nargs="+", metavar="MODEL", help=f"the readers' model: one for both readings, or two "
                   f"(reading 1's, then reading 2's) for a mixed pair (default {MODEL}; design/reader-cost-test.md)")
    q.add_argument("--dry-run", action="store_true", help="say what would run; list and write nothing")
    q.set_defaults(fn=fn)


def reader_models(given: list[str] | None) -> tuple[str, str] | None:
    """--reader-model's values as (reading 1's, reading 2's): one model is both; none is MODEL's."""
    if not given:
        return None
    if len(given) > 2:
        raise SystemExit("--reader-model takes one model, or two (reading 1's and reading 2's)")
    unknown = [m for m in given if m not in PRICES]
    if unknown:
        raise SystemExit(f"--reader-model: {', '.join(unknown)} has no list price in blitz drive (known: {', '.join(PRICES)})")
    return (given[0], given[-1])


def main(a) -> int:
    root = Path(a.run_root) if a.run_root else (Path(os.environ["EPP_RUNS"]) if os.environ.get("EPP_RUNS")
                                                else Path.home() / "Projects" / "blitz-work" / "runs")
    o = Options(repo=Path(a.repo).resolve(), issues=list(dict.fromkeys(a.issues)), batch=a.batch, run_root=root.resolve(),
                stages=tuple(a.stages or DEFAULT_STAGES), xword_ocr=a.xword_ocr, cache=Path(a.cache), store=Path(a.store) if a.store else None, device=a.device,
                transcripts=Path(a.transcripts) if a.transcripts else None, dry_run=a.dry_run,
                reader_models=reader_models(a.reader_model))
    s = Drive(o).run()
    return 1 if s["exceptions"] else 0
