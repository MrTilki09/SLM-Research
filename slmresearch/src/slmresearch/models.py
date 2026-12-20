"""Which LM Studio model is loaded, and swapping models with LM Studio's `lms` command line.

Ask's optional final step (jobs/compose_answer) runs GLM 4.7 Flash (about 17 GB). It does not fit next to the
3B with the RAM this machine has free (0.6 GB left with GLM alone), so the step unloads the 3B and loads GLM,
and every page run that needs the 3B puts it back first (restore). Embedding models are never touched.
`run` is the command runner; tests pass a fake, so they never start lms.
"""
import json
import shutil
import subprocess
import time
from pathlib import Path

# how the 3B was loaded before the final step existed (lms ps, 2026-12-18): 8k context, 4 requests at once
DEFAULT_LOAD = ("-c", "8192", "--parallel", "4")


def lms_path():
    return shutil.which("lms") or str(Path.home() / ".lmstudio" / "bin" / "lms.exe")


def run_lms(args, timeout=600):
    p = subprocess.run([lms_path(), *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout)
    if p.returncode != 0:
        raise RuntimeError(f"lms {' '.join(args)} failed: {(p.stderr or p.stdout).strip()[-300:]}")
    return p.stdout


def loaded_llms(run=run_lms):
    """Identifiers of the loaded language models (embedding models left out)."""
    out = run(["ps", "--json"]).strip()
    return [m["identifier"] for m in json.loads(out or "[]") if m.get("type") == "llm"]


def use(model, load_args=(), run=run_lms):
    """Make `model` the only loaded language model: unload the others, load it when it is not loaded.
    -> a short note of what changed, "" when nothing did."""
    have = loaded_llms(run)
    if have == [model]:
        return ""
    t0, notes = time.time(), []
    for other in have:
        if other != model:
            run(["unload", other])
            notes.append(f"unloaded {other}")
    if model not in have:
        run(["load", model, "-y", "--identifier", model, *load_args])
        notes.append(f"loaded {model}")
    return "; ".join(notes) + f" ({time.time() - t0:.0f} s)"


def restore(default, other, load_args=DEFAULT_LOAD, run=run_lms):
    """Before a run on the default model: if `other` (the final-step model) is loaded, swap back to `default`.
    Otherwise change nothing (LM Studio loads the default on demand, as before). -> note or ""."""
    if other in loaded_llms(run):
        return use(default, load_args, run)
    return ""
