"""Document file -> plain text. Each format has one reader function here, the only place
that knows about its library, so it can be swapped:

  .txt / .md   read as is
  .html / .htm html_to_text(): main text via trafilatura (menus, footers, reference lists and
               other page furniture removed); falls back to html_to_text_basic() (BeautifulSoup,
               the round-1 reader) when trafilatura finds nothing. extractor="basic" forces it.
  .pdf         pdf_to_text(): pypdf text per page; a word split by a hyphen at a line end
               is joined again.

List structure (Stage 20, idea from check5): trafilatura already writes each <li> as a "- " line;
the basic reader now does the same (nested items too, each on its own line), and in PDFs a bullet
glyph at a line start (Symbol / Wingdings private-use bullets, hollow bullets, arrows, ticks) becomes
"•", so the list rules see the items. KEEP_LISTS = False restores the old readers.
"""
import re
from pathlib import Path

from bs4 import BeautifulSoup

HTML_SUFFIXES = {".html", ".htm"}
TEXT_SUFFIXES = {".txt", ".md", ".text"}
PDF_SUFFIXES = {".pdf"}
SUFFIXES = HTML_SUFFIXES | TEXT_SUFFIXES | PDF_SUFFIXES
DROP_TAGS = ["head", "title", "script", "style", "noscript", "nav", "header", "footer", "aside", "form"]
BLOCK_TAGS = ["p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "br",
              "section", "article", "blockquote", "pre"]


KEEP_LISTS = True
# line-start bullet glyphs pypdf passes through: private-use Symbol/Wingdings bullets (U+F000-F0FF),
# hollow / square bullets, arrows and ticks. "▪", "•", "●" are already list marks.
PDF_BULLET = re.compile("(?m)^([ \t]*)[\uf000-\uf0ff\u25e6\u25cb\u25a0\u25c6\u25c7\u27a2\u27a4\u25ba\u25b8\u2023\u2043\u2713\u2714\u2751\u2752]+[ \t]*(?=\\S)")


NESTED_ITEM = re.compile(r"^([ \t]{2,})[-•●▪] ")    # an indented list mark (nested <li>)


def html_title(html):
    soup = BeautifulSoup(html, "html.parser")
    return soup.title.get_text(strip=True) if soup.title else ""


def html_to_text_basic(html):
    """Returns (title, text). Block elements become paragraphs. Keeps everything that is not
    script/style/nav/header/footer/aside/form, so site menus and references get through."""
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(strip=True) if soup.title else ""
    for tag in soup(DROP_TAGS):
        tag.decompose()
    if KEEP_LISTS:
        for li in soup.find_all("li"):
            depth = len(li.find_parents("li"))
            li.insert(0, "  " * depth + "- ")
    for tag in soup.find_all(BLOCK_TAGS):
        tag.insert_before("\n\n")
        tag.insert_after("\n\n")
    return title, soup.get_text()


def html_to_text(html, extractor="main"):
    """Returns (title, text). extractor "main": trafilatura main text, one paragraph per block,
    no comments, tables kept (their cells become lines), links and images dropped."""
    if extractor == "basic":
        return html_to_text_basic(html)
    import trafilatura
    text = trafilatura.extract(html, output_format="txt", include_comments=False, include_tables=True,
                               include_links=False, include_images=False, favor_recall=True)
    if not text or not text.strip():
        return html_to_text_basic(html)
    return html_title(html), lines_to_paragraphs(text)


def lines_to_paragraphs(text):
    """trafilatura puts one block per line, but inline markup (<b>, <a>) can also start a new
    line. A line break becomes a paragraph break unless the line has no closing punctuation and
    the next line starts with a lowercase letter or a digit (then it continues the sentence)."""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    out = []
    for line in lines:
        if out and not re.search(r"[.!?:;\"')\]]$", out[-1]) and re.match(r"[a-z0-9]", line):
            out[-1] += " " + line
        else:
            out.append(line)
    return "\n\n".join(out)


