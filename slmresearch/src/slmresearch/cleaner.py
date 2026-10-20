"""Page file -> plain text. HTML goes through html_to_text(), the one place that
knows about the HTML library (BeautifulSoup), so it can be swapped."""
import re
from pathlib import Path

from bs4 import BeautifulSoup

HTML_SUFFIXES = {".html", ".htm"}
DROP_TAGS = ["head", "title", "script", "style", "noscript", "nav", "header", "footer", "aside", "form"]
BLOCK_TAGS = ["p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "br",
              "section", "article", "blockquote", "pre"]


def html_to_text(html):
    """Returns (title, text). Block elements become paragraphs."""
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(strip=True) if soup.title else ""
    for tag in soup(DROP_TAGS):
        tag.decompose()
    for tag in soup.find_all(BLOCK_TAGS):
        tag.insert_before("\n\n")
        tag.insert_after("\n\n")
    return title, soup.get_text()


def tidy(text):
    """Collapse spaces inside lines and keep paragraphs as blank-line separated blocks."""
    lines = [re.sub(r"[ \t\xa0]+", " ", line).strip() for line in text.splitlines()]
    text = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def clean_page(path):
    """Returns {"source", "title", "text"} for a saved page."""
    path = Path(path)
    raw = path.read_text(encoding="utf-8", errors="replace")
    title = ""
    if path.suffix.lower() in HTML_SUFFIXES:
        title, raw = html_to_text(raw)
    return {"source": path.name, "title": title or path.name, "text": tidy(raw)}
