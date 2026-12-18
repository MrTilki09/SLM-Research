"""Text -> chunks. Every chunk is an exact slice of the text, so quotes can be checked
against it. Two modes:

words      at most `size` words, made of whole paragraphs when they fit. A paragraph
           longer than `size` is cut by words. Each chunk after the first starts with
           the last `overlap` words of the one before.
sentences  whole sentences only (see split_sentences). Either packed up to `size` words
           (a sentence longer than that is its own chunk), or exactly
           `sentences_per_chunk` sentences per chunk. Each chunk after the first starts
           with the last `sentence_overlap` sentences of the one before.
"""
import re


def word_spans(text):
    """[(start, end, paragraph_no)] for every word."""
    spans, para = [], 0
    for m in re.finditer(r"\S+|\n[ \t]*\n\s*", text):
        if m.group().isspace():
            para += 1
        else:
            spans.append((m.start(), m.end(), para))
    return spans


def chunk_words(text, size, overlap):
    words = word_spans(text)
    if len(words) <= size:
        return [{"id": 1, "text": text.strip(), "words": len(words)}]
    if not 0 <= overlap < size:
        raise ValueError("chunk_overlap must be at least 0 and smaller than chunk_size")
    chunks, start = [], 0
    while True:
        end = min(start + size, len(words))
        if end < len(words):
            # back up to the last paragraph break inside the window, if there is one
            # past the overlap (so each chunk still moves the text forward)
            for cut in range(end, start + overlap, -1):
                if words[cut][2] != words[cut - 1][2]:
                    end = cut
                    break
        chunks.append({"id": len(chunks) + 1,
                       "text": text[words[start][0]:words[end - 1][1]],
                       "words": end - start})
        if end == len(words):
            return chunks
        start = end - overlap


# ---------- sentences ----------

# Words that end with a period but don't end a sentence (compared lowercase, without the final ".").
ABBREVIATIONS = {"e.g", "i.e", "mr", "mrs", "ms", "dr", "prof", "st", "jr", "sr", "vs", "etc",
                 "no", "approx", "inc", "ltd", "co", "fig", "cf", "al"}
OPENERS = "\"'“‘("
# end mark, optional closing quotes/brackets, whitespace, then a capital letter or an opening quote
BOUNDARY = re.compile(r"[.!?][\"'”’)\]]*(?=\s+[A-Z" + re.escape(OPENERS) + "])")
PARAGRAPH = re.compile(r"\n[ \t]*\n")
# a line that starts with a list or section marker starts a new sentence (PDF lists have no full stops):
# (a)  a.  1.  12)  iv.  (iii)  •  -  –  *  L-2  B.3.1  1.2.3
LIST_ITEM = re.compile(r"\n[ \t]*(?=(?:\(?(?:\d{1,3}|[a-z]|[ivx]{1,5})[.)]|[•●▪\-–*]|[A-Z]{1,3}-\d+(?:\.\d+)*"
                       r"|[A-Z]\.\d+(?:\.\d+)*|\d+\.\d+(?:\.\d+)*)\s)")


def _is_abbreviation(text, dot):
    """True when the '.' at index `dot` ends an abbreviation or a single-letter initial."""
    if text[dot] != ".":
        return False
    start = dot            # the word right before the dot (walk back, not a regex over the whole text)
    while start > 0 and not text[start - 1].isspace():
        start -= 1
    if start == dot:
        return False
    word = text[start:dot].lstrip(OPENERS).lower()
    return word in ABBREVIATIONS or (len(word) == 1 and word.isalpha())