HYPHEN_BREAK = re.compile(r"([a-z])-\n([a-z])")
TOC_LINE = re.compile(r"(?:\.{5,}|…{2,})\s*\d*\s*$")  # "L-3 TYPE OF CONTRACT ........ 9", "……………22"


def drop_repeated_lines(pages, min_pages=3):
    """Running headers and footers: a line (digits ignored, so "Page 3 of 9" matches "Page 4 of 9")
    that appears on at least `min_pages` pages and on at least half of them is removed everywhere."""
    if len(pages) < min_pages:
        return pages
    key = lambda l: re.sub(r"\d+", "#", " ".join(l.split()).lower())
    seen = {}
    for p in pages:
        for k in {key(l) for l in p.splitlines() if l.strip()}:
            seen[k] = seen.get(k, 0) + 1
    common = {k for k, n in seen.items() if n >= max(min_pages, len(pages) / 2) and len(k) < 120}
    return ["\n".join(l for l in p.splitlines() if key(l) not in common) for p in pages]


def pdf_to_text(path):
    """Returns (title, text). One paragraph per page at least; inside a page pypdf's line
    breaks are kept (the sentence splitter treats a single line break as a space)."""
    from pypdf import PdfReader
    reader = PdfReader(str(path))
    if reader.is_encrypted:
        reader.decrypt("")  # many "encrypted" PDFs only have an empty user password
    pages = drop_repeated_lines([(page.extract_text() or "") for page in reader.pages])
    text = "\n\n".join(HYPHEN_BREAK.sub(r"\1\2", p) for p in pages)
    if KEEP_LISTS:
        text = PDF_BULLET.sub(r"\1• ", text)
    meta_title = ""
    try:
        meta_title = (reader.metadata.title or "") if reader.metadata else ""
    except Exception:  # broken metadata should not stop the text
        meta_title = ""
    return meta_title.strip(), text


BACK_MATTER = {"references", "bibliography", "works cited", "sources", "citations", "notes",
               "notes and references", "references and notes", "further reading", "external links",
               "see also", "footnotes",
               # a page's own change log ("Updates to this page" on publication pages): dates and
               # "Updated page wording" lines about the page, not statements of its subject
               "updates to this page", "page history", "change history", "revision history",
               "version history", "document history"}
REPEAT_MIN_WORDS = 8    # a paragraph this long seen again on the same page is repeated furniture
BRACKET_ONLY = re.compile(r"^\[[^\]\n]{1,20}\]$")           # "[edit]", "[1]"
TABLE_SEP = re.compile(r"^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?$")
SECTION_NO = re.compile(r"^(\d+(\.\d+)*\.?|[IVX]+\.)\s+")
# inline citation markers: [1], [21], [a], [note 3], [nb 1], [citation needed]
CITE_MARK = re.compile(r"\[(?:\d{1,3}|[a-z]|note \d{1,3}|nb \d{1,3}|citation needed)\]", re.IGNORECASE)


def table_row(line):
    """'| Opened | 26 July 1820 |' -> 'Opened: 26 July 1820'; a one-cell row -> its text."""
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    cells = [c for c in cells if c]
    if not cells:
        return ""
    return cells[0] if len(cells) == 1 else f"{cells[0]}: {'; '.join(cells[1:])}"


