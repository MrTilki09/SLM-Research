"""Core of the extraction playground: chunking, the model call, checks, votes,
answer-key compare, run log and vault writer. No web code here."""
import datetime as dt
import importlib.util
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
PAGES = DATA / "pages"
GOLD = DATA / "gold"
VAULT_INBOX = ROOT / "vault" / "inbox"
RUNS = ROOT / "runs"
SETTINGS_FILE = ROOT / "settings.json"
OLLAMA = "http://127.0.0.1:11434"  # not "localhost": avoids a slow IPv6 attempt on Windows


# ---------- job ----------

class Job:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.meta = json.loads((self.folder / "job.yaml").read_text(encoding="utf-8"))
        self.schema = json.loads((self.folder / self.meta["schema"]).read_text(encoding="utf-8"))
        spec = importlib.util.spec_from_file_location("checks", self.folder / self.meta["checks"])
        self.checks = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.checks)

    @property
    def prompt_path(self):
        return self.folder / self.meta["prompt"]

    def prompt_template(self):
        return self.prompt_path.read_text(encoding="utf-8")

    def save_prompt(self, text):
        self.prompt_path.write_text(text, encoding="utf-8")


def load_job(name="extract_facts"):
    return Job(ROOT / "jobs" / name)


def load_settings(job):
    settings = dict(job.meta["defaults"], model="")
    if SETTINGS_FILE.exists():
        settings.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
    return settings


def save_settings(settings):
    SETTINGS_FILE.write_text(json.dumps(settings, indent=2), encoding="utf-8")


# ---------- text helpers ----------

def normalise(text):
    return re.sub(r"\s+", " ", text).strip().lower()


def chunk_text(text, size, overlap, whole=False):
    """Split on whitespace into chunks of at most `size` words, each starting
    `size - overlap` words after the previous one. Chunk text is an exact slice
    of the original, so nothing is reworded."""
    words = list(re.finditer(r"\S+", text))
    if whole or not words or len(words) <= size:
        return [{"id": 1, "text": text.strip(), "words": len(words)}]
    if not 0 <= overlap < size:
        raise ValueError("overlap must be at least 0 and smaller than chunk size")
    chunks, start = [], 0
    while True:
        end = min(start + size, len(words))
        piece = text[words[start].start():words[end - 1].end()]
        chunks.append({"id": len(chunks) + 1, "text": piece, "words": end - start})
        if end == len(words):
            return chunks
        start = end - overlap


def find_quote(chunk, quote):
    """Character span of `quote` inside `chunk`, ignoring case and whitespace
    differences, or None."""
    norm, index = [], []
    prev_space = True
    for i, ch in enumerate(chunk):
        if ch.isspace():
            if not prev_space:
                norm.append(" ")
                index.append(i)
            prev_space = True
            continue
        prev_space = False
        for c in ch.lower():
            norm.append(c)
            index.append(i)
    target = normalise(quote)
    if not target:
        return None
    pos = "".join(norm).find(target)
    if pos < 0:
        return None
    return [index[pos], index[pos + len(target) - 1] + 1]


def words(text):
    return set(re.findall(r"[a-z0-9]+(?:[.,'\-][a-z0-9]+)*", text.lower()))


def gold_overlap(gold_quote, produced_quote):
    """Share of the gold quote's words that also appear in the produced quote."""
    g = words(gold_quote)
    return len(g & words(produced_quote)) / len(g) if g else 0.0


def same_fact(a, b, threshold):
    """Used for voting: quotes share >= threshold of the words of the longer one."""
    wa, wb = words(a["quote"]), words(b["quote"])
    if not wa or not wb:
        return normalise(a["quote"]) == normalise(b["quote"])
    return len(wa & wb) / max(len(wa), len(wb)) >= threshold