def split_sentences(text):
    """[(start, end)] character spans of sentences, whitespace trimmed. A sentence ends at
    . ! ? (plus any closing quotes) followed by whitespace and a capital letter or an opening
    quote, unless the word is a known abbreviation or a single initial; a blank line also
    ends one, and so does a line break before a list or section marker (LIST_ITEM). A '.' with
    no space after it (1.2-metre, 3.20) never ends a sentence."""
    cuts = {m.end() for m in BOUNDARY.finditer(text) if not _is_abbreviation(text, m.start())}
    cuts |= {m.start() for m in PARAGRAPH.finditer(text)}
    cuts |= {m.start() for m in LIST_ITEM.finditer(text)}
    spans, start = [], 0
    for cut in sorted(cuts) + [len(text)]:
        piece = text[start:cut]
        if piece.strip():
            lead = len(piece) - len(piece.lstrip())
            spans.append((start + lead, start + len(piece.rstrip())))
        start = cut
    return spans


def chunk_sentences(text, size, sentences_per_chunk=0, sentence_overlap=0):
    sents = split_sentences(text)
    if not sents:
        return [{"id": 1, "text": text.strip(), "words": 0}]
    counts = [len(text[s:e].split()) for s, e in sents]
    groups, start = [], 0
    while start < len(sents):
        if sentences_per_chunk:
            end = min(start + sentences_per_chunk, len(sents))
        else:
            end, total = start + 1, counts[start]       # always at least one sentence
            while end < len(sents) and total + counts[end] <= size:
                total += counts[end]
                end += 1
        groups.append((start, end))
        if end == len(sents):
            break
        start = max(start + 1, end - sentence_overlap)  # overlap never stops the text moving on
    return [{"id": i + 1, "text": text[sents[a][0]:sents[b - 1][1]], "words": sum(counts[a:b]),
             "sentences": b - a} for i, (a, b) in enumerate(groups)]


# ---------- clauses (round 3) ----------

CONNECTORS = ["and", "but", "which", "who", "though", "while", "because", "after", "before"]
# a cut after "," or ";" (but not a comma between two digits, as in 1,840, nor the comma between a day and a
# year, as in "August 13, 2026"), or a cut just before a connector word (the word starts the next clause);
# "before" / "after" followed by a time or number ("before 2:00 pm", "after 30 days") are time words, not cuts
CLAUSE_CUT = re.compile(r"(?<!\d),|,(?!\d)|;"
                        r"|\b(?=(?:and|but|which|who|though|while|because)\b)"
                        r"|\b(?=(?:after|before)\b(?!\s+(?:\d|noon\b|midnight\b)))", re.IGNORECASE)
STRIP = " \t\r\n,;"
# a word that opens a list of nouns: "illnesses like heart disease and type 2 diabetes", "between 2010 and 2015",
# "both X and Y". An "and" after one of these (with no comma or ";" in between) joins list items, not clauses.
LIST_OPENER = re.compile(r"\b(?:like|such\s+as|including|includes?|e\.g\.|i\.e\.|between|both|among|"
                         r"especially|particularly|namely)\b", re.IGNORECASE)
# "August 13, 2026": the comma inside a written date is not a cut
DATE_COMMA = re.compile(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2}(?:st|nd|rd|th)?,\s+\d{4}\b")


DETERMINERS = {"the", "a", "an", "its", "his", "her", "their", "our", "this", "that", "these", "those"}
# a finite verb inside the phrase means it is a clause, not an appositive
AUXILIARIES = {"is", "are", "was", "were", "be", "been", "being", "has", "have", "had", "will", "would",
               "can", "could", "may", "might", "must", "shall", "should", "do", "does", "did"}
APPOSITIVE_MAX_WORDS = 8
INTRO_MAX_WORDS = 6
# words that start an introductory phrase (adverbs, prepositions, subordinators), not a subject
INTRO_STARTS = {"however", "in", "on", "at", "by", "for", "from", "after", "before", "during", "since", "as",
                "when", "while", "although", "though", "if", "because", "unlike", "like", "despite", "with",
                "without", "under", "over", "within", "through", "throughout", "upon", "once", "until",
                "meanwhile", "moreover", "furthermore", "therefore", "thus", "instead", "also", "still", "yet",
                "today", "now", "then", "later", "finally", "first", "second", "third", "eventually", "here",
                "there", "nevertheless", "nonetheless", "otherwise", "indeed", "besides", "overall", "according",
                "across", "among", "amid", "around", "along", "beyond", "against", "toward", "towards", "into",
                "inside", "outside", "near", "via", "per", "regarding", "given", "following", "to", "of", "between"}


