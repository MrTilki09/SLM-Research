"""Stage 2 project vault: source, fact and entity notes, links made by code, approval status,
relink and check. Lives next to Stage 1's vault/inbox/, which this module never touches.

vault/sources/  Source - <title> <YYYY-MM-DD HHMM>.md   the pasted text + its facts
vault/facts/    <first six words> (<source-slug> <nn>).md one kept clause, status unreviewed
vault/entities/ <Canonical Name>.md                       a name shared by 2+ facts

Only text between <!-- auto:start --> and <!-- auto:end --> is ever rewritten after a note is
created (by relink), apart from the single `status:` line (approve / reject)."""
import datetime as dt
import json
import copy
import functools
import re
from collections import Counter
from pathlib import Path

import yaml

from .chunker import split_sentences

AUTO_START, AUTO_END = "<!-- auto:start -->", "<!-- auto:end -->"
AUTO_BLOCK = re.compile(re.escape(AUTO_START) + r".*?" + re.escape(AUTO_END), re.S)
LINK = re.compile(r"\[\[([^\[\]|#]+)(?:[#|][^\[\]]*)?\]\]")
STATUSES = ("unreviewed", "approved", "rejected")
FOLDERS = ("sources", "facts", "entities")

# ---------- safe text ----------

BAD_NAME_CHARS = re.compile(r'[\\/:*?"<>|#^\[\]{}\x00-\x1f]')
RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


def safe_text(text):
    """Pasted text is data: it may not create links or a frontmatter fence in a note."""
    text = text.replace("[[", "[ [").replace("]]", "] ]")
    return re.sub(r"(?m)^(\s*)---", r"\1- - -", text)


def safe_name(text, limit=90):
    name = BAD_NAME_CHARS.sub(" ", safe_text(text))
    name = re.sub(r"\s+", " ", name).strip(" .")[:limit].strip(" .")
    if not name or name.lower() in RESERVED:
        name = f"note {name}".strip()
    return name


def slug(text, words=4):
    parts = re.findall(r"[a-z0-9]+", text.lower())[:words]
    return "-".join(parts) or "text"


LINK_FIELDS = ("source", "sources")  # values made by code from sanitised note titles


def yaml_str(value, code_link=False):
    """A one-line YAML string (JSON strings are valid YAML). Text from the page is made safe;
    a link written by code (to a sanitised title) is kept as a link."""
    text = str(value) if code_link else safe_text(str(value))
    return json.dumps(re.sub(r"\s+", " ", text).strip(), ensure_ascii=False)


def frontmatter(fields):
    lines = ["---"]
    for key, value in fields.items():
        link = key in LINK_FIELDS
        if isinstance(value, list):
            if not value:
                lines.append(f"{key}: []")
            elif key == "tags":
                lines.append(f"{key}: [{', '.join(value)}]")
            else:
                lines.append(f"{key}:")
                lines += [f"  - {yaml_str(v, link)}" for v in value]
        elif isinstance(value, bool):
            lines.append(f"{key}: {'true' if value else 'false'}")
        elif key in ("status", "type", "date", "method", "label") or isinstance(value, int):
            lines.append(f"{key}: {value}")
        else:
            lines.append(f"{key}: {yaml_str(value, link)}")
    return "\n".join(lines + ["---"]) + "\n"


def read_note(path):
    """(frontmatter dict or None, body text). None when the frontmatter does not parse."""
    text = Path(path).read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n?", text, re.S)
    if not m:
        return None, text
    meta = _parse_frontmatter(m.group(1))
    return (copy.deepcopy(meta) if isinstance(meta, dict) else None), text[m.end():]


@functools.lru_cache(maxsize=20000)
def _parse_frontmatter(block):
    """YAML parse, cached by the frontmatter text itself (so it can never be stale): relink reads every
    note many times and YAML parsing was ~30% of a run. Callers get a deep copy."""
    try:
        return yaml.load(block, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))   # libyaml when present
    except yaml.YAMLError:
        return None


