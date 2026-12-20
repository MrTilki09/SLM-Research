"""Connect the vault: find facts that mean the same thing, add detail to each other, or disagree,
across every source in the vault. Called by the chat page's "Connect vault" button.

1. Names: the usual relink (vaultgraph.Vault.relink) - entity notes, Same sentence, Related.
2. Meaning: every live fact's claim is embedded (nomic, "clustering: " prefix, cached in cache/).
   Each fact keeps its `top_k` closest facts above `min_similarity` (same sentence of the same source
   is skipped: those are already linked). On one-topic vaults almost everything is close, so the
   embedding only picks candidates; it never decides.
3. The model (job match_facts) labels each candidate pair from a closed list: same / adds_detail /
   contradicts / related / unrelated. Code checks the answer (jobs/match_facts/checks.py).
   Identical text is "same" without a model call. Answers are cached per pair of texts.
4. Each fact note gets a "## Matches" block between <!-- match:start --> and <!-- match:end -->
   (outside relink's auto block, so the two never overwrite each other), and vault/Connections.md
   lists contradictions first, then same facts, then added detail, then related.
"""
import datetime as dt
import hashlib
import json
import re
import threading
import time
from pathlib import Path

import numpy as np

from .jobs import LMStudioClient, load_job, parallel_map
from .reqclf import Embedder
from .vaultgraph import AUTO_END, LINK, frontmatter, read_note

MATCH_START, MATCH_END = "<!-- match:start -->", "<!-- match:end -->"
MATCH_BLOCK = re.compile(r"\n*" + re.escape(MATCH_START) + r".*?" + re.escape(MATCH_END) + r"\n?", re.S)
PREFIX = "clustering: "
SHOWN = ("contradicts", "same", "adds_detail", "related")      # "unrelated" is never written
WORDS = {"same": "same fact", "adds_detail": "adds detail", "contradicts": "contradicts", "related": "related"}
REPORT = "Connections"
QUOTE = re.compile(r"^> (.+)$", re.M)
# page furniture the cleaner sometimes keeps as a "fact" (wiki citation lines, maintenance tags):
# "Retrieved 19 September 2010." vs "Retrieved 26 May 2010." is not a contradiction
JUNK = re.compile(r"^(retrieved|archived|accessed|use (british|american|australian|canadian) english|"
                  r"use (dmy|mdy) dates|isbn|doi|pmid|pmc)\b", re.I)
MONTHS = {"january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december", "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec"}
STAMP = re.compile(r"\s+\d{4}-\d{2}-\d{2} \d{4}(?: \(\d+\))?$")


def is_junk(claim):
    """Citation lines, bare dates ("- 29 November 2018") and map coordinates: fewer than three real words."""
    words = [w for w in re.findall(r"[^\W\d_]{2,}", claim) if w.lower() not in MONTHS]
    return len(words) < 3 or bool(JUNK.match(claim.strip(" -'\"([↑")))


GENERIC_NAMES = {"pasted.txt"}     # every chat paste is called this: the name says nothing about the text


def source_key(source):
    """'Source - test.txt 2026-12-07 1321' -> 'test.txt': the same document read at another time.
    Generic names (a chat paste) keep their time stamp: two pastes are two documents."""
    name = re.sub(r"^Source - ", "", source or "")
    key = STAMP.sub("", name).lower()
    return name.lower() if key in GENERIC_NAMES else key


def norm(text):
    return " ".join(str(text).lower().split()).strip(" .;:,")


def claim_of(meta, body):
    m = QUOTE.search(body or "")
    return (m.group(1) if m else str((meta or {}).get("summary", ""))).strip()


def load_claims(vault, min_words=4):
    """Live, whole facts with a claim of at least `min_words` words."""
    out = []
    folder = vault.folder("facts")
    for p in sorted(folder.glob("*.md")) if folder.exists() else []:
        meta, body = read_note(p)
        if not meta or meta.get("status") == "rejected" or meta.get("fragment") is True:
            continue
        claim = claim_of(meta, body)
        if len(claim.split()) < min_words or is_junk(claim):
            continue
        src = LINK.search(str(meta.get("source", "")))
        out.append({"title": p.stem, "path": p, "claim": claim, "source": src.group(1) if src else "",
                    "sentence_no": meta.get("sentence_no", 0)})
    return out


