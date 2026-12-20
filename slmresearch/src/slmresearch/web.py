"""Small local page: pick settings, run an eval, read the report, open past runs.
Standard library only. Start with: python -m slmresearch serve"""
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from pydantic import ValidationError

from .config import load_config
from .evaluate import SCORERS, eval_and_report
from .jobs import LMStudioClient, load_job
from .runner import report_markdown
from .stage2 import DEFAULT_METHOD, METHODS, Stage2

PAGE = Path(__file__).with_name("page.html")
STAGE2_PAGE = Path(__file__).with_name("stage2.html")
DOCS_PAGE = Path(__file__).with_name("documents.html")
REQ_PAGE = Path(__file__).with_name("requirements.html")
CHAT_PAGE = Path(__file__).with_name("chat.html")
CHAT_MODES = {"facts": "label_clauses", "requirements": "requirements"}
LOOKS_LIKE_PATH = re.compile(r'^(?:[A-Za-z]:[\\/]|\\\\|/|~[\\/]|\.{1,2}[\\/])')
UPLOAD_EXT = {".txt", ".md", ".html", ".htm", ".pdf"}
UPLOAD_MAX = 50 * 1024 * 1024
NAV = Path(__file__).with_name("nav.html")


def with_nav(page, active):
    """The page with the shared sidebar put right after <body>. The page files themselves stay as
    they are, so Stage 1 behaves exactly as before."""
    html = page.read_text(encoding="utf-8")
    nav = NAV.read_text(encoding="utf-8").replace(f'data-page="{active}"', f'data-page="{active}" aria-current="page"')
    return html.replace("<body>", "<body>\n" + nav, 1).encode("utf-8")
def chat_input_kind(raw):
    """What the user typed in the chat box: ("link", url), ("file", Path) or ("text", text).
    A single line that is a link or looks like a path is taken as one; anything else is pasted text.
    A path that does not exist, a folder or an unsupported file type is an error, not text."""
    from .cleaner import SUFFIXES
    from .fetcher import is_url
    s = str(raw or "").strip()
    if not s:
        raise ValueError("empty message")
    one = s.strip('"').strip("'").strip() if "\n" not in s else None
    if one and is_url(one):
        return "link", one
    if one and len(one) < 500 and LOOKS_LIKE_PATH.match(one):
        p = Path(one).expanduser()
        if p.is_dir():
            raise ValueError(f"that is a folder; give one file (or use the Documents page for folders): {one}")
        if not p.is_file():
            raise ValueError(f"file not found: {one}")
        if p.suffix.lower() not in SUFFIXES:
            raise ValueError(f"only .txt, .md, .html or .pdf files: {p.name}")
        return "file", p
    return "text", s


def chat_result(doc, card, report, mode):
    """What one chat reply shows: summary numbers, every kept fact (with entities), the highlighted text,
    and for requirements the per-row chips, key dates, review list and recommendations."""
    from . import cues
    from .vaultgraph import read_note
    text = "".join(x["text"] for x in card.get("segments") or [])
    facts_dir = Path((card.get("vault") or {}).get("path") or ".") / "facts"
    facts = []
    for x in card["facts"]:
        links = x.get("links") or {}
        meta = {}
        if x.get("title") and (facts_dir / f"{x['title']}.md").exists():   # the note's own entities (frontmatter)
            meta = read_note(facts_dir / f"{x['title']}.md")[0] or {}
        entities = list(dict.fromkeys([str(e) for e in meta.get("entities") or []] + list(links.get("entities") or [])))
        f = {"quote": x["quote"], "claim": x["claim"] if x.get("claim") and x["claim"] != x["quote"] else "",
             "label": x.get("label") or "", "note": x.get("title") or "", "status": x.get("status") or "",
             "entities": entities,
             "inferred": [i["name"] for i in x.get("inferred") or []], "start": x.get("start")}
        if mode == "requirements":
            section = cues.section_of(text, x.get("start")) or ""
            f.update(party=x.get("party") or "", section=section,
                     category=x.get("category") or cues.category(x["quote"], section),
                     deadline=cues.deadline(x["quote"]) or "", amount=cues.amount(x["quote"]) or "")
        facts.append(f)
    keep = ("file", "type", "title", "words", "units", "kept", "dropped", "dropped_by_label", "calls", "errors",
            "seconds", "wall_seconds", "claims", "source_url", "final_url", "fetched_at", "source_note")
    return {"doc": {k: doc.get(k) for k in keep}, "facts": facts, "segments": card.get("segments") or [],
            "review": card.get("review") or [], "recommendations": card.get("recommendations") or [],
            "key_dates": [{k: v for k, v in d.items() if k not in ("document", "source_url")}
                          for d in report.get("key_dates") or []],
            "message_id": card.get("id"), "vault": (card.get("vault") or {}).get("path"),
            "report_path": report.get("report_path"),
            "run_folder": str(Path(report["report_path"]).parent) if report.get("report_path") else None}