# ---------- entities (code, no model) ----------

CONNECTORS = {"of", "the", "de", "von"}
MONTHS = {"january", "february", "march", "april", "may", "june", "july", "august", "september",
          "october", "november", "december", "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep",
          "sept", "oct", "nov", "dec"}
WEEKDAYS = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
            "mon", "tue", "tues", "wed", "thu", "thur", "thurs", "fri", "sat", "sun"}
STOP = {"the", "a", "an", "it", "its", "this", "that", "these", "those", "he", "she", "they", "we",
        "i", "you", "his", "her", "their", "our", "my", "your", "in", "on", "at", "by", "for", "from",
        "to", "of", "and", "but", "or", "if", "when", "while", "after", "before", "as", "with",
        "some", "many", "most", "all", "each", "every", "no", "not", "do", "does", "there", "here",
        "however", "also", "then", "so", "yes"}
TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9'’\-]*|[0-9][A-Za-z0-9.,\-]*|\S")


def _word(tok):
    return re.sub(r"['’]s$", "", tok)


def _is_cap(tok):
    return tok[0].isalpha() and tok[0].isupper()


def entity_candidates(text):
    """[(surface, start, end)] for names in `text` (rules in NOTES.md, Stage 2)."""
    sentences = split_sentences(text)
    tokens_all = []  # (token, start, end, sentence_start_flag)
    for s0, s1 in sentences:
        first = True
        for m in TOKEN.finditer(text, s0, s1):
            tok = m.group()
            if not tok[0].isalnum():
                if tok not in "\"'“‘(":  # an opening quote keeps the next word sentence-initial
                    first = False
                tokens_all.append((tok, m.start(), m.end(), False, True))
                continue
            tokens_all.append((tok, m.start(), m.end(), first, False))
            first = False
    # capitalised words seen anywhere that is not a sentence start
    cap_elsewhere = {_word(t).lower() for t, _, _, first, punct in tokens_all if not punct and not first and _is_cap(t)}

    runs, cur = [], []
    for i, (tok, a, b, first, punct) in enumerate(tokens_all):
        gap_ok = not cur or text[cur[-1][2]:a] == " "
        if not punct and _is_cap(tok) and gap_ok:
            cur.append((tok, a, b, first))
            continue
        nxt = tokens_all[i + 1] if i + 1 < len(tokens_all) else None
        if (cur and not punct and tok in CONNECTORS and gap_ok and nxt and not nxt[4]
                and _is_cap(nxt[0]) and text[b:nxt[1]] == " "):
            cur.append((tok, a, b, first))
            continue
        if cur:
            runs.append(cur)
        cur = [(tok, a, b, first)] if not punct and _is_cap(tok) else []
    if cur:
        runs.append(cur)

    out = []
    for run in runs:
        while run and (run[-1][0] in CONNECTORS):
            run = run[:-1]
        while run and (_word(run[0][0]).lower() in STOP):   # leading "The", "In", "Some", ...
            run = run[1:]
        if not run:
            continue
        words = [_word(t) for t, *_ in run]
        lower = [w.lower() for w in words]
        if all(w in STOP or w in MONTHS or w in WEEKDAYS for w in lower):
            continue
        if len(words) == 1 and (lower[0] in MONTHS or lower[0] in WEEKDAYS):
            continue
        if len(words) == 1 and run[0][3] and lower[0] not in cap_elsewhere:
            continue  # a lone capitalised word at a sentence start
        out.append((" ".join(words), run[0][1], run[-1][2]))
    return out


def entities_in(candidates, start, end):
    """Surface forms of candidates inside [start, end), first-seen order, no repeats."""
    seen, out = set(), []
    for name, a, b in candidates:
        if a >= start and b <= end and name.lower() not in seen:
            seen.add(name.lower())
            out.append(name)
    return out


# ---------- possible entities (inferred, code, no model) ----------

