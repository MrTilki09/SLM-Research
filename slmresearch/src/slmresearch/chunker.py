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


def _is_abbreviation(text, dot):
    """True when the '.' at index `dot` ends an abbreviation or a single-letter initial."""
    if text[dot] != ".":
        return False
    m = re.search(r"(\S+)$", text[:dot])
    if not m:
        return False
    word = m.group(1).lstrip(OPENERS).lower()
    return word in ABBREVIATIONS or (len(word) == 1 and word.isalpha())


def split_sentences(text):
    """[(start, end)] character spans of sentences, whitespace trimmed. A sentence ends at
    . ! ? (plus any closing quotes) followed by whitespace and a capital letter or an opening
    quote, unless the word is a known abbreviation or a single initial; a blank line also
    ends one. A '.' with no space after it (1.2-metre, 3.20) never ends a sentence."""
    cuts = {m.end() for m in BOUNDARY.finditer(text) if not _is_abbreviation(text, m.start())}
    cuts |= {m.start() for m in PARAGRAPH.finditer(text)}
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
# a cut after "," or ";" (but not a comma between two digits, as in 1,840), or a cut just
# before a connector word (the word starts the next clause)
CLAUSE_CUT = re.compile(r"(?<!\d),|,(?!\d)|;|\b(?=(?:" + "|".join(CONNECTORS) + r")\b)", re.IGNORECASE)
STRIP = " \t\r\n,;"


def split_clauses(text):
    """[{"start", "end", "text", "sentence", "sentence_id", "sentence_start", "sentence_end"}].
    Each sentence (split_sentences) is cut at "," and ";" (not inside numbers like 1,840) and
    just before the words and / but / which / who / though / while / because / after / before.
    Each piece is trimmed of spaces, commas and semicolons at its ends; pieces shorter than
    2 words are dropped (they stay only inside the parent sentence). Every clause, and every
    parent sentence, is an exact slice of `text`."""
    clauses = []
    for sid, (s0, s1) in enumerate(split_sentences(text), 1):
        sentence = text[s0:s1]
        cuts = sorted({0, len(sentence)} | {m.end() if m.group() in ",;" else m.start()
                                             for m in CLAUSE_CUT.finditer(sentence)})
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


def chunk_text(text, size, overlap, whole=False, mode="words", sentences_per_chunk=0, sentence_overlap=0):
    if whole:
        return [{"id": 1, "text": text.strip(), "words": len(word_spans(text))}]
    if mode == "sentences":
        return chunk_sentences(text, size, sentences_per_chunk, sentence_overlap)
    return chunk_words(text, size, overlap)