def vote(runs, threshold, min_votes=2):
    """runs: list of fact lists (one per model run; None for a rejected output).
    Keep a fact (first-seen wording) if at least `min_votes` runs produced it."""
    kept = []
    for r, facts in enumerate(runs):
        for fact in facts or []:
            if any(same_fact(fact, k, threshold) for k in kept):
                continue
            n = sum(1 for other in runs if other and any(same_fact(fact, o, threshold) for o in other))
            if n >= min_votes:
                kept.append(fact)
    return kept


# ---------- model client ----------

class OllamaClient:
    def __init__(self, base=OLLAMA):
        self.base = base
        self._caps = {}

    def _post(self, path, body, timeout=600):
        req = urllib.request.Request(self.base + path, json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())

    def models(self):
        """Same list as `ollama list`, via the /api/tags endpoint."""
        try:
            with urllib.request.urlopen(self.base + "/api/tags", timeout=3) as r:
                return [m["name"] for m in json.loads(r.read())["models"]]
        except (urllib.error.URLError, OSError):
            return []

    def can_think(self, model):
        if model not in self._caps:
            try:
                caps = self._post("/api/show", {"model": model}, timeout=10).get("capabilities", [])
            except (urllib.error.URLError, OSError):
                caps = []
            self._caps[model] = "thinking" in caps
        return self._caps[model]

    def chat(self, model, prompt, schema, temperature):
        body = {"model": model, "stream": False, "format": schema,
                "messages": [{"role": "user", "content": prompt}],
                "options": {"temperature": temperature}}
        if self.can_think(model):
            body["think"] = False  # Qwen3-style thinking off for a direct answer
        return self._post("/api/chat", body)["message"]["content"]


# ---------- run log ----------

def log_call(record, runs_dir=None):
    folder = Path(runs_dir or RUNS) / dt.date.today().isoformat()
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / "calls.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


# ---------- pipeline ----------