def is_intro(words):
    """An opener before the first comma that is introductory, not the sentence's subject."""
    if not words or len(words) > INTRO_MAX_WORDS:
        return False
    first = words[0].strip("\"'(").lower()
    return first in INTRO_STARTS or first.endswith("ly") or first.endswith("ing")


def appositive_spans(sentence):
    """(start, end) of appositives: text right after a comma that starts with a determiner,
    has at most APPOSITIVE_MAX_WORDS words and is closed by the next comma, as in
    "Its first vessel, the paddle steamer Wren, was built ...". Not an appositive:
    - a phrase that ends the sentence instead of a comma (it usually states a fact of its own);
    - a phrase containing an auxiliary verb (is, was, has, will, ...): it is a clause;
    - a phrase after an introductory opener at the sentence start ("However,", "In practice,",
      "As word count increases,", "Linking A and B,"; see is_intro): the phrase is then the
      subject of the main clause, not an appositive. A short subject ("Its first vessel,",
      "Two streams,") is not an opener."""
    commas = [m.start() for m in re.finditer(r"(?<!\d),|,(?!\d)", sentence)]
    spans = []
    for i, (a, b) in enumerate(zip(commas, commas[1:])):
        words = [w.strip("\"'()").lower() for w in sentence[a + 1:b].split()]
        if not words or words[0] not in DETERMINERS or len(words) > APPOSITIVE_MAX_WORDS:
            continue
        if any(w in AUXILIARIES for w in words):
            continue
        if i == 0 and is_intro(sentence[:a].split()):
            continue
        spans.append((a, b))
    return spans


def intro_end(sentence):
    """End (the comma) of an introductory phrase at the sentence start ("In 1827,", "However,",
    "With the abolition of turnpike tolls in 1883,"), or None. The phrase belongs to the clause
    after it, so its date or condition is not lost when the sentence is split."""
    m = re.search(r"(?<!\d),|,(?!\d)", sentence)
    if m and is_intro(sentence[:m.start()].split()):
        return m.start()
    return None


def in_list(sentence, cut):
    """True when the cut is just before an "and" that joins items of a noun list: a list opener
    (LIST_OPENER: like, such as, including, between, both, ...) comes earlier in the same stretch,
    with no comma or ";" between it and the "and". "lowers the risk of illnesses like heart disease
    and type 2 diabetes" stays one clause; "improves sleep, sharpens focus, and reduces stress" is
    still cut (no opener)."""
    if not re.match(r"and\b", sentence[cut:], re.IGNORECASE):
        return False
    stretch = re.split(r"(?<!\d),|,(?!\d)|;", sentence[:cut])[-1]
    return bool(LIST_OPENER.search(stretch))


# a word right after "and" that starts a verb phrase or a new clause, so the "and" joins clauses
CLAUSE_STARTERS = AUXILIARIES | DETERMINERS | {
    "not", "never", "also", "then", "so", "thus", "still", "later", "now", "often", "only", "even",
    "he", "she", "it", "they", "we", "i", "you", "there", "who", "which", "that", "to",
    "all", "each", "any", "every", "no", "some", "both", "either", "neither"}


