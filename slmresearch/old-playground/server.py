"""Local web page for the extraction playground. Run: python server.py"""
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import extract

PORT = 8765
JOB = extract.load_job()
CLIENT = extract.OllamaClient()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"  # keep-alive; HTTP/1.0 close-after-response gave random resets on Windows

    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        n = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(n) or b"{}")

    def log_message(self, fmt, *args):
        pass  # keep the terminal quiet

    def do_GET(self):
        url = urlparse(self.path)
        q = parse_qs(url.query)
        try:
            if url.path == "/":
                html = (extract.ROOT / "index.html").read_bytes()
                return self._send(200, html, "text/html; charset=utf-8")
            if url.path == "/api/state":
                return self._send(200, {"settings": extract.load_settings(JOB),
                                        "models": CLIENT.models(),
                                        "pages": extract.list_pages(),
                                        "prompt": JOB.prompt_template(),
                                        "job": JOB.meta})
            if url.path == "/api/page":
                name = q["name"][0]
                gold = extract.read_gold(name)
                return self._send(200, {"name": name, "text": extract.read_page(name),
                                        "has_gold": gold is not None})
            self._send(404, {"error": "not found"})
        except (ValueError, KeyError, FileNotFoundError) as e:
            self._send(400, {"error": str(e)})

    def do_POST(self):
        try:
            body = self._body()
            if self.path == "/api/settings":
                extract.save_settings(body)
                return self._send(200, {"ok": True})
            if self.path == "/api/prompt":
                JOB.save_prompt(body["prompt"])
                return self._send(200, {"ok": True})
            if self.path == "/api/run":
                settings = body["settings"]
                extract.save_settings(settings)
                page = body.get("page") or None
                gold = extract.read_gold(page) if page else None
                result = extract.run_pipeline(body["text"], body.get("question", ""),
                                              settings, JOB, CLIENT, gold)
                return self._send(200, result)
            if self.path == "/api/save":
                path, n = extract.save_to_vault(body.get("page") or None, body["facts"])
                return self._send(200, {"ok": True, "path": path.relative_to(extract.ROOT).as_posix(),
                                        "added": n})
            self._send(404, {"error": "not found"})
        except (ValueError, KeyError, FileNotFoundError) as e:
            self._send(400, {"error": str(e)})


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    print(f"Extraction playground on http://localhost:{port}  (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
