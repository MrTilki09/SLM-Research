"""Ask mode (ask.py + jobs/answer_question): vault search, the answer checks, the retry, follow-ups,
and the chat API. Fake model and fake embeddings; LM Studio is never contacted."""
import datetime as dt
import json
import shutil
import time
from pathlib import Path

import pytest

from slmresearch import ask
from slmresearch.config import load_config
from slmresearch.jobs import load_job
from slmresearch.vaultgraph import Vault

ROOT = Path(__file__).resolve().parents[1]
CHECKS = load_job(load_config(ROOT / "config.yaml"), "answer_question").checks

BRIDGE = "The Varn Bridge opened in 1911 with a single lane."
CARS = "The Varn Bridge carries about 4,000 cars a day."
LIBRARY = "The Elm Street library has 40,000 books on three floors."
OTHER = "It opened on 26 July 1820 after three years of work."


def project(tmp_path):
    shutil.copytree(ROOT / "jobs", tmp_path / "jobs")
    shutil.copy(ROOT / "config.yaml", tmp_path / "config.yaml")
    return load_config(tmp_path / "config.yaml")


def facts(*quotes):
    return [{"quote": q, "sentence": q, "sentence_no": i + 1, "start": 0, "end": len(q), "label": "fact"}
            for i, q in enumerate(quotes)]


class FakeEmbed:
    """Bridge texts point one way, library texts another, the rest a third; "open" tilts a text a little,
    so "When did the bridge open?" is closest to the bridge's opening."""
    def __call__(self, texts):
        out = []
        for t in texts:
            low = t.lower()
            v = [1.0, 0, 0, 0] if "bridge" in low else [0, 1.0, 0, 0] if "library" in low else [0, 0, 1.0, 0]
            v[3] = 0.3 if "open" in low else 0.0
            out.append(v)
        return out


EMBED = (FakeEmbed(), FakeEmbed())


class Scripted:
    """Answers in order; records the prompts and schemas it was sent."""
    def __init__(self, *answers):
        self.answers, self.prompts, self.schemas = list(answers), [], []

    def chat(self, model, prompt, schema, temperature):
        self.prompts.append(prompt)
        self.schemas.append(schema)
        return json.dumps(self.answers.pop(0))


def vault_with(tmp_path, cfg):
    v = Vault(tmp_path / "vault")
    v.write_message(f"{BRIDGE} {CARS}", "Varn Bridge", "label_clauses", facts(BRIDGE, CARS), [],
                    when=dt.datetime(2026, 1, 1, 10, 0))
    v.write_message(f"{LIBRARY} {OTHER}", "Town news", "label_clauses", facts(LIBRARY, OTHER), [],
                    when=dt.datetime(2026, 1, 1, 11, 0))
    return v


# ----- the code checks -----

def test_check_keeps_a_faithful_sentence_and_removes_added_numbers_and_negations():
    given = {1: BRIDGE, 2: CARS}
    raw = json.dumps({"answerable": True, "sentences": [
        {"text": "The Varn Bridge opened in 1911.", "facts": [1]},
        {"text": "The Varn Bridge carries about 5,000 cars a day.", "facts": [2]},
        {"text": "The Varn Bridge did not open in 1911.", "facts": [1]}]})
    got = CHECKS.check_answer(raw, given)
    assert got["answerable"] and [s["text"] for s in got["sentences"]] == ["The Varn Bridge opened in 1911."]
    why = [r["why"] for r in got["removed"]]
    assert "number not in the cited facts: 5000" in why[0]
    assert "not" in why[1]


def test_check_rejects_outside_words_and_question_premises():
    given = {1: "students attend gym starting at the age of 5"}
    raw = json.dumps({"answerable": True, "sentences": [
        {"text": "Going to the gym is deadly for college students.", "facts": [1]}]})
    got = CHECKS.check_answer(raw, given)
    assert not got["answerable"] and "deadly" in got["removed"][0]["why"]


def test_check_allows_word_forms_and_joining_two_facts():
    given = {1: BRIDGE, 2: CARS}
    raw = json.dumps({"answerable": True, "sentences": [
        {"text": "The Varn Bridge, opened in 1911, carries about 4,000 cars a day.", "facts": [1, 2]}]})
    assert CHECKS.check_answer(raw, given)["answerable"]


def test_check_needs_a_given_fact_number_and_the_exact_shape():
    raw = json.dumps({"answerable": True, "sentences": [{"text": "The Varn Bridge opened in 1911.", "facts": [9]}]})
    got = CHECKS.check_answer(raw, {1: BRIDGE})
    assert not got["answerable"] and got["removed"][0]["why"] == "cites no given fact"
    assert CHECKS.check_answer('{"answer": "x"}', {1: BRIDGE})["error"].startswith("schema")
    assert CHECKS.check_answer("not json", {1: BRIDGE})["error"].startswith("not JSON")


