"""One comparison table from several eval runs (their report.json files)."""
import json
from pathlib import Path

GROUPS = ["dev", "heldout", "ALL"]
METRICS = [("found", None), ("trapped", None), ("useful", "useful_rate"), ("grounded", "grounded_rate"),
           ("valid", "schema_validity"), ("calls", "calls"), ("s/chunk", "sec_per_chunk")]
# round 3: totals per run; "seconds" is total model seconds, from the original log for replays
METRICS_R3 = [("found", None), ("trapped", None), ("useful", "useful_rate"), ("produced", None),
              ("calls", None), ("seconds", None)]


def load(run_dir):
    return json.loads((Path(run_dir) / "report.json").read_text(encoding="utf-8"))


def group_rows(report):
    rows = {s["page"]: s for s in report.get("subtotals", [])}
    rows["ALL"] = report["overall"]
    return rows


def cell(row, metric, key, no_model=False):
    if row is None:
        return "-"
    t = row["total"]
    if metric == "found":
        return f'{t["found"] / t["runs"]:g}/{t["gold"] / t["runs"]:g} ({row["recall"]})'
    if metric in ("trapped", "produced"):
        return f'{t[metric] / t["runs"]:g}'
    if metric == "calls" and key is None:
        return "0 (no model)" if no_model else f'{t["calls"] / t["runs"]:g}'
    if metric == "seconds":
        return "0" if no_model else f'{t["seconds"] / t["runs"]:.1f}'
    value = row.get(key)
    return "-" if value is None else str(value)


def by_scorer_markdown(runs, scorers=("new", "new-1to1")):
    """found per group under each scorer, from the side-by-side numbers in report.json."""
    head = ["run", "setup"] + [f"{g} found ({s})" for g in GROUPS for s in scorers]
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for label, setup, run_dir in runs:
        rows = group_rows(load(run_dir))
        cells = []
        for g in GROUPS:
            for s in scorers:
                row = rows.get(g)
                v = (row or {}).get("by_scorer", {}).get(s)
                runs_n = row["total"]["runs"] if row else 1
                cells.append(f'{v["found"] / runs_n:g}/{v["gold"] / runs_n:g}' if v else "-")
        out.append("| " + " | ".join([label, setup] + cells) + " |")
    out += ["", "Runs: " + "; ".join(f"{label} = `{Path(d).as_posix()}`" for label, _, d in runs)]
    return "\n".join(out) + "\n"


def comparison_markdown(runs, metrics=METRICS):
    """runs: [(label, setup text, run_dir)]."""
    head = ["run", "setup"] + [f"{g} {m}" for g in GROUPS for m, _ in metrics]
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for label, setup, run_dir in runs:
        report = load(run_dir)
        rows = group_rows(report)
        no_model = bool(report.get("settings", {}).get("baseline"))
        cells = [cell(rows.get(g), m, k, no_model) for g in GROUPS for m, k in metrics]
        out.append("| " + " | ".join([label, setup] + cells) + " |")
    out += ["", "Runs: " + "; ".join(f"{label} = `{Path(d).as_posix()}`" for label, _, d in runs)]
    return "\n".join(out) + "\n"
