"""表格读取：定位表头、映射列名、构造 DataFrame。

同时支持 .xlsx/.xlsm（openpyxl）与 .xls（xlrd），统一产出 LoadedTable。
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
    if suffix not in {".xlsx", ".xlsm", ".xls"}:
        raise LoadError("仅支持 .xlsx / .xlsm / .xls 格式的 Excel 文件。")

    if suffix == ".xls":
        return _load_xls(p)
    return _load_xlsx(p)


# ---------------------------------------------------------------- xlsx
def _load_xlsx(p: Path) -> LoadedTable:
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
            rows = [list(row) for row in ws.iter_rows(values_only=True)]
            try:
                table = _build_table(rows, ws.title, p)
            except LoadError as exc:
                first_error = first_error or str(exc)
                continue
            if table is not None:
                return table
        raise LoadError(first_error or "未找到含「姓名」「视力」的表头，请检查表格结构。")
    finally:
        wb.close()


# ---------------------------------------------------------------- xls
def _load_xls(p: Path) -> LoadedTable:
    try:
        import xlrd
    except ImportError as exc:
        raise LoadError("缺少 .xls 解析组件，请重新安装程序。") from exc

    try:
        book = xlrd.open_workbook(str(p))
    except PermissionError as exc:
        raise LoadError("文件被占用，请先关闭 Excel 中打开的该文件。") from exc
    except Exception as exc:
        raise LoadError("文件格式解析失败，请检查表头是否规范") from exc

    first_error: str | None = None
    for sheet in book.sheets():
        rows = _xls_rows(sheet, book, xlrd)
        try:
            table = _build_table(rows, sheet.name, p)
        except LoadError as exc:
            first_error = first_error or str(exc)
            continue
        if table is not None:
            return table
    raise LoadError(first_error or "未找到含「姓名」「视力」的表头，请检查表格结构。")


def _xls_rows(sheet, book, xlrd) -> list[list]:
    rows: list[list] = []
    for r in range(sheet.nrows):
        row: list = []
        for c in range(sheet.ncols):
            cell = sheet.cell(r, c)
            if cell.ctype == xlrd.XL_CELL_DATE:
                try:
                    row.append(xlrd.xldate_as_datetime(cell.value, book.datemode).date())
                except (ValueError, OverflowError):
                    row.append(cell.value)
            elif cell.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK):
                row.append(None)
            else:
                row.append(cell.value)
        rows.append(row)
    return rows


# ---------------------------------------------------------------- 公共
def _build_table(rows: list[list], sheet_name: str, p: Path) -> LoadedTable | None:
    if not rows:
        return None
    max_col = max((len(r) for r in rows), default=0)
    if max_col < 3 or len(rows) < 2:
        return None
    padded = [list(r) + [None] * (max_col - len(r)) for r in rows]

    header_row, headers = _detect_header(padded)
    if header_row is None or headers is None:
        return None

    mapping = map_columns(headers)
    if F_NAME not in mapping:
        return None
    if not any(f in mapping for f in VA_FIELDS):
        return None

    records: list[dict] = []
    excel_rows: list[int] = []
    for r in range(header_row + 1, len(padded) + 1):
        line = padded[r - 1]
        rec: dict = {}
        has_value = False
        for std, col in mapping.items():
            value = line[col - 1] if col - 1 < len(line) else None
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
        path=p,
        sheet_name=sheet_name,
        header_row=header_row,
        df=df,
        columns=mapping,
        excel_rows=excel_rows,
        raw_headers=[str(h) for h in headers],
    )


def _detect_header(rows: list[list]) -> tuple[int, list[str]] | tuple[None, None]:
    best_row, best_vals, best_score = None, None, -1
    for r in range(1, min(len(rows), HEADER_SCAN_ROWS) + 1):
        vals = [clean_text(v) for v in rows[r - 1]]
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


def quick_row_count(path: str | Path) -> int:
    """快速估算数据行数，仅用于界面展示，失败返回 0。"""
    p = Path(path)
    try:
        if p.suffix.lower() == ".xls":
            import xlrd

            book = xlrd.open_workbook(str(p), on_demand=True)
            try:
                sheet = book.sheet_by_index(0)
                return max(sheet.nrows - 1, 0)
            finally:
                book.release_resources()
        wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
        try:
            ws = wb.active
            if ws is None:
                return 0
            return max((ws.max_row or 1) - 1, 0)
        finally:
            wb.close()
    except Exception:  # noqa: BLE001
        return 0
