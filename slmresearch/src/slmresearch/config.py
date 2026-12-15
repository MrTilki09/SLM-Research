"""Loads config.yaml. The folder holding it is the project root."""
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: str
    host: str = "http://127.0.0.1:1234/v1"
    temperature: float = 0
    chunk_size: int = Field(250, gt=0)
    chunk_overlap: int = Field(30, ge=0)
    chunk_mode: Literal["words", "sentences"] = "words"
    sentences_per_chunk: int = Field(0, ge=0)   # sentences mode: 0 = pack up to chunk_size words
    sentence_overlap: int = Field(0, ge=0)      # sentences mode: sentences repeated from the previous chunk
    votes: int = Field(1, ge=1)
    workers: int = Field(8, ge=1)  # model calls at once (match LM Studio PARALLEL; 8 measured best); 1 = one at a time
    match_threshold: float = Field(0.6, ge=0, le=1)
    dedupe_claim_threshold: float = Field(0.8, ge=0, le=1)
    no_chunking: bool = False  # only set from the command line
    use_inferred_in_related: bool = False  # Stage 2 vault: inferred entities may make Related links
    clause_appositives: bool = True        # split_clauses keeps ", the X Y," with the clause it renames
    clause_intros: bool = False            # split_clauses keeps "In 1827," with the clause after it
    label_unit: Literal["clauses", "sentences", "hybrid"] = "clauses"  # label jobs: one call per clause / sentence /
    # hybrid requirement unit (chunker.requirement_units)
    requirements_vault: bool = False       # requirements: also write one vault note per requirement (~30 s per 30 pages); default matrix only
    prelabel_strong: bool = True           # requirements: shall/must units labelled by code, no model call (dev: same scores)
    req_classifier: bool = True            # requirements: also keep units the trained classifier is sure of (models/req-classifier.json; Stage 12 C2or, +1.8 F1 points in CV)
    category_model: bool = True            # requirements: J5 category by the model (+1 call each; beats the code rule on dev and fresh); False = code rule
    write_claims: bool = False             # label_clauses: write a standalone claim for each kept fragment
    vault_dir: str = "vault"               # project vault folder (relative to config.yaml), used by Stage 2 and `run`
    html_extractor: Literal["main", "basic"] = "main"  # main = trafilatura main text; basic = round-1 reader
    root: Path = Path(".")

    @property
    def pages(self):
        return self.root / "data" / "pages"

    @property
    def gold(self):
        return self.root / "data" / "gold"

    @property
    def jobs(self):
        return self.root / "jobs"

    @property
    def runs(self):
        return self.root / "runs"

    @property
    def inbox(self):
        return self.root / "vault" / "inbox"


def load_config(path="config.yaml", **overrides):
    path = Path(path).resolve()
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    data.update({k: v for k, v in overrides.items() if v is not None})
    return Config(**data, root=path.parent)
