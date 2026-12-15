"""Connect vault (vaultmatch.py): candidates, the match_facts checks, note blocks, duplicates.
Fake model and fake embeddings; LM Studio is never contacted."""
import datetime as dt
import json
import shutil
from pathlib import Path

import numpy as np

from slmresearch import vaultmatch
from slmresearch.config import load_config
from slmresearch.jobs import load_job
from slmresearch.vaultgraph import Vault

ROOT = Path(__file__).resolve().parents[1]
CHECKS = load_job(load_config(ROOT / "config.yaml"), "match_facts").checks


def project(tmp_path):
    shutil.copytree(ROOT / "jobs", tmp_path / "jobs")
    shutil.copy(ROOT / "config.yaml", tmp_path / "config.yaml")
    return load_config(tmp_path / "config.yaml")


class FakeEmbedder:
    """Facts about bridges point one way, creatine another: close pairs stay inside a topic."""
    def __init__(self, *a, **k):
        pass

    def __call__(self, texts):
        out = []
        for i, t in enumerate(texts):
            base = np.array([1.0, 0, 0]) if "bridge" in t.lower() else np.array([0, 1.0, 0])
            out.append(list(base + np.array([0, 0, 0.01 * (i % 3)])))
        return out


class FakeModel:
    parallel_safe = False

    def __init__(self, answers):
        self.answers, self.prompts = answers, []

    def chat(self, model, prompt, schema, temperature):
        self.prompts.append(prompt)
        a = prompt.split("Fact A: ")[-1].split("\n")[0]
        b = prompt.split("Fact B: ")[-1].split("\n")[0]
        for (x, y), rel in self.answers.items():
            if {x, y} == {a, b}:
                return json.dumps({"relation": rel})
        return json.dumps({"relation": "unrelated"})


def facts(*quotes):
    return [{"quote": q, "sentence": q, "sentence_no": i + 1, "start": 0, "end": len(q), "label": "fact"}
            for i, q in enumerate(quotes)]


def test_junk_lines_are_not_compared():
    assert vaultmatch.is_junk("Retrieved 19 September 2010.")
    assert vaultmatch.is_junk("- 29 November 2018")
    assert vaultmatch.is_junk("Coordinates: 55°45′09″N 2°06′25″W")
    assert not vaultmatch.is_junk("The bridge opened in 1820.")


def test_source_key_ignores_the_time_stamp():
    assert vaultmatch.source_key("Source - test.txt 2026-12-07 1321") == "test.txt"
    assert vaultmatch.source_key("Source - test.txt 2026-12-07 1338 (2)") == "test.txt"


def test_same_needs_the_same_numbers():
    assert CHECKS.relation('{"relation": "same"}', "opened in 1820", "opened in 1824") == \
        ("related", "code: 'same' but the numbers differ")
    assert CHECKS.relation('{"relation": "same"}', "opened in 1820", "was opened in 1820") == ("same", None)
    assert CHECKS.relation('{"relation": "maybe"}', "a", "b")[0] is None


def test_candidates_skip_the_same_sentence_and_keep_top_k():
    fs = [{"source": "S", "sentence_no": 1}, {"source": "S", "sentence_no": 1}, {"source": "T", "sentence_no": 1}]
    v = [[1, 0], [1, 0.01], [1, 0.02]]
    pairs = vaultmatch.candidate_pairs(fs, v, top_k=3, min_similarity=0.5)
    assert {(a, b) for a, b, _ in pairs} == {(0, 2), (1, 2)}


def test_connect_writes_match_blocks_report_and_groups_duplicates(tmp_path, monkeypatch):
    cfg = project(tmp_path)
    vault = Vault(tmp_path / "vault")
    a, b = "The Union Chain Bridge opened in 1820.", "The Union Chain Bridge was opened to traffic in 1820."
    c, d = "Creatine increases muscle strength in adults.", "Creatine had no effect on muscle strength in adults."
    vault.write_message(f"{a} {c}", "Doc one", "label_clauses", facts(a, c), [], when=dt.datetime(2026, 1, 1, 10, 0))
    vault.write_message(f"{b} {d}", "Doc two", "label_clauses", facts(b, d), [], when=dt.datetime(2026, 1, 1, 11, 0))
    vault.write_message(a, "Doc one", "label_clauses", facts(a), [], when=dt.datetime(2026, 1, 2, 10, 0))  # read again
    monkeypatch.setattr(vaultmatch, "Embedder", FakeEmbedder)
    model = FakeModel({(a, b): "same", (c, d): "contradicts"})
    r = vaultmatch.connect(vault, cfg, model, min_similarity=0.5)

    assert r["facts"] == 5 and r["distinct_facts"] == 4
    assert r["duplicate_groups"] == 1 and r["duplicates"][0]["reread"] is True
    assert r["counts"]["same"] == 1 and r["counts"]["contradicts"] == 1
    assert r["groups"]["contradicts"][0]["cross_source"] is True
    assert not any(f"Fact A: {a}\nFact B: {a}" in p for p in model.prompts)   # identical copies never sent

    notes = {p.stem: p.read_text(encoding="utf-8") for p in vault.folder("facts").glob("*.md")}
    with_a = [t for t, text in notes.items() if f"> {a}" in text]
    assert len(with_a) == 2
    for t in with_a:   # both copies: link to the other copy and to the matching fact of Doc two
        assert "same text, same document read again" in notes[t]
        assert "- same fact (" in notes[t] and "other source [[Source - Doc two" in notes[t]
    c_note = next(text for text in notes.values() if f"> {c}" in text)
    assert "- contradicts (" in c_note
    assert (tmp_path / "vault" / "Connections.md").exists()
    assert vault.check()["broken_links"] == []

    # a second run is cached (no new model calls) and leaves every note as it was
    before = {p: p.read_text(encoding="utf-8") for p in vault.folder("facts").glob("*.md")}
    model.prompts.clear()
    r2 = vaultmatch.connect(vault, cfg, model, min_similarity=0.5)
    assert model.prompts == [] and r2["files_changed"] == 0
    assert before == {p: p.read_text(encoding="utf-8") for p in vault.folder("facts").glob("*.md")}

    # relink rewrites only its own block: the match blocks survive
    vault.relink()
    assert all(vaultmatch.MATCH_START in p.read_text(encoding="utf-8") for p in before if "1820" in before[p])


