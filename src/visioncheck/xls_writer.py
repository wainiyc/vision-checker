"""生成 .xls 报告：复制原工作簿 → 追加 4 列 → 着色 → 另存。

使用 xlrd 读取原格式、xlutils.copy 复制、xlwt 写入，最大限度保留原表外观。
"""
from __future__ import annotations

import shutil
from collections import defaultdict
from pathlib import Path

import xlrd
import xlwt
from xlutils.copy import copy

from .config import COLUMN_TITLES, Issue, Level, LoadedTable

_LEVEL_ORDER = (Level.P0, Level.P1, Level.P2, Level.P3)

_XLS_MAX_ROWS = 65536
_XLS_MAX_COLS = 256
_NEW_COL_WIDTH = 46 * 256


class XlsWriteError(Exception):
    """无法写出 .xls 时抛出，消息可直接展示。"""


def write_xls_report(table: LoadedTable, issues: list[Issue], out_path: Path) -> Path:
    out = Path(out_path)
    shutil.copy2(table.path, out)

    try:
        reader = xlrd.open_workbook(str(out), formatting_info=True)
    except Exception as exc:  # noqa: BLE001
        raise XlsWriteError("无法读取原 .xls 文件的格式信息") from exc

    try:
        sheet_index = reader.sheet_names().index(table.sheet_name)
    except ValueError:
        sheet_index = 0
    sheet = reader.sheet_by_index(sheet_index)

    if sheet.nrows > _XLS_MAX_ROWS - 1:
        raise XlsWriteError("原表行数超过 .xls 上限（65535 行），请另存为 .xlsx 后再检测")

    workbook = copy(reader)
    worksheet = workbook.get_sheet(sheet_index)

    head_style = _head_style()
    fill_styles = {
        Level.P0: _fill_style("rose"),
        Level.P1: _fill_style("light_yellow"),
        Level.P2: _fill_style("light_yellow"),
        Level.P3: _fill_style("light_yellow"),
    }

    base_col = sheet.ncols
    if base_col + len(_LEVEL_ORDER) > _XLS_MAX_COLS:
        raise XlsWriteError("原表列数过多，剩余空间不足以追加 4 列")

    header_row = max(table.header_row - 1, 0)
    for offset, level in enumerate(_LEVEL_ORDER):
        col = base_col + offset
        worksheet.write(header_row, col, COLUMN_TITLES[level], head_style)
        worksheet.col(col).width = _NEW_COL_WIDTH

    grouped: dict[int, dict[Level, list[str]]] = defaultdict(
        lambda: {lvl: [] for lvl in _LEVEL_ORDER}
    )
    for issue in issues:
        grouped[issue.row][issue.level].append(issue.message)

    for pos, excel_row in enumerate(table.excel_rows):
        bucket = grouped.get(pos)
        if not bucket:
            continue
        row_index = excel_row - 1
        for offset, level in enumerate(_LEVEL_ORDER):
            messages = list(dict.fromkeys(bucket[level]))
            if not messages:
                continue
            worksheet.write(row_index, base_col + offset, "；".join(messages))

    # 先黄后红，保证 P0 优先
    ordered = [i for i in issues if i.level != Level.P0]
    ordered += [i for i in issues if i.level == Level.P0]
    for issue in ordered:
        try:
            row_index = table.excel_row_of(issue.row) - 1
        except IndexError:
            continue
        if row_index < 0:
            continue
        style = fill_styles[issue.level]
        for field in issue.fields:
            col = table.columns.get(field)
            if not col:
                continue
            value = _cell_value(table, issue.row, field)
            worksheet.write(row_index, col - 1, value, style)

    workbook.save(str(out))
    return out


def _head_style():
    return xlwt.easyxf(
        "font: bold on; pattern: pattern solid, fore_colour light_green;"
        " align: horiz center, vert center, wrap on;"
        " borders: left thin, right thin, top thin, bottom thin"
    )


def _fill_style(colour: str):
    return xlwt.easyxf(f"pattern: pattern solid, fore_colour {colour}")


def _cell_value(table: LoadedTable, row: int, field: str):
    try:
        value = table.df.loc[row, field]
    except (KeyError, IndexError):
        return ""
    if value is None:
        return ""
    if isinstance(value, float) and value != value:  # NaN
        return ""
    return value
