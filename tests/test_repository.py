from __future__ import annotations

from pathlib import Path

import pytest

from visioncheck.config import F_NAME, F_LVA
from visioncheck.db import Database, DbError
from visioncheck.io_loader import load_table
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


def test_add_and_list_school(repo):
    repo.add_school("第一中学", "初中", "备注")
    repo.add_school("实验小学", "小学")
    schools = repo.list_schools()
    assert [s["name"] for s in schools] == ["第一中学", "实验小学"]
    assert schools[0]["term_count"] == 0


def test_duplicate_school_rejected(repo):
    repo.add_school("第一中学")
    with pytest.raises(DbError):
        repo.add_school("第一中学")


def test_import_and_reload(repo):
    school_id = repo.add_school("第一中学")
    table = load_table(FIX / "normal.xlsx")
    term_id = repo.import_term(school_id, "2026-2027 上学期", "normal.xlsx", table)

    counts = repo.school_counts(school_id)
    assert counts["records"] == 5
    assert counts["students"] == 5
    assert counts["terms"] == 1

    reloaded = repo.load_term_table(term_id)
    assert reloaded.n_rows == 5
    assert reloaded.df.iloc[0][F_NAME] == "张三"
    assert float(reloaded.df.iloc[0][F_LVA]) == 4.8


def test_reimport_overwrites(repo):
    school_id = repo.add_school("第一中学")
    table = load_table(FIX / "normal.xlsx")
    repo.import_term(school_id, "2026-2027 上学期", "normal.xlsx", table)
    repo.import_term(school_id, "2026-2027 上学期", "normal.xlsx", table)
    assert repo.school_counts(school_id)["records"] == 5
    assert len(repo.list_terms(school_id)) == 1


def test_delete_blocked_when_has_data(repo):
    school_id = repo.add_school("第一中学")
    table = load_table(FIX / "normal.xlsx")
    repo.import_term(school_id, "2026-2027 上学期", "normal.xlsx", table)
    with pytest.raises(DbError):
        repo.delete_school(school_id)


def test_clear_then_delete(repo):
    school_id = repo.add_school("第一中学")
    table = load_table(FIX / "normal.xlsx")
    repo.import_term(school_id, "2026-2027 上学期", "normal.xlsx", table)
    repo.clear_school_data(school_id)
    assert repo.school_counts(school_id)["records"] == 0
    repo.delete_school(school_id)
    assert repo.list_schools() == []


def test_identity_key_dedup(repo):
    school_id = repo.add_school("第一中学")
    table = load_table(FIX / "normal.xlsx")
    tid = repo.import_term(school_id, "2026-2027 上学期", "normal.xlsx", table)
    first = repo.load_term_table(tid)

    # 再导入同一批学生到另一学期，学生数不应增加
    repo.import_term(school_id, "2026-2027 下学期", "normal.xlsx", table)
    assert repo.school_counts(school_id)["students"] == 5
    assert repo.school_counts(school_id)["terms"] == 2
    assert first.n_rows == 5
