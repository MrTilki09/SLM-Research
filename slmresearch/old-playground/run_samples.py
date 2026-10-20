"""Run every sample page through the real model and print the totals as a table.
Usage: python run_samples.py [model]"""
import sys

import extract

# (label, overrides). The sample pages are ~120 words, so the default 250-word
# chunking gives one chunk; the small-chunk row shows what real splitting does.
MODES = [("no chunking", {"no_chunking": True}),
         ("chunked 250/30", {"no_chunking": False, "chunk_size": 250, "chunk_overlap": 30}),
         ("chunked 60/10", {"no_chunking": False, "chunk_size": 60, "chunk_overlap": 10})]


def main():
    job, client = extract.load_job(), extract.OllamaClient()
    models = client.models()
    if not models:
        sys.exit(f"Ollama is not reachable on {extract.OLLAMA} (is it installed and running?)")
    model = sys.argv[1] if len(sys.argv) > 1 else extract.load_settings(job)["model"] or models[0]
    base = dict(job.meta["defaults"], model=model, temperature=0, votes=1)
    print(f"model: {model}   temperature: 0   votes: 1\n")
    cols = ["page", "mode", "chunks", "produced", "passing", "failing", "found", "missed",
            "recall", "extra", "invented", "bad_out", "seconds"]
    rows = []
    for page in extract.list_pages():
        text, gold = extract.read_page(page), extract.read_gold(page)
        for label, over in MODES:
            res = extract.run_pipeline(text, "", {**base, **over}, job, client, gold)
            t = res["totals"]
            rows.append([page[:28], label, len(res["chunks"]), t["produced"], t["passing"],
                         t["failing"], t.get("found", "-"), t.get("missed", "-"), t.get("recall", "-"),
                         t.get("extra", "-"),
                         sum(not e["in_text"] for e in res["compare"]["extras"]) if gold else "-",
                         sum(not k["parsed_ok"] for c in res["chunks"] for k in c["calls"]),
                         t["seconds"]])
            print(f"  done: {page} / {label} ({t['seconds']} s)", file=sys.stderr)
    widths = [max(len(str(x)) for x in col) for col in zip(cols, *rows)]
    line = lambda r: "  ".join(str(x).ljust(w) for x, w in zip(r, widths))
    print(line(cols))
    print("  ".join("-" * w for w in widths))
    for r in rows:
        print(line(r))


if __name__ == "__main__":
    main()
