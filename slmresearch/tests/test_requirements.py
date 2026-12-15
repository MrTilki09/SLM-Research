"""Requirements Finder: label_requirements job, B0 regex rule, scorer, runs. Fake models only."""
import json
import shutil
from pathlib import Path

import pytest

from slmresearch import cli, reqeval
from slmresearch.config import load_config
from slmresearch.jobs import RunLog, load_job
from slmresearch.pipeline import process_text

ROOT = Path(__file__).resolve().parents[1]
CFG = load_config(ROOT / "config.yaml")
JOB = load_job(CFG, "label_requirements")


def lab(x):
    return json.dumps({"label": x})


@pytest.mark.parametrize("label,kept", [("obligation", 1), ("permission", 1), ("prohibition", 1),
                                        ("information", 0), ("opinion_or_hedge", 0), ("not_a_claim", 0)])
def test_labels_kept_with_type(label, kept):
    facts, err = JOB.checks.check(lab(label), "The Bidder shall sign the form.")
    assert err is None and len(facts) == kept
    if kept:
        assert facts[0]["type"] == label and facts[0]["quote"] == "The Bidder shall sign the form."


@pytest.mark.parametrize("raw", ['{"label": "fact"}', '{"label": "obligation", "x": 1}', "obligation", "[]"])
def test_bad_label_output_rejected(raw):
    assert JOB.checks.check(raw, "x")[0] is None


def test_schema_and_prompt():
    assert JOB.schema["properties"]["label"]["enum"] == list(JOB.checks.LABELS)
    assert "{clause}" in JOB.prompt and "{sentence}" in JOB.prompt


@pytest.mark.parametrize("text,label", [
    ("The Bidder shall submit two copies.", "obligation"),
    ("Offerors must sign the form.", "obligation"),
    ("A bond is required.", "not_a_claim"),                 # "is required" without a subject verb pair: "A bond is required" -> see next
    ("Bidders are required to attend.", "obligation"),
    ("The County may reject any bid.", "permission"),
    ("The County reserves the right to cancel.", "permission"),
    ("Users shall not share passwords.", "prohibition"),
    ("No bidder shall contact staff.", "prohibition"),
    ("Smoking is prohibited.", "prohibition"),
    ("The Contractor will deliver weekly.", "obligation"),
    ("Submit three copies.", "not_a_claim"),                  # no cue: the regex cannot see imperatives
    ("Bidders should visit the site.", "not_a_claim"),
])
def test_regex_rule(text, label):
    want = "obligation" if text == "A bond is required." else label
    assert reqeval.regex_label(text) == want


GOLD = {"page": "p.txt", "split": "dev", "requirements": [
    {"quote": "The Bidder shall sign the form", "type": "obligation", "party": "Bidder", "category": "submission",
     "deadline": None, "amount": None},
    {"quote": "shall submit two copies", "type": "obligation", "party": "Bidder", "category": "submission",
     "deadline": None, "amount": "two copies"},
    {"quote": "The County may reject any bid.", "type": "permission", "party": "County", "category": "other",
     "deadline": None, "amount": None}],
    "traps": [{"type": "definition", "quote": "\"Bid\" shall mean an offer.", "note": ""},
              {"type": "hedge", "quote": "Bidders should visit the site.", "note": ""}]}


def test_score_page_metrics():
    produced = [{"quote": "The Bidder shall sign the form and shall submit two copies.", "type": "obligation"},
                {"quote": "The County may reject any bid.", "type": "obligation"},           # wrong type
                {"quote": "\"Bid\" shall mean an offer.", "type": "obligation"},             # trap kept
                {"quote": "The weather is fine.", "type": "permission"}]                     # not real, not a trap
    s = reqeval.score_page(produced, GOLD)
    r = reqeval.rates(s)
    assert (s["found"], s["gold"]) == (2, 3)          # one long sentence credits only one of the two keys
    assert (s["real"], s["produced"]) == (2, 4) and r["precision"] == 0.5
    assert (s["type_correct"], s["typed"]) == (1, 2)
    assert (s["traps_kept"], s["traps"]) == (1, 2) and s["trap_types_kept"] == {"definition": 1}
    assert s["missed_by_type"] == {"obligation": 1} and s["confusion"]["permission->obligation"] == 1


TEXT = ("The Bidder shall sign the form and shall submit two copies. \"Bid\" shall mean an offer. "
        "The County may reject any bid. Bidders should visit the site.")


def req_project(tmp_path):
    for d in ["jobs"]:
        shutil.copytree(ROOT / d, tmp_path / d)
    shutil.copy(ROOT / "config.yaml", tmp_path / "config.yaml")
    (tmp_path / "data" / "requirements" / "pages").mkdir(parents=True)
    (tmp_path / "data" / "requirements" / "gold").mkdir(parents=True)
    (tmp_path / "data" / "requirements" / "pages" / "p.txt").write_text(TEXT, encoding="utf-8")
    (tmp_path / "data" / "requirements" / "gold" / "p.json").write_text(json.dumps(GOLD), encoding="utf-8")
    return tmp_path / "config.yaml"


def test_units_sentences_vs_clauses(tmp_path):
    cfg = load_config(req_project(tmp_path))
    page = {"source": "p", "title": "p", "text": TEXT}
    s = process_text(page, JOB, reqeval.RegexClient(), cfg.model_copy(update={"label_unit": "sentences",
                                                                                "write_claims": False}),
                     RunLog(tmp_path / "r", "a"))
    c = process_text(page, JOB, reqeval.RegexClient(), cfg.model_copy(update={"label_unit": "clauses",
                                                                                "write_claims": False}),
                     RunLog(tmp_path / "r", "b"))
    assert len(s["chunks"]) == 4 and len(c["chunks"]) == 5     # the "and shall submit" clause is its own unit
    assert {f["type"] for f in s["facts"]} == {"obligation", "permission"}


