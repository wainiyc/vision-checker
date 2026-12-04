"""生成合成测试数据（无任何真实学生信息）。

用法：python tests/make_fixtures.py
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

from openpyxl import Workbook

BASE = Path(__file__).resolve().parent / "fixtures"
HEADERS = [
    "学籍号", "姓名", "性别", "出生日期", "年级班级",
    "左眼裸眼视力", "右眼裸眼视力",
    "左眼球镜S", "左眼柱镜C", "左眼轴位A",
    "右眼球镜S", "右眼柱镜C", "右眼轴位A",
    "OK镜",
]


def _write(name: str, rows: list[list], title_rows: list[str] | None = None) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "视力数据"
    for title in title_rows or []:
        ws.append([title])
    ws.append(HEADERS)
    for row in rows:
        ws.append(row)
    path = BASE / name
    wb.save(path)
    return path


def _write_xls(name: str, rows: list[list], title_rows: list[str] | None = None) -> Path:
    """生成 .xls 测试文件（日期写成真正的日期单元格，用于验证 xlrd 转换）。"""
    import xlwt

    wb = xlwt.Workbook(encoding="utf-8")
    ws = wb.add_sheet("视力数据")
    date_style = xlwt.easyxf(num_format_str="YYYY-MM-DD")
    head_style = xlwt.easyxf("font: bold on, height 240")

    titles = title_rows or []
    for i, title in enumerate(titles):
        ws.write(i, 0, title)

    head_row = len(titles)
    for c, header in enumerate(HEADERS):
        ws.write(head_row, c, header, head_style)

    for r, row in enumerate(rows, start=head_row + 1):
        for c, value in enumerate(row):
            if isinstance(value, dt.date):
                ws.write(r, c, value, date_style)
            else:
                ws.write(r, c, value)

    path = BASE / name
    wb.save(str(path))
    return path


def build() -> None:
    BASE.mkdir(parents=True, exist_ok=True)

    # 1) 完全合规
    current = [
        ["S001", "张三", "男", dt.date(2010, 3, 5), "七年级1班", 4.8, 4.9, -1.00, -0.50, 10, -0.75, -0.25, 175, "否"],
        ["S002", "李四", "女", dt.date(2010, 7, 12), "七年级1班", 5.0, 5.0, 0, 0, 0, 0, 0, 0, "否"],
        ["S003", "王五", "男", dt.date(2010, 11, 20), "七年级2班", 4.6, 4.7, -2.50, -0.75, 90, -2.25, -1.00, 85, "否"],
        ["S004", "赵六", "女", dt.date(2011, 1, 8), "七年级2班", 4.5, 4.4, -3.00, -1.50, 180, -2.75, -1.25, 170, "否"],
        ["S005", "钱七", "男", dt.date(2010, 5, 30), "七年级3班", 4.9, 4.8, 0.00, 0, 0, 0.00, 0, 0, "否"],
    ]
    _write("normal.xlsx", current)
    _write_xls("normal.xls", current)

    # 2) 上学期（用于 P2）
    history = [
        ["S001", "张三", "男", dt.date(2010, 3, 5), "七年级1班", 5.0, 4.9, -1.00, -0.50, 10, -0.75, -0.25, 175, "否"],
        ["S002", "李四", "女", dt.date(2010, 7, 12), "七年级1班", 5.0, 5.0, 0, 0, 0, 0, 0, 0, "否"],
        ["S003", "王五", "男", dt.date(2010, 11, 20), "七年级2班", 5.0, 4.9, -2.50, -0.75, 90, -2.25, -1.00, 85, "否"],
        ["S004", "赵六", "女", dt.date(2011, 1, 8), "七年级2班", 4.6, 4.5, -1.50, -1.50, 180, -2.75, -1.25, 170, "否"],
        ["S005", "钱七", "男", dt.date(2010, 5, 30), "七年级3班", 4.8, 4.7, -3.50, 0, 0, -0.50, 0, 0, "否"],
        ["S006", "孙八", "女", dt.date(2010, 9, 9), "七年级3班", 4.7, 4.7, -1.25, -0.50, 95, -1.00, -0.50, 90, "否"],
    ]
    _write("history.xlsx", history)

    # 3) 批量复制：连续 6 行屈光完全相同
    fake_rows = []
    for i in range(6):
        fake_rows.append(
            [f"F{i:03d}", f"复制{i}", "男", dt.date(2010, 4, 1), "八年级1班",
             4.8, 4.8, -2.00, -1.00, 180, -2.00, -1.00, 180, "否"]
        )
    _write("fake_batch.xlsx", fake_rows)

    # 4) 逻辑矛盾
    logic_rows = [
        ["L001", "高一", "男", dt.date(2010, 2, 2), "九年级1班", 4.8, 4.8, -9.00, -1.00, 90, -9.00, -1.00, 90, "否"],
        ["L002", "高远", "女", dt.date(2010, 6, 6), "九年级1班", 5.0, 5.0, 5.00, 0, 0, 5.00, 0, 0, "否"],
        ["L003", "极差", "男", dt.date(2010, 8, 8), "九年级2班", 4.0, 4.0, 0, 0, 0, 0, 0, 0, "否"],
        ["L004", "轴错", "女", dt.date(2010, 10, 10), "九年级2班", 4.9, 4.9, -1.00, 0, 90, -1.00, -0.75, 0, "否"],
        ["L005", "戴镜", "男", dt.date(2010, 12, 12), "九年级3班", 5.0, 5.0, -8.00, -0.50, 10, -8.00, -0.50, 10, "是"],
    ]
    _write("logic_error.xlsx", logic_rows)

    # 5) 表头前有两行标题
    _write("messy_header.xlsx", current[:2], title_rows=[
        "某某中学 2025-2026 学年第一学期学生视力检查表",
        "填报说明：视力低于 3.0 请填 9；屈光保留两位小数",
    ])

    # 6) 问题数据：文本型视力
    garbage_rows = [
        ["G001", "乱码一", "男", dt.date(2010, 1, 1), "六年级1班", "看不清", "看不清", "-", "-", "-", "-", "-", "-", "否"],
        ["G002", "乱码二", "女", dt.date(2010, 2, 2), "六年级1班", "4.8", "4.9", "−1.00", "−0.50", "10", "-0.75", "-0.25", "175", "否"],
    ]
    _write("garbage.xlsx", garbage_rows)

    # 7) 匹配冲突：同名同生日两人
    conflict_rows = [
        ["C001", "同名", "男", dt.date(2010, 3, 3), "五年级1班", 4.8, 4.8, -1.00, 0, 0, -1.00, 0, 0, "否"],
        ["C002", "同名", "男", dt.date(2010, 3, 3), "五年级2班", 4.9, 4.9, -0.75, 0, 0, -0.75, 0, 0, "否"],
    ]
    _write("conflict_current.xlsx", conflict_rows)
    _write("conflict_history.xlsx", conflict_rows)


if __name__ == "__main__":
    build()
    print("fixtures 生成完成：", BASE)
