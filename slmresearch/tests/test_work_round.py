"""Work round: real inputs (PDF, main-text HTML), appositive rule, write_claims job, `run` command.
All with fake models; LM Studio is never contacted."""
import json
import shutil
from pathlib import Path

import pytest

from slmresearch import chunker, cli, evaluate
from slmresearch.config import load_config
from slmresearch.jobs import RunLog, load_job
from slmresearch.pipeline import is_fragment, process_text
from slmresearch.vaultgraph import read_note

ROOT = Path(__file__).resolve().parents[1]
CLAIMS = load_job(load_config(ROOT / "config.yaml"), "write_claims")


def project(tmp_path, **settings):
    for d in ["jobs", "data/pages", "data/gold"]:
        shutil.copytree(ROOT / d, tmp_path / d)
    text = (ROOT / "config.yaml").read_text(encoding="utf-8")
    text += "".join(f"\n{k}: {json.dumps(v)}" for k, v in settings.items())
    (tmp_path / "config.yaml").write_text(text + "\n", encoding="utf-8")
    return tmp_path / "config.yaml"


class Fake:
    """label_clauses: 'fact' unless the clause says 'say'; write_claims: answers from `claims`."""
    def __init__(self, claims=None):
        self.claims = claims or {}
        self.prompts = []

    def chat(self, model, prompt, schema, temperature):
        self.prompts.append(prompt)
        clause = prompt.split("Clause: ")[-1].rsplit("\nAnswer:", 1)[0]
        if prompt.startswith("You rewrite one clause"):
            return json.dumps({"claim": self.claims.get(clause, clause)})
        return json.dumps({"label": "opinion_or_hedge" if " say " in f" {clause} " else "fact"})

    def models(self):
        return ["qwen2.5-3b-instruct"]


# ---------- appositive rule ----------

def test_appositive_kept_with_its_clause():
    s = "Its first vessel, the paddle steamer Wren, was built at the Cobham yard and could carry 90 passengers."
    assert [c["text"] for c in chunker.split_clauses(s)] == [
        "Its first vessel, the paddle steamer Wren", "was built at the Cobham yard", "and could carry 90 passengers."]
    assert [c["text"] for c in chunker.split_clauses(s, appositives=False)][:2] == [
        "Its first vessel", "the paddle steamer Wren"]


@pytest.mark.parametrize("sentence", [
    "However, the plant opened in May, and it employs 85 staff.",          # short opener
    "Work began in 1902, the bridge was finished in 1904, and it is open.",  # has an auxiliary: a clause
    "The survey joined in 2009, a network of eleven stations.",             # ends the sentence: not one
])
def test_not_appositives(sentence):
    assert chunker.appositive_spans(sentence) == []


def test_appositive_with_and_inside():
    s = "Two streams, the Lowe and the Pennick, have dried up."
    assert [c["text"] for c in chunker.split_clauses(s)] == ["Two streams, the Lowe and the Pennick", "have dried up."]


# ---------- write_claims checks ----------

SENT = "The library moved to Elm Street in 1987, where it shares a building with the post office."


@pytest.mark.parametrize("claim", ["The library shares a building with the post office.",
                                   "The library shares a building with the post office"])
def test_claim_accepted(claim):
    assert CLAIMS.checks.check(json.dumps({"claim": claim}), SENT, "where it shares a building with the post office.") == \
        (claim, None)


@pytest.mark.parametrize("claim,why", [
    ("The library shares a big building with the post office.", "words not in sentence"),
    ("The library opened in 1990.", "words not in sentence"),
    ("The library moved to Elm Street in 1987.", "claim drops most of the clause"),
    ("", "empty claim"),
])
def test_claim_rejected(claim, why):
    out, err = CLAIMS.checks.check(json.dumps({"claim": claim}), SENT, "where it shares a building with the post office.")
    assert out is None and err.startswith(why)


@pytest.mark.parametrize("sentence,clause,claim,why", [
    ("In 2009 the observatory joined the Northern Sky Survey, a network.",
     "In 2009 the observatory joined the Northern Sky Survey", "The observatory joined the Northern Sky Survey.",
     "numbers dropped: 2009"),
    ("An earlier announcement had said the plant would open in March, but it opened in May.",
     "An earlier announcement had said the plant would open in March", "The plant would open in March.",
     "attribution or modality dropped"),
    ("The lock is not open in winter, and it closes at night.", "The lock is not open in winter",
     "The lock is open in winter.", "attribution or modality dropped: not"),
])
def test_claim_must_keep_numbers_and_attribution(sentence, clause, claim, why):
    out, err = CLAIMS.checks.check(json.dumps({"claim": claim}), sentence, clause)
    assert out is None and err.startswith(why)


