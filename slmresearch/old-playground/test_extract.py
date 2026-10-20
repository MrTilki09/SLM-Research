import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import extract  # noqa: E402

JOB = extract.load_job()
SETTINGS = dict(JOB.meta["defaults"], model="fake")


class FakeClient:
    """Returns canned outputs in order, one per call. Never touches the network."""
    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.prompts = []

    def chat(self, model, prompt, schema, temperature):
        self.prompts.append(prompt)
        return self.outputs.pop(0)


def facts_json(*pairs):
    return json.dumps({"facts": [{"claim": c, "quote": q} for c, q in pairs]})


# ---------- chunker ----------

TEXT = " ".join(f"w{i}" for i in range(1, 101))  # 100 distinct words


def test_chunker_keeps_all_text_and_limits():
    chunks = extract.chunk_text(TEXT, 30, 5)
    seen = set()
    for c in chunks:
        ws = c["text"].split()
        assert len(ws) <= 30
        seen.update(ws)
    assert seen == set(TEXT.split())
    assert chunks[-1]["text"].split()[-1] == "w100"


def test_chunker_overlap():
    chunks = extract.chunk_text(TEXT, 30, 5)
    for a, b in zip(chunks, chunks[1:]):
        assert a["text"].split()[-5:] == b["text"].split()[:5]


def test_chunker_keeps_original_whitespace_and_whole_mode():
    text = "one  two\nthree four"
    assert extract.chunk_text(text, 3, 1)[0]["text"] == "one  two\nthree"
    assert extract.chunk_text(TEXT, 30, 5, whole=True)[0]["text"] == TEXT
    assert len(extract.chunk_text("short text", 250, 30)) == 1


# ---------- quote check ----------

CHUNK = "The main instrument is a 1.2-metre reflecting telescope,\ninstalled in 1958."


@pytest.mark.parametrize("quote", [
    "a 1.2-metre reflecting telescope",
    "A 1.2-METRE Reflecting Telescope",          # different case
    "reflecting   telescope,  installed in 1958",  # extra spaces / newline in source
])
def test_quote_check_passes(quote):
    assert JOB.checks.check_fact({"claim": "x", "quote": quote}, CHUNK) is None
    assert extract.find_quote(CHUNK, quote) is not None


@pytest.mark.parametrize("quote", ["a 1.5-metre reflecting telescope", "installed in 1959"])
def test_quote_check_fails_changed_word(quote):
    assert JOB.checks.check_fact({"claim": "x", "quote": quote}, CHUNK) == "quote not found in chunk"


def test_empty_claim_rejected():
    assert JOB.checks.check_fact({"claim": " ", "quote": "installed in 1958"}, CHUNK) == "empty claim"


def test_highlight_span_points_at_original_text():
    s, e = extract.find_quote(CHUNK, "TELESCOPE, installed")
    assert CHUNK[s:e] == "telescope,\ninstalled"


def test_schema_rejects_bad_shapes():
    assert JOB.checks.parse_output("not json", JOB.schema)[0] is None
    assert JOB.checks.parse_output('{"facts": [{"claim": "a"}]}', JOB.schema)[0] is None
    assert JOB.checks.parse_output('{"facts": [], "summary": "x"}', JOB.schema)[0] is None
    assert JOB.checks.parse_output('{"facts": [{"claim": "a", "quote": "b", "x": 1}]}', JOB.schema)[0] is None
    assert JOB.checks.parse_output('{"facts": []}', JOB.schema) == ([], None)


# ---------- matcher ----------

def test_matcher_good_pair():
    gold = "founded in 1931 by the astronomer Ingrid Vasquez-Holm"
    produced = "It was founded in 1931 by the astronomer Ingrid Vasquez-Holm"
    assert extract.gold_overlap(gold, produced) >= 0.6


def test_matcher_unrelated_pair():
    assert extract.gold_overlap("It employs 23 staff", "closed to the public every January") < 0.6


# ---------- votes ----------

def test_vote_keeps_two_of_three_drops_one_of_three():
    a = {"claim": "A", "quote": "the telescope was installed in 1958"}
    b = {"claim": "B", "quote": "it employs 23 staff"}
    runs = [[a, b], [a], [dict(a, claim="A again")]]
    kept = extract.vote(runs, 0.6, min_votes=2)
    assert [f["quote"] for f in kept] == [a["quote"]]


def test_vote_through_pipeline(tmp_path):
    good = facts_json(("x", "installed in 1958"))
    other = facts_json(("y", "a 1.2-metre reflecting telescope"))
    client = FakeClient([good, good, other])
    res = extract.run_pipeline(CHUNK, "", dict(SETTINGS, votes=3), JOB, client, runs_dir=tmp_path)
    assert [f["quote"] for f in res["chunks"][0]["facts"]] == ["installed in 1958"]
    assert len(client.prompts) == 3