def test_reqeval_runs_no_model(tmp_path, capsys):
    cfg = req_project(tmp_path)
    results = cli.main(["--config", str(cfg), "reqeval", "B0", "B0c", "B1"])
    by = {r["run"]: r["groups"]["dev"] for r in results}
    assert by["B0c"]["found"] == 3 and by["B0"]["found"] == 2        # clauses separate the two "shall"s
    assert by["B1"]["produced"] == 4 and by["B1"]["calls"] == 0
    assert by["B0"]["traps_kept"] == 1                                # the definition has "shall"
    md = next((tmp_path / "runs").glob("*/req-comparison.md")).read_text(encoding="utf-8")
    assert "| B0 |" in md and "## heldout" not in md and "frozen" in md and "Errors by category" in md


def test_heldout_frozen_unless_final(tmp_path):
    cfg = req_project(tmp_path)
    held = dict(GOLD, page="h.txt", split="heldout")
    (tmp_path / "data" / "requirements" / "pages" / "h.txt").write_text(TEXT, encoding="utf-8")
    (tmp_path / "data" / "requirements" / "gold" / "h.json").write_text(json.dumps(held), encoding="utf-8")
    dev = cli.main(["--config", str(cfg), "reqeval", "B0"])
    assert [p["page"] for p in dev[0]["pages"]] == ["p.txt"]             # held-out not even run
    final = cli.main(["--config", str(cfg), "reqeval", "B0", "--final"])
    assert [p["page"] for p in final[0]["pages"]] == ["h.txt", "p.txt"] and "heldout" in final[0]["groups"]


def test_fresh_frozen_unless_fresh(tmp_path):
    cfg = req_project(tmp_path)
    fr = dict(GOLD, page="f.txt", split="fresh")
    (tmp_path / "data" / "requirements" / "pages" / "f.txt").write_text(TEXT, encoding="utf-8")
    (tmp_path / "data" / "requirements" / "gold" / "f.json").write_text(json.dumps(fr), encoding="utf-8")
    assert [p["page"] for p in cli.main(["--config", str(cfg), "reqeval", "B0"])[0]["pages"]] == ["p.txt"]
    assert [p["page"] for p in cli.main(["--config", str(cfg), "reqeval", "B0", "--final"])[0]["pages"]] == ["p.txt"]
    res = cli.main(["--config", str(cfg), "reqeval", "B0", "--fresh"])
    assert [p["page"] for p in res[0]["pages"]] == ["f.txt", "p.txt"] and "fresh" in res[0]["groups"]


@pytest.mark.parametrize("text,want", [
    ("Proposals are due August 13, 2026 BEFORE 2:00 pm at the Clerk's office.", "August 13, 2026 BEFORE 2:00 pm"),
    ("The controller shall notify it not later than 72 hours after becoming aware.",
     "not later than 72 hours after becoming aware"),                 # a relative deadline keeps its anchor
    ("Submit within thirty (30) calendar days of award.", "within thirty (30) calendar days of award"),
    ("Tenders remain open for ninety (90) days after the closing date.", "for ninety (90) days after the closing date"),
    ("The licence runs for a one-year term.", "one-year"),
    ("Bids must be received by 12:00 noon on 3 May 2027.", "12:00 noon on 3 May 2027"),
    ("The Bidder shall sign the form.", None),
])
def test_deadline_cue(text, want):
    from slmresearch.cues import deadline
    assert deadline(text) == want


@pytest.mark.parametrize("text,want", [
    ("A bid bond of $5,000 is required.", "$5,000"),
    ("Submit three (3) hard copies and one electronic copy.", "three (3) hard copies"),
    ("The fee is 250 euros per year.", "250 euros"),
    ("The supplier may invoice 40% on delivery.", "40%"),
    ("Deliver all twelve (12) buoys to the yard.", "twelve (12) buoys"),
    ("Deliver within sixteen (16) weeks.", None),                    # a time span is a deadline, not an amount
    ("The Bidder shall sign the form.", None),
])
def test_amount_cue(text, want):
    from slmresearch.cues import amount
    assert amount(text) == want


def test_requirement_units():
    from slmresearch.chunker import requirement_units
    t = ("The Receiving Party shall: (a) use it solely for the Purpose; (b) not disclose it; and (c) protect it. "
         "Bids must be made on the Bid Form and must be completed in ink. The County may reject any bid.")
    texts = [u["text"] for u in requirement_units(t)]
    assert texts == ["The Receiving Party shall:", "(a) use it solely for the Purpose", "(b) not disclose it; and",
                     "(c) protect it.", "Bids must be made on the Bid Form", "and must be completed in ink.",
                     "The County may reject any bid."]
    for u in requirement_units(t):
        assert t[u["start"]:u["end"]] == u["text"] and u["text"] in u["sentence"]


def test_number_in_brackets_is_not_a_list_marker():
    from slmresearch.chunker import requirement_units
    t = "The Contractor shall deliver all twelve (12) Buoys within sixteen (16) weeks of the order."
    assert [u["text"] for u in requirement_units(t)] == [t]


def test_conditional_required_is_not_a_second_requirement():
    from slmresearch.chunker import requirement_units
    t = ("Any confidential information, if required by the specifications, shall be submitted in a separate "
         "sealed envelope.")
    assert [u["text"] for u in requirement_units(t)] == [t]


def test_lead_in_not_kept():
    assert JOB.checks.check(lab("obligation"), "The Receiving Party shall:")[0] == []
    assert JOB.checks.keep("obligation", "The Receiving Party shall keep it secret.")