def test_claim_numbers_must_be_in_sentence():
    s = "The bridge opened in 1911 and carries 4,000 cars a day."
    out, err = CLAIMS.checks.check(json.dumps({"claim": "The bridge carries 5,000 cars a day."}), s, "and carries 4,000 cars a day.")
    assert out is None and "5,000" in err


@pytest.mark.parametrize("raw", ["not json", '{"claim": 3}', '{"claim": "x", "extra": 1}', "[]"])
def test_claim_bad_output(raw):
    assert CLAIMS.checks.check(raw, SENT, "where it shares")[0] is None


def test_write_claims_only_for_fragments(tmp_path):
    cfg = load_config(project(tmp_path, write_claims=True))
    text = "The Varn Bridge opened in 1911, and it carries 4,000 cars a day. Ada Lorne designed the Varn Bridge."
    fake = Fake({"and it carries 4,000 cars a day.": "The Varn Bridge carries 4,000 cars a day."})
    r = process_text({"source": "t", "title": "t", "text": text}, load_job(cfg, "label_clauses"), fake, cfg,
                     RunLog(tmp_path / "runs", "t"))
    by_quote = {f["quote"]: f for f in r["facts"]}
    assert by_quote["and it carries 4,000 cars a day."]["claim"] == "The Varn Bridge carries 4,000 cars a day."
    assert not is_fragment(by_quote["Ada Lorne designed the Varn Bridge."])
    assert "claim_written" not in by_quote["Ada Lorne designed the Varn Bridge."]
    assert len(r["claim_calls"]) == 2                      # two fragments of sentence 1, none for sentence 2
    first = by_quote["The Varn Bridge opened in 1911"]
    assert first["claim"] == first["quote"]                # the fake echoes it: accepted, nothing changed


def test_claim_metrics_in_score(tmp_path):
    cfg = load_config(project(tmp_path, write_claims=True))
    gold = {"facts": [{"claim": "The bridge carries 4,000 cars a day", "quote": "carries 4,000 cars a day"}], "traps": []}
    text = "The bridge opened in 1911, and it carries 4,000 cars a day."
    r = process_text({"source": "t", "title": "t", "text": text}, load_job(cfg, "label_clauses"),
                     Fake({"and it carries 4,000 cars a day.": "The bridge carries 4,000 cars a day."}), cfg,
                     RunLog(tmp_path / "runs", "t"))
    s = evaluate.score_page(r, gold, 0.6, True)
    # the fake echoes the first clause: an echo is not counted as written (nothing gained)
    assert s["found"] == 1 and s["claim_match"] == 1 and s["claims_written"] == 1 and s["standalone"] == 2
    assert [f.get("claim_echo") for f in r["facts"]] == [True, None]


def test_intro_phrase_stays_with_its_clause():
    s = "In 1827, Brown purchased Netherbyres, and he built a pier."
    assert [c["text"] for c in chunker.split_clauses(s, intros=True)] == [
        "In 1827, Brown purchased Netherbyres", "and he built a pier."]
    assert [c["text"] for c in chunker.split_clauses(s)][0] == "In 1827"       # default off in the function
    assert chunker.intro_end("Its first vessel, the Wren, was built.") is None   # a subject, not an opener


def test_is_standalone():
    assert evaluate.is_standalone("The bridge carries 4,000 cars a day.")
    assert not evaluate.is_standalone("and it carries 4,000 cars a day.")
    assert not evaluate.is_standalone("installed in 1958")


# ---------- run command ----------

def make_pdf(path, lines):
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
    w = PdfWriter()
    page = w.add_blank_page(width=400, height=300)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
    body = b"BT /F1 11 Tf 20 260 Td " + b" 0 -16 Td ".join(b"(" + l.encode() + b") Tj" for l in lines) + b" ET"
    stream = DecodedStreamObject()
    stream.set_data(body)
    page[NameObject("/Contents")] = w._add_object(stream)
    with open(path, "wb") as fh:
        w.write(fh)


def docs_folder(tmp_path):
    d = tmp_path / "inbox-docs"
    d.mkdir()
    (d / "a.txt").write_text("The Brenn Mill opened in 1903, and it employs 40 staff. Some say it is the best mill.",
                             encoding="utf-8")
    (d / "b.html").write_text("<html><head><title>Kell Lock</title></head><body><nav>Home | News</nav><article>"
                              "<h1>Kell Lock</h1><p>The Kell Lock was built in 1820 and is 40 metres long.</p>"
                              "<p>It was restored in 1999.</p></article><footer>Contact</footer></body></html>",
                              encoding="utf-8")
    make_pdf(d / "c.pdf", ["The Orrel Dam holds 60,000 tonnes of water.", "It was finished in 1955."])
    (d / "notes.docx").write_bytes(b"ignored")             # unsupported type: not collected from a folder
    (d / "broken.pdf").write_bytes(b"not a pdf")             # bad file: reported, does not stop the run
    return d


