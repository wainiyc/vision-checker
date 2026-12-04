from __future__ import annotations

from pathlib import Path

import pytest

from visioncheck.db import Database
from visioncheck.io_loader import load_table
from visioncheck.pipeline import run_check
from visioncheck.repository import Repository
from visioncheck.security import Vault

FIX = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture()
def repo(tmp_path):
    vault = Vault(tmp_path)
    key, _ = vault.create("password123")
    db = Database(tmp_path / "v.db", key)
    yield Repository(db)
    db.close()


def test_check_writes_to_db(tmp_path, repo):
    school_id = repo.add_school("第一中学")
    history_table = load_table(FIX / "history.xlsx")
    history_term = repo.import_term(
        school_id, "2025-2026 下学期", "history.xlsx", history_table
    )

    outcome = run_check(
        FIX / "normal.xlsx",
        repo=repo,
        school_id=school_id,
        term_label="2026-2027 上学期",
        history_term_id=history_term,
        out_dir=tmp_path,
    )

    assert outcome.term_id is not None
    assert outcome.counts["P2"] >= 3
    assert outcome.history_label == "2025-2026 下学期"
    assert repo.school_counts(school_id)["terms"] == 2
    assert len(repo.list_reports(outcome.term_id)) == 1
    assert "来自数据库" in " ".join(outcome.notes)


def test_check_without_db_still_works(tmp_path):
    outcome = run_check(FIX / "normal.xlsx", FIX / "history.xlsx", out_dir=tmp_path)
    assert outcome.term_id is None
    assert outcome.counts["P2"] >= 3
    assert outcome.report_path.exists()
