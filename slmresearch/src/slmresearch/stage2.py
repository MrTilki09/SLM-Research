"""Stage 2: one pasted message -> facts -> project vault notes, with counts of what was kept,
dropped and (when there is something to compare with) missed. Shares the Stage 1 code by import:
pipeline.process_text, the label_clauses / extract_facts jobs, evaluate.credit and score_page."""
import datetime as dt
import hashlib
import itertools
import json
import re
import threading
import time
from pathlib import Path

from . import verify
from .chunker import split_sentences
from .cleaner import clean_page, tidy
from .config import load_config
from .evaluate import credit, gold_overlap, gold_pages, score_page
from .jobs import ConstantClient, LMStudioClient, RunLog, load_job
from .pipeline import process_text
from .vaultgraph import Vault

METHODS = {
    "label_clauses": {"name": "Label clauses", "job": "label_clauses", "model": True,
                      "about": "code splits clauses, the model labels each one; clauses labelled fact are kept"},
    "sentence_per_call": {"name": "Sentence per call (run D)", "job": "extract_facts", "model": True,
                          "about": "one sentence per call with the extract_facts prompt"},
    "clauses_no_model": {"name": "Clauses, no model", "job": "label_clauses", "model": False,
                         "about": "every clause is kept as a fact; no model call"},
    "requirements": {"name": "Requirements", "job": "label_requirements", "model": True,
                     "about": "code splits clauses, the model labels each one obligation / permission / prohibition / "
                              "information / opinion_or_hedge / not_a_claim; the first three are kept as requirements"},
}
# Chosen from runs/2026-10-20T15-55-47/round3-comparison.md (new-1to1): label clauses 58/62 found,
# 0 traps kept; run D 33/62 with 5 traps. No round-4 report exists. See NOTES.md, Stage 2.
DEFAULT_METHOD = "label_clauses"
MATCH_THRESHOLD = 0.6


def prompt_version(job):
    return f"{job.name}@{hashlib.sha1(job.prompt.encode('utf-8')).hexdigest()[:8]}"


class CountingClient:
    """Wraps a model client to report progress (calls done)."""

    def __init__(self, client, on_call):
        import threading
        self.client, self.on_call, self._lock = client, on_call, threading.Lock()

    def chat(self, *args, **kwargs):
        try:
            return self.client.chat(*args, **kwargs)
        finally:
            with self._lock:   # calls can finish on several threads (workers)
                self.on_call()

    def __getattr__(self, name):  # last_seconds etc.
        return getattr(self.client, name)


def find_span(text, start, end, quote):
    """Character span of `quote` inside text[start:end], ignoring case and whitespace, or None."""
    norm, index, prev_space = [], [], True
    for i in range(start, end):
        ch = text[i]
        if ch.isspace():
            if not prev_space:
                norm.append(" ")
                index.append(i)
            prev_space = True
            continue
        prev_space = False
        norm.append(ch.lower())
        index.append(i)
    target = re.sub(r"\s+", " ", quote).strip().lower()
    pos = "".join(norm).find(target) if target else -1
    if pos < 0:
        return None
    return index[pos], index[pos + len(target) - 1] + 1


def unit_count(text, method):
    if method == "sentence_per_call":
        return len(split_sentences(text))
    from .chunker import split_clauses
    return len(split_clauses(text))


