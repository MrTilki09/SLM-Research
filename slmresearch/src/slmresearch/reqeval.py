"""Requirements Finder evaluation (research round 9 plan): runs B0, B1, B2, M1, M2 on the requirements test set
(`data/requirements/pages`, gold in `data/requirements/gold`, rules in `data/requirements/GUIDELINES.md`).

Runs:
  B0   regex cue rule on sentence units, no model (also the J2 cue scan)
  B0c  the same regex rule on clause units, no model
  B1   every sentence is an obligation, no model
  B2   old extract_facts, one sentence per call (run D style; produced facts have no type)
  M1   label_requirements, sentence units
  M2   label_requirements, clause units

Scores (one-to-one, 60% of the gold quote's words, round-2 text matching):
  recall      gold requirements credited one-to-one / gold requirements
  precision   kept units that cover >= 60% of some gold requirement / kept units
  type_acc    among credited pairs, produced type == gold type (B2 has no type: not counted)
  traps_kept  gold traps covered (>= 60%) by a kept unit that covers no gold requirement / gold traps
"""
import datetime as dt
import json
import re
from collections import Counter
from pathlib import Path

from . import cues, verify
from .evaluate import credit, matches
from .verify import gold_overlap
from .jobs import ConstantClient, LMStudioClient, RunLog, call_job, load_job, parallel_map
from .pipeline import process_text

THRESHOLD = 0.6
RUNS = {
    "B0": {"job": "label_requirements", "unit": "sentences", "client": "regex", "what": "regex cues, sentences, no model"},
    "B0c": {"job": "label_requirements", "unit": "clauses", "client": "regex", "what": "regex cues, clauses, no model"},
    "B1": {"job": "label_requirements", "unit": "sentences", "client": "obligation", "what": "every sentence, no model"},
    "B2": {"job": "extract_facts", "unit": "sentences", "client": "model", "what": "old extract_facts, 1 sentence per call"},
    "M1": {"job": "label_requirements", "unit": "sentences", "client": "model", "what": "label_requirements, sentences"},
    "M2": {"job": "label_requirements", "unit": "clauses", "client": "model", "what": "label_requirements, clauses"},
    "M3": {"job": "label_requirements", "unit": "hybrid", "client": "model", "what": "label_requirements, hybrid units"},
    "M3t": {"job": "label_requirements", "unit": "hybrid", "client": "model", "type_rule": "cues",
            "what": "M3, type from the cue rule when the unit has a cue"},
    "M4": {"job": "label_requirements", "unit": "hybrid", "client": "model", "type_rule": "cues",
           "check": "check_requirement", "what": "M3t + check_requirement (binding?) on kept units"},
    "M3tp": {"job": "label_requirements", "unit": "hybrid", "client": "model", "type_rule": "cues", "party": True,
             "what": "M3t + pick_party (model picks from the document's party list)"},
    "M6": {"job": "label_requirements", "unit": "hybrid", "client": "model", "type_rule": "cues", "party": True,
           "traps": True, "what": "M3tp + trap rules by code (headings, info lines, hedges, consequences, "
                                  "process 'will', condition list items)"},
    "M6s": {"job": "label_requirements", "unit": "hybrid", "client": "model", "type_rule": "cues", "party": True,
            "traps": True, "strong": True, "what": "M6 + keep every shall/must unit the model dropped (not definitions)"},
    "M8": {"job": "label_requirements", "unit": "hybrid", "client": "model", "type_rule": "cues", "party": True,
           "traps": True, "strong": True, "lists": True,
           "what": "M6s + keep list items whose lead-in has shall/must, and imperative items under a shall/must section"},
    "M8c": {"job": "label_requirements", "unit": "hybrid", "client": "model", "type_rule": "cues", "party": True,
            "traps": True, "strong": True, "lists": True, "category": True,
            "list_runs": True, "key_dates": False, "process2": True, "roles_table": True, "imperative": True,
            "what": "M8 + pick_category (party and category in two calls); Stage 15: list runs, issuer will; "
                    "Stage 16: roles tables; Stage 17: command-verb units"},
    "M8c-s14": {"base": "M8c", "list_runs": False, "key_dates": False, "process2": False, "roles_table": False, "imperative": False, "deadline": "v2",
                "what": "M8c as of Stage 14 (without the Stage 15 structure rules)"},
    # rule-family ablations of the product (M8c), for the pooled cross-validation (Stage 11)
    "M8c-lr": {"base": "M8c", "ablation": True, "list_runs": False, "what": "M8c without the Stage 15 list runs"},
    "M8c-pw": {"base": "M8c", "ablation": True, "process2": False, "what": "M8c without the Stage 15 issuer process 'will'"},
    "M8c-kd": {"base": "M8c", "key_dates": True,   # not kept as rows (with list runs: F1 +0.000); block only
               "what": "M8c + key-date units as matrix rows"},
    "M8c-traps": {"base": "M8c", "ablation": True, "traps": False, "what": "M8c without the trap rules"},
    "M8c-strong": {"base": "M8c", "ablation": True, "strong": False, "what": "M8c without keeping shall/must units the model dropped"},
    "M8c-lists": {"base": "M8c", "ablation": True, "lists": False, "what": "M8c without the list-item rescue"},
    "M8c-dash": {"base": "M8c", "ablation": True, "dash_lead": False,
                 "what": "M8c without the Stage 19 dash lead-ins (idea from check4)"},
    "M8c-lbl": {"base": "M8c", "ablation": True, "label_heading": False,
                "what": "M8c without the Stage 19 paragraph-label heading traps (idea from check4)"},
    "M8c-lk": {"base": "M8c", "ablation": True, "lead_keep": False,
               "what": "M8c without the Stage 18 full-duty lead-in keep (shall/must + 5 words before ':')"},
    "M8c-cat2": {"base": "M8c", "category_job": "pick_category_v2",
                 "what": "M8c with the category prompt v2 (tie-breaks: conduct rules, disclaimers, rejection rights)"},
    "M8c-cat1": {"base": "M8c", "category_job": "pick_category", "what": "M8c with the category prompt v1 (before Stage 13)"},
    "M8c-p2a": {"base": "M8c", "party_list": "v2a", "what": "M8c, party list with role nouns but no clean-up (default since Stage 13)"},
    "M8c-p2": {"base": "M8c", "party_list": "v2", "what": "M8c, party list v2a + noise clean-up (not kept)"},
    "M8c-p1": {"base": "M8c", "ablation": True, "party_list": "v1", "what": "M8c with the v1 party list (capitalised only)"},
    "M8c-q35": {"base": "M8c", "label_model": "qwen3.5-2b", "reasoning": "none",
                "what": "M8c with qwen3.5-2b (thinking off) for the label job"},
    "M8c-q35t": {"base": "M8c", "label_model": "qwen3.5-2b",
                 "what": "M8c with qwen3.5-2b (thinking on) for the label job"},
    # Stage 12: trained classifier (nomic embeddings + logistic regression, reqclf.py), trained on the other CV
    # folds' documents only (needs --pool). Party/category calls off: they do not change F1 / traps.
    "C1": {"base": "M8c", "party": False, "category": False, "clf": {"mode": "alone", "pure": False},
            "what": "classifier alone (P>=0.5) replaces the label job"},
    "C1p": {"base": "M8c", "party": False, "category": False, "clf": {"mode": "alone", "pure": True},
            "what": "C1 + PURE_train in training"},
    "C2or": {"base": "M8c", "party": False, "category": False, "clf": {"mode": "or", "pure": False},
            "what": "M8c label job OR classifier P>=0.8"},
    "C2orp": {"base": "M8c", "party": False, "category": False, "clf": {"mode": "or", "pure": True},
            "what": "C2or + PURE_train in training"},
    "C2and": {"base": "M8c", "party": False, "category": False, "clf": {"mode": "and", "pure": False},
            "what": "M8c label job AND classifier P>=0.2 (veto)"},
    "C2andp": {"base": "M8c", "party": False, "category": False, "clf": {"mode": "and", "pure": True},
            "what": "C2and + PURE_train in training"},
    "C2or-train": {"base": "M8c", "clf": {"mode": "or", "pure": False,
                                         "train_on": ["dev", "heldout", "final", "fresh", "next"]},
                   "what": "C2or with the classifier trained on all 24 pool documents (for the check set)"},
    "P13": {"base": "M8c", "clf": {"mode": "or", "pure": False,
                                   "train_on": ["dev", "heldout", "final", "fresh", "next", "check"]},
            "what": "product after Stage 13: classifier as shipped (all 28 gold documents), party v2a + code "
                    "fallback, deadline v2, category v2 (for check2)"},
    "M8c-rt": {"base": "M8c", "ablation": True, "roles_table": False,
               "what": "M8c without the Stage 16 roles-table rule (duty cells / RACI rows as obligations)"},
    "M8c-imp": {"base": "M8c", "ablation": True, "imperative": False,
                "what": "M8c without the Stage 17 command-verb rule (units starting Submit / Provide / Do not ...)"},
    "M8c-ni": {"base": "M8c", "ablation": True, "neg_imp": False,
               "what": "M8c without the Stage 17 type rule ('Do not / Never ...' at the start is a prohibition)"},
    "M8c-dl2": {"base": "M8c", "ablation": True, "deadline": "v2", "what": "M8c with the Stage 13 deadline rule (v2)"},
    "M8c-dl3": {"base": "M8c", "deadline": "v3",
                "what": "M8c + deadline v3 (date ranges, dates without a year, weekday before a date)"},
    "P15": {"base": "M8c", "clf": {"mode": "or", "pure": False,
                                   "train_on": ["dev", "heldout", "final", "fresh", "next", "check"]},
            "what": "product after Stage 15 (for check3): P13 + list runs + issuer-will traps; classifier as shipped "
                    "(models/req-classifier.json: the 28 pool + check documents)"},
    "P18": {"base": "M8c", "clf": {"mode": "or", "pure": False,
                                   "train_on": ["dev", "heldout", "final", "fresh", "next", "check"]},
            "what": "product after Stage 18 (for check4): P15 settings with the Stage 16-18 code defaults (roles "
                    "tables, command verbs, deadline v3, full-duty lead-ins); classifier as shipped (pages 01-28)"},
    "P19": {"base": "M8c", "clf": {"mode": "or", "pure": False,
                                   "train_on": ["dev", "heldout", "final", "fresh", "next", "check"]},
            "what": "product after Stage 19 (for check5): P18 + dash lead-ins and paragraph-label traps (both ideas "
                    "from check4, kept on the 30-doc pool CV); classifier as shipped (pages 01-28)"},
    # Stage 21: the classifier under 5-fold document CV on ALL50 (--all50); variants and learning curve
    "C2or-ctx": {"base": "M8c", "party": False, "category": False, "clf": {"mode": "or", "pure": False, "variant": "ctx"},
                 "what": "C2or with the ctx variant of the classifier input (reqclf.page_matrix)"},
    "C2or-feats": {"base": "M8c", "party": False, "category": False, "clf": {"mode": "or", "pure": False, "variant": "feats"},
                 "what": "C2or with the feats variant of the classifier input (reqclf.page_matrix)"},
    "C2or-both": {"base": "M8c", "party": False, "category": False, "clf": {"mode": "or", "pure": False, "variant": "both"},
                 "what": "C2or with the both variant of the classifier input (reqclf.page_matrix)"},
    "C2or-n10": {"base": "M8c", "party": False, "category": False, "clf": {"mode": "or", "pure": False, "train_docs": 10},
                 "what": "C2or, each fold's classifier trained on only 10 of the other folds' documents (seed 0)"},
    "C2or-n20": {"base": "M8c", "party": False, "category": False, "clf": {"mode": "or", "pure": False, "train_docs": 20},
                 "what": "C2or, each fold's classifier trained on only 20 of the other folds' documents (seed 0)"},
    "C2or-n30": {"base": "M8c", "party": False, "category": False, "clf": {"mode": "or", "pure": False, "train_docs": 30},
                 "what": "C2or, each fold's classifier trained on only 30 of the other folds' documents (seed 0)"},
    "C1-ctx": {"base": "M8c", "party": False, "category": False, "clf": {"mode": "alone", "pure": False, "variant": "ctx"},
                 "what": "C1 with the ctx variant of the classifier input (reqclf.page_matrix)"},
    "C1-feats": {"base": "M8c", "party": False, "category": False, "clf": {"mode": "alone", "pure": False, "variant": "feats"},
                 "what": "C1 with the feats variant of the classifier input (reqclf.page_matrix)"},
    "C1-both": {"base": "M8c", "party": False, "category": False, "clf": {"mode": "alone", "pure": False, "variant": "both"},
                 "what": "C1 with the both variant of the classifier input (reqclf.page_matrix)"},
    "C1-n10": {"base": "M8c", "party": False, "category": False, "clf": {"mode": "alone", "pure": False, "train_docs": 10},
                 "what": "C1, each fold's classifier trained on only 10 of the other folds' documents (seed 0)"},
    "C1-n20": {"base": "M8c", "party": False, "category": False, "clf": {"mode": "alone", "pure": False, "train_docs": 20},
                 "what": "C1, each fold's classifier trained on only 20 of the other folds' documents (seed 0)"},
    "C1-n30": {"base": "M8c", "party": False, "category": False, "clf": {"mode": "alone", "pure": False, "train_docs": 30},
                 "what": "C1, each fold's classifier trained on only 30 of the other folds' documents (seed 0)"},
    "C2orF": {"base": "M8c", "party": False, "category": True, "clf": {"mode": "or", "pure": False, "fields": True},
              "what": "C2or plus CV-trained type and category classifiers, next to the model's category (pick_category_v2)"},
    # Stage 22 PLAN (not run; needs the user's OK to download a model): the label job on a 7-8B instruct model,
    # loaded in LM Studio under the identifier given here. Prompts unchanged. See NOTES "Stage 22 plan".
    "M8c-q7": {"base": "M8c", "label_model": "qwen2.5-7b-instruct",
               "what": "M8c with the label job on Qwen2.5-7B-Instruct (Q4_K_M); party / category stay on the 3B"},
    "C2or-q7": {"base": "M8c", "party": False, "category": False, "label_model": "qwen2.5-7b-instruct",
                "clf": {"mode": "or", "pure": False},
                "what": "C2or with the label job on Qwen2.5-7B-Instruct (Q4_K_M)"},
    "M8c-l8": {"base": "M8c", "label_model": "llama-3.1-8b-instruct",
               "what": "M8c with the label job on Llama-3.1-8B-Instruct (Q4_K_M); second candidate"},
    "C2or-l8": {"base": "M8c", "party": False, "category": False, "label_model": "llama-3.1-8b-instruct",
                "clf": {"mode": "or", "pure": False},
                "what": "C2or with the label job on Llama-3.1-8B-Instruct (Q4_K_M)"},
    "P20": {"base": "M8c", "clf": {"mode": "or", "pure": False,
                                   "train_on": ["dev", "heldout", "final", "fresh", "next", "check"]},
            "what": "product after Stage 20 (for check6): P19 code with dropped switches removed; list markers are "
                    "kept at cleaning (page build), not in this spec; classifier as shipped (pages 01-28)"},
    "M9": {"job": "label_requirements", "unit": "hybrid", "client": "model", "type_rule": "cues", "fields": True,
           "traps": True, "strong": True, "lists": True,
           "what": "M8 with party and category from one pick_fields call"},
    "M7": {"job": "label_requirements", "unit": "hybrid", "client": "model", "type_rule": "cues", "party": True,
           "traps": True, "category": True, "what": "M6 + pick_category (model picks the category from the closed list)"},
    "M5": {"job": "label_requirements", "unit": "hybrid", "client": "model", "type_rule": "cues",
           "check": "check_requirement", "check_only": "weak",
           "what": "M3t + check only on kept units with no strong cue (only 'will' or none)"},
    "B0h": {"job": "label_requirements", "unit": "hybrid", "client": "regex", "what": "regex cues, hybrid units, no model"},
    # thesis comparison: the whole document in one prompt to one model, no code splitting / rules / classifier
    "S3": {"job": "extract_requirements", "unit": "document", "client": "model", "single": True,
           "what": "single prompt, whole document, qwen2.5-3b-instruct"},
    "S30": {"job": "extract_requirements", "unit": "document", "client": "model", "single": True,
            "label_model": "zai-org/glm-4.7-flash", "reasoning": "none",
            "what": "single prompt, whole document, GLM-4.7-Flash 30B (thinking off)"},
    "B1h": {"job": "label_requirements", "unit": "hybrid", "client": "obligation", "what": "every hybrid unit, no model"},
}

