"""Shared pytest fixtures isolating DB and uploaded files per test run."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.main import app  # noqa: E402
from config.settings import settings  # noqa: E402
from database.db import db  # noqa: E402
from memory.seed_profile import seed_initial_data  # noqa: E402


@pytest.fixture()
def client(tmp_path: Path):
    original_db = db.db_path
    original_docs = settings.documents_dir
    original_gemini = settings.gemini_api_key
    original_openai = settings.openai_api_key
    original_anthropic = settings.anthropic_api_key
    original_auth_req = settings.auth_required

    test_db = tmp_path / "test_ultron.db"
    test_docs = tmp_path / "docs"
    test_docs.mkdir(parents=True, exist_ok=True)

    db.set_path(test_db)
    settings.documents_dir = test_docs
    settings.gemini_api_key = ""
    settings.openai_api_key = ""
    settings.anthropic_api_key = ""
    settings.auth_required = False

    db.init_schema()
    seed_initial_data()

    with TestClient(app) as tc:
        yield tc

    db.set_path(original_db)
    settings.documents_dir = original_docs
    settings.gemini_api_key = original_gemini
    settings.openai_api_key = original_openai
    settings.anthropic_api_key = original_anthropic
    settings.auth_required = original_auth_req
