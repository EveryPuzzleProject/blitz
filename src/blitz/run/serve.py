"""The puzzle page and the call (src/blitz/puzzle.html, design/rethink.md section 4) over puzzle folders.

- `files(...)`: the files the page reads, in the layout it reads them from: `index.json` (the puzzles, their
  state and why, as decide recorded them), `<pid>/<file>` (the folder's files, as they are), and
  `scans/<scan>/leafNNNN.jpg` with `leafNNNN.json` (the page image and its full-scan size: boxes are in
  full-scan pixels, so a smaller copy is drawn to scale). `bundle` writes them to a folder, for R2.
- `serve`: a local, auto-reloading server: the page (read from src/blitz/puzzle.html on every request), the
  files straight from the puzzle folders and the page-image cache, and `/api/calls`, a local file standing in
  for the site's `calls` table (site/schema-9-calls.sql). Nothing here writes to a puzzle folder: calls reach
  calls.jsonl only through `blitz puzzle take-calls`.
"""
from __future__ import annotations

import json
import mimetypes
import re
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from . import folder as F

PAGE = Path(__file__).resolve().parents[1] / "puzzle.html"
FOLDER_FILES = re.compile(r"(puzzle\.json|audit\.json|compare\.json|checks\.json|trace\.json|calls\.jsonl|transcription\.xd|"
                          r"readings/\d+\.(xd|doubts\.tsv|json))")
LEAF = re.compile(r"scans/([\w.-]+)/leaf(\d{4})\.(jpg|json)")


def puzzle_dirs(roots: list[Path]) -> dict[str, Path]:
    """{pid: folder} for each puzzle folder named, or under a `puzzles/` folder named."""
    out = {}
    for r in map(Path, roots):
        for d in ([r] if (r / "puzzle.json").exists() else sorted(x for x in r.iterdir() if (x / "puzzle.json").exists())):
            out[d.name] = d
    return out


def index(dirs: dict[str, Path]) -> dict:
    """The list of puzzles the page opens with: what puzzle.json and transcription.xd record, nothing worked out."""
    rows = []
    for pid, d in sorted(dirs.items()):
        t = d / "transcription.xd"
        have = {f.relative_to(d).as_posix() for f in d.rglob("*") if f.is_file()}
        rows.append(row(pid, F.load(d, "puzzle.json") or {}, t.read_text(encoding="utf-8") if t.exists() else None, have))
    return {"format": "puzzle-index/1", "made": F.now(), "puzzles": rows}


INDEX_FILES = ("puzzle.json", "compare.json", "checks.json", "trace.json", "calls.jsonl", "transcription.xd", "audit.json")


def row(pid: str, p: dict, transcription: str | None, have: set[str]) -> dict:
    """One puzzle's index entry from its puzzle.json, its transcription's text and the names of its files (a folder's,
    or the bucket's copy of it: run/upload.py)."""
    dec = p.get("decision") or {}
    title = F.parse_xd(transcription)["headers"].get("Title", "") if transcription is not None else ""
    return {"id": pid, "publication": p.get("publication"), "issue": p.get("issue"), "title": title,
            "state": p.get("state"), "decision": dec.get("decision"), "grade": dec.get("grade"),
            "waits": dec.get("waits") or [], "held": dec.get("held") or [],
            "pages": [{"scan": pg["scan"], "leaf": pg["leaf"], "role": pg["role"], "area": pg.get("area")} for pg in p.get("pages") or []],
            "files": [f for f in INDEX_FILES if f in have] + sorted(f for f in have if f.startswith("readings/") and f.count("/") == 1)}


def leaf_info(cache: Path, scan: str, leaf: int) -> dict | None:
    from PIL import Image
    f = Path(cache) / scan / f"leaf{leaf:04d}.jpg"
    if not f.exists():
        return None
    with Image.open(f) as im:
        return {"scan": scan, "leaf": leaf, "width": im.width, "height": im.height}