def candidate_pairs(facts, vectors, top_k=3, min_similarity=0.88, max_pairs=3000):
    """[(i, j, similarity)] with i < j, closest first. Each fact proposes up to top_k neighbours."""
    if len(facts) < 2:
        return []
    E = np.asarray(vectors, dtype=np.float32)
    E /= np.maximum(np.linalg.norm(E, axis=1, keepdims=True), 1e-9)
    S = E @ E.T
    np.fill_diagonal(S, -1)
    key = [(f["source"], f["sentence_no"]) for f in facts]
    best = {}
    for i in range(len(facts)):
        row = S[i]
        taken = 0
        for j in np.argsort(-row):
            j = int(j)
            sim = float(row[j])
            if sim < min_similarity or taken >= top_k:
                break
            if key[i] == key[j] and key[i][1]:        # same sentence of the same source: already linked
                continue
            a, b = min(i, j), max(i, j)
            best[(a, b)] = max(best.get((a, b), -1.0), sim)
            taken += 1
    pairs = sorted(((a, b, s) for (a, b), s in best.items()), key=lambda t: -t[2])
    return pairs[:max_pairs]


class Judge:
    """The match_facts job with a per-pair cache (cache/matches-<model>.json)."""

    def __init__(self, config, client=None):
        self.config = config
        self.job = load_job(config, "match_facts")
        self.client = client or LMStudioClient(config.host)
        self.model = self.job.settings(config)["model"]
        self.version = hashlib.sha1((self.job.prompt + json.dumps(self.job.schema)).encode()).hexdigest()[:8]
        self.path = Path(config.root) / "cache" / f"matches-{self.model.replace('/', '_')}.json"
        self.cache = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
        self.lock = threading.Lock()
        self.calls = self.errors = 0

    def key(self, a, b):
        x, y = sorted((norm(a), norm(b)))
        return hashlib.sha1(f"{self.version}\n{x}\n{y}".encode("utf-8")).hexdigest()

    def __call__(self, a, b):
        """-> {"relation", "note"}: note says when code (not the model) decided or changed it."""
        if norm(a) == norm(b):
            return {"relation": "same", "note": "identical text"}
        k = self.key(a, b)
        with self.lock:
            if k in self.cache:
                return self.cache[k]
        s = self.job.settings(self.config)
        prompt = self.job.prompt.replace("{a}", a).replace("{b}", b)
        try:
            raw = self.client.chat(s["model"], prompt, self.job.schema, s["temperature"])
            rel, note = self.job.checks.relation(raw, a, b)
        except Exception as e:      # LM Studio down: not cached, so the next run asks again
            with self.lock:
                self.errors += 1
            return {"relation": None, "note": f"model call failed: {e}"}
        out = {"relation": rel, "note": note or ""}
        with self.lock:
            self.calls += 1
            if rel:
                self.cache[k] = out
            else:
                self.errors += 1
        return out

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.cache, ensure_ascii=False), encoding="utf-8")


def set_match_block(path, lines):
    """Put `lines` in the note's match block (right after relink's auto block); no lines removes it.
    Returns 1 if the file changed."""
    text = Path(path).read_text(encoding="utf-8")
    base = MATCH_BLOCK.sub("\n", text).rstrip("\n") + "\n"
    if lines:
        block = MATCH_START + "\n## Matches (by meaning)\n" + "\n".join(lines) + "\n" + MATCH_END + "\n"
        if AUTO_END in base:
            head, tail = base.split(AUTO_END, 1)
            new = head + AUTO_END + "\n" + block + tail.lstrip("\n")
        else:
            new = base + "\n" + block
    else:
        new = base
    if new != text:
        Path(path).write_text(new, encoding="utf-8")
        return 1
    return 0


