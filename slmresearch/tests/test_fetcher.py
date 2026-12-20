"""Link input (fetcher.py + runner): no network; the download step is replaced by a fake."""
import json
import socket

import pytest

from slmresearch import fetcher
from slmresearch.fetcher import FetchError, fetch

PAGE = ("<html><head><title>Rules</title></head><body><main><h1>Supplier rules</h1>"
        + "".join(f"<p>The Supplier shall keep record number {i} for six years and shall show it on request.</p>"
                  for i in range(12))
        + "<ul><li>The Supplier must not share passwords.</li><li>The Supplier may appoint a deputy.</li></ul>"
        "</main></body></html>").encode()


def fake(ctype, body, final=None):
    return lambda url: (final or url, 200, ctype, body)


def test_fetch_saves_html_with_metadata(tmp_path):
    got = fetch("https://example.org/rules.html", tmp_path, fake("text/html", PAGE))
    assert got["kind"] == "html" and got["path"].exists() and got["path"].suffix == ".html"
    meta = json.loads(got["path"].with_suffix(".json").read_text(encoding="utf-8"))
    assert meta["url"] == "https://example.org/rules.html" and meta["content_type"] == "text/html"
    assert meta["bytes"] == len(PAGE) and "fetched_at" in meta and got["path"].parent.parent == tmp_path


def test_fetch_detects_pdf_by_bytes(tmp_path):
    got = fetch("https://example.org/doc", tmp_path, fake("application/octet-stream", b"%PDF-1.7 rest"))
    assert got["kind"] == "pdf" and got["path"].suffix == ".pdf"


@pytest.mark.parametrize("ctype,body,reason", [
    ("image/png", b"\x89PNG....", "wrong content type"),
    ("application/pdf", b"<html>not a pdf</html>", "not a PDF"),
    ("text/html", b"<html><title>Just a moment...</title><div id=cf-chl-widget></div></html>", "bot check"),
    ("text/html", b"   ", "empty page"),
])
def test_fetch_refuses_with_reason(tmp_path, ctype, body, reason):
    with pytest.raises(FetchError, match=reason):
        fetch("https://example.org/x", tmp_path, fake(ctype, body))


@pytest.mark.parametrize("url", ["ftp://example.org/a", "file:///C:/secret.txt", "http://localhost:8766/",
                                 "http://127.0.0.1/", "http://192.168.1.10/admin", "http://[::1]/", "http://printer.local/"])
def test_private_and_non_http_links_refused(url):
    with pytest.raises(FetchError):
        fetcher.check_host(url)


def test_public_host_allowed(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("93.184.216.34", 443))])
    fetcher.check_host("https://example.org/page")      # no exception
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("10.0.0.5", 443))])
    with pytest.raises(FetchError, match="local network"):
        fetcher.check_host("https://intranet.example.org/")    # public name, private address


def test_thin_text_reason():
    assert fetcher.thin_text_reason(5) and "JavaScript" in fetcher.thin_text_reason(5)
    assert fetcher.thin_text_reason(400) is None


def test_run_with_links_offline(tmp_path, monkeypatch):
    """`run` with a good link, a bad link and a thin page: rows carry source_url, failures say why."""
    import importlib.util
    from pathlib import Path
    from slmresearch import runner
    spec = importlib.util.spec_from_file_location("treq", Path(__file__).with_name("test_requirements.py"))
    treq = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(treq)            # same project fixture and regex client as the file run test
    pages = {"https://example.org/rules": ("text/html", PAGE),
             "https://example.org/app": ("text/html", b"<html><body><div id=root>Loading</div></body></html>")}

    def fake_fetch(url, folder, fetch_fn=None, now=None):
        if url not in pages:
            raise FetchError("download failed: HTTP 404 Not Found")
        return fetcher.fetch(url, folder, fake(*pages[url]))
    monkeypatch.setattr(runner, "fetch", fake_fetch)
    cfg = treq.req_project(tmp_path)
    report = runner.run_documents(["https://example.org/rules", "https://example.org/missing", "https://example.org/app"],
                                  str(cfg), "requirements", client=treq.RegexFake(), progress=None, classifier=False)
    docs = {d["source_url"]: d for d in report["documents"]}
    assert docs["https://example.org/rules"]["error"] is None and docs["https://example.org/rules"]["words"] > 100
    assert "HTTP 404" in docs["https://example.org/missing"]["error"]
    assert "JavaScript" in docs["https://example.org/app"]["error"]
    import csv
    rows = list(csv.DictReader(open(report["requirements_csv"], encoding="utf-8-sig")))
    assert rows and all(r["source_url"] == "https://example.org/rules" for r in rows)
    assert list((tmp_path / "data" / "fetched").glob("*/*.json"))
