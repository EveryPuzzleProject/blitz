"""blitz drive (src/blitz/run/drive.py): the run driven by a script, model tasks as headless runs. A fake runner stands
in for `claude -p`: it writes what the agent would write and returns a report shaped as claude -p's JSON."""
import json
from pathlib import Path

from PIL import Image

from blitz import formats
from blitz.run import drive as D
from blitz.run import folder as F
from blitz.run import results as RS

HEAD = "Title: Tiny\nAuthor: Ann Bee\nByline: by Ann Bee\n\n\n"
GRID = "CAT\nA#O\nBEE\n\n\n"
CLUES = "A1. Feline ~ CAT\nA3. Buzzer ~ BEE\n\nD1. Taxi ~ CAB\nD2. Digit on a foot ~ TOE\n"
IDS = ["clue:A1", "clue:A3", "clue:D1", "clue:D2"]


def report(dollars=0.5, cr=1000, cw=200, out=30, inp=5, error=None):
    rep = {"type": "result", "is_error": bool(error), "result": error or "done, 0 doubts", "duration_ms": 12000,
           "total_cost_usd": dollars, "session_id": "s",
           "modelUsage": {"claude-opus-5-5": {"inputTokens": inp, "outputTokens": out, "cacheReadInputTokens": cr,
                                              "cacheCreationInputTokens": cw, "costUSD": dollars}}}
    return rep


def repo_with_puzzle(tmp: Path) -> tuple[Path, Path]:
    repo = tmp / "games"
    (repo / "rules").mkdir(parents=True)
    (repo / "rules" / "harvest.json").write_text(json.dumps({"format": "harvest-rules/1", "publication": "test",
                                                             "scans": {"from": "sources.tsv"}, "pid": "{pub}{issue}-L{leaf:03d}", "keys": [], "scope": {}}), encoding="utf-8")
    cache = tmp / "cache"
    (cache / "s").mkdir(parents=True)
    Image.new("RGB", (300, 300), "white").save(cache / "s" / "leaf0001.jpg")
    d = repo / "puzzles" / "p1"
    d.mkdir(parents=True)
    F.save(d, "puzzle.json", {"format": F.FORMAT, "id": "p1", "publication": "test", "issue": "2000-01-01",
                              "kind": "crossword", "grid_size": {"cols": 3, "rows": 3},
                              "pages": [{"source": "ia:s", "scan": "s", "leaf": 1, "role": "grid", "area": None, "how": "test"},
                                        {"source": "ia:s", "scan": "s", "leaf": 1, "role": "solution", "area": None, "how": "test"}],
                              "state": "located", "log": []})
    return repo, cache


class FakeClaude:
    """Writes a reader's out.xd (reading 2 of p1 differs at A3) or an adjudicator's answers.tsv; counts its calls."""

    def __init__(self, fail_first: int = 0):
        self.calls = []
        self.fail_first = fail_first

    def __call__(self, task: Path, prompt: str, timeout: float) -> dict:
        self.calls.append((task.name, prompt))
        assert f"Your task folder is {task}." in prompt
        if self.fail_first:
            self.fail_first -= 1
            return report(dollars=0.1, error="API Error: 529 overloaded")
        if (task / "READ.md").exists():
            tsv = task.parent.parent / f"{task.parent.name}-tasks.tsv"   # the drive's pid, reading, task folder
            second = tsv.exists() and any(r.split("\t")[1:] == ["2", task.name] for r in tsv.read_text(encoding="utf-8").splitlines())
            (task / "out.xd").write_text(HEAD + GRID + (CLUES.replace("Buzzer", "Buzzar") if second else CLUES), encoding="utf-8")
            (task / "doubts.tsv").write_text("\t".join(F.DOUBT_COLUMNS) + "\n", encoding="utf-8")
            (task / "notes.md").write_text("3x3\n", encoding="utf-8")
        else:
            rows = [l.split("\t") for l in (task / "task.tsv").read_text(encoding="utf-8").splitlines()[1:]]
            (task / "answers.tsv").write_text("id\tchoice\thow\tseen\twhy\n" + "".join(f"{r[0]}\t1\tsight\t\tclear\n" for r in rows),
                                              encoding="utf-8")
        return report()


