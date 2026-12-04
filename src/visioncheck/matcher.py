"""身份匹配引擎：学籍号优先，回落三元组（姓名拼音 + 性别 + 生日）。

凡是「一表内同键多行」的情况一律拦截，不做猜测。
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from .config import F_BIRTH, F_GENDER, F_ID, F_NAME, LoadedTable
from .normalize import clean_text, name_key, normalize_date, normalize_gender


@dataclass
class RowKey:
    idx: int
    id_key: str
    triad_key: tuple[str, str, str] | None
    display_name: str
    birth_text: str


@dataclass
class ConflictGroup:
    label: str
    reason: str
    current_rows: list[int] = field(default_factory=list)
    history_rows: list[int] = field(default_factory=list)

    @property
    def rows(self) -> list[int]:
        return self.current_rows + self.history_rows


@dataclass
class MatchResult:
    pairs: list[tuple[int, int]] = field(default_factory=list)
    conflicts: list[ConflictGroup] = field(default_factory=list)
    only_current: list[int] = field(default_factory=list)
    only_history: list[int] = field(default_factory=list)
    matched_by_id: int = 0
    matched_by_triad: int = 0


def build_row_keys(table: LoadedTable) -> list[RowKey]:
    keys: list[RowKey] = []
    df = table.df
    for i, row in df.iterrows():
        name = clean_text(row.get(F_NAME))
        birth = normalize_date(row.get(F_BIRTH))
        gender = normalize_gender(row.get(F_GENDER))
        id_key = clean_text(row.get(F_ID))
        id_key = id_key.upper().replace(" ", "")

        triad = None
        py = name_key(name)
        if py and birth and gender:
            triad = (py, gender, birth)

        keys.append(
            RowKey(
                idx=int(i),
                id_key=id_key,
                triad_key=triad,
                display_name=name or f"第{i + 1}行",
                birth_text=birth or "",
            )
        )
    return keys


def _group(rows: list[RowKey], attr: str) -> dict:
    buckets: dict = defaultdict(list)
    for r in rows:
        key = getattr(r, attr)
        if key:
            buckets[key].append(r)
    return buckets


def match_tables(current: LoadedTable, history: LoadedTable, use_id: bool = True) -> MatchResult:
    cur_rows = build_row_keys(current)
    hist_rows = build_row_keys(history)

    result = MatchResult()
    matched_cur: set[int] = set()
    matched_hist: set[int] = set()
    conflicted: set[int] = set()

    # ---- 第一级：学籍号 ----
    if use_id:
        cur_by_id = _group(cur_rows, "id_key")
        hist_by_id = _group(hist_rows, "id_key")
        for key in sorted(set(cur_by_id) & set(hist_by_id)):
            c_rows, h_rows = cur_by_id[key], hist_by_id[key]
            if len(c_rows) == 1 and len(h_rows) == 1:
                ci, hi = c_rows[0].idx, h_rows[0].idx
                result.pairs.append((ci, hi))
                matched_cur.add(ci)
                matched_hist.add(hi)
                result.matched_by_id += 1
            else:
                label = c_rows[0].display_name
                result.conflicts.append(
                    ConflictGroup(
                        label=label,
                        reason=f"学籍号 {key} 在同一张表内出现 {max(len(c_rows), len(h_rows))} 次",
                        current_rows=[r.idx for r in c_rows],
                        history_rows=[r.idx for r in h_rows],
                    )
                )
                conflicted.update(r.idx for r in c_rows)
                conflicted.update(r.idx for r in h_rows)

    # ---- 第二级：姓名拼音 + 性别 + 生日 ----
    cur_rest = [r for r in cur_rows if r.idx not in matched_cur and r.idx not in conflicted]
    hist_rest = [r for r in hist_rows if r.idx not in matched_hist and r.idx not in conflicted]
    cur_by_triad = _group(cur_rest, "triad_key")
    hist_by_triad = _group(hist_rest, "triad_key")

    for key in sorted(set(cur_by_triad) & set(hist_by_triad)):
        c_rows, h_rows = cur_by_triad[key], hist_by_triad[key]
        if len(c_rows) == 1 and len(h_rows) == 1:
            ci, hi = c_rows[0].idx, h_rows[0].idx
            result.pairs.append((ci, hi))
            matched_cur.add(ci)
            matched_hist.add(hi)
            result.matched_by_triad += 1
        else:
            label = c_rows[0].display_name
            result.conflicts.append(
                ConflictGroup(
                    label=label,
                    reason=(
                        f"姓名/性别/生日完全相同但记录不唯一"
                        f"（本期 {len(c_rows)} 条、上期 {len(h_rows)} 条）"
                    ),
                    current_rows=[r.idx for r in c_rows],
                    history_rows=[r.idx for r in h_rows],
                )
            )
            conflicted.update(r.idx for r in c_rows)
            conflicted.update(r.idx for r in h_rows)

    result.only_current = [
        r.idx for r in cur_rows if r.idx not in matched_cur and r.idx not in conflicted
    ]
    result.only_history = [
        r.idx for r in hist_rows if r.idx not in matched_hist and r.idx not in conflicted
    ]
    return result