# ----- search -----

def test_load_facts_skips_junk_and_duplicates(tmp_path):
    cfg = project(tmp_path)
    v = vault_with(tmp_path, cfg)
    v.write_message(f"{BRIDGE} Retrieved 19 September 2010.", "Copy", "label_clauses",
                    facts(BRIDGE, "Retrieved 19 September 2010."), [], when=dt.datetime(2026, 1, 2, 9, 0))
    got = ask.load_facts(v)
    texts = [f["text"] for f in got]
    assert texts.count(BRIDGE) == 1 and not any(t.startswith("Retrieved") for t in texts)
    assert {f["source"] for f in got} >= {"Varn Bridge 2026-01-01 1000", "Town news 2026-01-01 1100"}


def test_search_merges_meaning_and_words(tmp_path):
    cfg = project(tmp_path)
    all_facts = ask.load_facts(vault_with(tmp_path, cfg))
    top, note = ask.search(all_facts, "How many cars cross the Varn Bridge?", cfg, top_k=2, embed=EMBED)
    assert note == "" and top[0]["text"] == CARS and top[0]["by"] == "meaning + words"


def test_search_falls_back_to_words_when_embeddings_fail(tmp_path):
    cfg = project(tmp_path)
    all_facts = ask.load_facts(vault_with(tmp_path, cfg))

    def broken(texts):
        raise ConnectionError("no embedding model")
    top, note = ask.search(all_facts, "How many books does the library have?", cfg, top_k=1, embed=(broken, broken))
    assert top[0]["text"] == LIBRARY and "keywords only" in note


def test_follow_ups_are_searched_with_the_previous_question():
    assert ask.search_text("and how busy is it?", "When did the Varn Bridge open?") == \
        "When did the Varn Bridge open? and how busy is it?"
    assert ask.search_text("How many books does the library have?", "When did the Varn Bridge open?") == \
        "How many books does the library have?"
    assert ask.search_text("and how busy is it?", None) == "and how busy is it?"


def test_a_one_word_question_that_names_its_subject_is_a_new_topic():
    prev = "what is The Islamic world separated from the Arab world."
    for q in ["what is afyon?", "What's Afyon", "Afyon?", "tell me about afyon", "who was Brown?"]:
        assert ask.search_text(q, prev) == q
    for q in ["how tall?", "when?", "what year?", "how many floors?", "what is it?"]:
        assert ask.search_text(q, prev) == f"{prev} {q}"     # no subject of its own: still a follow-up


def test_word_search_matches_a_longer_name_that_starts_with_the_word():
    docs = ["The word afyon means opium in Turkish here.",
            "Afyonkarahisar is linked to all the major towns in Turkey.",
            "The Islamic world was left permanently divided.",
            "The bridge carries about 4,000 cars a day."]
    s = ask.BM25(docs).scores("afyon")
    assert s[0] > s[1] > 0 and s[2] == 0 and s[3] == 0      # exact word first, the longer name next
    assert ask.BM25(docs).scores("bri")[3] == 0               # short words do not prefix-match


def test_source_label_drops_the_time_but_not_for_pastes():
    assert ask.source_label("Samuel Brown (Royal Navy officer) 2026-10-21 1510") == "Samuel Brown (Royal Navy officer)"
    assert ask.source_label("pasted.txt 2026-12-16 1404") == "pasted text 2026-12-16 1404"


# ----- the whole answer -----

def test_answer_cites_facts_limits_numbers_and_logs(tmp_path):
    cfg = project(tmp_path)
    v = vault_with(tmp_path, cfg)
    model = Scripted({"answerable": True, "sentences": [{"text": "The Varn Bridge opened in 1911.", "facts": [1]}]})
    r = ask.answer(v, cfg, "When did the Varn Bridge open?", model, top_k=3, log_dir=tmp_path / "log", embed=EMBED)
    assert r["answerable"] and r["sentences"] == [{"text": "The Varn Bridge opened in 1911.", "facts": [1]}]
    assert r["facts"][0]["text"] == BRIDGE and r["facts"][0]["cited"]
    assert "(from: Varn Bridge) " + BRIDGE in model.prompts[0]
    enum = model.schemas[0]["properties"]["sentences"]["items"]["properties"]["facts"]["items"]["enum"]
    assert enum == [1, 2, 3]
    assert len(list((tmp_path / "log").glob("*.json"))) == 1