def noun_join(sentence, cut):
    """True when the cut is before a bare "and" (no comma or ";" just before it) that joins two nouns,
    as in "the standards and behaviours expected from suppliers and grant recipients": the "and"
    stays inside the clause. Code has no part-of-speech tagger, so it reads the word on each side:
    - the word before "and" is a word (not a number), not an auxiliary, and does not end in -ed / -ing
      ("installed in 1958 and rebuilt", "the mill closed and workers left" are still cut);
    - the word after "and" does not start a verb phrase or new clause (an auxiliary, a pronoun, a
      determiner, "not", ...: "is made of steel and is rated IP67", "and he built a pier") and does
      not end in -ed / -ing ("released in 2021 and replaced the Tessa-3");
    - a word after "and" ending in -s (a verb such as "employs", or a plural) only stays when the word
      before ends in -s too (two plurals: "standards and behaviours"); "opened in May and employs 85
      staff" is still cut."""
    if not re.match(r"and\b", sentence[cut:], re.IGNORECASE):
        return False
    before = sentence[:cut].rstrip()
    if not before or before[-1] in ",;:":
        return False
    left = before.split()[-1].lower().strip("\"'’()")
    right_m = re.match(r"and\s+([A-Za-z][A-Za-z'’-]*)", sentence[cut:], re.IGNORECASE)
    if not right_m or not left.isalpha():
        return False
    right = right_m.group(1).lower()
    verbish = lambda w: w in AUXILIARIES or w.endswith("ed") or w.endswith("ing")
    if verbish(left) or verbish(right) or right in CLAUSE_STARTERS:
        return False
    if right.endswith("s") and not right.endswith("ss") and not left.endswith("s"):
        return False
    return True


NOUN_JOIN = True        # False restores the cut before every bare "and"
SERIES_MAX_WORDS = 3
LIST_COMMA = re.compile(r"(?<!\d),|,(?!\d)")
NEW_SUBJECT = re.compile(r"\s+(?:he|she|it|they|we|i|you|there)\b", re.IGNORECASE)


def series_cuts(sentence):
    """Cut positions inside a comma series "A, B, and C" / "A, B and C", which are not cuts: the items
    belong to one clause. "transforming carbon monoxide, hydrocarbons, and nitrogen oxides into water
    vapor, carbon dioxide, and nitrogen" stays whole (cut, "hydrocarbons" would be lost and "and
    nitrogen oxides into water vapor" would pair the wrong things). A series needs short middle items
    (at most SERIES_MAX_WORDS words between two commas) ending in ", and" / ", or"; without the
    last comma ("A, B and C") the item before "and" must be short too (at most 2 words when it is
    the only item, so "In 1827, the mill closed and workers left" is still cut). A verb series
    ("improves sleep, sharpens focus, and reduces stress") also stays one clause.
    Not a series: an opener at the sentence start ("In 1827, Brown purchased Netherbyres, and he built a
    pier": "In 1827" is not an item; see is_intro), or a part after and/or that starts with its own subject
    pronoun (", and he built a pier": a new clause)."""
    commas = [m.start() for m in LIST_COMMA.finditer(sentence)]
    drop = set()
    i = 0
    while i < len(commas):
        if i == 0 and is_intro(sentence[:commas[0]].split()):    # "In 1827, ..." is an opener, not an item
            i += 1
            continue
        j = i
        while j + 1 < len(commas):
            item = sentence[commas[j] + 1:commas[j + 1]]
            ws = item.split()
            if not ws or len(ws) > SERIES_MAX_WORDS or ";" in item or ws[0].lower() in ("and", "or"):
                break
            j += 1
        rest = sentence[commas[j] + 1:]
        oxford = re.match(r"\s*(?P<conj>and|or)\b", rest, re.IGNORECASE)
        plain = re.match(r"(?P<item>(?:\s*[^\s,;]+){1,%d}?)\s+(?P<conj>and|or)\b" % (SERIES_MAX_WORDS if j > i else 2),
                         rest, re.IGNORECASE)
        if plain and re.search(r"\b(?:and|or)\b", plain.group("item"), re.IGNORECASE):
            plain = None
        found = oxford if (oxford and j > i) else plain
        if found and NEW_SUBJECT.match(rest[found.end("conj"):]):    # ", and he built a pier": a new clause
            found = None
        if found:
            drop |= {c + 1 for c in commas[i:j + 1]} | {commas[j] + 1 + found.start("conj")}
        else:
            i += 1
            continue
        i = j + 1
    return drop