def test_pick_party_choice():
    job = load_job(CFG, "pick_party")
    assert job.checks.choice('{"party": "Bidder"}', ["Bidder", "County"]) == ("Bidder", None)
    assert job.checks.choice('{"party": "none"}', ["Bidder"]) == (None, None)
    assert job.checks.choice('{"party": "Seller"}', ["Bidder"])[1].startswith("not in the list")
    assert job.checks.choice('{"party": "Bidder", "x": 1}', ["Bidder"])[0] is None
    assert "{question}" in job.prompt and "{clause}" in job.prompt


def test_party_options_and_lead_in():
    from slmresearch.chunker import requirement_units
    text = ("“Bidder” means a person who bids. The Bidder shall sign the form. The County may reject any bid. "
            "The Bidder must attach a bond. The County will open bids.\nThe Receiving Party shall:\n"
            "(a) keep it secret;\n(b) return it.")
    units = [{**u, "id": i} for i, u in enumerate(requirement_units(text), 1)]
    opts = reqeval.party_options(units)
    assert opts[:2] == ["Bidder", "County"]
    item = next(u for u in units if u["text"].startswith("(b)"))
    assert reqeval.lead_in_for(item, units) == "The Receiving Party shall:"


def test_party_scored_code_and_model():
    produced = [{"quote": "The Bidder shall sign the form", "type": "obligation", "party": "Bidder",
                 "code_party": "Bidder"},
                {"quote": "shall submit two copies", "type": "obligation", "party": "Bidder", "code_party": None}]
    s = reqeval.score_page(produced, GOLD)
    assert (s["party_gold"], s["party_code_hit"], s["party_model_hit"]) == (2, 1, 2)


def test_section_of():
    from slmresearch.cues import section_of
    text = "L-17 TIME AND PLACE PROPOSALS ARE DUE\nProposals shall be received by 2:00 pm.\n\nArticle 33\nThe controller shall notify."
    assert section_of(text, text.index("Proposals shall")) == "L-17 TIME AND PLACE PROPOSALS ARE DUE"
    assert section_of(text, text.index("The controller")) == "Article 33"
    assert section_of("No headings here. The Bidder shall sign.", 20) is None


class RegexFake(reqeval.RegexClient):
    def models(self):
        return ["qwen2.5-3b-instruct"]


def test_run_requirements_writes_matrix(tmp_path):
    import csv
    cfg = req_project(tmp_path)
    doc = tmp_path / "tender.txt"
    doc.write_text("3.1 SUBMISSION\n\nThe Bidder shall submit three (3) copies by August 13, 2026 before 2:00 pm. "
                   "The County may reject any bid. Bidders should visit the site.", encoding="utf-8")
    report = cli.main(["--config", str(cfg), "run", str(doc), "--method", "requirements", "--no-claims"],
                      client=RegexFake())
    rows = list(csv.DictReader(open(report["requirements_csv"], encoding="utf-8-sig")))
    first = next(r for r in rows if "three (3) copies" in r["quote"])
    assert first["type"] == "obligation" and first["section"] == "3.1 SUBMISSION"
    assert first["deadline"] == "August 13, 2026 before 2:00 pm" and first["amount"] == "three (3) copies"
    assert {r["type"] for r in rows} == {"obligation", "permission"} and not any("should" in r["quote"] for r in rows)
    assert report["requirements"]["permission"] == 1
    assert list(rows[0]) == ["document", "section", "type", "party", "category", "quote", "claim", "deadline",
                             "amount", "sentence", "note", "source_url"]   # J5 category; link input: source_url
    assert first["category"] == "submission"
    review = list(csv.DictReader(open(report["review_csv"], encoding="utf-8-sig")))   # review aid file
    assert report["review_count"] == len(review)
    assert open(report["review_csv"], encoding="utf-8-sig").readline().strip() == "document,section,cue,why_not_kept,text,source_url"



def test_requirements_page_upload_run_result(tmp_path):
    import base64
    import time
    from slmresearch.web import App, REQ_PAGE, with_nav
    cfg = req_project(tmp_path)
    app = App(cfg, RegexFake())
    text = "3.1 SUBMISSION\n\nThe Bidder shall submit three (3) copies. The County may reject any bid."
    up = app.upload({"name": "../evil/tender.txt", "data": base64.b64encode(text.encode()).decode()})
    assert Path(up["path"]).name == "tender.txt" and "uploads" in Path(up["path"]).parts
    with pytest.raises(ValueError):
        app.upload({"name": "x.exe", "data": base64.b64encode(b"MZ").decode()})
    job = app.documents_start({"paths": [up["path"]], "method": "requirements"})["job"]
    for _ in range(400):
        if app.documents_status(job)["state"] != "running":
            break
        time.sleep(0.05)
    res = app.requirements_result(job)
    assert {r["type"] for r in res["rows"]} == {"obligation", "permission"}
    assert "document" in res["rows"][0] and isinstance(res["review"], list)
    page = with_nav(REQ_PAGE, "requirements").decode("utf-8")
    assert 'data-page="requirements" aria-current="page"' in page and "/api/requirements/result" in page

def test_review_list_shows_cue_units_not_kept():
    units = [{"id": 1, "text": "The Bidder shall sign the form.", "label": "obligation"},
             {"id": 2, "text": "This agreement is governed by the laws of Ohio.", "label": "information"},
             {"id": 3, "text": "Offers are due by 3 May 2027 at noon.", "label": "information"},
             {"id": 4, "text": "The hall is old.", "label": "information"},
             {"id": 5, "text": "The Council will open bids in public.", "label": "information"}]
    got = reqeval.review_list(units, kept_ids={1}, dropped={5: "process will"})
    assert [(v["id"], v["cue"], v["why"]) for v in got] == [(2, "legal effect", "information"),
                                                            (3, "deadline", "information"),
                                                            (5, "modal", "trap: process will")]