def test_answer_retries_once_when_every_sentence_fails(tmp_path):
    cfg = project(tmp_path)
    v = vault_with(tmp_path, cfg)
    wrong = {"answerable": True, "sentences": [{"text": "The Varn Bridge opened on 26 July 1820.", "facts": [2]}]}
    right = {"answerable": True, "sentences": [{"text": "The Varn Bridge opened in 1911.", "facts": [1]}]}
    model = Scripted(wrong, right)
    r = ask.answer(v, cfg, "When did the Varn Bridge open?", model, top_k=4, embed=EMBED)
    assert len(model.prompts) == 2 and "Your last answer was rejected" in model.prompts[1]
    assert r["answerable"] and r["first_try"]["removed"]


def test_no_direct_answer_falls_back_to_what_the_facts_say(tmp_path):
    cfg = project(tmp_path)
    v = vault_with(tmp_path, cfg)
    none = {"answerable": False, "sentences": []}
    order = [f["text"] for f in ask.search(ask.load_facts(v), "Why should I visit the Varn Bridge?", cfg, 4, EMBED)[0]]
    n_bridge, n_library = order.index(BRIDGE) + 1, order.index(LIBRARY) + 1
    related = {"subject": "Varn Bridge", "sentences": [
        {"text": BRIDGE, "facts": [n_bridge]}, {"text": LIBRARY, "facts": [n_library]}]}
    model = Scripted(none, related)
    r = ask.answer(v, cfg, "Why should I visit the Varn Bridge?", model, top_k=4, embed=EMBED)
    assert len(model.prompts) == 2 and "No fact below answers the question directly" in model.prompts[1]
    assert model.schemas[1]["properties"]["sentences"]["minItems"] == 1      # the model must try
    assert not r["answerable"] and r["partial"]
    assert [s["text"] for s in r["sentences"]] == [BRIDGE]
    assert any('does not name "Varn Bridge"' in x["why"] for x in r["related"]["removed"])  # the library fact


def test_no_direct_and_no_related_answer_says_so(tmp_path):
    cfg = project(tmp_path)
    v = vault_with(tmp_path, cfg)
    # the model must write something; the facts do not name Peru and the "subject" is not in the question
    for related in ({"subject": "Peru", "sentences": [{"text": LIBRARY, "facts": [1, 2, 3, 4]}]},
                    {"subject": "library", "sentences": [{"text": LIBRARY, "facts": [1, 2, 3, 4]}]}):
        model = Scripted({"answerable": False, "sentences": []}, related)
        r = ask.answer(v, cfg, "What is the capital of Peru?", model, top_k=4, embed=EMBED)
        assert not r["answerable"] and not r.get("partial") and r["sentences"] == []
        assert r["related"]["removed"]


def test_subject_matches_a_longer_name():
    assert ask.mentions("Afyonkarahisar is linked to all the major towns in Turkey.", "Afyon")
    assert not ask.mentions("Süleyman established a capital at Edirne.", "France")


def test_question_frame_words_are_not_search_words():
    assert ask.terms("explain to me why I should travel there") == ["travel"]


def test_answer_says_so_when_the_vault_is_empty(tmp_path):
    cfg = project(tmp_path)
    r = ask.answer(Vault(tmp_path / "empty"), cfg, "When did the Varn Bridge open?", Scripted(), embed=EMBED)
    assert r["facts_in_vault"] == 0 and not r["answerable"] and r["raw"] is None
    with pytest.raises(ValueError):
        ask.answer(Vault(tmp_path / "empty"), cfg, "   ", Scripted(), embed=EMBED)


# ----- chat API -----

def test_chat_ask_mode_answers_from_the_vault(tmp_path, monkeypatch):
    from slmresearch.web import App
    cfg = project(tmp_path)
    vault_with(tmp_path, cfg)
    monkeypatch.setattr(ask, "embedder", lambda config, prefix: FakeEmbed())
    model = Scripted({"answerable": True, "sentences": [{"text": "The Elm Street library has 40,000 books.", "facts": [1]}]})
    app = App(tmp_path / "config.yaml", model)
    with pytest.raises(ValueError):
        app.chat_send({"input": "  ", "mode": "ask"})
    start = app.chat_send({"input": "How many books does the library have?", "mode": "ask", "previous": "x"})
    assert start["mode"] == "ask" and start["kind"] == "question"
    for _ in range(200):
        s = app.chat_status(start["job"])
        if s["state"] != "running":
            break
        time.sleep(0.05)
    assert s["state"] == "done", s["error"]
    assert s["result"]["sentences"][0]["text"] == "The Elm Street library has 40,000 books."
    assert list((tmp_path / "runs" / "ask").glob("*.json"))
