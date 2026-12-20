"""Builds data/requirements/pages/*.txt from data/requirements/raw/ with the project cleaner.
The excerpt rules were fixed before any model was run on these documents (see GUIDELINES.md):
- documents of 2,000 words or fewer are used whole;
- the two long tenders: whole paragraphs from a fixed start until the excerpt reaches 1,800 words
  (DOE: start at the body's first section, the first "L-1" heading line (the cleaner already removed the table-of-contents line for L-1, which has dot leaders; the TOC lines without leaders above it are cut);
   Tompkins: start at the top);
- the three GDPR articles are joined in article order, each under a line "Article <n>".
Run: python data/requirements/make_pages.py [page prefixes, e.g. 09 10]   (from slmresearch/)
Give prefixes to build only those pages: rebuilding old pages with a newer cleaner could move text under existing gold."""
import re
from pathlib import Path

from slmresearch.cleaner import clean_page, tidy

HERE = Path(__file__).resolve().parent
RAW, PAGES = HERE / "raw", HERE / "pages"
LIMIT = 1800

DOCS = [  # (page file, split, raw source(s), start marker or None)
    ("01-tender-tompkins.txt", "dev", ["tender-tompkins-ifb.pdf"], None),
    ("02-contract-commonpaper-nda.txt", "dev", ["contract-commonpaper-mnda.pdf"], None),
    ("03-policy-wittenberg.txt", "dev", ["policy-wittenberg-aup.html"], None),
    ("05-tender-doe-section-l.txt", "heldout", ["tender-doe-section-l.pdf"], ("L-1", 1)),
    ("06-contract-bonterms-nda.txt", "heldout", ["contract-bonterms-mnda.html"], None),
    ("07-policy-georgetown.txt", "heldout", ["policy-georgetown-aup.html"], None),
    ("08-regulation-gdpr.txt", "heldout", ["regulation-gdpr-art28.html", "regulation-gdpr-art32.html",
                                           "regulation-gdpr-art33.html"], None),
    # final-check set (added 2026-12-04 after the dev work; same excerpt rules; raw files in raw_final/)
    ("09-tender-loudoun.txt", "final", ["../raw_final/tender-loudoun-ifb.pdf"], None),
    ("10-contract-commonpaper-csa.txt", "final", ["../raw_final/contract-commonpaper-csa.html"], None),
    ("11-policy-uchicago.txt", "final", ["../raw_final/policy-uchicago-aup.html"], None),
    ("12-regulation-16cfr314.txt", "final", ["../raw_final/regulation-16cfr314-4.html"], None),
    # dev additions (2026-12-04): regulations, so nested regulation lists can be measured on dev
    ("13-regulation-45cfr164-308.txt", "dev", ["../raw_dev2/regulation-45cfr164-308.html"], None),
    ("14-regulation-29cfr1910-38.txt", "dev", ["../raw_dev2/regulation-29cfr1910-38.html"], None),
    # fresh untouched set (2026-12-04): scored once with `reqeval --fresh`
    ("15-tender-sandiego-starlight.txt", "fresh", ["../raw_fresh/tender-sandiego-starlight-rfp.pdf"], None),
    ("16-contract-commonpaper-psa.txt", "fresh", ["../raw_fresh/contract-commonpaper-psa.html"], None),
    ("17-policy-ufl.txt", "fresh", ["../raw_fresh/policy-ufl-aup.html"], None),
    ("18-regulation-29cfr1910-157.txt", "fresh", ["../raw_fresh/regulation-29cfr1910-157.html"], None),
    # next unseen set (raw_next/SOURCES.md), built before any model run on it; one-time check only
    ("19-tender-florencesc.txt", "next", ["../raw_next/tender-florencesc-fleet-maintenance-rfp.pdf"], None),
    ("20-contract-commonpaper-dpa.txt", "next", ["../raw_next/contract-commonpaper-dpa.md"], None),
    ("21-policy-utaustin.txt", "next", ["../raw_next/policy-utaustin-aup.html"], None),
    ("22-regulation-40cfr112-7.txt", "next", ["../raw_next/regulation-40cfr112-7.xml"], None),
    ("23-messy-chinohills-janitorial.txt", "next", ["../raw_next/messy-chinohills-janitorial-rfp.pdf"], None),
    ("24-policy-ucberkeley-mssnd.txt", "next", ["../raw_next/policy-ucberkeley-mssnd.html"], None),
    # check set (Stage 11 step 4, raw_check/SOURCES.md): built before any model run on it; one-time check only.
    # The EU SCC page starts with the Commission decision; the excerpt starts at the clauses ("SECTION I").
    ("25-tender-mdh-telehealth.txt", "check", ["../raw_check/tender-mdh-rural-telehealth-assessment.pdf"], None),
    ("26-contract-eu-scc.txt", "check", ["../raw_check/contract-eucommission-scc-controller-processor.html"], ("SECTION I", 1)),
    ("27-policy-uts.txt", "check", ["../raw_check/policy-uts-acceptable-use-it.html"], None),
    ("28-regulation-42cfr482-13.txt", "check", ["../raw_check/regulation-42cfr482-13.xml"], None),
    # check2 set (Stage 13 step 5, raw_check2/SOURCES.md): built before any model run on it; one-time check only.
    ("29-tender-kempsey-hub.txt", "check2", ["../raw_check2/tender-kempseypc-it-youth-hub.pdf"], None),
    ("30-contract-anu-po.txt", "check2", ["../raw_check2/contract-anu-terms-purchase-goods-services.pdf"], None),
    ("31-policy-unimelb-rdm.txt", "check2", ["../raw_check2/policy-unimelb-research-data-management.html"], None),
    ("32-regulation-49cfr395-8.txt", "check2", ["../raw_check2/regulation-49cfr395-8.xml"], None),
    # check3 set (Stage 15, raw_check3/SOURCES.md): built before any model run on it; one-time check only.
    ("33-tender-erie-vaccination.txt", "check3", ["../raw_check3/tender-eriecounty-vaccination-education-study.pdf"], None),
    ("34-contract-umass-po.txt", "check3", ["../raw_check3/contract-umass-purchase-order-terms.pdf"], None),
    ("35-policy-nottingham-infosec.txt", "check3", ["../raw_check3/policy-nottingham-information-security.pdf"], None),
    ("36-regulation-34cfr99-31.txt", "check3", ["../raw_check3/regulation-34cfr99-31.xml"], None),
    # pool2 (Stage 16, raw_pool2/SOURCES.md): patterns the pool had none of (nested (a)(1)(i) lists, a roles /
    # RACI table, a "should"-worded solicitation); text excerpts saved from public-domain / OGL web pages
    ("37-regulation-29cfr1910-1030d.txt", "pool2", ["../raw_pool2/regulation-29cfr1910-1030d.txt"], None),
    ("38-roles-govuk-data-ownership.txt", "pool2", ["../raw_pool2/roles-govuk-data-ownership-model.txt"], None),
    ("39-tender-nsf25-518-spse.txt", "pool2", ["../raw_pool2/tender-nsf25-518-spse.txt"], None),
    # pool3 (Stage 18, raw_pool3/SOURCES.md): a title-block form (labelled fields, dates on their own lines)
    ("40-titleblock-findatender-nnc.txt", "pool3", ["../raw_pool3/titleblock-findatender-nnc-void-cleaning.txt"], None),
    # pool4 (Stage 19, raw_pool4/SOURCES.md): dash lead-in lists and paragraph labels (ideas from check4, decided on the pool)
    ("45-regulation-uksi1999-3242-mhswr.txt", "pool4", ["../raw_pool4/regulation-uksi1999-3242-mhswr.txt"], None),
    ("46-contract-far-52-222-50.txt", "pool4", ["../raw_pool4/contract-far-52-222-50-trafficking.txt"], None),
    # check4 set (Stage 18, raw_check4/SOURCES.md): HTML-only sources, collected after the Stage 18 pool changes; one-time check
    ("41-regulation-uksi2015-102.txt", "check4", ["../raw_check4/regulation-uksi2015-102-reg84-86.txt"], None),
    ("42-policy-govuk-working-at-official.txt", "check4", ["../raw_check4/policy-govuk-gscp-working-at-official.txt"], None),
    ("43-contract-far-52-212-4.txt", "check4", ["../raw_check4/contract-far-52-212-4.txt"], None),
    ("44-tender-findatender-wyca-generators.txt", "check4", ["../raw_check4/tender-findatender-wyca-generators-ups.txt"], None),
    # check5 set (Stage 19, raw_check5/SOURCES.md): HTML-only sources, collected after the Stage 19 pool changes; one-time check
    ("47-regulation-eu2023-988-gpsr.txt", "check5", ["../raw_check5/regulation-eu2023-988-gpsr-art9-11.txt"], None),
    ("48-policy-govuk-civil-service-code.txt", "check5", ["../raw_check5/policy-govuk-civil-service-code.txt"], None),
    ("49-contract-dfars-252-204-7012.txt", "check5", ["../raw_check5/contract-dfars-252-204-7012.txt"], None),
    ("50-tender-findatender-homes-england.txt", "check5", ["../raw_check5/tender-findatender-homes-england-moorfoot.txt"], None),
    # check6 set (Stage 20, raw_check6/SOURCES.md): HTML-only sources with list markers kept; one-time check
    ("51-regulation-21cfr11.txt", "check6", ["../raw_check6/regulation-21cfr11-electronic-records.txt"], None),
    ("52-policy-govuk-supplier-code.txt", "check6", ["../raw_check6/policy-govuk-supplier-code-of-conduct.txt"], None),
    ("53-contract-far-52-203-13.txt", "check6", ["../raw_check6/contract-far-52-203-13-ethics.txt"], None),
    ("54-tender-innovateuk-ai-energy.txt", "check6", ["../raw_check6/tender-innovateuk-ai-energy-efficiency-strand2.txt"], None),
]
# 04-tender-invented.txt (dev) is written by the annotator, not built here.