def connect(vault, config, client=None, progress=None, top_k=3, min_similarity=0.88, max_pairs=3000,
            relink=True, use_inferred=False):
    """The whole "Connect vault" run. progress(done, total, stage) is called as it goes."""
    t0 = time.time()
    say = progress or (lambda *a: None)
    say(0, 0, "linking names")
    names = vault.relink(use_inferred=use_inferred) if relink else None
    everything = load_claims(vault)
    # identical claims (the same document read twice, or the same line in two sources) form one group;
    # only the first of each group is compared by meaning, and every member shows the group's matches
    groups_by_text = {}
    for f in everything:
        groups_by_text.setdefault(norm(f["claim"]), []).append(f)
    facts = [g[0] for g in groups_by_text.values()]
    members = {n: groups_by_text[norm(f["claim"])] for n, f in enumerate(facts)}
    say(0, len(facts), "reading meaning")
    vectors = Embedder(config.host, config.root, prefix=PREFIX)([f["claim"] for f in facts]) if facts else []
    pairs = candidate_pairs(facts, vectors, top_k, min_similarity, max_pairs)
    judge = Judge(config, client)
    done = [0]
    lock = threading.Lock()
    say(0, len(pairs), "comparing pairs")

    def one(pair):
        i, j, sim = pair
        r = judge(facts[i]["claim"], facts[j]["claim"])
        with lock:
            done[0] += 1
            say(done[0], len(pairs), "comparing pairs")
        return {"a": i, "b": j, "similarity": round(sim, 3), **r}

    results = parallel_map(one, pairs, judge.client, getattr(config, "workers", 8))
    judge.save()
    failed = [r for r in results if r["relation"] is None]
    if pairs and len(failed) == len(pairs):
        raise RuntimeError(f"every model call failed; is LM Studio running with {judge.model} loaded? "
                           f"({failed[0]['note']})")

    # ----- write the notes -----
    say(len(pairs), len(pairs), "writing notes")
    order = {r: n for n, r in enumerate(SHOWN)}
    per_fact = {}
    kept = [r for r in results if r["relation"] in SHOWN]
    for r in kept:
        per_fact.setdefault(r["a"], []).append((r, r["b"]))
        per_fact.setdefault(r["b"], []).append((r, r["a"]))
    changed = 0
    for n, rep_fact in enumerate(facts):
        rows = sorted(per_fact.get(n, []), key=lambda t: (order[t[0]["relation"]], -t[0]["similarity"]))[:8]
        for f in members[n]:
            lines = []
            for twin in [m for m in members[n] if m is not f][:5]:
                again = source_key(twin["source"]) == source_key(f["source"])
                lines.append(f"- [[{twin['title']}]] - " + ("same text, same document read again" if again
                                                             else f"same text in [[{twin['source']}]]"))
            for r, other in rows:
                g = facts[other]
                where = (f" - other source [[{g['source']}]]"
                         if g["source"] and source_key(g["source"]) != source_key(f["source"]) else "")
                lines.append(f"- [[{g['title']}]] - {WORDS[r['relation']]} ({r['similarity']:.2f}){where}")
            changed += set_match_block(f["path"], lines)
    live = {f["title"] for f in everything}   # rejected / short / junk facts lose any old match block
    for p in sorted(vault.folder("facts").glob("*.md")) if vault.folder("facts").exists() else []:
        if p.stem not in live and MATCH_START in p.read_text(encoding="utf-8"):
            changed += set_match_block(p, [])

    def item(r):
        a, b = facts[r["a"]], facts[r["b"]]
        return {"relation": r["relation"], "similarity": r["similarity"], "note": r["note"],
                "cross_source": source_key(a["source"]) != source_key(b["source"]),
                "a": {"title": a["title"], "claim": a["claim"], "source": a["source"]},
                "b": {"title": b["title"], "claim": b["claim"], "source": b["source"]}}

    items = sorted((item(r) for r in kept), key=lambda x: (not x["cross_source"], -x["similarity"]))
    groups = {rel: [x for x in items if x["relation"] == rel] for rel in SHOWN}
    counts = {rel: len(groups[rel]) for rel in SHOWN}
    counts["unrelated"] = sum(1 for r in results if r["relation"] == "unrelated")
    counts["failed"] = len(failed)
    cross = {rel: sum(1 for x in groups[rel] if x["cross_source"]) for rel in SHOWN}
    dupes = [{"claim": g[0]["claim"], "titles": [m["title"] for m in g],
              "sources": sorted({m["source"] for m in g}),
              "reread": len({source_key(m["source"]) for m in g}) == 1}
             for g in groups_by_text.values() if len(g) > 1]
    dupes.sort(key=lambda d: -len(d["titles"]))
    report_path = write_report(vault, groups, counts, cross, len(everything), len(pairs), dupes)
    return {"facts": len(everything), "distinct_facts": len(facts), "duplicate_groups": len(dupes),
            "duplicate_notes": sum(len(d["titles"]) - 1 for d in dupes), "pairs": len(pairs), "model_calls": judge.calls, "counts": counts,
            "cross_source": cross, "files_changed": changed, "names": names,
            "seconds": round(time.time() - t0, 1), "report": str(report_path), "report_title": REPORT,
            "settings": {"top_k": top_k, "min_similarity": min_similarity, "max_pairs": max_pairs},
            "groups": {rel: groups[rel][:40] for rel in SHOWN}, "duplicates": dupes[:40]}