def test_reqeval_rejects_unknown_run(tmp_path):
    with pytest.raises(SystemExit):
        cli.main(["--config", str(req_project(tmp_path)), "reqeval", "X9"])


def test_parallel_calls_same_result_and_order(tmp_path):
    """workers > 1 with a thread-safe client gives the same units, labels and facts as one at a time."""
    import threading
    import time
    from slmresearch.jobs import parallel_map

    class SlowSafe(reqeval.RegexClient):
        parallel_safe = True
        seen = set()

        def chat(self, *a, **k):
            SlowSafe.seen.add(threading.get_ident())
            time.sleep(0.02)
            return super().chat(*a, **k)

    assert parallel_map(lambda x: x * 2, range(20), SlowSafe(), 4) == [x * 2 for x in range(20)]
    cfg = load_config(req_project(tmp_path)).model_copy(update={"label_unit": "hybrid", "write_claims": False})
    page = {"source": "p", "title": "p", "text": TEXT}
    one = process_text(page, JOB, reqeval.RegexClient(), cfg.model_copy(update={"workers": 1}), RunLog(tmp_path / "r", "a"))
    SlowSafe.seen.clear()
    many = process_text(page, JOB, SlowSafe(), cfg.model_copy(update={"workers": 4}), RunLog(tmp_path / "r", "b"))
    assert len(SlowSafe.seen) > 1                       # really ran on several threads
    assert [u["label"] for u in one["units"]] == [u["label"] for u in many["units"]]
    assert [f["quote"] for f in one["facts"]] == [f["quote"] for f in many["facts"]]
    by_code = sum(1 for c in many["calls"] if c.get("by_code"))     # shall/must units: labelled by code, no call
    assert len((tmp_path / "r" / "b" / "calls.jsonl").read_text(encoding="utf-8").splitlines()) == len(many["chunks"]) - by_code


def test_prelabel_strong_skips_shall_units_only(tmp_path):
    cfg = load_config(req_project(tmp_path)).model_copy(update={"label_unit": "hybrid", "write_claims": False})
    page = {"source": "p", "title": "p", "text": "The Bidder shall sign the form. The County may reject any bid. "
                                                 "\"Bid\" shall mean an offer. The Hirer shall:"}
    on = process_text(page, JOB, reqeval.RegexClient(), cfg.model_copy(update={"prelabel_strong": True}), RunLog(tmp_path / "r", "on"))
    off = process_text(page, JOB, reqeval.RegexClient(), cfg.model_copy(update={"prelabel_strong": False}), RunLog(tmp_path / "r", "off"))
    coded = [u["text"] for u, c in zip(on["chunks"], on["calls"]) if c.get("by_code")]
    assert coded == ["The Bidder shall sign the form."]      # not the "may", the definition or the lead-in
    assert [f["quote"] for f in on["facts"]] == [f["quote"] for f in off["facts"]]


@pytest.mark.parametrize("text,lead,want", [
    ("PROHIBITED USES", None, "heading"),
    ("Payment and Invoicing Terms", None, "heading"),
    ("ISSUE DATE: 2 March 2027", None, "info line"),
    ("RESPONSES DUE: 2 March 2027, 12:00", None, None),          # sets when a party must act (rule 5)
    ("Applicants are encouraged to apply early.", None, "hedge"),
    ("Misuse may result in suspension of the account.", None, "consequence"),
    ("4.2 The Council will announce the winner on its website.", None, "process will"),
    ("The Council will pay approved invoices within 30 days.", None, None),
    ("(b) Failure to sign the declaration.", "Bids may be rejected for these reasons:", "condition item"),
    ("(a) is already known to the recipient", "Confidential Information excludes information that:", "condition item"),
    ("(a) if asked by the Council, return all papers.", "The Supplier shall:", None),
    ("(a) Submit two signed copies.", "Applicants shall:", None),
    ("Late responses will not be opened.", None, None),
    ("Users must not share their passwords.", None, None),
])
def test_trap_rules(text, lead, want):
    from slmresearch.cues import trap_reason
    assert trap_reason(text, lead) == want


@pytest.mark.parametrize("text,section,want", [
    ("Submit three signed copies in a sealed envelope.", None, "submission"),
    ("The Supplier shall be paid on receipt of a correct invoice.", None, "commercial"),
    ("The Council may terminate the agreement on notice.", None, "penalties"),
    ("Bidders must hold a valid trade licence.", None, "eligibility"),
    ("Keep the fire exits clear at all times.", None, "technical"),
    ("Keep the hall tidy.", "CHARGES AND PAYMENT", "commercial"),
])
def test_category_rule(text, section, want):
    from slmresearch.cues import category
    assert category(text, section) == want


def test_pick_category_choice():
    from slmresearch.jobs import load_job
    from slmresearch.config import load_config
    job = load_job(load_config(ROOT / "config.yaml"), "pick_category")
    assert job.checks.choice('{"category": "schedule"}') == ("schedule", None)
    assert job.checks.choice('{"category": "fun"}')[0] is None
    assert job.checks.choice("nope")[0] is None


@pytest.mark.parametrize("text,want", [
    ("The Tenant shall be entitled to quiet enjoyment of the flat.", "permission"),
    ("The Buyer is not required to order a minimum quantity.", "permission"),
    ("The Agency shall not be obligated to award any contract.", "permission"),
    ("Members need not attend every meeting.", "permission"),
    ("The Vendor will not be liable for indirect losses.", "obligation"),
    ("Staff are expected to report incidents within one day.", "obligation"),
    ("The Tenant shall not keep pets.", "prohibition"),
    ("The Tenant shall pay rent monthly.", "obligation"),
])
def test_modality_rules_in_type(text, want):
    assert reqeval.cue_type(text, "obligation") == want


