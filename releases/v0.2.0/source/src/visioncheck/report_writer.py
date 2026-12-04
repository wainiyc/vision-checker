"""报告输出：复制原表 → 右侧追加 4 列 → 条件高亮 → 另存。

用 openpyxl 直接操作副本，保证原表列宽、字体、合并单元格不被破坏。
"""
from __future__ import annotations

import shutil
from collections import defaultdict
from datetime import date
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .config import (
    COLUMN_TITLES,
    LEVEL_COLOR,
    REPORT_PREFIX,
    Issue,
    Level,
    LoadedTable,
)

_LEVEL_ORDER = (Level.P0, Level.P1, Level.P2, Level.P3)
_NEW_COL_WIDTH = 46


def build_output_path(src: str | Path, out_dir: str | Path | None = None,
                      today: date | None = None) -> Path:
    src_path = Path(src)
    day = today or date.today()
    folder = Path(out_dir) if out_dir else src_path.parent
    stem = f"{REPORT_PREFIX}_{src_path.stem}_{day:%Y%m%d}"
    suffix = ".xls" if src_path.suffix.lower() == ".xls" else ".xlsx"
    candidate = folder / f"{stem}{suffix}"
    n = 2
    while candidate.exists():
        candidate = folder / f"{stem}({n}){suffix}"
        n += 1
    return candidate


def write_report(table: LoadedTable, issues: list[Issue], out_path: str | Path) -> Path:
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.suffix.lower() == ".xls":
        from .xls_writer import write_xls_report

        return write_xls_report(table, issues, out)

    shutil.copy2(table.path, out)

    wb = load_workbook(out)
    try:
        ws = wb[table.sheet_name]
        _append_columns(ws, table, issues)
        _paint_cells(ws, table, issues)
        wb.save(out)
    finally:
        wb.close()
    return out


def _append_columns(ws, table: LoadedTable, issues: list[Issue]) -> None:
    base = max(ws.max_column or 0, max(table.columns.values(), default=0))
    start_col = base + 1
    header_row = table.header_row

    head_font = Font(bold=True, color="FF17423F")
    head_fill = PatternFill("solid", start_color="FFE4F2EE")
    head_align = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for offset, level in enumerate(_LEVEL_ORDER):
        col = start_col + offset
        cell = ws.cell(row=header_row, column=col, value=COLUMN_TITLES[level])
        cell.font = head_font
        cell.fill = head_fill
        cell.alignment = head_align
        ws.column_dimensions[get_column_letter(col)].width = _NEW_COL_WIDTH

    grouped: dict[int, dict[Level, list[str]]] = defaultdict(
        lambda: {lvl: [] for lvl in _LEVEL_ORDER}
    )
    for issue in issues:
        grouped[issue.row][issue.level].append(issue.message)

    body_align = Alignment(vertical="center", wrap_text=True)
    for pos, excel_row in enumerate(table.excel_rows):
        bucket = grouped.get(pos)
        if not bucket:
            continue
        for offset, level in enumerate(_LEVEL_ORDER):
            msgs = list(dict.fromkeys(bucket[level]))
            if not msgs:
                continue
            cell = ws.cell(row=excel_row, column=start_col + offset, value="；".join(msgs))
            cell.alignment = body_align


def _paint_cells(ws, table: LoadedTable, issues: list[Issue]) -> None:
    # 先上黄色，再上红色，保证 P0 优先
    ordered = [i for i in issues if i.level != Level.P0]
    ordered += [i for i in issues if i.level == Level.P0]
    for issue in ordered:
        try:
            excel_row = table.excel_row_of(issue.row)
        except IndexError:
            continue
        fill = PatternFill("solid", start_color=LEVEL_COLOR[issue.level])
        for field in issue.fields:
            col = table.columns.get(field)
            if col:
                ws.cell(row=excel_row, column=col).fill = fill


def summarize(issues: list[Issue]) -> dict[str, int]:
    """统计各级问题：P0/P1/P3 按处数，P2 按涉及人数。"""
    counts = {"P0": 0, "P1": 0, "P2": 0, "P3": 0}
    p2_rows: set[int] = set()
    for issue in issues:
        counts[issue.level.value] += 1
        if issue.level == Level.P2:
            p2_rows.add(issue.row)
    counts["P2"] = len(p2_rows)
    return counts