def bundle(dirs: dict[str, Path], cache: Path, root: Path, harvest: list[Path] = (), width: int = 2400) -> dict:
    """The pages' files in a folder laid out as the R2 bucket is (upload `root` to the bucket's root):
    - puzzles/: index.json, each folder's files, and each page image the folders name, at most `width` pixels
      wide, with its full-scan size (the puzzle page and the call);
    - results/: each harvest repo's run results (results/<pub>.json, `blitz puzzle results`) and harvest
      results (harvest-<pub>.json, harvest/results.json with its confirmations), and an index.json naming them
      (the results page)."""
    from PIL import Image
    root = Path(root)
    res = write_results(harvest, root / "results") if harvest else None
    out = root / "puzzles"
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.json").write_text(json.dumps(index(dirs), indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    leaves, n = set(), 0
    for pid, d in dirs.items():
        for f in d.rglob("*"):
            rel = f.relative_to(d).as_posix()
            if f.is_file() and FOLDER_FILES.fullmatch(rel):
                (out / pid / rel).parent.mkdir(parents=True, exist_ok=True)
                (out / pid / rel).write_bytes(f.read_bytes())
                n += 1
        leaves |= {(pg["scan"], pg["leaf"]) for pg in (F.load(d, "puzzle.json") or {}).get("pages") or []}
    missing = []
    for scan, leaf in sorted(leaves):
        info = leaf_info(cache, scan, leaf)
        if info is None:
            missing.append(f"{scan}/leaf{leaf:04d}")
            continue
        (out / "scans" / scan).mkdir(parents=True, exist_ok=True)
        with Image.open(Path(cache) / scan / f"leaf{leaf:04d}.jpg") as im:
            im = im.convert("RGB")
            if im.width > width:
                im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
            im.save(out / "scans" / scan / f"leaf{leaf:04d}.jpg", "JPEG", quality=82, optimize=True)
        (out / "scans" / scan / f"leaf{leaf:04d}.json").write_text(json.dumps(info) + "\n", encoding="utf-8")
    return {"puzzles": len(dirs), "files": n, "pages": len(leaves) - len(missing), "missing": missing, "results": res}


def run_results(repos: list[Path]) -> dict:
    """Each repo's run results (results/<pub>.json), as `blitz puzzle results` recorded them."""
    out = []
    for r in repos:
        for f in sorted((Path(r) / "results").glob("*.json")):
            out.append(json.loads(f.read_text(encoding="utf-8")))
    return {"results": out}