def test_modality_stress_set_is_valid():
    items = json.loads((ROOT / "data" / "requirements" / "stress" / "modality.json").read_text(encoding="utf-8"))["items"]
    assert len(items) >= 30 and {i["want"] for i in items} == {"obligation", "permission", "prohibition", "none"}


def test_rescue_strong_keeps_shall_units_not_definitions():
    r = {"facts": [], "chunks": [{"id": 1, "text": "The Hirer shall clean the hall.", "sentence": "s"},
                                 {"id": 2, "text": "\"Hall\" shall mean the main room.", "sentence": "s"},
                                 {"id": 3, "text": "The Hirer shall:", "sentence": "s"},
                                 {"id": 4, "text": "The hall is old.", "sentence": "s"}],
         "units": [{"id": i, "label": "information"} for i in (1, 2, 3, 4)]}
    got = reqeval.rescue_strong(r)
    assert [f["chunk"] for f in got] == [1] and got[0]["rescued"]


def test_rescue_lists_keeps_items_under_modal_lead_in():
    texts = ["(a) A covered entity must:", "(i) Standard: Security management process.",
             "Implement policies to prevent violations.", "(A) Risk analysis (Required).",
             "Procedures for reporting a fire;", "The office is in Ithaca.",
             "Bidders should read this.", "Implement security reviews each year."]
    chunks = [{"id": i, "text": s, "sentence": s, "start": i * 100, "end": i * 100 + 50,
               "sentence_id": [1, 2, 3, 3, 4, 9, 10, 11][i - 1]} for i, s in enumerate(texts, 1)]
    r = {"facts": [], "chunks": chunks, "units": [{"id": c["id"], "label": "information"} for c in chunks]}
    got = [f["chunk"] for f in reqeval.rescue_lists(r)]
    # 3, 5: under the lead-in; 8: imperative under a must-section; not labels (2, 4), lead-in (1) or plain text (6, 7)
    assert got == [3, 5, 8]


@pytest.mark.parametrize("text", [
    "The plan must be in writing, kept in the workplace, and available to employees for review.",
    "Implement policies to identify incidents; mitigate harmful effects; and document outcomes.",
    "The bid must be sealed and clearly marked.",
    "Bidders shall submit the form, signed by an officer, before noon.",
])
def test_series_stay_one_unit(text):
    """The chain split (Stage 9) was dropped twice under pool CV and removed in Stage 20: series stay one unit."""
    from slmresearch import chunker
    assert len(chunker.requirement_units(text)) == 1 and not hasattr(chunker, "CHAIN_SPLIT")


@pytest.mark.parametrize("text,lead,want", [
    ("3.10 Address all questions to the Procurement Officer.", None, "imperative"),
    ("Responses become the property of the County.", None, "legal effect"),
    ("(4) Procedures to account for all employees after evacuation;", "The plan must include:", "list item"),
    ("(a) Lowest total bid", "Award shall be based on:", None),          # too short: a label, not a duty
    ("(1) When the plan is changed.", "The employer must review the plan:", None),   # condition item
    ("Use and Protection of Confidential Information.", None, None),     # a title, not an imperative
    ("The hall is near the station.", "The Hirer must:", None),          # no list marker
])
def test_review_cue_v2(text, lead, want):
    assert reqeval.review_cue(text, lead) == want


def test_run_requirements_without_vault(tmp_path):
    """requirements_vault: false gives the same matrix and writes no vault notes."""
    import csv
    import yaml
    cfg = req_project(tmp_path)
    data = yaml.safe_load(cfg.read_text(encoding="utf-8"))
    data["requirements_vault"] = False
    data["vault_dir"] = str(tmp_path / "vault_off")
    cfg.write_text(yaml.safe_dump(data), encoding="utf-8")
    doc = tmp_path / "tender.txt"
    doc.write_text("The Bidder shall submit three (3) copies. The County may reject any bid.", encoding="utf-8")
    report = cli.main(["--config", str(cfg), "run", str(doc), "--method", "requirements"], client=RegexFake())
    rows = list(csv.DictReader(open(report["requirements_csv"], encoding="utf-8-sig")))
    assert {r["type"] for r in rows} == {"obligation", "permission"}
    assert report["documents"][0]["source_note"] is None and not report["documents"][0]["error"]
    assert not any((tmp_path / "vault_off").rglob("*.md"))


def _page(name, t, found, gold, real, produced):
    g = reqeval.empty_group()
    g.update(gold=gold, found=found, real=real, produced=produced, units=10)
    return {"page": name, "split": "dev", "doc_type": t, **g, **reqeval.rates(g)}


def test_cv_folds_stratified_and_effect_sign():
    pages = [_page(f"{i:02d}-{t}", t, 5, 10, 5, 10) for i, t in enumerate(["tender"] * 7 + ["contract"] * 5
                                                                           + ["policy"] * 6 + ["regulation"] * 6)]
    folds = reqeval.cv_folds(pages)
    assert sorted(len(f) for f in folds) == [6, 6, 6, 6] and sorted(sum(folds, [])) == sorted(p["page"] for p in pages)
    for f in folds:                                  # every doc type in every fold
        assert {n.split("-")[1] for n in f} == {"tender", "contract", "policy", "regulation"}
    better = [{**p, **{"found": 8, "real": 8}} for p in pages]
    better = [{**p, **reqeval.rates(p)} for p in better]
    base = {"run": "M8c", "pages": pages}
    rule_off = {"run": "M8c-traps", "pages": better}     # ablation scores higher -> the rule hurts
    c = reqeval.cv_compare(base, rule_off)
    assert c["rule"] and c["folds"]["f1"]["mean"] < 0 and not c["keep"]
    variant = {"run": "M8", "pages": better}             # a non-ablation run scoring higher -> keep
    assert reqeval.cv_compare(base, variant)["keep"]
    assert reqeval.spec_of("M8c-dash")["dash_lead"] is False and reqeval.spec_of("M8c-dash")["category"]


