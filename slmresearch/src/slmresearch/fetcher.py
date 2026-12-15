"""Links as input: fetch a web page or PDF the user typed, save it, and hand the saved file to the usual reader.

Only the URLs the user gives are fetched (no link inside a page is followed). http/https only. A host that is
localhost or resolves to a private / loopback / link-local / reserved address is refused, also after each
redirect. The body is capped at 20 MB, the timeout is 30 s. Each fetch is saved under
`data/fetched/<date>/` as `<name>.html` or `<name>.pdf` with a `<name>.json` next to it (URL, final URL, fetch
time, HTTP status, content type, bytes), so a run can be repeated from the saved copy.

The saved HTML goes through `cleaner.clean_page` (trafilatura main text, list markers kept) and the saved PDF
through the pypdf reader, exactly like a file on disk. Fetching itself uses the standard library (urllib), so
the private-address check can run on every redirect hop.
"""
import datetime as dt
import ipaddress
import json
import re
import socket
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

TIMEOUT = 30
MAX_BYTES = 20 * 1024 * 1024
MIN_WORDS = 40          # fewer words after cleaning: the page probably builds its text with JavaScript
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) slmresearch-requirements-finder/1.0"
HTML_TYPES = ("text/html", "application/xhtml+xml")
TEXT_TYPES = ("text/plain", "text/markdown")
PDF_TYPES = ("application/pdf", "application/x-pdf")
# words of the usual bot-check / challenge pages (Cloudflare, Akamai, reCAPTCHA, ...): the page is not the document
BOT_CHECK = re.compile(r"just a moment\.\.\.|checking your browser|cf-chl-|challenge-platform|captcha|"
                       r"confirm (?:that )?you are (?:a )?human|are you a robot|verify you are human|"
                       r"access denied|request unsuccessful\. incapsula|pardon our interruption", re.IGNORECASE)


class FetchError(Exception):
    """A link that could not be used; the message says why, in plain words."""


def is_url(text):
    return bool(re.match(r"(?i)^https?://\S+$", str(text).strip()))


def check_host(url):
    """Raise FetchError unless the URL is http(s) to a public address."""
    u = urlparse(url)
    if u.scheme.lower() not in ("http", "https"):
        raise FetchError("only http:// and https:// links can be fetched")
    host = (u.hostname or "").strip(".").lower()
    if not host:
        raise FetchError("the link has no host name")
    if host == "localhost" or host.endswith(".localhost") or host.endswith(".local"):
        raise FetchError("links to this computer or the local network are not fetched")
    for attempt in range(3):        # name lookups on this machine fail now and then: retry twice, 1 s apart
        try:
            infos = socket.getaddrinfo(host, u.port or (443 if u.scheme.lower() == "https" else 80),
                                       proto=socket.IPPROTO_TCP)
            break
        except socket.gaierror as e:
            if attempt == 2:
                raise FetchError(f"download failed: the host name {host!r} was not found ({e.strerror or e})")
            time.sleep(1)
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        if (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast
                or ip.is_unspecified or getattr(ip, "is_site_local", False)):
            raise FetchError("links to this computer or the local network are not fetched")


