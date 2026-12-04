from __future__ import annotations

from pathlib import Path

import pytest
import xlrd
import xlwt

from visioncheck.io_loader import load_table
from visioncheck.normalize import normalize_date
from visioncheck.pipeline import run_check

FIX = Path(__file__).resolve().parent / "fixtures"


def test_load_xls_table():
    table = load_table(FIX / "normal.xls")
    assert table.n_rows == 5
    assert table.header_row == 1
    assert normalize_date(table.df.iloc[0]["出生日期"]) == "2010-03-05"
    assert float(table.df.iloc[0]["左眼裸眼视力"]) == 4.8


def test_xls_report_structure(tmp_path):
    outcome = run_check(FIX / "normal.xls", FIX / "history.xlsx", out_dir=tmp_path)
    assert outcome.report_path.suffix == ".xls"
    assert outcome.report_path.exists()

    book = xlrd.open_workbook(str(outcome.report_path), formatting_info=True)
    sheet = book.sheet_by_index(0)
    assert sheet.ncols == 18
    headers = [sheet.cell_value(0, c) for c in range(14, 18)]
    assert headers == ["P0_格式错误", "P1_逻辑可疑", "P2_同比异常", "P3_批量雷同"]
    # 王五 P2 跌落写在第 17 列（0-based 16）
    assert "降至" in sheet.cell_value(3, 16)


def test_xls_report_highlight(tmp_path):
    outcome = run_check(FIX / "normal.xls", FIX / "history.xlsx", out_dir=tmp_path)
    book = xlrd.open_workbook(str(outcome.report_path), formatting_info=True)
    sheet = book.sheet_by_index(0)
    xf = book.xf_list[sheet.cell_xf_index(3, 5)]
    assert xf.background.pattern_colour_index == xlwt.Style.colour_map["light_yellow"]


def test_xls_preserves_header_style(tmp_path):
    outcome = run_check(FIX / "normal.xls", out_dir=tmp_path)
    book = xlrd.open_workbook(str(outcome.report_path), formatting_info=True)
    sheet = book.sheet_by_index(0)
    xf = book.xf_list[sheet.cell_xf_index(0, 0)]
    assert book.font_list[xf.font_index].bold
