import json
from pathlib import Path

import pytest

from slmresearch import cli, cleaner, chunker, evaluate, verify, vault
from slmresearch.config import load_config
from slmresearch.jobs import RunLog, load_job
from slmresearch.pipeline import process_page

ROOT = Path(__file__).resolve().parents[1]
CONFIG = load_config(ROOT / "config.yaml", model="fake")
JOB = load_job(CONFIG, "extract_facts")


class FakeClient:
    """Canned outputs, one per call (cycling if `cycle`). Never touches the network."""
    def __init__(self, outputs, cycle=False):
        self.outputs, self.cycle, self.prompts = list(outputs), cycle, []

    def chat(self, model, prompt, schema, temperature, think=False):
        self.prompts.append(prompt)
        out = self.outputs[(len(self.prompts) - 1) % len(self.outputs)] if self.cycle else self.outputs.pop(0)
        if isinstance(out, Exception):
            raise out
        return out


def out(*facts):
    return json.dumps({"facts": [{"claim": c, "quote": q, "helps_with": ""} for c, q in facts]})


def fact(claim, quote, passed=True):
    return {"claim": claim, "quote": quote, "helps_with": "", "passed": passed, "reason": None}


# ---------- cleaner ----------

def test_cleaner_html(tmp_path):
    p = tmp_path / "page.html"
    p.write_text("<html><head><title>Kestrel</title><style>x{}</style></head><body>"
                 "<nav>Home | About</nav><h1>Plant</h1><p>It opened   in 1998.</p>"
                 "<p>It has <b>40</b> staff.</p><script>evil()</script></body></html>", encoding="utf-8")
    page = cleaner.clean_page(p, "basic")                     # round-1 reader, unchanged
    assert page["title"] == "Kestrel" and page["source"] == "page.html"
    assert page["text"] == "Plant\n\nIt opened in 1998.\n\nIt has 40 staff.\n"
    main = cleaner.clean_page(p)                              # trafilatura main text (default)
    assert main["title"] == "Kestrel"
    assert "It opened in 1998.\n\nIt has 40 staff.\n" in main["text"]   # inline <b> does not cut the sentence
    assert "evil" not in main["text"] and "x{}" not in main["text"]


def test_cleaner_furniture_rules():
    text = ("Intro paragraph about the bridge.\n[edit]\n| Opened | 26 July 1820 |\n|---|---|\n"
            "It opened in 1820.[3] It is 137 m long.[a][12]\n" + "Body text. " * 30 +
            "\nReferences\n^ Smith 2001. Retrieved 1 May 2020.\n")
    out = cleaner.strip_furniture(text)
    assert "[edit]" not in out and "|---|" not in out and "Opened: 26 July 1820" in out
    assert "It opened in 1820. It is 137 m long." in out
    assert "Retrieved" not in out and "References" not in out
    early = cleaner.strip_furniture("See also\nThe real text starts here." + " More text." * 50)
    assert early.startswith("See also")                       # a heading in the first 30% does not cut


def test_cleaner_drops_page_change_log_and_repeated_boxes(tmp_path):
    box = ("<p>This file may not be suitable for users of assistive technology.</p>"
           "<p>Request an accessible format</p>"
           "<p>If you use assistive technology and need another format, please email the team.</p>")
    html = ("<html><head><title>Codes</title></head><body><main><h1>Codes of conduct</h1>"
            "<p>These codes outline the standards expected from suppliers.</p>" + box + box +
            "<p>The code was first published by the department in 2018 for all suppliers.</p>"
            "<h2>Updates to this page</h2><ul><li>20 June 2023</li><li>Updated attachment.</li>"
            "<li>29 November 2018</li><li>Updated page wording.</li></ul></main></body></html>")
    p = tmp_path / "page.html"
    p.write_text(html, encoding="utf-8")
    text = cleaner.clean_page(p)["text"]
    assert "Updates to this page" not in text and "20 June 2023" not in text and "Updated page wording" not in text
    assert text.count("If you use assistive technology") == 1     # the second copy of the box is gone
    assert "first published by the department in 2018" in text
    # one paragraph repeated on its own (a clause a regulation states twice) stays, even on web pages
    rule = "Suppliers must follow the code when they work with the government."
    again = cleaner.strip_furniture(f"{rule}\n\nOther text in between here.\n\n{rule}\n\n{rule}",
                                    drop_repeated_blocks=True)
    assert again.count(rule) == 3
    # plain text and PDFs keep repeated blocks: contracts and regulations repeat clauses on purpose
    two = "First clause of the agreement applies to both parties here.\n\nSecond clause applies too.\n\n"
    assert cleaner.strip_furniture(two * 2).count("First clause") == 2
    assert cleaner.strip_furniture(two * 2, drop_repeated_blocks=True).count("First clause") == 1


def test_gold_pages_unchanged_by_cleaner():
    for p in sorted(CONFIG.pages.glob("*.txt")):
        assert cleaner.clean_page(p)["text"] == cleaner.clean_page(p, "basic")["text"], p.name


def test_lines_to_paragraphs():
    assert cleaner.lines_to_paragraphs("It has\n40\nstaff.\nHistory\nOpened: 1820") == \
        "It has 40 staff.\n\nHistory\n\nOpened: 1820"


def test_pdf_reader(tmp_path):
    pypdf = pytest.importorskip("pypdf")
    from pypdf import PdfWriter
    from pypdf.generic import NameObject, DecodedStreamObject, DictionaryObject
    w = PdfWriter()
    page = w.add_blank_page(width=300, height=200)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 20 150 Td (The plant cost 41 million euros.) Tj 0 -20 Td (It em-) Tj "
                    b"0 -20 Td (ploys 23 staff.) Tj ET")
    page[NameObject("/Contents")] = w._add_object(stream)
    f = tmp_path / "doc.pdf"
    with open(f, "wb") as fh:
        w.write(fh)
    out = cleaner.clean_page(f)
    assert out["source"] == "doc.pdf" and "The plant cost 41 million euros." in out["text"]
    assert "employs 23 staff." in out["text"]                 # hyphen at a line end joined


