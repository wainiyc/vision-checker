"""SQLCipher 加密数据库：连接、建表与迁移。

数据库文件本身始终是密文，密钥为「数据密钥」（由 security.Vault 用密码或恢复码包裹保存）。
"""
from __future__ import annotations

import os
from pathlib import Path

import sqlcipher3
from sqlcipher3 import dbapi2 as sc_db

APP_DIR_NAME = "VisionChecker"
DB_NAME = "vision.db"
SCHEMA_VERSION = 1

_SCHEMA = """
CREATE TABLE IF NOT EXISTS schools (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    stage TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS terms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    school_id INTEGER NOT NULL REFERENCES schools(id) ON DELETE CASCADE,
    label TEXT NOT NULL,
    source_file TEXT NOT NULL DEFAULT '',
    imported_at TEXT NOT NULL,
    row_count INTEGER NOT NULL DEFAULT 0,
    UNIQUE(school_id, label)
);

CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    school_id INTEGER NOT NULL REFERENCES schools(id) ON DELETE CASCADE,
    sid TEXT NOT NULL DEFAULT '',
    name TEXT NOT NULL,
    pinyin TEXT NOT NULL DEFAULT '',
    gender TEXT NOT NULL DEFAULT '',
    birth TEXT NOT NULL DEFAULT '',
    identity_key TEXT NOT NULL,
    UNIQUE(school_id, identity_key)
);

CREATE TABLE IF NOT EXISTS records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    term_id INTEGER NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    class_name TEXT NOT NULL DEFAULT '',
    va_l REAL, va_r REAL,
    s_l REAL, c_l REAL, a_l REAL,
    s_r REAL, c_r REAL, a_r REAL,
    ok_mirror TEXT NOT NULL DEFAULT '',
    raw_json TEXT NOT NULL DEFAULT '',
    UNIQUE(term_id, student_id)
);

CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    term_id INTEGER REFERENCES terms(id) ON DELETE CASCADE,
    school_id INTEGER,
    path TEXT NOT NULL DEFAULT '',
    p0 INTEGER NOT NULL DEFAULT 0,
    p1 INTEGER NOT NULL DEFAULT 0,
    p2 INTEGER NOT NULL DEFAULT 0,
    p3 INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_terms_school ON terms(school_id);
CREATE INDEX IF NOT EXISTS idx_students_school ON students(school_id);
CREATE INDEX IF NOT EXISTS idx_records_term ON records(term_id);
CREATE INDEX IF NOT EXISTS idx_reports_term ON reports(term_id);
"""


class DbError(Exception):
    """数据库相关错误，消息可直接展示。"""


def data_dir() -> Path:
    """数据目录：默认 %APPDATA%\\VisionChecker，可用环境变量覆盖（测试用）。"""
    override = os.environ.get("VISIONCHECKER_HOME")
    if override:
        path = Path(override)
    else:
        base = os.environ.get("APPDATA") or str(Path.home())
        path = Path(base) / APP_DIR_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def db_path() -> Path:
    return data_dir() / DB_NAME


def _quote(value: str) -> str:
    return str(value).replace("'", "''")


class Database:
    """SQLCipher 连接封装。"""

    def __init__(self, path: str | Path, key: str):
        self.path = Path(path)
        self.key = key
        self.conn = None
        self.is_new = not self.path.exists()

        try:
            self.conn = sqlcipher3.connect(str(self.path), check_same_thread=False)
            self.conn.row_factory = sc_db.Row
            self.conn.execute(f"PRAGMA key='{_quote(key)}'")
            self.conn.execute("SELECT count(*) FROM sqlite_master").fetchone()
        except Exception as exc:  # noqa: BLE001
            if self.conn is not None:
                self.conn.close()
                self.conn = None
            raise DbError("数据库密码错误或文件已损坏") from exc

        self.conn.execute("PRAGMA foreign_keys=ON")
        self._migrate()

    # ---------------------------------------------------------------- 结构
    def _migrate(self) -> None:
        self.conn.executescript(_SCHEMA)
        row = self.conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
        if row is None:
            self.conn.execute(
                "INSERT INTO meta(key, value) VALUES('schema_version', ?)", (str(SCHEMA_VERSION),)
            )
        self.conn.commit()

    # ---------------------------------------------------------------- 事务
    def commit(self) -> None:
        if self.conn is not None:
            self.conn.commit()

    def rollback(self) -> None:
        if self.conn is not None:
            self.conn.rollback()

    def execute(self, sql: str, params: tuple | list = ()):
        return self.conn.execute(sql, params)

    def executemany(self, sql: str, seq):
        return self.conn.executemany(sql, seq)

    def query(self, sql: str, params: tuple | list = ()) -> list:
        return self.conn.execute(sql, params).fetchall()

    def query_one(self, sql: str, params: tuple | list = ()):
        return self.conn.execute(sql, params).fetchone()

    def close(self) -> None:
        if self.conn is not None:
            try:
                self.conn.commit()
            finally:
                self.conn.close()
                self.conn = None

    def __enter__(self) -> "Database":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