# ----- B0: the regex cue rule (J2). Fixed before any run; order matters: prohibition, obligation, permission, will.
PROHIBITION = re.compile(r"\b(?:shall|must|may|will|can|should)\s+not\b|\b(?:shan|mustn|won|can)['’]t\b|\bcannot\b"
                         r"|\bprohibited\b|\bnot\s+(?:be\s+)?(?:permitted|allowed)\b|\bunder no circumstances\b"
                         r"|\bno\b[^.;]{0,60}\bshall\b", re.IGNORECASE)
OBLIGATION = re.compile(r"\bshall\b|\bmust\b|\b(?:is|are|be)\s+required\b|\bagrees?\s+to\b"
                        r"|\b(?:is|are)\s+responsible\s+for\b", re.IGNORECASE)
PERMISSION = re.compile(r"\b(?<!\d\s)may(?!\s+\d)\b|\b(?:is|are)\s+entitled\s+to\b|\breserves?\s+the\s+right\b"
                        r"|\b(?:is|are)\s+permitted\s+to\b", re.IGNORECASE)
WILL = re.compile(r"\bwill\b", re.IGNORECASE)
# a strong requirement cue: anything the regex rule types except a bare "will"
STRONG = re.compile(PROHIBITION.pattern + "|" + OBLIGATION.pattern + "|" + PERMISSION.pattern, re.IGNORECASE)
MODAL = re.compile(r"\b(?:shall|must|(?<!\d\s)may(?!\s+\d)|will|required|agrees?|responsible|entitled|prohibited|permitted|cannot)\b",
                   re.IGNORECASE)


def regex_label(text):
    if PROHIBITION.search(text):
        return "prohibition"
    if OBLIGATION.search(text):
        return "obligation"
    if PERMISSION.search(text):
        return "permission"
    if WILL.search(text):
        return "obligation"
    return "not_a_claim"


# ----- J4 party: code builds the document's party list, the model picks one per requirement

DEFINED = re.compile(r"[\"“]([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+){0,3})[\"”]")


PARTY_LIST = "v2a"    # Stage 13: v2a also takes lowercase role nouns ("the processor shall"); "v1" = capitalised only;
                      # "v2" = v2a + a clean-up of noise subjects (tested, not kept: policy -3 points)
# lowercase subjects count as parties when their last word names a role: an agent noun (-er/-or/-ee/-ant/-ent/-ist)
# or an institution / group word; common non-role words with those endings are excluded
ROLE_END = re.compile(r"(?:er|or|ee|ant|ent|ist)s?$", re.IGNORECASE)
ROLE_WORDS = {"user", "staff", "hospital", "university", "college", "school", "county", "city", "state", "department",
              "agency", "authority", "council", "commission", "government", "company", "organization", "organisation",
              "institution", "party", "entity", "board", "office", "committee", "team", "personnel", "faculty",
              "contractor", "bidder", "offeror", "vendor", "supplier", "customer", "client", "licensee", "licensor",
              "employer", "employee", "owner", "operator", "individual", "person", "member", "guest", "visitor"}
NOT_ROLE = {"order", "number", "paper", "letter", "matter", "center", "centre", "computer", "register", "content",
            "document", "agreement", "requirement", "statement", "amendment", "payment", "equipment", "environment",
            "assessment", "component", "department's", "event", "extent", "consent", "intent", "percent", "account",
            "amount", "contract", "plan", "information", "data", "parameter", "chapter", "header", "footer", "error",
            "factor", "sector", "monitor", "indicator", "behavior", "behaviour", "color", "colour", "honor", "honour",
            "error", "manner", "partner's", "other", "another", "either", "neither", "whether", "however", "never",
            "further", "after", "under", "over", "later", "rather", "together", "water", "power", "server", "printer",
            "folder", "filter", "cluster", "router", "browser", "proposer's", "student"}
DEFINED_LOWER = re.compile(r"(?:hereinafter|hereafter)\s+(?:referred\s+to\s+as\s+|called\s+)?(?:the\s+)?[\"“]([^\"”]{2,40})[\"”]"
                           r"|[\"“]([a-z][a-z\s-]{1,40})[\"”]\s+(?:means|refers\s+to|shall\s+mean)", re.IGNORECASE)


def _role(phrase):
    words = phrase.split()
    if not words or len(words) > 3:
        return False
    head = words[-1].lower().strip(".,'’")
    sing = head[:-1] if head.endswith("s") and not head.endswith("ss") else head
    if sing in NOT_ROLE or head in NOT_ROLE:
        return False
    return sing in ROLE_WORDS or bool(ROLE_END.search(sing)) and len(sing) > 4


PARTY_LEAD = re.compile(r"^(?:[^A-Za-z]+|(?:if|when|where|unless|although|whenever|once|in\s+situations\s+where|"
                        r"provided\s+that)\s+|(?:the|a|an|each|every|any|all|such)\s+)+", re.IGNORECASE)
PARTY_NOT = re.compile(r"^(?:it|this|that|these|those|they|there|which|what|who|nothing|none|such|"
                       r"(?:under|in|at|for|on|with|by|from|upon|during|after|before|to)\b.*|"
                       r"(?:this|these|that|those)\s+.*|.*\b(?:that|which|who|there))$", re.IGNORECASE)


def _clean_party(f):
    """v2: strip list marks, a leading "if / when / where ..." and articles; drop pronouns, phrases that open
    with a preposition or a demonstrative ("This NDA"), and clause pieces ending in "that / which"."""
    f = PARTY_LEAD.sub("", f.strip()).strip(" .")
    return None if not f or PARTY_NOT.match(f) else f


def party_options(units, max_options=10):
    """The document's parties: capitalised subjects before a modal verb (cues.party) and defined terms in
    quotes ("Bidder", “Receiving Party”), seen at least twice in the document, merged case-insensitively
    (the most common spelling wins), most frequent first. v2 (Stage 13) also takes lowercase subjects whose last
    word is a role ("the processor shall", "each covered entity must") and lowercase defined terms."""
    seen = Counter()
    forms = {}
    text = " ".join(u["text"] for u in units)
    found = [cues.party(u["text"]) for u in units] + DEFINED.findall(text)
    if PARTY_LIST in ("v2", "v2a"):
        found += [a or b for a, b in DEFINED_LOWER.findall(text)]
    for f in found:
        if f and PARTY_LIST == "v2":            # "v2a": role nouns without this clean-up (Stage 13 test)
            f = _clean_party(f)
        if not f or len(f.split()) > 4:
            continue
        if not f[0].isupper() and not (PARTY_LIST in ("v2", "v2a") and _role(f)):
            continue
        key = f.lower().rstrip("s")
        seen[key] += 1
        forms.setdefault(key, Counter())[f] += 1
    keep = [k for k, n in seen.most_common() if n >= 2][:max_options]
    return [forms[k].most_common(1)[0][0] for k in keep]


def lead_in_for(unit, units):
    """The nearest earlier unit ending with ":" within the 3 sentences before (a list's introduction), or None."""
    best = None
    for u in units:
        if u["start"] >= unit["start"]:
            break
        if ends_lead(u["text"]) and unit["sentence_id"] - u["sentence_id"] <= 3:
            best = u
    return best["text"] if best else None


SHALL_MUST = re.compile(r"\b(?:shall|must)\b", re.IGNORECASE)
DEFINITION = re.compile(r"\b(?:shall\s+mean|means|shall\s+include|is\s+defined|shall\s+be\s+deemed\s+to\s+mean)\b",
                        re.IGNORECASE)