def split_clauses(text, appositives=True, intros=False, noun_joins=True):
    """[{"start", "end", "text", "sentence", "sentence_id", "sentence_start", "sentence_end"}].
    Each sentence (split_sentences) is cut at "," and ";" (not inside numbers like 1,840) and
    just before the words and / but / which / who / though / while / because / after / before.
    An "and" inside a noun list ("like heart disease and type 2 diabetes"; see in_list) is not cut,
    nor a comma series of short items "A, B, and C" (see series_cuts).
    With appositives=True an appositive (see appositive_spans) is not cut off: the cuts at its
    opening comma and inside it are removed, so it stays with the clause it renames.
    With intros=True an introductory phrase at the sentence start (see intro_end) is not cut
    off from the clause after it.
    Each piece is trimmed of spaces, commas and semicolons at its ends; pieces shorter than
    2 words are dropped (they stay only inside the parent sentence). Every clause, and every
    parent sentence, is an exact slice of `text`."""
    clauses = []
    for sid, (s0, s1) in enumerate(split_sentences(text), 1):
        sentence = text[s0:s1]
        cuts = {m.end() if m.group() in ",;" else m.start() for m in CLAUSE_CUT.finditer(sentence)}
        for d in DATE_COMMA.finditer(sentence):
            cuts = {c for c in cuts if not (d.start() < c < d.end())}
        cuts = {c for c in cuts if not in_list(sentence, c)
                and not (NOUN_JOIN and noun_joins and noun_join(sentence, c))}
        cuts -= series_cuts(sentence)
        if appositives:
            for a, b in appositive_spans(sentence):
                cuts = {c for c in cuts if not (a < c <= b)}   # keep the cut after the closing comma
                cuts.add(b + 1)
        if intros:
            e = intro_end(sentence)
            if e is not None:
                cuts = {c for c in cuts if c > e + 1}           # the opener stays with the next clause
        cuts = sorted({0, len(sentence)} | {c for c in cuts if 0 < c < len(sentence)})
        for a, b in zip(cuts, cuts[1:]):
            piece = sentence[a:b]
            lead = len(piece) - len(piece.lstrip(STRIP))
            core = piece.strip(STRIP)
            if len(core.split()) < 2:
                continue
            start = s0 + a + lead
            clauses.append({"start": start, "end": start + len(core), "text": core,
                            "sentence": sentence, "sentence_id": sid,
                            "sentence_start": s0, "sentence_end": s1})
    return clauses


# ---------- requirement units (hybrid: sentences, split only where a sentence holds several requirements) ----------

# a modal cue that makes a clause a requirement of its own; a conditional "if required", "as required by ..."
# is not one (it qualifies another requirement)
MODAL_CUE = re.compile(r"\b(?:shall|must|(?<!\d\s)may(?!\s+\d)|will|agrees?|responsible|entitled|prohibited|permitted|cannot)\b"
                       r"|(?<!\bif )(?<!\bas )(?<!\bwhere )(?<!\bwhen )(?<!\bunless )\brequired\b(?!\s+by\b)"
                       r"|\breserves?\s+the\s+right\b", re.IGNORECASE)
# an inline list marker "(a) ", "(ii) ", "(3) " only after a sentence start, ":", ";", ",", "and" or "or"
# (not the number in "twelve (12) buoys")
INLINE_ITEM = re.compile(r"(?:(?<=^)|(?<=[:;,])|(?<=[:;,]\s)|(?<=\band\s)|(?<=\bor\s))\((?:[a-z]|[ivx]{1,4}|\d{1,2})\)\s")


# several rights / duties in one sentence: "reserves the right to reject ..., to waive ..., and to disregard ..."
# and "... shall not ..., nor shall ...": each is its own requirement (GUIDELINES: one item per requirement)
NOT_VERB = (r"(?:the|a|an|any|all|its|their|his|her|this|that|these|those|such|each|every|other|our|your|my|"
            r"which|whom|what|which|it|them|him|us|me|date|time|extent|end|following)")
