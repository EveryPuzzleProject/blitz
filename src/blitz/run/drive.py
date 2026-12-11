"""`blitz drive <repo> --issues ... --batch <name>`: one command runs a year (or an issue range) through the run.

A script drives the stages, not a chat session (blitz design/run-driver.md). It launches every model task (map agents,
the two blind readers per puzzle, adjudicators) as its own headless `claude -p` run on the subscription, with the same
prompts the run sessions gave their agents and bounded concurrency. It waits on those processes itself, so nothing
hangs on a chat notification. Everything else (collect, count, pair, compare, trace, checks, decide, ship, results)
runs as code, by the same functions the run's own commands call.

It resumes from what is on disk. A stage runs only where its output is missing or its inputs changed: an issue whose
map.json was made from the current pages.json is not mapped again, a puzzle with two voting readings is not read
again, a decided puzzle is not decided again. A task whose run is on disk and succeeded is collected, not run again.

Every model task's usage (tokens by kind) and dollars, as `claude -p` reports them, go into the record the task's
collect step writes (map.json, readings/<n>.json, compare.json's adjudication), beside tokens and seconds. The driver
itself uses no model: its row in batches/<name>.cost.tsv says so.

Stages, in order (`--stages` picks some; the default is all but ship):
    harvest   blitz harvest scan, pages and map-task for the issues
    map       a map agent per issue that has no map.json from its current pages.json; map-collect; count
    pair      pair, when an issue was counted in this drive or has no pairing.json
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
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import folder as F

MODEL = "claude-opus-5-5"
EFFORT = "medium"        # the effort the run sessions' agents ran at (the owner's effortLevel setting, 2026-12-10)
TOOLS = ("Read", "Write", "Edit", "Bash", "Glob", "Grep")   # the readers used Read and Bash (and Write); nothing else
STAGES = ("harvest", "map", "pair", "batch", "read", "settle", "adjudicate", "ship", "results")
DEFAULT_STAGES = tuple(s for s in STAGES if s != "ship")
RUN_FILE = ".claude-run.json"
READER_WORKERS = 4   # readers at a time by default (memory: about 200 MB a claude -p; design/reader-cost-test.md)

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
OUTPUTS = {"map": ("map.json",), "read": ("out.xd",), "adjudicate": ("answers.tsv",)}   # a success must have written these
# everything a task writes as its answer: set aside into attempts/<n>/ before each new attempt, so a success means this
# attempt wrote them (a timed-out attempt's partial out.xd never passes for the next one's)
WRITES = {"map": ("map.json", "done.txt"), "read": ("out.xd", "doubts.tsv", "notes.md"), "adjudicate": ("answers.tsv",)}
PUBLICATION_NAMES = {"games": "GAMES magazine"}


# ---- one model task ------------------------------------------------------------------------------------------------


@dataclass
class Result:
    """What a model task's run (or runs: a retry adds one) used and said."""
    ok: bool
    usage: dict = field(default_factory=dict)   # input, output, cache_read, cache_write: summed over every attempt
    dollars: float = 0.0
    seconds: float = 0.0
    attempts: int = 0
    error: str = ""
    reused: bool = False
    unmeasured: int = 0   # attempts that timed out or crashed with no report: their spend is not in usage or dollars

    @property
    def tokens(self) -> int:
        return sum(int(v) for v in self.usage.values())

    def cost(self) -> dict:
        """The record's cost fields: usage by kind and dollars, from claude -p's own report."""
        return {"usage": dict(self.usage), "dollars": round(self.dollars, 4),
                "dollars_from": "claude -p total_cost_usd (list prices), summed over "
                                + (f"{self.attempts} attempts" if self.attempts > 1 else "its run")
                                + (f"; {self.unmeasured} of them timed out or crashed with no report, so this is a floor"
                                   if self.unmeasured else ""),
                **({"unmeasured_attempts": self.unmeasured} if self.unmeasured else {})}


USAGE_KEYS = {"inputTokens": "input", "outputTokens": "output", "cacheReadInputTokens": "cache_read",
              "cacheCreationInputTokens": "cache_write"}


