"""blitz drive (src/blitz/run/drive.py): the run driven by a script that launches no model. At a model stage it lists
the ready tasks and stops; a fake session (FakeAgents) runs them as its subagents would, writing what the agent would
write and a subagent transcript shaped as Claude Code's, and the drive is run again to collect them."""
import json
import time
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
# one task's transcript: two model calls, the first written as two lines (two content blocks, one message id)
CALL1 = {"input_tokens": 5, "output_tokens": 30, "cache_read_input_tokens": 1000, "cache_creation_input_tokens": 200}
CALL2 = {"input_tokens": 1, "output_tokens": 10, "cache_read_input_tokens": 500, "cache_creation_input_tokens": 0}
USAGE = {"input": 6, "output": 40, "cache_read": 1500, "cache_write": 200}
DOLLARS = round((6 * 4 + 40 * 20 + 1500 * 0.2 + 200 * 5) / 1e6, 4)


def transcript(path: Path, prompt: str, calls=(("m1", CALL1), ("m1", CALL1), ("m2", CALL2)), model="claude-opus-5-5",
               ended: bool = True) -> None:
    """A subagent transcript; `ended`: its last call ends its turn (the subagent has finished)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [{"type": "user", "timestamp": "2026-12-11T10:00:00Z", "message": {"role": "user", "content": prompt}}]
    for k, (mid, u) in enumerate(calls):
        last = ended and k == len(calls) - 1
        lines.append({"type": "assistant", "timestamp": f"2026-12-11T10:00:{6 * (k + 1):02d}Z",
                      "message": {"id": mid, "model": model, "usage": u, "content": [{"type": "text", "text": "x"}],
                                  "stop_reason": "end_turn" if last else "tool_use"}})
    path.write_text("\n".join(json.dumps(x) for x in lines) + "\n", encoding="utf-8")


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


class FakeAgents:
    """The session: runs each listed task as its subagent would (a reader's out.xd, reading 2 of p1 differing at A3, or an
    adjudicator's answers.tsv), with a transcript under `root`; counts the tasks it ran."""

    def __init__(self, root: Path, write: bool = True):
        self.root, self.write, self.calls, self.models = root, write, [], []
        self.run_on: dict[str, str] = {}   # a listed model -> the model the subagent really ran on (a slip), for a test

    def __call__(self, ready: list[dict]) -> None:
        for t in ready:
            task, prompt = Path(t["task"]), t["prompt"]
            assert f"Your task folder is {task}." in prompt
            self.calls.append((task.name, prompt))
            self.models.append((task.name, t["model"]))
            transcript(self.root / "proj" / "sess" / "subagents" / f"agent-{len(self.calls)}.jsonl", prompt,
                       model=self.run_on.get(t["model"], t["model"]))
            if not self.write:
                continue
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


def options(repo, tmp, stages, cache, **kw):
    return D.Options(repo=repo, issues=["2000-01-01"], batch="test-2000", run_root=tmp / "runs", stages=stages, cache=cache,
                     transcripts=tmp / "claude-projects", **kw)


def drive(repo, cache, tmp, agents=None, stages=("read", "settle", "adjudicate"), **kw) -> list[dict]:
    """Drive, let the session's subagents run what it listed, drive again, until nothing is listed: every summary."""
    out = []
    for _ in range(6):
        out.append(D.Drive(options(repo, tmp, stages, cache, **kw), sleep=lambda s: None).run())
        if not out[-1]["ready"] or agents is None:
            return out
        agents(json.loads(Path(out[-1]["ready_file"]).read_text(encoding="utf-8"))["tasks"])
    raise AssertionError("still listing tasks")


def agents_for(tmp) -> FakeAgents:
    return FakeAgents(tmp / "claude-projects")


def test_drive_lists_reads_then_collects_settles_and_adjudicates_then_has_nothing_to_do(tmp_path, monkeypatch):
    fake_trace(monkeypatch)
    repo, cache = repo_with_puzzle(tmp_path)
    agents = agents_for(tmp_path)
    ss = drive(repo, cache, tmp_path, agents)
    d = repo / "puzzles" / "p1"
    # 1: two readers listed, the drive stops before settle; 2: collected, settled, an adjudicator listed; 3: collected
    assert [[t["kind"] for t in s["ready"]] for s in ss] == [["read", "read"], ["adjudicate"], []]
    assert ss[0]["stages"] == ["read"] and all(s["exceptions"] == [] for s in ss)
    assert ss[1]["model_tasks"]["read"]["run"] == 2 and ss[2]["model_tasks"]["adjudicate"]["run"] == 1
    assert not Path(ss[0]["ready_file"]).parent.joinpath("test-2000-ready.json").exists()   # gone once nothing is listed
    # the readers' prompt is the 1985 run's, word for word; the folder name says nothing of the puzzle
    assert all("p1" not in t for t, _ in agents.calls[:2])
    p = F.load(d, "puzzle.json")
    assert p["state"] == "settled" and p["decision"]["decision"] == "ship"
    assert p["decision"]["settled_by_model"] == ["clue:A3"]
    # every model task's usage by kind and dollars, from its subagent's transcript (each model call once)
    r1 = F.load(d, "readings/1.json")
    assert r1["usage"] == USAGE and r1["tokens"] == 1746 and r1["dollars"] == DOLLARS and r1["seconds"] == 18.0
    assert "agent-" in r1["dollars_from"] and r1["model"] == "claude-opus-5-5"
    adj = F.load(d, "compare.json")["adjudication"]
    assert adj["dollars"] == DOLLARS and adj["usage"]["cache_read"] == 1500
    assert formats.check_puzzle_folder(d) == []
    # the results page takes the measured dollars, not the blend
    row = RS.puzzle_row(d)
    assert row["model"]["dollars"] == round(3 * DOLLARS, 4) and row["model"]["measured"] == 3
    # the driver's own cost rows (one per drive that collected): no model, no dollars
    cost = RS.cost_rows(repo, "test-2000")
    assert len(cost) == 2 and all(c["dollars"] == "0" and c["tokens"] == "0" and "no model" in c["by"] for c in cost)
    # again: everything is on disk, so nothing is listed and nothing changes
    before = (d / "puzzle.json").read_text(encoding="utf-8")
    s2 = drive(repo, cache, tmp_path, agents)
    assert len(agents.calls) == 3 and s2[-1]["model_tasks"] == {} and s2[-1]["exceptions"] == [] and len(s2) == 1
    assert (d / "puzzle.json").read_text(encoding="utf-8") == before
    assert len(RS.cost_rows(repo, "test-2000")) == 2   # a drive that collected nothing adds no row


def test_a_task_whose_collect_failed_is_collected_next_time_not_listed_again(tmp_path, monkeypatch):
    fake_trace(monkeypatch)
    repo, cache = repo_with_puzzle(tmp_path)
    agents = agents_for(tmp_path)
    from blitz.run import read as RD
    real = RD.collect

    def broken(*a, **k):
        raise RuntimeError("disk full")

    monkeypatch.setattr(RD, "collect", broken)
    ss = drive(repo, cache, tmp_path, agents, stages=("read",))
    assert len(agents.calls) == 2 and len(ss[-1]["exceptions"]) == 2 and "collect refused" in ss[-1]["exceptions"][0]
    monkeypatch.setattr(RD, "collect", real)
    ss = drive(repo, cache, tmp_path, agents, stages=("read",))
    assert len(agents.calls) == 2 and ss[-1]["exceptions"] == [] and ss[-1]["ready"] == []
    assert F.readings(repo / "puzzles" / "p1") == [1, 2] and F.load(repo / "puzzles" / "p1", "puzzle.json")["state"] == "read"
    assert F.load(repo / "puzzles" / "p1", "readings/1.json")["dollars"] == DOLLARS


def test_an_unfinished_task_is_listed_again_with_its_partial_answer_set_aside_and_both_attempts_count(tmp_path, monkeypatch):
    fake_trace(monkeypatch)
    repo, cache = repo_with_puzzle(tmp_path)
    lazy = FakeAgents(tmp_path / "claude-projects", write=False)
    s = drive(repo, cache, tmp_path, None, stages=("read",))[-1]
    lazy(json.loads(Path(s["ready_file"]).read_text(encoding="utf-8"))["tasks"])   # the subagents wrote nothing
    first = Path(s["ready"][0]["task"])
    (first / "doubts.tsv").write_text("partial", encoding="utf-8")   # and one left a partial answer
    s = drive(repo, cache, tmp_path, None, stages=("read",))[-1]
    assert len(s["ready"]) == 2 and first.name in {Path(t["task"]).name for t in s["ready"]}
    assert (first / "attempts" / "0" / "doubts.tsv").read_text(encoding="utf-8") == "partial" and not (first / "doubts.tsv").exists()
    agents = FakeAgents(tmp_path / "claude-projects")
    agents.calls = list(lazy.calls)   # transcript names go on from the lazy ones
    agents(json.loads(Path(s["ready_file"]).read_text(encoding="utf-8"))["tasks"])
    s = drive(repo, cache, tmp_path, None, stages=("read",))[-1]
    r1 = F.load(repo / "puzzles" / "p1", "readings/1.json")
    assert r1["tokens"] == 2 * 1746 and r1["dollars"] == round(2 * DOLLARS, 4)   # both subagents' use counts


def test_a_task_with_no_transcript_is_collected_unmeasured_and_said(tmp_path, monkeypatch):
    fake_trace(monkeypatch)
    repo, cache = repo_with_puzzle(tmp_path)
    agents = FakeAgents(tmp_path / "elsewhere")   # transcripts the drive does not look in
    ss = drive(repo, cache, tmp_path, agents, stages=("read",))
    assert len(ss[-1]["exceptions"]) == 2 and "its cost is not recorded" in ss[-1]["exceptions"][0]
    r1 = F.load(repo / "puzzles" / "p1", "readings/1.json")
    assert r1["tokens"] is None and "dollars" not in r1 and ss[-1]["unmeasured"] == 2


def test_measure_counts_each_model_call_once_and_prices_hour_long_cache_writes(tmp_path):
    f = tmp_path / "p" / "s" / "subagents" / "agent-1.jsonl"
    u = {**CALL2, "cache_creation_input_tokens": 1000, "cache_creation": {"ephemeral_1h_input_tokens": 400}}
    transcript(f, "Your task folder is X.", calls=(("a", CALL1), ("a", CALL1), ("b", u)))
    r = D.measure([f])
    assert r.usage == {"input": 6, "output": 40, "cache_read": 1500, "cache_write": 1200} and r.seconds == 18.0
    assert round(r.dollars, 6) == round((6 * 4 + 40 * 20 + 1500 * 0.2 + 800 * 5 + 400 * 8) / 1e6, 6)


def test_find_transcripts_matches_its_own_task_folder_only_and_only_since_it_was_listed(tmp_path):
    root = tmp_path / "projects"
    task = tmp_path / "runs" / "read" / "b" / "ab12"
    transcript(root / "p" / "s" / "subagents" / "agent-1.jsonl", f"Your task folder is {task}. Read READ.md")
    transcript(root / "p" / "s" / "subagents" / "agent-2.jsonl", f"Your task folder is {task}0. Read READ.md")
    transcript(root / "p" / "s2" / "subagents" / "agent-3.jsonl", f"Your task folder is {task.as_posix()}. Read")
    assert [f.name for f in D.find_transcripts(task, root, 0)] == ["agent-1.jsonl", "agent-3.jsonl"]
    assert D.find_transcripts(task, root, time.time() + 60) == []


def test_batch_stage_adds_the_issues_in_scope_puzzles_once(tmp_path):
    repo, cache = repo_with_puzzle(tmp_path)
    F.save(repo / "issues" / "2000-01-01", "count.json", {"puzzles": [{"pid": "p1", "in_scope": True},
                                                                       {"pid": "p2", "in_scope": False}]})
    drive(repo, cache, tmp_path, stages=("batch",))
    drive(repo, cache, tmp_path, stages=("batch",))
    assert RS.batches(repo)["test-2000"] == ["p1"]


def test_map_stage_skips_an_issue_mapped_from_its_current_pages(tmp_path):
    repo, cache = repo_with_puzzle(tmp_path)
    idir = repo / "issues" / "2000-01-01"
    F.save(idir, "pages.json", {"pages": []})
    F.save(idir, "map.json", {"inputs": {"pages.json": F.text_sha(idir / "pages.json")}})
    F.save(idir, "count.json", {"puzzles": []})
    s = drive(repo, cache, tmp_path, stages=("map",))[-1]
    assert s["ready"] == [] and s["exceptions"] == []
    # pages.json changed and no task made from it: an exception, not a listing
    F.save(idir, "pages.json", {"pages": [], "changed": 1})
    s = drive(repo, cache, tmp_path, stages=("map",))[-1]
    assert s["ready"] == [] and "not made from the current pages.json" in s["exceptions"][0]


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
    s = D.Drive(o, blitz=blitz, sleep=lambda s: None).run()
    scans = [a for a in seen if a[:2] == ["harvest", "scan"]]
    assert len(scans) == 2 and "--force" in scans[1] and s["exceptions"] == []
    assert [a[1] for a in seen[2:]] == ["pages", "map-task"]

    def still_failing(args):
        if args[:2] == ["harvest", "scan"]:
            F.save(pages, "scanA.json", {"failed": [{"leaf": 53, "error": "timed out"}]})
        return 0

    s = D.Drive(o, blitz=still_failing, sleep=lambda s: None).run()
    assert s["exceptions"] == ["scan 2000-01-01: leaves [53] could not be fetched; the issue goes on without them"]


def test_a_refused_ship_is_an_exception(tmp_path):
    repo, cache = repo_with_puzzle(tmp_path)
    p = F.load(repo / "puzzles" / "p1", "puzzle.json")
    F.save(repo / "puzzles" / "p1", "puzzle.json", {**p, "state": "settled"})
    o = D.Options(repo=repo, issues=["2000-01-01"], batch="test-2000", run_root=tmp_path / "runs", stages=("ship",), cache=cache)
    drv = D.Drive(o, sleep=lambda s: None)

    def blitz(args):
        drv.out = ["p1: not shipped: games2000-01-01b shipped from another folder (p0)", "1 refused, 0 shipped"]
        return 0

    drv.blitz = blitz
    s = drv.run()
    assert s["exceptions"] == ["ship p1: not shipped: games2000-01-01b shipped from another folder (p0)"]
    assert RS.cost_rows(repo, "test-2000") == []   # nothing ran, nothing shipped: no cost row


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
    D.Drive(o, blitz=lambda a: seen.append(a) or 0, sleep=lambda s: None).run()
    assert seen == []   # named to harvest pages or pair, a shipped issue would be rewritten (blitz#162's guard bypassed)


def test_a_waiting_copy_of_a_shipped_puzzle_is_an_exception(tmp_path):
    repo, cache = repo_with_puzzle(tmp_path)
    p = F.load(repo / "puzzles" / "p1", "puzzle.json")
    F.save(repo / "puzzles" / "p1", "puzzle.json", {**p, "state": "shipped", "title_printed": "His and Hers"})
    (repo / "puzzles" / "p2").mkdir()
    F.save(repo / "puzzles" / "p2", "puzzle.json", {**p, "id": "p2", "state": "waiting", "title_printed": "His  and hers"})
    s = drive(repo, cache, tmp_path, stages=())[-1]
    assert len(s["exceptions"]) == 1 and s["exceptions"][0].startswith("copy? p2 waits") and "p1" in s["exceptions"][0]


def test_an_issue_with_no_scans_stops_the_drive_before_any_model_runs(tmp_path):
    repo, cache = repo_with_puzzle(tmp_path)
    seen = []
    o = D.Options(repo=repo, issues=["2000-01-01"], batch="test-2000", run_root=tmp_path / "runs", stages=("harvest", "map"), cache=cache)
    s = D.Drive(o, blitz=lambda a: seen.append(a) or 0, sleep=lambda s: None).run()
    assert seen == [] and s["ready"] == [] and s["stages"] == []
    assert "no scans in sources.tsv for 2000-01-01" in s["exceptions"][0]


def test_a_map_shown_other_pages_than_a_task_shows_now_is_mapped_again(tmp_path):
    repo, cache = repo_with_puzzle(tmp_path)
    idir = repo / "issues" / "2000-01-01"
    F.save(idir, "pages.json", {"pages": []})
    sha = F.text_sha(idir / "pages.json")
    F.save(idir, "map.json", {"inputs": {"pages.json": sha}, "shown": {"s0-L047": {}, "s0-L048": {}}})
    F.save(idir, "count.json", {"puzzles": []})
    task = tmp_path / "runs" / "harvest" / "test" / "map" / "2000-01-01"
    F.save(task, "task.json", {"pages_json": sha, "shown": {"s0-L047": {}, "s0-L048": {}}})
    s = drive(repo, cache, tmp_path, stages=("map",))[-1]
    assert s["ready"] == []   # shown the same pages: it stands
    F.save(task, "task.json", {"pages_json": sha, "shown": {"s0-L046": {}, "s0-L047": {}, "s0-L048": {}}})
    s = drive(repo, cache, tmp_path, stages=("map",))[-1]
    assert [(t["kind"], t["id"]) for t in s["ready"]] == [("map", "2000-01-01")]
    listed = json.loads(Path(s["ready_file"]).read_text(encoding="utf-8"))["tasks"][0]
    assert f"Your task folder is {task}." in listed["prompt"] and (task / D.TASK_FILE).exists()


def test_readings_made_from_other_pages_are_read_again_in_their_place(tmp_path, monkeypatch):
    """A puzzle located again with another page (its map now shows the page its clues run onto) is read again: two
    new readings take the old ones' places, and it is decided on them."""
    fake_trace(monkeypatch)
    repo, cache = repo_with_puzzle(tmp_path)
    agents = agents_for(tmp_path)
    drive(repo, cache, tmp_path, agents)
    d = repo / "puzzles" / "p1"
    Image.new("RGB", (300, 300), "white").save(cache / "s" / "leaf0002.jpg")
    p = F.load(d, "puzzle.json")
    p["pages"].append({"source": "ia:s", "scan": "s", "leaf": 2, "role": "clues", "area": None, "how": "test"})
    p["state"] = "located"
    F.save(d, "puzzle.json", p)
    ss = drive(repo, cache, tmp_path, agents, stages=("read", "settle"))
    assert ss[-1]["model_tasks"]["read"]["run"] == 2 and ss[-1]["exceptions"] == []
    assert [F.load(d, f"readings/{n}.json").get("supersedes") for n in (3, 4)] == [1, 2]
    assert F.voting(d) == [3, 4] and "leaf0002" in F.load(d, "readings/3.json")["pages"]
    assert F.load(d, "puzzle.json")["state"] == "settled"
    ss = drive(repo, cache, tmp_path, agents, stages=("read", "settle"))
    assert len(ss) == 1 and ss[0]["model_tasks"] == {}   # read again once
    # located again from the same pages: no reading, decided again on the two that vote
    p = F.load(d, "puzzle.json")
    p["state"] = "located"
    F.save(d, "puzzle.json", p)
    ss = drive(repo, cache, tmp_path, agents, stages=("read", "settle"))
    assert ss[-1]["model_tasks"] == {} and ss[-1]["ready"] == [] and F.load(d, "puzzle.json")["state"] == "settled" and F.voting(d) == [3, 4]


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
    dr = D.Drive(o, blitz=lambda a: seen.append(a) or 0, sleep=lambda s: None)
    dr.run()
    assert seen == []   # shipped, paired, not counted again: left as it is
    dr = D.Drive(o, blitz=lambda a: seen.append(a) or 0, sleep=lambda s: None)
    dr.counted.add("2000-01-01")
    dr.pair()
    assert seen and seen[0][:2] == ["harvest", "pair"] and seen[0][seen[0].index("--issues") + 1] == "2000-01-01"


def test_a_model_with_no_price_is_unmeasured_and_synthetic_lines_are_skipped(tmp_path):
    f = tmp_path / "p" / "s" / "subagents" / "agent-1.jsonl"
    transcript(f, "Your task folder is X.", calls=(("a", CALL1),))
    lines = f.read_text(encoding="utf-8").splitlines()
    extra = [{"type": "assistant", "timestamp": "2026-12-11T10:00:30Z",
              "message": {"id": "b", "model": "claude-fable-5-2", "usage": CALL2}},
             {"type": "assistant", "timestamp": "2026-12-11T10:00:31Z",
              "message": {"id": "c", "model": "<synthetic>", "usage": {"input_tokens": 999, "output_tokens": 0}}}]
    f.write_text("\n".join(lines + [json.dumps(x) for x in extra]) + "\n", encoding="utf-8")
    r = D.measure([f])
    assert r.measured and r.models == ["claude-opus-5-5", "claude-fable-5-2"] and r.usage["input"] == 6   # no 999
    assert round(r.dollars, 6) == round((5 * 4 + 30 * 20 + 1000 * 0.2 + 200 * 5 + 1 * 8 + 10 * 40 + 500 * 0.2) / 1e6, 6)
    lines = f.read_text(encoding="utf-8").splitlines()
    f.write_text("\n".join(lines + [json.dumps({"type": "assistant", "message": {"id": "d", "model": "claude-haiku-9",
                                                                                  "usage": CALL2}})]) + "\n", encoding="utf-8")
    r = D.measure([f])
    assert not r.measured and r.unpriced == ["claude-haiku-9"] and r.tokens is not None
    c = r.cost()
    assert "dollars" not in c and "not priced" in c["dollars_from"] and "claude-haiku-9" in c["models"]


def test_an_adjudication_prepared_again_never_collects_the_old_answers(tmp_path, monkeypatch):
    fake_trace(monkeypatch)
    repo, cache = repo_with_puzzle(tmp_path)
    agents = agents_for(tmp_path)
    drive(repo, cache, tmp_path, agents)
    d = repo / "puzzles" / "p1"
    task = tmp_path / "runs" / "adjudicate" / "test-2000" / "p1"
    assert (task / "answers.tsv").exists()
    # the puzzle is adjudicated again (its value open again): the old answers are set aside, the task is listed anew
    c = F.load(d, "compare.json")
    c.pop("adjudication")
    for x in c["differ"]:
        x.pop("settled", None)
        x.pop("route", None)
    F.save(d, "compare.json", c)
    p = F.load(d, "puzzle.json")
    p["state"] = "waiting"
    F.save(d, "puzzle.json", p)
    s = drive(repo, cache, tmp_path, None, stages=("adjudicate",))[-1]
    assert [t["kind"] for t in s["ready"]] == ["adjudicate"] and not (task / "answers.tsv").exists()
    assert len(list((task / "previous").glob("*/answers.tsv"))) == 1 and len(agents.calls) == 3


def test_reader_models_are_listed_per_reading_and_recorded_from_the_transcript(tmp_path, monkeypatch):
    """--reader-model A B lists reading 1 for A and reading 2 for B (a mixed pair); left out, every task is listed for
    MODEL, as before. Each reading's record names the model its transcript shows; a subagent that ran on another model
    than its listing is collected and said as an exception. A re-read runs on the model of the reading it replaces."""
    fake_trace(monkeypatch)
    assert D.Options(repo=tmp_path, issues=[], batch="b", run_root=tmp_path).reader(2) == D.MODEL
    assert D.reader_models(None) is None and D.reader_models(["claude-haiku-5-5"]) == ("claude-haiku-5-5",) * 2
    repo, cache = repo_with_puzzle(tmp_path)
    agents = agents_for(tmp_path)
    mixed = ("claude-opus-5-5", "claude-haiku-5-5")
    ss = drive(repo, cache, tmp_path, agents, stages=("read", "settle"), reader_models=mixed)
    d = repo / "puzzles" / "p1"
    rows = {r.split("\t")[2]: int(r.split("\t")[1]) for r in
            (tmp_path / "runs" / "read" / "test-2000-tasks.tsv").read_text(encoding="utf-8").splitlines()}
    assert sorted((rows[name], m) for name, m in agents.models) == [(1, "claude-opus-5-5"), (2, "claude-haiku-5-5")]
    assert [F.load(d, f"readings/{n}.json")["model"] for n in (1, 2)] == list(mixed)
    assert all(s["exceptions"] == [] for s in ss)
    # Haiku is priced (under 100K tokens a call: its short rates)
    assert F.load(d, "readings/2.json")["dollars"] == round((6 * 0.1 + 40 * 0.5 + 1500 * 0.01 + 200 * 0.125) / 1e6, 4)
    # only reading 2 made from other pages: its re-read (reading 3) takes its place, and so Haiku
    from blitz.run import read as RD
    monkeypatch.setattr(RD, "stale", lambda d, cache=None: [2])
    p = F.load(d, "puzzle.json")
    p["state"] = "located"
    F.save(d, "puzzle.json", p)
    agents.run_on = {"claude-haiku-5-5": "claude-sonnet-5-5"}   # the session slips: runs it on Sonnet
    ss = drive(repo, cache, tmp_path, agents, stages=("read", "settle"), reader_models=mixed)
    assert agents.models[-1][1] == "claude-haiku-5-5" and F.voting(d) == [1, 3]
    assert F.load(d, "readings/3.json")["model"] == "claude-sonnet-5-5"
    assert any("listed for claude-haiku-5-5, but its subagent ran on claude-sonnet-5-5" in e for e in ss[-1]["exceptions"])


def test_haiku_calls_over_100k_prompt_tokens_are_priced_at_its_long_rates(tmp_path):
    f = tmp_path / "p" / "s" / "subagents" / "agent-1.jsonl"
    big = {"input_tokens": 10, "output_tokens": 100, "cache_read_input_tokens": 120_000, "cache_creation_input_tokens": 0}
    transcript(f, "Your task folder is X.", calls=(("a", CALL1), ("b", big)), model="claude-haiku-5-5")
    r = D.measure([f])
    assert round(r.dollars, 8) == round((5 * 0.1 + 30 * 0.5 + 1000 * 0.01 + 200 * 0.125
                                         + 10 * 0.5 + 100 * 2.5 + 120_000 * 0.05) / 1e6, 8)


def test_a_task_whose_subagent_is_still_working_is_neither_collected_nor_listed_again(tmp_path, monkeypatch):
    """A reader writes out.xd before its self-check: a drive run while its subagent still works must not collect it (a
    partial reading, an undercounted cost) nor, before it has written anything, list it again (two subagents on one
    task). It is collected once the transcript ends: Claude Code's meta file says finished, or its last call ends its
    turn."""
    fake_trace(monkeypatch)
    repo, cache = repo_with_puzzle(tmp_path)
    ss = drive(repo, cache, tmp_path, None, stages=("read", "settle"))
    tasks = json.loads(Path(ss[0]["ready_file"]).read_text(encoding="utf-8"))["tasks"]
    root = tmp_path / "claude-projects" / "proj" / "sess" / "subagents"
    # reading 1's subagent has written out.xd and is still at work; reading 2's has written nothing yet
    for k, t in enumerate(tasks, 1):
        transcript(root / f"agent-{k}.jsonl", t["prompt"], ended=False)
    t1 = Path(tasks[0]["task"])
    (t1 / "out.xd").write_text(HEAD + GRID + CLUES, encoding="utf-8")
    (t1 / "doubts.tsv").write_text("\t".join(F.DOUBT_COLUMNS) + "\n", encoding="utf-8")
    s = drive(repo, cache, tmp_path, None, stages=("read", "settle"))[-1]
    d = repo / "puzzles" / "p1"
    assert s["ready"] == [] and [r["id"] for r in s["running"]] == ["p1 reading 1", "p1 reading 2"]
    assert F.readings(d) == [] and (t1 / "out.xd").exists() and s["stages"] == ["read"]   # nothing collected or set aside
    # reading 1's subagent finishes (Claude Code's meta file); reading 2's last call ends its turn, its files written
    (root / "agent-1.meta.json").write_text(json.dumps({"finished": True}), encoding="utf-8")
    transcript(root / "agent-2.jsonl", tasks[1]["prompt"])
    t2 = Path(tasks[1]["task"])
    (t2 / "out.xd").write_text(HEAD + GRID + CLUES, encoding="utf-8")
    (t2 / "doubts.tsv").write_text("\t".join(F.DOUBT_COLUMNS) + "\n", encoding="utf-8")
    s = drive(repo, cache, tmp_path, None, stages=("read", "settle"))[-1]
    assert s["running"] == [] and s["model_tasks"]["read"]["run"] == 2 and F.readings(d) == [1, 2]
    assert D.ended(root / "agent-1.jsonl") and D.ended(root / "agent-2.jsonl")


def test_a_subagent_that_stopped_without_finishing_is_abandoned_and_its_task_listed_again(tmp_path, monkeypatch):
    """A subagent that never ends (stopped, crashed, out of usage) would keep its task running forever. Once its
    transcript has not grown for ABANDONED_AFTER, the task is listed again with an exception, what it left set aside,
    and on the model this listing names (the task file follows). A second subagent's finished transcript beside the
    dead one lets the task be collected, both counted."""
    import os
    fake_trace(monkeypatch)
    repo, cache = repo_with_puzzle(tmp_path)
    ss = drive(repo, cache, tmp_path, None, stages=("read", "settle"))
    tasks = json.loads(Path(ss[0]["ready_file"]).read_text(encoding="utf-8"))["tasks"]
    root = tmp_path / "claude-projects" / "proj" / "sess" / "subagents"
    t1, t2 = (Path(t["task"]) for t in tasks)
    # reading 1's subagent wrote out.xd, then stopped before its self-check ended its turn; reading 2's finished
    transcript(root / "agent-1.jsonl", tasks[0]["prompt"], ended=False)
    (t1 / "out.xd").write_text(HEAD + GRID + CLUES, encoding="utf-8")
    (t1 / "doubts.tsv").write_text("\t".join(F.DOUBT_COLUMNS) + "\n", encoding="utf-8")
    transcript(root / "agent-2.jsonl", tasks[1]["prompt"])
    for o, text in (("out.xd", HEAD + GRID + CLUES), ("doubts.tsv", "\t".join(F.DOUBT_COLUMNS) + "\n"), ("notes.md", "3x3\n")):
        (t2 / o).write_text(text, encoding="utf-8")
    # within ABANDONED_AFTER it is still working
    s = drive(repo, cache, tmp_path, None, stages=("read", "settle"))[-1]
    assert [r["id"] for r in s["running"]] == ["p1 reading 1"] and s["ready"] == []
    old = time.time() - D.ABANDONED_AFTER - 60   # listed, and last written to, over ABANDONED_AFTER ago
    rec = json.loads((t1 / D.TASK_FILE).read_text(encoding="utf-8"))
    (t1 / D.TASK_FILE).write_text(json.dumps({**rec, "listed_ts": old - 60}), encoding="utf-8")
    os.utime(root / "agent-1.jsonl", (old, old))
    assert D.abandoned(root / "agent-1.jsonl") and not D.abandoned(root / "agent-2.jsonl")
    sonnet = ("claude-sonnet-5-5", "claude-opus-5-5")   # the run's readers changed meanwhile
    s = drive(repo, cache, tmp_path, None, stages=("read", "settle"), reader_models=sonnet)[-1]
    listed = json.loads(Path(s["ready_file"]).read_text(encoding="utf-8"))["tasks"]
    assert s["running"] == [] and [(t["id"], t["model"]) for t in listed] == [("p1 reading 1", "claude-sonnet-5-5")]
    assert any("p1 reading 1: its subagent stopped without finishing (agent-1.jsonl" in e for e in s["exceptions"])
    assert not (t1 / "out.xd").exists() and (t1 / "attempts" / "0" / "out.xd").exists()   # set aside, not collected
    assert json.loads((t1 / D.TASK_FILE).read_text(encoding="utf-8"))["model"] == "claude-sonnet-5-5"
    d = repo / "puzzles" / "p1"
    assert F.readings(d) == [2]
    # a second subagent, beside the dead one, finishes on the model listed: collected, both transcripts counted
    transcript(root / "agent-3.jsonl", listed[0]["prompt"], model="claude-sonnet-5-5")
    for o, text in (("out.xd", HEAD + GRID + CLUES), ("doubts.tsv", "\t".join(F.DOUBT_COLUMNS) + "\n"), ("notes.md", "3x3\n")):
        (t1 / o).write_text(text, encoding="utf-8")
    s = drive(repo, cache, tmp_path, None, stages=("read", "settle"), reader_models=sonnet)[-1]
    assert s["running"] == [] and s["ready"] == [] and F.readings(d) == [1, 2]
    r1 = F.load(d, "readings/1.json")
    assert r1["usage"] == {k: 2 * v for k, v in USAGE.items()} and set(r1["models"]) == {"claude-opus-5-5", "claude-sonnet-5-5"}
    assert not any("listed for" in e for e in s["exceptions"])


def test_reader_model_names_must_have_a_price():
    import pytest
    with pytest.raises(SystemExit, match="claude-sonet-5-5 has no list price"):
        D.reader_models(["claude-opus-5-5", "claude-sonet-5-5"])


def test_a_pin_since_the_pairing_sends_its_issue_to_pair(tmp_path):
    """A pin written after an issue was paired reaches it through the drive, as through `blitz harvest pair` (games #90:
    it took only by hand). Only an issue a pin bears on: one it names, or whose pairing holds a pin taken out since."""
    repo, cache = repo_with_puzzle(tmp_path)
    for i in ("2000-01-01", "2000-01-08"):
        F.save(repo / "issues" / i, "pairing.json", {"issue": i, "pins": "none", "puzzles": []})
    pins = repo / "rules" / "pins.tsv"
    pins.write_text("issue\tleaf\tkey_issue\tkey_scan\tkey_leaf\tkey_box\tby\tnote\n"
                    "2000-01-01\t1\t2000-01-02\ts\t2\t[1,2,3,4]\towner\tthe next day's key\n", encoding="utf-8")

    def pair_calls():
        seen = []
        o = D.Options(repo=repo, issues=["2000-01-01", "2000-01-08"], batch="test-2000", run_root=tmp_path / "runs",
                      stages=("pair",), cache=cache)
        D.Drive(o, blitz=lambda a: seen.append(a) or 0, sleep=lambda s: None).run()
        return [a[a.index("--issues") + 1:a.index("--cache")] for a in seen if a[:2] == ["harvest", "pair"]]
    assert pair_calls() == [["2000-01-01"]]   # 01-08: no pin bears on it
    F.save(repo / "issues" / "2000-01-01", "pairing.json", {"issue": "2000-01-01", "pins": F.text_sha(pins), "puzzles": []})
    assert pair_calls() == []   # paired from these pins: nothing to do
    F.save(repo / "issues" / "2000-01-08", "pairing.json", {"issue": "2000-01-08", "pins": "an older hash",
                                                             "puzzles": [{"pid": "q", "decision": "pinned"}]})
    assert pair_calls() == [["2000-01-08"]]   # a pin taken out since its pairing


def test_settle_traces_with_the_store_beside_the_drives_cache(tmp_path, monkeypatch):
    # the Tribune first look (2026-12-14): settle's trace took a fixed ~/Projects/xword-ocr/.cache/artifacts whatever
    # --cache said, while xword-ocr keeps the harvest stages' artifacts beside the cache it was given
    from blitz.run import trace
    fake_trace(monkeypatch)
    faked, seen = trace.run, []

    def run(d, records, store, cache, xo=None, tool=None):
        seen.append((Path(store), Path(cache)))
        return faked(d, records, store, cache, xo, tool)

    monkeypatch.setattr(trace, "run", run)
    repo, cache = repo_with_puzzle(tmp_path)
    ss = drive(repo, cache, tmp_path, agents_for(tmp_path), stages=("read", "settle"))
    assert all(s["exceptions"] == [] for s in ss) and seen
    assert set(seen) == {(cache.parent / "artifacts", cache)}
    # the default --cache keeps the store it always had
    o = D.Options(repo=repo, issues=[], batch="b", run_root=tmp_path)
    assert D.Drive(o).store() == Path.home() / "Projects" / "xword-ocr" / ".cache" / "artifacts"
    # and from the command line: --store, else beside --cache (as blitz puzzle's)
    import argparse
    p = argparse.ArgumentParser()
    D.add_parser(p.add_subparsers(), lambda a: None)
    got = []
    done = type("Done", (), {"run": lambda self: {"exceptions": []}})
    monkeypatch.setattr(D, "Drive", lambda o: (got.append(o), done())[1])
    base = ["drive", str(repo), "--issues", "2000-01-01", "--batch", "b", "--run-root", str(tmp_path / "runs"), "--cache", str(cache)]
    D.main(p.parse_args(base))
    D.main(p.parse_args(base + ["--store", str(tmp_path / "given")]))
    assert [o.store for o in got] == [None, tmp_path / "given"]
    assert [trace.store_for(o.cache, o.store) for o in got] == [cache.parent / "artifacts", tmp_path / "given"]