# ---------- vault ----------

def test_vault_note_shape(tmp_path):
    facts = [{"claim": "It employs 23 staff", "quote": "It employs 23 staff", "chunk": 1}]
    path, n = extract.save_to_vault("01-halden-ridge-observatory.txt", facts,
                                    inbox=tmp_path / "vault" / "inbox", when="2026-10-19T10:00:00")
    assert path == (tmp_path / "vault" / "inbox" / "01-halden-ridge-observatory.md").resolve()
    assert path.read_text(encoding="utf-8") == (
        "---\n"
        "source: 01-halden-ridge-observatory.txt\n"
        "extracted_at: 2026-10-19T10:00:00\n"
        "status: unreviewed\n"
        "---\n"
        "# 01-halden-ridge-observatory.txt\n"
        "\n"
        "- It employs 23 staff\n"
        "  - quote: \"It employs 23 staff\"\n"
        "  - chunk: 1\n")


def test_vault_pasted_text_name(tmp_path):
    path, _ = extract.save_to_vault(None, [{"claim": "c", "quote": "q", "chunk": 1}], inbox=tmp_path)
    assert path.name == "pasted-text.md"
    assert "source: pasted text\n" in path.read_text(encoding="utf-8")


@pytest.mark.parametrize("name", ["../evil", "..\\evil", "sub/x", "/etc/passwd", "C:\\x", ".hidden", ""])
def test_vault_refuses_outside_inbox(tmp_path, name):
    with pytest.raises(ValueError):
        extract.vault_path(name, tmp_path)


def test_vault_appends_only_new_facts(tmp_path):
    f1 = {"claim": "a", "quote": "qa", "chunk": 1}
    f2 = {"claim": "b", "quote": "qb", "chunk": 1}
    extract.save_to_vault("p.txt", [f1], inbox=tmp_path)
    _, n = extract.save_to_vault("p.txt", [f1, f2], inbox=tmp_path)
    text = (tmp_path / "p.md").read_text(encoding="utf-8")
    assert n == 1 and text.count("qa") == 1 and text.count("qb") == 1 and text.count("---") == 2


# ---------- pipeline ----------

PAGE = ("The Halden Ridge Observatory sits on a granite spur 1,840 metres above sea level. "
        "It employs 23 staff. The observatory is closed to the public every January.")
GOLD = {"page": "test.txt",
        "facts": [{"claim": "It employs 23 staff", "quote": "It employs 23 staff"},
                  {"claim": "Closed every January", "quote": "closed to the public every January"}],
        "traps": [{"type": "opinion", "note": "none here"}]}


def test_pipeline_totals(tmp_path):
    settings = dict(SETTINGS, chunk_size=9, chunk_overlap=0)
    chunks = extract.chunk_text(PAGE, 9, 0)
    assert len(chunks) == 3
    client = FakeClient([
        facts_json(("It is on a granite spur", "sits on a granite spur")),                       # good, not in key
        facts_json(("It employs 23 staff", "It employs 23 staff"),                          # good, in key
                   ("It has a cafe", "the cafe is the best in the region")),                # invented
        '{"facts": [{"claim": "broken"',                                                    # malformed
    ])
    res = extract.run_pipeline(PAGE, "", settings, JOB, client, gold=GOLD, runs_dir=tmp_path)
    assert res["totals"] == {**res["totals"], "produced": 3, "passing": 2, "failing": 1,
                             "found": 1, "missed": 1, "gold": 2, "recall": 0.5, "extra": 2}
    assert [c["calls"][0]["parsed_ok"] for c in res["chunks"]] == [True, True, False]
    extras = {e["quote"]: e["in_text"] for e in res["compare"]["extras"]}
    assert extras == {"sits on a granite spur": True, "the cafe is the best in the region": False}
    assert res["compare"]["traps"] == GOLD["traps"]

    # every call is logged
    logs = list(Path(tmp_path).glob("*/calls.jsonl"))
    lines = [json.loads(x) for x in logs[0].read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 3
    assert {"timestamp", "model", "settings", "chunk_id", "prompt", "raw_output",
            "parsed_ok", "facts_passing", "seconds"} <= set(lines[0])
    assert [l["facts_passing"] for l in lines] == [1, 1, 0]
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", logs[0].parent.name)


def test_prompt_slots_filled(tmp_path):
    client = FakeClient([facts_json()])
    extract.run_pipeline("Some text here.", "who built it?", SETTINGS, JOB, client, runs_dir=tmp_path)
    assert "Some text here." in client.prompts[0] and "who built it?" in client.prompts[0]
    assert "{chunk}" not in client.prompts[0] and "{question}" not in client.prompts[0]


def test_answer_key_never_listed():
    assert all(not p.endswith(".md") for p in extract.list_pages())
    with pytest.raises(ValueError):
        extract.read_page("../answer-key.md")