def strip_furniture(text, back_matter_from=0.3, drop_repeated_blocks=False):
    """Page furniture that is never a stated fact, by general rules (no site names):
    - a line that is only a short bracketed marker ("[edit]") is removed;
    - inline citation markers ([12], [a], [citation needed]) are removed, so the full stop
      before them ends the sentence again;
    - markdown table separator lines are removed, table rows become "label: value";
    - a heading line naming back matter (References, Bibliography, See also, External links, ...;
      optionally numbered, optional trailing colon) that starts after `back_matter_from` of the
      text cuts the text there (the rest is citations, links and appendices);
    - with `drop_repeated_blocks` (web pages only): a block of two or more consecutive paragraphs
      that already appeared together on the page is removed, e.g. the "Request an accessible
      format" box a publication page prints once per attachment. One repeated paragraph on its
      own is kept: contracts and regulations legitimately repeat a clause."""
    if drop_repeated_blocks:
        text = remove_repeated_blocks(text)
    out, pos, total = [], 0, max(1, len(text))
    for line in text.split("\n"):
        here = pos / total
        pos += len(line) + 1
        s = line.strip()
        key = SECTION_NO.sub("", s).rstrip(":").strip().lower()
        if key in BACK_MATTER and here >= back_matter_from:
            break
        if BRACKET_ONLY.match(s) or TABLE_SEP.match(s) or TOC_LINE.search(s):
            continue
        line = CITE_MARK.sub("", line)
        s = line.strip()
        if s.startswith("|") and s.endswith("|") and s.count("|") >= 2:
            line = table_row(s)
        out.append(line)
    return "\n".join(out)


def remove_repeated_blocks(text):
    """Drops every later copy of a run of >= 2 consecutive paragraphs (blank lines ignored) that
    appeared earlier as the same run, when at least one of them has REPEAT_MIN_WORDS words.
    List items never count, so repeated short list lines (dates, "Yes") stay."""
    lines = text.split("\n")
    norm = lambda s: " ".join(s.split()).lower()
    paras = [i for i, l in enumerate(lines) if l.strip()]
    keys = [norm(lines[i]) for i in paras]
    listy = [bool(re.match(r"\s*([-•●▪*]|\d+[.)])\s", lines[i])) for i in paras]
    first = {}
    repeat = []
    for k in keys:
        repeat.append(k in first)
        first.setdefault(k, True)
    drop = set()
    j = 0
    while j < len(paras):
        if not repeat[j] or listy[j]:
            j += 1
            continue
        end = j
        while end + 1 < len(paras) and repeat[end + 1] and not listy[end + 1]:
            end += 1
        run = range(j, end + 1)
        # a block = different paragraphs that also stood together earlier (the same pair of
        # neighbours before this run), not one paragraph printed several times in a row
        pairs_before = {(keys[i], keys[i + 1]) for i in range(j - 1)}
        block = len({keys[r] for r in run}) >= 2 and any(
            (keys[r], keys[r + 1]) in pairs_before for r in range(j, end))
        if block and any(len(keys[r].split()) >= REPEAT_MIN_WORDS for r in run):
            drop.update(paras[r] for r in run)
        j = end + 1
    return "\n".join(l for i, l in enumerate(lines) if i not in drop)


def tidy(text):
    """Collapse spaces inside lines and keep paragraphs as blank-line separated blocks. A nested
    list item keeps its indent (two spaces per level) in front of its "- " / "•" mark."""
    def one(line):
        nest = NESTED_ITEM.match(line) if KEEP_LISTS else None
        body = re.sub(r"[ \t\xa0]+", " ", line).strip()
        return " " * (2 * max(1, len(nest.group(1).expandtabs(2)) // 2)) + body if nest and body else body
    lines = [one(line) for line in text.splitlines()]
    text = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def clean_page(path, extractor="main"):
    """Returns {"source", "title", "text"} for a saved document."""
    path = Path(path)
    suffix = path.suffix.lower()
    title = ""
    if suffix in PDF_SUFFIXES:
        title, raw = pdf_to_text(path)
    else:
        raw = path.read_text(encoding="utf-8", errors="replace")
        if suffix in HTML_SUFFIXES:
            title, raw = html_to_text(raw, extractor)
    if extractor != "basic":
        raw = strip_furniture(raw, drop_repeated_blocks=suffix in HTML_SUFFIXES)
    return {"source": path.name, "title": title or path.name, "text": tidy(raw)}
