from __future__ import annotations

import pytest

from visioncheck.db import Database, DbError
from visioncheck.security import Vault


@pytest.fixture()
def key(tmp_path):
    vault = Vault(tmp_path)
    data_key, _ = vault.create("password123")
    return data_key


def test_create_write_reopen(tmp_path, key):
    path = tmp_path / "v.db"
    db = Database(path, key)
    db.execute(
        "INSERT INTO schools(name, stage, note, created_at) VALUES(?,?,?,?)",
        ("第一中学", "初中", "", "2026-01-01 00:00:00"),
    )
    db.close()

    db2 = Database(path, key)
    rows = db2.query("SELECT name FROM schools")
    assert [r["name"] for r in rows] == ["第一中学"]
    db2.close()


def test_wrong_key_rejected(tmp_path, key):
    path = tmp_path / "v.db"
    Database(path, key).close()
    with pytest.raises(DbError):
        Database(path, "0" * 64)


def test_file_is_encrypted(tmp_path, key):
    path = tmp_path / "v.db"
    db = Database(path, key)
    db.execute(
        "INSERT INTO schools(name, stage, note, created_at) VALUES(?,?,?,?)",
        ("加密校验学校", "", "", "2026-01-01"),
    )
    db.close()
    raw = path.read_bytes()
    assert not raw.startswith(b"SQLite format 3")
    assert "加密校验学校".encode("utf-8") not in raw


def test_schema_tables(tmp_path, key):
    db = Database(tmp_path / "v.db", key)
    names = {r["name"] for r in db.query("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"schools", "terms", "students", "records", "reports", "meta"} <= names
    db.close()
