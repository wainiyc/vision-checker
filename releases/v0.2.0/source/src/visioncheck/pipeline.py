"""检测流水线：读表 → 入库 → 校验 → 匹配 → 纵向对比 → 出报告。

UI 与命令行共用此入口，便于单独测试业务逻辑。
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

from .config import F_NAME, Issue, LoadedTable
from .io_loader import LoadError, load_table
from .matcher import MatchResult, match_tables
from .normalize import clean_text
from .report_writer import build_output_path, summarize, write_report
from .validators import p0_format, p1_logic, p2_longitudinal


@dataclass
class CheckOutcome:
    table: LoadedTable
    issues: list[Issue]
    counts: dict[str, int]
    report_path: Path | None = None
    match: MatchResult | None = None
    notes: list[str] = field(default_factory=list)
    elapsed: float = 0.0
    term_id: int | None = None
    school_id: int | None = None
    history_label: str = ""


def _emit(progress, percent: int, text: str) -> None:
    if progress is None:
        return
    try:
        progress(int(percent), str(text))
    except Exception:  # noqa: BLE001
        pass


def run_check(
    current_path: str | Path,
    history_path: str | Path | None = None,
    use_id: bool = True,
    out_dir: str | Path | None = None,
    progress=None,
    repo=None,
    school_id: int | None = None,
    term_label: str | None = None,
    history_term_id: int | None = None,
) -> CheckOutcome:
    started = time.perf_counter()
    _emit(progress, 5, "正在读取本期数据…")
    table = load_table(current_path)
    notes: list[str] = []

    term_id = None
    if repo is not None and school_id is not None and term_label:
        _emit(progress, 12, "正在写入加密数据库…")
        term_id = repo.import_term(school_id, term_label, str(current_path), table)

    _emit(progress, 22, f"已载入 {table.n_rows} 条记录，开始格式校验…")
    issues: list[Issue] = []
    issues.extend(p0_format.check_table(table))

    _emit(progress, 45, "正在进行逻辑合理性校验…")
    issues.extend(p1_logic.check_table(table))

    _emit(progress, 60, "正在检测批量雷同…")
    issues.extend(p1_logic.check_batch(table))

    match_result = None
    history_label = ""
    if history_term_id is not None and repo is not None:
        _emit(progress, 66, "正在读取上期数据…")
        history = repo.load_term_table(history_term_id)
        history_label = history.sheet_name
        notes.append(f"上期数据来自数据库：{history_label}")
    elif history_path:
        _emit(progress, 66, "正在读取上期历史数据…")
        history = load_table(history_path)
        history_label = str(Path(history_path).name)
    else:
        history = None

    if history is not None:
        _emit(progress, 76, "正在匹配学生身份…")
        match_result = match_tables(table, history, use_id=use_id)
        notes.extend(_match_notes(table, history, match_result))

        _emit(progress, 84, "正在进行纵向对比…")
        for cur_idx, hist_idx in match_result.pairs:
            cur_row = table.df.loc[cur_idx]
            hist_row = history.df.loc[hist_idx]
            issues.extend(p2_longitudinal.check_pair(cur_row, hist_row, cur_idx))

    _emit(progress, 92, "正在生成检测报告…")
    report_path = build_output_path(current_path, out_dir)
    write_report(table, issues, report_path)

    counts = summarize(issues)
    if repo is not None and term_id is not None and school_id is not None:
        try:
            repo.add_report(term_id, school_id, str(report_path), counts)
        except Exception:  # noqa: BLE001
            pass

    _emit(progress, 100, "检测完成")
    return CheckOutcome(
        table=table,
        issues=issues,
        counts=counts,
        report_path=report_path,
        match=match_result,
        notes=notes,
        elapsed=time.perf_counter() - started,
        term_id=term_id,
        school_id=school_id,
        history_label=history_label,
    )


def _match_notes(current: LoadedTable, history: LoadedTable, result: MatchResult) -> list[str]:
    notes: list[str] = []

    for group in result.conflicts:
        positions = "、".join(str(current.excel_row_of(i)) for i in group.current_rows[:3])
        prefix = f"本期第 {positions} 行 " if positions else ""
        notes.append(f"{prefix}{group.label}：{group.reason}，已跳过纵向对比")

    for idx in result.only_current[:20]:
        name = clean_text(current.df.loc[idx].get(F_NAME)) or f"第{idx + 1}行"
        notes.append(f"{name}：上期无数据（新生或未测），跳过对比")
    if len(result.only_current) > 20:
        notes.append(f"……另有 {len(result.only_current) - 20} 名学生在上期无记录")

    for idx in result.only_history[:20]:
        name = clean_text(history.df.loc[idx].get(F_NAME)) or f"第{idx + 1}行"
        notes.append(f"{name}：上期有记录，本期未测或已转学")
    if len(result.only_history) > 20:
        notes.append(f"……另有 {len(result.only_history) - 20} 名学生本期无记录")

    return notes