class _CheckedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_host(newurl)       # a public page must not redirect us into the local network
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _opener():
    """A fresh opener per fetch: redirects checked, cookies kept for this one fetch only (some sites set a
    cookie and redirect back to the same page; without it they loop)."""
    import http.cookiejar
    return urllib.request.build_opener(_CheckedRedirect, urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def download(url, timeout=TIMEOUT, max_bytes=MAX_BYTES):
    """GET the URL. Returns (final_url, status, content_type, body bytes). Raises FetchError."""
    check_host(url)
    for attempt in range(2):        # one retry when the lookup inside urllib fails (same flaky DNS)
        try:
            return _get(url, timeout, max_bytes)
        except FetchError as e:
            if attempt == 1 or "name resolution" not in str(e).lower() and "getaddrinfo" not in str(e).lower():
                raise
            time.sleep(1)


def _get(url, timeout, max_bytes):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                               "Accept": "text/html,application/xhtml+xml,application/pdf;q=0.9,*/*;q=0.5"})
    try:
        with _opener().open(req, timeout=timeout) as resp:
            body = resp.read(max_bytes + 1)
            return resp.geturl(), resp.status, resp.headers.get_content_type(), body
    except urllib.error.HTTPError as e:
        try:
            body = e.read(200_000)
        except Exception:
            body = b""
        if e.code in (401, 403, 429, 503) and BOT_CHECK.search(body.decode("utf-8", "replace")):
            raise FetchError(f"blocked by a bot check (HTTP {e.code}); open the page in a browser and save it as a file")
        reason = str(e.reason).splitlines()[0] if e.reason else ""
        raise FetchError(f"download failed: HTTP {e.code} {reason}".rstrip())
    except FetchError:
        raise
    except urllib.error.URLError as e:
        if isinstance(e.reason, FetchError):
            raise e.reason
        raise FetchError(f"download failed: {e.reason}")
    except (TimeoutError, socket.timeout):
        raise FetchError(f"download failed: no answer within {timeout} s")
    except OSError as e:
        raise FetchError(f"download failed: {e}")


def name_for(url):
    u = urlparse(url)
    tail = re.sub(r"[^\w.-]+", "-", (u.netloc + u.path).strip("/"))[-90:].strip("-.") or "page"
    return re.sub(r"\.(?:html?|pdf|aspx?|php)$", "", tail, flags=re.IGNORECASE)


def fetch(url, folder, fetch_fn=download, now=None):
    """Fetch one link and save it. Returns {"url", "final_url", "path", "kind", "fetched_at", "content_type",
    "status", "bytes", "saved_as"}. Raises FetchError with a plain reason (download failed, bot check, wrong
    content type, too large)."""
    url = url.strip()
    if not is_url(url):
        raise FetchError("not an http:// or https:// link")
    now = now or dt.datetime.now()
    final_url, status, ctype, body = fetch_fn(url)
    if len(body) > MAX_BYTES:
        raise FetchError("download failed: larger than 20 MB")
    if not body.strip():
        raise FetchError("download failed: the server sent an empty page")
    if body[:5] == b"%PDF-" or ctype in PDF_TYPES:
        if body[:5] != b"%PDF-":
            raise FetchError("wrong content type: says PDF but the data is not a PDF")
        kind = "pdf"
    elif ctype in HTML_TYPES or ctype in TEXT_TYPES or (not ctype and body.lstrip()[:1] == b"<"):
        kind = "txt" if ctype in TEXT_TYPES else "html"
        text = body.decode("utf-8", "replace")
        if BOT_CHECK.search(text[:20000]) and len(re.sub(r"<[^>]+>", " ", text).split()) < 400:
            raise FetchError("blocked by a bot check; open the page in a browser and save it as a file")
    else:
        raise FetchError(f"wrong content type: {ctype or 'unknown'} (only web pages, plain text and PDFs)")
    folder = Path(folder) / f"{now:%Y-%m-%d}"
    folder.mkdir(parents=True, exist_ok=True)
    stem = f"{now:%H%M%S}-{name_for(final_url or url)}"
    path = folder / f"{stem}.{kind}"
    path.write_bytes(body)
    meta = {"url": url, "final_url": final_url, "fetched_at": now.isoformat(timespec="seconds"),
            "status": status, "content_type": ctype, "bytes": len(body), "saved_as": path.name}
    (folder / f"{stem}.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    return {**meta, "path": path, "kind": kind}


def thin_text_reason(words):
    """A fetched page whose cleaned text is too short to be the document."""
    if words < MIN_WORDS:
        return (f"almost no text on the page ({words} words); it probably needs JavaScript to show its "
                f"content. Open it in a browser and save the page or print it to PDF, then give the file")
    return None
