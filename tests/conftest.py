"""Fixture dùng chung cho mọi test."""
import json
from pathlib import Path

import pytest

from study_assistant import config
from study_assistant.storage import db

FIXTURES = Path(__file__).parent / "fixtures"
HAS_E5 = (config.EMBEDDING_DIR / "tokenizer.json").exists()
HAS_LLM = config.LLM_PATH.exists()


@pytest.fixture
def conn():
    c = db.connect(":memory:")
    yield c
    c.close()


@pytest.fixture
def sample_pdf() -> Path:
    return FIXTURES / "vi_sample.pdf"


@pytest.fixture
def bio_pdf() -> Path:
    return FIXTURES / "vi_bio.pdf"


def load_benchmark() -> list[dict]:
    lines = (FIXTURES / "mini_benchmark.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]