def excerpt(text, start=None, limit=LIMIT):
    if start:
        marker, nth = start
        hits = [m.start() for m in re.finditer(rf"(?m)^{re.escape(marker)}\b", text)]
        text = text[hits[nth - 1]:] if len(hits) >= nth else text
    if len(text.split()) <= max(2000, limit):
        return text
    out, n = [], 0
    for para in text.split("\n\n"):
        out.append(para)
        n += len(para.split())
        if n >= limit:
            break
    return "\n\n".join(out)


# the "messy" long PDF keeps a bigger excerpt (4,000 words from the top) so its forms, tables and page
# headers/footers stay in; fixed before any model run on it
LIMITS = {"23-messy-chinohills-janitorial.txt": 4000, "37-regulation-29cfr1910-1030d.txt": 2400}


def source_text(path):
    """eCFR XML: text of the elements, one paragraph per <P>/<HD>; Markdown: inline HTML tags removed.
    Everything else: the project cleaner."""
    if path.suffix.lower() == ".xml":
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
        paras = [" ".join(e.get_text(" ").split()) for e in soup.find_all(["hd", "head", "p", "fp", "gpotable"])]
        return "\n\n".join(p for p in paras if p)
    if path.suffix.lower() == ".md":
        return re.sub(r"</?span[^>]*>", "", clean_page(path)["text"])
    return clean_page(path)["text"]


def main(only=()):
    PAGES.mkdir(exist_ok=True)
    for name, split, sources, start in DOCS:
        if only and not name.startswith(tuple(only)):
            continue
        parts = []
        for s in sources:
            text = source_text(RAW / s)
            if s.startswith("regulation-gdpr-art"):
                text = f"Article {re.search(r'art(\d+)', s).group(1)}\n\n" + text
            parts.append(text)
        text = tidy(excerpt("\n\n".join(parts), start, LIMITS.get(name, LIMIT)))
        (PAGES / name).write_text(text, encoding="utf-8")
        print(f"{name:34} {split:8} {len(text.split()):5} words")


if __name__ == "__main__":
    import sys
    main(sys.argv[1:])