def write_report(vault, groups, counts, cross, n_facts, n_pairs, dupes=()):
    titles = {"contradicts": "Contradictions (check these)", "same": "Same fact",
              "adds_detail": "Adds detail", "related": "Related"}
    meta = {"title": REPORT, "type": "report", "tags": ["slm", "connections"],
            "summary": "Facts across the vault that match by meaning (made by Connect vault)",
            "status": "current", "date": f"{dt.date.today():%Y-%m-%d}", "sources": []}
    out = [frontmatter(meta), f"\n# {REPORT}\n",
           f"Made {dt.datetime.now():%Y-%m-%d %H:%M} from {n_facts} facts and {n_pairs} close pairs. "
           "Embeddings only found the candidates; the model picked each relation from a closed list. "
           "Nothing here has been checked by a person yet.\n",
           "| relation | pairs | across sources |", "|---|---|---|"]
    out += [f"| {WORDS[r]} | {counts[r]} | {cross[r]} |" for r in SHOWN]
    out.append(f"\nSame text more than once: {len(dupes)} groups "
               f"({sum(len(d['titles']) - 1 for d in dupes)} extra notes; most are the same document read again).")
    for rel in SHOWN:
        rows = groups[rel][: (60 if rel == "related" else 300)]
        out.append(f"\n## {titles[rel]}\n")
        if not rows:
            out.append("- _none_")
        for x in rows:
            tag = " - other source" if x["cross_source"] else ""
            out.append(f"- [[{x['a']['title']}]] <-> [[{x['b']['title']}]] ({x['similarity']:.2f}){tag}")
        if len(groups[rel]) > len(rows):
            out.append(f"- ... and {len(groups[rel]) - len(rows)} more (see each fact's Matches block)")
    out.append("\n## Same text more than once\n")
    out += [f"- {len(d['titles'])}x " + ("(same document read again) " if d["reread"] else "") +
            ", ".join(f"[[{t}]]" for t in d["titles"][:6]) for d in list(dupes)[:150]] or ["- _none_"]
    vault.root.mkdir(parents=True, exist_ok=True)
    path = vault.root / f"{REPORT}.md"
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    return path


# ----- clean-up: older reads of the same document -----

def archive_rereads(vault, archive_dir, dry_run=True):
    """For each document read more than once (same source_key), keep the newest read and move every older
    read - its source note and all its fact notes - to archive_dir (outside the vault). An older read is moved
    only if every one of its claims is also in the newest read, so no fact is lost; otherwise it stays and is
    listed under "kept_because_unique". Nothing is deleted; manifest.json says where each file came from.
    Run relink (and Connect) afterwards so the remaining notes stop linking to the moved ones."""
    facts = []
    folder = vault.folder("facts")
    for p in sorted(folder.glob("*.md")) if folder.exists() else []:
        meta, body = read_note(p)
        src = LINK.search(str((meta or {}).get("source", "")))
        facts.append({"path": p, "source": src.group(1) if src else "", "claim": norm(claim_of(meta, body))})
    reads = {}
    for p in sorted(vault.folder("sources").glob("*.md")) if vault.folder("sources").exists() else []:
        reads.setdefault(source_key(p.stem), []).append(p.stem)
    plan = {"documents": [], "kept_because_unique": [], "sources": 0, "facts": 0}
    moves = []
    for key, names in sorted(reads.items()):
        if len(names) < 2:
            continue
        stamp = lambda n: (STAMP.search(n).group(0) if STAMP.search(n) else "")
        newest = max(names, key=stamp)
        newest_claims = {f["claim"] for f in facts if f["source"] == newest}
        doc = {"document": key, "kept": newest, "archived": []}
        for old in sorted(set(names) - {newest}):
            mine = [f for f in facts if f["source"] == old]
            unique = [f for f in mine if f["claim"] not in newest_claims]
            if unique:
                plan["kept_because_unique"].append({"source": old, "unique_facts": len(unique)})
                continue
            doc["archived"].append({"source": old, "facts": len(mine)})
            moves.append(vault.folder("sources") / f"{old}.md")
            moves += [f["path"] for f in mine]
            plan["sources"] += 1
            plan["facts"] += len(mine)
        if doc["archived"]:
            plan["documents"].append(doc)
    plan["archive_dir"] = str(archive_dir)
    if dry_run or not moves:
        return plan
    archive_dir = Path(archive_dir)
    moved = []
    for src in moves:
        dest = archive_dir / src.parent.name / src.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            raise FileExistsError(f"already in the archive: {dest}")
        src.replace(dest)
        moved.append({"from": str(src), "to": str(dest)})
    manifest = {"made": dt.datetime.now().isoformat(timespec="seconds"),
                "kept": {d["document"]: d["kept"] for d in plan["documents"]}, "moved": moved,
                "undo": "move each 'to' back to its 'from', then press Connect vault (or run relink)"}
    (archive_dir / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
    plan["moved"] = len(moved)
    return plan