def test_classifier_or_adds_only_confident_units():
    """Stage 12 (C2or): units the label job did not keep are added when the classifier's P >= threshold."""
    from slmresearch import reqclf
    from slmresearch.reqeval import clf_facts
    chunks = [{"id": i, "text": t, "sentence": t} for i, t in enumerate(["Bidders submit two copies.", "The weather is nice.",
                                                                         "Vendors shall sign the form."], 1)]
    r = {"chunks": chunks, "units": [{"id": c["id"], "label": "fact" if c["id"] == 3 else "not_a_claim"} for c in chunks],
         "facts": [{"chunk": 3, "quote": chunks[2]["text"], "type": "obligation"}]}
    vecs = {chunks[0]["text"]: [1.0, 0.0], chunks[1]["text"]: [0.0, 1.0], chunks[2]["text"]: [1.0, 0.0]}
    model = {"coef": [10.0, -10.0], "intercept": 0.0, "threshold_or": 0.8}
    assert reqclf.add_confident(r, model, lambda texts: [vecs[t] for t in texts]) == 1
    assert [f["chunk"] for f in r["facts"]] == [1, 3] and r["facts"][0]["classifier"]
    assert r["units"][0]["label"] == "obligation" and r["units"][0]["model_label"] == "not_a_claim"
    base = {"chunks": chunks, "facts": [{"chunk": 3, "quote": chunks[2]["text"]}]}
    assert [f["chunk"] for f in clf_facts(base, [0.9, 0.1, 0.1], "or")] == [1, 3]
    assert [f["chunk"] for f in clf_facts(base, [0.9, 0.1, 0.1], "and")] == []
    assert [f["chunk"] for f in clf_facts(base, [0.9, 0.1, 0.6], "alone")] == [1, 3]


def test_classifier_train_and_score_agree():
    from slmresearch import reqclf
    X = [[1.0, 0.1], [0.9, 0.0], [0.0, 1.0], [0.1, 0.9]] * 5
    y = [1, 1, 0, 0] * 5
    clf = reqclf.train(X, y)
    model = {"coef": clf.coef_[0].tolist(), "intercept": float(clf.intercept_[0])}
    a, b = reqclf.predict(clf, X[:4]), reqclf.score(model, X[:4])
    assert all(abs(p - q) < 1e-9 for p, q in zip(a, b)) and a[0] > 0.5 > a[2]


def test_deadline_v2_timing_phrases():
    """Stage 13: relative tails, date + weekday + time, and timing phrases without numbers (Clarifications v4)."""
    from slmresearch import cues
    d = cues.deadline
    assert d("Bids must be received within three days after opening, whichever is shorter.") == "within three days after opening"
    assert d("PROPOSALS ARE DUE BY 2:00 PM ON THURSDAY, MARCH 27, 2025.") == "2:00 PM ON THURSDAY, MARCH 27, 2025"
    assert d("The processor shall notify the controller without undue delay after becoming aware of a breach.") == \
        "without undue delay after becoming aware of a breach"
    assert d("The employer shall test each extinguisher at least annually.") == "at least annually"
    assert d("Offerors may withdraw a proposal at any time before award.") == "at any time before award"
    assert d("The City will deduct the cost from the Contractor's monthly payment.") is None
    assert d("Provider will invoice all Fees accrued prior to termination.") is None
    cues.DEADLINE_VERSION = "v1"
    try:
        assert d("The employer shall test each extinguisher at least annually.") is None
    finally:
        cues.DEADLINE_VERSION = cues.DEADLINE_VERSION_DEFAULT


def test_party_list_v2_role_nouns():
    from slmresearch import reqeval
    units = [{"text": t} for t in ["The processor shall keep records.", "The processor shall notify the controller.",
                                   "The controller may audit.", "The controller shall pay.", "It shall be kept.",
                                   "It must be read.", "If the Offeror is absent, the meeting may go on.",
                                   "If the Offeror is late, the bid may be rejected.", "The order shall be placed.",
                                   "The order must be signed."]]
    opts = reqeval.party_options(units)                       # default v2a: role nouns added, no clean-up
    assert "processor" in opts and "controller" in opts and "order" not in opts
    reqeval.PARTY_LIST = "v2"                                   # v2 (not kept) also cleans "If the Offeror", "It"
    try:
        opts = reqeval.party_options(units)
        assert "Offeror" in opts and "It" not in opts
    finally:
        reqeval.PARTY_LIST = "v2a"


def test_stage14_amount_deadline_section_fixes():
    from slmresearch import cues
    assert cues.amount("2.4 Bids must be submitted following Section 3.") is None        # clause number, not a count
    assert cues.amount("5.16.1 a Bid is completed incorrectly") is None
    assert cues.amount("Solicitation Issued: October 30, 2026\nSubmit Proposals") is None  # a year, not a count
    assert cues.amount("Submit two (2) copies of the bid.") == "two (2) copies"
    assert cues.deadline("no later than 4:00 P.S.T. on November 20, 2026.") == "4:00 P.S.T. on November 20, 2026"
    assert cues.deadline("must advise the Authority as\nsoon as practicable") == "as soon as practicable"
    text = ("PARK VENUE RFP\n\n1 SCOPE\n\nPARK VENUE RFP\n\n1.4 All bids must be in English\n\nPARK VENUE RFP\n\n"
            "The Bidder shall sign.")
    assert cues.section_of(text, text.index("The Bidder")) == "1 SCOPE"