TO_ITEM = re.compile(rf",\s*(?:and\s+|or\s+)?(?=to\s+(?!{NOT_VERB}\b)[a-z]{{3,}}\b)", re.IGNORECASE)
NOR_ITEM = re.compile(r"[,;]?\s*(?=\bnor\s+(?:shall|will|may|must|can|is|are|does|do)\b)", re.IGNORECASE)
GRANT = re.compile(r"\b(?:right|rights|entitled|agrees?|authori[sz]ed|permitted|required|obliged|reserves?|"
                   r"shall|must|may|will)\b[^,;]{0,40}?\bto\s+[a-z]+", re.IGNORECASE)


def split_coordinated(text, a, b):
    """[(start, end)] for text[a:b], cut before each extra infinitive of a grant/duty and before "nor shall".
    (The Stage 9 chain split of "must be A, B, and C" / "...; and document ..." series was dropped in Stage 11
    and again in Stage 18b, and removed in Stage 20.)"""
    piece = text[a:b]
    cuts = set()
    g = GRANT.search(piece)
    if g:
        cuts |= {m.start() for m in TO_ITEM.finditer(piece) if m.start() > g.end()}
    cuts |= {m.start() for m in NOR_ITEM.finditer(piece) if m.start() > 0}
    if not cuts:
        return [(a, b)]
    edges = sorted({0, len(piece)} | cuts)
    return [(a + x, a + y) for x, y in zip(edges, edges[1:]) if piece[x:y].strip(STRIP)]


def requirement_units(text, appositives=True, intros=True):
    """Units for requirement labelling, each an exact slice with its parent sentence:
    - a sentence with 2 or more inline list markers "(a) ... (b) ..." is cut before each marker
      (the lead-in before the first marker is its own unit);
    - otherwise, a sentence whose clauses (split_clauses) include 2 or more clauses with their own
      modal cue (shall, must, may, will, required, ...) is cut into those clauses; a clause without a
      cue stays attached to the clause before it (or the one after, at the start);
    - every other sentence is one unit."""
    units = []
    # requirement units keep the old bare-"and" cuts: the noun-join rule (2026-12-18) was made for facts and
    # has not been scored on the requirements pool
    clauses = split_clauses(text, appositives, intros, noun_joins=False)
    by_sentence = {}
    for c in clauses:
        by_sentence.setdefault(c["sentence_id"], []).append(c)
    for sid, (s0, s1) in enumerate(split_sentences(text), 1):
        sentence = text[s0:s1]
        pieces = []
        marks = [m.start() for m in INLINE_ITEM.finditer(sentence)]
        if len(marks) >= 2:
            cuts = sorted({0, len(sentence)} | set(marks))
            pieces = [(s0 + a, s0 + b) for a, b in zip(cuts, cuts[1:])]
        else:
            cs = by_sentence.get(sid, [])
            if sum(bool(MODAL_CUE.search(c["text"])) for c in cs) >= 2:
                groups = []
                for c in cs:
                    if MODAL_CUE.search(c["text"]) or not groups:
                        groups.append([c["start"], c["end"], bool(MODAL_CUE.search(c["text"]))])
                    else:
                        groups[-1][1] = c["end"]
                if len(groups) > 1 and not groups[0][2]:        # a cue-less start joins the next group
                    groups[1][0] = groups[0][0]
                    groups.pop(0)
                pieces = [(a, b) for a, b, _ in groups]
        if not pieces:
            pieces = [(s0, s1)]
        pieces = [q for a, b in pieces for q in split_coordinated(text, a, b)]
        for a, b in pieces:
            piece = text[a:b]
            lead = len(piece) - len(piece.lstrip(STRIP))
            core = piece.strip(STRIP)
            if not core:
                continue
            units.append({"start": a + lead, "end": a + lead + len(core), "text": core, "sentence": sentence,
                          "sentence_id": sid, "sentence_start": s0, "sentence_end": s1})
    return units


def chunk_text(text, size, overlap, whole=False, mode="words", sentences_per_chunk=0, sentence_overlap=0):
    if whole:
        return [{"id": 1, "text": text.strip(), "words": len(word_spans(text))}]
    if mode == "sentences":
        return chunk_sentences(text, size, sentences_per_chunk, sentence_overlap)
    return chunk_words(text, size, overlap)