# GUIDELINES rule 3: clauses that fix a legal effect without a modal are obligations
LEGAL_EFFECT = re.compile(r"\b(?:(?:is|are|shall\s+be|will\s+be)\s+governed\s+by|constitutes?\s+the\s+entire\s+agreement"
                          r"|(?:commences?|begins?|starts?)\s+on\s+the|expires?\s+(?:on|at|upon)\b|(?:is|are|shall\s+be)\s+"
                          r"(?:null\s+and\s+)?void\b|surviv(?:e|es)\s+(?:the\s+)?(?:termination|expiration|expiry)"
                          r"|(?:executed|signed)\s+in\s+(?:one\s+or\s+more\s+)?counterparts|grants?\s+no\s+licen[cs]e"
                          r"|no\s+licen[cs]e\s+(?:is|shall\s+be)\s+granted|supersedes?\s+all\s+prior|binding\s+upon"
                          r"|(?:is|are)\s+severable|remains?\s+in\s+full\s+force)", re.IGNORECASE)


LEAD_IN_KEEP_DEFAULT = True
LEAD_IN_KEEP = LEAD_IN_KEEP_DEFAULT     # Stage 18 (set per run by run_one; spec "lead_keep")
_LEAD_FILLER = re.compile(r"\b(?:the\s+following|at\s+(?:a\s+)?minimum|at\s+least|in\s+particular|also)\b", re.IGNORECASE)


def full_lead_in(text):
    """Stage 18: a shall/must lead-in that states a full duty before its list ("Contaminated sharps shall be
    discarded immediately ... in containers that are:") - 5+ words after the last shall/must, not counting
    "the following" / "at a minimum" / "at least" / "also". "These containers shall be:", "Your organisation
    must:" and "The notice shall include the following:" stay lead-ins."""
    if not LEAD_IN_KEEP:
        return False
    ms = list(SHALL_MUST.finditer(text))
    if not ms:
        return False
    tail = _LEAD_FILLER.sub(" ", text[ms[-1].end():])
    return len(re.findall(r"[A-Za-z0-9]+", tail)) >= 5


DASH_LEAD_DEFAULT = True
DASH_LEAD = DASH_LEAD_DEFAULT     # Stage 19, idea from check4 (set per run by run_one; spec "dash_lead")
_DASH_END = re.compile(r"(?::\s*[—–-]+|[—–]+|(?<=[a-z)])-)\s*$")
_DASH_LEAD_CUE = re.compile(r"\b(?:shall|must|required|the\s+following|includ\w*|agrees?\s+to)\b", re.IGNORECASE)


def ends_lead(text):
    """A list lead-in: the unit ends with ":" - or (Stage 19, DASH_LEAD) with ":—", "—" or a closing "-"
    ("shall include at least the following:—", "An invoice must include-") when it also has shall / must /
    required / "the following" / include. Definition lead-ins ("means that—") stay out."""
    t = text.rstrip()
    if t.endswith(":"):
        return True
    return bool(DASH_LEAD and _DASH_END.search(t) and _DASH_LEAD_CUE.search(t) and not LEAD_DEF.search(t))


def rescue_strong(r):
    """Units with "shall" / "must" or a legal-effect phrase (rule 3) that the model did not keep are kept anyway
    (not definitions, not lead-ins);
    the trap rules run after this. Returns the new facts list (page order)."""
    kept = {f["chunk"] for f in r["facts"]}
    by_id = {c["id"]: c for c in r["chunks"]}
    extra = []
    for u in r.get("units", []):
        c = by_id[u["id"]]
        if u["id"] in kept or u["label"] == "error" \
                or not (SHALL_MUST.search(c["text"]) or LEGAL_EFFECT.search(c["text"])) \
                or DEFINITION.search(c["text"]) or (ends_lead(c["text"]) and not full_lead_in(c["text"])):
            continue
        extra.append({"claim": c["text"], "quote": c["text"], "helps_with": "", "label": "obligation",
                      "type": "obligation", "passed": True, "reason": None, "chunk": c["id"],
                      "sentence": c["sentence"], "rescued": True})
    return sorted(r["facts"] + extra, key=lambda f: f["chunk"])


# imperative verbs that open a duty in a list ("Implement procedures ...", "Conduct an assessment ...")
IMPERATIVE = re.compile(r"^(?:\(?[A-Za-z0-9]{1,4}[.)]\s*)*(?:Implement|Conduct|Assess|Document|Identify|Establish|Maintain|"
                        r"Ensure|Provide|Apply|Review|Develop|Designate|Train|Notify|Report|Retain|Keep|Submit|Include|"
                        r"Obtain|Protect|Limit|Restrict|Use|Perform|Test|Record|Monitor|Prepare|Inform|Take|Comply|"
                        r"Respond|Prevent|Verify|Evaluate|Update|Encrypt|Inspect|Install|Post|Display|Deliver|"
                        r"Furnish|Return|Destroy|Remove|Secure|Restore|Create|Determine|Authorize|Terminate)\b")
# "Risk analysis (Required)." / "Standard: Workforce security." - labels inside regulation lists, not duties
LABEL_ITEM = re.compile(r"^(?:\(?[A-Za-z0-9]{1,4}[.)]\s*)*(?:[^.;:]{1,80}\([A-Z][a-z]+\)\.?|[A-Z][a-z]+(?:\s[a-z]+)?:\s.{1,80})$")
LEAD_DEF = re.compile(r"\b(?:means|shall\s+mean|is\s+defined|definitions?)\b", re.IGNORECASE)


def rescue_lists(r):
    """GUIDELINES v3 nested lists: an item states a duty even when the modal is only in its lead-in.
    Units the model did not keep are kept (as obligations; cue_type sets the type from the lead-in) when
    (1) the nearest lead-in (":" within 3 sentences) has shall/must or is itself an imperative ("Implement:"), or
    (2) the unit opens with an imperative verb and an earlier lead-in on the page has shall/must.
    Not label lines, headings, definitions or lead-ins. The trap rules run after this."""
    kept = {f["chunk"] for f in r["facts"]}
    units = r["chunks"]
    labels = {u["id"]: u["label"] for u in r.get("units", [])}
    modal_leads = [u for u in units if ends_lead(u["text"]) and SHALL_MUST.search(u["text"])
                   and not LEAD_DEF.search(u["text"])]
    extra = []
    for c in units:
        t = " ".join(c["text"].split())
        if c["id"] in kept or labels.get(c["id"]) == "error" or ends_lead(t) or len(t.split()) < 3 \
                or (LABEL_ITEM.match(t) and not SHALL_MUST.search(t)) or cues.is_heading(t) or DEFINITION.search(t):
            continue
        lead = lead_in_for(c, units)
        near = bool(lead and not LEAD_DEF.search(lead) and (SHALL_MUST.search(lead) or IMPERATIVE.match(lead.strip())))
        section = bool(IMPERATIVE.match(t) and any(u["start"] < c["start"] for u in modal_leads))
        if near or section:
            extra.append({"claim": c["text"], "quote": c["text"], "helps_with": "", "label": "obligation",
                          "type": "obligation", "passed": True, "reason": None, "chunk": c["id"],
                          "sentence": c["sentence"], "rescued": True, "rescue": "list"})
    return sorted(r["facts"] + extra, key=lambda f: f["chunk"])


# ----- Stage 15: requirements with no modal of their own, found by structure (lists, key dates)

ITEM_MARK = re.compile(r"^\s*(?:\(?(\d{1,2}|[a-zA-Z]|[ivxIVX]{1,5})[.)]|([-•●▪*–]))\s+\S")
# a list's introduction that makes its items requirements: a binding verb and "the following" / "include" / a colon
RUN_LEAD = re.compile(r"\b(?:shall|must|required|will\s+(?:provide|include|submit|deliver|perform)|agrees?\s+to)\b"
                      r"[^.]*?(?:\bfollowing\b|\binclud\w*\b|:\s*$)", re.IGNORECASE)


BARE_MARK = re.compile(r"^\(?(?:\d{1,2}|[a-zA-Z]|[ivxIVX]{1,5})[.)]$")


def _mark_kind(text):
    m = ITEM_MARK.match(text)
    if not m:
        return None
    if m.group(2):
        return "bullet"
    tok = m.group(1)
    if tok.isdigit():
        return "digit"
    if re.fullmatch(r"[ivx]{1,5}", tok) and len(tok) > 1:
        return "roman"
    if re.fullmatch(r"[IVX]{1,5}", tok) and len(tok) > 1:
        return "ROMAN"
    return "lower" if tok.islower() else "upper"


def rescue_list_runs(r):
    """Stage 15 (b): every leaf item of a marked list ("a. Years in business", "(3) Procedures for ...") under a
    lead-in that makes it a requirement ("Proposal must include the following information", "... shall:"), however
    long the list. An item that opens a sub-list (the next unit is an item of another marker kind) is a label, not a
    requirement. The run ends at the first unit that is neither an item nor a new requirement lead-in."""
    kept = {f["chunk"] for f in r["facts"]}
    units = r["chunks"]
    texts = [" ".join(u["text"].split()) for u in units]
    # the sentence splitter can cut "1. Executive Summary" into "1." + "Executive Summary": the marker unit gives
    # the next unit its kind
    kinds = [None] * len(units)
    for i, t in enumerate(texts):
        if BARE_MARK.match(t):
            kinds[i] = "bare"
            if i + 1 < len(texts):
                kinds[i + 1] = _mark_kind(t + " x")
        elif kinds[i] is None:
            kinds[i] = _mark_kind(t)
    extra, lead_ok, open_kinds = [], False, []
    for i, c in enumerate(units):
        t, kind = texts[i], kinds[i]
        if kind == "bare":
            continue
        if kind is None:
            if lead_ok and len(t.split()) <= 6 and not t.endswith(".") and not t.isupper():
                continue                           # an item title ("Company Overview") does not end the list
            lead_ok, open_kinds = bool(RUN_LEAD.search(t)) and not LEAD_DEF.search(t), []
            continue
        # marker levels open in this list: back to an earlier kind closes the deeper ones
        open_kinds = open_kinds[:open_kinds.index(kind) + 1] if kind in open_kinds else open_kinds + [kind]
        if not lead_ok:
            if ends_lead(t) and RUN_LEAD.search(t) and not LEAD_DEF.search(t):
                lead_ok = True                     # an item that is itself a requirement lead-in ("(b) The plan shall:")
            continue
        j = i + 1
        while j < len(units) and kinds[j] == "bare":
            j += 1
        nxt_kind = kinds[j] if j < len(units) else None
        if j > i + 1:                              # the next item's kind comes from its marker unit
            nxt_kind = _mark_kind(texts[i + 1] + " x")
        parent = ends_lead(t) or (nxt_kind is not None and nxt_kind not in open_kinds)   # opens a sub-list
        titled = i > 0 and kinds[i - 1] == "bare"     # "1." + "Executive Summary": an item title, not a heading
        if c["id"] in kept or parent or len(t.split()) < 2 or DEFINITION.search(t) or \
                (cues.is_heading(t) and not titled):
            continue
        extra.append({"claim": c["text"], "quote": c["text"], "helps_with": "", "label": "obligation",
                      "type": "obligation", "passed": True, "reason": None, "chunk": c["id"],
                      "sentence": c["sentence"], "rescued": True, "rescue": "list_run"})
    return sorted(r["facts"] + extra, key=lambda f: f["chunk"])


KEY_EVENT = re.compile(r"\b(?:due|deadline|clos(?:e|es|ed|ing)|submi\w*|receiv\w*|receipt|questions?|inquir\w*|"
                       r"site\s+visit|pre-?(?:bid|proposal)|walk-?through|opening|award\w*|start\w*|commenc\w*|"
                       r"conference|interview\w*|no\s+later\s+than)\b", re.IGNORECASE)
NOT_KEY = re.compile(r"\b(?:issued|posted|published|dated|revised|revision|effective|approved|review\s+date|"
                     r"copyright|amended|as\s+of)\b", re.IGNORECASE)


def key_date_units(r):
    """Stage 15 (a): units with a calendar date (or a date and time) and a tender event word ("Proposals Due
    March 27, 2025", "Questions ... by 5:00 p.m. on March 19"), not issue / revision / effective dates."""
    out = []
    for c in r["chunks"]:
        t = " ".join(c["text"].split())
        if cues.find_date(t) and KEY_EVENT.search(t) and not NOT_KEY.search(t) and len(t.split()) <= 60:
            out.append(c)
    return out