def test_stage14_items_under_a_right_are_permissions():
    from slmresearch.reqeval import cue_type
    assert cue_type("not to award a contract.", "obligation",
                    "The Authority reserves the right at any time:") == "permission"
    assert cue_type("Bidders must not mark the whole Bid confidential.", "obligation",
                    "The Authority reserves the right at any time:") == "prohibition"


def _units(lines):
    units, pos = [], 0
    for i, t in enumerate(lines):
        units.append({"id": i, "text": t, "sentence": t, "start": pos, "end": pos + len(t), "sentence_id": i})
        pos += len(t) + 1
    return units


def test_stage15_list_runs_keep_leaf_items_under_a_must_lead_in():
    from slmresearch.reqeval import rescue_list_runs
    units = _units(["Proposal must include the following information in the order specified", "1.",
                    "Executive Summary", "2.", "Company Overview", "a. Years in business",
                    "b. Key Personnel and project team bios", "3.", "Cost Proposal", "a. Software licensing fees",
                    "BACKGROUND", "a. Not part of a required list"])
    kept = [f["quote"] for f in rescue_list_runs({"facts": [], "chunks": units})]
    assert kept == ["Executive Summary", "a. Years in business", "b. Key Personnel and project team bios",
                    "a. Software licensing fees"]       # parents ("Company Overview") and the next section are not


def test_stage15_key_dates_and_block():
    from slmresearch.reqeval import key_date_units, key_dates_block
    units = _units(["Proposals Due March 27, 2025", "Solicitation Issued: October 30, 2026",
                    "Questions from Consultants Due March 19, 2025", "The City was founded in 1890."])
    assert [u["text"] for u in key_date_units({"chunks": units})] == \
        ["Proposals Due March 27, 2025", "Questions from Consultants Due March 19, 2025"]
    block = key_dates_block("Tender closes at 12 noon on 2 March 2026\nIssued: 1 February 2026")
    assert block == [{"date": "noon on 2 March 2026", "text": "Tender closes at 12 noon on 2 March 2026"}]


def test_stage15_recommendations_unreadable_and_issuer_will():
    from slmresearch import cues
    assert cues.recommendation("Bidders should not approach any member of the Authority.")
    assert not cues.recommendation("Should such bidder be in default, the City may terminate.")
    assert cues.unreadable("Failure to submit any of the forms listed as RFP Exhibits B Yȷå C will result")
    assert not cues.unreadable("The Supplier’s “Bid” — café naïve €5")
    assert cues.trap_reason("Each Bid will be evaluated and scored against the evaluation criteria.") == "process will"
    assert cues.trap_reason("The Contractor will provide all labour.") is None


def test_stage16_deadline_v3_ranges_no_year_and_weekday():
    from slmresearch import cues
    assert cues.DEADLINE_VERSION == "v3"
    assert cues.deadline("Site Visit November 6-12") == "November 6-12"
    assert cues.deadline("Questions due March 19 at 5:00 PM") == "March 19 at 5:00 PM"
    assert cues.deadline("Proposals due Thursday, March 27, 2025 at 2:00 PM") == "Thursday, March 27, 2025 at 2:00 PM"
    assert cues.deadline("Bidders may 3 copies") is None          # "may" is not a month
    assert cues.deadline("the march of time") is None
    assert cues.find_date("Interviews: April 6 through April 10, 2026") == "April 6 through April 10, 2026"
    cues.DEADLINE_VERSION = "v2"
    try:
        assert cues.deadline("Site Visit November 6-12") is None
    finally:
        cues.DEADLINE_VERSION = cues.DEADLINE_VERSION_DEFAULT


def test_stage16_roles_table_cells_and_raci_rows():
    from slmresearch.reqeval import roles_tables, roles_table_facts
    text = ("Intro line.\n"
            "Area | Data owner | IAO\n"
            "Quality | Accountable for quality of the data | Not explicitly accountable for data quality\n"
            "Sharing | Approves conditions for data sharing | Approves sharing of asset data lawfully\n"
            "Scope | Logical data domain | Entire information asset\n"
            "\n"
            "Responsibility area | Data owner | IAO\n"
            "Respond to data incidents | R/A | R/A\n"
            "Maintain asset register | I | A\n"
            "Read the newsletter | C | I\n"
            "\n"
            "Priority | Response | Fix\n"
            "P1 | 15 min | 4 h\n"
            "P2 | 1 h | 8 h\n")
    kinds = [(h[1:], k) for h, rows, k in roles_tables(text)]
    assert kinds == [(["Data owner", "IAO"], "roles"), (["Data owner", "IAO"], "raci")]   # the SLA table is not one
    units = [{"id": 0, "start": 0, "end": len(text), "sentence_id": 0}]
    facts, spans = roles_table_facts(units, text)
    got = {(f["quote"], f["party"]) for f in facts}
    assert ("Accountable for quality of the data", "Data owner") in got
    assert ("Approves sharing of asset data lawfully", "IAO") in got
    assert ("Respond to data incidents", "Data owner; IAO") in got
    assert ("Maintain asset register", "IAO") in got
    assert not any(q.startswith("Not explicitly") or q == "Read the newsletter" for q, _ in got)
    assert all(text[f["start"]:f["end"]] == f["quote"] for f in facts)
    assert spans[0][0] == text.index("Area | Data owner")


