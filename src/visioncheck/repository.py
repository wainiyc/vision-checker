"""数据访问层：学校、学期、学生、视力记录。

身份去重规则：
- 有学籍号 → identity_key = "id:<学籍号>"
- 无学籍号但有姓名拼音/性别/生日 → "tri:<拼音>|<性别>|<生日>"
- 都缺 → "row:<行号>"（不与他人合并，避免把不同学生并成一人）
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pandas as pd

from .config import (
    F_BIRTH,
    F_CLASS,
    F_GENDER,
    F_ID,
    F_LA,
    F_LC,
    F_LS,
    F_LVA,
    F_NAME,
    F_OK,
    F_RA,
    F_RC,
    F_RS,
    F_RVA,
    REFRACTION_FIELDS,
    LoadedTable,
)
from .db import Database, DbError
from .normalize import clean_text, name_key, normalize_date, normalize_gender, to_decimal

RECORD_FIELDS = (F_LVA, F_RVA, F_LS, F_LC, F_LA, F_RS, F_RC, F_RA)


def _now() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def build_identity_key(sid: str, pinyin: str, gender: str, birth: str, row_index: int) -> str:
    if sid:
        return f"id:{sid}"
    if pinyin and gender and birth:
        return f"tri:{pinyin}|{gender}|{birth}"
    if pinyin:
        return f"name:{pinyin}|{gender}|{birth}"
    return f"row:{row_index}"


class Repository:
    def __init__(self, db: Database):
        self.db = db

    # ---------------------------------------------------------------- 学校
    def list_schools(self) -> list[dict]:
        rows = self.db.query(
            "SELECT s.id, s.name, s.stage, s.note, s.created_at,"
            " (SELECT COUNT(*) FROM terms t WHERE t.school_id = s.id) AS term_count,"
            " (SELECT COUNT(*) FROM students st WHERE st.school_id = s.id) AS student_count"
            " FROM schools s ORDER BY s.id"
        )
        return [dict(r) for r in rows]

    def add_school(self, name: str, stage: str = "", note: str = "") -> int:
        name = clean_text(name)
        if not name:
            raise DbError("学校名称不能为空")
        if self.db.query_one("SELECT id FROM schools WHERE name = ?", (name,)):
            raise DbError(f"已存在同名学校：{name}")
        cur = self.db.execute(
            "INSERT INTO schools(name, stage, note, created_at) VALUES(?,?,?,?)",
            (name, clean_text(stage), clean_text(note), _now()),
        )
        self.db.commit()
        return int(cur.lastrowid)

    def get_school(self, school_id: int) -> dict | None:
        row = self.db.query_one("SELECT * FROM schools WHERE id = ?", (school_id,))
        return dict(row) if row else None

    def school_counts(self, school_id: int) -> dict:
        terms = self.db.query_one(
            "SELECT COUNT(*) AS c FROM terms WHERE school_id = ?", (school_id,)
        )["c"]
        students = self.db.query_one(
            "SELECT COUNT(*) AS c FROM students WHERE school_id = ?", (school_id,)
        )["c"]
        records = self.db.query_one(
            "SELECT COUNT(*) AS c FROM records r JOIN terms t ON r.term_id = t.id"
            " WHERE t.school_id = ?", (school_id,)
        )["c"]
        return {"terms": terms, "students": students, "records": records}

    def has_data(self, school_id: int) -> bool:
        counts = self.school_counts(school_id)
        return counts["terms"] > 0 or counts["records"] > 0

    def clear_school_data(self, school_id: int) -> None:
        """清空该校全部学期、学生与记录，保留学校本身。"""
        term_ids = [r["id"] for r in self.db.query(
            "SELECT id FROM terms WHERE school_id = ?", (school_id,)
        )]
        for term_id in term_ids:
            self.db.execute("DELETE FROM records WHERE term_id = ?", (term_id,))
        self.db.execute("DELETE FROM reports WHERE school_id = ?", (school_id,))
        self.db.execute("DELETE FROM terms WHERE school_id = ?", (school_id,))
        self.db.execute("DELETE FROM students WHERE school_id = ?", (school_id,))
        self.db.commit()

    def delete_school(self, school_id: int) -> None:
        if self.has_data(school_id):
            raise DbError("该校仍有数据，请先清空数据再删除")
        self.db.execute("DELETE FROM schools WHERE id = ?", (school_id,))
        self.db.commit()

    # ---------------------------------------------------------------- 学期
    def list_terms(self, school_id: int) -> list[dict]:
        rows = self.db.query(
            "SELECT id, label, source_file, imported_at, row_count FROM terms"
            " WHERE school_id = ? ORDER BY label DESC", (school_id,)
        )
        return [dict(r) for r in rows]

    def get_term(self, term_id: int) -> dict | None:
        row = self.db.query_one("SELECT * FROM terms WHERE id = ?", (term_id,))
        return dict(row) if row else None

    def delete_term(self, term_id: int) -> None:
        self.db.execute("DELETE FROM records WHERE term_id = ?", (term_id,))
        self.db.execute("DELETE FROM reports WHERE term_id = ?", (term_id,))
        self.db.execute("DELETE FROM terms WHERE id = ?", (term_id,))
        self.db.commit()

    # ---------------------------------------------------------------- 导入
    def import_term(self, school_id: int, label: str, source_file: str,
                    table: LoadedTable) -> int:
        """把一张已解析的表导入指定学期；同学期重复导入会覆盖旧记录。"""
        label = clean_text(label)
        if not label:
            raise DbError("学期不能为空")

        existing = self.db.query_one(
            "SELECT id FROM terms WHERE school_id = ? AND label = ?", (school_id, label)
        )
        if existing:
            term_id = int(existing["id"])
            self.db.execute("DELETE FROM records WHERE term_id = ?", (term_id,))
            self.db.execute(
                "UPDATE terms SET source_file=?, imported_at=?, row_count=? WHERE id=?",
                (str(source_file), _now(), table.n_rows, term_id),
            )
        else:
            cur = self.db.execute(
                "INSERT INTO terms(school_id, label, source_file, imported_at, row_count)"
                " VALUES(?,?,?,?,?)",
                (school_id, label, str(source_file), _now(), table.n_rows),
            )
            term_id = int(cur.lastrowid)

        df = table.df
        for pos, row in df.iterrows():
            idx = int(pos)
            sid = clean_text(row.get(F_ID)).upper().replace(" ", "")
            pinyin = name_key(row.get(F_NAME))
            gender = normalize_gender(row.get(F_GENDER)) or ""
            birth = normalize_date(row.get(F_BIRTH)) or ""
            identity = build_identity_key(sid, pinyin, gender, birth, idx)
            name = clean_text(row.get(F_NAME)) or "未知"

            student_id = self._upsert_student(
                school_id, identity, sid, name, pinyin, gender, birth
            )
            self._upsert_record(term_id, student_id, row)

        self.db.commit()
        return term_id

    def _upsert_student(self, school_id: int, identity: str, sid: str, name: str,
                        pinyin: str, gender: str, birth: str) -> int:
        row = self.db.query_one(
            "SELECT id FROM students WHERE school_id = ? AND identity_key = ?",
            (school_id, identity),
        )
        if row:
            student_id = int(row["id"])
            self.db.execute(
                "UPDATE students SET sid=?, name=?, pinyin=?, gender=?, birth=? WHERE id=?",
                (sid, name, pinyin, gender, birth, student_id),
            )
            return student_id
        cur = self.db.execute(
            "INSERT INTO students(school_id, sid, name, pinyin, gender, birth, identity_key)"
            " VALUES(?,?,?,?,?,?,?)",
            (school_id, sid, name, pinyin, gender, birth, identity),
        )
        return int(cur.lastrowid)

    def _upsert_record(self, term_id: int, student_id: int, row) -> None:
        values = {}
        for field in RECORD_FIELDS:
            value = to_decimal(row.get(field))
            values[field] = float(value) if value is not None else None
        ok_mirror = clean_text(row.get(F_OK))
        class_name = clean_text(row.get(F_CLASS))
        raw = {}
        for key, value in row.items():
            raw[str(key)] = "" if value is None else str(value)

        self.db.execute(
            "INSERT INTO records(term_id, student_id, class_name, va_l, va_r,"
            " s_l, c_l, a_l, s_r, c_r, a_r, ok_mirror, raw_json)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)"
            " ON CONFLICT(term_id, student_id) DO UPDATE SET"
            " class_name=excluded.class_name, va_l=excluded.va_l, va_r=excluded.va_r,"
            " s_l=excluded.s_l, c_l=excluded.c_l, a_l=excluded.a_l,"
            " s_r=excluded.s_r, c_r=excluded.c_r, a_r=excluded.a_r,"
            " ok_mirror=excluded.ok_mirror, raw_json=excluded.raw_json",
            (
                term_id, student_id, class_name,
                values[F_LVA], values[F_RVA],
                values[F_LS], values[F_LC], values[F_LA],
                values[F_RS], values[F_RC], values[F_RA],
                ok_mirror,
                json.dumps(raw, ensure_ascii=False),
            ),
        )

    # ---------------------------------------------------------------- 读取
    def load_term_table(self, term_id: int) -> LoadedTable:
        """把库中某学期的记录还原成 LoadedTable，供匹配与纵向对比使用。"""
        term = self.get_term(term_id)
        if term is None:
            raise DbError("学期不存在")
        rows = self.db.query(
            "SELECT st.sid, st.name, st.gender, st.birth, r.class_name,"
            " r.va_l, r.va_r, r.s_l, r.c_l, r.a_l, r.s_r, r.c_r, r.a_r, r.ok_mirror"
            " FROM records r JOIN students st ON r.student_id = st.id"
            " WHERE r.term_id = ? ORDER BY r.id", (term_id,)
        )
        records = []
        for r in rows:
            records.append({
                F_ID: r["sid"] or "",
                F_NAME: r["name"] or "",
                F_GENDER: r["gender"] or "",
                F_BIRTH: r["birth"] or "",
                F_CLASS: r["class_name"] or "",
                F_LVA: r["va_l"],
                F_RVA: r["va_r"],
                F_LS: r["s_l"],
                F_LC: r["c_l"],
                F_LA: r["a_l"],
                F_RS: r["s_r"],
                F_RC: r["c_r"],
                F_RA: r["a_r"],
                F_OK: r["ok_mirror"] or "",
            })
        columns = {name: i + 1 for i, name in enumerate(records[0].keys())} if records else {}
        df = pd.DataFrame(records, columns=list(columns.keys())) if records else pd.DataFrame()
        return LoadedTable(
            path=Path(f"db://term/{term_id}"),
            sheet_name=str(term["label"]),
            header_row=0,
            df=df,
            columns=columns,
            excel_rows=[-1] * len(records),
            raw_headers=list(columns.keys()),
        )

    # ---------------------------------------------------------------- 报告
    def add_report(self, term_id: int, school_id: int, path: str, counts: dict) -> None:
        self.db.execute(
            "INSERT INTO reports(term_id, school_id, path, p0, p1, p2, p3, created_at)"
            " VALUES(?,?,?,?,?,?,?,?)",
            (
                term_id, school_id, str(path),
                int(counts.get("P0", 0)), int(counts.get("P1", 0)),
                int(counts.get("P2", 0)), int(counts.get("P3", 0)),
                _now(),
            ),
        )
        self.db.commit()

    def list_reports(self, term_id: int) -> list[dict]:
        rows = self.db.query(
            "SELECT id, path, p0, p1, p2, p3, created_at FROM reports"
            " WHERE term_id = ? ORDER BY id DESC", (term_id,)
        )
        return [dict(r) for r in rows]