def usage_of(report: dict) -> dict:
    """Tokens by kind from a `claude -p --output-format json` report, summed over every model it used."""
    out = {v: 0 for v in USAGE_KEYS.values()}
    for m in (report.get("modelUsage") or {}).values():
        for k, v in USAGE_KEYS.items():
            out[v] += int(m.get(k) or 0)
    if not report.get("modelUsage"):
        u = report.get("usage") or {}
        out = {"input": int(u.get("input_tokens") or 0), "output": int(u.get("output_tokens") or 0),
               "cache_read": int(u.get("cache_read_input_tokens") or 0),
               "cache_write": int(u.get("cache_creation_input_tokens") or 0)}
    return out


# a Claude session sets many variables of its own (its session, its messaging socket and token, the owner's account and
# email, the desktop app's switches): every CLAUDE* variable is dropped, so a driver started from a session passes none
# on. Kept by name: machine settings claude itself needs, such as CLAUDE_CODE_GIT_BASH_PATH (on Windows, where Bash is)
KEEP_VARS = ("CLAUDE_CODE_GIT_BASH_PATH", "CLAUDE_CONFIG_DIR")
DROP_VARS = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "ANTHROPIC_MODEL")   # off the subscription


def clean_env() -> dict:
    """The environment for a headless run: on the subscription (no API key, so claude logs in as the owner does), and
    none of this session's own variables (a driver started from a Claude session would otherwise pass them on)."""
    env = {k: v for k, v in os.environ.items()
           if k in KEEP_VARS or not (k.startswith("CLAUDE") or k in DROP_VARS)}
    env["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] = "1"
    return env


def claude_command(prompt: str, model: str = MODEL, effort: str = EFFORT, exe: str | None = None) -> list[str]:
    """A blind, minimal headless run: no settings, CLAUDE.md, memory or MCP servers of the owner's, only file tools."""
    exe = exe or shutil.which("claude") or "claude"
    return [exe, "-p", prompt, "--model", model, "--effort", effort, "--output-format", "json",
            "--setting-sources", "", "--strict-mcp-config", "--no-session-persistence",
            "--tools", ",".join(TOOLS), "--allowedTools", *TOOLS, "--permission-mode", "acceptEdits"]


def claude_once(task: Path, prompt: str, timeout: float, model: str = MODEL, effort: str = EFFORT) -> dict:
    """Run claude -p once in the task folder; its JSON report, or {is_error, result} when there is none."""
    t0 = time.time()
    try:
        p = subprocess.run(claude_command(prompt, model, effort), cwd=task, env=clean_env(), capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"is_error": True, "result": f"timed out after {timeout:.0f}s", "duration_ms": (time.time() - t0) * 1000,
                "unmeasured": "timed out: claude -p gave no report, so this attempt's spend is unknown"}
    try:
        rep = json.loads(p.stdout.strip().splitlines()[-1]) if p.stdout.strip() else {}
    except (json.JSONDecodeError, IndexError):
        rep = {}
    if not rep:
        rep = {"is_error": True, "result": f"exit {p.returncode}: {(p.stderr or p.stdout)[-400:]}",
               "unmeasured": f"exit {p.returncode} with no report, so this attempt's spend is unknown"}
    rep.setdefault("duration_ms", (time.time() - t0) * 1000)
    if p.returncode and not rep.get("is_error"):
        rep["is_error"], rep["result"] = True, f"exit {p.returncode}: " + str(rep.get("result", ""))[:300]
    return rep


Runner = Callable[[Path, str, float], dict]   # (task folder, prompt, timeout) -> a claude -p JSON report


def run_task(task: Path, kind: str, prompt: str, runner: Runner, timeout: float = 1800, retries: int = 2,
             backoff: float = 60, sleep=time.sleep) -> Result:
    """A model task, resumed from its folder: a successful run on disk whose outputs are there is not run again. A
    failed attempt (an error, a timeout, outputs missing) is tried again after a pause, up to `retries` times; every
    attempt's usage and dollars count. The attempts are kept in the task folder's .claude-run.json."""
    rec_path = task / RUN_FILE
    rec = json.loads(rec_path.read_text(encoding="utf-8")) if rec_path.exists() else {"kind": kind, "attempts": []}
    have = lambda: all((task / o).exists() for o in OUTPUTS[kind])

    def result(ok: bool, error: str = "", reused: bool = False) -> Result:
        r = Result(ok=ok, error=error, reused=reused, attempts=len(rec["attempts"]),
                   unmeasured=sum(1 for a in rec["attempts"] if a.get("unmeasured")))
        for a in rec["attempts"]:
            for k, v in (a.get("usage") or {}).items():
                r.usage[k] = r.usage.get(k, 0) + int(v)
            r.dollars += float(a.get("dollars") or 0)
            r.seconds += float(a.get("seconds") or 0)
        return r

    if rec["attempts"] and rec["attempts"][-1].get("ok") and have():
        return result(True, reused=True)
    for i in range(retries + 1):
        if i:
            sleep(backoff * i)
        aside = [o for o in WRITES[kind] if (task / o).exists()]
        if aside:   # what an earlier attempt (or a run before records were kept) left: kept, out of the way
            keep = task / "attempts" / str(len(rec["attempts"]))
            keep.mkdir(parents=True, exist_ok=True)
            for o in aside:
                os.replace(task / o, keep / o)
        started = F.now()
        rep = runner(task, prompt, timeout)
        ok = not rep.get("is_error") and have()
        unmeasured = rep.get("unmeasured")
        rec["attempts"].append({"started": started, "ended": F.now(), "ok": ok,
                                "usage": None if unmeasured else usage_of(rep), **({"unmeasured": unmeasured} if unmeasured else {}),
                                "dollars": float(rep.get("total_cost_usd") or 0), "seconds": round(float(rep.get("duration_ms") or 0) / 1000, 1),
                                "says": str(rep.get("result", ""))[:500], "session": rep.get("session_id"),
                                **({} if ok else {"error": str(rep.get("result", ""))[:500] if rep.get("is_error") else
                                                  f"no {', '.join(o for o in OUTPUTS[kind] if not (task / o).exists())} written"})})
        rec_path.write_text(json.dumps(rec, indent=1), encoding="utf-8")
        if ok:
            return result(True)
    return result(False, rec["attempts"][-1].get("error", "failed"))


# ---- the drive -----------------------------------------------------------------------------------------------------


@dataclass
class Options:
    repo: Path
    issues: list[str]
    batch: str
    run_root: Path
    stages: tuple[str, ...] = DEFAULT_STAGES
    workers: int = 20
    # readers at a time: each headless claude -p is about 200 MB, and a drive often runs beside other sessions, so the
    # readers (the most tasks of a drive) are capped lower than --workers; --reader-workers raises it
    reader_workers: int = READER_WORKERS
    xword_ocr: str | None = None
    cache: Path = Path.home() / "Projects" / "xword-ocr" / ".cache" / "ia"
    device: str = "auto"
    timeout: float = 1800
    retries: int = 2
    model: str = MODEL
    effort: str = EFFORT
    # the readers' model and effort, by reading: (reading 1's, reading 2's). None: --model and --effort, as before.
    # A mixed pair (one Opus reader, one cheaper) keeps two independent readings (design/reader-cost-test.md)
    reader_models: tuple[str, str] | None = None
    reader_effort: str | None = None
    dry_run: bool = False

    def reader(self, n: int) -> tuple[str, str]:
        """The model and effort of reading n (1 or 2)."""
        models = self.reader_models or (self.model, self.model)
        return models[(n - 1) % 2], self.reader_effort or self.effort


class Drive:
    """One drive over a publication repo. `runner` stands in for claude -p in tests."""

    def __init__(self, o: Options, runner: Runner | None = None, blitz: Callable[[list[str]], int] | None = None,
                 sleep=time.sleep, runner_for: Callable[[str, str], Runner] | None = None):
        self.o = o
        self.repo = Path(o.repo)
        # runner_for(model, effort) -> a runner; `runner` stands for every model and effort (tests)
        self.runner_for = runner_for or ((lambda m, e: runner) if runner else
                                         (lambda m, e: lambda task, prompt, timeout: claude_once(task, prompt, timeout, m, e)))
        self.runner = self.runner_for(o.model, o.effort)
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
        self.tasks: list[dict] = []        # every model task this drive saw: kind, id, ok, reused, usage, dollars, seconds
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
                     setup: Callable[[str], tuple[str, str]] | None = None) -> None:
        """Run model tasks `workers` at a time; `then` (collect) runs in this thread as each finishes. `setup(ident)` gives
        a task's model and effort when it is not the drive's --model and --effort (the readers')."""
        if not jobs:
            return
        workers = self.workers(kind)
        self.say(f"{kind}: {len(jobs)} task(s), {min(workers, len(jobs))} at a time")
        if self.o.dry_run:
            return
        names = {"publication": PUBLICATION_NAMES.get(self.pub, self.pub)}
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {pool.submit(run_task, task, kind, PROMPTS[kind].format(task=str(task), **names),
                                self.runner_for(*setup(ident)) if setup else self.runner,
                                self.o.timeout, self.o.retries, sleep=self.sleep): (ident, task) for ident, task in jobs}
            for fut in as_completed(futs):
                ident, task = futs[fut]
                try:
                    r = fut.result()
                except Exception as e:   # the runner itself broke: recorded, the drive goes on
                    r = Result(ok=False, error=f"{type(e).__name__}: {e}")
                self.tasks.append({"kind": kind, "id": ident, "task": str(task), "ok": r.ok, "reused": r.reused,
                                   "attempts": r.attempts, "usage": r.usage, "tokens": r.tokens,
                                   "dollars": round(r.dollars, 4), "seconds": r.seconds, "unmeasured": r.unmeasured})
                self.say(f"{kind} {ident}: " + ("done" if r.ok else f"FAILED: {r.error}")
                         + f" (${r.dollars:.2f}, {r.tokens:,} tokens, {r.seconds:.0f}s"
                         + (", from an earlier run" if r.reused else "") + (f", {r.attempts} attempts" if r.attempts > 1 else "")
                         + (f", {r.unmeasured} unmeasured" if r.unmeasured else "") + ")")
                if not r.ok:
                    self.exceptions.append(f"{kind} {ident}: the task failed ({r.error}); its folder: {task}")
                    continue
                try:
                    then(ident, task, r)
                except Exception as e:
                    self.exceptions.append(f"{kind} {ident}: collect refused: {type(e).__name__}: {e}")
                    self.say(f"{kind} {ident}: collect refused: {e}")

    def workers(self, kind: str) -> int:
        """Model tasks of this kind at a time: readers at most --reader-workers, the rest --workers."""
        return max(1, min(self.o.workers, self.o.reader_workers) if kind == "read" else self.o.workers)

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
        if self.blitz(["harvest", "pages", *base]):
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
        from ..harvest import count as C, map as M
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
            if old and (old.get("inputs") or {}).get("pages.json") == F.text_sha(pj) and same_shown:
                if not (self.repo / "issues" / i / "count.json").exists():
                    self.counted.add(i)
                continue
            if old and not same_shown:
                self.say(f"map {i}: a task now shows {sorted(set(meta['shown']) - set(old.get('shown') or {}))} more, "
                         f"{sorted(set(old.get('shown') or {}) - set(meta['shown']))} fewer: mapped again")
            if not meta or meta.get("pages_json") != F.text_sha(pj):
                self.exceptions.append(f"map {i}: its task folder was not made from the current pages.json (run the harvest stage)")
                continue
            jobs.append((i, task))

        def collect(issue: str, task: Path, r: Result) -> None:
            rec = M.collect(self.rules, issue, self.repo, task, self.harvest_run / "pages", self.o.model, r.tokens,
                            round(r.seconds, 1), cost=r.cost())
            self.say(f"map {issue}: {rec['counts']}")
            self.counted.add(issue)

        self._model_tasks("map", jobs, collect)
        for i in sorted(self.counted):
            if self.o.dry_run:
                continue
            c = C.write(self.rules, i, self.repo)
            self.say(f"count {i}: {c['counts']}")

    def pair(self) -> None:
        # an issue counted again on this drive is paired again, shipped or not: count re-locates its puzzles from the map,
        # and their solution pages come only from pair (pair writes only folders not yet read, so a shipped puzzle stays
        # as it is). Left unpaired, a re-counted puzzle is read again with no key (games 1986-01, blitz#165 review).
        need = [i for i in self.o.issues if i in self.counted
                or (i in self.open_issues() and not (self.repo / "issues" / i / "pairing.json").exists())]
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
        slot: dict[tuple[str, int], int] = {}   # (pid, n) -> 1 or 2: whose model a re-read runs on
        jobs = []
        for pid, d in self.puzzles().items():
            p = F.load(d, "puzzle.json")
            if p.get("state") != "located":
                continue
            have = set(F.readings(d))
            # a reading made from other pages than the puzzle has now (located again) is read again, in its place
            redo = RD.stale(d) if len(F.voting(d)) >= 2 else []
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
                    # a re-read takes the place, and so the model, of the reading it replaces (1st or 2nd voter)
                    slot[(pid, n)] = F.voting(d).index(old) + 1 if old in F.voting(d) else 1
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
        number = lambda ident: int(ident.rsplit(" ", 1)[1])

        def collect(ident: str, task: Path, r: Result) -> None:
            pid, n = ident.split(" reading ")[0], number(ident)
            model, effort = self.o.reader(slot.get((pid, n), n))
            cost = r.cost()
            if effort != EFFORT:
                cost["effort"] = effort   # a reading at another effort than the run's usual says so in its record
            RD.collect(dirs[pid], task, n, model, r.tokens, round(r.seconds, 1), cost=cost,
                       supersedes=replaces.get((pid, n)))

        if self.o.reader_models or self.o.reader_effort:
            self.say("read: reading 1 by {} ({}), reading 2 by {} ({})".format(*self.o.reader(1), *self.o.reader(2)))
        self._model_tasks("read", jobs, collect,
                          setup=lambda ident: self.o.reader(slot.get((ident.split(" reading ")[0], number(ident)), number(ident))))

    def _settle_one(self, d: Path, trace_too: bool = True) -> dict:
        from . import checks, compare, decide, trace
        records = d.resolve().parents[1] / "pipeline" / "ia"
        store = Path.home() / "Projects" / "xword-ocr" / ".cache" / "artifacts"
        xo = Path(self.o.xword_ocr) if self.o.xword_ocr else None
        if trace_too:
            trace.run(d, records, store, self.o.cache, xo)
        checks.run(d)
        return decide.run(d)

    def settle(self) -> None:
        from . import compare
        from . import read as RD
        todo = [(pid, d) for pid, d in self.puzzles().items() if self.state(d) == "read" and len(F.voting(d)) >= 2
                and not RD.stale(d)]   # a reading still to be read again: decided once both are in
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
            n = A.collect(dirs[pid], task, self.o.model, r.tokens, round(r.seconds, 1), cost=r.cost())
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
        return self.summary(done)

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
            k = by_kind.setdefault(t["kind"], {"tasks": 0, "run": 0, "failed": 0, "tokens": 0, "dollars": 0.0, "seconds": 0.0,
                                               "unmeasured_attempts": 0})
            k["tasks"] += 1
            k["failed"] += not t["ok"]
            if not t["reused"]:   # a task run in an earlier drive was counted there
                k["run"] += 1
                k["unmeasured_attempts"] += t.get("unmeasured", 0)
                k["tokens"] += t["tokens"]
                k["dollars"] = round(k["dollars"] + t["dollars"], 4)
                k["seconds"] = round(k["seconds"] + t["seconds"], 1)
        wall = round(time.time() - self.t0, 1)
        out = {"batch": self.o.batch, "issues": self.o.issues, "stages": done, "states": states, "model_tasks": by_kind,
               "model_dollars": round(sum(k["dollars"] for k in by_kind.values()), 2), "driver_dollars": 0.0,
               "unmeasured_attempts": sum(k["unmeasured_attempts"] for k in by_kind.values()),
               "wall_seconds": wall, "exceptions": self.exceptions, "made": F.now(), "tool": F.TOOL}
        if not self.o.dry_run:
            sp = Path(self.o.run_root) / "drive" / f"{self.o.batch}-{time.strftime('%Y%m%dT%H%M%S')}.json"
            sp.write_text(json.dumps(out, indent=1), encoding="utf-8")
            out["summary_file"] = str(sp)
            if any(k["run"] for k in by_kind.values()) or self.shipped:
                self.cost_row(out)
        self.say(f"drive {self.o.batch}: done in {wall / 60:.1f} min; states {states}; model tasks "
                 + "; ".join(f"{k}: {v['run']} run (${v['dollars']:.2f})" for k, v in by_kind.items())
                 + f"; driver $0; {len(self.exceptions)} exception(s)")
        for e in self.exceptions:
            self.say("  exception: " + e)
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
        note = (f"the driver is a script and uses no model; it ran {tasks or 'no model tasks'} as headless claude -p runs "
                f"(${s['model_dollars']:.2f}, counted in their records, not here); wall clock {s['wall_seconds'] / 60:.1f} min; "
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
    q = sub.add_parser("drive", help="run issues through the whole run from one command: model tasks as headless claude -p "
                                     "runs, the rest as code; resumes from what is on disk (blitz design/run-driver.md)")
    q.add_argument("repo", help="the publication repo")
    q.add_argument("--issues", nargs="+", required=True, help="issue dates (YYYY-MM-DD); their scans must be in sources.tsv")
    q.add_argument("--batch", required=True, help="the batch: batches/<batch>.tsv, its cost file, and the run folders' name")
    q.add_argument("--stages", nargs="+", choices=STAGES, help=f"the stages to run (default: {' '.join(DEFAULT_STAGES)}; "
                                                               "ship only when named)")
    q.add_argument("--run-root", help="the run folder outside the repos (default $EPP_RUNS, else ~/Projects/blitz-work/runs)")
    q.add_argument("--workers", type=int, default=20, help="model tasks at a time (default 20, as the 1983-85 runs)")
    q.add_argument("--reader-workers", type=int, default=READER_WORKERS,
                   help=f"readers at a time (default {READER_WORKERS}: each claude -p is about 200 MB; at most --workers)")
    q.add_argument("--xword-ocr", help="the pinned xword-ocr checkout (harvest scan and pair, trace)")
    q.add_argument("--cache", default=str(Path.home() / "Projects" / "xword-ocr" / ".cache" / "ia"), help="the page-image cache")
    q.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"], help="pair: where the key fit runs")
    q.add_argument("--timeout", type=float, default=1800, help="seconds before a model task is stopped and tried again")
    q.add_argument("--retries", type=int, default=2, help="times a failed model task is tried again (default 2)")
    q.add_argument("--model", default=MODEL)
    q.add_argument("--effort", default=EFFORT)
    q.add_argument("--reader-model", nargs="+", metavar="MODEL", help="the readers' model: one for both readings, or two "
                   "(reading 1's, then reading 2's) for a mixed pair (default: --model; design/reader-cost-test.md)")
    q.add_argument("--reader-effort", help="the readers' effort (default: --effort)")
    q.add_argument("--dry-run", action="store_true", help="say what would run; launch nothing and write nothing")
    q.set_defaults(fn=fn)


def reader_models(given: list[str] | None) -> tuple[str, str] | None:
    """--reader-model's values as (reading 1's, reading 2's): one model is both; none is --model's."""
    if not given:
        return None
    if len(given) > 2:
        raise SystemExit("--reader-model takes one model, or two (reading 1's and reading 2's)")
    return (given[0], given[-1])


def main(a) -> int:
    root = Path(a.run_root) if a.run_root else (Path(os.environ["EPP_RUNS"]) if os.environ.get("EPP_RUNS")
                                                else Path.home() / "Projects" / "blitz-work" / "runs")
    o = Options(repo=Path(a.repo), issues=list(dict.fromkeys(a.issues)), batch=a.batch, run_root=root,
                stages=tuple(a.stages or DEFAULT_STAGES), workers=a.workers, reader_workers=a.reader_workers, xword_ocr=a.xword_ocr, cache=Path(a.cache),
                device=a.device, timeout=a.timeout, retries=a.retries, model=a.model, effort=a.effort, dry_run=a.dry_run,
                reader_models=reader_models(a.reader_model), reader_effort=a.reader_effort)
    s = Drive(o).run()
    return 1 if s["exceptions"] else 0