DEFINITE = re.compile(r"\bthe ([a-z][a-z\-]*)")       # lowercase "the" + a lowercase word
PRONOUNS = {"it", "this", "these", "they", "its"}


def sentence_index(sentences, pos):
    """Index of the sentence span holding character `pos`, or None."""
    if pos is None:
        return None
    for i, (a, b) in enumerate(sentences):
        if a <= pos < b:
            return i
    return None


def inferred_entities(text, candidates, sentences, start, end, certain):
    """(names, via phrases) for one clause text[start:end] (rules in NOTES.md, Stage 2 follow-up).
    Pronoun start: first word it/this/these/they/its -> the one entity of the previous sentence.
    Definite noun: "the <noun>" -> the most recent candidate before the clause whose last word is <noun>.
    Names the clause already has for certain are never inferred."""
    names, via, have = [], [], {e.lower() for e in certain}

    def add(name, phrase):
        if name.lower() not in have:
            have.add(name.lower())
            names.append(name)
            via.append(phrase)

    clause = text[start:end]
    first = re.match(r"[A-Za-z]+", clause)
    if first and first.group().lower() in PRONOUNS:
        si = sentence_index(sentences, start)
        if si:  # there is a previous sentence
            prev = entities_in(candidates, *sentences[si - 1])
            if len(prev) == 1:
                add(prev[0], first.group())
    for m in DEFINITE.finditer(clause):
        best = None
        for name, a, b in candidates:          # text order: the last match is the most recent
            if b <= start and name.split()[-1].lower() == m.group(1).lower():
                best = name
        if best:
            add(best, m.group(0))
    return names, via


# ---------- readable fragments ----------

def readable(text, sentences, fact):
    """{"fragment", "sentence", "bold": (a, b) | None, "mid"} for one kept fact.
    A fragment has fewer than 4 words or does not start at the start of its parent sentence."""
    quote, start, end = fact["quote"], fact.get("start"), fact.get("end")
    si = sentence_index(sentences, start)
    if si is not None and end:
        s0, s1 = sentences[si]
        sentence, bold, mid = text[s0:s1], (start - s0, min(end, s1) - s0), start > s0
    else:
        sentence = fact.get("sentence") or quote
        k = sentence.find(quote)
        bold, mid = ((k, k + len(quote)) if k >= 0 else None), k > 0
    return {"fragment": len(quote.split()) < 4 or mid, "sentence": sentence, "bold": bold, "mid": mid}


def bold_markdown(sentence, bold):
    """The sentence on one line with sentence[a:b] in **bold**; each piece made safe separately."""
    flat = lambda t: safe_text(re.sub(r"\s+", " ", t))
    if not bold:
        return flat(sentence).strip()
    a, b = bold
    return (flat(sentence[:a]) + "**" + flat(sentence[a:b]).strip() + "**" + flat(sentence[b:])).strip()


# ---------- the vault ----------

