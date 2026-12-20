"""J2 / J6 cue finder (code, no model): spans of dates, times, durations, money and counts in a unit,
and the deadline / amount fields picked from them by fixed rules.

deadline = the first date-or-time span in the unit, joined with an adjacent time (and "before"/"by"/"no later
           than" words between them), else the first duration ("72 hours", "thirty (30) days").
amount   = the first money span, else the first count span ("three copies", "one (1) original").
"""
import re

MONTHS = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?" \
         r"|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?"
NUMBER_WORDS = r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|" \
               r"sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred)" \
               r"(?:-(?:one|two|three|four|five|six|seven|eight|nine))?"
NUM = rf"(?:\d[\d,]*(?:\.\d+)?|{NUMBER_WORDS}(?:\s*\(\d[\d,]*\))?)"
TIME_UNIT = r"(?:calendar\s+|business\s+|working\s+|consecutive\s+)?(?:days?|hours?|weeks?|months?|years?|minutes?)"

DATE = re.compile(rf"\b(?:{MONTHS}\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}|\d{{1,2}}(?:st|nd|rd|th)?\s+{MONTHS},?\s+\d{{4}}"
                  rf"|\d{{1,2}}/\d{{1,2}}/\d{{2,4}}|\d{{4}}-\d{{2}}-\d{{2}})", re.IGNORECASE)
TIME = re.compile(r"(?:\b\d{1,2}(?::\d{2})?\s*(?:a\.?m\.?|p\.?m\.?)|\b\d{1,2}:\d{2}\b|\bnoon\b|\bmidnight\b)"
                  r"(?:\s*\(?(?:[PMCE]\.?[SD]\.?T\b\.?|GMT\b|UTC\b|BST\b)\)?)?", re.IGNORECASE)   # Stage 14: "4:00 P.S.T."
DURATION = re.compile(rf"\b(?:{NUM}\s+{TIME_UNIT}|{NUMBER_WORDS}-(?:year|month|week|day|hour)s?)\b", re.IGNORECASE)
# a relative deadline: a relation word, a duration, and what it is counted from ("within thirty (30) days of receipt")
RELATION = re.compile(rf"\b(?:within|no later than|not later than|at least|at the latest|for a (?:term|period) of|for)\s+"
                      rf"{NUM}\s+{TIME_UNIT}(?:\s+(?:of|after|before|prior to|from|following)\s+[^,.;:()]{{1,40}}?(?=[,.;:()]|$))?",
                      re.IGNORECASE)
TAIL = re.compile(r"\s+(?:of|after|before|prior to|from|following)\s+[^,.;:()]{1,40}?(?=[,.;:()]|$)", re.IGNORECASE)
MONEY = re.compile(r"(?:[$£€]\s?\d[\d,]*(?:\.\d+)?(?:\s?(?:million|billion|thousand|k|m))?"
                   r"|\b\d[\d,]*(?:\.\d+)?\s?(?:dollars|euros|pounds|USD|EUR|GBP)\b)", re.IGNORECASE)
PERCENT = re.compile(r"\b\d+(?:\.\d+)?\s?(?:%|percent\b|per cent\b)", re.IGNORECASE)
# Stage 14: a count is a whole number, not a clause number ("2.4 Bids", "16.1 a Bid") or a year ("2026 Submit")
INT = rf"(?:(?<![\d.])(?!(?:19|20)\d\d\b)\d[\d,]*(?![\d.]*\.\d)|{NUMBER_WORDS}(?:\s*\(\d[\d,]*\))?)"
COUNT = re.compile(rf"\b{INT}\s+(?:\w+\s+)?(?:copies|copy|originals?|sets?|pages?|hard\s+copies|bids?|proposals?|"
                   r"references?|samples?|units?|items?|forms?|letters?|envelopes?|volumes?|files?|attempts?|"
                   r"characters?|members?|persons?|people|staff)\b", re.IGNORECASE)
# the legal double-number style "twelve (12)", "five (5) years" (not a day/hour/week/month span: that is a deadline)
DOUBLE = re.compile(rf"\b{NUMBER_WORDS}\s*\(\d[\d,]*\)(?!\s+{TIME_UNIT.replace('years?|', '')})(?:\s+\w+)?",
                    re.IGNORECASE)
JOIN = re.compile(r"^[\s,]*(?:at|by|before|on|no later than|not later than|prior to|-|–)?[\s,]*$", re.IGNORECASE)