def key_dates_block(text):
    """Stage 15 (a), shown at the top of the matrix: [{"date", "text"}] for each line with a calendar date and a
    tender event word (closing, questions, site visit, award, start ...), in document order, duplicates removed."""
    out, seen = [], set()
    for line in text.splitlines():
        t = " ".join(line.split())
        if cues.find_date(t) and KEY_EVENT.search(t) and not NOT_KEY.search(t) and len(t.split()) <= 60:
            date = cues.deadline(t) or cues.find_date(t)
            if (date, t) not in seen:
                seen.add((date, t))
                out.append({"date": date, "text": t})
    return out


IMPERATIVE = re.compile(
    r"^(?:Submit|Provide|Include|Attach|Complete|Sign|Return|Enclose|Furnish|Mark|Label|Deliver|Notify|Report|"
    r"Maintain|Keep|Retain|Ensure|Comply|Obtain|Demonstrate|Describe|Identify|List|State|Indicate|Explain|Specify|"
    r"Respect|Protect|Use|Limit|Adopt|Establish|Implement|Document|Review|Verify|Certify|Disclose|Acknowledge|"
    r"Do\s+not|Don['’]t|Never|Avoid|Refrain)\b")
_HOWTO = re.compile(r"\b(?:click|tab|button|link|page|website|log\s*in|select\s+the|see\s+(?:section|chapter|page))\b",
                    re.IGNORECASE)


def rescue_imperatives(r):
    """Stage 17 candidate: a unit that starts (after a list marker) with a command verb ("Submit ...", "Provide
    proof of application.", "Do not ...") is an obligation (prohibition for "Do not / Never / Avoid"), unless it
    is a heading, a lead-in (ends with ":"), short (< 3 words) or a how-to step (click / tab / link / page)."""
    kept = {f["chunk"] for f in r["facts"]}
    extra = []
    for c in r["chunks"]:
        if c["id"] in kept:
            continue
        t = " ".join(c["text"].split())
        body = cues._MARK.sub("", t, count=1)
        if not IMPERATIVE.match(body) or len(body.split()) < 3 or ends_lead(t) or cues.is_heading(t) \
                or _HOWTO.search(body):
            continue
        neg = bool(re.match(r"(?:Do\s+not|Don['’]t|Never|Avoid|Refrain)\b", body))
        label = "prohibition" if neg else "obligation"
        extra.append({"claim": c["text"], "quote": c["text"], "helps_with": "", "label": label, "type": label,
                      "passed": True, "reason": None, "chunk": c["id"], "sentence": c["sentence"],
                      "rescued": True, "rescue": "imperative"})
    return sorted(r["facts"] + extra, key=lambda f: f["chunk"])


def rescue_key_dates(r):
    kept = {f["chunk"] for f in r["facts"]}
    extra = [{"claim": c["text"], "quote": c["text"], "helps_with": "", "label": "obligation", "type": "obligation",
              "passed": True, "reason": None, "chunk": c["id"], "sentence": c["sentence"], "rescued": True,
              "rescue": "key_date"} for c in key_date_units(r) if c["id"] not in kept]
    return sorted(r["facts"] + extra, key=lambda f: f["chunk"])


_CELL_SEP = " | "
_RACI = re.compile(r"^[RACI](?:\s*/\s*[RACI])*$")
_NOT_DUTY = re.compile(r"^(?:not\b|no\b|n/a\b|typically\b|focus\s+is\b|none\b)", re.IGNORECASE)


def roles_tables(text):
    """Stage 16 (c): tables written one row per line with cells joined by " | " whose header names parties
    ("Area | Data owner | IAO"). Yields (header, rows, kind) with rows = [(line_start, [(cell, cell_start), ...])];
    kind "roles" when body cells are duty phrases (3+ words), "raci" when they are only R/A/C/I letters."""
    lines, pos = [], 0
    for line in text.split("\n"):
        lines.append((pos, line))
        pos += len(line) + 1
    i = 0
    while i < len(lines):
        n = lines[i][1].count(_CELL_SEP)
        if n < 1:
            i += 1
            continue
        j = i
        while j + 1 < len(lines) and lines[j + 1][1].count(_CELL_SEP) == n:
            j += 1
        block = lines[i:j + 1]
        i = j + 1
        if len(block) < 3:
            continue
        rows = []
        for start, line in block:
            cells, at = [], start
            for c in line.split(_CELL_SEP):
                lead = len(c) - len(c.lstrip())
                cells.append((c.strip(), at + lead))
                at += len(c) + len(_CELL_SEP)
            rows.append((start, cells))
        header = [c for c, _ in rows[0][1]]
        # header: a label column, then 1+ party columns: short names, no digits, no sentence
        if not all(0 < len(h.split()) <= 4 and not re.search(r"\d", h) and not h.endswith(".") for h in header[1:]):
            continue
        body = [c for _, cells in rows[1:] for c, _ in cells[1:]]
        if body and all(_RACI.match(c) for c in body if c):
            yield header, rows[1:], "raci"
        elif body and sum(len(c.split()) >= 3 for c in body) >= 0.6 * len(body):
            yield header, rows[1:], "roles"


def roles_table_facts(units, text):
    """Stage 16 (c): (cell facts, table spans). Each duty cell of a roles table is one obligation of its column's
    party; a RACI row is one obligation (its first cell) of the parties marked R or A."""
    def unit_at(pos):
        return next((u for u in units if u["start"] <= pos < u["end"]), None)
    extra, spans, seen = [], [], set()
    for header, rows, kind in roles_tables(text):
        last_cell, last_at = rows[-1][1][-1]
        header_start = text.rfind(chr(10), 0, max(0, rows[0][0] - 1)) + 1     # the header line is part of the table
        spans.append((header_start, last_at + len(last_cell)))
        for _, cells in rows:
            if kind == "raci":
                parties = [header[k] for k, (c, _) in enumerate(cells) if k and c and re.search(r"[RA]", c)]
                items = [(cells[0][0], cells[0][1], "; ".join(parties))] if parties else []
            else:
                items = [(c, at, header[k]) for k, (c, at) in enumerate(cells)
                         if k and len(c.split()) >= 3 and not _NOT_DUTY.match(c)]
            for quote, at, party in items:
                u = unit_at(at)
                if u is None or quote in seen:
                    continue
                seen.add(quote)
                extra.append({"claim": quote, "quote": quote, "helps_with": "", "label": "obligation",
                              "type": "obligation", "passed": True, "reason": None, "chunk": u["id"],
                              "sentence": quote, "party": party, "start": at, "end": at + len(quote),
                              "rescued": True, "rescue": "roles_table"})
    return extra, spans


def rescue_roles_tables(r, text):
    """Stage 16 (c): add the roles-table cell facts; kept units that lie inside such a table (fragments of rows
    the sentence splitter cut at commas) are replaced by them."""
    extra, spans = roles_table_facts(r["chunks"], text)
    if not extra:
        return r["facts"]
    by_id = {u["id"]: u for u in r["chunks"]}
    inside = lambda f: any(a <= by_id[f["chunk"]]["start"] < b for a, b in spans)
    return sorted([f for f in r["facts"] if not inside(f)] + extra, key=lambda f: f["chunk"])


def drop_traps(facts, units):
    """Kept units minus those a code trap rule (cues.trap_reason) says are not requirements."""
    by_id = {u["id"]: u for u in units}
    trapped, out = set(), []
    for f in facts:
        u = by_id.get(f["chunk"])
        reason = cues.trap_reason(f["quote"], lead_in_for(u, units) if u else None)
        if reason is None:
            out.append(f)
        else:
            f["dropped"] = reason
            trapped.add(f["chunk"])
    return out


def pick_parties(facts, units, client, cfg, log, page, run):
    """One pick_party call per kept requirement, with the document's party list as the schema enum."""
    import time
    job = load_job(cfg, "pick_party")
    options = party_options(units)
    schema = json.loads(json.dumps(job.schema))
    schema["properties"]["party"]["enum"] = options + ["none"]
    s = job.settings(cfg)
    by_id = {u["id"]: u for u in units}
    def one(f):
        unit = by_id.get(f["chunk"], {"text": f["quote"], "start": 0, "sentence_id": 0})
        lead = lead_in_for(unit, units)
        sentence = f.get("sentence", f["quote"])
        if lead and lead not in sentence:
            sentence = f"{lead} ... {sentence}"
        prompt = job.render(f["quote"], "\n".join(f"- {o}" for o in options) or "- (no parties found)", sentence)
        t0 = time.perf_counter()
        try:
            raw = client.chat(s["model"], prompt, schema, s["temperature"])
            party, error = job.checks.choice(raw, options)
            failed = False
        except Exception as e:
            raw, party, error, failed = "", None, f"model call failed: {e}", True
        secs = round(time.perf_counter() - t0, 3)
        if getattr(client, "last_seconds", None) is not None:
            secs = client.last_seconds
        f["party"] = party
        log.write({"timestamp": dt.datetime.now().isoformat(timespec="seconds"), "job": job.name, "model": s["model"],
                   "page": page, "run": run, "vote": 1, "chunk_id": f["chunk"], "prompt": prompt, "raw_output": raw,
                   "call_failed": failed, "parsed": error is None and not failed, "error": error,
                   "passed_checks": error is None, "facts": 0, "facts_passed": 0, "connection_retries": 0,
                   "seconds": secs, "options": options})
        return {"call_failed": failed, "seconds": secs, "facts": [] if error is None else None,
                "error": error, "raw": raw}
    return parallel_map(one, facts, client, cfg.workers), options


def pick_categories(facts, units, text, client, cfg, log, page, run, job_name="pick_category_v2"):
    """J5: one pick_category call per kept requirement (closed list in the schema); code baseline in f["code_category"]."""
    import time
    job = load_job(cfg, job_name)
    s = job.settings(cfg)
    by_id = {u["id"]: u for u in units}

    def one(f):
        unit = by_id.get(f["chunk"], {"text": f["quote"], "start": None, "sentence_id": 0})
        section = cues.section_of(text, unit.get("start")) or "-"
        lead = lead_in_for(unit, units) if unit.get("start") is not None else None
        sentence = f.get("sentence", f["quote"])
        if lead and lead not in sentence:
            sentence = f"{lead} ... {sentence}"
        f["code_category"] = cues.category(f["quote"], section)
        prompt = job.render(f["quote"], section, sentence)
        t0 = time.perf_counter()
        try:
            raw = client.chat(s["model"], prompt, job.schema, s["temperature"])
            cat, error = job.checks.choice(raw)
            failed = False
        except Exception as e:
            raw, cat, error, failed = "", None, f"model call failed: {e}", True
        secs = round(time.perf_counter() - t0, 3)
        if getattr(client, "last_seconds", None) is not None:
            secs = client.last_seconds
        f["category"] = cat
        log.write({"timestamp": dt.datetime.now().isoformat(timespec="seconds"), "job": job.name, "model": s["model"],
                   "page": page, "run": run, "vote": 1, "chunk_id": f["chunk"], "prompt": prompt, "raw_output": raw,
                   "call_failed": failed, "parsed": error is None and not failed, "error": error,
                   "passed_checks": error is None, "facts": 0, "facts_passed": 0, "connection_retries": 0,
                   "seconds": secs})
        return {"call_failed": failed, "seconds": secs, "facts": [] if error is None else None,
                "error": error, "raw": raw}
    return parallel_map(one, facts, client, cfg.workers)