class Stage2:
    def __init__(self, config_path, client=None, overrides=None):
        self.config_path = config_path
        self.overrides = dict(overrides or {})  # e.g. {"write_claims": True} from `run`
        self.client = client          # tests pass a fake; otherwise one LMStudioClient per message
        self.lock = threading.Lock()  # one message at a time
        self.jobs = {}
        self.ids = itertools.count(1)

    # ----- paths -----

    def config(self, **over):
        return load_config(self.config_path, **{**self.overrides, **over})

    @property
    def root(self):
        return self.config().root

    @property
    def vault(self):
        config = self.config()
        return Vault(config.root / config.vault_dir)

    @property
    def history_dir(self):
        return self.config().runs / "stage2"

    @property
    def feedback_path(self):
        return self.root / "data" / "user-feedback.jsonl"

    # ----- one method on one text -----

    def run_method(self, method, page, client, log):
        spec = METHODS[method]
        base = self.config()
        if method == "sentence_per_call":
            config = base.model_copy(update={"chunk_mode": "sentences", "sentences_per_chunk": 1,
                                             "sentence_overlap": 0, "no_chunking": False, "votes": 1})
        elif method == "requirements":   # best Requirements Finder setup (reqeval M3t): hybrid units
            config = base.model_copy(update={"votes": 1, "label_unit": "hybrid"})
        else:
            config = base.model_copy(update={"votes": 1})
        if client is not None and hasattr(client, "model_override"):
            config = config.model_copy(update={"model": client.model_override})
        job = load_job(config, spec["job"])
        use = client if spec["model"] else ConstantClient('{"label": "fact"}')
        t0 = time.perf_counter()
        r = process_text(page, job, use, config, log)
        seconds = round(sum(c["seconds"] for c in r["calls"]), 2) if spec["model"] else 0.0
        text = page["text"]
        kept, dropped = [], []
        if method == "sentence_per_call":
            sents = split_sentences(text)
            for f in r["facts"]:
                s0, s1 = sents[f["chunk"] - 1]
                span = find_span(text, s0, s1, f["quote"]) or (s0, s1)
                kept.append({"quote": f["quote"], "sentence": text[s0:s1], "sentence_no": f["chunk"],
                             "start": span[0], "end": span[1], "label": "fact"})
            for f in r["failed"]:
                s0, s1 = sents[f["chunk"] - 1]
                dropped.append({"text": f["quote"], "label": "failed quote check", "start": None, "end": None})
            units = len(sents)
        else:
            by_id = {c["id"]: c for c in r["chunks"]}
            keep_labels = set(getattr(job.checks, "KEEP", ("fact",))) | {"fact"}
            parties, trapped, categories = {}, {}, {}
            if method == "requirements":   # code trap rules (headings, info lines, hedges, ...) before party calls
                from .reqeval import drop_traps, rescue_lists, rescue_strong
                if spec["model"] and config.req_classifier:   # Stage 12 (C2or): add units the classifier is sure of
                    from . import reqclf
                    clf_model = reqclf.load_product(config.root)
                    if clf_model:
                        try:
                            reqclf.add_confident(r, clf_model, reqclf.Embedder(config.host, config.root,
                                                                                clf_model["embed_model"]))
                        except Exception as e:     # embedding model missing / LM Studio error: run without it
                            log_note = f"classifier skipped: {e}"
                            r.setdefault("warnings", []).append(log_note)
                if spec["model"]:                      # M8: shall/must units and list items under a must lead-in
                    r["facts"] = rescue_lists({**r, "facts": rescue_strong(r)})
                    from .reqeval import rescue_list_runs    # Stage 15: leaf items of long lists under a must lead-in
                    r["facts"] = rescue_list_runs(r)
                    from .reqeval import rescue_imperatives   # Stage 17: "Submit ...", "Do not ..." (CV F1 +0.004, 8 docs)
                    r["facts"] = rescue_imperatives(r)
                    rescued = {f["chunk"] for f in r["facts"] if f.get("rescued")}
                    for u in r["units"]:
                        if u["id"] in rescued:
                            u["model_label"], u["label"] = u["label"], "obligation"   # type comes from cue_type
                before = r["facts"]
                r["facts"] = drop_traps(before, r["chunks"])
                # Stage 15: key-date units are NOT added as rows (pool CV with list runs: F1 +0.000); the runner shows
                # them in a Key dates block instead (reqeval.key_dates_block)
                trapped = {f["chunk"]: f["dropped"] for f in before if f.get("dropped")}
            if method == "requirements" and spec["model"]:   # J4: the model picks from the document's parties
                from .reqeval import pick_parties
                pick_parties(r["facts"], r["chunks"], client, config, log, page["source"], 1)
                # Stage 13: the model's pick, else the code rule's subject (pool CV: party 0.69 -> 0.72)
                from .reqeval import code_party
                parties = {f["chunk"]: f.get("party") or code_party(f["quote"]) for f in r["facts"]}
                if config.category_model:              # J5 by the model (default: code rule in the runner)
                    from .reqeval import pick_categories
                    pick_categories(r["facts"], r["chunks"], r["text"], client, config, log, page["source"], 1)
                    categories = {f["chunk"]: f.get("category") for f in r["facts"]}
            claims = {f["chunk"]: f["claim"] for f in r["facts"] if f.get("claim_written")}
            fact_ids = {f["chunk"] for f in r["facts"]}
            cells, table_spans = [], []
            if method == "requirements" and spec["model"]:
                # Stage 16: a roles / RACI table gives one row per duty cell (pool CV: F1 +0.043, policy +0.128;
                # measured on one table document); the sentence splitter's fragments of its rows are dropped
                from .reqeval import roles_table_facts
                cells, table_spans = roles_table_facts(r["chunks"], r["text"])
            for u in r["units"]:
                c = by_id[u["id"]]
                item = {"quote": c["text"], "text": c["text"], "sentence": c["sentence"],
                        "sentence_no": c["sentence_id"], "start": c["start"], "end": c["end"], "label": u["label"]}
                if u["id"] in claims:
                    item["claim"] = claims[u["id"]]
                if method == "requirements" and u["label"] in keep_labels:
                    from .reqeval import cue_type, type_context   # type from the cue rule when there is a cue
                    item["label"] = cue_type(c["text"], u["label"], type_context(c, r["chunks"]))
                    item["party"] = parties.get(u["id"])
                    if u["id"] in categories:
                        item["category"] = categories[u["id"]]
                if method == "requirements" and spec["model"]:
                    # Stage 20: the rows are exactly the facts the scored spec keeps (reqeval P19 / C2or), so a
                    # lead-in added by the classifier or by the full-duty lead-in rule (Stage 18) stays a row
                    keep = u["id"] in fact_ids or u["id"] in trapped
                else:
                    keep = job.checks.keep(u["label"], c["text"]) if hasattr(job.checks, "keep") else u["label"] in keep_labels
                if u["label"] in keep_labels and not keep:
                    item["label"] = "lead_in"          # a requirement label on a list lead-in: shown as dropped
                elif keep and u["id"] in trapped:
                    keep, item["label"] = False, f"trap: {trapped[u['id']]}"
                if any(a <= c["start"] < e for a, e in table_spans):
                    keep, item["label"] = False, "table row (see its cells)"
                (kept if keep else dropped).append(item)
            for f in cells:
                kept.append({"quote": f["quote"], "text": f["quote"], "sentence": f["quote"],
                             "sentence_no": by_id[f["chunk"]]["sentence_id"], "start": f["start"], "end": f["end"],
                             "label": "obligation", "party": f["party"], "rescue": "roles_table"})
            if cells:
                kept.sort(key=lambda x: x["start"])
            units = len(r["units"])
        labels = {}
        for d in dropped:
            labels[d["label"]] = labels.get(d["label"], 0) + 1
        claim_calls = r.get("claim_calls") or []
        return {"method": method, "name": spec["name"], "uses_model": spec["model"],
                "claims": {"calls": len(claim_calls), "written": sum(1 for c in claim_calls if c["claim"]),
                           "echo": sum(1 for c in claim_calls if (c["error"] or "").startswith("echo")),
                           "rejected": sum(1 for c in claim_calls if not c["claim"] and not c["call_failed"]
                                           and not (c["error"] or "").startswith("echo")),
                           "failed": sum(1 for c in claim_calls if c["call_failed"]),
                           "seconds": round(sum(c["seconds"] for c in claim_calls), 2)},
                "prompt_version": prompt_version(job), "unit": "sentences" if method == "sentence_per_call" else "clauses",
                "units": units, "kept": kept, "dropped": dropped, "dropped_by_label": labels,
                "calls": len(r["calls"]) if spec["model"] else 0,
                "errors": sum(c["call_failed"] for c in r["calls"]) + sum(c["facts"] is None and not c["call_failed"]
                                                                       for c in r["calls"]),
                "seconds": seconds, "wall_seconds": round(time.perf_counter() - t0, 2),
                "outputs": [{"prompt": c.get("prompt", ""), "raw": c["raw"], "error": c["error"],
                             "seconds": c["seconds"]} for c in r["calls"]] if spec["model"] else [],
                "_result": r}

    # ----- missing counts -----

    def test_page_match(self, text):
        """(page name, gold) when the text equals a data/pages page (after the same tidying)."""
        config = self.config()
        want = tidy(text)
        for path, gold in gold_pages(config):
            if clean_page(path)["text"] == want:
                return path.name, gold
        return None, None

    @staticmethod
    def match_expected(expected, kept, dropped, threshold=MATCH_THRESHOLD):
        """One-to-one, 60% of the expected fact's words (same rule as new-1to1)."""
        keys = [{"quote": e} for e in expected]
        hits = credit([{"quote": k["quote"]} for k in kept], keys, threshold, one_to_one=True)
        found = {i for h in hits for i in h}
        out = {"expected": len(expected), "found": len(found), "found_facts": [], "labeller_dropped": [],
               "no_clause": [], "kept_but_used": []}
        for i, e in enumerate(expected):
            if i in found:
                fi = next(n for n, h in enumerate(hits) if i in h)
                out["found_facts"].append({"expected": e, "fact": kept[fi]["quote"]})
                continue
            d = [x for x in dropped if gold_overlap(e, x["text"]) >= threshold]
            k = [x for x in kept if gold_overlap(e, x["quote"]) >= threshold]
            if d:
                out["labeller_dropped"].append({"expected": e, "clause": d[0]["text"], "label": d[0]["label"]})
            elif k:
                out["kept_but_used"].append({"expected": e, "fact": k[0]["quote"]})
            else:
                out["no_clause"].append({"expected": e})
        out["missed"] = len(expected) - len(found)
        return out

    def feedback_counts(self, message_id=None):
        counts = {"missed": 0, "wrong": 0}
        if self.feedback_path.exists():
            for line in self.feedback_path.read_text(encoding="utf-8").splitlines():
                r = json.loads(line)
                if message_id is None or r["message_id"] == message_id:
                    counts[r["mark"]] = counts.get(r["mark"], 0) + 1
        return counts

    def mark(self, message_id, clause, label, mark):
        """Append one mark. The file is append-only and is never read back into prompts or rules."""
        if mark not in ("missed", "wrong"):
            raise ValueError("mark must be missed or wrong")
        msg = self.load_message(message_id)
        rec = {"time": dt.datetime.now().isoformat(timespec="seconds"), "message_id": message_id,
               "text": msg["text"], "clause": clause, "label": label, "mark": mark}
        self.feedback_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.feedback_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return self.feedback_counts(message_id)

    # ----- one message -----

    def run_message(self, text, title="", method=DEFAULT_METHOD, compare_all=False, expected=(),
                    model=None, host=None, progress=None, source_url=None):
        if method not in METHODS:
            raise ValueError(f"method must be one of {', '.join(METHODS)}")
        if not text or not text.strip():
            raise ValueError("empty message")
        config = self.config()
        model = model or config.model
        host = host or config.host
        client = self.client or LMStudioClient(host)
        if model != config.model:
            client = _ModelOverride(client, model)
        msg_id = f"{dt.datetime.now():%Y-%m-%dT%H-%M-%S}-{next(self.ids):03d}"
        self.history_dir.mkdir(parents=True, exist_ok=True)
        log = RunLog(self.history_dir / "calls", msg_id)
        page = {"source": title or "pasted text", "title": title or "", "text": tidy(text)}
        order = [method] + ([m for m in METHODS if m != method] if compare_all else [])
        total = sum(unit_count(page["text"], m) for m in order if METHODS[m]["model"])
        done = [0]

        def tick():
            done[0] += 1
            if progress:
                progress(done[0], total)

        counting = CountingClient(client, tick)
        if progress:
            progress(0, total)
        runs = {m: self.run_method(m, page, counting, log) for m in order}
        main = runs[method]

        # vault: the main method's kept facts, then read the notes back so the card matches disk
        try:
            if method == "requirements" and not config.requirements_vault:   # matrix only: no notes (faster)
                written, vault_error = {"source": None, "facts": [], "relink": {}}, None
            else:
                written = self.vault.write_message(page["text"], title, method, main["kept"], main["dropped"],
                                                   use_inferred=config.use_inferred_in_related, source_url=source_url)
                vault_error = None
        except OSError as e:
            written, vault_error = {"source": None, "facts": [], "relink": {}}, f"vault not written: {e}"
        facts = []
        vault = self.vault                      # one Vault (and one config read) for the whole card
        entity_notes = vault.load_entity_notes() if written.get("facts") else {}
        for k, w in itertools.zip_longest(main["kept"], written["facts"], fillvalue={}):
            item = {"quote": k.get("quote"), "claim": k.get("claim"), "sentence": k.get("sentence"),
                    "label": k.get("label"), "party": k.get("party"), "category": k.get("category"), "start": k.get("start"), "title": w.get("title"),
                    "display": w.get("display"), "error": w.get("error") or (vault_error if not w else None)}
            if w.get("title"):
                info = vault.fact_links(w["title"], entity_notes)
                item.update(status=info["status"], links=info["links"], inferred=info["inferred"])
            facts.append(item)

        # review aid (requirements): units not kept that still carry a modal / legal-effect / deadline cue
        review, recommendations = [], []
        if method == "requirements":
            from .reqeval import review_cue, review_lead
            from . import cues
            units = (main.get("_result") or {}).get("chunks") or []
            by_start = {c["start"]: c for c in units}
            for d in main["dropped"]:
                if not d.get("text") or d.get("label", "").startswith("table row"):
                    continue                           # Stage 16: its cells are rows of the matrix already
                unit = by_start.get(d.get("start"))
                cue = review_cue(d["text"], review_lead(unit, units) if unit else None)
                if cue:
                    review.append({"text": d["text"], "start": d.get("start"), "why": d["label"], "cue": cue})
                elif cues.recommendation(d["text"]):    # Stage 15: "should" advice, shown apart, never counted
                    recommendations.append({"text": d["text"], "start": d.get("start")})
            # Stage 15: a kept row whose text did not extract cleanly ("Exhibits B Yȷå C") goes to the review list
            for item in [x for x in facts if cues.unreadable(x["quote"])]:
                facts.remove(item)
                review.append({"text": item["quote"], "start": item.get("start"), "why": "unreadable text",
                               "cue": "check the PDF"})
            review.sort(key=lambda v: (v.get("start") is None, v.get("start") or 0))

        # missed: test page, expected facts
        page_name, gold = self.test_page_match(page["text"])
        test = None
        if gold:
            verify.MODE = "new"
            s = score_page(main["_result"], gold, MATCH_THRESHOLD, one_to_one=True)
            test = {"page": page_name, "split": gold.get("split", "dev"), "found": s["found"], "gold": s["gold"],
                    "missed": s["gold"] - s["found"], "missed_facts": s["missed_facts"],
                    "trapped": s["trapped"], "trapped_facts": s["trapped_facts"]}
        expected = [e.strip() for e in expected if e and e.strip()]
        exp = self.match_expected(expected, main["kept"], main["dropped"]) if expected else None

        segments = self.segments(page["text"], main)
        card = {
            "id": msg_id, "title": title, "method": method, "method_name": main["name"],
            "model": model if METHODS[method]["model"] else None, "prompt_version": main["prompt_version"],
            "facts": facts,
            "review": review,
            "recommendations": recommendations,
            "numbers": {"unit": main["unit"], "units": main["units"], "kept": len(main["kept"]),
                        "dropped": len(main["dropped"]), "dropped_by_label": main["dropped_by_label"],
                        "calls": main["calls"], "errors": main["errors"], "seconds": main["seconds"],
                        "claims": main["claims"]},
            "vault": {"source": written.get("source"), "notes_created": 1 + sum(1 for f in facts if f.get("title"))
                      if written.get("source") else 0, **(written.get("relink") or {}), "error": vault_error,
                      "path": str(self.vault.root), "status_counts": self.vault.status_counts()},
            "compare": [{"method": m, "name": r["name"], "kept": len(r["kept"]), "dropped": len(r["dropped"]),
                         "calls": r["calls"], "seconds": r["seconds"], "uses_model": r["uses_model"]}
                        for m, r in runs.items()] if compare_all else None,
            "test_page": test, "expected": exp, "segments": segments,
            "feedback": self.feedback_counts(msg_id),
        }
        record = {"id": msg_id, "time": dt.datetime.now().isoformat(timespec="seconds"), "text": text,
                  "title": title, "settings": {"method": method, "compare_all": compare_all, "model": model,
                                               "host": host, "expected": expected},
                  "method": method, "model": model, "prompt_version": main["prompt_version"],
                  "outputs": {m: {"outputs": r["outputs"], "kept": r["kept"], "dropped": r["dropped"],
                                  "seconds": r["seconds"], "prompt_version": r["prompt_version"]}
                              for m, r in runs.items()},
                  "calls_log": log.path.relative_to(self.root).as_posix() if log.path.exists() else None,
                  "seconds": main["seconds"], "card": card}
        (self.history_dir / f"{msg_id}.json").write_text(json.dumps(record, ensure_ascii=False, indent=1),
                                                         encoding="utf-8")
        return card

    @staticmethod
    def segments(text, main):
        """The text cut into plain / kept / dropped pieces for highlighting."""
        marks = [(k["start"], k["end"], "kept", "fact") for k in main["kept"] if k.get("end")]
        marks += [(d["start"], d["end"], "dropped", d["label"]) for d in main["dropped"] if d.get("end")]
        marks.sort()
        out, pos = [], 0
        for a, b, kind, label in marks:
            if a < pos:
                continue
            if a > pos:
                out.append({"text": text[pos:a], "kind": "plain"})
            out.append({"text": text[a:b], "kind": kind, "label": label})
            pos = b
        if pos < len(text):
            out.append({"text": text[pos:], "kind": "plain"})
        return out

    # ----- history -----

    def load_message(self, message_id):
        if not re.fullmatch(r"[0-9T\-]+", message_id or ""):
            raise ValueError("bad message id")
        return json.loads((self.history_dir / f"{message_id}.json").read_text(encoding="utf-8"))

    def history(self):
        if not self.history_dir.exists():
            return []
        out = []
        for p in sorted(self.history_dir.glob("*.json")):
            # only message files (<message id>.json with a card); other files in the folder are ignored
            if not re.fullmatch(r"[0-9T\-]+", p.stem):
                continue
            try:
                r = json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            if not isinstance(r, dict) or "card" not in r:
                continue
            card = r["card"]
            # statuses may have changed since: refresh from the notes
            for f in card["facts"]:
                if f.get("title") and (self.vault.folder("facts") / f"{f['title']}.md").exists():
                    info = self.vault.fact_links(f["title"])
                    f.update(status=info["status"], links=info["links"], inferred=info["inferred"])
            card["feedback"] = self.feedback_counts(r["id"])
            out.append({"id": r["id"], "text": r["text"], "title": r["title"], "card": card})
        return out

    # ----- background jobs for the page -----

    def start(self, body):
        if not self.lock.acquire(blocking=False):
            raise RuntimeError("a message is already being processed")
        job_id = f"job{next(self.ids)}"
        state = {"state": "running", "done": 0, "total": 0, "card": None, "error": None}
        self.jobs[job_id] = state

        def progress(done, total):
            state.update(done=done, total=total)

        def work():
            try:
                state["card"] = self.run_message(
                    body.get("text", ""), body.get("title", ""), body.get("method", DEFAULT_METHOD),
                    bool(body.get("compare_all")), body.get("expected") or [], body.get("model") or None,
                    body.get("host") or None, progress)
                state["state"] = "done"
            except Exception as e:  # shown on the page
                state.update(state="error", error=f"{type(e).__name__}: {e}")
            finally:
                self.lock.release()

        threading.Thread(target=work, daemon=True).start()
        return job_id

    def status(self, job_id):
        if job_id not in self.jobs:
            raise ValueError("unknown job")
        return self.jobs[job_id]


class _ModelOverride:
    """Passes a different model name to the wrapped client (page setting)."""

    def __init__(self, client, model):
        self.client, self.model_override = client, model

    def chat(self, model, prompt, schema, temperature):
        return self.client.chat(self.model_override, prompt, schema, temperature)

    def __getattr__(self, name):
        return getattr(self.client, name)