# Stage 13 (deadline v2; DEADLINE_VERSION = "v1" restores the old rule):
# - the relation may also be "less than / more than / up to / every", and the counted-from part may run to 80 chars;
# - a date and a time join across a weekday, "until" or "Time:" ("2:00 PM ON THURSDAY, MARCH 27, 2025");
# - else a timing phrase without numbers (Clarifications v4: vague timing counts): immediately, promptly,
#   without (undue) delay, annually / at least once a year, before award / prior to opening ...
DEADLINE_VERSION_DEFAULT = "v3"     # Stage 16: v3 (date ranges, no-year dates, weekday); "v2" restores Stage 13-15
DEADLINE_VERSION = DEADLINE_VERSION_DEFAULT
RELATION2 = re.compile(rf"\b(?:within|no later than|not later than|at least|at the latest|less than|more than|up to|every"
                       rf"|for a (?:term|period) of|for)\s+{NUM}\s+{TIME_UNIT}(?:\s+(?:of|after|before|prior to|from|"
                       rf"following|commencing|of receiving)\s+[^,.;:()]{{1,80}}?(?=[,.;:()]|$))?", re.IGNORECASE)
WEEKDAY = r"(?:(?:mon|tues|wednes|thurs|fri|satur|sun)day)"
JOIN2 = re.compile(rf"^[\s,]*(?:at|by|before|on|until|no later than|not later than|prior to|time:|-|–)?[\s,]*"
                   rf"(?:(?:on\s+)?{WEEKDAY},?\s*)?(?:time:\s*)?[\s,]*$", re.IGNORECASE)
EVENT = r"(?:award|opening|closing|signing|execution|termination|expiration|expiry|processing|submission|receipt|" \
        r"commencement|completion|delivery|installation|occupancy|use|the\s+\w+\s+(?:date|deadline|opening|conference))"
TIMING = re.compile(rf"\b(?:immediately|promptly(?:\s+(?:after|upon|following)\s+[^,.;:()]{{1,60}}?(?=[,.;:()]|$))?"
                    rf"|without\s+(?:undue\s+)?(?:further\s+)?delay(?:\s+after\s+[^,.;:()]{{1,60}}?(?=[,.;:()]|$))?"
                    rf"|as\s+soon\s+as\s+(?:reasonably\s+)?(?:possible|practicable)"
                    rf"|(?<!\bthe\s)(?<!\bits\s)(?<!['’]s\s)(?<!\ba\s)"      # "the Contractor's monthly payment": an adjective
                    rf"(?:at\s+least\s+)?(?:annually|semi-annually|monthly|weekly|daily|quarterly)(?:\s+thereafter)?"
                    rf"|(?:at\s+least\s+)?once\s+(?:a|per|every)\s+(?:year|month|week|day|quarter)"
                    rf"|on\s+an?\s+(?:annual|monthly|weekly|daily|quarterly|regular|periodic)\s+basis"
                    rf"|(?<!accrued\s)(?<!incurred\s)(?<!earned\s)"         # "Fees accrued prior to termination": not timing
                    rf"(?:at\s+any\s+time\s+)?(?:before|prior\s+to|upon|after)\s+(?:the\s+)?{EVENT}\b"
                    rf"(?:\s+(?:of|for)\s+[^,.;:()]{{1,40}}?(?=[,.;:()]|$))?)",
                    re.IGNORECASE)


# Stage 16 (deadline v3; set DEADLINE_VERSION = "v3"): date ranges ("November 6-12, 2026", "6–12 Nov 2026",
# "March 3 through March 5"), dates without a year when the month is written Capitalised or in CAPITALS
# ("Questions due March 19 at 5:00 PM", "Site Visit November 6-12"), and a weekday written before the date
# ("Thursday, March 27, 2025 at 2:00 PM") as part of the date.
_ORD = r"\d{1,2}(?:st|nd|rd|th)?"
_MON_CAP = MONTHS.replace("(?:", "\x00").replace("(?", "(?").replace("\x00", "(?:")
_MON_CS = rf"(?:{_MON_CAP}|{MONTHS.upper().replace('(?:', '(?:')})"     # case-sensitive: "March", "MARCH", not "march"
_TO = r"\s*(?:-|–|—|through|thru|to|until)\s*"
_YEAR = r"(?:,?\s+\d{4})"
DATE_RANGE = re.compile(
    rf"\b(?:{_MON_CS}\s+{_ORD}{_TO}(?:{_MON_CS}\s+)?{_ORD}\b{_YEAR}?"
    rf"|{_ORD}{_TO}{_ORD}\s+{_MON_CS}\b{_YEAR}?"
    rf"|{_ORD}\s+{_MON_CS}{_TO}{_ORD}\s+{_MON_CS}\b{_YEAR}?)")