def pick_fields(facts, units, text, client, cfg, log, page, run):
    """J4+J5 in one call per kept requirement: party (document's party list) and category (closed list).
    Sets f["party"], f["category"] and the code baseline f["code_category"]. Returns (call records, options)."""
    import time
    job = load_job(cfg, "pick_fields")
    options = party_options(units)
    schema = json.loads(json.dumps(job.schema))
    schema["properties"]["party"]["enum"] = options + ["none"]
    s = job.settings(cfg)
    by_id = {u["id"]: u for u in units}

    def one(f):
        unit = by_id.get(f["chunk"], {"text": f["quote"], "start": None, "sentence_id": 0})
        section = cues.section_of(text, unit.get("start")) or "-"
        lead = lead_in_for(unit, units) if unit.get("start") is not None else None
        sentence = f.get("sentence", f["quote"])
        if lead and lead not in sentence:
            sentence = f"{lead} ... {sentence}"
        f["code_category"] = cues.category(f["quote"], section)
        prompt = job.render(f["quote"], "\n".join(f"- {o}" for o in options) or "- (no parties found)",
                            sentence).replace("{section}", section)
        t0 = time.perf_counter()
        try:
            raw = client.chat(s["model"], prompt, schema, s["temperature"])
            got, error = job.checks.choice(raw, options)
            failed = False
        except Exception as e:
            raw, got, error, failed = "", None, f"model call failed: {e}", True
        secs = round(time.perf_counter() - t0, 3)
        if getattr(client, "last_seconds", None) is not None:
            secs = client.last_seconds
        f["party"], f["category"] = got if got else (None, None)
        log.write({"timestamp": dt.datetime.now().isoformat(timespec="seconds"), "job": job.name, "model": s["model"],
                   "page": page, "run": run, "vote": 1, "chunk_id": f["chunk"], "prompt": prompt, "raw_output": raw,
                   "call_failed": failed, "parsed": error is None and not failed, "error": error,
                   "passed_checks": error is None, "facts": 0, "facts_passed": 0, "connection_retries": 0,
                   "seconds": secs, "options": options})
        return {"call_failed": failed, "seconds": secs, "facts": [] if error is None else None,
                "error": error, "raw": raw}
    return parallel_map(one, facts, client, cfg.workers), options


def party_match(gold, got):
    stem = lambda w: re.sub(r"s$", "", w.lower())
    gw = {stem(w) for w in re.findall(r"[A-Za-z]+", gold or "")}
    pw = {stem(w) for w in re.findall(r"[A-Za-z]+", got or "")}
    return bool(gw) and len(gw & pw) / len(gw) >= THRESHOLD


# Modality rules (Stage 6), checked before the plain cue rule; each restates a GUIDELINES rule. B0 keeps the old rule.
NO_DUTY = re.compile(r"\b(?:(?:is|are|shall\s+be|will\s+be|be)\s+not\s+(?:required|obliged|obligated|bound)\s+to"
                     r"|(?:shall|will|does|do)\s+not\s+(?:be\s+)?(?:required|obliged|obligated|bound)\s+to"
                     r"|need\s+not|(?:is|are)\s+under\s+no\s+(?:obligation|duty)|ha(?:s|ve)\s+no\s+(?:obligation|duty)"
                     r"|(?:any|no)\s+(?:obligation|duty)\s+to|nothing\s+in\s+[^.;]{0,60}?\b(?:requires?|obliges?|prohibits?)"
                     r"|not\s+(?:be\s+)?obligated)\b", re.IGNORECASE)                       # rule 4 -> permission
RIGHT = re.compile(r"\b(?:(?:shall|will|is|are)\s+(?:be\s+)?(?:entitled|permitted|allowed|authori[sz]ed)\s+to"
                   r"|(?:shall|will)\s+have\s+the\s+right|ha(?:s|ve)\s+the\s+right|reserves?\s+the\s+right"
                   r"|(?:shall|will)\s+be\s+free\s+to)\b", re.IGNORECASE)                 # a right outranks "shall"
DISCLAIMER = re.compile(r"\b(?:(?:will|shall)\s+not\s+be\s+(?:liable|responsible)|(?:is|are)\s+not\s+(?:liable|responsible)"
                        r"|gives?\s+no\s+warrant|makes?\s+no\s+(?:warrant|representation)|(?:accepts?|assumes?)\s+no\s+"
                        r"(?:liability|responsibility)|does\s+not\s+(?:accept|assume)\s+(?:any\s+)?(?:liability|responsibility)"
                        r"|as\s+is\b|at\s+(?:its|their|the\s+\w+['’]s|your)\s+own\s+risk)", re.IGNORECASE)   # rule 2 -> obligation
EXPECTED = re.compile(r"\b(?:is|are)\s+expected\s+to\b", re.IGNORECASE)                   # rule 8 -> obligation


FIX14 = True     # Stage 14 real-use fix: list items under a "reserves the right:" lead-in are permissions


def code_party(text):
    """The code rule's subject as a party fallback. (A Stage 14 filter for fragments such as "If the RFP" was
    not kept and was removed in Stage 20.)"""
    return cues.party(text)


def modality_type(text):
    """The type a GUIDELINES modality rule fixes for this text, or None (then the plain cue rule decides)."""
    if NO_DUTY.search(text):
        return "permission"
    if DISCLAIMER.search(text):
        return "obligation"
    if RIGHT.search(text) and not PROHIBITION.search(RIGHT.sub("", text)):
        return "permission"
    if EXPECTED.search(text) and not STRONG.search(text):
        return "obligation"
    return None


def type_context(unit, units):
    """Words a cue-less unit takes its type from: the start of its sentence before it, else its list lead-in."""
    if unit is None:
        return None
    before = unit["sentence"][:max(0, unit["start"] - unit.get("sentence_start", unit["start"]))]         if "sentence_start" in unit else unit["sentence"].split(unit["text"])[0]
    if before.strip():
        return before
    return lead_in_for(unit, units) or (parent_lead_in(unit, units) if FIX14 else None)


def parent_lead_in(unit, units):
    """Stage 14: a numbered item's lead-in by number ("5.13.6 not to award" -> "5.13 The Authority reserves the
    right at any time:"), for long lists where the lead-in is more than 3 sentences back."""
    m = re.match(r"\s*(\d+(?:\.\d+)*)\.\d+\.?\s", unit["text"])
    if not m:
        return None
    best = None
    for u in units:
        if u["start"] >= unit["start"]:
            break
        if ends_lead(u["text"]) and re.match(rf"\s*{re.escape(m.group(1))}\.?\s", u["text"]):
            best = u
    return best["text"] if best else None


NEG_IMPERATIVE_DEFAULT = True
NEG_IMPERATIVE = NEG_IMPERATIVE_DEFAULT     # Stage 17: "Do not ..." / "Never ..." at the start is a prohibition
_NEG_START = re.compile(r"^(?:Do\s+not|Don['’]t|Never|Avoid|Refrain\s+from)\b", re.IGNORECASE)


def cue_type(text, model_type, context=None):
    """Type of a kept requirement: the cue rule's type when the unit has a modal cue, else the model's type
    (the model decided that it is a requirement; code decides which kind when it can see the word).
    The modality rules (no duty, rights, disclaimers, "is expected to") come first. A unit with no cue of its
    own ("to waive all informalities", a list item) takes the cue of `context` (sentence start or lead-in)."""
    if NEG_IMPERATIVE and _NEG_START.match(cues._MARK.sub("", " ".join(text.split()), count=1)):
        return "prohibition"
    t = modality_type(text) or regex_label(text)
    if FIX14 and context and ends_lead(context) and modality_type(context) == "permission" \
            and not STRONG.search(text):
        return "permission"      # Stage 14: "reserves the right at any time: ... not to award a contract"
    if t not in ("obligation", "permission", "prohibition") and context:
        t = modality_type(context) or regex_label(context)
    return t if t in ("obligation", "permission", "prohibition") else model_type


class RegexClient:
    """No model: labels the piece in a label_requirements prompt with the regex cue rule."""
    last_seconds = 0.0

    def chat(self, model, prompt, schema, temperature):
        piece = prompt.split("Piece: ")[-1].rsplit("\nAnswer:", 1)[0]
        return json.dumps({"label": regex_label(piece)})


# ----- data

def req_root(config):
    return config.root / "data" / "requirements"


DEV_ONLY = ("dev",)
POOL = ("dev", "heldout", "final", "fresh", "next", "pool2", "pool3", "pool4")   # Stage 16: + pool2 (3 coverage documents); Stage 18: + pool3 (title block)
POOL27 = ("dev", "heldout", "final", "fresh", "next", "pool2")   # Stage 18: the 27 documents scored before page 40
POOL24 = ("dev", "heldout", "final", "fresh", "next")   # Stage 11: every used set, scored by document-level CV
FINAL = ("dev", "heldout", "final")   # held-out and the fresh final set: scored once, at the end (--final)
FRESH = ("dev", "fresh")   # the next unseen set (pages 15-18): scored once (--fresh), dev alongside
NEXT = ("dev", "next")     # the unseen set after fresh (pages 19-24): scored once (--next)
CHECK = ("check",)       # Stage 11 step 4: 4 new unseen documents (pages 25-28), scored once (--check); now used
CHECK2 = ("check2",)     # Stage 13 step 5: 4 new unseen documents (pages 29-32), scored once (--check2); now used
CHECK3 = ("check3",)     # Stage 15: 4 new unseen documents (pages 33-36), scored once (--check3); never tuned on
CHECK4 = ("check4",)     # Stage 18: 4 new unseen HTML documents (pages 41-44), scored once (--check4); never tuned on
CHECK5 = ("check5",)     # Stage 19: 4 new unseen HTML documents (pages 47-50), scored once (--check5); never tuned on
ALL50 = POOL + ("check", "check2", "check3", "check4", "check5")   # Stage 21: every gold document but check6, 5-fold CV
CV_K = 4                 # folds of the pooled CV; run_all sets 5 for ALL50
CHECK6 = ("check6",)     # Stage 20: 4 new unseen HTML documents (pages 51-54), scored once (--check6); never tuned on


def gold_pages(config, splits=DEV_ONLY, gold_dir="gold"):
    """Pages with gold in `data/requirements/<gold_dir>/`, only for the given splits. Held-out pages are frozen:
    by default they are not even run."""
    root = req_root(config)
    out = []
    for g in sorted((root / gold_dir).glob("*.json")):
        gold = json.loads(g.read_text(encoding="utf-8"))
        if gold["split"] not in splits:
            continue
        page = root / "pages" / gold["page"]
        out.append((page, gold))
    return out


# ----- scoring

def score_page(produced, gold, threshold=THRESHOLD):
    reqs, traps = gold["requirements"], gold.get("traps", [])
    hits = credit(produced, reqs, threshold, one_to_one=True)
    found = {i for h in hits for i in h}
    any_req = [matches(p["quote"], reqs, threshold) for p in produced]
    pairs = [(p, reqs[h[0]]) for p, h in zip(produced, hits) if h]
    typed = [(p, g) for p, g in pairs if p.get("type")]
    trap_hit = set()
    for p, a in zip(produced, any_req):
        if not a:
            trap_hit |= set(matches(p["quote"], traps, threshold))
    missed = [r for i, r in enumerate(reqs) if i not in found]
    false_pos = [p for p, a in zip(produced, any_req) if not a]
    named = [(p, g) for p, g in pairs if g.get("party")]
    fields = {"party_gold": len(named),
              "party_code_hit": sum(party_match(g["party"], p.get("code_party")) for p, g in named),
              "party_model_hit": sum(party_match(g["party"], p.get("party")) for p, g in named
                                     if p.get("party") != "-"),
              "party_model_runs": sum(1 for p, g in named if p.get("party") != "-"),
              "party_comb_hit": sum(party_match(g["party"], p.get("party") if p.get("party") not in (None, "-")
                                                else p.get("code_party")) for p, g in named),
              "category_gold": sum(1 for p, g in pairs if g.get("category")),
              "category_code_hit": sum(p.get("code_category") == g.get("category") for p, g in pairs if g.get("category")),
              "category_model_hit": sum(p.get("category") == g.get("category") for p, g in pairs
                                        if g.get("category") and p.get("category") not in (None, "-")),
              "category_model_runs": sum(1 for p, g in pairs if g.get("category") and p.get("category") not in (None, "-")),
              "category_clf_hit": sum(p.get("clf_category") == g.get("category") for p, g in pairs
                                      if g.get("category") and p.get("clf_category")),
              "category_clf_runs": sum(1 for p, g in pairs if g.get("category") and p.get("clf_category")),
              "type_clf_hit": sum(p.get("clf_type") == g["type"] for p, g in pairs if p.get("clf_type")),
              "type_clf_runs": sum(1 for p, g in pairs if p.get("clf_type")),
              # cue type where the quote has a modal of its own, else the classifier's type
              "type_hyb_hit": sum((p["type"] if MODAL.search(p["quote"]) or not p.get("clf_type") else p["clf_type"])
                                  == g["type"] for p, g in pairs if p.get("type"))}
    for name, find in (("deadline", cues.deadline), ("amount", cues.amount)):
        want = [(p, g) for p, g in pairs if g.get(name)]
        hit = sum(1 for p, g in want if find(p["quote"]) and gold_overlap(g[name], find(p["quote"])) >= threshold)
        extra = sum(1 for p, g in pairs if not g.get(name) and find(p["quote"]))
        fields.update({f"{name}_gold": len(want), f"{name}_hit": hit, f"{name}_extra": extra})
    return {
        **fields,
        "gold": len(reqs), "found": len(found), "produced": len(produced),
        "real": sum(bool(a) for a in any_req), "typed": len(typed),
        "type_correct": sum(p["type"] == g["type"] for p, g in typed),
        "traps": len(traps), "traps_kept": len(trap_hit),
        "confusion": Counter(f"{g['type']}->{p.get('type') or 'untyped'}" for p, g in pairs),
        "missed_by_type": Counter(r["type"] for r in missed),
        "missed_by_category": Counter(r.get("category") or "none" for r in missed),
        "missed_no_modal": sum(1 for r in missed if not MODAL.search(r["quote"])),
        "gold_no_modal": sum(1 for r in reqs if not MODAL.search(r["quote"])),
        "trap_types_kept": Counter(traps[i]["type"] for i in trap_hit),
        "missed": [{"type": r["type"], "category": r.get("category"), "quote": r["quote"]} for r in missed],
        "false_positives": [{"type": p.get("type"), "quote": p["quote"],
                             "trap": [traps[i]["type"] for i in matches(p["quote"], traps, threshold)]}
                            for p in false_pos],
    }