class Vault:
    def __init__(self, root):
        self.root = Path(root)

    def folder(self, name):
        return self.root / name

    def ensure(self):
        for f in FOLDERS:
            self.folder(f).mkdir(parents=True, exist_ok=True)

    def all_notes(self):
        return sorted(self.root.rglob("*.md")) if self.root.exists() else []

    def titles(self):
        return {p.stem: p for p in self.all_notes()}

    def find(self, title):
        for p in self.all_notes():
            if p.stem == title:
                return p
        return None

    def unique_title(self, folder, title, existing=None):
        """existing: a set of lowercase titles to check (and add the new title to) instead of listing the
        vault again; a message writing hundreds of notes then stays linear."""
        taken = existing if existing is not None else {p.stem.lower() for p in self.all_notes()}
        candidate, n = title, 2
        while candidate.lower() in taken:
            candidate, n = f"{title} ({n})", n + 1
        if existing is not None:
            existing.add(candidate.lower())
        return candidate

    # ----- writing one message -----

    def write_message(self, text, title, method, facts, dropped, when=None, use_inferred=False, source_url=None):
        """facts: [{"quote", "sentence", "sentence_no", "start", "end", "label"}] in page order.
        dropped: [{"text", "label"}]. Writes the source note and one fact note per fact, then relinks.
        Returns {"source": title, "facts": [{"title", "display"} | {"error"}], "relink": stats}."""
        self.ensure()
        when = when or dt.datetime.now()
        head = safe_name(title) if title and title.strip() else safe_name(" ".join(text.split()[:6]))
        taken = {p.stem.lower() for p in self.all_notes()}
        src_title = self.unique_title("sources", f"Source - {head} {when:%Y-%m-%d %H%M}", taken)
        src_slug = f"{slug(head)}-{when:%Y%m%d-%H%M}"
        candidates = entity_candidates(text)
        sentences = split_sentences(text)
        written = []
        for n, f in enumerate(facts, 1):
            words = " ".join(f["quote"].split()[:6])
            r = readable(text, sentences, f)
            claim = f.get("claim") if f.get("claim") and f.get("claim") != f["quote"] else None
            if claim:      # a checked standalone claim (write_claims) names the note
                words = " ".join(claim.split()[:6])
            elif r["mid"]:   # cut from the middle: lead with the sentence's first words
                words = " ".join(r["sentence"].split()[:3]) + " … " + words
            fact_title = self.unique_title("facts", safe_name(f"{words} ({src_slug} {n:02d})", 120), taken)
            display = {"text": r["sentence"] if r["fragment"] else f["quote"],
                       "bold": list(r["bold"]) if r["fragment"] and r["bold"] else None, "fragment": r["fragment"]}
            certain = entities_in(candidates, f["start"], f["end"]) if f.get("end") else []
            inferred, via = (inferred_entities(text, candidates, sentences, f["start"], f["end"], certain)
                             if f.get("end") else ([], []))
            try:
                meta = {"title": fact_title, "type": "fact", "tags": ["slm", "fact"],
                        "summary": f["quote"], "status": "unreviewed", "date": f"{when:%Y-%m-%d}",
                        "sources": [f"[[{src_title}]]"], "method": method, "label": f.get("label") or "fact",
                        "source": f"[[{src_title}]]", "created": when.isoformat(timespec="seconds"),
                        "order": n, "sentence_no": int(f.get("sentence_no") or 0),
                        "entities": certain, "inferred": inferred, "inferred_via": via,
                        "fragment": r["fragment"]}
                if claim:
                    meta.update(summary=claim, claim=claim)
                if source_url:     # the link the document was fetched from (run with a URL)
                    meta["source_url"] = source_url
                claim_line = f"**Claim:** {safe_text(claim)}\n\n" if claim else ""
                if r["fragment"]:
                    body = (f"# {fact_title}\n\n{claim_line}> {bold_markdown(r['sentence'], r['bold'])}\n\n"
                            f"**Quote:** {safe_text(f['quote'])}\n\n{AUTO_START}\n{AUTO_END}\n")
                else:
                    body = (f"# {fact_title}\n\n> {safe_text(f['quote'])}\n\n**Sentence:** {safe_text(f['sentence'])}\n\n"
                            f"{AUTO_START}\n{AUTO_END}\n")
                (self.folder("facts") / f"{fact_title}.md").write_text(frontmatter(meta) + "\n" + body, encoding="utf-8")
                written.append({"title": fact_title, "quote": f["quote"], "display": display})
            except OSError as e:
                written.append({"title": None, "quote": f["quote"], "display": display,
                                "error": f"could not write note: {e}"})
        fence = "`" * max(3, 1 + max((len(m) for m in re.findall(r"`+", text)), default=0))
        not_kept = "\n".join(f"- {safe_text(d['text'])} ({d['label']})" for d in dropped) or "- none"
        src_meta = {"title": src_title, "type": "source", "tags": ["slm", "source"],
                    "summary": " ".join(text.split()[:20]), "status": "current", "date": f"{when:%Y-%m-%d}",
                    "sources": [], "method": method, "created": when.isoformat(timespec="seconds")}
        if source_url:
            src_meta["source_url"] = source_url
        src_body = (f"# {src_title}\n\n{fence}text\n{safe_text(text.strip())}\n{fence}\n\n"
                    f"## Facts\n{AUTO_START}\n{AUTO_END}\n\n## Not kept\n{not_kept}\n")
        (self.folder("sources") / f"{src_title}.md").write_text(frontmatter(src_meta) + "\n" + src_body, encoding="utf-8")
        stats = self.relink(use_inferred=use_inferred)
        return {"source": src_title, "facts": written, "relink": stats}

    # ----- loading -----

    def load_facts(self):
        facts = []
        for p in sorted(self.folder("facts").glob("*.md")) if self.folder("facts").exists() else []:
            meta, _ = read_note(p)
            if meta is None:
                continue
            src = LINK.search(str(meta.get("source", "")))
            facts.append({"title": p.stem, "path": p, "status": meta.get("status", "unreviewed"),
                          "source": src.group(1) if src else "", "sentence_no": meta.get("sentence_no", 0),
                          "order": meta.get("order", 0), "created": str(meta.get("created", "")),
                          "entities": list(meta.get("entities") or []),
                          "inferred": [str(x) for x in meta.get("inferred") or []],
                          "inferred_via": [str(x) for x in meta.get("inferred_via") or []]})
        facts.sort(key=lambda f: (f["created"], f["source"], f["order"]))
        return facts

    def load_entity_notes(self):
        """{lowercase name or alias: note title}"""
        out = {}
        for p in sorted(self.folder("entities").glob("*.md")) if self.folder("entities").exists() else []:
            meta, _ = read_note(p)
            out[p.stem.lower()] = p.stem
            for a in (meta or {}).get("aliases") or []:
                out.setdefault(str(a).lower(), p.stem)
        return out

    # ----- relink -----

    def relink(self, use_inferred=False):
        """Regenerate every auto block from the notes' frontmatter. Writes a file only if its
        auto block changed, so a second run leaves every file identical. Inferred (possible)
        entities are always listed in their own section; they count for Related only when
        use_inferred is true, and never create entity notes."""
        if not self.root.exists():
            return {"files_changed": 0, "entity_notes_created": 0, "links": 0, "certain_entity_links": 0,
                    "inferred_links": 0, "inferred_mentions": 0, "same_sentence_links": 0,
                    "related_links": 0, "entity_notes": 0, "use_inferred": bool(use_inferred)}
        facts = self.load_facts()
        live = [f for f in facts if f["status"] != "rejected"]
        # canonical names: most common surface form among live facts, first seen on a tie
        forms = {}
        for f in live:
            for e in f["entities"]:
                forms.setdefault(e.lower(), []).append(e)
        entity_notes = self.load_entity_notes()
        taken = {p.stem.lower() for p in self.all_notes()}
        created = 0
        for key, surfaces in forms.items():
            mentions = sum(1 for f in live if key in {e.lower() for e in f["entities"]})
            if key in entity_notes or mentions < 2:
                continue
            counts = Counter(surfaces)
            # most common form; on a tie prefer one that is not all capitals (datelines), then first seen
            canonical = max(counts, key=lambda s: (counts[s], not s.isupper(), -surfaces.index(s)))
            title = self.unique_title("entities", safe_name(canonical), taken)
            aliases = sorted({s for s in surfaces if s != title})
            meta = {"title": title, "type": "entity", "tags": ["slm", "entity"],
                    "summary": f"Name shared by facts: {canonical}", "status": "current",
                    "date": f"{dt.date.today():%Y-%m-%d}", "sources": [], "aliases": aliases}
            self.ensure()
            (self.folder("entities") / f"{title}.md").write_text(
                frontmatter(meta) + f"\n# {title}\n\n## Facts\n{AUTO_START}\n{AUTO_END}\n", encoding="utf-8")
            created += 1
            entity_notes[key] = title
            for a in aliases:
                entity_notes.setdefault(a.lower(), title)

        def ents(f):
            out = []
            for e in f["entities"]:
                t = entity_notes.get(e.lower())
                if t and t not in out:
                    out.append(t)
            return out

        def inferred(f):   # [(name, via, entity note title or None)]
            via = f["inferred_via"] + [""] * (len(f["inferred"]) - len(f["inferred_via"]))
            return [(name, v, entity_notes.get(name.lower())) for name, v in zip(f["inferred"], via)]

        fact_ents = {f["title"]: ents(f) for f in facts}
        fact_inf = {f["title"]: inferred(f) for f in facts}
        related_ents = {t: e + ([n for _, _, n in fact_inf[t] if n and n not in e] if use_inferred else [])
                        for t, e in fact_ents.items()}
        rank = {f["title"]: i for i, f in enumerate(facts)}
        changed = links = 0
        n_certain = n_inferred = n_mentions = n_same = n_related = 0
        for f in facts:
            if f["status"] == "rejected":
                same, related = [], []
            else:
                same = [g["title"] for g in live if g is not f and g["source"] == f["source"]
                        and g["sentence_no"] and g["sentence_no"] == f["sentence_no"]]
                scored = []
                for g in live:
                    if g is f or g["title"] in same:   # already linked under Same sentence
                        continue
                    shared = [e for e in related_ents[f["title"]] if e in related_ents[g["title"]]]
                    if shared:
                        scored.append((-len(shared), rank[g["title"]], g["title"], shared))
                related = [(t, sh) for _, _, t, sh in sorted(scored)[:5]]
            block = ["## Entities"] + ([f"- [[{e}]]" for e in fact_ents[f["title"]]] or ["- _none_"])
            inf = fact_inf[f["title"]]
            block += ["## Possible entities (inferred)"] + (
                [(f"- [[{note}]]" if note else f"- {safe_text(name)} (no note)") + f" - via {yaml_str(v)}"
                 for name, v, note in inf] or ["- _none_"])
            block += ["## Same sentence"] + ([f"- [[{t}]]" for t in same] or ["- _none_"])
            block += ["## Related"] + ([f"- [[{t}]] - shares " + ", ".join(f"[[{e}]]" for e in sh)
                                        for t, sh in related] or ["- _none_"])
            n_inf_links = sum(1 for _, _, note in inf if note)
            links += len(fact_ents[f["title"]]) + n_inf_links + len(same) + sum(1 + len(sh) for _, sh in related)
            n_certain += len(fact_ents[f["title"]])
            n_inferred += n_inf_links
            n_mentions += len(inf)
            n_same += len(same)
            n_related += len(related)
            changed += self._set_block(f["path"], block)
        for key_title in set(entity_notes.values()):
            path = self.folder("entities") / f"{key_title}.md"
            members = [f["title"] for f in live if key_title in fact_ents[f["title"]]]
            changed += self._set_block(path, [f"- [[{t}]]" for t in members] or ["- _none_"])
        for p in sorted(self.folder("sources").glob("*.md")) if self.folder("sources").exists() else []:
            members = [f for f in facts if f["source"] == p.stem]
            changed += self._set_block(p, [f"- [[{f['title']}]] ({f['status']})" for f in members] or ["- _none_"])
        return {"files_changed": changed, "entity_notes_created": created, "links": links,
                "certain_entity_links": n_certain, "inferred_links": n_inferred, "inferred_mentions": n_mentions,
                "same_sentence_links": n_same, "related_links": n_related,
                "entity_notes": len(set(entity_notes.values())), "use_inferred": bool(use_inferred)}

    @staticmethod
    def _set_block(path, lines):
        if not Path(path).exists():
            return 0
        text = Path(path).read_text(encoding="utf-8")
        new_block = AUTO_START + "\n" + "\n".join(lines) + "\n" + AUTO_END
        new = AUTO_BLOCK.sub(lambda _: new_block, text, count=1)
        if new != text:
            Path(path).write_text(new, encoding="utf-8")
            return 1
        return 0

    # ----- what a fact links to (read back from disk) -----

    def fact_links(self, title, entity_notes=None):
        """entity_notes: load_entity_notes() of the caller, when it asks for many facts at once."""
        p = self.folder("facts") / f"{title}.md"
        meta, body = read_note(p)
        block = AUTO_BLOCK.search(body)
        groups, current = {"source": [], "entities": [], "inferred": [], "same sentence": [], "related": []}, None
        names = {"possible entities (inferred)": "inferred"}
        src = LINK.search(str((meta or {}).get("source", "")))
        if src:
            groups["source"].append(src.group(1))
        for line in (block.group(0).splitlines() if block else []):
            if line.startswith("## "):
                current = line[3:].strip().lower()
                current = names.get(current, current)
            elif current in groups:
                found = LINK.findall(line)
                if found:
                    groups[current].append(found[0])
        inferred = []   # every possible entity, linked or not: {"name", "via", "note"}
        notes = entity_notes if entity_notes is not None else self.load_entity_notes()
        via = [str(x) for x in (meta or {}).get("inferred_via") or []]
        for i, name in enumerate(str(x) for x in (meta or {}).get("inferred") or []):
            note = notes.get(name.lower())
            inferred.append({"name": name, "via": via[i] if i < len(via) else "",
                             "note": note if note and note in groups["inferred"] else None})
        return {"status": (meta or {}).get("status"), "links": groups, "inferred": inferred}

    # ----- approval -----

    def set_status(self, title, status):
        """Change only the frontmatter `status:` line of one fact note."""
        if status not in STATUSES:
            raise ValueError(f"status must be one of {', '.join(STATUSES)}")
        p = self.folder("facts") / f"{safe_name(title, 200)}.md"
        if p.stem != title or not p.exists():
            raise ValueError(f"no fact note called {title!r}")
        text = p.read_text(encoding="utf-8")
        m = re.match(r"---\n.*?\n---\n", text, re.S)
        if not m:
            raise ValueError("note has no frontmatter")
        head = re.sub(r"(?m)^status: .*$", f"status: {status}", m.group(0), count=1)
        p.write_text(head + text[m.end():], encoding="utf-8")
        return status

    def status_counts(self):
        counts = Counter(f["status"] for f in self.load_facts())
        return {s: counts.get(s, 0) for s in STATUSES}

    # ----- check -----

    def check(self):
        notes = self.all_notes()
        problems, stems = [], Counter(p.stem.lower() for p in notes)
        titles = {p.stem for p in notes}
        bad_links, no_fm, no_source, unlinked = [], [], [], []
        for p in notes:
            meta, body = read_note(p)
            rel = p.relative_to(self.root).as_posix()
            if meta is None:
                no_fm.append(rel)
            text = p.read_text(encoding="utf-8")
            for target in LINK.findall(text):
                if target.strip() not in titles:
                    bad_links.append(f"{rel} -> [[{target}]]")
            if p.parent.name == "facts" and meta:
                src = LINK.search(str(meta.get("source", "")))
                src_path = self.folder("sources") / f"{src.group(1)}.md" if src else None
                if not src_path or not src_path.exists():
                    no_source.append(rel)
                block = AUTO_BLOCK.search(body)
                if not block or not LINK.search(block.group(0)):
                    unlinked.append(p.stem)
        dupes = [s for s, n in stems.items() if n > 1]
        ok = not (bad_links or no_fm or no_source or dupes)
        return {"ok": ok, "notes": len(notes), "broken_links": bad_links, "duplicate_names": dupes,
                "bad_frontmatter": no_fm, "facts_without_source": no_source, "facts_without_links": unlinked}
