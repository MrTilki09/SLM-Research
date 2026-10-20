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
    match_threshold: float = Field(0.6, ge=0, le=1)
    dedupe_claim_threshold: float = Field(0.8, ge=0, le=1)
    no_chunking: bool = False  # only set from the command line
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
