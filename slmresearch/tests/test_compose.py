"""Ask's final step (jobs/compose_answer + ask.compose_answer + models.py + the Chat flag).
Fake model, fake embeddings and a fake lms; LM Studio is never contacted."""
import json
import time

import pytest

from slmresearch import ask, models
from slmresearch.config import load_config
from slmresearch.jobs import load_job
from test_ask import BRIDGE, CARS, EMBED, LIBRARY, ROOT, FakeEmbed, Scripted, project, vault_with

C = load_job(load_config(ROOT / "config.yaml"), "compose_answer").checks
FACTS = {1: "The Union Chain Bridge was built by retired naval captain Samuel Brown.",
         2: "The Union Chain Bridge was completed in 1820.",
         3: "Creatine and/or GAA may have some therapeutic benefit for patients with CFS, ME, and/or fibromyalgia.",
         4: "The benefits of creatine monohydrate supplementation go well beyond increasing muscle Cr and PCr levels."}


def composed(*sentences, gap=""):
    return json.dumps({"gap": gap, "sentences": [{"text": t, "facts": f} for t, f in sentences]})


# ----- the code checks -----

def test_compose_keeps_a_sentence_that_combines_facts():
    g = C.check_compose(composed(("Retired naval captain Samuel Brown built the Union Chain Bridge, "
                                  "completed in 1820.", [1, 2])), FACTS, "Who built the Union Chain Bridge?")
    assert g["answerable"] and len(g["sentences"]) == 1 and not g["removed"]


def test_compose_strips_citation_marks_before_the_number_check():
    g = C.check_compose(composed(("The bridge was completed in 1820 [2].", [2])), FACTS, "When?")
    assert g["sentences"][0]["text"] == "The bridge was completed in 1820."


@pytest.mark.parametrize("text,facts,why", [
    ("The bridge was completed in 1821.", [2], "number not in the cited facts"),
    ("The bridge was not built by Samuel Brown.", [1], "turns a fact around"),
    ("Thomas Telford built the Union Chain Bridge.", [1], "name not in the cited facts: Telford"),   # 1st word skipped
    ("Creatine raises muscle creatine and phosphocreatine levels.", [4], "term not in the facts: phosphocreatine"),
    ("The bridge is old.", [9], "cites no given fact"),
])
def test_compose_removes_what_changes_or_adds_a_fact(text, facts, why):
    g = C.check_compose(composed((text, facts)), FACTS, "Tell me about it")
    assert not g["sentences"] and why in g["removed"][0]["why"]


def test_gap_line_is_kept_unless_it_denies_what_a_fact_covers():
    ok = C.check_compose(composed(("Samuel Brown built it.", [1]), gap="The notes do not say how long the bridge is."),
                         FACTS, "How long is the Union Chain Bridge?")
    assert ok["gap"] == "The notes do not say how long the bridge is."
    town = C.check_compose(composed(gap="The notes do not say why a traveler should visit the town."), FACTS, "why go?")
    assert town["gap"]                                   # one shared word is fine
    bad = C.check_compose(composed(("Creatine may help.", [3]),
                                   gap="The notes do not mention muscle benefits or conditions like fibromyalgia."),
                          FACTS, "What are the benefits of creatine?")
    assert bad["gap"] == "" and "fibromyalgia" in bad["removed"][-1]["why"]
    nums = C.check_compose(composed(gap="The notes do not say what happened in 1999."), FACTS, "What happened?")
    assert nums["gap"] == ""


def test_compose_rejects_the_wrong_shape():
    assert C.check_compose('{"answerable": true, "sentences": []}', FACTS, "q")["error"].startswith("schema")
    assert C.check_compose("not json", FACTS, "q")["error"].startswith("not JSON")


# ----- ask.answer with the final step -----

def test_answer_with_final_step_uses_the_big_model_and_swaps_it_in(tmp_path):
    cfg = project(tmp_path)
    v = vault_with(tmp_path, cfg)
    order = [f["text"] for f in ask.search(ask.load_facts(v), "When did the Varn Bridge open?", cfg, 4, EMBED)[0]]
    n = order.index(BRIDGE) + 1
    model = Scripted({"gap": "", "sentences": [{"text": "The Varn Bridge opened in 1911, with a single lane.",
                                                "facts": [n]}]})
    swaps = []
    r = ask.answer(v, cfg, "When did the Varn Bridge open?", model, top_k=4, embed=EMBED, compose=True,
                   swap=lambda m, a: swaps.append((m, list(a))) or "loaded it (20 s)")
    assert swaps == [("zai-org/glm-4.7-flash", ["-c", "16384", "--parallel", "1", "--ttl", "600"])]
    assert len(model.prompts) == 1 and "last step of a notes system" in model.prompts[0]
    assert r["composed"] and r["answerable"] and r["answer_model"] == "zai-org/glm-4.7-flash"
    assert r["swap"] == "loaded it (20 s)" and r["sentences"][0]["facts"] == [n]
    assert next(f for f in r["facts"] if f["n"] == n)["cited"]