def run_pipeline(text, question, settings, job, client, gold=None, runs_dir=None):
    chunks = chunk_text(text, int(settings["chunk_size"]), int(settings["chunk_overlap"]),
                        bool(settings["no_chunking"]))
    template = job.prompt_template()
    votes = max(1, int(settings["votes"]))
    threshold = float(settings["match_threshold"])
    out_chunks, all_facts, total_seconds = [], [], 0.0

    for chunk in chunks:
        prompt = template.replace("{chunk}", chunk["text"]).replace("{question}", question or "")
        calls, run_facts = [], []
        for v in range(votes):
            t0 = time.perf_counter()
            try:
                raw = client.chat(settings["model"], prompt, job.schema, float(settings["temperature"]))
                call_error = None
            except Exception as e:  # network error, model missing, etc.
                raw, call_error = "", f"model call failed: {e}"
            secs = round(time.perf_counter() - t0, 2)
            total_seconds += secs
            facts, error = (None, call_error) if call_error else job.checks.parse_output(raw, job.schema)
            n_pass = sum(1 for f in facts or [] if job.checks.check_fact(f, chunk["text"]) is None)
            log_call({"timestamp": dt.datetime.now().isoformat(timespec="seconds"),
                      "model": settings["model"], "settings": settings, "chunk_id": chunk["id"],
                      "vote": v + 1, "prompt": prompt, "raw_output": raw,
                      "parsed_ok": facts is not None, "error": error,
                      "facts_passing": n_pass, "seconds": secs}, runs_dir)
            calls.append({"raw": raw, "parsed_ok": facts is not None, "error": error, "seconds": secs})
            run_facts.append(facts)

        chosen = (run_facts[0] or []) if votes == 1 else vote(run_facts, threshold, votes // 2 + 1)
        facts_out = []
        for f in chosen:
            reason = job.checks.check_fact(f, chunk["text"])
            fact = {"claim": f["claim"], "quote": f["quote"], "chunk": chunk["id"],
                    "passed": reason is None, "reason": reason,
                    "span": find_quote(chunk["text"], f["quote"]) if reason is None else None}
            facts_out.append(fact)
            all_facts.append(fact)
        out_chunks.append({**chunk, "calls": calls, "facts": facts_out})

    result = {"chunks": out_chunks, "seconds": round(total_seconds, 2)}
    result["compare"] = compare(all_facts, gold, threshold, text) if gold else None
    result["totals"] = totals(all_facts, result["compare"], total_seconds)
    return result


def compare(facts, gold, threshold, full_text):
    """Only facts that passed the quote check can 'find' a gold fact.
    Every produced fact that matched no gold fact is an 'extra'."""
    passing = [f for f in facts if f["passed"]]
    gold_rows, used = [], set()
    for g in gold["facts"]:
        hits = [i for i, f in enumerate(passing) if gold_overlap(g["quote"], f["quote"]) >= threshold]
        used.update(hits)
        gold_rows.append({**g, "found": bool(hits),
                          "by": [passing[i]["claim"] for i in hits]})
    extras = [{**f, "in_text": find_quote(full_text, f["quote"]) is not None}
              for i, f in enumerate(passing) if i not in used]
    extras += [{**f, "in_text": find_quote(full_text, f["quote"]) is not None}
               for f in facts if not f["passed"]]
    return {"gold": gold_rows, "extras": extras, "traps": gold.get("traps", [])}


def totals(facts, cmp, seconds):
    t = {"produced": len(facts),
         "passing": sum(f["passed"] for f in facts),
         "failing": sum(not f["passed"] for f in facts),
         "seconds": round(seconds, 2)}
    if cmp:
        found = sum(g["found"] for g in cmp["gold"])
        t.update(found=found, missed=len(cmp["gold"]) - found, gold=len(cmp["gold"]),
                 recall=round(found / len(cmp["gold"]), 2) if cmp["gold"] else None,
                 extra=len(cmp["extras"]))
    return t


# ---------- data access (never touches answer-key.md) ----------

def list_pages():
    return sorted(p.name for p in PAGES.glob("*.txt"))


def _safe_child(folder, name):
    path = (folder / name).resolve()
    if path.parent != folder.resolve():
        raise ValueError("bad page name")
    return path


def read_page(name):
    return _safe_child(PAGES, name).read_text(encoding="utf-8")


def read_gold(name):
    path = _safe_child(GOLD, Path(name).stem + ".json")
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


# ---------- vault ----------

def note_name(source):
    if not source:
        return "pasted-text"
    return Path(source).stem


def vault_path(name, inbox=None):
    inbox = Path(inbox or VAULT_INBOX).resolve()
    path = (inbox / f"{name}.md").resolve()
    if path.parent != inbox or not re.fullmatch(r"[\w.\- ]+", name) or name.startswith("."):
        raise ValueError(f"refusing to write outside vault/inbox: {name!r}")
    return path


def fact_lines(facts):
    lines = []
    for f in facts:
        lines += [f"- {f['claim']}", f"  - quote: \"{f['quote']}\"", f"  - chunk: {f['chunk']}"]
    return lines


def render_note(source, facts, when=None):
    title = source or "pasted text"
    when = when or dt.datetime.now().isoformat(timespec="seconds")
    return "\n".join(["---", f"source: {title}", f"extracted_at: {when}", "status: unreviewed",
                      "---", f"# {title}", "", *fact_lines(facts)]) + "\n"


def save_to_vault(source, facts, inbox=None, when=None):
    """Writes vault/inbox/<page-name>.md. If the note already exists, only new
    facts (by quote) are appended so earlier saves and edits are kept."""
    path = vault_path(note_name(source), inbox)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(render_note(source, facts, when), encoding="utf-8")
        return path, len(facts)
    existing = path.read_text(encoding="utf-8")
    new = [f for f in facts if f"  - quote: \"{f['quote']}\"" not in existing]
    if new:
        sep = "" if existing.endswith("\n") else "\n"
        path.write_text(existing + sep + "\n".join(fact_lines(new)) + "\n", encoding="utf-8")
    return path, len(new)