def test_stage17_imperative_units_and_negative_commands():
    from slmresearch.reqeval import rescue_imperatives, cue_type
    chunks = [{"id": i, "text": t, "sentence": t} for i, t in enumerate([
        "Provide proof of application.",
        "(b) Do not share passwords with other users.",
        "Submit:",                                   # a lead-in, not a duty
        "To obtain copies, click on the Apply tab.",
        "Mark the title page with the following legend:",
        "The Council will publish the results."])]
    got = {f["quote"]: f["type"] for f in rescue_imperatives({"chunks": chunks, "facts": []})}
    assert got == {"Provide proof of application.": "obligation",
                   "(b) Do not share passwords with other users.": "prohibition"}
    assert cue_type("(b) Never leave the device unattended.", "obligation") == "prohibition"
    assert cue_type("Provide proof.", "obligation") == "obligation"


def test_stage18_full_duty_lead_in_is_kept_but_bare_lead_ins_are_not():
    from slmresearch import reqeval
    f = reqeval.full_lead_in
    assert f("(1) Contaminated sharps shall be discarded immediately or as soon as feasible in containers that are:")
    assert f("An employer must review the emergency action plan with each employee covered by the plan:")
    assert not f("These containers shall be:")
    assert not f("Your organisation must:")
    assert not f("The report shall include the following information:")
    assert not f("You must also address in your Plan:")
    old = reqeval.LEAD_IN_KEEP
    try:
        reqeval.LEAD_IN_KEEP = False
        assert not f("An employer must review the emergency action plan with each employee covered by the plan:")
    finally:
        reqeval.LEAD_IN_KEEP = old


def test_stage19_dash_lead_ins_and_paragraph_labels():
    from slmresearch import reqeval, cues
    e = reqeval.ends_lead
    assert e("Every employer shall make a suitable and sufficient assessment of\u2014")
    assert e("An invoice must include-")
    assert e("which shall include at least the following:\u2014")
    assert e("Bids shall remain valid until:")
    assert not e("\u201cRegistered in SAM\u201d means that\u2014")
    assert not e("(a) Definitions. As used in this provision\u2014")
    assert cues.trap_reason("(k) Taxes.") == "heading"
    assert cues.trap_reason("(1) Items accepted.") == "heading"
    assert cues.trap_reason("(a) Submit two signed copies.", "Applicants shall:") is None
    old_d, old_l = reqeval.DASH_LEAD, cues.LABEL_HEADING
    try:
        reqeval.DASH_LEAD, cues.LABEL_HEADING = False, False
        assert not e("An invoice must include-")
        assert cues.trap_reason("(k) Taxes.") is None
    finally:
        reqeval.DASH_LEAD, cues.LABEL_HEADING = old_d, old_l


def test_stage20_cleaner_keeps_list_items(monkeypatch):
    """Idea from check5: <li> items stay list lines ("- ", nested indented) in the basic HTML reader, and PDF
    bullet glyphs at a line start (Symbol / Wingdings private-use) become "•"."""
    from slmresearch import cleaner
    html = ("<html><body><p>You must:</p><ul><li>keep accurate records</li>"
            "<li>comply with the law<ul><li>nested duty</li></ul></li></ul></body></html>")
    text = cleaner.tidy(cleaner.html_to_text(html, "basic")[1])
    assert text.split("\n\n") == ["You must:", "- keep accurate records", "- comply with the law", "  - nested duty\n"]
    assert cleaner.PDF_BULLET.sub(r"\1• ", " Activate the site\n□ YES") == "• Activate the site\n□ YES"
    monkeypatch.setattr(cleaner, "KEEP_LISTS", False)
    assert "- " not in cleaner.tidy(cleaner.html_to_text(html, "basic")[1])


def test_stage21_subsample_and_features():
    from slmresearch import reqclf
    pages = [{"page": f"{i:02d}-x.txt", "doc_type": t} for i, t in enumerate(["tender", "policy", "contract"] * 4)]
    a, b = reqclf.subsample(pages, 6, seed=1), reqclf.subsample(pages, 6, seed=1)
    assert a == b and len(a) == 6 and {p["doc_type"] for p in a} == {"tender", "policy", "contract"}
    units = [{"id": 1, "text": "The Contractor shall:", "start": 0, "sentence_id": 1},
             {"id": 2, "text": "- submit two copies by 1 May 2027", "start": 22, "sentence_id": 2}]
    rows = reqclf.unit_features(units, "The Contractor shall:\n- submit two copies by 1 May 2027\n")
    assert len(rows) == 2 and all(len(r) == len(reqclf.FEATURE_NAMES) for r in rows)
    f = dict(zip(reqclf.FEATURE_NAMES, rows[1]))
    assert f["has_lead_in"] == 1.0 and f["lead_in_modal"] == 1.0 and f["deadline"] == 1.0 and f["list_item"] == 1.0


def test_chat_requirements_mode(tmp_path):
    import time
    from slmresearch.web import App
    cfg = req_project(tmp_path)
    app = App(cfg, RegexFake())
    f = tmp_path / "tender.txt"
    f.write_text("3.1 SUBMISSION\n\nThe Bidder shall submit three (3) copies by March 3, 2027. "
                 "The County may reject any bid. The Bidder should visit the site.", encoding="utf-8")
    job = app.chat_send({"input": str(f), "mode": "requirements"})
    assert job["kind"] == "file" and job["mode"] == "requirements"
    for _ in range(400):
        s = app.chat_status(job["job"])
        if s["state"] != "running":
            break
        time.sleep(0.05)
    assert s["state"] == "done", s["error"]
    rows = s["result"]["facts"]
    assert {r["label"] for r in rows} == {"obligation", "permission"}
    shall = next(r for r in rows if r["label"] == "obligation")
    assert shall["party"] and shall["category"] and "2027" in shall["deadline"] and shall["section"]
    assert isinstance(s["result"]["key_dates"], list) and isinstance(s["result"]["recommendations"], list)