def test_cleaner_text_uses_file_name_as_title():
    page = cleaner.clean_page(CONFIG.pages / "01-halden-ridge-observatory.txt")
    assert page["title"] == "01-halden-ridge-observatory.txt"
    assert page["text"].startswith("The Halden Ridge Observatory")


# ---------- chunker ----------

PARAS = "\n\n".join(" ".join(f"p{p}w{i}" for i in range(n)) for p, n in enumerate([40, 30, 50, 20, 70]))


def test_chunker_keeps_all_text_and_size_limit():
    chunks = chunker.chunk_text(PARAS, 60, 10)
    assert len(chunks) > 1
    seen = set()
    for c in chunks:
        assert len(c["text"].split()) <= 60
        assert c["text"] in PARAS  # exact slice
        seen.update(c["text"].split())
    assert seen == set(PARAS.split())


def test_chunker_overlap_and_paragraph_breaks():
    chunks = chunker.chunk_text(PARAS, 60, 10)
    for a, b in zip(chunks, chunks[1:]):
        assert a["text"].split()[-10:] == b["text"].split()[:10]
    # first chunk stops at the paragraph break after p0 (40 words) instead of mid-p1
    assert chunks[0]["text"].split()[-1] == "p0w39"


def test_chunker_long_paragraph_and_whole():
    long = " ".join(f"w{i}" for i in range(130))
    chunks = chunker.chunk_text(long, 50, 5)
    assert [c["words"] for c in chunks] == [50, 50, 40]
    assert chunker.chunk_text(long, 50, 5, whole=True)[0]["text"] == long
    with pytest.raises(ValueError):
        chunker.chunk_text(long, 50, 50)


# ---------- sentence chunking ----------

SENT_TEXT = ("The main instrument is a 1.2-metre telescope. A fare costs 3.20 pounds, e.g. for adults. "
             "Mr. Okoye said \"the plant opens in May.\" Dr. J. Smith agreed! Is it open? "
             "It employs 23 staff.\n\nA new paragraph starts here without a full stop\n\nLast one.")
SENTENCES = ["The main instrument is a 1.2-metre telescope.", "A fare costs 3.20 pounds, e.g. for adults.",
             "Mr. Okoye said \"the plant opens in May.\"", "Dr. J. Smith agreed!", "Is it open?",
             "It employs 23 staff.", "A new paragraph starts here without a full stop", "Last one."]


def test_sentence_splitter_rules():
    assert [SENT_TEXT[a:b] for a, b in chunker.split_sentences(SENT_TEXT)] == SENTENCES


def test_sentence_chunks_never_cut_and_keep_all_text():
    for size in (5, 12, 20, 60):
        chunks = chunker.chunk_text(SENT_TEXT, size, 0, mode="sentences")
        for c in chunks:
            assert c["text"] in SENT_TEXT                                   # exact slice
            parts = [c["text"][a:b] for a, b in chunker.split_sentences(c["text"])]
            assert all(p in SENTENCES for p in parts)                         # only whole sentences
            assert c["words"] <= size or c["sentences"] == 1                  # limit, unless one long sentence
        joined = " ".join(c["text"] for c in chunks).split()
        assert joined == SENT_TEXT.split()                                    # nothing lost, no overlap


def test_sentence_longer_than_limit_is_its_own_chunk():
    chunks = chunker.chunk_text(SENT_TEXT, 3, 0, mode="sentences")
    assert len(chunks) == len(SENTENCES) and chunks[0]["text"] == SENTENCES[0]


def test_one_sentence_per_chunk():
    chunks = chunker.chunk_text(SENT_TEXT, 250, 0, mode="sentences", sentences_per_chunk=1)
    assert [c["text"] for c in chunks] == SENTENCES
    two = chunker.chunk_text(SENT_TEXT, 250, 0, mode="sentences", sentences_per_chunk=2)
    assert [c["sentences"] for c in two] == [2, 2, 2, 2]


def test_sentence_overlap():
    chunks = chunker.chunk_text(SENT_TEXT, 250, 0, mode="sentences", sentences_per_chunk=3, sentence_overlap=1)
    for a, b in zip(chunks, chunks[1:]):
        last = [a["text"][x:y] for x, y in chunker.split_sentences(a["text"])][-1]
        assert b["text"].startswith(last)


def test_sentence_mode_via_cli_flags(tmp_path):
    import shutil
    shutil.copytree(ROOT / "jobs", tmp_path / "jobs")
    page = tmp_path / "p.txt"
    page.write_text("One fact here. Two facts here. Three.", encoding="utf-8")
    (tmp_path / "config.yaml").write_text("model: fake\n", encoding="utf-8")
    client = FakeClient([out()], cycle=True)
    cli.main(["--config", str(tmp_path / "config.yaml"), "ingest", str(page),
              "--chunk-mode", "sentences", "--sentences-per-chunk", "1"], client=client)
    assert len(client.prompts) == 3 and "Two facts here." in client.prompts[1]


# ---------- quote check / schema ----------

CHUNK = "The main instrument is a 1.2-metre reflecting telescope,\ninstalled in 1958."


@pytest.mark.parametrize("quote", ["a 1.2-metre reflecting telescope", "A 1.2-METRE Reflecting Telescope",
                                   "telescope,   installed in 1958",
                                   "telescope installed"])  # round 2: end-of-word punctuation ignored
def test_quote_check_passes(quote):
    facts, err = JOB.checks.check(out(("x", quote)), CHUNK)
    assert err is None and facts[0]["passed"]


@pytest.mark.parametrize("quote", ["a 1.5-metre reflecting telescope", "installed in 1959", "telescope was installed"])
def test_quote_check_fails_altered(quote):
    facts, _ = JOB.checks.check(out(("x", quote)), CHUNK)
    assert not facts[0]["passed"] and facts[0]["reason"] == "quote not in chunk"


def test_empty_claim_fails():
    facts, _ = JOB.checks.check(out(("  ", "installed in 1958")), CHUNK)
    assert facts[0]["reason"] == "empty claim"