DATE_NOYEAR = re.compile(rf"\b(?:{_MON_CS}\s+{_ORD}\b(?!\s*[-–—/:.]?\d)|{_ORD}\s+{_MON_CS}\b)")
_WEEKDAY_BEFORE = re.compile(rf"(?:{WEEKDAY}|{WEEKDAY[3:-1].upper()}),?\s*$", re.IGNORECASE)


def dates_v3(text):
    """(start, end) of each date in text, v3: ranges first, then full dates, then dates without a year; a
    weekday just before a date is taken in."""
    taken, out = [], []
    for rx in (DATE_RANGE, DATE, DATE_NOYEAR):
        for m in rx.finditer(text):
            a, b = m.span()
            if any(a < d and c < b for c, d in taken):
                continue
            w = _WEEKDAY_BEFORE.search(text[max(0, a - 14):a])
            if w:
                a = a - (len(text[max(0, a - 14):a]) - w.start())
            taken.append((a, b))
    return sorted(taken)


def find_date(text):
    """The first date (v3 rules when DEADLINE_VERSION is v3, else DATE), as text, or None."""
    if DEADLINE_VERSION == "v3":
        d = dates_v3(text)
        return text[d[0][0]:d[0][1]] if d else None
    m = DATE.search(text)
    return m.group(0) if m else None


# a heading line: "L-17 TIME, DATE ...", "Article 33", "3.2 Delivery", "Section 4 Payment", "PROHIBITED USES"
HEADING = re.compile(r"(?m)^[ \t]*((?:Article|Section|Part|Clause|Schedule|Annex|Appendix)\s+[\dIVXL]+[A-Za-z]?\b[^\n]{0,80}"
                     r"|[A-Z]{1,3}-\d+(?:\.\d+)*\b[^\n]{0,80}|\d+(?:\.\d+)*\.?[ \t]+[A-Z][^\n.]{0,80}"
                     r"|[A-Z][A-Z0-9 ,&/()\-–]{3,80})[ \t]*$")


def section_of(text, pos):
    """The nearest heading line at or before `pos` (J0/J12: where a requirement sits), or None."""
    if pos is None:
        return None
    last = None
    repeats = _repeated_lines(text)
    for m in HEADING.finditer(text):
        if m.start() > pos:
            break
        h = m.group(1).strip()
        if h in repeats or (re.match(r"\d", h) and (_SENTENCE_VERB.search(h) or h.endswith(":")
                                                     or not re.match(r"\d{1,2}(?:\.\d+)*\.?\s", h))):
            continue    # Stage 14: page headers/footers, and numbered clauses that are sentences ("5.16.6 Bids are made")
        last = h
    return last[:90] if last else None


_SENTENCE_VERB = re.compile(r"\b(?:shall|must|may|will|can|is|are|be|was|were|has|have|reserves?|agrees?|means)\b",
                            re.IGNORECASE)
_REPEATS = {}


def _repeated_lines(text):
    """Lines that occur 3 or more times in the document: running page headers and footers, not headings."""
    key = hash(text)
    if key not in _REPEATS:
        from collections import Counter
        counts = Counter(line.strip() for line in text.splitlines() if line.strip())
        _REPEATS.clear()
        _REPEATS[key] = {line for line, n in counts.items() if n >= 3}
    return _REPEATS[key]


PARTY_MODAL = re.compile(r"\b(?:shall|must|may|will|can|cannot|agrees?|is|are|reserves?|retains?|has|have|makes?|"
                         r"does|do|gives?)\b", re.IGNORECASE)
PARTY_DROP = re.compile(r"^(?:[-•*–]\s*|\(?[a-z0-9ivx]{1,4}[.)]\s*|\d+(?:\.\d+)*\.?\s+|and\s+|or\s+|but\s+|then\s+|"
                        r"the\s+|a\s+|an\s+|each\s+|every\s+|any\s+|all\s+|no\s+|neither\s+|either\s+)+", re.IGNORECASE)