def test_run_folder_end_to_end(tmp_path, capsys):
    cfg = project(tmp_path)
    d = docs_folder(tmp_path)
    report = cli.main(["--config", str(cfg), "run", str(d), "--claims"],
                      client=Fake({"and it employs 40 staff.": "The Brenn Mill employs 40 staff."}))
    docs = {Path(x["file"]).name: x for x in report["documents"]}
    assert set(docs) == {"a.txt", "b.html", "c.pdf", "broken.pdf"}
    assert docs["broken.pdf"]["error"] and all(not docs[n]["error"] for n in ("a.txt", "b.html", "c.pdf"))
    assert docs["a.txt"]["dropped"] == 1 and docs["a.txt"]["claims"]["written"] >= 1
    assert docs["b.html"]["title"] == "Kell Lock" and docs["c.pdf"]["kept"] >= 2
    assert report["check_ok"] and report["write_claims"] is True
    md = Path(report["report_path"]).read_text(encoding="utf-8")
    assert "| a.txt | txt |" in md and "The Brenn Mill employs 40 staff." in md and "broken.pdf" in md
    notes = list((tmp_path / "vault" / "facts").glob("*.md"))
    claimed = [read_note(p)[0] for p in notes if read_note(p)[0].get("claim")]
    assert any(m["claim"] == "The Brenn Mill employs 40 staff." for m in claimed)
    out = capsys.readouterr().out
    assert "a.txt:" in out and "report:" in out


def test_run_refuses_without_lm_studio(tmp_path, monkeypatch):
    cfg = project(tmp_path)
    (tmp_path / "x.txt").write_text("The mill opened in 1903.", encoding="utf-8")
    monkeypatch.setattr("slmresearch.runner.lm_studio_problem", lambda config: "LM Studio is not reachable")
    with pytest.raises(SystemExit) as e:
        cli.main(["--config", str(cfg), "run", str(tmp_path / "x.txt")])
    assert "not reachable" in str(e.value)


def test_documents_page_routes(tmp_path):
    import time
    from slmresearch.web import App, DOCS_PAGE, with_nav
    cfg = project(tmp_path)
    d = docs_folder(tmp_path)
    app = App(cfg, Fake())
    with pytest.raises(ValueError):
        app.documents_start({"paths": str(tmp_path / "nothing-here")})
    start = app.documents_start({"paths": f"{d}\n", "vault": "vault-docs", "claims": False})
    assert start["files"] == 4
    for _ in range(200):
        s = app.documents_status(start["job"])
        if s["state"] != "running":
            break
        time.sleep(0.05)
    assert s["state"] == "done" and len(s["lines"]) == 4 and "| a.txt | txt |" in s["markdown"]
    assert (tmp_path / "vault-docs" / "facts").exists() and not (tmp_path / "vault").exists()
    assert "First facts:" not in s["markdown"]            # the page shows every fact in its own table instead
    page = with_nav(DOCS_PAGE, "documents").decode("utf-8")
    assert 'data-page="documents" aria-current="page"' in page and "/api/documents/run" in page
    assert "/api/documents/facts" in page and "Download all facts (CSV)" in page and 'id="factsearch"' in page and 'id="maxfacts" value="20"' in page and "showall" not in page
    # every kept fact, in page order, in the API and in facts.csv / facts.md (not only the first 5)
    f = app.documents_facts(start["job"])
    report = app.doc_jobs[start["job"]]["report"]
    kept = sum(d["kept"] for d in report["documents"] if not d["error"])
    assert len(f["facts"]) == kept == report["facts_count"] and kept > 0
    first = [x for x in f["facts"] if x["document"] == f["facts"][0]["document"]]
    assert [x["n"] for x in first] == list(range(1, len(first) + 1))
    assert all(x["quote"] and "note_path" not in x for x in f["facts"])
    import csv as _csv
    with open(f["facts_csv"], encoding="utf-8-sig") as fh:
        rows = list(_csv.DictReader(fh))
    assert len(rows) == kept and list(rows[0]) == ["document", "n", "label", "quote", "claim", "note", "source_url"]
    md = Path(f["facts_md"]).read_text(encoding="utf-8")
    assert md.count("\n| ") - md.count("\n| # |") == kept
    assert "First facts:" in Path(report["report_path"]).read_text(encoding="utf-8")   # file keeps the short summary
    i = next(k for k, x in enumerate(f["facts"]) if x["has_note"])
    assert b"status:" in app.documents_note(start["job"], str(i))
    with pytest.raises(FileNotFoundError):
        app.documents_note(start["job"], "999999")
    with pytest.raises(ValueError):
        app.documents_facts("doc-99")