def fake_trace(monkeypatch):
    """trace.run as the pinned tool would leave it: every clue in a tight box on the page."""
    from blitz.run import trace

    def run(d, records, store, cache, xo=None, tool=None):
        rd = F.voting(d)
        F.save(d, "trace.json", {"readings": rd, "inputs": F.inputs(d, [f"readings/{n}.xd" for n in rd]),
                                 "values": {i: {"tightness": "tight", "boxes": [{"page": "s/1", "scan": "s", "leaf": 1, "box": [10, 10, 90, 30]}]}
                                            for i in IDS}, "squares": {}})
        return {"counts": {"clues": 4, "headers": 0, "squares": 0}}

    monkeypatch.setattr(trace, "run", run)


def drive(repo, cache, tmp, runner, stages=("read", "settle", "adjudicate")):
    o = D.Options(repo=repo, issues=["2000-01-01"], batch="test-2000", run_root=tmp / "runs", stages=stages, workers=4,
                  cache=cache, retries=1)
    return D.Drive(o, runner=runner, sleep=lambda s: None).run()


def test_drive_reads_settles_and_adjudicates_then_resumes_with_nothing_to_do(tmp_path, monkeypatch):
    fake_trace(monkeypatch)
    repo, cache = repo_with_puzzle(tmp_path)
    fake = FakeClaude()
    s = drive(repo, cache, tmp_path, fake)
    d = repo / "puzzles" / "p1"
    assert s["exceptions"] == []
    assert [k for k in s["model_tasks"]] == ["read", "adjudicate"]
    assert s["model_tasks"]["read"]["run"] == 2 and s["model_tasks"]["adjudicate"]["run"] == 1
    # the readers' prompt is the 1985 run's, word for word; the folder name says nothing of the puzzle
    assert all("p1" not in t for t, _ in fake.calls[:2])
    p = F.load(d, "puzzle.json")
    assert p["state"] == "settled" and p["decision"]["decision"] == "ship"
    assert p["decision"]["settled_by_model"] == ["clue:A3"]
    # every model task's usage by kind and dollars are in its record, beside tokens
    r1 = F.load(d, "readings/1.json")
    assert r1["usage"] == {"input": 5, "output": 30, "cache_read": 1000, "cache_write": 200} and r1["tokens"] == 1235
    assert r1["dollars"] == 0.5 and r1["seconds"] == 12.0
    adj = F.load(d, "compare.json")["adjudication"]
    assert adj["dollars"] == 0.5 and adj["usage"]["cache_read"] == 1000
    assert formats.check_puzzle_folder(d) == []
    # the results page takes the measured dollars, not the blend
    row = RS.puzzle_row(d)
    assert row["model"]["dollars"] == 1.5 and row["model"]["measured"] == 3
    # the driver's own cost row: no model, no dollars
    cost = RS.cost_rows(repo, "test-2000")
    assert len(cost) == 1 and cost[0]["dollars"] == "0" and cost[0]["tokens"] == "0" and "no model" in cost[0]["by"]
    # again: everything is on disk, so nothing runs and nothing changes
    before = (d / "puzzle.json").read_text(encoding="utf-8")
    s2 = drive(repo, cache, tmp_path, fake)
    assert len(fake.calls) == 3 and s2["model_tasks"] == {} and s2["exceptions"] == []
    assert (d / "puzzle.json").read_text(encoding="utf-8") == before
    assert len(RS.cost_rows(repo, "test-2000")) == 1   # a drive that ran nothing adds no row