def test_rejected_fact_loses_its_match_block(tmp_path, monkeypatch):
    cfg = project(tmp_path)
    vault = Vault(tmp_path / "vault")
    a, b = "The Union Chain Bridge opened in 1820.", "The Union Chain Bridge was opened to traffic in 1820."
    vault.write_message(a, "Doc one", "label_clauses", facts(a), [], when=dt.datetime(2026, 1, 1, 10, 0))
    vault.write_message(b, "Doc two", "label_clauses", facts(b), [], when=dt.datetime(2026, 1, 1, 11, 0))
    monkeypatch.setattr(vaultmatch, "Embedder", FakeEmbedder)
    model = FakeModel({(a, b): "same"})
    vaultmatch.connect(vault, cfg, model, min_similarity=0.5)
    first = next(p for p in vault.folder("facts").glob("*.md") if f"> {a}" in p.read_text(encoding="utf-8"))
    assert vaultmatch.MATCH_START in first.read_text(encoding="utf-8")
    vault.set_status(first.stem, "rejected")
    vaultmatch.connect(vault, cfg, model, min_similarity=0.5)
    assert vaultmatch.MATCH_START not in first.read_text(encoding="utf-8")


def test_archive_rereads_moves_older_reads_and_keeps_unique_ones(tmp_path):
    vault = Vault(tmp_path / "vault")
    a, b, c = "The Union Chain Bridge opened in 1820.", "It spans the River Tweed.", "It was restored in 2023."
    vault.write_message(f"{a} {b}", "doc.txt", "label_clauses", facts(a, b), [], when=dt.datetime(2026, 1, 1, 10, 0))
    vault.write_message(f"{a} {b} {c}", "doc.txt", "label_clauses", facts(a, b, c), [], when=dt.datetime(2026, 1, 1, 11, 0))
    vault.write_message(f"{a} {c}", "doc.txt", "label_clauses", facts(a, c), [], when=dt.datetime(2026, 1, 1, 12, 0))
    vault.write_message(a, "pasted.txt", "label_clauses", facts(a), [], when=dt.datetime(2026, 1, 1, 9, 0))
    vault.write_message(b, "pasted.txt", "label_clauses", facts(b), [], when=dt.datetime(2026, 1, 1, 9, 30))
    archive = tmp_path / "archive"
    plan = vaultmatch.archive_rereads(vault, archive, dry_run=True)
    assert not archive.exists()
    # 10:00 read is fully inside the newest (12:00)? no: it has b, which 12:00 lacks -> kept
    assert plan["kept_because_unique"] == [{"source": "Source - doc.txt 2026-01-01 1000", "unique_facts": 1},
                                           {"source": "Source - doc.txt 2026-01-01 1100", "unique_facts": 1}]
    assert plan["sources"] == 0          # two pastes are two documents, never merged by name

    vault.write_message(f"{a} {b} {c}", "doc.txt", "label_clauses", facts(a, b, c), [], when=dt.datetime(2026, 1, 1, 13, 0))
    plan = vaultmatch.archive_rereads(vault, archive, dry_run=False)
    assert plan["sources"] == 3 and plan["facts"] == 7 and plan["moved"] == 10
    left = sorted(p.stem for p in vault.folder("sources").glob("*.md"))
    assert left == ["Source - doc.txt 2026-01-01 1300", "Source - pasted.txt 2026-01-01 0900",
                    "Source - pasted.txt 2026-01-01 0930"]
    manifest = json.loads((archive / "manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["moved"]) == 10 and all(Path(m["to"]).exists() for m in manifest["moved"])
    vault.relink()
    assert vault.check()["broken_links"] == []