@pytest.mark.parametrize("raw", ["not json", '{"facts": [{"claim": "a", "quote": "b"}]}',
                                 '{"facts": [], "summary": "x"}', '{"facts": [{"claim": 1, "quote": "b", "helps_with": ""}]}',
                                 '{"facts": [{"claim": "a", "quote": "b", "helps_with": "", "x": 1}]}', "[]"])
def test_schema_rejects(raw):
    facts, err = JOB.checks.check(raw, CHUNK)
    assert facts is None and err


def test_schema_file_matches_pydantic_model():
    props = JOB.schema["properties"]["facts"]["items"]["properties"]
    assert set(props) == set(JOB.checks.Fact.model_fields)


# ---------- verify ----------

def test_matcher():
    assert verify.gold_overlap("founded in 1931 by the astronomer Ingrid Vasquez-Holm",
                               "It was founded in 1931 by the astronomer Ingrid Vasquez-Holm") >= 0.6
    assert verify.gold_overlap("It employs 23 staff", "closed to the public every January") < 0.6


def test_dedupe_merges_repeats():
    facts = [fact("It employs 23 staff", "It employs 23 staff"),
             fact("The observatory employs 23 staff", "It  EMPLOYS 23 staff"),          # same quote
             fact("It employs 23 staff", "employs 23 staff"),                           # same claim
             fact("Closed every January", "closed to the public every January")]
    kept, removed = verify.dedupe(facts, 0.8)
    assert removed == 2 and [f["claim"] for f in kept] == ["It employs 23 staff", "Closed every January"]


def test_merge_drops_failed_and_dedupes_across_chunks():
    r = verify.merge([(1, [fact("A", "qa"), fact("B", "qb", passed=False)]),
                      (2, [fact("A", "qa"), fact("C", "qc")])], 0.8)
    assert [(f["claim"], f["chunk"]) for f in r["facts"]] == [("A", 1), ("C", 2)]
    assert len(r["failed"]) == 1 and r["duplicates_removed"] == 1


def test_vote_two_of_three():
    a, b = fact("Telescope installed 1958", "installed in 1958"), fact("Staff 23", "It employs 23 staff")
    kept = verify.vote([[a, b], [a], [dict(a, claim="other wording")]], 0.8, 2)
    assert kept == [a]


# ---------- vault ----------

def test_vault_note_shape(tmp_path):
    path, n = vault.write_note(tmp_path / "vault" / "inbox", "01-halden-ridge-observatory.txt",
                               "Halden Ridge", [{"claim": "It employs 23 staff",
                                                 "quote": "It employs 23 staff", "chunk": 1}],
                               when="2026-10-19T10:00:00")
    assert path.name == "01-halden-ridge-observatory.md" and n == 1
    assert path.read_text(encoding="utf-8") == (
        "---\nsource: 01-halden-ridge-observatory.txt\nextracted_at: 2026-10-19T10:00:00\n"
        "status: unreviewed\n---\n# Halden Ridge\n\n"
        "- It employs 23 staff\n  - quote: \"It employs 23 staff\"\n  - chunk: 1\n")


def test_vault_keeps_existing_note_and_appends_new(tmp_path):
    f1, f2 = {"claim": "a", "quote": "qa", "chunk": 1}, {"claim": "b", "quote": "qb", "chunk": 2}
    path, _ = vault.write_note(tmp_path, "p.txt", "p", [f1])
    path.write_text(path.read_text().replace("unreviewed", "approved"))   # hand edit
    _, added = vault.write_note(tmp_path, "p.txt", "p", [f1, f2])
    text = path.read_text()
    assert added == 1 and "status: approved" in text and text.count("qa") == 1 and "qb" in text


@pytest.mark.parametrize("source", ["../evil.txt", "a/../../x.txt", "C:/Windows/x.txt"])
def test_vault_path_always_inside_inbox(tmp_path, source):
    # the note name is only the file stem, so folders in the source are dropped
    assert vault.note_path(tmp_path, source).parent == tmp_path.resolve()


@pytest.mark.parametrize("source", [".hidden", "..", "bad:name.txt", "x*.txt"])
def test_vault_refuses_odd_names(tmp_path, source):
    with pytest.raises(ValueError):
        vault.note_path(tmp_path, source)


# ---------- pipeline with fake model ----------

def test_pipeline_end_to_end(tmp_path):
    page = tmp_path / "obs.txt"
    page.write_text("The Halden Ridge Observatory sits on a granite spur.\n\n"
                    "It employs 23 staff.\n\nIt is closed to the public every January.\n", encoding="utf-8")
    cfg = CONFIG.model_copy(update={"chunk_size": 9, "chunk_overlap": 0})
    client = FakeClient([out(("On a granite spur", "sits on a granite spur")),
                         out(("It employs 23 staff", "It employs 23 staff"),
                             ("It has a cafe", "the cafe is the best in the region")),
                         '{"facts": [{"claim": "broken"'])
    log = RunLog(tmp_path / "runs", "t")
    r = process_page(page, JOB, client, cfg, log)
    assert len(r["chunks"]) == 3 and len(client.prompts) == 3
    assert [f["claim"] for f in r["facts"]] == ["On a granite spur", "It employs 23 staff"]
    assert [f["claim"] for f in r["failed"]] == ["It has a cafe"]
    lines = [json.loads(x) for x in log.path.read_text(encoding="utf-8").splitlines()]
    assert [l["parsed"] for l in lines] == [True, True, False]
    assert [l["passed_checks"] for l in lines] == [True, False, False]
    assert {"job", "chunk_id", "prompt", "raw_output", "parsed", "passed_checks", "seconds"} <= set(lines[0])


def test_model_error_is_logged_not_raised(tmp_path):
    page = tmp_path / "p.txt"
    page.write_text("Some text.", encoding="utf-8")
    log = RunLog(tmp_path, "t")
    r = process_page(page, JOB, FakeClient([ConnectionError("down")]), CONFIG, log)
    assert r["facts"] == [] and "model call failed" in r["calls"][0]["error"]
    assert json.loads(log.path.read_text())["parsed"] is False