def test_a_task_whose_collect_failed_is_collected_next_time_not_run_again(tmp_path, monkeypatch):
    fake_trace(monkeypatch)
    repo, cache = repo_with_puzzle(tmp_path)
    fake = FakeClaude()
    from blitz.run import read as RD
    real = RD.collect

    def broken(*a, **k):
        raise RuntimeError("disk full")

    monkeypatch.setattr(RD, "collect", broken)
    s = drive(repo, cache, tmp_path, fake, stages=("read",))
    assert len(fake.calls) == 2 and len(s["exceptions"]) == 2 and "collect refused" in s["exceptions"][0]
    monkeypatch.setattr(RD, "collect", real)
    s = drive(repo, cache, tmp_path, fake, stages=("read",))
    assert len(fake.calls) == 2 and s["exceptions"] == []
    assert s["model_tasks"]["read"]["tasks"] == 2 and s["model_tasks"]["read"]["run"] == 0   # counted in the first drive
    assert F.readings(repo / "puzzles" / "p1") == [1, 2] and F.load(repo / "puzzles" / "p1", "puzzle.json")["state"] == "read"
    assert F.load(repo / "puzzles" / "p1", "readings/1.json")["dollars"] == 0.5


def test_a_failed_attempt_is_tried_again_and_its_cost_counts(tmp_path):
    task = tmp_path / "t"
    task.mkdir()
    (task / "READ.md").write_text("rules", encoding="utf-8")
    fake = FakeClaude(fail_first=1)
    slept = []
    r = D.run_task(task, "read", f"Your task folder is {task}. x", fake, retries=2, backoff=60, sleep=slept.append)
    assert r.ok and r.attempts == 2 and slept == [60]
    assert round(r.dollars, 2) == 0.6 and r.usage["cache_read"] == 2000
    assert "529" in json.loads((task / D.RUN_FILE).read_text(encoding="utf-8"))["attempts"][0]["error"]
    # on disk and done: not run again, the same cost reported
    again = D.run_task(task, "read", "x", lambda *a: (_ for _ in ()).throw(AssertionError("ran again")))
    assert again.reused and again.ok and round(again.dollars, 2) == 0.6


def test_a_task_that_never_writes_its_output_fails_after_its_retries(tmp_path):
    task = tmp_path / "t"
    task.mkdir()
    calls = []
    r = D.run_task(task, "adjudicate", "x", lambda t, p, to: calls.append(1) or report(), retries=2, sleep=lambda s: None)
    assert not r.ok and r.attempts == 3 and len(calls) == 3 and "answers.tsv" in r.error
    assert round(r.dollars, 2) == 1.5   # the failed attempts cost money too, and say so


def test_usage_of_sums_every_model_and_falls_back_to_usage():
    rep = report(cr=10, cw=1, out=2, inp=3)
    rep["modelUsage"]["claude-haiku-5-5"] = {"inputTokens": 100, "outputTokens": 1}
    assert D.usage_of(rep) == {"input": 103, "output": 3, "cache_read": 10, "cache_write": 1}
    assert D.usage_of({"usage": {"input_tokens": 1, "output_tokens": 2, "cache_read_input_tokens": 3,
                                 "cache_creation_input_tokens": 4}}) == {"input": 1, "output": 2, "cache_read": 3, "cache_write": 4}