def test_run_missing_path_is_listed(tmp_path):
    cfg = project(tmp_path)
    report = cli.main(["--config", str(cfg), "run", str(tmp_path / "nope"), "--method", "clauses_no_model"],
                      client=Fake())
    assert report["documents"] == [] and report["missing"] == [str(tmp_path / "nope")]


def wait_chat(app, job):
    import time
    for _ in range(400):
        s = app.chat_status(job)
        if s["state"] != "running":
            return s
        time.sleep(0.05)
    raise AssertionError("chat job did not finish")


def test_chat_input_kind(tmp_path):
    from slmresearch.web import chat_input_kind
    f = tmp_path / "a.txt"
    f.write_text("The mill opened in 1903.", encoding="utf-8")
    assert chat_input_kind("  https://www.gov.uk/x ") == ("link", "https://www.gov.uk/x")
    assert chat_input_kind(f'"{f}"') == ("file", f)
    assert chat_input_kind("The mill opened in 1903.\nIt employs 40 staff.")[0] == "text"
    assert chat_input_kind("see https://a.org\nfor more")[0] == "text"      # a link inside text stays text
    for bad, why in [("", "empty"), (str(tmp_path / "nope.txt"), "not found"), (str(tmp_path), "folder"),
                     (str(tmp_path / "config.yaml"), None)]:
        if why is None:
            (tmp_path / "config.yaml").write_text("x: 1", encoding="utf-8")
            why = "only .txt"
        with pytest.raises(ValueError, match=why):
            chat_input_kind(bad)


def test_chat_routes_facts_and_errors(tmp_path, monkeypatch):
    from slmresearch.web import App, CHAT_PAGE, with_nav
    cfg = project(tmp_path)
    app = App(cfg, Fake())
    page = with_nav(CHAT_PAGE, "chat").decode("utf-8")
    assert 'data-page="chat" aria-current="page"' in page and "/api/chat/send" in page and 'id="maxfacts"' in page
    text = "The Brenn Mill opened in 1903 and employs 40 staff. Locals say it is the best mill in Hollin."
    start = app.chat_send({"input": text})
    assert start["kind"] == "text" and start["mode"] == "facts"
    s = wait_chat(app, start["job"])
    assert s["state"] == "done", s["error"]
    r = s["result"]
    assert r["doc"]["kept"] == len(r["facts"]) > 0 and r["doc"]["words"] > 0 and r["doc"]["units"] >= 2
    assert all(f["quote"] and f["label"] == "fact" for f in r["facts"])
    assert any("Brenn Mill" in f["entities"] for f in r["facts"])            # the note's own entities
    assert "".join(x["text"] for x in r["segments"]).strip().startswith("The Brenn Mill")
    assert {x["kind"] for x in r["segments"]} >= {"kept", "dropped"}
    assert list((tmp_path / "uploads").glob("*-chat1/pasted.txt"))             # the pasted text is a file
    assert (Path(r["run_folder"]) / "facts.csv").exists() and r["facts"][0]["note"]   # runs/ and the vault as usual
    assert app.chat_status(start["job"])["seconds"] >= 0
    # errors: bad input before a job; a link that cannot be fetched and LM Studio down as red replies
    with pytest.raises(ValueError):
        app.chat_send({"input": "   "})
    with pytest.raises(ValueError):
        app.chat_send({"input": "hello", "mode": "nope"})
    with pytest.raises(ValueError):
        app.chat_status("chat-99")
    from slmresearch import runner
    from slmresearch.fetcher import FetchError
    monkeypatch.setattr(runner, "fetch", lambda url, folder: (_ for _ in ()).throw(FetchError("blocked by a bot check")))
    s = wait_chat(app, app.chat_send({"input": "https://example.org/x"})["job"])
    assert s["state"] == "error" and "bot check" in s["error"] and s["kind"] == "link"
    app2 = App(cfg)                                                             # no fake: real LM Studio check
    monkeypatch.setattr(runner, "lm_studio_problem", lambda config: "LM Studio is not reachable at x")
    s = wait_chat(app2, app2.chat_send({"input": text})["job"])
    assert s["state"] == "error" and "not reachable" in s["error"]
    assert app2.lock.acquire(blocking=False)                                     # the lock was released