def party(text):
    """J4 by code: the subject just before the first modal / main verb, without leading markers and articles,
    at most 4 words ("The Receiving Party shall" -> "Receiving Party", "Bids must be made" -> "Bids").
    None when the unit starts with the verb (imperatives, fragments)."""
    m = PARTY_MODAL.search(text)
    if not m:
        return None
    before = text[:m.start()]
    before = re.split(r"[,;:()]", before)[-1]         # the subject is after the last clause break
    subject = PARTY_DROP.sub("", before.strip()).strip(" .")
    words = subject.split()
    return " ".join(words[-4:]) if words else None


def spans(text):
    out = {}
    for name, rx in (("date", DATE), ("time", TIME), ("duration", DURATION), ("money", MONEY), ("count", COUNT)):
        out[name] = [(m.start(), m.end()) for m in rx.finditer(text)]
    if DEADLINE_VERSION == "v3":
        out["date"] = dates_v3(text)
        # a time inside a date range ("6-12") is not a time; "6 - 12" never matches TIME anyway
        out["time"] = [t for t in out["time"] if not any(a <= t[0] < b for a, b in out["date"])]
    return out


def deadline(text):
    found = _deadline(text)
    return " ".join(found.split()) if found else None      # Stage 14: one line, single spaces


def _deadline(text):
    """A relative deadline ("within 30 days of receipt", "no later than seven (7) days prior to opening") wins;
    else the first date / time (joined with an adjacent time); else the first duration, with what it is counted
    from ("ninety (90) days after the closing date")."""
    v2 = DEADLINE_VERSION in ("v2", "v3")
    rel = (RELATION2 if v2 else RELATION).search(text)
    if rel:
        return rel.group(0).strip()
    s = spans(text)
    points = sorted(s["date"] + s["time"])
    if points:
        a, b = points[0]
        for c, d in points[1:]:        # join "August 13, 2026 BEFORE 2:00 pm"
            if c >= b and (JOIN2 if v2 else JOIN).match(text[b:c]):
                b = d
            else:
                break
        found = text[a:b]
        # "2:00 pm." at a sentence end: the full stop is not part of the time ("p.m." keeps its dots)
        return found if re.search(r"[ap]\.m\.$", found, re.IGNORECASE) else found.rstrip(".")
    if s["duration"]:
        a, b = s["duration"][0]
        tail = TAIL.match(text, b)
        return text[a:tail.end() if tail else b]
    if v2:
        t = TIMING.search(text)
        if t:
            return t.group(0).strip()
    return None


def amount(text):
    """The first money amount, else percentage, else a counted item ("two (2) copies", "twelve (12) Buoys")."""
    for rx in (MONEY, PERCENT, COUNT, DOUBLE):
        m = rx.search(text)
        if m:
            return " ".join(m.group(0).split())
    return None


# ---- trap rules (Stage 5): code drops units the annotation rules say are not requirements -------------------
# Each rule restates a rule in data/requirements/GUIDELINES.md; none is a list of dev quotes.
_BINDING = re.compile(r"\b(?:shall|must|required|agrees?\s+to|responsible\s+for|prohibited|entitled|"
                      r"reserves?\s+the\s+right|cannot|may\s+not|will\s+not|is\s+expected\s+to)\b", re.IGNORECASE)
_SMALL = {"a", "an", "the", "of", "and", "or", "for", "to", "in", "on", "by", "with", "at", "&", "-", "–"}
_MARK = re.compile(r"^\s*(?:\d+(?:\.\d+)+\.?\s+|[-•*–]\s*|\(?(?:[a-z]|[ivx]{1,4}|\d{1,2})[.)]\s*|\d+\.?\s+)")
_HEDGE = re.compile(r"\b(?:should|encouraged|recommended|advisable|may\s+wish\s+to)\b", re.IGNORECASE)
_CONSEQUENCE = re.compile(r"\bmay\s+(?:be\s+subject\s+to|result\s+in|cause|lead\s+to|be\s+liable\s+to)\b",
                          re.IGNORECASE)
# the issuer describing its own process with a bare "will" (GUIDELINES "will" rule): a process verb, no addressee duty
_PROCESS = re.compile(r"^(?:[Tt]he|[Tt]his)\s+[A-Z][\w-]*(?:\s+[A-Z][\w-]*){0,3}\s+will\s+(?:be\s+)?"
                      r"(?:publish|post|notify|hold|open|announce|inform|evaluate|review|consider|advise|issue|"
                      r"send|conduct|acknowledge|record|meet|contact|respond|answer|make\s+available|endeavou?r|"
                      r"attempt|seek|use)\w*\b")