# Settings the page may change for one eval (everything else comes from config.yaml).
EDITABLE = ["model", "chunk_mode", "chunk_size", "chunk_overlap", "sentences_per_chunk",
            "sentence_overlap", "no_chunking", "votes", "match_threshold"]
RUN_NAME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}(-\d+)?")


class App:
    """Everything the page can ask for, as plain methods (the HTTP handler only routes)."""

    def __init__(self, config_path, client=None):
        self.config_path = config_path
        self.client = client
        self.lock = threading.Lock()  # one eval at a time
        self.stage2 = Stage2(config_path, client)
        self.doc_jobs = {}
        self.chat_jobs = {}
        self.vault_jobs = {}

    # ----- Stage 2 (chat page) -----

    def stage2_state(self, host=None):
        config = self.config()
        host = host or config.host
        try:
            models = (self.client or LMStudioClient(host, timeout=5)).models()
            models_error = ""
        except Exception as e:  # LM Studio not running
            models, models_error = [], str(e)
        v = self.stage2.vault
        return {"methods": [{"id": k, **v_} for k, v_ in METHODS.items()], "default_method": DEFAULT_METHOD,
                "default_reason": "round 3 (runs/2026-10-20T15-55-47/round3-comparison.md, new-1to1): "
                                  "label clauses found 58/62 with 0 traps kept; run D found 33/62 with 5",
                "model": config.model, "host": config.host, "models": models, "models_error": models_error,
                "vault_path": str(v.root.resolve()), "status_counts": v.status_counts(),
                "feedback": self.stage2.feedback_counts(), "feedback_path": str(self.stage2.feedback_path)}

    def note(self, title):
        p = self.stage2.vault.find(title)
        if p is None:
            raise ValueError(f"no note called {title!r}")
        return {"title": title, "folder": p.parent.name, "text": p.read_text(encoding="utf-8")}

    def set_status(self, body):
        v = self.stage2.vault
        titles = body.get("titles") or ([body["title"]] if body.get("title") else [])
        if body.get("message_id"):
            titles = [f["title"] for f in self.stage2.load_message(body["message_id"])["card"]["facts"] if f.get("title")]
        for t in titles:
            v.set_status(t, body["status"])
        relink = self.relink()   # instant: links follow the new statuses right away
        return {"changed": len(titles), "status_counts": v.status_counts(),
                "statuses": {t: v.fact_links(t)["status"] for t in titles}, "relink": relink}

    def relink(self):
        return self.stage2.vault.relink(use_inferred=self.config().use_inferred_in_related)

    # ----- Documents page: the same `run` as the CLI, in a background thread -----

    def documents_start(self, body):
        """{paths: [file, folder or http(s) link, ...] or one string, claims: bool|null, vault: str|null} -> {job}.
        Links are fetched in the run (runner / fetcher.py), one per line, mixed with files."""
        from .runner import collect, run_documents
        paths = body.get("paths") or []
        if isinstance(paths, str):
            paths = [p.strip() for p in paths.splitlines() if p.strip()]
        if not paths:
            raise ValueError("give at least one file, folder or link")
        files, missing = collect(paths)
        if not files:
            raise ValueError("no .txt/.md/.html/.pdf file or http(s) link found" + (f" (not found: {'; '.join(missing)})" if missing else ""))
        if not self.lock.acquire(blocking=False):
            raise RuntimeError("an eval or a document run is already running")
        job = f"doc-{len(self.doc_jobs) + 1}"
        state = {"state": "running", "lines": [], "files": len(files), "report": None, "markdown": None, "error": None}
        self.doc_jobs[job] = state

        def work():
            try:
                swapped = self.default_model_ready()
                if swapped:
                    state["lines"].append(swapped)
                r = run_documents(paths, self.config_path, body.get("method") or "label_clauses",
                                  body.get("claims"), self.client, vault=body.get("vault") or None,
                                  progress=state["lines"].append, classifier=body.get("classifier"))
                state.update(report=r, markdown=report_markdown(r, samples=False), state="done")   # page: all facts below
            except Exception as e:
                state.update(state="error", error=f"{e.__class__.__name__}: {e}")
            finally:
                self.lock.release()
        threading.Thread(target=work, daemon=True).start()
        return {"job": job, "files": len(files), "missing": missing}

    def documents_status(self, job):
        if job not in self.doc_jobs:
            raise ValueError("unknown job")
        s = self.doc_jobs[job]
        return {k: s[k] for k in ("state", "lines", "files", "markdown", "error")} | \
            {"report_path": (s["report"] or {}).get("report_path"), "vault": (s["report"] or {}).get("vault")}

    def documents_facts(self, job):
        """Every kept fact of a finished run (facts.json in the run folder), for the Documents page table."""
        s = self.doc_jobs.get(job)
        if not s:
            raise ValueError("unknown job")
        if s["state"] != "done":
            raise ValueError(f"job is {s['state']}")
        r = s["report"] or {}
        rows = json.loads((Path(r["facts_csv"]).with_name("facts.json")).read_text(encoding="utf-8")) if r.get("facts_csv") else []
        return {"facts": [{k: v for k, v in x.items() if k != "note_path"} | {"has_note": bool(x.get("note_path"))}
                          for x in rows], "facts_csv": r.get("facts_csv"), "facts_md": r.get("facts_md")}

    def documents_note(self, job, i):
        """The vault note of fact i (0-based) of a finished run, as text: only notes that run wrote."""
        s = self.doc_jobs.get(job)
        if not s or s["state"] != "done" or not (s["report"] or {}).get("facts_csv"):
            raise ValueError("unknown or unfinished job")
        rows = json.loads(Path(s["report"]["facts_csv"]).with_name("facts.json").read_text(encoding="utf-8"))
        path = rows[int(i)].get("note_path") if 0 <= int(i) < len(rows) else None
        if not path or not Path(path).exists():
            raise FileNotFoundError("this fact has no vault note")
        return Path(path).read_text(encoding="utf-8").encode("utf-8")

    # ----- Chat page: one message = one document through the normal `run` pipeline -----

    def chat_send(self, body):
        """{input: pasted text | https link | file path, mode: facts|requirements} -> {job, kind}.
        Pasted text is saved under uploads/<stamp>/pasted.txt and run like any file, so every message
        writes runs/ and the vault exactly as the Documents page does."""
        import datetime as dt
        import time
        from .runner import run_documents
        mode = body.get("mode") or "facts"
        if mode == "ask":
            return self.chat_ask(body)
        if mode not in CHAT_MODES:
            raise ValueError(f"mode must be one of {', '.join(CHAT_MODES)}, ask")
        kind, target = chat_input_kind(body.get("input"))
        if not self.lock.acquire(blocking=False):
            raise RuntimeError("another message, eval or document run is still running")
        try:
            if kind == "text":
                n = len(self.chat_jobs) + 1
                folder = Path(self.config_path).resolve().parent / "uploads" / \
                    f"{dt.datetime.now():%Y-%m-%dT%H-%M-%S}-chat{n}"
                folder.mkdir(parents=True, exist_ok=True)
                (folder / "pasted.txt").write_text(target, encoding="utf-8")
                target = folder / "pasted.txt"
        except Exception:
            self.lock.release()
            raise
        job = f"chat-{len(self.chat_jobs) + 1}"
        state = {"state": "running", "kind": kind, "mode": mode, "done": 0, "total": 0, "lines": [],
                 "t0": time.time(), "seconds": 0, "error": None, "result": None}
        self.chat_jobs[job] = state
        got = {}

        def work():
            try:
                swapped = self.default_model_ready()
                if swapped:
                    state["lines"].append(swapped)
                report = run_documents([str(target)], self.config_path, CHAT_MODES[mode], None, self.client,
                                       progress=state["lines"].append,
                                       unit_progress=lambda d, t: state.update(done=d, total=t),
                                       on_card=lambda doc, card: got.update(card=card))
                doc = (report.get("documents") or [{}])[0]
                if doc.get("error") or "card" not in got:
                    state.update(state="error", error=doc.get("error") or "nothing was read",
                                 result={"doc": {k: doc.get(k) for k in ("file", "type", "source_url", "words")},
                                         "report_path": report.get("report_path")})
                else:
                    state.update(state="done", result=chat_result(doc, got["card"], report, mode))
            except Exception as e:   # LM Studio down, model not loaded, ...: a red reply, not a crash
                state.update(state="error", error=str(e) if isinstance(e, RuntimeError) else f"{type(e).__name__}: {e}")
            finally:
                state["seconds"] = round(time.time() - state["t0"], 1)
                self.lock.release()
        threading.Thread(target=work, daemon=True).start()
        return {"job": job, "kind": kind, "mode": mode}

    def default_model_ready(self, config=None):
        """Before a run on the default (3B) model: if Ask's final step left its big model loaded, swap back
        (models.restore). Only with the real LM Studio (self.client is None); a failure is not fatal: LM Studio
        may still load the 3B on demand. -> note or ""."""
        if self.client is not None:
            return ""
        config = config or self.config()
        try:
            from .models import restore
            return restore(config.model, load_job(config, "compose_answer").settings(config)["model"])
        except Exception as e:
            return f"could not check the loaded models ({type(e).__name__}: {e})"

    def chat_ask(self, body):
        """{input: a question, previous: the last question asked (optional), compose: bool} -> {job, kind, mode}.
        Answers from the vault's facts (ask.answer); reads the vault, writes only runs/ask/<time>.json.
        compose: the final step (GLM 4.7 Flash) writes the answer; it swaps the loaded model (models.use)."""
        import time
        from .ask import answer
        from .models import use
        question = " ".join(str(body.get("input") or "").split())
        if not question:
            raise ValueError("type a question")
        previous = " ".join(str(body.get("previous") or "").split()) or None
        compose = bool(body.get("compose"))
        swap = use if self.client is None else None
        if not self.lock.acquire(blocking=False):
            raise RuntimeError("another message, eval or document run is still running")
        job = f"chat-{len(self.chat_jobs) + 1}"
        state = {"state": "running", "kind": "question", "mode": "ask", "done": 0, "total": 0, "lines": [],
                 "t0": time.time(), "seconds": 0, "error": None, "result": None}
        self.chat_jobs[job] = state
        config = self.config()

        def work():
            try:
                swapped = "" if compose else self.default_model_ready(config)
                if compose:
                    state["lines"].append("final step: loading GLM 4.7 Flash if needed (about 20 s the first time)")
                state["result"] = answer(self.stage2.vault, config, question, self.client, previous,
                                         log_dir=config.runs / "ask", compose=compose, swap=swap)
                if swapped:
                    state["result"]["swap"] = swapped
                state["state"] = "done"
            except Exception as e:   # LM Studio down, model not loaded, ...: a red reply, not a crash
                state.update(state="error", error=str(e) if isinstance(e, RuntimeError) else f"{type(e).__name__}: {e}")
            finally:
                state["seconds"] = round(time.time() - state["t0"], 1)
                self.lock.release()
        threading.Thread(target=work, daemon=True).start()
        return {"job": job, "kind": "question", "mode": "ask"}

    # ----- Connect vault: link every fact to the facts that mean the same / add detail / disagree -----

    def vault_connect(self, body):
        """{top_k, min_similarity, max_pairs} (all optional) -> {job}. Runs vaultmatch.connect in a thread."""
        import time
        from .vaultmatch import connect
        opts = {k: body[k] for k in ("top_k", "min_similarity", "max_pairs") if body.get(k) is not None}
        if "top_k" in opts:
            opts["top_k"] = max(1, min(10, int(opts["top_k"])))
        if "min_similarity" in opts:
            opts["min_similarity"] = max(0.5, min(0.99, float(opts["min_similarity"])))
        if "max_pairs" in opts:
            opts["max_pairs"] = max(1, min(20000, int(opts["max_pairs"])))
        if not self.lock.acquire(blocking=False):
            raise RuntimeError("a message, eval or document run is still running; try again when it ends")
        job = f"connect-{len(self.vault_jobs) + 1}"
        state = {"state": "running", "stage": "starting", "done": 0, "total": 0, "t0": time.time(),
                 "seconds": 0, "error": None, "result": None}
        self.vault_jobs[job] = state
        config = self.config()

        def work():
            try:
                self.default_model_ready(config)
                state["result"] = connect(self.stage2.vault, config, self.client,
                                          progress=lambda d, t, stage: state.update(done=d, total=t, stage=stage),
                                          use_inferred=config.use_inferred_in_related, **opts)
                state["state"] = "done"
            except Exception as e:   # LM Studio down, ...: shown on the page, not a crash
                state.update(state="error", error=str(e) if isinstance(e, RuntimeError) else f"{type(e).__name__}: {e}")
            finally:
                state["seconds"] = round(time.time() - state["t0"], 1)
                self.lock.release()
        threading.Thread(target=work, daemon=True).start()
        return {"job": job}

    def vault_connect_status(self, job):
        import time
        s = self.vault_jobs.get(job)
        if not s:
            raise ValueError("unknown job")
        secs = s["seconds"] if s["state"] != "running" else round(time.time() - s["t0"], 1)
        return {k: s[k] for k in ("state", "stage", "done", "total", "error", "result")} | {"seconds": secs}

    def chat_status(self, job):
        import time
        s = self.chat_jobs.get(job)
        if not s:
            raise ValueError("unknown job")
        secs = s["seconds"] if s["state"] != "running" else round(time.time() - s["t0"], 1)
        return {k: s[k] for k in ("state", "kind", "mode", "done", "total", "lines", "error", "result")} | {"seconds": secs}

    # ----- Requirements page: compliance matrix + review list of a finished requirements run -----

    def requirements_result(self, job):
        """Rows of requirements.csv and requirements-review.csv of a finished `run --method requirements`."""
        import csv
        if job not in self.doc_jobs:
            raise ValueError("unknown job")
        s = self.doc_jobs[job]
        if s["state"] != "done":
            raise ValueError(f"job is {s['state']}")
        r = s["report"] or {}
        if not r.get("requirements_csv"):
            raise ValueError("not a requirements run")
        read = lambda path: list(csv.DictReader(open(path, encoding="utf-8-sig", newline=""))) if path else []
        return {"rows": read(r["requirements_csv"]), "review": read(r.get("review_csv")),
                "recommendations": read(r.get("recommendations_csv")), "key_dates": r.get("key_dates") or [],
                "requirements_csv": r["requirements_csv"], "review_csv": r.get("review_csv"),
                "recommendations_csv": r.get("recommendations_csv"),
                "report_path": r.get("report_path"), "counts": r.get("requirements"),
                "documents": [{k: d.get(k) for k in ("file", "source_url", "type", "words", "error", "fetched_at")}
                              for d in r.get("documents") or []]}

    def upload(self, body):
        """{name, data (base64)} -> saved under uploads/<stamp>/ in the project; returns {path}."""
        import base64
        import datetime as dt
        name = re.sub(r"[^\w.\- ]", "_", Path(str(body.get("name") or "")).name).strip() or "upload.txt"
        if Path(name).suffix.lower() not in UPLOAD_EXT:
            raise ValueError("only .txt, .md, .html or .pdf files")
        data = base64.b64decode(body.get("data") or "", validate=True)
        if not data or len(data) > UPLOAD_MAX:
            raise ValueError("empty file or over 50 MB")
        folder = Path(self.config_path).resolve().parent / "uploads" / dt.datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
        folder.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(data)
        return {"path": str(folder / name)}

    def config(self, **overrides):
        return load_config(self.config_path, **overrides)

    def state(self):
        config = self.config()
        try:
            models = (self.client or LMStudioClient(config.host, timeout=5)).models()
            models_error = ""
        except Exception as e:  # LM Studio not running
            models, models_error = [], str(e)
        jobs = sorted(p.name for p in config.jobs.iterdir() if (p / "job.yaml").exists())
        return {"defaults": {k: getattr(config, k) for k in EDITABLE}, "models": models,
                "models_error": models_error, "jobs": jobs, "runs": self.runs()}

    def runs(self):
        config = self.config()
        out = []
        if not config.runs.exists():
            return out
        for folder in sorted(config.runs.iterdir(), reverse=True):
            path = folder / "report.json"
            if not (RUN_NAME.fullmatch(folder.name) and path.exists()):
                continue
            r = json.loads(path.read_text(encoding="utf-8"))
            out.append({"name": folder.name, "settings": r.get("settings", {}),
                        "recall": r.get("overall", {}).get("recall"),
                        "found": r.get("overall", {}).get("total", {}).get("found"),
                        "gold": r.get("overall", {}).get("total", {}).get("gold")})
        return out

    def run(self, name):
        if not RUN_NAME.fullmatch(name or ""):
            raise ValueError("bad run name")
        folder = self.config().runs / name
        return {"name": name,
                "report": json.loads((folder / "report.json").read_text(encoding="utf-8")),
                "markdown": (folder / "report.md").read_text(encoding="utf-8")}

    def evaluate(self, body):
        overrides = {k: body["settings"][k] for k in EDITABLE if k in body.get("settings", {})}
        runs = int(body.get("runs", 1))
        if not 1 <= runs <= 10:
            raise ValueError("runs must be between 1 and 10")
        scorer = body.get("scorer", "new")
        if scorer not in SCORERS:
            raise ValueError(f"scorer must be one of {', '.join(SCORERS)}")
        config = self.config(**overrides)
        job = load_job(config, body.get("job", "extract_facts"))
        if not self.lock.acquire(blocking=False):
            raise RuntimeError("an eval is already running")
        try:
            self.default_model_ready(config)
            client = self.client or LMStudioClient(config.host)
            report, settings, log = eval_and_report(job, client, config, runs,
                                                    body.get("question", ""), scorer)
        finally:
            self.lock.release()
        if not report["pages"]:
            raise ValueError(f"no page in {config.pages} has a gold file")
        return self.run(log.folder.name)


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"  # keep-alive; HTTP/1.0 close-after-reply gives resets on Windows

        def log_message(self, *args):
            pass

        def send(self, code, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body, default=str).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def handle_errors(self, fn):
            try:
                fn()
            except RuntimeError as e:
                self.send(409, {"error": str(e)})
            except ValidationError as e:
                self.send(400, {"error": "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}"
                                                   for x in e.errors())})
            except (ValueError, KeyError, FileNotFoundError, json.JSONDecodeError) as e:
                self.send(400, {"error": str(e)})

        def html(self, page, active):
            self.send(200, with_nav(page, active), "text/html; charset=utf-8")

        def do_GET(self):
            url = urlparse(self.path)
            q = parse_qs(url.query)
            arg = lambda k: q.get(k, [""])[0]
            routes = {"/": lambda: self.html(CHAT_PAGE, "chat"),
                      "/chat": lambda: self.html(CHAT_PAGE, "chat"),
                      "/api/chat/status": lambda: self.send(200, app.chat_status(arg("job"))),
                      "/api/vault/connect/status": lambda: self.send(200, app.vault_connect_status(arg("job"))),
                      "/stage1": lambda: self.html(PAGE, "stage1"),
                      "/stage2": lambda: self.html(STAGE2_PAGE, "stage2"),
                      "/documents": lambda: self.html(DOCS_PAGE, "documents"),
                      "/requirements": lambda: self.html(REQ_PAGE, "requirements"),
                      "/api/requirements/result": lambda: self.send(200, app.requirements_result(arg("job"))),
                      "/api/documents/status": lambda: self.send(200, app.documents_status(arg("job"))),
                      "/api/documents/facts": lambda: self.send(200, app.documents_facts(arg("job"))),
                      "/documents/note": lambda: self.send(200, app.documents_note(arg("job"), arg("i") or "-1"),
                                                           "text/plain; charset=utf-8"),
                      "/api/state": lambda: self.send(200, app.state()),
                      "/api/runs": lambda: self.send(200, app.runs()),
                      "/api/run": lambda: self.send(200, app.run(arg("name"))),
                      "/api/stage2/state": lambda: self.send(200, app.stage2_state(arg("host") or None)),
                      "/api/stage2/history": lambda: self.send(200, app.stage2.history()),
                      "/api/stage2/status": lambda: self.send(200, app.stage2.status(arg("job"))),
                      "/api/stage2/note": lambda: self.send(200, app.note(arg("title"))),
                      "/api/stage2/check": lambda: self.send(200, app.stage2.vault.check())}
            fn = routes.get(url.path)
            self.handle_errors(fn) if fn else self.send(404, {"error": "not found"})

        def do_POST(self):
            path = urlparse(self.path).path
            # always read the whole body: on a keep-alive connection an unread body would be
            # taken as the start of the next request
            raw = self.rfile.read(int(self.headers.get("Content-Length", 0) or 0))

            def body():
                return json.loads(raw or b"{}")
            routes = {"/api/eval": lambda: self.send(200, app.evaluate(body())),
                      "/api/documents/run": lambda: self.send(200, app.documents_start(body())),
                      "/api/chat/send": lambda: self.send(200, app.chat_send(body())),
                      "/api/vault/connect": lambda: self.send(200, app.vault_connect(body())),
                      "/api/upload": lambda: self.send(200, app.upload(body())),
                      "/api/stage2/message": lambda: self.send(200, {"job": app.stage2.start(body())}),
                      "/api/stage2/status": lambda: self.send(200, app.set_status(body())),
                      "/api/stage2/relink": lambda: self.send(200, app.relink()),
                      "/api/stage2/mark": lambda: self.send(200, app.stage2.mark(**{
                          k: v for k, v in body().items() if k in ("message_id", "clause", "label", "mark")}))}
            fn = routes.get(path)
            self.handle_errors(fn) if fn else self.send(404, {"error": "not found"})

    return Handler


class Server(ThreadingHTTPServer):
    # On Windows SO_REUSEADDR lets a second server bind the same port and silently share the
    # requests with an old one. Without it, a second `serve` fails with "address in use".
    allow_reuse_address = False
    daemon_threads = True


def serve(config_path="config.yaml", port=8765, client=None):
    app = App(config_path, client)
    try:
        server = Server(("127.0.0.1", port), make_handler(app))
    except OSError as e:
        raise SystemExit(f"Port {port} is already in use ({e}). Stop the other server, or use --port.")
    server.daemon_threads = True
    print(f"slmresearch page on http://127.0.0.1:{port}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