def test_final_step_follow_up_shows_the_previous_question(tmp_path):
    cfg = project(tmp_path)
    v = vault_with(tmp_path, cfg)
    gap = "The notes do not say when the Varn Bridge opened or how busy it is."   # words of both questions
    model = Scripted({"gap": gap, "sentences": []})
    r = ask.answer(v, cfg, "and how busy is it?", model, previous="When did the Varn Bridge open?", top_k=4,
                   embed=EMBED, compose=True)
    assert "Previous question: When did the Varn Bridge open?\nQuestion: and how busy is it?" in model.prompts[0]
    assert r["composed"] and not r["answerable"] and r["gap"] == gap


def test_final_step_failure_falls_back_to_the_usual_answer(tmp_path):
    cfg = project(tmp_path)
    v = vault_with(tmp_path, cfg)
    order = [f["text"] for f in ask.search(ask.load_facts(v), "How busy is the Varn Bridge?", cfg, 4, EMBED)[0]]
    model = Scripted({"answerable": True, "sentences": [{"text": CARS, "facts": [order.index(CARS) + 1]}]})
    calls = []

    def swap(m, a):
        calls.append(m)
        if m == "zai-org/glm-4.7-flash":
            raise RuntimeError("lms load failed: not enough memory")
        return "loaded qwen (4 s)"
    r = ask.answer(v, cfg, "How busy is the Varn Bridge?", model, top_k=4, embed=EMBED, compose=True, swap=swap)
    assert calls == ["zai-org/glm-4.7-flash", cfg.model]          # tried GLM, then put the 3B back
    assert "final step failed" in r["note"] and "not enough memory" in r["note"]
    assert not r.get("composed") and r["answerable"] and r["sentences"][0]["text"] == CARS


# ----- models.py (fake lms) -----

class FakeLms:
    def __init__(self, loaded):
        self.loaded, self.calls = list(loaded), []

    def __call__(self, args):
        self.calls.append(args)
        if args[:2] == ["ps", "--json"]:
            return json.dumps([{"identifier": m, "type": "llm"} for m in self.loaded] +
                              [{"identifier": "nomic-embed", "type": "embedding"}])
        if args[0] == "unload":
            self.loaded.remove(args[1])
        if args[0] == "load":
            self.loaded.append(args[1])
        return ""


def test_use_swaps_models_and_leaves_embeddings_alone():
    lms = FakeLms(["qwen2.5-3b-instruct"])
    note = models.use("zai-org/glm-4.7-flash", ["-c", "16384"], run=lms)
    assert lms.loaded == ["zai-org/glm-4.7-flash"]
    assert "unloaded qwen2.5-3b-instruct; loaded zai-org/glm-4.7-flash" in note
    assert ["load", "zai-org/glm-4.7-flash", "-y", "--identifier", "zai-org/glm-4.7-flash", "-c", "16384"] in lms.calls
    assert models.use("zai-org/glm-4.7-flash", run=lms) == ""        # already the one loaded: nothing to do


def test_restore_only_acts_when_the_big_model_is_loaded():
    lms = FakeLms([])
    assert models.restore("qwen2.5-3b-instruct", "zai-org/glm-4.7-flash", run=lms) == ""
    assert lms.loaded == []                                           # nothing loaded: LM Studio loads on demand
    lms = FakeLms(["zai-org/glm-4.7-flash"])
    assert models.restore("qwen2.5-3b-instruct", "zai-org/glm-4.7-flash", run=lms)
    assert lms.loaded == ["qwen2.5-3b-instruct"]
    assert ["load", "qwen2.5-3b-instruct", "-y", "--identifier", "qwen2.5-3b-instruct", *models.DEFAULT_LOAD] in lms.calls


# ----- the Chat flag -----

def test_chat_ask_passes_the_final_step_flag(tmp_path, monkeypatch):
    from slmresearch.web import App
    cfg = project(tmp_path)
    vault_with(tmp_path, cfg)
    monkeypatch.setattr(ask, "embedder", lambda config, prefix: FakeEmbed())
    model = Scripted({"gap": "", "sentences": [{"text": LIBRARY, "facts": [1]}]})
    app = App(tmp_path / "config.yaml", model)            # a fake client: no model swaps
    start = app.chat_send({"input": "How many books does the library have?", "mode": "ask", "compose": True})
    for _ in range(200):
        s = app.chat_status(start["job"])
        if s["state"] != "running":
            break
        time.sleep(0.05)
    assert s["state"] == "done", s["error"]
    assert s["result"]["composed"] and "last step of a notes system" in model.prompts[0]
    assert app.default_model_ready() == ""                # fake client: LM Studio is never asked