def add(a, b):
    out = dict(a)
    for k, v in b.items():
        if isinstance(v, Counter):
            out[k] = out.get(k, Counter()) + v
        elif isinstance(v, (int, float)):
            out[k] = out.get(k, 0) + v
        elif isinstance(v, list):
            out[k] = out.get(k, []) + v
    return out


COUNTS = ("gold", "found", "produced", "real", "typed", "type_correct", "traps", "traps_kept", "units", "calls",
          "errors", "seconds", "missed_no_modal", "gold_no_modal", "deadline_gold", "deadline_hit", "deadline_extra",
          "amount_gold", "amount_hit", "amount_extra", "party_gold", "party_code_hit", "party_model_hit",
          "party_model_runs", "sections_req", "sections_missed", "review_size", "review_caught", "review_missed",
          "cut3_found", "cut3_real", "cut3_produced", "cut2_found", "cut2_real", "cut2_produced",
          "cut1_found", "cut1_real", "cut1_produced", "cut0_found", "cut0_real", "cut0_produced", "category_gold", "category_code_hit", "category_model_hit", "category_model_runs", "party_comb_hit",
          "category_clf_hit", "category_clf_runs", "type_clf_hit", "type_clf_runs", "type_hyb_hit")
COUNTERS = ("confusion", "missed_by_type", "missed_by_category", "trap_types_kept")


def empty_group():
    return {**{k: 0 for k in COUNTS}, **{k: Counter() for k in COUNTERS}, "missed": [], "false_positives": []}


def rates(s):
    r = lambda a, b: round(a / b, 3) if b else None
    g = lambda k: s.get(k, 0)
    return {"recall": r(g("found"), g("gold")), "precision": r(g("real"), g("produced")),
            "type_acc": r(g("type_correct"), g("typed")), "traps_kept_rate": r(g("traps_kept"), g("traps")),
            "deadline_acc": r(g("deadline_hit"), g("deadline_gold")), "amount_acc": r(g("amount_hit"), g("amount_gold")),
            "party_code_acc": r(g("party_code_hit"), g("party_gold")),
            "party_model_acc": r(g("party_model_hit"), g("party_model_runs")),
            "party_comb_acc": r(g("party_comb_hit"), g("party_gold")),
            "category_code_acc": r(g("category_code_hit"), g("category_gold")),
            "sections_missed_rate": r(g("sections_missed"), g("sections_req")),
            "review_catch_rate": r(g("review_caught"), g("review_missed")),
            "recall_with_review": r(g("found") + g("review_caught"), g("gold")),
            "p_at_r80": p_at_recall(s, 0.8),
            "category_model_acc": r(g("category_model_hit"), g("category_model_runs")),
            "category_clf_acc": r(g("category_clf_hit"), g("category_clf_runs")),
            "type_clf_acc": r(g("type_clf_hit"), g("type_clf_runs")), "type_hyb_acc": r(g("type_hyb_hit"), g("typed"))}


# ----- running

def make_client(kind, config):
    if kind == "regex":
        return RegexClient()
    if kind == "obligation":
        return ConstantClient('{"label": "obligation"}')
    return LMStudioClient(config.host)


def _norm_pos(text, quote):
    """Start of quote in text, ignoring case and whitespace, or None."""
    words = quote.split()
    if not words:
        return None
    m = re.search(r"\s+".join(re.escape(w) for w in words), text, re.IGNORECASE)
    return m.start() if m else None


# review aid v2 (dev misses the list did not show): imperatives without a modal, list items far below a
# requirement lead-in, and two more legal-effect phrasings
REVIEW_IMPERATIVE = re.compile(r"^(?:[-•●▪*–]\s*|\d+(?:\.\d+)+\s+|\(?[A-Za-z0-9]{1,4}[.)]\s*)*(?:Respect|Address|"
                               r"Read|Contact|Follow|Observe|Avoid|Refrain|Return|Send|Sign|Attach|Complete|Notify|Use)\b")
REVIEW_LEGAL = re.compile(r"\b(?:becomes?\s+the\s+property\s+of|consents?\s+to|is\s+deemed|are\s+deemed|waives?)\b",
                          re.IGNORECASE)
REVIEW_LEAD = re.compile(r"\b(?:shall|must|required|include|prohibited|not\s+permitted|not\s+allowed)\b",
                         re.IGNORECASE)
LIST_START = re.compile(r"^\s*(?:[-•●▪*–]\s|\(?(?:\d{1,3}|[a-zA-Z]|[ivxIVX]{1,5})[.)]\s|[A-Z][a-z]+\s+(?:for|to|of)\s)")


def review_lead(unit, units, window=12):
    """The nearest earlier lead-in (ends with ':') within `window` sentences that sets a requirement
    (shall / must / include / prohibited / the following ...), or None. Wider than lead_in_for: long regulation
    lists put labels and sub-items between the lead-in and an item."""
    best = None
    for u in units:
        if u["start"] >= unit["start"]:
            break
        if ends_lead(u["text"]) and unit.get("sentence_id", 0) - u.get("sentence_id", 0) <= window \
                and (REVIEW_LEAD.search(u["text"]) or IMPERATIVE.match(u["text"].strip())):
            best = u
    return best["text"] if best else None


def review_cue(text, lead=None):
    """Why a not-kept unit is worth a person's look: a modal / requirement cue, a legal-effect phrase, a deadline,
    an imperative, or a list item under a requirement lead-in."""
    if STRONG.search(text) or WILL.search(text) or modality_type(text) or EXPECTED.search(text):
        return "modal"
    if LEGAL_EFFECT.search(text) or REVIEW_LEGAL.search(text):
        return "legal effect"
    if cues.deadline(text):
        return "deadline"
    t = " ".join(text.split())
    if cues.is_heading(t.rstrip(".")) or cues.trap_reason(t, lead):     # titles, condition items, hedges ...
        return None
    if (IMPERATIVE.match(t) or REVIEW_IMPERATIVE.match(t)) and len(t.split()) >= 4:
        return "imperative"
    body = re.sub(r"^(?:[-•●▪*–]\s*|\(?[A-Za-z0-9]{1,4}[.)]\s*)+", "", t)     # words after the list marker
    if lead and len(body.split()) >= 4 and not ends_lead(t) and not LABEL_ITEM.match(t) \
            and (LIST_START.match(t) or t.endswith(";") or t.endswith(", and") or t.endswith("; and")):
        return "list item"
    return None


def review_list(units, kept_ids, dropped=None):
    """Review aid: units NOT kept that carry a cue, in page order: [{"id", "text", "cue", "why"}].
    why = the model's label, a trap rule ("trap: heading"), or "lead-in"."""
    dropped = dropped or {}
    out = []
    for u in units:
        if u["id"] in kept_ids:
            continue
        cue = review_cue(u["text"], review_lead(u, units) if "start" in u else None)
        if cue:
            why = f"trap: {dropped[u['id']]}" if u["id"] in dropped else \
                ("lead-in" if ends_lead(u["text"]) else u.get("label", "?"))
            out.append({"id": u["id"], "text": u["text"], "cue": cue, "why": why})
    return out


def extra_metrics(produced, r, gold, text, spec):
    """Missed sections (ContractEval "said none but there was one") and tier cuts for precision at a recall level.
    Tiers: 3 kept with a modal cue, 2 kept without, 1 not kept but has a cue (model said no / trap rule), 0 rest.
    Review aid: how many missed gold requirements the review list (cue units not kept) would show a person."""
    reqs = gold["requirements"]
    sec = lambda q: cues.section_of(text, _norm_pos(text, q)) or "(top)"
    missed_items = score_page(produced, gold)["missed"]
    missed = {json.dumps(m["quote"]) for m in missed_items}
    kept_texts = {p["quote"] for p in produced}
    labels = {u["id"]: u["label"] for u in r.get("units", [])}
    review = review_list([{**c, "label": labels.get(c["id"], "?")} for c in r.get("chunks", [])],
                         {c["id"] for c in r.get("chunks", []) if c["text"] in kept_texts})
    caught = sum(1 for m in missed_items if any(gold_overlap(m["quote"], v["text"]) >= THRESHOLD for v in review))
    review_stats = {"review_size": len(review), "review_caught": caught, "review_missed": len(missed_items)}
    by_sec = {}
    for q in reqs:
        by_sec.setdefault(sec(q["quote"]), []).append(json.dumps(q["quote"]) not in missed)
    out = {"sections_req": len(by_sec), "sections_missed": sum(1 for v in by_sec.values() if not any(v)), **review_stats}
    kept = {p["quote"] for p in produced}
    ranked = []
    for u in r.get("chunks", []):
        cue = bool(STRONG.search(u["text"]) or WILL.search(u["text"]) or modality_type(u["text"]))
        tier = (3 if cue else 2) if u["text"] in kept else (1 if cue else 0)
        ranked.append((tier, u["text"]))
    if not ranked:                                     # sentence-unit runs without chunks: kept only
        ranked = [(3, q) for q in kept]
    for k in (3, 2, 1, 0):
        sub = [{"quote": q, "type": None} for tier, q in ranked if tier >= k]
        sc = score_page(sub, gold)
        out.update({f"cut{k}_found": sc["found"], f"cut{k}_real": sc["real"], f"cut{k}_produced": sc["produced"]})
    return out


def p_at_recall(s, level):
    """Precision at the first tier cut (3, then 2, 1, 0) whose recall reaches `level`; None if no cut does."""
    gold = s.get("gold", 0)
    for k in (3, 2, 1, 0):
        if gold and s.get(f"cut{k}_found", 0) / gold >= level:
            prod = s.get(f"cut{k}_produced", 0)
            return round(s.get(f"cut{k}_real", 0) / prod, 3) if prod else None
    return None


