"""Writes Obsidian notes, only ever into vault/inbox/."""
import datetime as dt
import re
from pathlib import Path


def note_path(inbox, source):
    inbox = Path(inbox).resolve()
    name = Path(source).stem
    path = (inbox / f"{name}.md").resolve()
    if path.parent != inbox or not re.fullmatch(r"[\w.\- ]+", name) or name.startswith("."):
        raise ValueError(f"refusing to write outside vault/inbox: {source!r}")
    return path


def fact_lines(facts):
    lines = []
    for f in facts:
        lines += [f"- {f['claim']}", f"  - quote: \"{f['quote']}\"", f"  - chunk: {f['chunk']}"]
        if f.get("sentence"):  # label_clauses: the clause's parent sentence
            lines.append(f"  - sentence: \"{f['sentence']}\"")
    return lines


def render_note(source, title, facts, when=None):
    when = when or dt.datetime.now().isoformat(timespec="seconds")
    return "\n".join(["---", f"source: {source}", f"extracted_at: {when}", "status: unreviewed",
                      "---", f"# {title}", "", *fact_lines(facts)]) + "\n"


def write_note(inbox, source, title, facts, when=None):
    """Creates the note, or, if it exists, appends only facts whose quote is not
    already in it, so hand edits are never overwritten. Returns (path, added)."""
    path = note_path(inbox, source)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(render_note(source, title, facts, when), encoding="utf-8")
        return path, len(facts)
    existing = path.read_text(encoding="utf-8")
    new = [f for f in facts if f"  - quote: \"{f['quote']}\"" not in existing]
    if new:
        sep = "" if existing.endswith("\n") else "\n"
        path.write_text(existing + sep + "\n".join(fact_lines(new)) + "\n", encoding="utf-8")
    return path, len(new)