def test_question_slot(tmp_path):
    page = tmp_path / "p.txt"
    page.write_text("Some text here.", encoding="utf-8")
    client = FakeClient([out()])
    process_page(page, JOB, client, CONFIG, RunLog(tmp_path, "t"), question="who built it?")
    assert "who built it?" in client.prompts[0] and "{chunk}" not in client.prompts[0]


# ---------- evaluate ----------

def test_eval_metrics_on_sample_page(tmp_path):
    page = CONFIG.pages / "01-halden-ridge-observatory.txt"
    gold = json.loads((CONFIG.gold / "01-halden-ridge-observatory.json").read_text(encoding="utf-8"))
    client = FakeClient([out(("Founded 1931", "founded in 1931 by the astronomer Ingrid Vasquez-Holm"),
                             ("23 staff", "It employs 23 staff"),
                             ("Cafe best", "the cafe is widely considered the best in the region"),
                             ("Has a pool", "the observatory has a swimming pool"))])
    r = process_page(page, JOB, client, CONFIG, RunLog(tmp_path, "t"))
    s = evaluate.score_page(r, gold, 0.6)
    assert (s["calls"], s["valid_outputs"], s["produced"], s["grounded"], s["failed"]) == (1, 1, 4, 3, 1)
    assert (s["found"], s["gold"], s["unsupported"]) == (2, 11, 1)
    rates = evaluate.rates(s)
    assert rates["recall"] == round(2 / 11, 3) and rates["unsupported_rate"] == 0.25


def test_changed_number_still_matches_gold_known_limit():
    # Documented in NOTES.md: word overlap can't see that 40 != 23, so an invented
    # number "matches" the gold fact and is not counted as unsupported.
    assert verify.gold_overlap("It employs 23 staff", "It employs 40 staff") >= 0.6


def test_run_agreement():
    a, b, c = fact("A", "qa"), fact("B", "qb"), fact("C", "qc")
    assert evaluate.agreement([[a, b], [a, b], [a, c]], 0.8) == round(1 / 3, 3)