def clf_cv(cfg, job, splits, gold_dir, opts, k=None):
    """Classifier P(requirement) for every unit of every page, each page's model trained only on the units of
    the other folds' pages (cv_folds), plus PURE_train when opts["pure"]. Returns ({page: [p per unit]},
    {page: embedding seconds share})."""
    import time
    from . import reqclf
    from .pipeline import units_for
    data = []
    for path, gold in gold_pages(cfg, splits, gold_dir):
        units = units_for(path.read_text(encoding="utf-8"), job, cfg)
        data.append({"page": path.name, "doc_type": gold.get("doc_type"), "units": units, "text": path.read_text(encoding="utf-8"),
                     "y": reqclf.unit_labels(units, gold, THRESHOLD), "gold": gold})
    emb = reqclf.Embedder(cfg.host, cfg.root)
    variant = opts.get("variant", "base")
    norm = variant == "base"     # base: the Stage 12 path, unchanged
    for d in data:
        t0 = emb.seconds
        d["X"] = emb([u["text"] for u in d["units"]]) if norm else reqclf.page_matrix(d["units"], d["text"], emb, variant)
        d["secs"] = emb.seconds - t0
    pure = reqclf.pure_train(cfg.root) if opts.get("pure") else []
    pure_X = emb([t for t, _ in pure]) if pure else []
    probs, secs = {}, {}
    if opts.get("train_on"):     # one model from other splits' documents, applied to every page scored here
        tr = []
        for path, gold in gold_pages(cfg, tuple(opts["train_on"]), gold_dir):
            units = units_for(path.read_text(encoding="utf-8"), job, cfg)
            tr.append((emb([u["text"] for u in units]), reqclf.unit_labels(units, gold, THRESHOLD)))
        t0 = time.perf_counter()
        model = reqclf.train([x for X, _ in tr for x in X] + list(pure_X), [v for _, y in tr for v in y] + [v for _, v in pure])
        train_s = time.perf_counter() - t0
        for d in data:
            probs[d["page"]] = reqclf.predict(model, d["X"])
            secs[d["page"]] = d["secs"] + train_s / len(data)
        return probs, secs
    if opts.get("fields"):
        from .evaluate import matches
        for d in data:     # gold type / category of the requirement a unit matches (None: not a requirement)
            reqs = d["gold"]["requirements"]
            d["gt"] = [(lambda m: reqs[m[0]] if m else None)(matches(u["text"], reqs, THRESHOLD)) for u in d["units"]]
    CLF_FIELDS.clear()
    for fold in cv_folds(data, opts.get("k") or k):
        train_pages = [d for d in data if d["page"] not in fold]
        if opts.get("train_docs"):     # Stage 21 learning curve: only n of the other folds' documents
            train_pages = reqclf.subsample(train_pages, opts["train_docs"], opts.get("seed", 0))
        X = [x for d in train_pages for x in d["X"]] + list(pure_X)
        y = [v for d in train_pages for v in d["y"]] + [v for _, v in pure]
        t0 = time.perf_counter()
        model = reqclf.train(X, y, norm=norm)
        train_s = time.perf_counter() - t0
        heads = {}
        if opts.get("fields"):         # Stage 21: type and category classifiers on the units that match a requirement
            for field in ("type", "category"):
                Xf = [x for d in train_pages for x, g in zip(d["X"], d["gt"]) if g and g.get(field)]
                yf = [g[field] for d in train_pages for g in d["gt"] if g and g.get(field)]
                heads[field] = reqclf.train(Xf, yf, norm=norm)
        for d in data:
            if d["page"] in fold:
                probs[d["page"]] = reqclf.predict(model, d["X"], norm=norm)
                secs[d["page"]] = d["secs"] + train_s / len(fold)
                if heads:
                    CLF_FIELDS[d["page"]] = {f: dict(zip([u["id"] for u in d["units"]], reqclf.predict_label(m, d["X"], norm=norm)))
                                             for f, m in heads.items()}
    return probs, secs


CLF_FIELDS = {}     # Stage 21: {page: {"type"/"category": {unit id: label}}} from the last clf_cv with opts["fields"]


CLF_HI, CLF_LO = 0.8, 0.2    # fixed before any result: "or" adds units the classifier is sure of, "and" vetoes


def clf_facts(r, probs, mode):
    """The label job's kept facts combined with the classifier (probs: P per unit, in r["chunks"] order)."""
    p = {c["id"]: q for c, q in zip(r["chunks"], probs)}
    model_kept = {f["chunk"] for f in r["facts"]}
    def fact(c):
        return {"claim": c["text"], "quote": c["text"], "helps_with": "", "label": "obligation", "type": "obligation",
                "passed": True, "reason": None, "chunk": c["id"], "sentence": c["sentence"], "classifier": True}
    if mode == "alone":
        return [fact(c) for c in r["chunks"] if p[c["id"]] >= 0.5]
    if mode == "and":
        return [f for f in r["facts"] if p[f["chunk"]] >= CLF_LO]
    if mode == "or":
        extra = [fact(c) for c in r["chunks"] if c["id"] not in model_kept and p[c["id"]] >= CLF_HI]
        return sorted(r["facts"] + extra, key=lambda f: f["chunk"])
    raise ValueError(mode)


def spec_of(name):
    spec = RUNS[name]
    if "base" in spec:
        spec = {**RUNS[spec["base"]], **{k: v for k, v in spec.items() if k != "base"}}
    return spec


def run_one(name, config, log, client=None, splits=DEV_ONLY, gold_dir="gold", workers=1):
    spec = spec_of(name)
    over = {"write_claims": False, "votes": 1, "workers": workers,   # 1: repeatable (parallel changes ~1.4% of labels)
            "prelabel_strong": bool(spec.get("strong"))}             # code labels shall/must only where M6s+ keep them
    if spec["job"] == "extract_facts":
        over.update(chunk_mode="sentences", sentences_per_chunk=1, sentence_overlap=0, no_chunking=False)
    else:
        over.update(label_unit=spec["unit"])
    cfg = config.model_copy(update=over)
    job = load_job(cfg, spec["job"])
    from . import jobs as _jobs
    _jobs.REASONING_EFFORT.clear()     # per run: one run's thinking setting must not leak into the next
    if spec.get("label_model"):     # model lever: another LM Studio model for the label job only
        job.meta["model_settings"] = {**(job.meta.get("model_settings") or {}), "model": spec["label_model"]}
        from . import jobs
        if spec.get("reasoning"):
            jobs.REASONING_EFFORT[spec["label_model"]] = spec["reasoning"]
    client = client or make_client(spec["client"], cfg)
    verify.MODE = "new"
    global PARTY_LIST
    PARTY_LIST = spec.get("party_list", "v2a")
    cues.PROCESS_V2 = bool(spec.get("process2"))
    cues.DEADLINE_VERSION = spec.get("deadline", cues.DEADLINE_VERSION_DEFAULT)
    global NEG_IMPERATIVE
    NEG_IMPERATIVE = spec.get("neg_imp", NEG_IMPERATIVE_DEFAULT)
    global LEAD_IN_KEEP
    LEAD_IN_KEEP = spec.get("lead_keep", LEAD_IN_KEEP_DEFAULT)
    global DASH_LEAD
    DASH_LEAD = spec.get("dash_lead", DASH_LEAD_DEFAULT)
    cues.LABEL_HEADING = spec.get("label_heading", cues.LABEL_HEADING_DEFAULT)
    pages, total = [], {}
    clf_probs, clf_seconds = (clf_cv(cfg, job, splits, gold_dir, spec["clf"]) if spec.get("clf") else ({}, {}))
    for path, gold in gold_pages(cfg, splits, gold_dir):
        text = path.read_text(encoding="utf-8")
        # run=name tags every logged call, so a replay can pick this run's answers out of a shared calls.jsonl
        if spec.get("single"):    # one call with the whole document; the model's quotes and types are the output
            out = call_job(job, {"id": 1, "text": text}, "", client, cfg, log, path.name, run=name)
            r = {"chunks": [], "calls": [out], "facts": [{**f, "chunk": 1} for f in out["facts"] or []]}
        else:
            r = process_text({"source": path.name, "title": path.stem, "text": text}, job, client, cfg, log, run=name)
        if spec.get("clf"):
            r["facts"] = clf_facts(r, clf_probs[path.name], spec["clf"]["mode"])
        check_calls = []
        if spec.get("check"):
            check_job = load_job(cfg, spec["check"])
            kept = []
            for f in r["facts"]:
                if spec.get("check_only") == "weak" and STRONG.search(f["quote"]):
                    kept.append(f)                         # a strong cue: no second check
                    continue
                out = call_job(check_job, {"id": f["chunk"], "text": f["quote"], "sentence": f.get("sentence", f["quote"])},
                               "", client, cfg, log, path.name, run=name)
                check_calls.append(out)
                if out["facts"] is None or out["facts"]:   # an error keeps the unit; only "not_binding" drops it
                    kept.append(f)
            r["facts"] = kept
        if spec.get("strong"):
            r["facts"] = rescue_strong(r)
        if spec.get("lists"):
            r["facts"] = rescue_lists(r)
        if spec.get("list_runs"):
            r["facts"] = rescue_list_runs(r)
        if spec.get("imperative"):
            r["facts"] = rescue_imperatives(r)
        if spec.get("traps"):
            r["facts"] = drop_traps(r["facts"], r["chunks"])
        if spec.get("key_dates"):
            r["facts"] = rescue_key_dates(r)
        if spec.get("roles_table"):
            r["facts"] = rescue_roles_tables(r, text)
        party_calls = []
        if spec.get("party"):
            party_calls, _ = pick_parties(r["facts"], r["chunks"], client, cfg, log, path.name, name)
        category_calls = []
        if spec.get("category"):
            category_calls = pick_categories(r["facts"], r["chunks"], text, client, cfg, log, path.name, name,
                                             spec.get("category_job", "pick_category_v2"))
        if spec.get("fields"):
            party_calls, _ = pick_fields(r["facts"], r["chunks"], text, client, cfg, log, path.name, name)
        produced = [{"quote": f["quote"], "type": f.get("type"), "party": f.get("party", "-"),
                     "code_party": code_party(f["quote"]), "category": f.get("category", "-"),
                     "code_category": f.get("code_category") or cues.category(
                         f["quote"], cues.section_of(text, next((u["start"] for u in r["chunks"]
                                                                  if u["id"] == f["chunk"]), None)))}
                    for f in r["facts"]]
        if path.name in CLF_FIELDS:
            cf = CLF_FIELDS[path.name]
            produced = [{**p, "clf_type": cf["type"].get(f["chunk"]), "clf_category": cf["category"].get(f["chunk"])}
                        for p, f in zip(produced, r["facts"])]
        if spec.get("type_rule") == "cues":
            by_id = {u["id"]: u for u in r["chunks"]}
            produced = [{**p, "type": cue_type(p["quote"], p["type"], type_context(by_id.get(f["chunk"]), r["chunks"]))}
                        for p, f in zip(produced, r["facts"])]
        s = score_page(produced, gold)
        s.update(extra_metrics(produced, r, gold, text, spec))
        calls = r["calls"] + check_calls + party_calls + category_calls
        s.update(units=len(r["chunks"]), calls=0 if spec["client"] in ("regex", "obligation") else len(calls),
                 errors=sum(c["call_failed"] for c in calls),
                 seconds=round(sum(c["seconds"] for c in calls), 2) if spec["client"] == "model" else 0.0)
        if spec.get("clf"):    # embedding time counts as model time; the label calls an "alone" run would skip do not
            s["seconds"] = round(clf_seconds.get(path.name, 0.0) + (0.0 if spec["clf"]["mode"] == "alone"
                                                                   else s["seconds"]), 2)
            if spec["clf"]["mode"] == "alone":
                s["calls"] = len(party_calls) + len(category_calls)
        pages.append({"page": path.name, "split": gold["split"], "doc_type": gold.get("doc_type"), **s, **rates(s)})
    groups = {}
    for split in splits:
        acc = empty_group()
        for p in pages:
            if p["split"] == split:
                acc = add(acc, {k: v for k, v in p.items() if k not in ("page", "split", "doc_type")})
        groups[split] = acc
    total = empty_group()
    for split in splits:
        total = add(total, groups[split])
    groups["ALL"] = total
    for g in groups.values():
        g.update(rates(g))
    PARTY_LIST = "v2a"
    cues.PROCESS_V2 = cues.PROCESS_V2_DEFAULT
    LEAD_IN_KEEP = LEAD_IN_KEEP_DEFAULT
    DASH_LEAD = DASH_LEAD_DEFAULT
    cues.LABEL_HEADING = cues.LABEL_HEADING_DEFAULT
    cues.DEADLINE_VERSION = cues.DEADLINE_VERSION_DEFAULT
    NEG_IMPERATIVE = NEG_IMPERATIVE_DEFAULT
    return {"run": name, "what": spec["what"], "job": spec["job"], "unit": spec["unit"], "pages": pages, "groups": groups}


