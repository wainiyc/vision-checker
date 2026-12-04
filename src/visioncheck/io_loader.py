"""表格读取：定位表头、映射列名、构造 DataFrame。

容错优先：任何异常都转成 LoadError，消息可直接展示给用户。
"""
from __future__ import annotations

from pathlib import Path

import openpyxl
import pandas as pd

from .config import F_NAME, VA_FIELDS, LoadedTable, map_columns
from .normalize import clean_text

HEADER_SCAN_ROWS = 10
MIN_HEADER_SCORE = 4


class LoadError(Exception):
    """文件无法解析时抛出，message 可直接展示给用户。"""


def load_table(path: str | Path) -> LoadedTable:
    p = Path(path)
    if not p.exists():
        raise LoadError("文件不存在或已被移动，请重新选择。")
    suffix = p.suffix.lower()
    if suffix == ".xls":
        raise LoadError("不支持旧版 .xls 格式，请用 Excel 打开后「另存为」.xlsx 再检测。")
    if suffix not in {".xlsx", ".xlsm"}:
        raise LoadError("仅支持 .xlsx / .xlsm 格式的 Excel 文件。")

    try:
        wb = openpyxl.load_workbook(p, data_only=True, read_only=False)
    except PermissionError as exc:
        raise LoadError("文件被占用，请先关闭 Excel 中打开的该文件。") from exc
    except Exception as exc:
        raise LoadError("文件格式解析失败，请检查表头是否规范") from exc

    try:
        sheets = []
        if wb.active is not None:
            sheets.append(wb.active)
        sheets.extend(ws for ws in wb.worksheets if ws is not wb.active)

        first_error: str | None = None
        for ws in sheets:
            try:
                table = _parse_sheet(ws, p)
            except LoadError as exc:
                first_error = first_error or str(exc)
                continue
            if table is not None:
                return table
        raise LoadError(first_error or "未找到含「姓名」「视力」的表头，请检查表格结构。")
    finally:
        wb.close()


def _detect_header(ws) -> tuple[int, list[str]] | tuple[None, None]:
    max_row = ws.max_row or 0
    max_col = ws.max_column or 0
    if max_row < 2 or max_col < 3:
        return None, None

    best_row, best_vals, best_score = None, None, -1
    for r in range(1, min(max_row, HEADER_SCAN_ROWS) + 1):
        vals = [clean_text(ws.cell(row=r, column=c).value) for c in range(1, max_col + 1)]
        if sum(1 for v in vals if v) < 3:
            continue
        joined = "".join(vals)
        score = 0
        if "姓名" in joined:
            score += 2
        if "视力" in joined:
            score += 2
        if "性别" in joined:
            score += 1
        if "球镜" in joined or "柱镜" in joined:
            score += 2
        if "学籍" in joined:
            score += 1
        if score > best_score:
            best_row, best_vals, best_score = r, vals, score

    if best_row is None or best_score < MIN_HEADER_SCORE:
        return None, None
    return best_row, best_vals


def _parse_sheet(ws, path: Path) -> LoadedTable | None:
    header_row, headers = _detect_header(ws)
    if header_row is None or headers is None:
        return None

    mapping = map_columns(headers)
    if F_NAME not in mapping:
        return None
    if not any(f in mapping for f in VA_FIELDS):
        return None

    records: list[dict] = []
    excel_rows: list[int] = []
    max_row = ws.max_row or 0
    for r in range(header_row + 1, max_row + 1):
        rec: dict = {}
        has_value = False
        for std, col in mapping.items():
            value = ws.cell(row=r, column=col).value
            rec[std] = value
            if clean_text(value):
                has_value = True
        if not has_value:
            continue
        records.append(rec)
        excel_rows.append(r)

    if not records:
        raise LoadError("表格中没有可用的数据行。")

    df = pd.DataFrame(records, columns=list(mapping.keys()))
    return LoadedTable(
        path=path,
        sheet_name=ws.title,
        header_row=header_row,
        df=df,
        columns=mapping,
        excel_rows=excel_rows,
        raw_headers=[h for h in headers],
    )


def quick_row_count(path: str | Path) -> int:
    """快速估算数据行数，仅用于界面展示，失败返回 0。"""
    try:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            ws = wb.active
            if ws is None:
                return 0
            return max((ws.max_row or 1) - 1, 0)
        finally:
            wb.close()
    except Exception:
        return 0