def write_results(repos: list[Path], out: Path) -> dict:
    """The results page's files for R2's `results/` prefix (copies of the records; nothing computed here). A record's
    publication names its file, so one that is not a plain name (a path: "../../x") is refused before anything is
    written."""
    import re
    from ..harvest import views as V
    runs, harvests = run_results(repos)["results"], V.results(list(repos))["results"]
    bad = [str(r.get("publication")) for r in runs + harvests if not re.match(r"^[a-z0-9][a-z0-9_-]*$", str(r.get("publication", "x")))]
    if bad:
        raise ValueError(f"results: a publication id must be a plain name, not {', '.join(map(repr, bad))}")
    out.mkdir(parents=True, exist_ok=True)
    idx = {"run": [], "harvest": []}
    for r in runs:
        name = f"{r['publication']}.json"
        (out / name).write_text(json.dumps(r, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        idx["run"].append(name)
    for r in harvests:
        name = f"harvest-{r.get('publication', 'x')}.json"
        (out / name).write_text(json.dumps(r, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        idx["harvest"].append(name)
    (out / "index.json").write_text(json.dumps(idx, indent=1) + "\n", encoding="utf-8", newline="\n")
    return idx


# ---- the local server ---------------------------------------------------------------------------------------

class LocalCalls:
    """A local file standing in for the site's `calls` table: one row a line, ids counted up, `at` set here."""

    def __init__(self, path: Path):
        self.path, self.lock = Path(path), threading.Lock()

    def rows(self, pid: str | None = None) -> list[dict]:
        if not self.path.exists():
            return []
        rows = [json.loads(ln) for ln in self.path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        return [r for r in rows if pid is None or r.get("pid") == pid]

    def insert(self, row: dict) -> dict:
        keep = ("pid", "value", "choice", "reading", "typed", "correction", "note", "who", "shown", "via")
        with self.lock:
            rows = self.rows()
            r = {"id": max([x.get("id", 0) for x in rows] + [0]) + 1, **{k: row.get(k) for k in keep},
                 "user_id": "local", "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        return r


def stamp(dirs: dict[str, Path], calls: LocalCalls) -> dict:
    """What changed, for the page's auto-reload: the page's own source, and the data it draws."""
    m = lambda f: f.stat().st_mtime if f.exists() else 0
    data = max([m(calls.path)] + [m(f) for d in dirs.values() for f in d.rglob("*") if f.is_file()])
    return {"page": m(PAGE), "data": data}


HTML = Path(__file__).resolve().parents[1]
THUMB = re.compile(r"/files/thumb/([\w.-]+)/leaf(\d{4})\.jpg")
CROP = re.compile(r"/files/crop/([\w.-]+)/leaf(\d{4})\.jpg")


def serve(dirs: dict[str, Path], cache: Path, calls_file: Path, port: int = 8765, harvest: list[Path] = (),
          ready=None) -> None:
    """harvest: publication repos whose count page and harvest results are served too (/review/count/,
    /review/results/; blitz.harvest.views). The count page's marks are the one thing this server writes:
    issues/<issue>/marks.jsonl and issues/<issue>/decisions.jsonl (outs confirmed) in that repo, and
    harvest/decisions.jsonl (truth corrections confirmed), and issues/<issue>/decisions.jsonl again for a repeat a person
    confirmed on the results page: decision files, never a puzzle folder."""
    from ..harvest import views as V

    calls = LocalCalls(calls_file)
    repos = {json.loads((Path(r) / "rules" / "harvest.json").read_text(encoding="utf-8"))["publication"]: Path(r)
             for r in harvest}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code: int, body: bytes, ctype: str = "application/json; charset=utf-8") -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def json(self, obj, code: int = 200) -> None:
            self.send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

        def do_GET(self):
            u = urlparse(self.path)
            path = unquote(u.path)
            if path in ("/", "/review/puzzle"):
                self.send_response(302)
                self.send_header("Location", "/review/puzzle/" + (f"?{u.query}" if u.query else ""))
                self.end_headers()
                return
            if path == "/review/puzzle/":
                return self.send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            if path == "/review/puzzle/xd.js":   # the xd parser the puzzle and results pages share
                return self.send(200, (PAGE.parent / "xd.js").read_bytes(), "text/javascript; charset=utf-8")
            if path in ("/review/count/", "/review/results/"):
                return self.send(200, (HTML / ("count.html" if "count" in path else "results.html")).read_bytes(),
                                 "text/html; charset=utf-8")
            q = parse_qs(u.query)
            if path == "/api/count/issues":
                return self.json({"publications": {pub: V.all_issues(r) for pub, r in repos.items()},
                                  "to_count": {pub: V.count_issues(r) for pub, r in repos.items()}})
            if path == "/api/count/issue":
                pub, issue = (q.get("pub") or [""])[0], (q.get("issue") or [""])[0]
                if pub not in repos or issue not in V.all_issues(repos[pub]):
                    return self.json({"error": "not an issue of the harvest"}, 404)
                return self.json(V.count_data(repos[pub], issue))
            if path == "/api/run-results":
                return self.json(run_results(list(repos.values())))
            if path == "/api/results":
                return self.json(V.results(list(repos.values())))
            m = CROP.fullmatch(path)
            if m:
                try:
                    box = [int(v) for v in (q.get("box") or [""])[0].split(",")]
                    assert len(box) == 4
                except (ValueError, AssertionError):
                    return self.json({"error": "box=x0,y0,x1,y1"}, 400)
                b = V.crop(cache, m.group(1), int(m.group(2)), box)
                return self.send(200, b, "image/jpeg") if b else self.json({"error": "no such page image"}, 404)
            m = THUMB.fullmatch(path)
            if m:
                b = V.thumb(cache, m.group(1), int(m.group(2)))
                return self.send(200, b, "image/jpeg") if b else self.json({"error": "no such page image"}, 404)
            if path == "/api/version":
                return self.json(stamp(dirs, calls))
            if path == "/api/calls":
                return self.json(calls.rows((parse_qs(u.query).get("pid") or [None])[0]))
            if path == "/files/index.json":
                return self.json(index(dirs))
            m = LEAF.fullmatch(path[len("/files/"):]) if path.startswith("/files/") else None
            if m:
                scan, leaf, ext = m.group(1), int(m.group(2)), m.group(3)
                if ext == "json":
                    info = leaf_info(cache, scan, leaf)
                    return self.json(info) if info else self.json({"error": "no such page image"}, 404)
                f = Path(cache) / scan / f"leaf{leaf:04d}.jpg"
                return self.send(200, f.read_bytes(), "image/jpeg") if f.exists() else self.json({"error": "no such page image"}, 404)
            m = re.fullmatch(r"/files/([\w.-]+)/(.+)", path)
            if m and m.group(1) in dirs and FOLDER_FILES.fullmatch(m.group(2)):
                f = dirs[m.group(1)] / m.group(2)
                if f.exists():
                    ctype = mimetypes.guess_type(f.name)[0] or "text/plain"
                    return self.send(200, f.read_bytes(), ctype + "; charset=utf-8" if "json" in ctype or "text" in ctype else ctype)
            return self.json({"error": "not found"}, 404)

        def do_POST(self):
            hp = urlparse(self.path).path
            if hp in ("/api/count/mark", "/api/count/confirm", "/api/results/confirm", "/api/results/confirm-repeat",
                      "/api/results/confirm-part"):
                try:
                    row = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                    pub = row.get("pub")
                    if pub not in repos:
                        raise ValueError("no such publication here")
                    if hp == "/api/count/mark":
                        return self.json(V.add_mark(repos[pub], row.get("issue", ""), row), 201)
                    if hp == "/api/count/confirm":
                        if row.get("issue") not in V.all_issues(repos[pub]):
                            raise ValueError("not an issue of the harvest")
                        return self.json(V.confirm_exclusions(repos[pub], row["issue"], row), 201)
                    if hp == "/api/results/confirm-repeat":
                        return self.json(V.confirm_repeat(repos[pub], row), 201)
                    if hp == "/api/results/confirm-part":
                        return self.json(V.confirm_part(repos[pub], {**row, "source": ""}), 201)
                    return self.json(V.confirm_correction(repos[pub], row), 201)
                except ValueError as e:
                    return self.json({"error": str(e)}, 400)
            if urlparse(self.path).path != "/api/calls":
                return self.json({"error": "not found"}, 404)
            try:
                row = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            except ValueError:
                return self.json({"error": "not JSON"}, 400)
            if row.get("pid") not in dirs or not row.get("value") or not row.get("choice"):
                return self.json({"error": "a call needs pid (a puzzle here), value and choice"}, 400)
            return self.json(calls.insert(row), 201)

    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    port = srv.server_address[1]   # port 0: the one the system gave (the tests: a fixed port is shared with other runs)
    if ready:
        ready(port)
    print(f"http://127.0.0.1:{port}/review/puzzle/  ({len(dirs)} puzzles; calls go to {calls_file})", flush=True)
    if repos:
        print(f"http://127.0.0.1:{port}/review/count/  and  /review/results/  ({', '.join(repos)}; marks go to "
              f"issues/<issue>/marks.jsonl)", flush=True)
    srv.serve_forever()