def run_all(names, config, client_for=None, splits=DEV_ONLY, gold_dir="gold", workers=1, base=None):
    log = RunLog(config.runs)
    global CV_K
    CV_K = 5 if splits == ALL50 else 4
    results = []
    for n in names:
        res = run_one(n, config, log, client_for(n) if client_for else None, splits, gold_dir, workers)
        results.append(res)
        g = res["groups"]["ALL"]
        print(f"{n:4} [{"+".join(splits)}] recall {g['recall']} precision {g['precision']} type {g['type_acc']} traps {g['traps_kept_rate']} "
              f"units {g.get('units')} calls {g.get('calls')} s {round(g.get('seconds', 0), 1)}")
    (log.folder / "req-results.json").write_text(json.dumps(results, indent=1, default=lambda c: dict(c)),
                                                 encoding="utf-8")
    md = comparison_markdown(results, splits, gold_dir)
    if splits in (POOL, POOL27, ALL50):
        md += cv_markdown(results, base)
    (log.folder / "req-comparison.md").write_text(md, encoding="utf-8")
    return results, log.folder


def comparison_markdown(results, splits=DEV_ONLY, gold_dir="gold"):
    shown = list(splits) + (["ALL"] if len(splits) > 1 else [])
    out = [f"# Requirements Finder comparison {dt.datetime.now():%Y-%m-%d %H:%M}", "",
           f"One-to-one scorer, 60% of the gold quote's words. Gold: `data/requirements/{gold_dir}/` (rules: "
           f"`data/requirements/GUIDELINES.md`). Splits scored: {', '.join(splits)}"
           + ("" if {"heldout", "fresh", "next", "check", "check2", "check3", "check4"} & set(splits) else " (the check set is frozen until its one-time check).") + "", ""]
    for split in shown:
        out += [f"## {split}", "", "| run | what | recall (found/gold) | precision (real/kept) | type acc | traps kept | "
                "P at 80% recall | sections missed | units | calls | model s |",
                "|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in results:
            g = r["groups"][split]
            out.append(f"| {r['run']} | {r['what']} | {g['recall']} ({g['found']}/{g['gold']}) | {g['precision']} "
                       f"({g['real']}/{g['produced']}) | {g['type_acc'] if g['type_acc'] is not None else '-'} | "
                       f"{g['traps_kept_rate']} ({g['traps_kept']}/{g['traps']}) | {g['units']} | {g['calls']} | "
                       f"{round(g['seconds'], 1)} |".replace(f"| {g['units']} |", f"| {g['p_at_r80'] if g['p_at_r80'] is not None else '-'} "
                       f"| {g['sections_missed']}/{g['sections_req']} | {g['units']} |", 1))
        out.append("")
    out += ["## Fields, on credited pairs", "",
            "| run | split | deadline hit / gold (extra) | amount hit / gold (extra) | party, code | party, model "
            "| category, code | category, model |",
            "|---|---|---|---|---|---|---|---|"]
    for r in results:
        for split in shown:
            g = r["groups"][split]
            model = f"{g['party_model_hit']}/{g['party_model_runs']}" if g["party_model_runs"] else "-"
            out.append(f"| {r['run']} | {split} | {g['deadline_hit']}/{g['deadline_gold']} ({g['deadline_extra']}) | "
                       f"{g['amount_hit']}/{g['amount_gold']} ({g['amount_extra']}) | "
                       f"{g['party_code_hit']}/{g['party_gold']} | {model} | "
                       f"{g['category_code_hit']}/{g['category_gold']} | "
                       f"{str(g['category_model_hit']) + '/' + str(g['category_model_runs']) if g['category_model_runs'] else '-'} |")
    out += ["", "## Errors by category (dev only, for decisions)", ""]
    for r in results:
        if "dev" not in r["groups"]:       # a check-only run (--check) has no dev group
            continue
        g = r["groups"]["dev"]
        out.append(f"- **{r['run']}** missed by type {dict(g['missed_by_type'])}; by category {dict(g['missed_by_category'])}; "
                   f"missed without a modal verb {g['missed_no_modal']} of {g['gold_no_modal']}; type confusion "
                   f"{dict(g['confusion'])}; trap types kept {dict(g['trap_types_kept'])}")
    out += ["", "## Per page", "", "| run | page | split | recall | precision | type acc | traps kept |", "|---|---|---|---|---|---|---|"]
    for r in results:
        for p in r["pages"]:
            out.append(f"| {r['run']} | {p['page']} | {p['split']} | {p['recall']} ({p['found']}/{p['gold']}) | "
                       f"{p['precision']} | {p['type_acc'] if p['type_acc'] is not None else '-'} | "
                       f"{p['traps_kept']}/{p['traps']} |")
    return "\n".join(out) + "\n"


# ----- modality stress set (dev): data/requirements/stress/modality.json

def modality_stress(config, client=None, traps=True, type_fn=None):
    """Type of each stress sentence through the product path (hybrid units, label job, cue_type, trap rules);
    "none" when nothing is kept. Returns (rows, confusion Counter of (want, got))."""
    type_fn = type_fn or cue_type
    cfg = config.model_copy(update={"label_unit": "hybrid", "write_claims": False, "votes": 1, "workers": 1})
    job = load_job(cfg, "label_requirements")
    client = client or LMStudioClient(cfg.host)
    items = json.loads((req_root(cfg) / "stress" / "modality.json").read_text(encoding="utf-8"))["items"]
    log = RunLog(cfg.runs)
    rows, conf = [], Counter()
    for i, it in enumerate(items):
        r = process_text({"source": f"stress:{i}", "title": "stress", "text": it["text"]}, job, client, cfg, log,
                         run="stress")
        facts = drop_traps(r["facts"], r["chunks"]) if traps else r["facts"]
        got = type_fn(facts[0]["quote"], facts[0]["type"]) if facts else "none"
        model = [u["label"] for u in r["units"]]
        rows.append({**it, "got": got, "model_labels": model, "regex": regex_label(it["text"])})
        conf[(it["want"], got)] += 1
    return rows, conf, log.folder


# ----- Stage 11: pooled document-level cross-validation (every used set in one pool)

def _f1(p, r):
    return round(2 * p * r / (p + r), 3) if p and r else 0.0


def _micro(pages):
    g = empty_group()
    for p in pages:
        g = add(g, {k: v for k, v in p.items() if k not in ("page", "split", "doc_type")})
    g.update(rates(g))
    g["f1"] = _f1(g["precision"] or 0, g["recall"] or 0)
    g["review_share"] = round(g["review_size"] / g["units"], 3) if g.get("units") else None
    return g


def cv_folds(pages, k=None):
    """k folds by document, stratified by doc type: within each type (pages in name order) documents are dealt
    round-robin, continuing the deal across types so the folds stay the same size."""
    k = k or CV_K
    folds, i = [[] for _ in range(k)], 0
    for t in sorted({p["doc_type"] for p in pages}):
        for p in sorted((p for p in pages if p["doc_type"] == t), key=lambda p: p["page"]):
            folds[i % k].append(p["page"])
            i += 1
    return folds


def _spread(xs):
    import statistics
    xs = [x for x in xs if x is not None]
    if not xs:
        return {"mean": None, "sd": None, "min": None, "max": None}
    return {"mean": round(statistics.fmean(xs), 3), "sd": round(statistics.pstdev(xs), 3),
            "min": round(min(xs), 3), "max": round(max(xs), 3)}


METRICS_CV = ("f1", "recall", "precision", "type_acc", "traps_kept_rate", "recall_with_review", "review_share")


def cv_summary(result, k=None):
    k = k or CV_K
    pages = result["pages"]
    by_name = {p["page"]: p for p in pages}
    folds = [_micro([by_name[n] for n in f]) for f in cv_folds(pages, k)]
    docs = [_micro([p]) for p in pages]                     # leave-one-document-out = each document scored alone
    types = {t: _micro([p for p in pages if p["doc_type"] == t]) for t in sorted({p["doc_type"] for p in pages})}
    return {"folds": folds, "fold": {m: _spread([f.get(m) for f in folds]) for m in METRICS_CV},
            "doc": {m: _spread([d.get(m) for d in docs]) for m in METRICS_CV}, "types": types, "all": _micro(pages)}


def cv_compare(base, other, k=None):
    k = k or CV_K
    """Paired effect per fold and per doc type. For an ablation run (RUNS entry with "ablation") the effect of the
    RULE is base - ablation; for any other run it is other - base. Keep = mean F1 effect > 0 and no doc type
    loses more than half a point of F1."""
    a, b = cv_summary(base, k), cv_summary(other, k)
    rule = bool(RUNS.get(other["run"], {}).get("ablation"))
    sign = (lambda x, y: x - y) if rule else (lambda x, y: y - x)
    eff = lambda m, A, B: round(sign(A.get(m) or 0, B.get(m) or 0), 3)
    folds = {m: _spread([eff(m, fa, fb) for fa, fb in zip(a["folds"], b["folds"])]) for m in METRICS_CV}
    types = {t: {m: eff(m, a["types"][t], b["types"][t]) for m in METRICS_CV} for t in a["types"]}
    keep = (folds["f1"]["mean"] or 0) > 0 and all(v["f1"] >= -0.005 for v in types.values())
    return {"run": other["run"], "rule": rule, "folds": folds, "types": types, "keep": keep}


def cv_markdown(results, base_name=None, k=None):
    k = k or CV_K
    base = next((r for r in results if r["run"] == base_name), None) or \
        next((r for r in results if spec_of(r["run"])["client"] == "model"), results[0])
    folds = cv_folds(base["pages"], k)
    out = ["", f"## Cross-validation by document ({len(base['pages'])} documents, {k} folds stratified by doc type)", "",
           "Folds: " + "; ".join(f"{i + 1}: " + ", ".join(n.split("-")[0] for n in f) for i, f in enumerate(folds)), "",
           "Mean ± sd over folds [min-max]; per-document spread is leave-one-document-out (each document alone).", "",
           "| run | F1 folds | recall folds | precision folds | traps kept folds | recall after review | review list | "
           "F1 per document |", "|---|---|---|---|---|---|---|---|"]
    f = lambda s: f"{s['mean']} ± {s['sd']} [{s['min']}-{s['max']}]" if s["mean"] is not None else "-"
    for r in results:
        c = cv_summary(r, k)
        out.append(f"| {r['run']} | {f(c['fold']['f1'])} | {f(c['fold']['recall'])} | {f(c['fold']['precision'])} | "
                   f"{f(c['fold']['traps_kept_rate'])} | {f(c['fold']['recall_with_review'])} | "
                   f"{f(c['fold']['review_share'])} | {f(c['doc']['f1'])} |")
    types = sorted(cv_summary(base, k)["types"])
    out += ["", "### By doc type (pooled within type: F1 / recall / precision)", "",
            "| run | " + " | ".join(types) + " |", "|---|" + "---|" * len(types)]
    for r in results:
        c = cv_summary(r, k)["types"]
        out.append(f"| {r['run']} | " + " | ".join(f"{c[t]['f1']} / {c[t]['recall']} / {c[t]['precision']}" for t in types) + " |")
    others = [r for r in results if r is not base and spec_of(r["run"])["client"] == "model"]
    if others:
        out += ["", f"### Paired effects against {base['run']} (rule runs: effect of the rule = {base['run']} - "
                    "ablation; others: run - base). Keep = mean F1 effect > 0 and no doc type loses > 0.005 F1.", "",
                "| run | F1 effect folds | recall effect | precision effect | recall after review effect | "
                "review list effect | F1 effect by type | keep? |", "|---|---|---|---|---|---|---|---|"]
        for r in others:
            c = cv_compare(base, r, k)
            out.append(f"| {r['run']} | {f(c['folds']['f1'])} | {f(c['folds']['recall'])} | {f(c['folds']['precision'])} | "
                       f"{f(c['folds']['recall_with_review'])} | {f(c['folds']['review_share'])} | "
                       + ", ".join(f"{t} {v['f1']:+}" for t, v in c["types"].items()) + f" | {'yes' if c['keep'] else 'no'} |")
    return "\n".join(out) + "\n"