# a list item that is a condition, ground or exclusion of its lead-in, not a requirement of its own (rule 1)
_CONDITION_ITEM = re.compile(r"^(?:if|unless|where|when|otherwise|failure|in\s+case|is|are|was|were|it|they|has|"
                             r"have)\b|^[A-Z][\w-]*['’]s\s+(?:failure|default|refusal)\b", re.IGNORECASE)
_DUE = re.compile(r"\b(?:due|deadline|closing|close[sd]?|submi\w*|no later|receipt|attend\w*|mandatory|"
                  r"required|must|shall)\b", re.IGNORECASE)
_LABEL_LINE = re.compile(r"^([A-Z][A-Z0-9 /&().'’-]{2,60}):\s*\S")


def is_heading(text):
    """A short title line: <= 10 words, no sentence inside, every main word capitalised (or all caps)."""
    t = _MARK.sub("", text).strip()
    words = re.findall(r"[A-Za-z][\w'’-]*", t)
    if not words or len(t.split()) > 10 or re.search(r"[.;:!?]\s+\S", t) or t.endswith(":"):
        return False
    main = [w for w in words if w.lower() not in _SMALL]
    return bool(main) and all(w[0].isupper() for w in main) and (len(main) >= 2 or t.isupper())


LABEL_HEADING_DEFAULT = True
LABEL_HEADING = LABEL_HEADING_DEFAULT     # Stage 19, idea from check4 (set per run by reqeval.run_one)
_PARA_LABEL = re.compile(r"^\(?[A-Za-z0-9]{1,4}[.)]\s+([A-Z][A-Za-z'’/&,\- ]{1,60})\.$")


def is_para_label(text):
    """Stage 19: a numbered paragraph label with nothing after it ("(k) Taxes.", "(1) Items accepted."):
    <= 5 words, no sentence verb. Kept units like this are headings (rule 9)."""
    m = _PARA_LABEL.match(" ".join(text.split()))
    return bool(LABEL_HEADING and m and len(m.group(1).split()) <= 5 and not _SENTENCE_VERB.search(m.group(1)))


def trap_reason(text, lead_in=None):
    """Why a kept unit is not a requirement by the annotation rules, or None to keep it.
    heading / info line / hedge / consequence / process will / condition item."""
    t = " ".join(text.split())
    body = _MARK.sub("", t)
    binding = bool(_BINDING.search(t))
    if is_heading(t) or (lead_in is None and is_para_label(t)):   # list items under a lead-in are not labels
        return "heading"                                   # rule 9: headings are never requirements
    m = _LABEL_LINE.match(body)
    if m and not _DUE.search(m.group(1)) and not binding:
        return "info line"                                 # rule 5: cover-page lines that only inform
    if _HEDGE.search(t) and not binding and not re.search(r"\bmay\b", t, re.IGNORECASE):
        return "hedge"                                     # should / encouraged / recommended
    if _CONSEQUENCE.search(t) and not binding:
        return "consequence"                               # rule 7: "may be subject to", "may result in"
    if (_PROCESS.search(body) or process_v2(body)) and not binding:
        return "process will"                              # the issuer's own process, no duty on a party
    # "if X, do Y" is one conditional requirement (rules: do not split conditions), not a bare ground
    conditional_command = re.match(r"(?:if|unless|where|when|in\s+case)\b[^,]+,\s*\S", body, re.IGNORECASE)
    if lead_in and body != t and _CONDITION_ITEM.search(body) and not binding and not conditional_command \
            and not re.search(r"\b(?:may|will)\b", body, re.IGNORECASE):
        return "condition item"                            # rule 1: list items that are grounds/exclusions
    return None


# ---- J5 category baseline (no model): keywords from the GUIDELINES category definitions, first match wins ----
_CATEGORY_RULES = [
    ("penalties", r"\b(?:terminat\w*|reject\w*|disqualif\w*|sanction\w*|disciplinary|penalt\w*|suspen\w*|revok\w*|"
                  r"breach|non-?responsive|liquidated damages)\b"),
    ("submission", r"\b(?:submi\w*|envelope\w*|cop(?:y|ies)|sealed|label(?:led|ed)?|deliver(?:ed)? to|signed|"
                   r"signature|format|bid form|proposal form|tender form|electronic(?:ally)?)\b"),
    ("schedule", r"\b(?:due|deadline|no later than|within \S+ (?:days?|hours?|weeks?|months?)|until|expir\w*|"
                 r"term of|effective date|commence\w*|duration|period of)\b"),
    ("eligibility", r"\b(?:eligib\w*|qualif\w*|licen[cs]\w*|certif\w*|reference\w*|experience|registered|"
                    r"debarred|insured|bonded|years in business)\b"),
    ("commercial", r"\b(?:pric\w*|pay\w*|invoice\w*|fee\w*|cost\w*|insurance|liab\w*|warrant\w*|indemn\w*|"
                   r"intellectual property|confidential\w*|governing law|jurisdiction|assign\w*|agreement|"
                   r"contract|amend\w*|waive\w*|tax\w*|\$|£|€)\b"),
]