def test_the_headless_run_is_blind_and_on_the_subscription(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "x")
    env = D.clean_env()
    monkeypatch.setenv("CLAUDE_CODE_MESSAGING_TOKEN", "x")
    monkeypatch.setenv("CLAUDE_PID", "1")
    monkeypatch.setenv("CLAUDE_CODE_GIT_BASH_PATH", r"C:\Git\bin\bash.exe")
    env = D.clean_env()
    assert not {"ANTHROPIC_API_KEY", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_MESSAGING_TOKEN", "CLAUDE_PID"} & set(env)
    assert env["CLAUDE_CODE_GIT_BASH_PATH"].endswith("bash.exe")   # a machine setting claude needs passes through
    cmd = D.claude_command("go", exe="claude")
    assert cmd[cmd.index("--setting-sources") + 1] == "" and "--strict-mcp-config" in cmd
    assert cmd[cmd.index("--model") + 1] == "claude-opus-5-5" and cmd[cmd.index("--effort") + 1] == "medium"
    assert cmd[cmd.index("--tools") + 1] == "Read,Write,Edit,Bash,Glob,Grep"


def test_batch_stage_adds_the_issues_in_scope_puzzles_once(tmp_path):
    repo, cache = repo_with_puzzle(tmp_path)
    F.save(repo / "issues" / "2000-01-01", "count.json", {"puzzles": [{"pid": "p1", "in_scope": True},
                                                                       {"pid": "p2", "in_scope": False}]})
    drive(repo, cache, tmp_path, FakeClaude(), stages=("batch",))
    drive(repo, cache, tmp_path, FakeClaude(), stages=("batch",))
    assert RS.batches(repo)["test-2000"] == ["p1"]


def test_map_stage_skips_an_issue_mapped_from_its_current_pages(tmp_path):
    repo, cache = repo_with_puzzle(tmp_path)
    idir = repo / "issues" / "2000-01-01"
    F.save(idir, "pages.json", {"pages": []})
    F.save(idir, "map.json", {"inputs": {"pages.json": F.text_sha(idir / "pages.json")}})
    F.save(idir, "count.json", {"puzzles": []})
    fake = FakeClaude()
    s = drive(repo, cache, tmp_path, fake, stages=("map",))
    assert fake.calls == [] and s["exceptions"] == []
    # pages.json changed and no task made from it: an exception, not a launch
    F.save(idir, "pages.json", {"pages": [], "changed": 1})
    s = drive(repo, cache, tmp_path, fake, stages=("map",))
    assert fake.calls == [] and "not made from the current pages.json" in s["exceptions"][0]


def test_a_leaf_whose_fetch_failed_is_scanned_again(tmp_path):
    repo, cache = repo_with_puzzle(tmp_path)
    (repo / "sources.tsv").write_text("date\tidentifier\trole\n2000-01-01\tscanA\tmain\n", encoding="utf-8")
    pages = tmp_path / "runs" / "harvest" / "test" / "pages"
    seen = []

    def blitz(args):
        seen.append(args)
        if args[:2] == ["harvest", "scan"]:
            F.save(pages, "scanA.json", {"failed": [] if "--force" in args else [{"leaf": 53, "error": "timed out"}]})
        if args[:2] == ["harvest", "pages"]:
            F.save(repo / "issues" / "2000-01-01", "pages.json", {"pages": []})
        return 0

    o = D.Options(repo=repo, issues=["2000-01-01"], batch="test-2000", run_root=tmp_path / "runs", stages=("harvest",), cache=cache)
    s = D.Drive(o, runner=FakeClaude(), blitz=blitz, sleep=lambda s: None).run()
    scans = [a for a in seen if a[:2] == ["harvest", "scan"]]
    assert len(scans) == 2 and "--force" in scans[1] and s["exceptions"] == []
    assert [a[1] for a in seen[2:]] == ["pages", "map-task"]

    def still_failing(args):
        if args[:2] == ["harvest", "scan"]:
            F.save(pages, "scanA.json", {"failed": [{"leaf": 53, "error": "timed out"}]})
        return 0

    s = D.Drive(o, runner=FakeClaude(), blitz=still_failing, sleep=lambda s: None).run()
    assert s["exceptions"] == ["scan 2000-01-01: leaves [53] could not be fetched; the issue goes on without them"]


def test_a_refused_ship_is_an_exception(tmp_path):
    repo, cache = repo_with_puzzle(tmp_path)
    p = F.load(repo / "puzzles" / "p1", "puzzle.json")
    F.save(repo / "puzzles" / "p1", "puzzle.json", {**p, "state": "settled"})
    o = D.Options(repo=repo, issues=["2000-01-01"], batch="test-2000", run_root=tmp_path / "runs", stages=("ship",), cache=cache)
    drv = D.Drive(o, runner=FakeClaude(), sleep=lambda s: None)

    def blitz(args):
        drv.out = ["p1: not shipped: games2000-01-01b shipped from another folder (p0)", "1 refused, 0 shipped"]
        return 0

    drv.blitz = blitz
    s = drv.run()
    assert s["exceptions"] == ["ship p1: not shipped: games2000-01-01b shipped from another folder (p0)"]
    assert RS.cost_rows(repo, "test-2000") == []   # nothing ran, nothing shipped: no cost row


def test_a_timed_out_attempt_is_unmeasured_and_the_cost_says_it_is_a_floor(tmp_path):
    task = tmp_path / "t"
    task.mkdir()
    reps = [{"is_error": True, "result": "timed out after 1800s", "duration_ms": 1800000, "unmeasured": "timed out"}]

    def runner(t, p, to):
        if reps:
            return reps.pop()
        (t / "answers.tsv").write_text("id\tchoice\n", encoding="utf-8")
        return report()

    r = D.run_task(task, "adjudicate", "x", runner, retries=1, sleep=lambda s: None)
    assert r.ok and r.attempts == 2 and r.unmeasured == 1 and round(r.dollars, 2) == 0.5
    first = json.loads((task / D.RUN_FILE).read_text(encoding="utf-8"))["attempts"][0]
    assert first["usage"] is None and first["unmeasured"] == "timed out"
    c = r.cost()
    assert c["unmeasured_attempts"] == 1 and "a floor" in c["dollars_from"]


def test_a_failed_attempts_outputs_are_set_aside_and_never_pass_for_the_next(tmp_path):
    task = tmp_path / "t"
    task.mkdir()
    calls = []

    def runner(t, p, to):
        calls.append(sorted(x.name for x in t.iterdir() if x.is_file()))
        if len(calls) == 1:   # writes a partial out.xd, then times out
            (t / "out.xd").write_text("partial", encoding="utf-8")
            (t / "doubts.tsv").write_text("x", encoding="utf-8")
            return {"is_error": True, "result": "timed out", "unmeasured": "timed out"}
        return report()      # says done, but this attempt wrote nothing

    r = D.run_task(task, "read", "x", runner, retries=1, sleep=lambda s: None)
    assert not r.ok and "out.xd" in r.error
    assert "out.xd" not in calls[1] and "doubts.tsv" not in calls[1]   # the second attempt began without them
    assert (task / "attempts" / "1" / "out.xd").read_text(encoding="utf-8") == "partial"


def test_measured_line_marks_a_floor():
    assert RS.measured_line(28, 28)["floor"] is False
    old = RS.measured_line(93, 0)
    assert old["floor"] and "last context size" in old["says"] and "floor" in old["says"]
    assert RS.measured_line(10, 10, 1)["floor"] and "timed out" in RS.measured_line(10, 10, 1)["says"]
    assert RS.measured_line(0, 0)["floor"] is False


def test_harvest_and_pair_leave_an_issue_with_shipped_puzzles(tmp_path):
    repo, cache = repo_with_puzzle(tmp_path)
    p = F.load(repo / "puzzles" / "p1", "puzzle.json")
    F.save(repo / "puzzles" / "p1", "puzzle.json", {**p, "state": "shipped"})
    seen = []
    o = D.Options(repo=repo, issues=["2000-01-01"], batch="test-2000", run_root=tmp_path / "runs", stages=("harvest", "pair"), cache=cache)
    D.Drive(o, runner=FakeClaude(), blitz=lambda a: seen.append(a) or 0, sleep=lambda s: None).run()
    assert seen == []   # named to harvest pages or pair, a shipped issue would be rewritten (blitz#162's guard bypassed)


def test_a_waiting_copy_of_a_shipped_puzzle_is_an_exception(tmp_path):
    repo, cache = repo_with_puzzle(tmp_path)
    p = F.load(repo / "puzzles" / "p1", "puzzle.json")
    F.save(repo / "puzzles" / "p1", "puzzle.json", {**p, "state": "shipped", "title_printed": "His and Hers"})
    (repo / "puzzles" / "p2").mkdir()
    F.save(repo / "puzzles" / "p2", "puzzle.json", {**p, "id": "p2", "state": "waiting", "title_printed": "His  and hers"})
    s = drive(repo, cache, tmp_path, FakeClaude(), stages=())
    assert len(s["exceptions"]) == 1 and s["exceptions"][0].startswith("copy? p2 waits") and "p1" in s["exceptions"][0]


def test_an_issue_with_no_scans_stops_the_drive_before_any_model_runs(tmp_path):
    repo, cache = repo_with_puzzle(tmp_path)
    seen, fake = [], FakeClaude()
    o = D.Options(repo=repo, issues=["2000-01-01"], batch="test-2000", run_root=tmp_path / "runs", stages=("harvest", "map"), cache=cache)
    s = D.Drive(o, runner=fake, blitz=lambda a: seen.append(a) or 0, sleep=lambda s: None).run()
    assert seen == [] and fake.calls == [] and s["stages"] == []
    assert "no scans in sources.tsv for 2000-01-01" in s["exceptions"][0]


def test_reader_model_and_effort_by_reading_default_to_the_drive(tmp_path, monkeypatch):
    """--reader-model / --reader-effort pick the readers' model per reading (a mixed pair); left out, every reader runs
    on --model and --effort, as before (design/reader-cost-test.md)."""
    o = D.Options(repo=tmp_path, issues=[], batch="b", run_root=tmp_path)
    assert o.reader(1) == o.reader(2) == (D.MODEL, D.EFFORT)
    assert D.reader_models(None) is None and D.reader_models(["claude-sonnet-5-5"]) == ("claude-sonnet-5-5",) * 2
    repo, cache = repo_with_puzzle(tmp_path)
    fake, asked = FakeClaude(), []

    def runner_for(model, effort):
        def run(task, prompt, timeout):
            asked.append((task.name, model, effort))
            return fake(task, prompt, timeout)
        return run

    o = D.Options(repo=repo, issues=["2000-01-01"], batch="test-2000", run_root=tmp_path / "runs", stages=("read",),
                  workers=1, cache=cache, retries=0, reader_models=("claude-opus-5-5", "claude-sonnet-5-5"), reader_effort="low")
    s = D.Drive(o, runner_for=runner_for, sleep=lambda s: None).run()
    assert s["exceptions"] == []
    d = repo / "puzzles" / "p1"
    rows = (tmp_path / "runs" / "read" / "test-2000-tasks.tsv").read_text(encoding="utf-8").splitlines()
    tasks = {r.split("\t")[1]: r.split("\t")[2] for r in rows}
    assert sorted(asked) == sorted([(tasks["1"], "claude-opus-5-5", "low"), (tasks["2"], "claude-sonnet-5-5", "low")])
    assert F.load(d, "readings/1.json")["model"] == "claude-opus-5-5"
    assert F.load(d, "readings/2.json")["model"] == "claude-sonnet-5-5" and F.load(d, "readings/2.json")["effort"] == "low"
    assert formats.check_puzzle_folder(d) == []


def test_readers_run_at_most_four_at_a_time_by_default(tmp_path):
    """Each claude -p is about 200 MB: readers are capped at 4 at a time unless --reader-workers raises it; map agents and
    adjudicators keep --workers."""
    import threading
    o = D.Options(repo=tmp_path, issues=[], batch="b", run_root=tmp_path)
    assert o.reader_workers == D.READER_WORKERS == 4
    repo, cache = repo_with_puzzle(tmp_path)
    drv = D.Drive(D.Options(repo=repo, issues=["2000-01-01"], batch="b", run_root=tmp_path / "runs", workers=20,
                            cache=cache), runner=FakeClaude(), sleep=lambda s: None)
    assert drv.workers("read") == 4 and drv.workers("map") == 20 and drv.workers("adjudicate") == 20
    drv.o.reader_workers = 8
    assert drv.workers("read") == 8
    drv.o.workers = 2
    assert drv.workers("read") == 2   # never more than --workers
    # and the pool really holds to it: 10 tasks, never more than 4 running at once
    now, most, lock = [0], [0], threading.Lock()
    gate = threading.Barrier(4, timeout=1)

    def runner(task, prompt, timeout):
        with lock:
            now[0] += 1
            most[0] = max(most[0], now[0])
        try:
            gate.wait()   # the first four meet here: proof four run together
        except threading.BrokenBarrierError:
            pass
        (task / "out.xd").write_text("x", encoding="utf-8")
        with lock:
            now[0] -= 1
        return report()

    drv = D.Drive(D.Options(repo=repo, issues=["2000-01-01"], batch="b", run_root=tmp_path / "runs2", cache=cache),
                  runner=runner, sleep=lambda s: None)
    jobs = []
    for i in range(10):
        (tmp_path / "t" / str(i)).mkdir(parents=True)
        jobs.append((str(i), tmp_path / "t" / str(i)))
    drv._model_tasks("read", jobs, lambda ident, task, r: None)
    assert most[0] == 4


def test_a_map_shown_other_pages_than_a_task_shows_now_is_mapped_again(tmp_path):
    repo, cache = repo_with_puzzle(tmp_path)
    idir = repo / "issues" / "2000-01-01"
    F.save(idir, "pages.json", {"pages": []})
    sha = F.text_sha(idir / "pages.json")
    F.save(idir, "map.json", {"inputs": {"pages.json": sha}, "shown": {"s0-L047": {}, "s0-L048": {}}})
    F.save(idir, "count.json", {"puzzles": []})
    task = tmp_path / "runs" / "harvest" / "test" / "map" / "2000-01-01"
    F.save(task, "task.json", {"pages_json": sha, "shown": {"s0-L047": {}, "s0-L048": {}}})
    calls = []
    runner = lambda t, p, to: calls.append(t) or report(error="stopped here")
    drive(repo, cache, tmp_path, runner, stages=("map",))
    assert calls == []   # shown the same pages: it stands
    F.save(task, "task.json", {"pages_json": sha, "shown": {"s0-L046": {}, "s0-L047": {}, "s0-L048": {}}})
    s = drive(repo, cache, tmp_path, runner, stages=("map",))
    assert calls and "map 2000-01-01: the task failed" in s["exceptions"][0]


def test_readings_made_from_other_pages_are_read_again_in_their_place(tmp_path, monkeypatch):
    """A puzzle located again with another page (its map now shows the page its clues run onto) is read again: two
    new readings take the old ones' places, and it is decided on them."""
    fake_trace(monkeypatch)
    repo, cache = repo_with_puzzle(tmp_path)
    fake = FakeClaude()
    drive(repo, cache, tmp_path, fake)
    d = repo / "puzzles" / "p1"
    Image.new("RGB", (300, 300), "white").save(cache / "s" / "leaf0002.jpg")
    p = F.load(d, "puzzle.json")
    p["pages"].append({"source": "ia:s", "scan": "s", "leaf": 2, "role": "clues", "area": None, "how": "test"})
    p["state"] = "located"
    F.save(d, "puzzle.json", p)
    s = drive(repo, cache, tmp_path, fake, stages=("read", "settle"))
    assert s["model_tasks"]["read"]["run"] == 2 and s["exceptions"] == []
    assert [F.load(d, f"readings/{n}.json").get("supersedes") for n in (3, 4)] == [1, 2]
    assert F.voting(d) == [3, 4] and "leaf0002" in F.load(d, "readings/3.json")["pages"]
    assert F.load(d, "puzzle.json")["state"] == "settled"
    s = drive(repo, cache, tmp_path, fake, stages=("read", "settle"))
    assert s["model_tasks"] == {}   # read again once
    # located again from the same pages: no reading, decided again on the two that vote
    p = F.load(d, "puzzle.json")
    p["state"] = "located"
    F.save(d, "puzzle.json", p)
    s = drive(repo, cache, tmp_path, fake, stages=("read", "settle"))
    assert s["model_tasks"] == {} and F.load(d, "puzzle.json")["state"] == "settled" and F.voting(d) == [3, 4]


def test_an_issue_counted_again_is_paired_again_even_with_shipped_puzzles(tmp_path):
    """A shipped issue re-mapped and re-counted (its page selection changed) is paired again before it is read, so a
    re-located puzzle keeps its answer key; one not counted again is left as paired."""
    repo, cache = repo_with_puzzle(tmp_path)
    p = F.load(repo / "puzzles" / "p1", "puzzle.json")
    p["state"] = "shipped"
    F.save(repo / "puzzles" / "p1", "puzzle.json", p)
    F.save(repo / "issues" / "2000-01-01", "pairing.json", {"puzzles": []})
    seen = []
    o = D.Options(repo=repo, issues=["2000-01-01"], batch="test-2000", run_root=tmp_path / "runs", stages=("pair",), cache=cache)
    dr = D.Drive(o, runner=FakeClaude(), blitz=lambda a: seen.append(a) or 0, sleep=lambda s: None)
    dr.run()
    assert seen == []   # shipped, paired, not counted again: left as it is
    dr = D.Drive(o, runner=FakeClaude(), blitz=lambda a: seen.append(a) or 0, sleep=lambda s: None)
    dr.counted.add("2000-01-01")
    dr.pair()
    assert seen and seen[0][:2] == ["harvest", "pair"] and seen[0][seen[0].index("--issues") + 1] == "2000-01-01"


def test_a_mixed_pairs_re_read_runs_on_the_model_of_the_reading_it_replaces(tmp_path, monkeypatch):
    """With --reader-model A B, a reading made from other pages is read again by the model of the one it replaces:
    a re-read of reading 2 (numbered 3) runs on B, so the voting pair stays one of each."""
    fake_trace(monkeypatch)
    repo, cache = repo_with_puzzle(tmp_path)
    fake = FakeClaude()
    runner_for = lambda model, effort: fake
    o = lambda: D.Options(repo=repo, issues=["2000-01-01"], batch="test-2000", run_root=tmp_path / "runs",
                          stages=("read", "settle"), workers=4, cache=cache, retries=1,
                          reader_models=("claude-opus-5-5", "claude-haiku-5-5"))
    D.Drive(o(), runner_for=runner_for, sleep=lambda s: None).run()
    d = repo / "puzzles" / "p1"
    Image.new("RGB", (300, 300), "white").save(cache / "s" / "leaf0002.jpg")
    p = F.load(d, "puzzle.json")
    p["pages"].append({"source": "ia:s", "scan": "s", "leaf": 2, "role": "clues", "area": None, "how": "test"})
    p["state"] = "located"
    F.save(d, "puzzle.json", p)
    from blitz.run import read as RD
    monkeypatch.setattr(RD, "stale", lambda d: [2])   # only the second reading was made from other pages
    D.Drive(o(), runner_for=runner_for, sleep=lambda s: None).run()
    assert F.voting(d) == [1, 3]
    assert [F.load(d, f"readings/{n}.json")["model"] for n in (1, 2, 3)] == \
        ["claude-opus-5-5", "claude-haiku-5-5", "claude-haiku-5-5"]   # reading 3 is in reading 2's place: Haiku
