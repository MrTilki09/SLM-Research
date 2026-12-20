"""Loads a job folder and runs it against LM Studio, logging every call."""
import datetime as dt
import http.client
import importlib.util
import json
import threading
import time
import urllib.parse
from pathlib import Path

import yaml


class Job:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.meta = yaml.safe_load((self.folder / "job.yaml").read_text(encoding="utf-8"))
        self.name = self.meta["name"]
        self.prompt = (self.folder / self.meta["prompt"]).read_text(encoding="utf-8")
        self.schema = json.loads((self.folder / self.meta["schema"]).read_text(encoding="utf-8"))
        spec = importlib.util.spec_from_file_location(f"{self.name}_checks", self.folder / self.meta["checks"])
        self.checks = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.checks)

    def render(self, chunk, question="", sentence=""):
        """Fill the prompt's slots. {clause} is the same text as {chunk} (label_clauses
        calls its unit a clause); {sentence} is the clause's parent sentence."""
        return (self.prompt.replace("{chunk}", chunk).replace("{clause}", chunk)
                .replace("{sentence}", sentence or "").replace("{question}", question or ""))

    @property
    def unit(self):
        """What one model call sees: "chunks" (extract_facts) or "clauses" (label_clauses)."""
        return self.meta.get("unit", "chunks")

    def settings(self, config):
        """config.yaml values, overridden by the job's model_settings."""
        s = {"model": config.model, "temperature": config.temperature}
        s.update(self.meta.get("model_settings") or {})
        return s


def load_job(config, name):
    return Job(config.jobs / name)


REASONING_EFFORT = {}   # model -> reasoning_effort sent to LM Studio (reqeval model-lever runs); empty = not sent

ENGINE_HICCUPS = ("Engine protocol predict request failed", "\"terminated\"")


class LMStudioClient:
    """LM Studio's OpenAI-compatible server (/v1/chat/completions), standard library only.
    Tests swap in a fake with the same chat() method."""

    def __init__(self, host, timeout=600, tries=5):
        url = urllib.parse.urlsplit(host.rstrip("/"))
        self.netloc, self.base = url.netloc, url.path
        self.timeout = timeout
        self.tries = tries
        # one keep-alive connection and retry counter per thread, so `workers` threads can call at once
        # (LM Studio serves up to its PARALLEL setting together; answers are the same as one at a time)
        self._local = threading.local()
        self._lock = threading.Lock()
        self.total_retries = 0

    parallel_safe = True

    @property
    def conn(self):
        return getattr(self._local, "conn", None)

    @conn.setter
    def conn(self, value):
        self._local.conn = value

    @property
    def retries(self):
        """Connection drops retried by this thread (call_job logs the change per call)."""
        return getattr(self._local, "retries", 0)

    @retries.setter
    def retries(self, value):
        with self._lock:
            self.total_retries += value - self.retries
        self._local.retries = value

    def _request(self, path, body=None):
        """One keep-alive connection, reused for every call. On this Windows machine
        about a third of *new* local connections get reset, while a reused one doesn't,
        so the client reconnects and retries only when the connection drops."""
        data = json.dumps(body).encode() if body is not None else None
        for attempt in range(1, self.tries + 1):
            try:
                if self.conn is None:
                    self.conn = http.client.HTTPConnection(self.netloc, timeout=self.timeout)
                self.conn.request("POST" if data else "GET", self.base + path, data,
                                  {"Content-Type": "application/json"})
                r = self.conn.getresponse()
                payload = r.read()
            except (ConnectionError, http.client.HTTPException) as e:
                self.conn.close()
                self.conn = None
                if attempt == self.tries or isinstance(e, ConnectionRefusedError):
                    raise
                self.retries += 1
                time.sleep(0.2 * attempt)
                continue
            if r.status != 200:
                text = payload.decode(errors="replace")
                # LM Studio's server reaches its own engine over a local connection, and
                # on this machine that link drops too ("fetch failed" / "terminated").
                # That is a server hiccup, not a model answer, so retry it.
                if any(s in text for s in ENGINE_HICCUPS) and attempt < self.tries:
                    self.retries += 1
                    time.sleep(1.0 * attempt)
                    continue
                raise RuntimeError(f"LM Studio HTTP {r.status}: {text[:300]}")
            return json.loads(payload)

    def close(self):
        if self.conn is not None:
            self.conn.close()
            self.conn = None

    def models(self):
        return [m["id"] for m in self._request("/models")["data"]]

    def chat(self, model, prompt, schema, temperature, max_tokens=None):
        body = {"model": model, "temperature": temperature, "stream": False,
                "messages": [{"role": "user", "content": prompt}],
                "response_format": {"type": "json_schema",
                                    "json_schema": {"name": "output", "strict": True, "schema": schema}}}
        if model in REASONING_EFFORT:      # thinking models (qwen3.5): "none" turns thinking off
            body["reasoning_effort"] = REASONING_EFFORT[model]
        if max_tokens:                     # a cap on the answer (single-prompt baselines can loop until the context ends)
            body["max_tokens"] = max_tokens
        return self._request("/chat/completions", body)["choices"][0]["message"]["content"]