def category(text, section=None):
    """Keyword guess of a requirement's category (the J5 no-model baseline); 'technical' when nothing matches."""
    for name, pattern in _CATEGORY_RULES:
        if re.search(pattern, text, re.IGNORECASE):
            return name
    if section:
        for name, pattern in _CATEGORY_RULES:
            if re.search(pattern, section, re.IGNORECASE):
                return name
    return "technical"


# ---- Stage 15: advice shown apart from requirements, and text that did not extract cleanly -------------------
_RECOMMEND = re.compile(r"\b(?:should|recommended|encouraged|advis(?:ed|able)|suggested|may\s+wish\s+to|"
                        r"are\s+invited\s+to|is\s+invited\s+to)\b", re.IGNORECASE)
_SHOULD_IF = re.compile(r"^\W*(?:\(?[a-z0-9ivx]{1,4}[.)]\s*)?should\s+(?:such|the|any|a|an|it|this|that|they)\b",
                        re.IGNORECASE)     # "Should such bidder be in default" is a condition, not advice


def recommendation(text):
    """True for "should" / "recommended" / "encouraged" advice (GUIDELINES: a hedge, not a requirement). Shown in a
    separate Recommendations list so a bidder still sees it; never counted as a requirement."""
    t = " ".join(text.split())
    return bool(_RECOMMEND.search(t)) and not _SHOULD_IF.match(t) and len(t.split()) >= 4 and not t.endswith(":")


def unreadable(text):
    """True when extracted text is likely garbled (a PDF font without a text map): replacement characters, or
    letters outside Latin/Greek/Cyrillic and common typography ("Exhibits B Yȷå C", "Exhibits B and Ḃ")."""
    # one such letter is enough: English documents almost never use Latin Extended-B / Additional letters, and a
    # garbled PDF line often has a single one in a long sentence (checked: none in the 36 gold pages)
    odd = sum(1 for ch in text if ch.isalpha() and ord(ch) > 0x17F and not 0x370 <= ord(ch) <= 0x4FF)
    return "\ufffd" in text or odd >= 1


# Stage 15 candidate: the issuer's own process, also passive ("Bids will be evaluated ...") and more verbs
PROCESS_V2_DEFAULT = True     # Stage 15: kept (pool CV +0.001 F1, no fold below 0)
PROCESS_V2 = PROCESS_V2_DEFAULT
_ISSUER = (r"(?:Authority|City|County|Council|Owner|Purchaser|University|Department|Agency|Commission|Committee|"
           r"Panel|Board|District|State|Government|Buyer|Employer|Client|Company|Organi[sz]ation|Evaluation\s+\w+|"
           r"Selection\s+\w+|Procurement\s+\w+|Purchasing\s+\w+|Contracting\s+Officer)")
_PROCESS2 = re.compile(
    r"^(?:the|this|our)\s+(?:[A-Z][\w-]*\s+){0,3}" + _ISSUER + r"\s+will\s+(?:then\s+|also\s+|first\s+)?"
    r"(?:undertake|request|assess|score|rank|determine|carry\s+out|select|shortlist|invite|verify|check|distribute|"
    r"evaluate|review|consider|notify|conduct|open|publish|post|inform|contact|advise|issue|make)\w*\b"
    r"|^(?:all\s+|each\s+|the\s+)?(?:bids?|proposals?|responses?|submissions?|offers?|tenders?|applications?|quotes?|"
    r"prices?)\b[^.;:]{0,60}?\bwill\s+be\s+(?:evaluated|reviewed|scored|ranked|opened|assessed|considered|"
    r"shortlisted|checked)\b", re.IGNORECASE)


def process_v2(body):
    return PROCESS_V2 and bool(_PROCESS2.search(body))
