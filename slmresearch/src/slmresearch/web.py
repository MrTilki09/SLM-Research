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

PAGE = Path(__file__).with_name("page.html")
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

        def do_GET(self):
            url = urlparse(self.path)
            q = parse_qs(url.query)
            routes = {"/": lambda: self.send(200, PAGE.read_bytes(), "text/html; charset=utf-8"),
                      "/api/state": lambda: self.send(200, app.state()),
                      "/api/runs": lambda: self.send(200, app.runs()),
                      "/api/run": lambda: self.send(200, app.run(q.get("name", [""])[0]))}
            fn = routes.get(url.path)
            self.handle_errors(fn) if fn else self.send(404, {"error": "not found"})

        def do_POST(self):
            def go():
                n = int(self.headers.get("Content-Length", 0))
                body = json.loads(self.rfile.read(n) or b"{}")
                self.send(200, app.evaluate(body))
            if urlparse(self.path).path == "/api/eval":
                self.handle_errors(go)
            else:
                self.send(404, {"error": "not found"})

    return Handler


def serve(config_path="config.yaml", port=8765, client=None):
    app = App(config_path, client)
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(app))
    server.daemon_threads = True
    print(f"slmresearch page on http://127.0.0.1:{port}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