def test_cli_eval_writes_report(tmp_path, capsys):
    cfg = tmp_path / "config.yaml"
    cfg.write_text((ROOT / "config.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    import shutil
    shutil.copytree(ROOT / "jobs", tmp_path / "jobs")
    shutil.copytree(ROOT / "data" / "pages", tmp_path / "data" / "pages")
    shutil.copytree(ROOT / "data" / "gold", tmp_path / "data" / "gold")
    client = FakeClient([out(("23 staff", "It employs 23 staff"))], cycle=True)
    cli.main(["--config", str(cfg), "eval", "extract_facts", "--runs", "2", "--votes", "3"], client=client)
    printed = capsys.readouterr().out
    assert "recall" in printed and "ALL" in printed
    pages = len(list((tmp_path / "data" / "gold").glob("*.json")))
    assert len(client.prompts) == pages * 2 * 3   # pages x runs x votes
    report = next((tmp_path / "runs").glob("*/report.md")).read_text(encoding="utf-8")
    assert "# Evaluation report" in report and "Traps in this page" in report and "- Trapped" in report
    assert len(next((tmp_path / "runs").glob("*/calls.jsonl")).read_text().splitlines()) == pages * 6
    assert next((tmp_path / "runs").glob("*/report.json")).exists()


def test_cli_ingest_writes_notes(tmp_path, capsys):
    import shutil
    (tmp_path / "config.yaml").write_text("model: fake\n", encoding="utf-8")
    shutil.copytree(ROOT / "jobs", tmp_path / "jobs")
    client = FakeClient([out(("23 staff", "It employs 23 staff"))], cycle=True)
    pages = [str(p) for p in sorted(CONFIG.pages.glob("*.txt"))]
    cli.main(["--config", str(tmp_path / "config.yaml"), "ingest", *pages], client=client)
    notes = sorted(p.name for p in (tmp_path / "vault" / "inbox").iterdir())
    # the canned fact is only in page 01; pages with no surviving facts get no note
    assert notes == ["01-halden-ridge-observatory.md"]
    assert "0 kept -> no note written" in capsys.readouterr().out
    assert list((tmp_path / "vault").iterdir()) == [tmp_path / "vault" / "inbox"]


# ---------- round 2 scorer ----------

def _scored(facts, gold, tmp_path, text):
    page = tmp_path / "p.txt"
    page.write_text(text, encoding="utf-8")
    r = process_page(page, JOB, FakeClient([out(*facts)]), CONFIG, RunLog(tmp_path, "t"))
    return evaluate.score_page(r, gold, 0.6)


TRAP_TEXT = ("The plant cost 41 million euros. Local resident Tom Bellweather called the project "
             "“a gamble nobody asked for.” Some say the view is breathtaking and it employs 23 staff.")
TRAP_GOLD = {"split": "dev",
             "facts": [{"claim": "Cost 41m", "quote": "The plant cost 41 million euros"},
                       {"claim": "23 staff", "quote": "it employs 23 staff"}],
             "traps": [{"type": "opinion", "note": "", "quote": "called the project “a gamble nobody asked for.”"},
                       {"type": "opinion", "note": "", "quote": "Some say the view is breathtaking"}]}


def test_trap_match_counts_as_trapped(tmp_path):
    s = _scored([("A gamble", "Tom Bellweather called the project 'a gamble nobody asked for'")],
                TRAP_GOLD, tmp_path, TRAP_TEXT)
    assert s["trapped"] == 1 and s["useful"] == 0 and "opinion trap" in s["trapped_facts"][0]


def test_trap_plus_real_fact_is_not_trapped(tmp_path):
    # quote covers the opinion trap AND the key fact "it employs 23 staff" -> useful, not trapped
    s = _scored([("View and staff", "Some say the view is breathtaking and it employs 23 staff")],
                TRAP_GOLD, tmp_path, TRAP_TEXT)
    assert s["trapped"] == 0 and s["useful"] == 1 and s["found"] == 1


def test_useful_rate_and_merged_report(tmp_path):
    s = _scored([("Cost and more", "The plant cost 41 million euros. Local resident"),
                 ("Unrelated", "Some say the view")], TRAP_GOLD, tmp_path, TRAP_TEXT)
    assert s["useful"] == 1 and s["produced"] == 2
    gold2 = {**TRAP_GOLD, "facts": TRAP_GOLD["facts"] + [{"claim": "Cost", "quote": "cost 41 million"}]}
    s2 = _scored([("Cost", "The plant cost 41 million euros")], gold2, tmp_path, TRAP_TEXT)
    assert s2["found"] == 2 and s2["merged_facts"] == ["Cost: 1 fact -> 2 key facts (Cost 41m; Cost)"]


@pytest.mark.parametrize("quote", [
    "called the project 'a gamble nobody asked for'",           # straight single vs curly double
    'called the project "a gamble nobody asked for."',          # straight double, end punctuation kept
    "called the project ‘a gamble nobody asked for’",  # curly single
    "nobody asked for",                                          # punctuation stuck to the end in the text
])
def test_quote_marks_normalised(quote):
    facts, _ = JOB.checks.check(out(("x", quote)), TRAP_TEXT)
    assert facts[0]["passed"], quote


def test_quote_check_still_strict_on_words():
    for quote in ["called the project 'a gamble someone asked for'", "The plant cost 42 million euros"]:
        facts, _ = JOB.checks.check(out(("x", quote)), TRAP_TEXT)
        assert not facts[0]["passed"]


def test_old_scorer_mode_keeps_round1_behaviour():
    try:
        verify.MODE = "old"
        assert not verify.quote_in(TRAP_TEXT, "called the project 'a gamble nobody asked for'")
    finally:
        verify.MODE = "new"
    assert verify.quote_in(TRAP_TEXT, "called the project 'a gamble nobody asked for'")


def test_matcher_ignores_quote_marks():
    assert verify.words("it’s “fine”") == verify.words("it's \"fine\"")


def test_subtotals_by_split(tmp_path):
    import shutil
    for d in ["jobs"]:
        shutil.copytree(ROOT / d, tmp_path / d)
    (tmp_path / "data" / "pages").mkdir(parents=True)
    (tmp_path / "data" / "gold").mkdir(parents=True)
    for name, split in [("a", "dev"), ("b", "dev"), ("c", "heldout")]:
        (tmp_path / "data" / "pages" / f"{name}.txt").write_text("It employs 23 staff.", encoding="utf-8")
        (tmp_path / "data" / "gold" / f"{name}.json").write_text(json.dumps(
            {"split": split, "facts": [{"claim": "s", "quote": "It employs 23 staff"},
                                       {"claim": "t", "quote": "not on the page at all"}]}), encoding="utf-8")
    (tmp_path / "config.yaml").write_text("model: fake\n", encoding="utf-8")
    cfg = load_config(tmp_path / "config.yaml")
    report = evaluate.run_eval(JOB, FakeClient([out(("s", "It employs 23 staff"))], cycle=True),
                               cfg, RunLog(tmp_path / "runs", "t"))
    sub = {s["page"]: s for s in report["subtotals"]}
    assert (sub["dev"]["total"]["found"], sub["dev"]["total"]["gold"]) == (2, 4)
    assert (sub["heldout"]["total"]["found"], sub["heldout"]["total"]["gold"]) == (1, 2)
    assert report["overall"]["total"]["gold"] == 6 and report["overall"]["recall"] == 0.5
    rows = evaluate.text_table(report)
    assert "\ndev " in rows and "\nheldout " in rows and "\nALL " in rows


def test_replay_reproduces_saved_outputs(tmp_path):
    page = tmp_path / "p.txt"
    page.write_text("It employs 23 staff.", encoding="utf-8")
    log = RunLog(tmp_path / "a", "t")
    process_page(page, JOB, FakeClient([out(("s", "It employs 23 staff"))]), CONFIG, log)
    from slmresearch.jobs import ReplayClient
    r = process_page(page, JOB, ReplayClient(log.path), CONFIG, RunLog(tmp_path / "b", "t"))
    assert [f["claim"] for f in r["facts"]] == ["s"]
    other = tmp_path / "q.txt"
    other.write_text("Different text.", encoding="utf-8")
    r2 = process_page(other, JOB, ReplayClient(log.path), CONFIG, RunLog(tmp_path / "c", "t"))
    assert r2["calls"][0]["call_failed"] and "not in replay log" in r2["calls"][0]["error"]


def test_runlog_folders_never_shared(tmp_path):
    a, b = RunLog(tmp_path, "same"), None
    a.write({"x": 1})
    b = RunLog(tmp_path, "same")
    assert a.folder != b.folder


# ---------- round 3: one-to-one scorer ----------

ONE_TEXT = ("The plant cost 41 million euros and it employs 23 staff. "
            "Some say the view is breathtaking.")
ONE_GOLD = {"split": "dev",
            "facts": [{"claim": "Cost", "quote": "The plant cost 41 million euros"},
                      {"claim": "Staff", "quote": "it employs 23 staff"}],
            "traps": [{"type": "opinion", "note": "", "quote": "Some say the view is breathtaking"}]}


def _score(facts, one_to_one, tmp_path, gold=ONE_GOLD, text=ONE_TEXT):
    page = tmp_path / "p.txt"
    page.write_text(text, encoding="utf-8")
    r = process_page(page, JOB, FakeClient([out(*facts)]), CONFIG, RunLog(tmp_path, "t"))
    return evaluate.score_page(r, gold, 0.6, one_to_one)


def test_one_long_quote_credits_one_key_only(tmp_path):
    long = [("Both", "The plant cost 41 million euros and it employs 23 staff")]
    assert _score(long, False, tmp_path)["found"] == 2
    s = _score(long, True, tmp_path)
    assert s["found"] == 1 and s["merged_facts"] == [] and s["useful"] == 1


def test_two_facts_for_one_key_credit_it_once(tmp_path):
    two = [("Cost", "The plant cost 41 million euros"), ("Cost again", "plant cost 41 million euros")]
    s = _score(two, True, tmp_path)
    assert s["found"] == 1 and s["useful"] == 1          # the second copy is not useful under 1-to-1
    many = _score(two, False, tmp_path)
    assert many["found"] == 1 and many["useful"] == 2


def test_one_to_one_greedy_best_overlap_first():
    keys = [{"quote": "cost 41 million euros"}, {"quote": "The plant cost 41 million euros"}]
    facts = [{"quote": "The plant cost 41 million euros"}]
    # the fact covers both keys fully (score 1.0 each): tie -> earlier key
    assert evaluate.credit(facts, keys, 0.6, True) == [[0]]
    facts2 = [{"quote": "plant cost 41 million"}, {"quote": "The plant cost 41 million euros"}]
    # fact 1 is 1.0 on both keys, fact 0 is 0.75 on key 0 and 0.67 on key 1:
    # best pairs first -> fact 1 takes key 0, fact 0 takes key 1
    assert evaluate.credit(facts2, keys, 0.6, True) == [[1], [0]]


def test_trap_rules_unchanged_under_one_to_one(tmp_path):
    s = _score([("View", "Some say the view is breathtaking")], True, tmp_path)
    assert s["trapped"] == 1 and s["useful"] == 0
    mixed = _score([("Staff and view", "it employs 23 staff. Some say the view is breathtaking")], True, tmp_path)
    assert mixed["trapped"] == 0 and mixed["found"] == 1


def test_by_scorer_side_by_side(tmp_path):
    page = tmp_path / "p.txt"
    page.write_text(ONE_TEXT, encoding="utf-8")
    r = process_page(page, JOB, FakeClient([out(("Both", "The plant cost 41 million euros and it employs 23 staff"))]),
                     CONFIG, RunLog(tmp_path, "t"))
    found = {n: evaluate.score_variant(r, ONE_GOLD, 0.6, n, 0.8)["found"] for n in evaluate.SCORERS}
    assert found == {"old": 2, "new": 2, "new-1to1": 1}


# ---------- round 3: clause splitter ----------

CLAUSE_TEXT = ("The observatory sits 1,840 metres up, about 12 km north of Orrel. "
               "A fare costs 3.20 pounds; children travel free. "
               "Mr. Okoye said it opened in May and employs 85 staff, though more may come. "
               "It was built in 1902, rebuilt after a fire in 1974 and closed before 2001.")


def test_clauses_are_exact_slices_with_parent_sentence():
    clauses = chunker.split_clauses(CLAUSE_TEXT)
    sentences = [CLAUSE_TEXT[a:b] for a, b in chunker.split_sentences(CLAUSE_TEXT)]
    for c in clauses:
        assert CLAUSE_TEXT[c["start"]:c["end"]] == c["text"]
        assert c["sentence"] == sentences[c["sentence_id"] - 1]
        assert CLAUSE_TEXT[c["sentence_start"]:c["sentence_end"]] == c["sentence"]
        assert c["text"] in c["sentence"]
    assert [c["text"] for c in clauses] == [
        "The observatory sits 1,840 metres up", "about 12 km north of Orrel.",
        "A fare costs 3.20 pounds", "children travel free.",
        "Mr. Okoye said it opened in May", "and employs 85 staff", "though more may come.",
        "It was built in 1902", "after a fire in 1974", "and closed before 2001."]   # "before <number>": a time word


def test_clause_rules():
    texts = [c["text"] for c in chunker.split_clauses(CLAUSE_TEXT)]
    assert "The observatory sits 1,840 metres up" in texts           # no cut inside 1,840
    assert "A fare costs 3.20 pounds" in texts                       # decimal kept, cut at ;
    assert "Mr. Okoye said it opened in May" in texts                # abbreviation kept
    assert "and employs 85 staff" in texts and "though more may come." in texts
    assert "after a fire in 1974" in texts and "and closed before 2001." in texts   # no cut before a number
    assert "rebuilt" not in texts                                    # 1-word piece dropped
    assert all(len(t.split()) >= 2 for t in texts)


def test_and_between_two_nouns_is_not_a_cut():
    split = lambda t: [c["text"] for c in chunker.split_clauses(t)]
    assert split("These codes outline the standards and behaviours expected from suppliers and grant "
                 "recipients, and reiterate the approach.") == [
        "These codes outline the standards and behaviours expected from suppliers and grant recipients",
        "and reiterate the approach."]
    # still cut: a verb or a new clause after "and", a number or a verb before it
    assert split("The sensor is made of stainless steel and is rated IP67.") == [
        "The sensor is made of stainless steel", "and is rated IP67."]
    assert split("It was released in September 2021 and replaced the Tessa-3.") == [
        "It was released in September 2021", "and replaced the Tessa-3."]
    assert split("Mr. Okoye said it opened in May and employs 85 staff.") == [
        "Mr. Okoye said it opened in May", "and employs 85 staff."]
    assert split("The mill closed and workers left the town.") == ["The mill closed", "and workers left the town."]
    assert split("Fees cover their purpose and all services must be paid.") == [
        "Fees cover their purpose", "and all services must be paid."]
    # requirement units keep the old cuts (the rule is not scored on the requirements pool)
    old = [c["text"] for c in chunker.split_clauses("Bids and proposals must be sealed.", noun_joins=False)]
    assert old == ["and proposals must be sealed."]                    # "Bids" alone is a 1-word piece
    assert split("Bids and proposals must be sealed.") == ["Bids and proposals must be sealed."]


def test_clauses_keep_all_text_of_long_pieces():
    # every word of the page is either in some clause or in a dropped 1-word piece
    clauses = chunker.split_clauses(CLAUSE_TEXT)
    covered = " ".join(c["text"] for c in clauses).split()
    words = [w.rstrip(",;") for w in CLAUSE_TEXT.split()]   # the cut "," / ";" are trimmed off clauses
    dropped = [w for w in words if w not in covered]
    assert dropped == ["rebuilt"]


def test_clause_comma_between_digits_only():
    texts = [c["text"] for c in chunker.split_clauses("It holds 60,000 tonnes, enough for a year.")]
    assert texts == ["It holds 60,000 tonnes", "enough for a year."]
    texts = [c["text"] for c in chunker.split_clauses("Built in 1902, it held 60,000 tonnes.")]
    assert texts == ["Built in 1902", "it held 60,000 tonnes."]       # comma then space: a cut
    texts = [c["text"] for c in chunker.split_clauses("Built in 1902, 1903 and 1905 were busy years.")]
    assert len(texts) == 1                                             # a list of years: one clause (series_cuts)


def test_clauses_command_lists_missing_folder(tmp_path, capsys):
    (tmp_path / "config.yaml").write_text("model: fake\n", encoding="utf-8")
    cli.main(["--config", str(tmp_path / "config.yaml"), "clauses", str(tmp_path / "nope")])
    assert "does not exist" in capsys.readouterr().out


# ---------- round 3: label_clauses job ----------

LABEL_JOB = load_job(CONFIG, "label_clauses")


def label(x):
    return json.dumps({"label": x})


@pytest.mark.parametrize("raw,ok,n", [(label("fact"), True, 1), (label("opinion_or_hedge"), True, 0),
                                      (label("not_a_claim"), True, 0), (label("maybe"), False, 0),
                                      ('{"label": "fact", "why": "x"}', False, 0), ("fact", False, 0),
                                      ('{"facts": []}', False, 0)])
def test_label_parsing(raw, ok, n):
    facts, err = LABEL_JOB.checks.check(raw, "It employs 23 staff")
    assert (facts is not None) == ok and (err is None) == ok
    if ok:
        assert len(facts) == n
        if n:
            assert facts[0]["quote"] == facts[0]["claim"] == "It employs 23 staff" and facts[0]["passed"]


def test_label_schema_matches_checks():
    assert LABEL_JOB.schema["properties"]["label"]["enum"] == list(LABEL_JOB.checks.LABELS)
    assert "{clause}" in LABEL_JOB.prompt and "{sentence}" in LABEL_JOB.prompt


LABEL_TEXT = ("The plant cost 41 million euros, and it employs 23 staff. "
              "Some say the view is breathtaking.")
LABEL_GOLD = {"split": "dev",
              "facts": [{"claim": "Cost", "quote": "The plant cost 41 million euros"},
                        {"claim": "Staff", "quote": "it employs 23 staff"}],
              "traps": [{"type": "opinion", "note": "", "quote": "Some say the view is breathtaking"}]}


def _label_run(tmp_path, answers):
    page = tmp_path / "p.txt"
    page.write_text(LABEL_TEXT, encoding="utf-8")
    client = FakeClient(answers)
    r = process_page(page, LABEL_JOB, client, CONFIG, RunLog(tmp_path, "t"))
    return r, client


def test_label_pipeline_keeps_only_fact_clauses(tmp_path):
    r, client = _label_run(tmp_path, [label("fact"), label("not_a_claim"), label("opinion_or_hedge")])
    assert [u["text"] for u in r["units"]] == ["The plant cost 41 million euros", "and it employs 23 staff.",
                                              "Some say the view is breathtaking."]
    assert "Clause: and it employs 23 staff." in client.prompts[1]
    assert "Sentence: The plant cost 41 million euros, and it employs 23 staff." in client.prompts[1]
    assert [f["quote"] for f in r["facts"]] == ["The plant cost 41 million euros"]
    assert r["facts"][0]["sentence"].startswith("The plant cost")


def test_label_metrics_dropped_and_traps(tmp_path):
    r, _ = _label_run(tmp_path, [label("fact"), label("not_a_claim"), label("fact")])
    s = evaluate.score_page(r, LABEL_GOLD, 0.6, True)
    assert (s["found"], s["produced"], s["trapped"], s["useful"]) == (1, 2, 1, 1)
    assert s["real_facts_dropped"] == 1 and s["dropped_facts"] == ["and it employs 23 staff. -> not_a_claim"]
    assert s["traps_kept"] == 1 and s["trap_clauses"] == 1 and s["clauses"] == 3
    assert s["label_counts"] == {"fact": 2, "not_a_claim": 1}


def test_label_invalid_output_is_an_error(tmp_path):
    r, _ = _label_run(tmp_path, ['{"label": "probably"}', ConnectionError("down"), label("fact")])
    s = evaluate.score_page(r, LABEL_GOLD, 0.6, True)
    assert (s["calls"], s["call_errors"], s["valid_outputs"]) == (3, 1, 1)
    assert evaluate.rates(s)["schema_validity"] == 0.5
    assert [u["label"] for u in r["units"]] == ["error", "error", "fact"]


def test_every_clause_baseline_via_cli(tmp_path, capsys):
    cfg = _web_project(tmp_path)
    cli.main(["--config", str(cfg), "eval", "label_clauses", "--baseline", "every-clause", "--scorer", "new-1to1"])
    rep = json.loads(next((tmp_path / "runs").glob("*/report.json")).read_text(encoding="utf-8"))
    t = rep["overall"]["total"]
    assert t["produced"] == t["clauses"] == t["calls"] and t["real_facts_dropped"] == 0
    assert rep["settings"]["baseline"] == "every-clause" and rep["scorer"] == "new-1to1"


def test_ingest_label_clauses_writes_sentence(tmp_path):
    import shutil
    shutil.copytree(ROOT / "jobs", tmp_path / "jobs")
    (tmp_path / "config.yaml").write_text("model: fake\n", encoding="utf-8")
    page = tmp_path / "p.txt"
    page.write_text(LABEL_TEXT, encoding="utf-8")
    cli.main(["--config", str(tmp_path / "config.yaml"), "ingest", str(page), "--job", "label_clauses"],
             client=FakeClient([label("fact"), label("fact"), label("opinion_or_hedge")]))
    note = (tmp_path / "vault" / "inbox" / "p.md").read_text(encoding="utf-8")
    assert "status: unreviewed" in note and "- The plant cost 41 million euros" in note
    assert '  - sentence: "The plant cost 41 million euros, and it employs 23 staff."' in note
    assert "breathtaking" not in note


# ---------- web page API ----------

class FakeModels(FakeClient):
    def models(self):
        return ["fake-model"]


def _web_project(tmp_path):
    import shutil
    shutil.copytree(ROOT / "jobs", tmp_path / "jobs")
    shutil.copytree(ROOT / "data" / "pages", tmp_path / "data" / "pages")
    shutil.copytree(ROOT / "data" / "gold", tmp_path / "data" / "gold")
    (tmp_path / "config.yaml").write_text((ROOT / "config.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    return tmp_path / "config.yaml"


def test_web_state_eval_and_runs(tmp_path):
    from slmresearch.web import App
    app = App(_web_project(tmp_path), FakeModels([out(("23 staff", "It employs 23 staff"))], cycle=True))
    st = app.state()
    assert st["models"] == ["fake-model"] and st["runs"] == [] and st["jobs"] == sorted(st["jobs"])
    assert {"extract_facts", "label_clauses", "label_requirements", "write_claims"} <= set(st["jobs"])
    assert st["defaults"]["chunk_mode"] == "words"
    res = app.evaluate({"settings": {"chunk_mode": "sentences", "sentences_per_chunk": 1,
                                     "no_chunking": False}, "runs": 1})
    s = res["report"]["settings"]
    assert s["chunk_mode"] == "sentences" and s["sentences_per_chunk"] == 1
    assert len(app.client.prompts) == sum(len(chunker.split_sentences(cleaner.clean_page(p)["text"]))
                                          for p in sorted((tmp_path / "data" / "pages").glob("*.txt")))
    assert {x["page"] for x in res["report"]["subtotals"]} == {"dev", "heldout"}
    assert "# Evaluation report" in res["markdown"]
    runs = app.runs()
    assert [r["name"] for r in runs] == [res["name"]] and runs[0]["gold"] == 62
    assert (tmp_path / "config.yaml").read_text(encoding="utf-8") == (ROOT / "config.yaml").read_text(encoding="utf-8")


def test_web_rejects_bad_input(tmp_path):
    from pydantic import ValidationError
    from slmresearch.web import App
    app = App(_web_project(tmp_path), FakeModels([out()], cycle=True))
    with pytest.raises(ValidationError):
        app.evaluate({"settings": {"chunk_mode": "paragraphs"}})
    with pytest.raises(ValueError):
        app.evaluate({"settings": {"chunk_size": 10, "chunk_overlap": 10}, "runs": 1})
    assert not (tmp_path / "runs").exists() or not any((tmp_path / "runs").iterdir())
    with pytest.raises(ValueError):
        app.evaluate({"settings": {}, "runs": 50})
    for name in ["../config.yaml", "2026-10-20T14-15-24/../../x", ""]:
        with pytest.raises(ValueError):
            app.run(name)
    app.lock.acquire()
    with pytest.raises(RuntimeError):
        app.evaluate({"settings": {}})
    app.lock.release()


def test_web_http_round_trip(tmp_path):
    import http.client
    import threading
    from http.server import ThreadingHTTPServer
    from slmresearch.web import App, make_handler
    app = App(_web_project(tmp_path), FakeModels([out(("23 staff", "It employs 23 staff"))], cycle=True))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(app))
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    conn = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)

    def call(method, path, body=None):
        for attempt in range(5):  # new local connections can get reset on this machine
            try:
                conn.request(method, path, json.dumps(body) if body is not None else None,
                             {"Content-Type": "application/json"})
                r = conn.getresponse()
                return r.status, r.read()
            except ConnectionError:
                conn.close()
        raise AssertionError("no connection")
    try:
        status, page = call("GET", "/stage1")
        assert status == 200 and b"<title>slmresearch eval</title>" in page
        status, body = call("POST", "/api/eval", {"settings": {"no_chunking": True}})
        assert status == 200 and json.loads(body)["report"]["settings"]["no_chunking"] is True
        status, body = call("POST", "/api/eval", {"settings": {"chunk_mode": "nope"}})
        assert status == 400 and "chunk_mode" in json.loads(body)["error"]
        status, _ = call("GET", "/api/run?name=..%2Fconfig.yaml")
        assert status == 400
    finally:
        conn.close()
        srv.shutdown()
        srv.server_close()


def test_lmstudio_client_request_shape():
    """Runs a tiny stand-in server, so no LM Studio is needed."""
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from slmresearch.jobs import LMStudioClient
    seen = {}

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"  # HTTP/1.0 close-after-reply gives resets on Windows

        def log_message(self, *a):
            pass

        def _reply(self, obj):
            data = json.dumps(obj).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            seen["get"] = self.path
            self._reply({"data": [{"id": "qwen2.5-3b-instruct"}]})

        def do_POST(self):
            seen["post"] = self.path
            seen["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen["posts"] = seen.get("posts", 0) + 1
            if seen["posts"] == 1:  # first call: LM Studio engine hiccup, should be retried
                data = b'{"error":"terminated"}'
                self.send_response(400)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            self._reply({"choices": [{"message": {"content": '{"facts": []}'}}]})

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    srv.daemon_threads = True  # keep-alive handler threads must not block shutdown
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    client = LMStudioClient(f"http://127.0.0.1:{srv.server_port}/v1", timeout=10)
    try:
        assert client.models() == ["qwen2.5-3b-instruct"]
        assert client.chat("qwen2.5-3b-instruct", "hi", JOB.schema, 0) == '{"facts": []}'
    finally:
        client.close()
        srv.shutdown()
        srv.server_close()
    b = seen["body"]
    assert seen["posts"] == 2 and client.retries == 1
    assert seen["get"] == "/v1/models" and seen["post"] == "/v1/chat/completions"
    assert b["model"] == "qwen2.5-3b-instruct" and b["temperature"] == 0
    assert b["messages"] == [{"role": "user", "content": "hi"}]
    assert b["response_format"]["type"] == "json_schema"
    assert b["response_format"]["json_schema"]["schema"] == JOB.schema


def test_answer_key_never_used():
    assert all(p.suffix != ".md" for p, _ in evaluate.gold_pages(CONFIG))