class ConstantClient:
    """No model: answers every prompt with the same output. Used for dumb baselines, e.g.
    '{"label": "fact"}' turns label_clauses into "every clause is a fact"."""

    def __init__(self, output):
        self.output = output
        self.last_seconds = 0.0

    def chat(self, model, prompt, schema, temperature):
        return self.output


class ReplayClient:
    """Answers each prompt with the raw output saved in an earlier calls.jsonl, so a run can be
    re-scored without the model. Same prompt seen several times (votes, --runs) -> answers in
    order. A prompt that isn't in the log, or whose call failed then, raises (logged as an error)."""

    def __init__(self, calls_path, run=None):
        """run: only use the calls logged with this run tag (a calls.jsonl can hold several runs with the
        same prompts, e.g. a no-model baseline and a model run)."""
        self.answers = {}
        for line in Path(calls_path).read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if run is not None and str(r.get("run")) != str(run):
                continue
            self.answers.setdefault(r["prompt"], []).append(r)
        self.last_seconds = None

    def chat(self, model, prompt, schema, temperature):
        queue = self.answers.get(prompt)
        if not queue:
            raise LookupError("prompt not in replay log (different chunk settings?)")
        r = queue.pop(0) if len(queue) > 1 else queue[0]
        self.last_seconds = r["seconds"]
        if r.get("call_failed"):
            raise RuntimeError(f"failed in the original run: {r['error']}")
        return r["raw_output"]


class FallbackClient:
    """Replay first, live model for any prompt the log does not have (to rerun only a new step)."""

    def __init__(self, replay, live):
        self.replay, self.live = replay, live
        self.last_seconds = None

    def chat(self, model, prompt, schema, temperature):
        if self.replay.answers.get(prompt):
            out = self.replay.chat(model, prompt, schema, temperature)
            self.last_seconds = self.replay.last_seconds
            return out
        self.last_seconds = None
        return self.live.chat(model, prompt, schema, temperature)


class RunLog:
    """runs/<timestamp>/calls.jsonl, one folder per command."""

    def __init__(self, runs_dir, stamp=None):
        stamp = stamp or dt.datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
        folder, n = Path(runs_dir) / stamp, 1
        while folder.exists() and any(folder.iterdir()):  # two commands in the same second
            n += 1
            folder = Path(runs_dir) / f"{stamp}-{n}"
        self.folder = folder
        self.folder.mkdir(parents=True, exist_ok=True)
        self.path = self.folder / "calls.jsonl"

    _lock = threading.Lock()

    def write(self, record):
        with self._lock, open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


def parallel_map(fn, items, client, workers):
    """list(map(fn, items)), in order, with up to `workers` threads when the client is safe for that
    (LMStudioClient). Replay and test clients keep per-call state, so they run one at a time."""
    items = list(items)
    if workers <= 1 or len(items) < 2 or not getattr(client, "parallel_safe", False):
        return [fn(x) for x in items]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(min(workers, len(items))) as ex:
        return list(ex.map(fn, items))


def call_job(job, chunk, question, client, config, log, page="", run=1, vote=1):
    """One model call on one chunk. Returns {"facts", "error", "raw", "seconds"}."""
    s = job.settings(config)
    prompt = job.render(chunk["text"], question, chunk.get("sentence", ""))
    t0 = time.perf_counter()
    retries_before = getattr(client, "retries", 0)
    call_failed = False
    try:
        cap = {"max_tokens": s["max_tokens"]} if s.get("max_tokens") else {}
        raw = client.chat(s["model"], prompt, job.schema, s["temperature"], **cap)
        facts, error = job.checks.check(raw, chunk["text"])
    except Exception as e:  # LM Studio down, model not loaded, ...
        raw, facts, error, call_failed = "", None, f"model call failed: {e}", True
    secs = round(time.perf_counter() - t0, 3)
    if getattr(client, "last_seconds", None) is not None:  # replay: report the original timing
        secs = client.last_seconds
    log.write({"timestamp": dt.datetime.now().isoformat(timespec="seconds"),
               "job": job.name, "model": s["model"], "page": page, "run": run, "vote": vote,
               "chunk_id": chunk["id"], "prompt": prompt, "raw_output": raw,
               "call_failed": call_failed, "parsed": facts is not None, "error": error,
               "passed_checks": facts is not None and all(f["passed"] for f in facts),
               "facts": len(facts or []), "facts_passed": sum(f["passed"] for f in facts or []),
               "connection_retries": getattr(client, "retries", 0) - retries_before,
               "seconds": secs})
    return {"facts": facts, "error": error, "raw": raw, "seconds": secs, "call_failed": call_failed}
